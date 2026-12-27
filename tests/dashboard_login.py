"""No SMS or dialing. Verify challenge scope, expiry, retries and replay."""
import asyncio, os, tempfile, time
from datetime import datetime,timezone
from unittest.mock import patch
import httpx

async def run():
    import main, dashboard_otp as otp
    from phone_accounts import register
    phone="+919876543210"
    uid=main.activate(register(phone,"Test","customer","Austin",""))
    os.environ["DEMO_DIRECT_PROFILE_IDS"]=uid
    issued=0
    async def fake(endpoint,**data):
        nonlocal issued
        if endpoint=="Verifications":
            issued+=1
            assert data==dict(To=phone,Channel="sms")
            return dict(sid=f"VE{issued}",status="pending",date_created=datetime.now(timezone.utc).isoformat())
        if endpoint.startswith("Verifications/"):
            assert data["Status"]=="canceled"
            return {}
        assert data["VerificationSid"]==f"VE{issued}"
        await asyncio.sleep(.01)
        return dict(sid=f"VE{issued}",status="approved" if data["Code"]=="012345" else "pending",to=phone)
    with patch.object(otp,"verify_api",side_effect=fake):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url="http://localhost/api/demo/account/") as web:
            async def send():
                return await web.post("code",json={"phone":phone})
            async def check(ticket,code="012345"):
                return await web.post("verify",json={"ticket":ticket,"code":code})
            assert not (await web.post("pair",json=dict(phone=phone))).is_success
            responses=await asyncio.gather(send(),send())
            assert sorted(r.status_code for r in responses)==[200,429]
            body=next(r.json() for r in responses if r.is_success)
            assert set(body)=={"ticket","resend_after","expires_in"} and 295<=body["expires_in"]<=300
            old=body["ticket"]
            assert (await check(old,"999999")).status_code==400
            assert (await check(old,123456)).status_code==422
            otp.sent[phone][-1]-=61
            current=(await send()).json()["ticket"]
            assert (await check(old)).status_code==410
            otp.pending[current].expires=time.monotonic()
            assert (await check(current)).status_code==410
            otp.sent[phone][-1]-=61
            main._rate.clear()
            current=(await send()).json()["ticket"]
            results=await asyncio.gather(check(current),check(current))
            assert sorted(r.status_code for r in results)==[200,410]
            assert next(r.json() for r in results if r.is_success)["username"]==uid
            print("PASS dashboard-only code, leading zero, send throttle, retry, expiry, replay, concurrent submit")
if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DB_PATH=tmp+"/login.db",MODE="sim",VOICE_GATEWAY_URL="",TWILIO_API_BASE="http://127.0.0.1:1")
        asyncio.run(run())
