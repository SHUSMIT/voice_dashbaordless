"""Paid, synthetic Sarvam API checks. Never dial or use customer records."""
import asyncio
import base64
import logging
import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from booking_text import stated_price


def run(tmp):
    os.environ.update(DB_PATH=str(Path(tmp)/"live.db"), MODE="sim", PHONE_CALLBACKS="false",
                      TWILIO_API_BASE="http://127.0.0.1:1",  KAAMCALL_TEST_FIXTURES="1",
                      DISPATCH_PASSCODE="", VOICE_GATEWAY_URL="")
    logging.disable(logging.INFO)
    import main
    import sarvam
    import httpx

    async def samples():
        async with httpx.AsyncClient() as http:
            for code in ([] if os.getenv("SKIP_LANGUAGES") else sarvam.LANGUAGES):
                phrase = await sarvam.translate(http,"I accept the plumbing job for 500 rupees.",code)
                raw = await sarvam.synthesize(http,phrase,code)
                audio = sarvam.wav(sarvam.audioop.ulaw2lin(raw,2))
                words, lang = await sarvam.transcribe(http,audio)
                back = await sarvam.translate(http,words,"en",lang)
                print(code,lang,back,flush=True)
                amount = stated_price(back.lower().replace("five hundred rupees", "500 rupees"))
                assert words and raw and lang==code and amount==500
            assert await sarvam.clear_acceptance(http,"I accept this job.")
            assert not await sarvam.clear_acceptance(http,"Can you increase the price?")
            return [await sarvam.synthesize(http,line,"en",False) for line in
                    ("I need a plumber to fix a tap in Bengaluru tomorrow at four PM for 500 rupees.",
                     "Yes, confirm.")]

    clips=asyncio.run(samples())
    with TestClient(main.app,base_url="http://localhost") as web:
        token=web.post("/api/demo/login",json={"username":"alex"}).json()["token"]
        headers={"x-kaamcall-session":token}
        result=web.post("/api/demo/assistant/dictate",content=clips[0],headers={**headers,"content-type":"audio/wav"})
        print(result.status_code,result.text[:200],flush=True)
        result.raise_for_status()
        with web.websocket_connect("ws://localhost/browser-audio",headers={"origin":"http://localhost"}) as ws:
            ws.send_json(dict(token=token,lang="en"))
            assert ws.receive_json()["ready"]
            assert ws.receive_json()["audio"]
            for clip in clips:
                ws.send_json(dict(mime="audio/wav",data=base64.b64encode(clip).decode()))
                msg=ws.receive_json()
                print(msg["text"],flush=True)
                assert msg["audio"]
        jobs=web.get("/api/demo",headers=headers).json()
        assert len(jobs)==1 and jobs[0]["pay"]==500
        print("PASS live browser audio booking")

        # Send a synthetic caller over the same 8 kHz frames a phone would send.
        import voice_gateway as gateway
        from xml.etree import ElementTree
        gateway.base="https://test.invalid"
        sid="CAsynthetic"
        response=asyncio.run(gateway.phone_connect("+919876543210",sid))
        key=ElementTree.fromstring(response.body).find(".//Parameter").get("value")
        async def recording():
            async with httpx.AsyncClient() as http:
                return await sarvam.synthesize(http,"My name is Ravi and I work as a plumber in Delhi.","en")
        raw=asyncio.run(recording())+bytes([255])*9600
        # Drive the gateway on the same event loop as the HTTP client.
        async def exercise():
            class Stream:
                def __init__(self):
                    self.frames=asyncio.Queue()
                    self.played=0
                async def accept(self):
                    pass
                async def receive_json(self):
                    return await self.frames.get()
                async def send_json(self,msg):
                    if msg["event"]=="media":
                        assert base64.b64decode(msg["media"]["payload"])
                    if msg["event"]=="mark":
                        self.played+=1
                        await self.frames.put(msg)
                        if self.played==1:
                            for i in range(0,len(raw),160):
                                payload=base64.b64encode(raw[i:i+160]).decode()
                                await self.frames.put(dict(event="media",media=dict(payload=payload)))
                        else:
                            await self.frames.put({"event":"stop"})
            stream=Stream()
            await stream.frames.put(dict(event="start",start=dict(streamSid="MZ1",callSid=sid,customParameters={"key":key})))
            await asyncio.wait_for(gateway.media_stream(stream),55)
            assert stream.played==2 and key not in gateway.sessions
        web.portal.call(exercise)
        print("PASS local phone stream with live Sarvam speech")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(tmp)
