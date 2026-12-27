"""Isolated dashboard API checks with no telephony or external services."""
import asyncio
import os
import sqlite3
import tempfile
from contextlib import closing
from unittest.mock import Mock

import httpx


async def check(db):
    import main as m
    m.queue_calls=Mock()
    token=m.new_session("alex")["token"]
    data=dict(title="House cleaning",area="Austin",scheduled="Friday morning",pay=100)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=m.app),base_url="http://localhost") as client:
        async def send(key,session=token,**changes):
            return await client.post("/api/demo",headers={"X-KaamCall-Session":session,
                "Idempotency-Key":key},json={**data,**changes})

        replies=await asyncio.gather(*(send("0") for i in range(20)))
        assert all(r.status_code==200 for r in replies)
        ids={r.json()["id"] for r in replies}
        assert len(ids)==1 and m.queue_calls.call_count==1
        first=ids.pop()
        second=(await send("1")).json()["id"]
        assert second!=first and m.queue_calls.call_count==2
        assert (await send("0",pay=90)).status_code==409
        assert (await send("0",m.new_session("mia")["token"])).json()["id"]!=first
        with closing(sqlite3.connect(db)) as c,c:
            c.execute("update booking_submissions set submitted_at=submitted_at-30")
        m.store=type(m.store)(db)
        assert (await send("1")).json()["id"]==second
        assert (await send("new")).json()["id"]!=first
        await m.change_booking("alex",first,m.DemoAction(action="cancel"))
        assert (await send("0")).status_code==409
        assert m.queue_calls.call_count==4
        for amount in (True,False,"100",100.0,100.5,-1,None):
            assert (await send("bad",pay=amount)).status_code==422
            assert (await client.post("/api/jobs",json=dict(title="Painting",area="Austin",
                trade="painter",pay=amount))).status_code==422
        for amount in (1,100000):
            assert (await send("valid"+str(amount),pay=amount)).status_code==200
    print("PASS concurrent retries, one notification, restart, cancellation, isolation and strict prices")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        path=tmp+"/test.db"
        os.environ.update(DB_PATH=path,MODE="sim",VOICE_GATEWAY_URL="",
                          TWILIO_API_BASE="http://127.0.0.1:1",SARVAM_API_KEY="",DISPATCH_PASSCODE="")
        asyncio.run(check(path))
