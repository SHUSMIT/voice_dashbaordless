"""Two fictional handset sessions. Live Sarvam, isolated SQLite, no Twilio calls."""
import asyncio
import json
import os
from pathlib import Path
import socket
import tempfile
import uuid
import xml.etree.ElementTree as ET

import uvicorn


async def run(tmp):
    os.environ.update(MODE="sim", DB_PATH=str(Path(tmp)/"rehearsal.db"),
                       VOICE_GATEWAY_URL="https://test.invalid",
                      TWILIO_ACCOUNT_SID="ACtest", TWILIO_AUTH_TOKEN="test",
                      TWILIO_API_BASE="http://127.0.0.1:1")
    import voice_gateway as v
    import main
    from phone_accounts import lookup, normalize

    async def forbidden(*args, **kwargs):
        raise AssertionError("Dialing is disabled in this rehearsal")
    main.dial_browser=forbidden
    sock=socket.socket()
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(v.gateway,log_level="error",lifespan="off"))
    task=asyncio.create_task(server.serve(sockets=[sock]))
    while not server.started:
        if task.done():
            await task
            raise RuntimeError("Server failed to start")
        await asyncio.sleep(.05)

    async def conversation(number,*phrases,feedback=False):
        sid="CA"+uuid.uuid4().hex
        # Simulate an answered call using the recipient as the account identity.
        xml=await v.phone_connect(normalize(number),sid)
        relay=ET.fromstring(xml.body).find(".//Stream")
        key=relay.find("Parameter").get("value")
        if feedback:
            v.sessions[key]["offer"]=await v.pending(lookup(number)["id"])
        state=v.sessions.pop(key)
        assert state["sid"]==sid
        for line in phrases:
            answer=await v.turn(state,line)
            print(answer,flush=True)
        return answer

    c,p="+919876543210","+919876543211"
    try:
        await conversation(c,"My name is Mia, I live in Boston. I need a plumber to fix my sink Friday at noon for 80 rupees.",
                           "Yes","No","Yes")
        assert lookup(c)["role"]=="customer"
        await conversation(p,"My name is Sam. I am a plumber in Boston offering plumbing services.",
                           "Yes","No","Are there any available jobs?", "My price is 110 rupees.","Yes")
        assert lookup(p)["role"]=="provider"
        await conversation(c,"I can pay 95 rupees.","Yes")
        await conversation(p,"I accept")
        async def check(status):
            rows=await main.store.select("demo_bookings")
            assert len(rows)==1
            j=rows[0]
            assert (j["customer"],j["provider"],j["status"],j["pay"])==(lookup(c)["id"],lookup(p)["id"],status,95)
            return j
        await check("Assigned")
        await conversation(p,"Start work","Yes")
        await check("In progress")
        await conversation(p,"Finish work","Yes")
        await check("Completed")
        await conversation(c,"Not completed",feedback=True)
        assert not (await check("On hold"))["completed_at"]
        assert (await conversation(p,"What are my earnings this month?")).endswith(": 0 rupees.")
        await conversation(c,"Confirm completion","Yes","Five stars")
        assert (await check("Completed"))["rating"]==5
        assert (await conversation(p,"What are my earnings this month?")).endswith(": 95 rupees.")
        print("PASS two identities, private negotiation, completion, hold, earnings and rating")
    finally:
        server.should_exit=True
        await task


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(tmp))
