import asyncio, tempfile, os, sys, pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
tmp=tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=tmp.name+'/test.db',MODE='sim',VOICE_GATEWAY_URL='')
import main as m
import voice_gateway as v
from unittest.mock import AsyncMock,patch

async def run():
    async def new():
        return await m.submit_request('alex',m.DemoRequest(title='Repair',scheduled=m.new_id(),area='Boston',pay=100))
    async def respond(u,j,a,price=None,revision=None,blocked=False):
        try:
            result=await m.change_booking(u,j['id'],m.DemoAction(action=a,amount=price,revision=revision))
        except m.HTTPException:
            if blocked:return
            raise
        assert not blocked
        return result
    for step in range(1,4):
        for decision in ('accept','decline'):
            j=await new()
            for n in range(step):
                j=await respond(['jordan','alex','jordan'][n],j,'counter',[150,120,135][n],n)
                assert j['status']=='Negotiating' and not j['provider']
                assert (await v.pending(j['customer'] if n%2==0 else j['candidate']))['id']==j['id']
                await respond('sam',j,'accept',revision=n+1,blocked=True)
                await respond('mia',j,'accept',revision=n+1,blocked=True)
            user='alex' if step%2 else 'jordan'
            await respond(user,j,'accept',revision=step-1,blocked=True)
            if step==3: await respond(user,j,'counter',145,step,True)
            result=await respond(user,j,decision,revision=step)
            if decision=='accept':assert result['provider']=='jordan' and result['pay']==[150,120,135][step-1]
            else:assert not result['provider'] and result['status']=='Declined'
    j=await new()
    for user,amount in [('jordan',150),('alex',120),('jordan',135)]:
        state=dict(user=user,offer=j)
        assert 'confirm' in await v.turn(state,f'Can we do ?{amount}?')
        assert 'saved' in await v.turn(state,'Yes.')
        j=(await m.store.select('demo_bookings',{'id':j['id']}))[0]
    state=dict(user='alex',offer=j)
    assert 'Booked' in await v.turn(state,'I accept.')
    j=await new()
    j=await respond('jordan',j,'counter',145,0)
    sam=next(r for r in await v.available('sam') if r['id']==j['id'])
    assert sam['bids']=='[]' and sam['candidate']=='' and sam['pay']==100 and 'threads' not in sam
    await respond('sam',j,'counter',115,0)
    offer=await v.pending('alex')
    assert offer['candidate']=='sam' and '115' in v.pitch(offer)
    state=dict(user='alex',offer=offer)
    await v.turn(state,'I can do 105 rupees')
    assert 'saved' in await v.turn(state,'Yes')
    assert (await v.pending('sam'))['bids']=='[115, 105]'
    assert (await v.pending('jordan'))['bids']=='[145, 105]'
    state=dict(user='alex',offer=offer)
    assert 'all offers' in await v.turn(state,'Cancel my request')
    assert 'removed' in await v.turn(state,'Yes')
    assert not await m.store.select('demo_bookings',{'id':j['id']})
    await respond('sam',j,'accept',revision=2,blocked=True)
    for confirmation in ('Yeah. To both.','To both.'):
        j=await new()
        await respond('sam',j,'counter',60,0)
        await respond('jordan',j,'counter',55,0)
        state=dict(user='alex',offer=await v.pending('alex'))
        assert '52 rupees' in await v.turn(state,'Counter offer of $52.')
        assert 'saved' in await v.turn(state,confirmation)
        for u,price in [('jordan',55),('sam',60)]:
            assert (await v.pending(u))['bids']==str([price,52])
            await respond(u,j,'decline',revision=2)
        final=await v.pending('alex')
        assert final['last_chance'] and '55 rupees' in v.pitch(final)
        assert not final['provider']
        await respond('alex',j,'counter',53,3,True)
        state=dict(user='alex',offer=final)
        assert 'Say yes to book' in await v.turn(state,'Yes')
        assert 'Booked' in await v.turn(state,'Confirm booking')
        row=(await m.store.select('demo_bookings',{'id':j['id']}))[0]
        assert row['provider']=='jordan' and row['pay']==55
    j=await new()
    await respond('jordan',j,'counter',140,0)
    results=await asyncio.gather(respond('alex',j,'accept',revision=1),
                                 respond('sam',j,'accept',revision=0),return_exceptions=True)
    assert sum(isinstance(r,dict) and r['status']=='Assigned' for r in results)==1
    assert sum(isinstance(r,m.HTTPException) and r.status_code==409 for r in results)==1
    j=await new()
    await respond('sam',j,'counter',100,0,blocked=True)
    result=await respond('sam',j,'accept',revision=0)
    assert result['status']=='Assigned' and result['provider']=='sam'
    await respond('sam',j,'start')
    completed=await respond('sam',j,'finish')
    assert completed['status']=='Completed' and completed['completed_at']
    feedback=dict(user='alex',offer=completed)
    assert 'on hold' in await v.turn(feedback,"It hasn’t been completed yet.")
    await respond('sam',j,'confirm',blocked=True)
    await respond('sam',j,'finish',blocked=True)
    held=await v.pending('alex',self_call=True)
    assert held['status']=='On hold' and not held['completed_at']
    assert 'remains on hold' in await v.turn(dict(user='alex',offer=held),"It's not finished")
    call=dict(user='alex',offer=held)
    assert 'Completion confirmed' in await v.turn(call,"Confirm completion")
    assert '4 stars' in await v.turn(call,"Four out of five stars")
    saved=(await m.store.select('demo_bookings',{'id':j['id']}))[0]
    assert saved['status']=='Completed' and saved['rating']==4 and saved['completed_at']
    await respond('alex',j,'hold',blocked=True)
    assert 'changed' in await v.turn(dict(user='alex',offer=completed),'Not completed')
    assert (await m.store.select('demo_bookings',{'id':j['id']}))[0]==saved
    print('PASS feedback, blocked provider release, customer call and star rating')
    print('PASS private voice offers, targeted negotiation, cancellation and simultaneous acceptance')
    async def cleaning(city,price):
        return await m.submit_request('alex',m.DemoRequest(title='House cleaning',area=city,scheduled='Friday noon',pay=price))
    old=await cleaning('New York',50)
    job=await cleaning('Austin',100)
    state=dict(user='jordan',offer=old)
    await v.turn(state,'75 rupees')
    assert 'Austin' in await v.turn(state,'next job')
    assert 'Say yes to book' in await v.turn(state,'yeah')
    assert 'Nothing booked' in await v.turn(state,'no')
    assert 'current price' in await v.turn(state,'100 rupees')
    assert '130 rupees' in await v.turn(state,'one hundred 30')
    assert 'saved' in await v.turn(state,'yes')
    async def read(user):
        row=(await m.store.select('demo_bookings',{'id':job['id']}))[0]
        return m.booking_view(row,user)
    state=dict(user='alex',offer=await read('alex'))
    assert '115 rupees' in await v.turn(state,'one hundred fifteen')
    assert 'saved' in await v.turn(state,'yes')
    state=dict(user='jordan',offer=await read('jordan'))
    assert 'Booked' not in await v.turn(state,'confirm booking')
    assert 'Nothing booked' in await v.turn(state,'no')
    assert "Booked" not in await v.turn(state,"I don't accept it")
    review=await v.turn(state,'yeah')
    assert 'Austin' in review and '115 rupees' in review
    assert (await read('jordan'))['status']=='Negotiating'
    assert 'Nothing booked' in await v.turn(state,'no')
    assert 'Booked' in await v.turn(state,'I accept it.')
    assert (await read('alex'))['pay']==115
    assert (await m.store.select('demo_bookings',{'id':old['id']}))[0]['status']=='Requested'
    print('PASS isolated $50 and $100 jobs, $130 to $115 with explicit confirmation')
    print('PASS 6 endings, stale and unauthorized replies, final limit, voice flow')
if '--live-model' in sys.argv:
    asyncio.run(run())
else:
    # Exercise state transitions without API calls. --live-model uses the same
    # utterances against Sarvam. Neither mode dials any phone numbers.
    affirm=('affirm',None)
    accept=('accept',None)
    no=('negative',None)
    replies=[]
    for amount in (150,120,135):
        replies.extend([('counter',amount),affirm])
    replies.extend([accept,('counter',105),affirm])
    replies.extend([('counter',52),affirm,affirm,affirm]*2)
    replies.extend([('counter',75),('next',None),affirm,no,('counter',100),
                    ('counter',130),affirm,('counter',115),affirm,affirm,no,no,affirm,no,accept])
    with patch.object(v,'negotiation_intent',AsyncMock(side_effect=replies)) as model:
        asyncio.run(run())
        assert model.await_count==len(replies)
import gc; gc.collect(); tmp.cleanup()
