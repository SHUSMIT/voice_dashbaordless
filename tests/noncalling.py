"""Run non-dialing tests with throwaway state and no external credentials."""
import os,sys,subprocess,tempfile,time
from pathlib import Path

server="price_guard voice_account feedback_cases voice_details phone_transport inbound dashboard_login call_overlap late_login negotiation offer_matrix booking_submission bid_ceiling contention_audit smoke_test".split()
browser="controls dashboard demo_browser five demo_roles".split()

def run():
    failures=[]
    with tempfile.TemporaryDirectory() as scratch:
        env=dict(os.environ,KAAMCALL_TEST_FIXTURES="1",MODE="sim",DB_PATH=str(Path(scratch)/"empty.db"),
                 TWILIO_API_BASE="http://127.0.0.1:1",TWILIO_ACCOUNT_SID="ACtest",
                 TWILIO_AUTH_TOKEN="test",TWILIO_PHONE_NUMBER="+14155550000",
                 PHONE_CALLBACKS="false",SARVAM_API_KEY="",VOICE_GATEWAY_URL="",PUBLIC_URL="",
                 TEMP=scratch,PYTHONIOENCODING="utf8")
        for name in server+([] if "--server" in sys.argv else browser):
            start=time.monotonic()
            result=subprocess.run([sys.executable,"-m","tests."+name],env=env,
                                  capture_output=True,text=True,encoding="utf8",errors="replace")
            print("FAIL" if result.returncode else "PASS",name,round(time.monotonic()-start,1),flush=True)
            if result.returncode:
                print(result.stdout[-550:],result.stderr[-900:],flush=True)
                failures.append(name)
    return bool(failures)

if __name__=="__main__":
    sys.exit(run())
