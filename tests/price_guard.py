"""Regression checks for amount drift, ambiguous confirmation and read-only questions."""
import asyncio
import os
import tempfile
from unittest.mock import AsyncMock, patch
from tests.cross_language import CASES, QUERIES
from booking_text import stated_price


async def run(tmp):
    os.environ.update(MODE="sim",DB_PATH=tmp+"/test.db",SARVAM_API_KEY="",
                      KAAMCALL_TEST_FIXTURES="1",VOICE_GATEWAY_URL="",PHONE_CALLBACKS="false")
    import main as m,voice_gateway as v,sarvam
    for lang,phrases in CASES.items():
        assert [stated_price(s) for s in (phrases[4],phrases[5],QUERIES[lang][0])]==[500,750,625]
        j=await m.submit_request("alex",m.DemoRequest(title="Repair",area="Delhi",scheduled="Friday",pay=500))
        state=dict(user="jordan",offer=m.booking_view(j,"jordan"))
        with patch.object(v,"negotiation_intent",AsyncMock(return_value=("counter",500))):
            state["original_reply"]=phrases[5]
            await v.turn(state,"I want 500 rupees.")
            assert state["quote"]==750
        await v.spoken_turn(state,phrases[3],lang)
        assert not state.get("quote")
        with patch.object(v,"negotiation_intent",AsyncMock(return_value=("accept",None))):
            state["original_reply"]=phrases[4].replace("500","625")
            assert "Nothing changed" in await v.turn(state,"I accept.")
            assert "Say yes to book" in await v.spoken_turn(state,"yes","en")
            assert "0 rupees" in await v.spoken_turn(state,"What are my total earnings?","en")
            await v.spoken_turn(state,"yes","en")
        row=(await m.store.select("demo_bookings",{"id":j["id"]}))[0]
        assert row["status"]=="Requested" and row["bids"]=="[]"
    with patch.object(sarvam,"translate",AsyncMock(return_value="9000 रुपये")):
        assert await sarvam.localize_reply(None,"900 rupees","hi")=="900 rupees"
    with patch.object(sarvam,"transcribe",AsyncMock(return_value=("ਹਾਂ, ਖਾਤਰੀ ਕਰੋ।","pa"))), \
         patch.object(sarvam,"synthesize",AsyncMock(return_value=b"wav")) as synth, \
         patch.object(sarvam,"localize_reply",AsyncMock(side_effect=lambda h,t,l:t)):
        import base64
        ws=AsyncMock()
        ws.receive_json.return_value=dict(mime="audio/wav",data=base64.b64encode(b"data").decode())
        m.demo_sessions["test"]=("jordan",999999999)
        state=dict(user="jordan",offer=m.booking_view(j,"jordan"),intro="Review",lang="gu",
                   session_token="test",quote=750,quote_scope=(j["id"],"",(),500))
        await v.conversation(ws,state)
        assert synth.await_count==2 and synth.await_args.args[2]=="gu" and "saved" in state["done"]
    with patch.object(sarvam,"transcribe",AsyncMock(side_effect=[("","pa"),("ਹਾਂ","pa")])), \
         patch.object(sarvam,"synthesize",AsyncMock(return_value=b"wav")), \
         patch.object(sarvam,"localize_reply",AsyncMock(side_effect=lambda h,t,l:t)):
        ws.reset_mock()
        m.demo_sessions["test"]=("alex",999999999)
        draft=m.DemoRequest(title="Fix fan",area="Delhi",scheduled="Tomorrow 4 PM",pay=600)
        state=dict(user="alex",intro="Fix fan for 600 rupees.",lang="pa",draft=draft,session_token="test")
        await v.conversation(ws,state)
        assert "600 rupees" in ws.send_json.await_args_list[1].args[0]["text"]
        assert "Request saved" in state["done"]
    wrong=draft.model_copy(update={"title":"get a bath done"})
    for first,second in [("ਪੱਖਾ ਠੀਕ ਕਰਵਾਉਣਾ ਹੈ।",""),("","ਪੱਖਾ ਠੀਕ ਕਰਵਾਉਣਾ ਹੈ।")]:
        state=dict(original_reply=first,draft=wrong,slots={"title":wrong.title,"pay":600})
        assert not v.task_readback(state,second) and not state["draft"] and state["slots"]=={"pay":600}
    assert v.task_readback(dict(original_reply="ਪੱਖਾ ਠੀਕ ਕਰਵਾਉਣਾ ਹੈ।",draft=draft),"")
    drain=draft.model_copy(update={"title":"Repair the drain"})
    for first,second in [("नाळ दुरुस्त करायचा आहे","नाळ दुरुस्त करायचा आहे"),("","नळ दुरुस्त करायचा आहे")]:
        state=dict(original_reply=first,draft=drain,slots={"title":drain.title,"pay":600})
        assert not v.task_readback(state,second)
        assert state["draft"] is None and state["slots"]=={"pay":600}
    for title in ("Repair tap","Fix the faucet"):
        state=dict(original_reply="नळ दुरुस्त करायचा आहे",draft=draft.model_copy(update={"title":title}))
        assert v.task_readback(state,"")
    await m.BRAIN.http.aclose()
    await m.store.close()
    print("PASS 11-language price, consent and account query checks")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(tmp))
