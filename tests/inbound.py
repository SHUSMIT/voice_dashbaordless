"""Inbound integration with signed fixtures, optional real Sarvam, no PSTN calls."""
import asyncio, os, tempfile, sys, gc, pathlib, httpx, xml.etree.ElementTree as ET
from twilio.request_validator import RequestValidator
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
tmp=tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=tmp.name+'/phone.db',MODE='sim',VOICE_GATEWAY_URL='https://test.invalid',TWILIO_AUTH_TOKEN='test',TWILIO_ACCOUNT_SID='ACtest',TWILIO_PHONE_NUMBER='+14155550198',TWILIO_API_BASE='http://127.0.0.1:1')
import main, voice_gateway as v

async def run():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=v.gateway),base_url=v.base) as client, httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url='http://localhost',headers={'origin':'http://localhost'}) as web:
        async def post(phone,path='/incoming',**extra):
            fields=dict(AccountSid='ACtest',CallSid='CA123',From=phone,To='+14155550198',Direction='inbound',**extra)
            sig=RequestValidator('test').compute_signature(v.base+path,fields)
            return (await client.post(path,data=fields,headers={'X-Twilio-Signature':sig})).raise_for_status().text
        assert (await client.post('/incoming')).status_code==403
        india='+919876543210'
        usa='+14155550123'
        from unittest.mock import Mock, patch
        with patch.object(main.BRAIN.http, "post") as model:
            response = model.return_value = Mock()
            for content in ('null', '{"name":', '{"name":["Maya"],"role":"customer"}'):
                response.json.return_value = {"choices":[{"message":{"content":content}}]}
                state = {}
                assert "?" in await v.onboard(state,"I need help",False)
                assert "account" not in state
            response.json.return_value = {"choices":[{"message":{"content":
                '{"name":"Maya","role":"customer","address":{"city":"Delhi"},"pay":500}'}}]}
            assert "Register" in await v.onboard(state,"Maya in Delhi",False)
            assert state["account"]["address"]=="Delhi" and state["task"]["pay"]==500
        from datetime import datetime, timezone
        import dashboard_otp as otp
        replies=[dict(status='pending',sid='VEtest',date_created=datetime.now(timezone.utc).isoformat()),
                 dict(status='approved',sid='VEtest',to=usa)]
        with patch.object(otp,'verify_api',side_effect=replies) as verify:
            pair=(await web.post('/api/demo/account/code',json=dict(phone=usa,role='provider',name='Sara',address='Austin',service='Plumbing'))).json()
            assert '<Stream' in await post(usa)
            assert '<Stream' in await post(india)
            assert verify.await_count==1
            login=(await web.post('/api/demo/account/verify',json={'ticket':pair['ticket'],'code':'012345'})).json()
        web.headers['Authorization']='Bearer '+login['token']
        uid=login['username']
        assert (await web.post('/api/demo/login',json={'username':uid})).status_code in (401,422)
        for enabled in (True,False):
            assert (await web.post('/api/demo/account/calls',json={'enabled':enabled})).status_code==200
            assert (await web.get('/api/demo/account/me')).json()['receive']==enabled
        async def state(phone):
            key=ET.fromstring(await post(phone)).find('.//Parameter').get('value')
            return v.sessions.pop(key)
        assert (await state(usa))['user']==uid
        st=await state(india)
        assert st['onboarding']
        print('PASS signed India/US voice routes, pairing, isolation and preferences')
        if '--sarvam' in sys.argv:
            for text in ['My name is Raj, I live in Austin and need a plumber to fix my sink on Friday at 4 PM for 120 rupees.','Yes','No','Yes']:
                print(await v.turn(st,text))
            rows=(await web.get('/api/demo')).json()
            assert len(rows)==1 and rows[0]['pay']==120
            assert (await state(india))['user']==st['user']
            u=await state(usa)
            print(await v.turn(u,'Any jobs?'))
            assert u["offer"]["pay"]==120
            print(await v.turn(u,'My price is 140 rupees'))
            print(await v.turn(u,'Yes'))
            returning=await state(india)
            assert returning['offer']['status']=='Negotiating'
            print(await v.turn(returning,'I accept'))
            assert (await web.get('/api/demo')).json()[0]['pay']==140
            print('PASS returning caller, Sarvam registration, negotiation and assignment')
            customer='+12125550122'
            provider='+12125550123'
            async def talk(number,*phrases):
                session=await state(number)
                for line in phrases:
                    answer=await v.turn(session,line)
                    print(answer,flush=True)
                return session
            c=await talk(customer,'My name is Chris. I live in New York. I need my room cleaned on Friday at 3 PM for 50 rupees.','Yes','No','Yes')
            assert c.get('done','').startswith('Request saved')
            p=await talk(provider,'My name is Sam. I am a service provider offering home cleaning in New York.','Yes','No','What jobs are available?')
            assert p['offer']['customer']==c['user']
            await v.turn(p,'I can do it for 65 rupees.')
            assert 'saved' in await v.turn(p,'Yes')
            await talk(customer,'I accept.')
            await talk(provider,'Start work','Yes')
            await talk(provider,'Finish work','Yes')
            row=(await main.store.select('demo_bookings',{'customer':c['user']}))[0]
            assert row['provider']==p['user'] and row['pay']==65 and row['status']=='Completed'
            await talk(provider,'What are my earnings this month?')
            print('PASS two US voice signups, booking, negotiation, assignment and completion')
        await asyncio.sleep(.1)
asyncio.run(run())
gc.collect()
tmp.cleanup()
