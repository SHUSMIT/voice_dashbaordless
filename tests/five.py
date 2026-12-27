"""Run python tests/five.py --sarvam for five real model turns, no Twilio traffic."""
from contextlib import closing
import asyncio, os, sys, tempfile, subprocess, sqlite3
from playwright.async_api import async_playwright
import httpx

users = ['alex','mia','chris','jordan','sam']
base = 'http://127.0.0.1:8321'
ai = '--sarvam' in sys.argv
async def run(db):
    async with httpx.AsyncClient(base_url=base+'/api/demo/', timeout=20) as c, async_playwright() as pw:
        browser=await pw.chromium.launch()
        for _ in range(80):
            try:
                if (await c.get(base+'/health')).is_success: break
            except httpx.ConnectError: await asyncio.sleep(.2)
        assert server.poll() is None
        pages={}
        auth={}
        turns=[]
        async def setup(u):
            p=pages[u]=await browser.new_page()
            p.set_default_timeout(24000)
            p.on('pageerror',lambda e:print('JS error',e))
            p.on('response',lambda res:turns.append(res.status) if res.url.endswith('/assistant/ask') else None)
            await p.goto(base)
            await p.fill('[name=username]',u)
            await p.get_by_text(u.title(),exact=True).click()

            await p.locator('#launch').wait_for()
            auth[u]={'Authorization':'Bearer '+await p.evaluate('sessionStorage.sarvamDemoToken')}
        await asyncio.gather(*(setup(u) for u in users))
        async def talk(u):
            p=pages[u]
            i=users.index(u)
            if ai:
                await p.click('#aiLaunch')
                msg="Any open jobs?" if i>=3 else f"{['Fix sink','Clean garage','Paint wall'][i]} in Austin Friday at {i+1} PM for ?{110+i}"
                await p.fill('#question',msg)
                await p.click('#sendAI')
                if i>=3:
                    await p.wait_for_function("!document.querySelector('#sendAI').disabled")
                    await p.keyboard.press('Escape')
                    return
                await p.click('.proposal')
            elif i<3:
                await p.click('#browse')
                await p.locator('#choices button').first.click()
                for k,t in dict(title='Fix sink',area='Austin',scheduled=f'Friday at {i+1} PM',pay=str(110+i)).items():
                    await p.fill('#bookForm [name='+k+']',t)
            else:
                return
            await p.click('#bookForm button')
            await p.locator('article').get_by_text('Requested',exact=True).wait_for()
        await asyncio.gather(*(talk(u) for u in users))
        print('Sarvam HTTP',turns,flush=True)
        if ai: assert turns==[200]*5
        async def rows(u):
            r=await c.get(base+'/api/demo',headers=auth[u])
            return r.raise_for_status().json()
        async def act(u,j,a,expect=200):
            r=await c.post(j['id'],headers=auth[u],json={'action':a,'rating':5 if a=='rate' else 0})
            if expect: assert r.status_code==expect,(u,a,r.status_code,r.text)
            return r.status_code
        async def create(u,time):
            return (await c.post(base+'/api/demo',headers=auth[u],json=dict(title='Repair',scheduled=time,area='Austin',pay=50))).raise_for_status().json()
        for cycle in range(2):
            if cycle: await asyncio.gather(*(create(u,'Monday '+str(i)) for i,u in enumerate(users[:3])))
            assignments=[]
            for i,u in enumerate(users[:3]):
                mine=await rows(u)
                assert len(mine)==cycle+1 and all(j['customer']==u for j in mine)
                j=next(x for x in mine if x['status']=='Requested')
                if not cycle: assert j['pay']==110+i
                assignments.append((u,users[3+(cycle+i)%2],j))
            async def complete(u,w,j):
                if u != 'chris':
                    page=pages[w]
                    await page.reload()
                    card=page.locator('article').filter(has_text=u.title())
                    await card.filter(has_text='Requested').get_by_text('Accept ₹'+str(j['pay']),exact=True).click()

                    await card.get_by_text('Assigned',exact=True).wait_for()
                else:
                    await act(w,j,'accept')
                await act(users[(users.index(u)+1)%3],j,'answer',403)
                await pages[u].keyboard.press('Escape')
                await pages[u].get_by_text('Review',exact=True).click()
                await pages[u].locator('#job-'+j['id']).get_by_text(w.title(),exact=True).wait_for()
                await act(w,j,'start')
                await act(w,j,'finish')
                await act(u,j,'confirm',409)
                await act(u,j,'rate')
                await act(u,j,'rate',409)
            await asyncio.gather(*(complete(*args) for args in assignments))
        for w,amount in [('jordan',272),('sam',211)]:
            mine=await rows(w)
            assert len(mine)==3 and all(j['provider']==w and j['rating']==5 for j in mine)
            assert sum(j['pay'] for j in mine)==amount
            await pages[w].locator('#monthly').get_by_text('₹'+str(amount),exact=True).wait_for()
        print('PASS all 6 pairs, ownership, dashboard earnings, ratings',flush=True)
        j=await create('mia','Tuesday noon')
        codes=await asyncio.gather(*(act(u,j,'accept',0) for u in users[3:]))
        assert sorted(codes)==[200,409]
        winner=users[3+codes.index(200)]
        k=await create('chris','Tuesday noon')
        await act(winner,k,'accept',409)
        await act('sam',k,'decline')
        await act('jordan',k,'decline')
        await act('chris',k,'answer',404)
        await act('alex',await create('alex','Tomorrow'),'cancel')
        with closing(sqlite3.connect(db)) as con:
            assert dict(con.execute('select status,count(*) from demo_bookings group by status'))==dict(Completed=6,Assigned=1)
        print('PASS contention, time conflict, declines, cancel and SQLite')
        await browser.close()

with tempfile.TemporaryDirectory() as d:
    db=d+'/five.db'
    env=dict(os.environ,MODE='sim',DISPATCH_PASSCODE='',DB_PATH=db,TWILIO_API_BASE='http://127.0.0.1:1')
    if not ai: env['SARVAM_API_KEY']=''
    server=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--port','8321','--log-level','error'],env=env)
    try:
        asyncio.run(run(db))
    finally:
        server.terminate()
        server.wait()
