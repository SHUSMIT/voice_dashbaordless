"""Independent negotiations across both providers and all demo customers, no network."""
import asyncio
import json
import os
from pathlib import Path
import tempfile


async def exercise(m, voice):
    async def change(actor, action, candidate="", revision=0, amount=None):
        return await m.change_booking(actor, job["id"], m.DemoAction(
            action=action, candidate=candidate, revision=revision, amount=amount))

    async def blocked(*args):
        try:
            await change(*args)
        except m.HTTPException as exc:
            assert exc.status_code in (403,404,409)
        else:
            raise AssertionError(args)

    async def read():
        return (await m.store.select("demo_bookings", {"id":job["id"]}))[0]

    count=0
    for customer in ("alex","mia","chris"):
        for first,second in (("sam","jordan"),("jordan","sam")):
            for ending in ("cancel","match","select","race","reject","tie"):
                job=await m.submit_request(customer,m.DemoRequest(
                    title="Cleaning",area="Boston",scheduled=m.new_id(),pay=100))
                await change(first,"counter",amount=160)
                untouched=m.booking_view(await read(),second)
                assert untouched["pay"]==100 and untouched["bids"]=="[]"
                assert first not in json.dumps(untouched) and "threads" not in untouched
                if ending=="match":
                    result=await change(second,"accept")
                    assert result["pay"]==100 and result["provider"]==second
                    assert m.booking_view(await read(),first) is None
                    await blocked(customer,"accept",first,1)
                    count+=1
                    continue
                price=160 if ending=="tie" else 125
                await change(second,"counter",amount=price)
                await blocked(customer,"accept","",1)
                await blocked(first,"accept",second,1)
                # Reopen SQLite with the two private offers still outstanding.
                m.store=type(m.store)(m.store.path)
                row=await read()
                offers=m.booking_view(row,customer)["offers"]
                assert [o["price"] for o in offers]==[price,160]
                assert m.booking_view(row,first)["bids"]=="[160]"
                assert m.booking_view(row,second)["bids"]==json.dumps([price])
                if ending=="tie":
                    assert (await change(customer,"accept",second,1))["provider"]==second
                elif ending=="reject":
                    await change(customer,"decline",second,1)
                    await blocked(second,"accept")
                    await blocked(customer,"accept",second,1)
                    assert (await read())["provider"]==""
                    await change(customer,"decline",first,1)
                    assert not await m.store.select("demo_bookings",{"id":job["id"]})
                else:
                    await change(customer,"counter",second,1,105)
                    await blocked(customer,"counter",first,1,115)
                    assert (await voice.pending(first))["bids"]=="[160, 105]"
                    assert (await voice.pending(second))["bids"]=="[125, 105]"
                    if ending=="race":
                        results=await asyncio.gather(change(first,"accept",first,2),
                            change(second,"accept",second,2),return_exceptions=True)
                        assert sum(isinstance(x,dict) for x in results)==1
                        assert sum(isinstance(x,m.HTTPException) and x.status_code==409 for x in results)==1
                        row=await read()
                        assert row["pay"]==105
                    elif ending=="cancel":
                        await change(customer,"cancel")
                        await blocked(first,"accept",first,2)
                        await blocked(second,"accept",second,2)
                        assert not await m.store.select("demo_bookings",{"id":job["id"]})
                    else:
                        await change(first,"counter",first,2,145)
                        await change(second,"counter",second,2,120)
                        await blocked(customer,"accept",first,1)
                        await blocked(customer,"counter",second,3,110)
                        chosen=await change(customer,"accept",second,3)
                        assert chosen["pay"]==120 and chosen["provider"]==second
                        assert m.booking_view(await read(),first) is None
                count+=1
    print("PASS",count,"two-provider scenarios including ties, races and restart")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DB_PATH=str(Path(tmp)/"offers.db"),MODE="sim",VOICE_GATEWAY_URL="")
        import main, voice_gateway
        asyncio.run(exercise(main,voice_gateway))
