"""Live Sarvam transcript replay. Never use real accounts or dial numbers."""
import asyncio
import copy
import json
import logging
import os
import re
import tempfile
from pathlib import Path
from tests.language_matrix import CASES, digits

QUERIES=json.loads(Path(__file__).with_name("queries.json").read_text(encoding="utf8"))


async def run(tmp):
    os.environ.update(MODE="sim",DB_PATH=tmp+"/test.db",PHONE_CALLBACKS="false",
                      TWILIO_ACCOUNT_SID="",TWILIO_AUTH_TOKEN="",VOICE_GATEWAY_URL="",
                      TWILIO_VERIFY_SERVICE_SID="",KAAMCALL_TEST_FIXTURES="1",HOSTED_GUESTS="false")
    logging.disable(logging.WARNING)
    import main as m, voice_gateway as v, sarvam
    m.queue_calls=lambda *_:None
    http=m.BRAIN.http
    languages=list(CASES)
    failed=[]

    def record(name,lang,line,answer,reply,ok):
        if not ok:
            failed.append((source,name))
        print(json.dumps(dict(source=source,language=lang,scenario=name,input=line,answer=answer,
                              reply=reply,passed=bool(ok)),ensure_ascii=False),flush=True)

    async def booking():
        return (await m.store.select("demo_bookings",{"id":key}))[0]

    async def change(user,action,rating=0):
        return await m.change_booking(user,key,m.DemoAction(action=action,rating=rating,revision=0))

    async def turn(name,state,lang,line,expected,check,readonly=True):
        before=await booking()
        answer=await v.spoken_turn(state,line,lang)
        reply=await sarvam.localize_reply(http,answer,lang)
        after=await booking()
        def contains(text):
            return str(expected) in re.findall(r"\d+(?:\.\d+)?",digits(text).replace(",",""))
        ok=(lang=="en" or reply!=answer) and contains(reply) and contains(answer) and check(after) and (not readonly or before==after)
        record(name,lang,line,answer,reply,ok)
        return ok

    for i,source in enumerate(languages):
        if os.getenv("CROSS_LANGS") and source not in os.environ["CROSS_LANGS"].split():
            continue
        c,p="buyer_"+source,"worker_"+source
        m.DEMO_ROLES.update({c:"customer",p:"provider"})
        m.PROVIDERS.add(p)
        m.ALIASES.update([c,p])
        second=languages[(i+1)%len(languages)]
        third=languages[(i+2)%len(languages)]
        try:
            draft=dict(user=c,offer=None)
            line=CASES[source][0]
            answer=await v.spoken_turn(draft,line,source)
            # Branch the same parsed draft into independent confirmation languages.
            for target,phrases in CASES.items():
                branch=copy.deepcopy(draft)
                before=await m.account_bookings(c)
                result=await v.spoken_turn(branch,phrases[2],target)
                after=await m.account_bookings(c)
                ok=(len(after)==len(before)+1 and after[-1]["pay"]==500 and
                    "delhi" in after[-1]["area"].lower() and after[-1]["status"]=="Requested")
                record("draft confirmation",target,line+" / "+phrases[2],answer,result,ok)
                if len(after)>len(before):
                    key=after[-1]["id"]
                    await change(c,"cancel")
            async def create(pay):
                return (await m.submit_request(c,m.DemoRequest(title="Tap repair",area="Delhi",
                        scheduled="Tomorrow 4 PM",pay=pay)))["id"]
            key=await create(375)
            for action in ("accept","start","finish"):
                await change(p,action)
            await change(c,"rate",4)
            await m.store.update("demo_bookings",{"id":key},{"completed_at":"2020-01-05T12:00:00+00:00"})
            key=await create(500)
            worker=dict(user=p,offer=m.booking_view(await booking(),p))
            await turn("worker bid",worker,source,CASES[source][5],750,lambda j:worker.get("quote")==750)
            await turn("worker confirm",worker,second,CASES[second][2],750,
                       lambda j:json.loads(j["bids"])==[750],False)
            customer=dict(user=c,offer=m.booking_view(await booking(),c))
            await turn("customer maximum",customer,second,QUERIES[second][0],625,
                       lambda j:customer.get("quote")==625)
            await turn("customer confirm",customer,third,CASES[third][2],625,
                       lambda j:json.loads(j["bids"])==[750,625],False)
            accept=dict(user=p,offer=m.booking_view(await booking(),p))
            def booked(j):
                return j["pay"]==625 and j["status"]=="Assigned" and j["provider"]==p
            original=await booking()
            await turn("accept",accept,source,CASES[source][4].replace("500","625"),625,
                       lambda j:booked(j) or (j==original and bool(accept.get("confirm_booking"))),False)
            if accept.get("confirm_booking"):
                await turn("explicit reconfirmation",accept,second,CASES[second][2],625,booked,False)
            for action in ("start","finish"):
                await change(p,action)
            await change(c,"hold")
            state=dict(user=p,offer=None,phone=True)
            async def ask(name,index,value,lang):
                await turn(name,state,lang,QUERIES[lang][index],value,
                           lambda j:not any(state.get(k) for k in ("work","account_change","quote","draft")))
            await ask("on hold",6,625,source)
            await ask("held excluded",3,375,second)
            await change(c,"confirm")
            await change(c,"rate",5)
            await ask("month",1,625,source)
            await ask("completed count",2,2,second)
            await ask("all earnings",3,1000,third)
            await ask("mean rating",4,4.5,source)
            state=dict(user=c,offer=None)
            await ask("customer cost",5,1000,second)
        except Exception as exc:
            record("exception",source,"",type(exc).__name__,str(getattr(getattr(exc,"response",None),"status_code",getattr(exc,"detail",""))),False)
    await m.dispatcher.close()
    await http.aclose()
    await m.store.close()
    return bool(failed)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(asyncio.run(run(tmp)))
