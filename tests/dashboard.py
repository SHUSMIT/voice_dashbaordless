"""Run with --sarvam to use the configured model; never place Twilio calls."""
import os, tempfile, subprocess, sys, time
from playwright.sync_api import sync_playwright
import httpx

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    base='http://127.0.0.1:8334'
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--port','8334','--log-level','error'],
        env=dict(os.environ,MODE='sim',VOICE_GATEWAY_URL='',DISPATCH_PASSCODE='',DB_PATH=tmp+'/test.db'))
    try:
        b=pw.chromium.launch()
        for _ in range(40):
            try:
                httpx.get(base+'/health')
                break
            except httpx.ConnectError:
                time.sleep(.2)
        def user(name,width):
            p=b.new_page(viewport={'width':width,'height':900},device_scale_factor=.75)
            p.set_default_timeout(15000)
            p.on('pageerror',lambda e: print('JS',e))
            p.on('response',lambda r: print('Assistant HTTP',r.status,flush=True)
                 if r.url.endswith('/assistant/ask') else None)
            p.goto(base)
            p.get_by_text(name,exact=True).click()
            p.locator('#launch').wait_for()
            p.wait_for_timeout(300)
            assert p.evaluate('document.body.scrollWidth<=innerWidth')
            p.screenshot(path=os.environ['TEMP']+'/'+name+'New.png')
            return p
        c=user('Alex',1350)
        c.click('#browse')
        assert c.locator('#choices button').count()==10
        c.fill('#searchServices','sink')
        c.locator('#choices button').click()
        for k,v in dict(title='Replace sink',area='Miami',scheduled='Monday at 5 PM',pay='190').items():
            c.fill('#bookForm [name='+k+']',v)
        c.click('#bookForm button')
        c.locator('article').get_by_text('Replace sink').wait_for()
        p=user('Sam',390)
        p.get_by_text('Accept ₹190').click()
        p.get_by_text('Start work').click()
        p.get_by_text('Finish work').click()
        c.get_by_text('Not completed').wait_for()
        p.get_by_text('₹190',exact=True).first.wait_for()
        p.wait_for_function("document.querySelector('#monthly').textContent==='₹190'")
        assert p.inner_text('#yearly')=='₹190'
        p.get_by_text('History',exact=True).first.click()
        p.locator('#records summary').click()
        assert 'Replace sink' in p.inner_text('#records')
        p.keyboard.press('Escape')
        print('PASS catalog, booking, direct acceptance, completion, earnings, history',flush=True)
        if '--sarvam' in sys.argv:
            c.click('#aiLaunch')
            import base64
            from pathlib import Path
            booking="Book someone to paint my office in Boston on Tuesday at two PM for two hundred thirty five rupees."
            fixture=Path(sys.argv[sys.argv.index('--audio')+1]) if '--audio' in sys.argv else None
            if fixture:
                wav=base64.b64encode(fixture.read_bytes()).decode()
            else:
                import asyncio, sarvam
                async def sample():
                    async with httpx.AsyncClient() as http:
                        return await sarvam.synthesize(http,booking,"en",False)
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=1) as pool:
                    wav=base64.b64encode(pool.submit(asyncio.run,sample()).result()).decode()
            c.evaluate("""async encoded=>{
              const ac=new AudioContext()
              await ac.resume()
              const buf=await ac.decodeAudioData(Uint8Array.from(atob(encoded),c=>c.charCodeAt(0)).buffer)
              const dest=ac.createMediaStreamDestination()
              const src=ac.createBufferSource()
              src.buffer=buf
              src.connect(dest)
              navigator.mediaDevices.getUserMedia=async()=>{src.start(ac.currentTime+.3);return dest.stream}
              window.lengthMs=buf.duration*1000
            }""",wav)
            c.click('#dictate')
            c.wait_for_timeout(c.evaluate('window.lengthMs')+800)
            c.click('#dictate')
            expected=sys.argv[sys.argv.index('--expect')+1] if '--expect' in sys.argv else 'Boston'
            c.wait_for_function("word=>document.querySelector('#question').value.toLowerCase().includes(word)", arg=expected.lower())
            print('Transcribed:',c.input_value('#question'))
            if fixture:
                c.fill('#question',booking)
            c.click('#sendAI')
            c.locator('.proposal').click()
            assert c.input_value('[name=pay]')=='235'
            assert c.input_value('[name=service]')=='Painting'
            assert c.locator('article').count()==1
            c.click('#bookForm button')
            c.keyboard.press('Escape')
            c.locator('article').get_by_text('₹235').wait_for()
            p.click('#aiLaunch')
            p.fill('#question','Accept the ₹235 painting job in Boston.')
            p.click('#sendAI')
            p.locator('.proposal').click()
            p.locator('#chat').get_by_text('Assigned',exact=False).wait_for()
            print('PASS Sarvam booking and provider approval')
        b.close()
    finally:
        proc.terminate()
        proc.wait()
