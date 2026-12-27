"""Exercise the same-browser call queue with no external calls."""
import asyncio, os, tempfile
from unittest.mock import AsyncMock, patch


async def check():
    import main as m, voice_gateway as v
    for phrase,value in [('Hundred and 15 rupees',115),('a hundred and fifteen',115),
                         ('one hundred 15',115),('two hundred fifty five',255),
                         ('$15.',15),('$53',53),('1 hundred and 5',105),
                         ('57 or 53',None),('one hundred and 115',None)]:
        assert v.spoken_price(phrase)==value,phrase
    job=await m.submit_request('mia',m.DemoRequest(title='Cleaning',area='Boston',scheduled='Friday',pay=50))
    def identity(user):
        return 'kaam_'+user+'_'+'a'*32+'_'+'b'*16
    with patch.object(m,'dial_browser',AsyncMock(return_value={'sid':'test'})) as dial:
        await v.start_call('mia',identity('mia'))
        running=next(iter(v.sessions.values()))
        queued=asyncio.create_task(v.start_call('jordan',identity('jordan'),job))
        await asyncio.sleep(.05)
        assert not queued.done() and dial.await_count==1
        await m.change_booking('sam',job['id'],m.DemoAction(action='accept'))
        running['ended'].set()
        try:
            await asyncio.wait_for(queued,4)
        except m.HTTPException as e:
            assert e.status_code==409
        else:
            raise AssertionError('Closed offer was dialed')
        assert dial.await_count==1
        assert not v.lines['jordan'].locked()
        assert not v.browser_lines['a'*32].locked()
    print('PASS spoken prices, shared browser exclusion, stale call suppression and unlock')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DB_PATH=tmp+'/test.db',VOICE_GATEWAY_URL='',MODE='sim')
        asyncio.run(check())
