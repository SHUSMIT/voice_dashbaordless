"""Live upload test with generated sample documents and a throwaway account."""
import logging
import os
import tempfile

import pymupdf
from fastapi.testclient import TestClient


def run(tmp):
    logging.disable(logging.WARNING)
    os.environ.update(DB_PATH=tmp+"/card.db", MODE="sim", KAAMCALL_TEST_FIXTURES="1",
                      DISPATCH_PASSCODE="", PHONE_CALLBACKS="false", VOICE_GATEWAY_URL="",
                      TWILIO_ACCOUNT_SID="", TWILIO_AUTH_TOKEN="")
    import main
    doc=pymupdf.open()
    page=doc.new_page(width=520,height=360)
    page.insert_text((40,60),"Home service request",fontsize=24)
    page.insert_text((40,120),"Task   Repair a leaking kitchen tap\nLocation   Jaipur\nSchedule   Friday at 4 PM\nBudget   INR 650",fontsize=18,lineheight=1.7)
    pixels=page.get_pixmap(matrix=pymupdf.Matrix(2,2))
    files={"application/pdf":doc.tobytes(),"image/png":pixels.tobytes(),"image/jpeg":pixels.tobytes("jpg")}
    with TestClient(main.app) as web:
        path="/api/demo/assistant/job-card"
        assert web.post(path).status_code==401
        token=web.post("/api/demo/login",json={"username":"alex"}).json()["token"]
        web.headers.update({"X-KaamCall-Session":token})
        for mime,raw in files.items():
            response=web.post(path,headers={"Content-Type":mime},content=raw)
            print(mime,response.status_code,response.text[:250],flush=True)
            text=response.raise_for_status().json()["text"].lower()
            assert all(field in text for field in ("tap","jaipur","friday","4","650"))
            assert web.get("/api/demo").json()==[]
        assert web.post(path,headers={"Content-Type":"text/plain"},content=b"test").status_code==415


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(tmp)
