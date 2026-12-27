"""Offline regression tests for sequential calls and stale relay setup."""
import asyncio
import os
import tempfile
from xml.etree import ElementTree
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator


def run(tmp):
    os.environ.update(MODE="sim", DB_PATH=os.path.join(tmp,"test.db"),
                      VOICE_GATEWAY_URL="https://test.invalid", TWILIO_ACCOUNT_SID="ACtest",
                      TWILIO_AUTH_TOKEN="test", TWILIO_API_BASE="http://127.0.0.1:1")
    import voice_gateway as v
    client=TestClient(v.gateway,base_url=v.base)
    for role,phone in (("customer","+12125550101"),("provider","+12125550102")):
        sid="CA"+role
        root=ElementTree.fromstring(asyncio.run(v.phone_connect(phone,sid,role)).body)
        assert root.find(".//Stream").attrib["url"]=="wss://test.invalid/media"
        key=root.find(".//Parameter").attrib["value"]
        state=v.sessions[key]
        state["probe"]=True
        for i,attempt in enumerate(("stale",sid,sid)):
            with client.websocket_connect("/media") as ws:
                ws.send_json(dict(event="start",start=dict(streamSid="MZ1",callSid=attempt,customParameters={"key":key})))
                if i==1:
                    assert ws.receive_json()=={"ready":True}
                else:
                    assert ws.receive()["code"]==4403
        assert state["ended"].is_set() and key not in v.sessions
        print("PASS",role,"stale, valid and replayed streams")

with tempfile.TemporaryDirectory() as tmp:
    run(tmp)
