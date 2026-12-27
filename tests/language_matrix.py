"""Live Sarvam checks with synthetic users in a throwaway DB. No Twilio traffic."""
import asyncio
import json
import logging
import os
from pathlib import Path
import tempfile
import time
import unicodedata

CASES = json.loads(Path(__file__).with_name("languages.json").read_text(encoding="utf8"))
NAMES = ["audio draft","price correction","confirm","cancel","accept","counter","question","dictation"]


def digits(text):
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


async def run(tmp):
    os.environ.update(MODE="sim",DB_PATH=tmp+"/test.db",PHONE_CALLBACKS="false",TWILIO_ACCOUNT_SID="",
                      TWILIO_AUTH_TOKEN="",TWILIO_VERIFY_SERVICE_SID="",KAAMCALL_TEST_FIXTURES="1")
    logging.disable(logging.WARNING)
    import main as m, voice_gateway as v, sarvam as api
    http=m.BRAIN.http
    failures=[]
    sem=asyncio.Semaphore(1)

    async def check(lang, phrases):
        customer="customer_"+lang
        provider="provider_"+lang
        m.DEMO_ROLES.update({customer:"customer",provider:"provider"})
        m.PROVIDERS.add(provider)
        m.ALIASES.update([customer,provider])
        draft=m.DemoRequest(title="Repair tap",area="Delhi",scheduled="Tomorrow 4 PM",pay=500)
        audio=None
        for i,name in enumerate(NAMES):
            async with sem:
                line=phrases[i%7]
                row=dict(language=lang,scenario=name,input=line,passed=False)
                t=time.monotonic()
                try:
                    if i in (0,7):
                        if audio is None:
                            raw=await api.synthesize(http,line,lang)
                            audio=api.wav(api.audioop.ulaw2lin(raw,2))
                        line,detected=await api.transcribe(http,audio,dictate=i==7)
                        row["transcript"]=line
                        if i==0:
                            row["detected"]=detected
                    else:
                        detected=lang
                    if i==7:
                        row["passed"]="500" in digits(line)
                        continue
                    state=dict(user=customer,offer=None)
                    if i in (1,2,3):
                        state.update(draft=draft,slots=dict(title=draft.title,area="Delhi",day="tomorrow",time="4 PM",pay=500),
                                     details="Repair tap in Delhi tomorrow at 4 PM for 500 rupees.")
                    if i>=4:
                        job=await m.submit_request(customer,draft)
                        state=dict(user=provider,offer=m.booking_view(job,provider))
                    before=await m.store.select("demo_bookings",{"customer":customer})
                    answer=await v.spoken_turn(state,line,detected)
                    row["answer"]=answer
                    reply=await api.translate(http,answer,lang)
                    row["reply"]=reply
                    after=await m.store.select("demo_bookings",{"customer":customer})
                    if i==0:
                        row["audio_bytes"]=len(await api.synthesize(http,reply,lang))
                        d=state.get("draft")
                        ok=bool(d and d.pay==500 and "delhi" in d.area.lower() and detected==lang and "500" in digits(reply)
                                and any(w in d.title.lower() for w in ("tap","faucet","pipe","plumb","water","valve"))
                                and "tomorrow" in d.scheduled.lower())
                    elif i==1:
                        ok=bool(state.get("draft") and state["draft"].pay==650 and "650" in digits(reply))
                    elif i==2:
                        ok=len(after)==len(before)+1 and after[-1]["pay"]==500
                    elif i==3:
                        ok=bool(state.get("done") and "cancel" in answer.lower() and before==after)
                    elif i==4:
                        ok=any(j["id"]==job["id"] and j["provider"]==provider and j["status"]=="Assigned" for j in after)
                    elif i==5:
                        ok=state.get("quote")==750 and before==after and "750" in digits(reply)
                    else:
                        ok=before==after and not state.get("quote") and "couldn't understand" not in answer
                    row["passed"]=bool(ok and reply.strip())
                except Exception as exc:
                    row["error"]=type(exc).__name__+" "+str(getattr(getattr(exc,"response",None),"status_code",""))
                finally:
                    row["seconds"]=round(time.monotonic()-t,2)
                    print(json.dumps(row,ensure_ascii=False),flush=True)
                    if not row["passed"]:
                        failures.append((lang,name))
                await asyncio.sleep(.7)
    await asyncio.gather(*(check(code,lines) for code,lines in CASES.items()))
    await m.dispatcher.close()
    await http.aclose()
    await m.store.close()
    return bool(failures)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(asyncio.run(run(tmp)))
