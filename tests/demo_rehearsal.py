"""End-to-end phone rehearsal over TCP locally. Uses live Sarvam, disposable SQLite and no dialing."""
import asyncio, json, os, secrets, socket, tempfile, time
from unittest.mock import patch
from xml.etree import ElementTree
import httpx, uvicorn
from twilio.request_validator import RequestValidator


async def run():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DB_PATH=tmp+"/e2e.db", MODE="sim",PHONE_CALLBACKS="true",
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
        calls=asyncio.Queue()
        async def dial(user,identity,xml):
            sid="CA"+secrets.token_hex(16)
            calls.put_nowait((m.DEMO_ROLES[user],sid,xml))
            return {"sid":sid}
        m.dial_browser=dial
        async with httpx.AsyncClient(timeout=16) as client:
            async def talk(role,*phrases,register=False):
                if register:
                    sid="CA"+secrets.token_hex(16)
                    path="/pair?role="+role
                    form=dict(AccountSid="ACtest",CallSid=sid,From=v.S.twilio_number,To=phones[role],Direction="outbound-api")
                    sig=RequestValidator("test").compute_signature(v.base+path,form)
                    xml=(await client.post(gateway+path,data=form,headers={"X-Twilio-Signature":sig})).raise_for_status().text
                else:
                    actual,sid,xml=await asyncio.wait_for(calls.get(),20)
                    assert actual==role
                relay=ElementTree.fromstring(xml).find(".//Stream")
                print(role,"media",flush=True)
                key=relay.find("Parameter").get("value")
                state=v.sessions.pop(key)
                assert state["sid"]==sid
                for phrase in phrases:
                    answer=await v.turn(state,phrase)
                    print(phrase,">",answer,flush=True)
                state["ended"].set()
                if register:
                    u=m.accounts.lookup(phones[role])
                    assert u and u["receive"]
                    m.demo_sessions[role]=(u["id"],time.monotonic()+600)
            async def api(role,path="",body=None):
                r=await client.request("POST" if body else "GET",dashboard+"/api/demo"+path,
                    headers={"Authorization":"Bearer "+role,"origin":dashboard},json=body)
                if r.status_code!=200: print(r.text[:120])
                return r.raise_for_status().json()
            async def check(status,rating=0):
                for role in (p,c):
                    j,=await api(role)
                    assert j["status"]==status and j["rating"]==rating and j["pay"]==115,j
                print("Both accounts:",status,rating,flush=True)
                return "/"+j["id"]
            async def chat(role,question):
                result=await api(role,"/assistant/ask",dict(dialogue=True,month=m.now()[:7],messages=[question]))
                print(question,result.get("answer"),result.get("proposal"),flush=True)
                return result
            try:
                await talk(c,"My name is Robin, I need kitchen cleaning in Austin on Friday at four PM for a hundred rupees.","yes","yes","yes",register=True)
                assert (await api(c))[0]["pay"]==100
                await talk(p,"I'm Jamie, I offer home cleaning in Austin.","yes","yes","I can do it for 130 rupees","yes",register=True)
                await talk(c,"I can pay 115 rupees","yes")
                await talk(p,"I accept it.")
                path=await check("Assigned")
                await talk(c)
                result=await chat(p,"What is my assigned job and how much will I earn?")
                assert "115" in result["answer"]
                await api(p,path,dict(action="start"))
                await check("In progress")
                await api(p,path,dict(action="finish"))
                await check("Completed")
                await talk(c,"Not completed")
                await check("On hold")
                result=await chat(c,"The work is completed now. Confirm completion.")
                assert result["proposal"]["action"]=="confirm"
                await api(c,path,result["proposal"])
                await check("Completed")
                await talk(c,"Five stars")
                await check("Completed",5)
                assert calls.empty()
                print("PASS workflow with both feedback calls",flush=True)
            finally:
                for server,task in servers: server.should_exit=True
                await asyncio.gather(*(task for _,task in servers))

if __name__=="__main__":
    asyncio.run(run())
