"""Local Sarvam demo. No phone credentials or public tunnel required."""
import os
from pathlib import Path

import uvicorn

if __name__=="__main__":
    os.environ.update(MODE="sim",KAAMCALL_LOCAL="1",KAAMCALL_TEST_FIXTURES="0",
                      DB_PATH=str(Path(__file__).with_name("local-demo.db")),
                      TWILIO_ACCOUNT_SID="",TWILIO_AUTH_TOKEN="",TWILIO_PHONE_NUMBER="",
                      TWILIO_VERIFY_SERVICE_SID="",VOICE_GATEWAY_URL="",PHONE_CALLBACKS="false",
                      PUBLIC_URL="",DISPATCH_PASSCODE="",DASHBOARD_ORIGIN="")
    uvicorn.run("main:app",host="127.0.0.1",port=8017,log_level="warning")
