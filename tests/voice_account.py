"""Signed inbound WebSocket rehearsal with disposable accounts. No external dialing."""
import os,sys,tempfile,time,asyncio,xml.etree.ElementTree as ET
from unittest.mock import patch
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator
tmp=tempfile.TemporaryDirectory()
live="--sarvam" in sys.argv
os.environ.update(DB_PATH=tmp.name+"/voice.db",MODE="sim",VOICE_GATEWAY_URL="https://test.invalid",
                  TWILIO_ACCOUNT_SID="ACtest",TWILIO_AUTH_TOKEN="test",TWILIO_PHONE_NUMBER="+14155550198",
                  TWILIO_API_BASE="http://127.0.0.1:1")
if not live:
    os.environ["SARVAM_API_KEY"]=""
import main as m,voice_gateway as v,voice_account as a
if live:
    assert v.S.sarvam_key
def account(number,name,role):
    return m.activate(m.accounts.register(number,name,role,"Austin","General help"))
c=account("+14155550121","Ava","customer")
p=account("+14155550122","Jake","provider")
other=account("+14155550123","Tom","customer")
async def create(user,title,pay):
    j=await m.submit_request(user,m.DemoRequest(title=title,area="Austin",scheduled="Friday",pay=pay))
    for action in ("accept","start","finish"):
        await m.change_booking(p,j["id"],m.DemoAction(action=action,revision=0))
    return j["id"]
def setup(client,user):
    fields=dict(AccountSid="ACtest",CallSid="CA123",From=m.accounts.directory[user]["phone"],To="+14155550198",Direction="inbound")
    sig=RequestValidator("test").compute_signature(v.base+"/incoming",fields)
    xml=client.post("/incoming",data=fields,headers={"X-Twilio-Signature":sig}).raise_for_status().text
    return v.sessions.pop(ET.fromstring(xml).find(".//Parameter").get("value"))
def say(ws,text):
    answer=asyncio.run(v.turn(ws,text))
    print(text,answer,flush=True)
    return answer
with patch.object(m,"queue_calls"),TestClient(v.gateway) as client,TestClient(m.app) as web:
    job=asyncio.run(create(c,"Kitchen cleaning",115))
    asyncio.run(create(other,"Private repair",250))
    m.demo_sessions["test"]=(c,time.monotonic()+300)
    def dashboard():
        return web.get("/api/demo",headers={"Authorization":"Bearer test"}).raise_for_status().json()
    with patch.object(v,"notify"):
        ws=setup(client,c)
        summary=say(ws,"Can you give me a full account summary?")
        assert "115" in summary and "250" not in summary
        assert "Kitchen cleaning" in say(ws,"Read my job history")
        assert "Should I" in say(ws,"The cleaner left the kitchen unfinished")
        assert dashboard()[0]["status"]=="Completed"
        assert "on hold" in say(ws,"Yes please")
        assert dashboard()[0]["status"]=="On hold" and not dashboard()[0]["completed_at"]
    with patch.object(v,"notify"):
        ws=setup(client,p)
        assert "250 rupees" in say(ws,"Account summary please")
        if live:
            assert "only the customer" in say(ws,"Why isn't the kitchen counted in my earnings?").lower()
    with patch.object(v,"notify"):
        ws=setup(client,c)
        assert "hold" in say(ws,"What is the status of my cleaning job?").lower()
        say(ws,"I confirm the work is now complete")
        if dashboard()[0]["status"]=="On hold":
            say(ws,"Yes")
        assert dashboard()[0]["status"]=="Completed" and dashboard()[0]["completed_at"]
    asyncio.run(create(c,"Window cleaning",70))
    with patch.object(v,"notify"):
        ws=setup(client,c)
        assert "Which job" in say(ws,"The work is unfinished")
        if live:
            assert "Kitchen" in say(ws,"The kitchen one")
            asyncio.run(m.change_booking(c,job,m.DemoAction(action="rate",rating=4)))
            assert "changed" in say(ws,"Yes")
        assert all(j["status"]=="Completed" for j in dashboard())
print("PASS account voice relay and dashboard")
