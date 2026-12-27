"""Browser controls and SQLite checkpoints. No real voice or model endpoints."""
import os, sys, tempfile, time, sqlite3, subprocess, json
from contextlib import closing
from playwright.sync_api import sync_playwright
import httpx

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    base='http://127.0.0.1:8371'
    db=tmp+'/controls.db'
    env=dict(os.environ,MODE='sim',DB_PATH=db,VOICE_GATEWAY_URL='',TWILIO_API_BASE='http://127.0.0.1:1',DISPATCH_PASSCODE='',SARVAM_API_KEY='')
    def start():
        proc=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--port','8371','--log-level','error'],env=env)
        for _ in range(50):
            try:
                if httpx.get(base+'/health').is_success: break
            except httpx.ConnectError: time.sleep(.2)
        assert proc.poll() is None
        return proc
    proc=start()
    try:
        browser=pw.chromium.launch()
        errors=[]
        def login(name,width):
            p=browser.new_page(viewport=dict(width=width,height=800))
            p.set_default_timeout(7000)
            p.on('pageerror', lambda e: errors.append(str(e)))
            p.goto(base)
            p.get_by_text(name,exact=True).click()
            p.locator('#launch').wait_for()
            return p
        def click(p,name):
            p.get_by_role('button',name=name,exact=True).click()
        def check(status,**expected):
            for _ in range(60):
                with closing(sqlite3.connect(db)) as conn:
                    conn.row_factory=sqlite3.Row
                    row=conn.execute('select * from demo_bookings order by rowid desc limit 1').fetchone()
                if row and row['status']==status and all(row[k]==v for k,v in expected.items()):
                    print('PASS',status,expected,flush=True)
                    return dict(row)
                time.sleep(.06)
            raise AssertionError((status,expected,dict(row) if row else None))
        c=login('Mia',375)
        w=login('Jordan',1280)
        s=login('Sam',360)
        def create(title):
            c.click('#browse')
            c.locator('#choices button').first.click()
            for k,v in dict(title=title,area='Seattle',scheduled='Thursday at 1 PM',pay='90').items():
                c.fill('#bookForm [name='+k+']',v)
            c.click('#bookForm button')
            c.locator('#jobs').get_by_text(title,exact=True).wait_for()
            check('Requested',title=title,customer='mia',pay=90,provider='')
        c.click('#browse')
        for i in range(10):
            if i:c.click('#browse')
            c.locator('#choices button').nth(i).click()
            assert c.input_value('[name=service]')
            click(c,'Close booking')
        c.click('#browse');click(c,'Close services')
        for p in (c,w,s):
            click(p,'AI assistant')
            p.locator('#chat button').first.click()
            assert p.input_value('#question')
            click(p,'Close assistant')
            click(p,'Profile')
            p.locator('#identity p').first.wait_for()
            click(p,'Close profile')
            p.evaluate("()=>{navigator.mediaDevices.getUserMedia=async()=>{throw Error('No test mic')}}")
            click(p,'Call assistant')
            p.get_by_text('No test mic').wait_for()
            click(p,'Minimize call')
            click(p,'Overview')
        create('Cancelled sink')
        c.once('dialog',lambda dialog:dialog.accept())
        click(c,'Cancel request')
        def removed(title):
            c.locator('article').filter(has_text=title).wait_for(state="detached")
            with closing(sqlite3.connect(db)) as conn:
                assert not conn.execute("select id from demo_bookings where title=?",(title,)).fetchall()
        removed('Cancelled sink')
        create('Unavailable sink')
        w.locator('article').filter(has_text='Unavailable sink').get_by_text('Decline',exact=True).click();check('Requested',threads=json.dumps({'jordan':None}))
        s.locator('article').filter(has_text='Unavailable sink').get_by_text('Decline',exact=True).click();removed('Unavailable sink')
        def quote(page,amount):
            click(page,'Counteroffer')
            page.fill('#quoteAmount',str(amount))
            click(page,'Send offer')
        def rows(page):
            return page.evaluate("async()=>await api()")
        create('Private sink')
        quote(w,150)
        check('Negotiating',candidate='jordan')
        assert rows(s)[0]['status']=='Requested' and '150' not in rows(s)[0]['bids']
        assert not rows(s)[0]['candidate'] and 'threads' not in rows(s)[0]
        quote(s,115)
        check('Negotiating',candidate='sam')
        c.locator('.offerRow').nth(1).wait_for()
        assert c.locator('.offerRow strong').all_text_contents()==['Sam · ₹115','Jordan · ₹150']
        assert rows(w)[0]['bids']=='[150]' and rows(s)[0]['bids']=='[115]'
        click(c,'Counteroffer to all')
        c.fill('#quoteAmount','105')
        click(c,'Send offer')
        check('Negotiating',candidate='sam',bids='[115, 105]')
        assert rows(w)[0]['bids']=='[150, 105]'
        assert all('offers' not in rows(x)[0] for x in [w,s])
        click(s,'Reject')
        c.locator('.offerRow').nth(1).wait_for(state='detached')
        assert not rows(s) and rows(w)[0]['bids']=='[150, 105]'
        click(w,'Reject')
        c.get_by_text('Accept ₹115',exact=True).wait_for()
        click(c,'Decline and close')
        removed('Private sink')
        assert all(not rows(x) for x in (c,w,s))
        print('PASS offer privacy, ascending list, independent replies and permanent removal')
        create('Kitchen sink')
        c=login('Mia',375);w=login('Jordan',1280)
        def review(page,label):
            notice=page.locator('#notice').filter(has_text='Kitchen sink').filter(has_text=label)
            notice.get_by_text('Review',exact=True).click()
            assert page.locator('#jobs article').filter(has_text='Kitchen sink').is_visible()
        review(w,'New offer')
        def price(p,n,offers,receiver):
            click(p,'Counteroffer')
            assert p.locator('#quoteHint').inner_text().startswith('Final offer') == (len(offers)==3)
            p.fill('#quoteAmount',str(n))
            click(p,'Send offer')
            check('Negotiating',candidate='jordan',provider='',bids=json.dumps(offers),callback=receiver,pay=90)
        price(w,150,[150],'customer')
        review(c,'New price to review')
        price(c,110,[150,110],'provider')
        review(w,'New price to review')
        price(w,125,[150,110,125],'customer')
        review(c,'New price to review')
        c.get_by_text('Accept ₹125',exact=True).wait_for()
        assert not c.get_by_text('Counteroffer',exact=True).count()
        click(c,'Accept ₹125')
        check('Assigned',provider='jordan',pay=125)
        review(w,'Booking update')
        check('Assigned',callback='')
        click(w,'Start work');check('In progress')
        click(w,'Finish work');check('Completed',callback='customer')
        w.wait_for_function("document.querySelector('#monthly').textContent==='₹125'")
        click(c,'Not completed');check('On hold',completed_at=None)
        w.wait_for_function("document.querySelector('#monthly').textContent==='₹0'")
        click(c,'Confirm completion');assert check('Completed')['completed_at']
        c.locator('article button').filter(has_text='4 ').first.click()
        check('Completed',rating=4)
        for name in ['Completed','Active','All']:
            c.locator('#filters').get_by_text(name,exact=True).click()
            assert c.locator('#jobs article:not(.empty)').count()=={'Completed':1,'Active':0,'All':1}[name]
        click(c,'History')
        assert c.locator('#records summary').count()==1
        click(c,'Close history')
        create('Another sink')
        quote(w,150)
        check('Negotiating',candidate='jordan')
        s.locator('article').filter(has_text='Another sink').get_by_text('Accept ₹90').click()
        check('Assigned',provider='sam',pay=90,threads='{}')
        w.locator('article').filter(has_text='Another sink').wait_for(state='detached')
        w.locator('#closedNotice').wait_for()
        assert 'Sam' not in w.inner_text('#closedNotice')
        assert not any(j['title']=='Another sink' for j in rows(w))
        print('PASS exact match wins, losing provider sees closed only')
        with closing(sqlite3.connect(db)) as conn:
            assert conn.execute('pragma integrity_check').fetchone()[0]=='ok'
        proc.terminate();proc.wait()
        proc=start()
        w=login('Jordan',390)
        w.wait_for_function("document.querySelector('#monthly').textContent==='₹125'")
        assert w.inner_text('#yearly')=='₹125'
        assert not errors,errors
        print('PASS controls, history, integrity, persistence across restart')
        browser.close()
    finally:
        proc.terminate();proc.wait()
