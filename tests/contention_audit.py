"""Contention and edge-case audit. Uses a new database, ASGI transport and disabled dialing."""
import asyncio
import os
import sqlite3
import tempfile
import logging
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, patch
import httpx


async def audit(db):
    import main as m
    import voice_gateway as v
    forbidden = AsyncMock(side_effect=AssertionError("No external calls allowed"))
    m.dial_browser = forbidden
    failures = []
    def check(label, ok, observed):
        print("PASS" if ok else "FAIL", label, observed, flush=True)
        if not ok:
            failures.append(label)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=m.app),base_url="http://localhost",
                                 headers={"origin":"http://localhost"}) as web:
        sessions = {name: m.new_session(name)["token"] for name in m.ALIASES}
        async def post(user,path="",**body):
            return await web.post("/api/demo"+path,json=body,headers={"X-KaamCall-Session":sessions[user]})
        async def create(slot,user="alex"):
            return await post(user,title="House cleaning",area="Austin",scheduled=slot,pay=100)
        async def row(j):
            return (await m.store.select("demo_bookings",{"id":j}))[0]
        async def step(j,user,action,**kw):
            return await post(user,"/"+j,action=action,**kw)
        async def race(*ops):
            return sorted(r.status_code for r in await asyncio.gather(*ops))

        for i in range(12):
            j=(await create(f"slot {i}")).json()["id"]
            results=await race(*(step(j,user,"accept",revision=0) for user in ("sam","jordan")*6))
            assert results==[200]+[409]*11,results
            winner=(await row(j))["provider"]
            assert await race(*(step(j,winner,"start") for _ in range(3)))==[200,409,409]
            assert await race(*(step(j,winner,"finish") for _ in range(3)))==[200,409,409]
            actions=[step(j,"alex","rate",rating=5),step(j,"alex","hold")]
            assert await race(*actions[::1 if i%2 else -1])==[200,409]
            data=await row(j)
            assert (data["status"],data["rating"]) in (("Completed",5),("On hold",0))
        print("PASS 240 concurrent actions across 12 bookings")
        for i in range(10):
            j=(await create(f"cancel {i}")).json()["id"]
            ops=[step(j,"alex","cancel"),step(j,"jordan","accept",revision=0)]
            result=await race(*ops[::1 if i%2 else -1])
            assert result in ([200,404],[200,409]),result
            rows=await m.store.select("demo_bookings",{"id":j})
            assert not rows or rows[0]["status"]=="Assigned"
        print("PASS 10 cancellation vs acceptance races")
        j=(await create("price race")).json()["id"]
        assert await race(*(step(j,"sam","counter",revision=0,amount=a) for a in range(130,140)))==[200]+[409]*9
        assert await race(*(step(j,"alex","counter",revision=1,candidate="sam",amount=a) for a in range(110,120)))==[200]+[409]*9
        assert (await step(j,"sam","accept",revision=0)).status_code==409
        assert (await step(j,"mia","cancel")).status_code==403
        print("PASS duplicate counteroffers, stale revision and cross-customer isolation")
        for a,b,label in [("Friday 10 AM"," friday 10 am ","equivalent case"),
                          ("Friday 10 AM to noon","Friday 11 AM to 1 PM","overlapping times")]:
            x,y=await asyncio.gather(create(a),create(b,"mia"))
            result=await race(*(step(r.json()["id"],"sam","accept",revision=0) for r in (x,y)))
            check(label,result==[200,409],result)
        payload=dict(title="Fix door",area="Boston",scheduled="Saturday noon",pay=80)
        responses=await asyncio.gather(*(post("alex",**payload) for _ in range(4)))
        unique=len({r.json()["id"] for r in responses if r.status_code==200})
        check("independent identical orders",unique==4,unique)
        for field,val in [("title","  "),("area","  "),("scheduled","  "),("pay",0),("pay",100001),("pay",True),("pay",False),("pay",80.0),("pay","80"),("pay",80.5),("pay",None)]:
            response=await post("alex",**{**payload,field:val})
            check("invalid "+field+" "+repr(val),response.status_code==422,response.status_code)
        j=(await create("special slot")).json()["id"]
        state=dict(user="sam",offer=m.booking_view(await row(j),"sam"))
        with patch.object(v,"negotiation_intent",AsyncMock(side_effect=TimeoutError)):
            await v.turn(state,"I accept")
        assert (await row(j))["status"]=="Requested"
        with patch.object(v,"negotiation_intent",AsyncMock(return_value=("accept",None))):
            assert (await step(j,"alex","cancel")).status_code==200
            await v.turn(state,"yes")
        assert not await m.store.select("demo_bookings",{"id":j})
        print("PASS model timeout and stale decision after cancellation")
        j=(await create("match price")).json()["id"]
        await step(j,"sam","counter",revision=0,amount=175)
        await step(j,"jordan","counter",revision=0,amount=150)
        result=await step(j,"alex","counter",revision=1,candidate="sam",amount=180)
        current=await row(j)
        check("best available ask wins",result.status_code==200 and current["status"]=="Assigned"
              and current["provider"]=="jordan" and current["pay"]==150,
              (result.status_code,current["status"],current["provider"],current["pay"]))
        # Two signed-in tabs, with all registration and dialing dependencies mocked.
        old=sessions["sam"]
        sessions["sam"]=m.new_session("sam")["token"]
        v.waiting["sam"]=("browser",float("inf"))
        sessions["sam"]=old
        await post("sam","/logout")
        check("logout preserves independent tab","sam" in v.waiting,"listener present" if "sam" in v.waiting else "listener removed")
        assert (await post("sam","/logout")).status_code==401
        forbidden.assert_not_awaited()
        with closing(sqlite3.connect(db)) as con:
            assert con.execute("pragma integrity_check").fetchone()[0]=="ok"
    await m.store.close()
    print("Findings:",failures)
    return bool(failures)


if __name__=="__main__":
    logging.disable(logging.INFO)
    with tempfile.TemporaryDirectory() as tmp:
        db=str(Path(tmp)/"audit.db")
        os.environ.update(DB_PATH=db,MODE="sim",VOICE_GATEWAY_URL="",SARVAM_API_KEY="",
                          TWILIO_API_BASE="http://127.0.0.1:1",DISPATCH_PASSCODE="")
        raise SystemExit(asyncio.run(audit(db)))
