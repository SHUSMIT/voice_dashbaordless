"""Customer ceilings, independent offers and concurrency. No external services."""
import asyncio, os, tempfile
from unittest.mock import AsyncMock, Mock, patch


async def run():
    import main as m
    import voice_gateway as v
    m.queue_calls=Mock()
    async def new(slot):
        return (await m.submit_request("alex",m.DemoRequest(title="Cleaning",area="Austin",scheduled=slot,pay=100)))["id"]
    async def bid(job,who,amount,revision=0,candidate=""):
        return await m.change_booking(who,job,m.DemoAction(action="counter",amount=amount,
                                      candidate=candidate,revision=revision))
    async def pair(slot,a=175,b=130):
        job=await new(slot)
        await bid(job,"sam",a)
        await bid(job,"jordan",b)
        return job
    async def row(job):
        return (await m.store.select("demo_bookings",{"id":job}))[0]
    unrelated=await pair("other",60,50)
    for ceiling in [115,130,150,180]:
        job=await pair(str(ceiling))
        result=await bid(job,"alex",ceiling,1,"sam")
        if ceiling<130:
            assert result["status"]=="Negotiating" and all(o["prices"][-1]==115 for o in result["offers"])
        else:
            assert (result["provider"],result["pay"])==("jordan",130)
    assert (await row(unrelated))["status"]=="Negotiating"
    job=await pair("tie",140,140)
    assert (await bid(job,"alex",180,1,"jordan"))["provider"]=="sam"
    job=await pair("busy")
    other=await new("busy")
    await m.change_booking("jordan",other,m.DemoAction(action="accept",revision=0))
    assert (await bid(job,"alex",180,1,"jordan"))["provider"]=="sam"
    job=await pair("concurrent")
    m.queue_calls.reset_mock()
    results=await asyncio.gather(*(bid(job,"alex",180,1,"sam") for _ in range(8)),return_exceptions=True)
    assert sum(isinstance(r,dict) for r in results)==1 and m.queue_calls.call_count==1
    job=await pair("voice")
    state=dict(user="alex",offer=m.booking_view(await row(job),"alex"))
    with patch.object(v,"negotiation_intent",AsyncMock(side_effect=[("counter",180),("affirm",None)])):
        assert "lowest" in await v.turn(state,"I can pay 180")
        assert (await row(job))["status"]=="Negotiating"
        assert "130 rupees" in await v.turn(state,"yes")
    assert (await row(job))["provider"]=="jordan"
    print("PASS budgets, job isolation, ties, busy providers, concurrent bids and voice confirmation")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(MODE="sim",DB_PATH=tmp+"/test.db",SARVAM_API_KEY="",
                          VOICE_GATEWAY_URL="",TWILIO_API_BASE="http://127.0.0.1:1")
        asyncio.run(run())
