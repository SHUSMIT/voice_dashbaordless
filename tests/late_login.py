"""Automatic listener registration after another provider bids. No Twilio traffic."""
import asyncio
import os
import tempfile
from unittest.mock import patch
import httpx


async def run():
    import main as m
    import voice_gateway as v
    calls=[]
    async def dial(user, identity, job):
        calls.append((user,job["pay"],job["candidate"],job["bids"]))
        v.lines[user].release()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=m.app),
            base_url="http://localhost",headers={"origin":"http://localhost"}) as web:
        async def login(user):
            session=m.new_session(user)
            web.headers["Authorization"]="Bearer "+session["token"]
            v.waiting[user]=(user,float("inf"))
            await v.catch_up(user,automatic=True)
            await asyncio.sleep(.15)

        with patch.object(v,"dial",dial):
            job=await m.submit_request("mia",m.DemoRequest(title="Clean marble floor",area="New Wells",scheduled="January 4 evening",pay=50))
            await m.change_booking("sam",job["id"],m.DemoAction(action="counter",amount=60,revision=0))
            await asyncio.sleep(.1)
            await login("jordan")
            assert calls==[("jordan",50,"","[]")],calls
            await login("jordan")
            await login("sam")
            await login("alex")
            assert len(calls)==1,calls
            await login("mia")
            assert calls[-1]==("mia",50,"sam","[60]"),calls
            await m.change_booking("jordan",job["id"],m.DemoAction(action="counter",amount=55,revision=0))
            await asyncio.sleep(.15)
            assert calls[-1]==("mia",50,"jordan","[55]")
            await m.change_booking("mia",job["id"],m.DemoAction(action="counter",amount=52,revision=1))
            await asyncio.sleep(.15)
            assert sorted(calls[-2:])==[("jordan",50,"jordan","[55, 52]"),("sam",50,"sam","[60, 52]")]
            for user in ["jordan","sam"]:
                await m.change_booking(user,job["id"],m.DemoAction(action="decline",revision=2))
            await asyncio.sleep(.15)
            assert len(calls)==6 and calls[-1]==("mia",50,"jordan","[55, 52, 55]"),calls
            await m.change_booking("mia",job["id"],m.DemoAction(action="cancel"))
            v.delivered.clear()
            await login("jordan")
            assert len(calls)==6,calls
            m.browser_calls("sam",False)
            assert not m.browser_calls("sam")
            print("PASS independent price, late login, reload, waiting bidder, unrelated user, customer and cancellation")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(MODE="sim",DB_PATH=tmp+"/test.db",DISPATCH_PASSCODE="",
                          VOICE_GATEWAY_URL="https://test.invalid",TWILIO_API_BASE="http://127.0.0.1:1")
        asyncio.run(run())
