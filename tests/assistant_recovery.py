"""Recover a truncated model response without mutating bookings."""
import os
import tempfile
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient


def test(tmp):
    os.environ.update(MODE="sim", DB_PATH=tmp+"/recovery.db",SARVAM_API_KEY="fake",KAAMCALL_TEST_FIXTURES="1",
                      PHONE_CALLBACKS="false",DISPATCH_PASSCODE="")
    import main
    with TestClient(main.app) as client:
        token=client.post("/api/demo/login",json={"username":"alex"}).json()["token"]
        client.headers.update({"X-KaamCall-Session":token})
        request=dict(messages=["Please repair a fan in Jaipur tomorrow for 600 rupees."],month="2026-12")
        broken={"choices":[{"message":{"content":'{"answer":"unfinished'}}]}
        good={"choices":[{"message":{"content":'{"answer":"Please check the price.","action":"book","draft":{"title":"Fan repair"}}'}}]}
        route="/api/demo/assistant/ask"
        with patch.object(main.sarvam,"post",side_effect=[broken,good]) as mock:
            result=client.post(route,json=request)
            assert result.status_code==200 and result.json()["draft"]["pay"]==600 and mock.await_count==2
        from tests.language_matrix import CASES
        import languages
        for code, phrases in CASES.items():
            assert languages.command(phrases[2])=="yes" and languages.command(phrases[3])=="cancel"
            assert languages.written_language(phrases[0])==code
            assert not languages.command(phrases[2]+" if you change the price")
        with patch.object(main.sarvam,"post",return_value=broken):
            assert client.post(route,json=request).status_code==503
        with patch.object(main.sarvam,"post",side_effect=httpx.ReadTimeout("synthetic")):
            assert client.post(route,json=request).status_code==503
        assert client.get("/api/demo").json()==[]
    print("PASS incomplete JSON, recovery, timeout, no unapproved booking")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test(tmp)
