"""End-to-end phone rehearsal over TCP locally. Uses live Sarvam, disposable SQLite and no dialing."""
import asyncio, json, os, secrets, socket, tempfile, time
from unittest.mock import patch
from xml.etree import ElementTree
import httpx, uvicorn
from twilio.request_validator import RequestValidator


async def run():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DB_PATH=tmp+"/e2e.db", MODE="sim",
                          VOICE_GATEWAY_URL="https://voice.invalid", TWILIO_ACCOUNT_SID="ACtest",
                          TWILIO_AUTH_TOKEN="test", TWILIO_PHONE_NUMBER="+14155550000",
                          TWILIO_API_BASE="http://127.0.0.1:1")
        import main as m, voice_gateway as v
        assert v.S.sarvam_key and str(v.S.db_path)==tmp+"/e2e.db"
        servers=[]
        async def serve(app):
            sock=socket.socket()
            sock.bind(("127.0.0.1",0))
            server=uvicorn.Server(uvicorn.Config(app,log_level="warning",timeout_graceful_shutdown=12))
            task=asyncio.create_task(server.serve(sockets=[sock]))
            servers.append((server,task))
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError("startup failed")
                await asyncio.sleep(.02)
            return "http://127.0.0.1:"+str(sock.getsockname()[1])

        dashboard=await serve(m.app)
        gateway=await serve(v.gateway)
        phones={"customer":"+14155550123","provider":"+14155550124"}
        c,p=phones
        for role,phone in phones.items():
            user=m.activate(m.accounts.register(phone,"Robin" if role==c else "Jamie",role,"Austin","General help"))
            m.demo_sessions[role]=(user,time.monotonic()+600)

        async with httpx.AsyncClient(timeout=15) as client:
            async def check(status,amount=115):
                for role in phones:
                    data=(await client.get(dashboard+"/api/demo",headers={"Authorization":"Bearer "+role})).raise_for_status().json()
                    assert len(data)==1 and data[0]["status"]==status and data[0]["pay"]==amount,(role,data)
                    if status in ("On hold","Completed"):
                        assert bool(data[0]["completed_at"])==(status=="Completed")
                print("BOTH DASHBOARDS",status,amount,flush=True)

            async def call(role,*turns):
                sid="CA"+secrets.token_hex(16)
                form=dict(AccountSid="ACtest",CallSid=sid,From=phones[role],To=v.S.twilio_number,Direction="inbound")
                sig=RequestValidator("test").compute_signature(v.base+"/incoming",form)
                xml=(await client.post(gateway+"/incoming",data=form,headers={"X-Twilio-Signature":sig})).raise_for_status().text
                relay=ElementTree.fromstring(xml).find(".//Stream")
                key=relay.find("Parameter").get("value")
                state=v.sessions.pop(key)
                assert state["sid"]==sid
                for prompt,expect in turns:
                    start=time.monotonic()
                    reply=await v.turn(state,prompt)
                    print(round(time.monotonic()-start,3),prompt,">",reply,flush=True)
                    assert expect.lower() in reply.lower(),expect
            try:
                await call(c,("I need kitchen cleaning in Austin on Friday at 4 PM for 115 rupees","115"),("yes","saved"))
                await check("Requested")
                await call(p,("What jobs are available?","115"),("I accept it","Booked."))
                await check("Assigned")
                await call(p,("Start work","start"),("yes","started"))
                await check("In progress")
                await call(p,("Finish work","finish"),("yes","completed"))
                await check("Completed")
                await call(c,("Give me a full account summary","115"),("What is the status of my job?","completed"),
                           ("The cleaner walked out halfway through the job","hold"),("Yes please","on hold"))
                await check("On hold")
                await call(p,("Account summary","Earnings total 0"),("Why are my earnings lower?","customer"))
                async def release():
                    await call(c,("The work is complete now, release the hold","come off hold"),("yes","confirm"))
                if os.getenv("TEST_SARVAM_OUTAGE"):
                    with patch("voice_account.classify",side_effect=httpx.TimeoutException("simulated outage")) as model:
                        await release()
                        model.assert_awaited_once()
                else:
                    await release()
                await check("Completed")
                await call(p,("Account summary","Earnings total 115"))
                print("PASS complete voice lifecycle")
            finally:
                for server,task in servers:
                    server.should_exit=True
                await asyncio.gather(*(task for _,task in servers))

if __name__=="__main__":
    asyncio.run(run())
