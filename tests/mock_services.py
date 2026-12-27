"""Stand-ins for Sarvam and Twilio so the whole flow can be tested offline.

Run:  uvicorn tests.mock_services:app --port 9100
"""
import json
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse, Response

app = FastAPI()
TWILIO_CALLS: list[dict] = []


def sse(chunks):
    async def gen():
        for c in chunks:
            yield f"data: {json.dumps(c)}\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


def delta(**d):
    return {"choices": [{"index": 0, "delta": d}]}


@app.post("/v2/chat/completions")
async def chat(request: Request):
    body = await request.json()
    msgs = body["messages"]
    last = msgs[-1]
    if last["role"] == "tool":
        word = "Booked" if "Booked" in last["content"] else "Okay"
        text = "Great, you are booked. Thank you, goodbye!" if word == "Booked" else "No problem. Thank you, goodbye!"
        return sse([delta(content=text[:12]), delta(content=text[12:])])
    said = last["content"].lower()
    if any(w in said for w in ("haan", "yes", "ok", "accept")):
        return sse([
            delta(tool_calls=[{"index": 0, "id": "call_1", "type": "function", "function": {"name": "accept_job", "arguments": ""}}]),
            delta(tool_calls=[{"index": 0, "function": {"arguments": "{}"}}]),
        ])
    if any(w in said for w in ("no", "nahi", "busy")):
        return sse([
            delta(tool_calls=[{"index": 0, "id": "call_2", "type": "function", "function": {"name": "decline_job", "arguments": '{"reas'}}]),
            delta(tool_calls=[{"index": 0, "function": {"arguments": 'on": "busy"}'}}]),
        ])
    if "hindi" in said:
        return sse([delta(content="नमस्ते!")])
    return sse([delta(content="It is a **short** job. "), delta(content="Can you take it?")])


@app.post("/2010-04-01/Accounts/{sid}/Calls.json")
async def calls(sid: str, request: Request):
    from urllib.parse import parse_qs
    form = {k: v for k, v in parse_qs((await request.body()).decode()).items()}
    TWILIO_CALLS.append(form)
    return JSONResponse({"sid": f"CA{len(TWILIO_CALLS):032d}"}, status_code=201)


@app.get("/_calls")
async def seen():
    return TWILIO_CALLS


@app.post("/v2/systemone")
async def acceptance():
    return {"answers":{"accept":{"noul":0.99}}}

@app.post("/text-to-speech")
async def synthesis():
    return {"audios":["////"]}

@app.post("/speech-to-text")
async def recognition():
    return {"transcript":"I am busy","language_code":"en-IN"}
