"""End-to-end check with no real services.

Starts a fake Sarvam/Twilio, then runs the app twice:
  1. test mode  (simulated calls, driven over HTTP like curl would)
  2. live mode  (fake Twilio REST, real Media Stream WebSocket messages)

Run from the project folder:  python tests/smoke_test.py
"""
import asyncio, json, os, subprocess, sys, time, tempfile
import httpx, websockets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PY = sys.executable
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {extra}" if extra and not cond else ""))
    if not cond:
        fails.append(name)


def start(args, env=None):
    return subprocess.Popen([PY, "-m", "uvicorn", *args, "--log-level", "warning"], cwd=ROOT,
                            env={**os.environ, **(env or {})}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait(url):
    for _ in range(60):
        try:
            httpx.get(url, timeout=1); return
        except Exception:
            time.sleep(0.25)
    raise SystemExit(f"{url} did not start")


JOB = {"title": "Leaky sink", "trade": "plumber", "area": "Indiranagar", "pay": 500, "when": "today at 4 PM", "customer": "Mr Verma"}


def test_mode(base):
    c = httpx.Client(base_url=base, timeout=10)
    j = c.post("/api/jobs", json=JOB).json()
    check("test: job starts calling first worker", j["status"] == "calling" and j["attempts"][0]["worker_name"] == "Ramesh")
    r = c.post("/api/sim/latest/say", json={"text": "kitna door hai"}).json()
    check("test: agent answers a question with no tool call", r["agent_says"] and not r["tools_called"])
    r = c.post("/api/sim/latest/say", params={"text": "nahi busy hoon"}).json()
    check("test: decline cascades to next worker", r["tools_called"][0]["tool"] == "decline_job" and r["next_call"])
    r = c.post("/api/sim/latest/say", json={"text": "please speak Hindi"}).json()
    check("test: Hindi preference", r["language"]=="hi")
    r = c.post("/api/sim/latest/hangup", params={"outcome": "no_answer"}).json()
    check("test: no answer cascades again", r["job_status"] == "calling")
    r = c.post("/api/sim/latest/say", json={"text": "haan ok"}).json()
    check("test: accept books the job", r["job_status"] == "booked" and r["call_ended"])
    d = c.get(f"/api/jobs/{j['id']}").json()
    check("test: three workers tried, transcript stored", len(d["attempts"]) == 3 and len(d["messages"]) > 8)
    check("test: phone numbers are masked", "•" in d["attempts"][0]["worker_phone"])
    check("test: dashboard served", "KaamCall" in c.get("/").text)
    check("test: bad number rejected", c.post("/api/jobs", json={**JOB, "numbers": ["12345"]}).status_code == 400)


async def live_mode(base, ws_base, mock):
    c = httpx.Client(base_url=base, timeout=10)
    j = c.post("/api/jobs", json={**JOB, "numbers": ["+1 415 555 0123", "+91 98765 43210"], "lang": "hi"}).json()
    await asyncio.sleep(1.0)
    calls = httpx.get(mock + "/_calls").json()
    check("live: Twilio call placed to first number", len(calls) == 1 and calls[0]["To"] == ["+14155550123"])
    url = calls[0]["Url"][0]
    aid = url.split("a=")[1].split("&")[0]
    xml = httpx.post(url).text
    check("live: raw audio only", "<Stream " in xml and "<Say" not in xml)
    check("live: forged TwiML request refused", httpx.post(base + "/twiml?a=" + aid + "&s=bad").status_code == 403)

    sig = url.split("s=")[1]
    sent = []
    async with websockets.connect(ws_base + "/ws") as ws:
        await ws.send(json.dumps(dict(event="start",start=dict(streamSid="MZ1",callSid="CA"+str(1).zfill(32),customParameters=dict(a=aid,s=sig)))))
        for i in range(2):
            audio=json.loads(await asyncio.wait_for(ws.recv(),8))
            check("live: speech audio",audio["event"]=="media")
            mark=json.loads(await ws.recv())
            await ws.send(json.dumps(mark))
            if not i:
                import base64
                data=base64.b64encode(bytes(4000)).decode()
                await ws.send(json.dumps(dict(event="media",media=dict(payload=data))))
                await ws.send(json.dumps(dict(event="media",media=dict(payload=base64.b64encode(bytes([255])*7200).decode()))))
        await asyncio.wait_for(ws.wait_closed(),8)
        check("live: call ended after goodbye", ws.close_code==1000)
    await asyncio.sleep(1.0)
    calls = httpx.get(mock + "/_calls").json()
    check("live: cascade placed second call", len(calls) == 2 and calls[1]["To"] == ["+919876543210"], str(calls[-1:]))

    # second worker: bad websocket signature is refused, status callback marks no answer
    aid2 = calls[1]["Url"][0].split("a=")[1].split("&")[0]
    sig2 = calls[1]["Url"][0].split("s=")[1]
    async with websockets.connect(ws_base + "/ws") as ws:
        await ws.send(json.dumps(dict(event="start",start=dict(streamSid="MZ2",callSid="CA2",customParameters={"a":aid2,"s":"forged"}))))
        try:
            await asyncio.wait_for(ws.recv(), 3)
        except Exception:
            pass
    r = httpx.post(f"{base}/twilio/status?a={aid2}&s={sig2}", content="CallStatus=no-answer")
    check("live: status callback accepted", r.status_code == 204)
    await asyncio.sleep(0.5)
    d = c.get(f"/api/jobs/{j['id']}").json()
    check("live: job unfilled after all numbers tried", d["status"] == "unfilled", d["status"])
    check("live: sim endpoints disabled in live mode", c.post("/api/sim/latest/say", json={"text": "hi"}).status_code == 403)


def main():
    procs = []
    try:
        procs.append(start(["tests.mock_services:app", "--port", "9100"]))
        wait("http://127.0.0.1:9100/_calls")
        common = {"KAAMCALL_TEST_FIXTURES":"1","SARVAM_API_KEY": "x", "SARVAM_BASE_URL": "http://127.0.0.1:9100"}
        d = tempfile.mkdtemp()
        procs.append(start(["main:app", "--port", "8000"], {**common, "DB_PATH": f"{d}/a.db", "MODE": "sim"}))
        wait("http://127.0.0.1:8000/health")
        test_mode("http://127.0.0.1:8000")
        procs.append(start(["main:app", "--port", "8001"], {
            **common, "DB_PATH": f"{d}/b.db", "MODE": "live", "TWILIO_ACCOUNT_SID": "ACtest", "TWILIO_AUTH_TOKEN": "tok",
            "TWILIO_PHONE_NUMBER": "+14155550000", "PUBLIC_URL": "http://127.0.0.1:8001", "TWILIO_API_BASE": "http://127.0.0.1:9100",
            "SILENCE_SECONDS": "3"}))
        wait("http://127.0.0.1:8001/health")
        asyncio.run(live_mode("http://127.0.0.1:8001", "ws://127.0.0.1:8001", "http://127.0.0.1:9100"))
    finally:
        for p in procs:
            p.terminate()
    print("\nALL PASSED" if not fails else f"\n{len(fails)} FAILED: {fails}")
    sys.exit(1 if fails else 0)


main()
