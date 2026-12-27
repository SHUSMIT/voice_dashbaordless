"""Job lifecycle: pick a worker, call them, and cascade to the next one until the job is booked."""
import asyncio
import json
import logging

import httpx

import telephony
from agent import SimTransport, Session, greeting_text, LANG_NAME
from config import S
from store import is_demo_number, new_id, now

log = logging.getLogger("kaamcall.dispatch")

TERMINAL = {"accepted", "declined", "no_answer", "no_decision", "failed"}
REASON_TEXT = {
    "not_interested": "not interested", "busy": "busy", "too_far": "too far",
    "low_pay": "pay too low", "wrong_trade": "wrong trade", "call_later": "asked for a call later",
    "wrong_person": "wrong person", "other": "declined",
}


class Hub:
    """Fan-out of 'something changed' pings to dashboards over server-sent events."""

    def __init__(self):
        self.subs: set[asyncio.Queue] = set()

    async def publish(self, kind: str = "refresh"):
        for q in list(self.subs):
            if q.full():
                continue
            q.put_nowait(kind)

    async def stream(self):
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        self.subs.add(q)
        try:
            yield "retry: 3000\n\n"
            while True:
                try:
                    kind = await asyncio.wait_for(q.get(), 15)
                    yield f"event: {kind}\ndata: 1\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            self.subs.discard(q)


class Dispatcher:
    def __init__(self, store, hub: Hub):
        self.store, self.hub = store, hub
        self.http = httpx.AsyncClient(timeout=15)
        self.lock = asyncio.Lock()
        self.sessions: dict[str, Session] = {}
        self._bg: set[asyncio.Task] = set()

    async def close(self):
        await self.http.aclose()

    def spawn(self, coro):
        t = asyncio.create_task(coro)
        self._bg.add(t)
        t.add_done_callback(self._bg.discard)
        return t

    # ---- logging -----------------------------------------------------
    async def log(self, session: Session, role: str, text: str):
        await self.add_message(session.job["id"], session.attempt["id"], role, text)

    async def add_message(self, job_id, attempt_id, role, text):
        await self.store.insert("messages", {
            "id": new_id(), "job_id": job_id, "attempt_id": attempt_id,
            "role": role, "text": text, "created_at": now(),
        })
        await self.hub.publish()

    # ---- jobs --------------------------------------------------------
    async def create_job(self, data: dict, numbers: list[str]) -> dict:
        job = await self.store.insert("jobs", {
            "id": new_id(), "title": data["title"], "trade": data["trade"], "area": data["area"],
            "pay": data["pay"], "when_text": data["when_text"], "notes": data.get("notes", ""),
            "customer": data.get("customer", ""), "lang": data["lang"], "status": "queued",
            "worker_id": "", "worker_name": "", "test_numbers": json.dumps(numbers),
            "created_at": now(), "updated_at": now(),
        })
        await self.add_message(job["id"], "", "event", "Job posted. Looking for a worker.")
        if S.simulate:
            await self.start_next(job["id"])
        else:
            self.spawn(self.start_next(job["id"]))
        return job

    async def set_job(self, job_id: str, **patch) -> dict:
        patch["updated_at"] = now()
        rows = await self.store.update("jobs", {"id": job_id}, patch)
        await self.hub.publish()
        return rows[0]

    async def get_job(self, job_id: str) -> dict | None:
        rows = await self.store.select("jobs", {"id": job_id})
        return rows[0] if rows else None

    async def cancel_job(self, job_id: str):
        job = await self.get_job(job_id)
        if not job or job["status"] in ("booked", "cancelled", "unfilled"):
            return job
        await self.set_job(job_id, status="cancelled")
        for a in await self.store.select("attempts", {"job_id": job_id}):
            if a["status"] not in TERMINAL:
                await self.finish_attempt(a["id"], "no_decision", "Job cancelled", cascade=False)
                if a.get("call_sid") and not S.simulate:
                    try:
                        await telephony.hangup_call(self.http, a["call_sid"])
                    except Exception:
                        log.exception("hangup failed")
        await self.add_message(job_id, "", "event", "Job cancelled.")
        return await self.get_job(job_id)

    # ---- cascade -----------------------------------------------------
    async def _candidates(self, job: dict, tried: set[str]) -> list[dict]:
        numbers = json.loads(job.get("test_numbers") or "[]")
        if numbers:
            return [{"id": "", "name": "", "phone": n, "lang": job["lang"]} for n in numbers if n not in tried]
        trade = job["trade"].lower()
        workers = await self.store.select("workers", {"active": 1})
        out = [w for w in workers
               if (trade in ("any", "") or w["trade"].lower() == trade)
               and w["phone"] not in tried
               and (S.simulate or not is_demo_number(w["phone"]))]
        area = job["area"].lower()
        out.sort(key=lambda w: (0 if w["area"].lower() in area or area in w["area"].lower() else 1, w["name"]))
        return out

    async def start_next(self, job_id: str):
        job = await self.get_job(job_id)
        if not job or job["status"] in ("booked", "cancelled"):
            return
        attempts = await self.store.select("attempts", {"job_id": job_id}, order=("created_at", False))
        if len(attempts) >= S.max_cascade:
            await self._unfilled(job_id, "Reached the limit of calls for this job.")
            return
        tried = {a["worker_phone"] for a in attempts}
        candidates = await self._candidates(job, tried)
        if not candidates:
            await self._unfilled(job_id, "No more workers to call.")
            return
        worker = candidates[0]
        lang = worker.get("lang") or job["lang"]
        attempt = await self.store.insert("attempts", {
            "id": new_id(), "job_id": job_id, "worker_id": worker["id"], "worker_name": worker["name"],
            "worker_phone": worker["phone"], "seq": len(attempts) + 1, "call_sid": "",
            "status": "calling", "outcome": "", "sms": "", "lang": lang,
            "created_at": now(), "updated_at": now(),
        })
        await self.set_job(job_id, status="calling", worker_id="", worker_name="")
        label = worker["name"] or telephony.mask(worker["phone"])
        if S.simulate:
            session = self._session(attempt, job, worker, SimTransport())
            text = greeting_text(job, worker, lang)
            session.add_greeting(text)
            await self.add_message(job_id, attempt["id"], "event", f"Simulated call to {label}.")
            await self.add_message(job_id, attempt["id"], "agent", text)
            return attempt
        await self.add_message(job_id, attempt["id"], "event", f"Calling {label}.")
        try:
            sid = await telephony.place_call(self.http, worker["phone"], attempt["id"])
            await self.store.update("attempts", {"id": attempt["id"]}, {"call_sid": sid, "updated_at": now()})
            self.spawn(self._watchdog(attempt["id"]))
        except Exception as exc:
            log.exception("could not place call")
            await self.finish_attempt(attempt["id"], "failed", str(exc)[:200])
        await self.hub.publish()
        return attempt

    async def _unfilled(self, job_id: str, why: str):
        await self.set_job(job_id, status="unfilled")
        await self.add_message(job_id, "", "event", f"{why} No worker found.")

    async def _watchdog(self, attempt_id: str):
        await asyncio.sleep(S.ring_timeout + 50)
        rows = await self.store.select("attempts", {"id": attempt_id})
        if rows and rows[0]["status"] == "calling":
            await self.finish_attempt(attempt_id, "no_answer", "No response from the phone network")

    async def finish_attempt(self, attempt_id: str, status: str, reason: str = "", cascade: bool = True):
        """Move an attempt to a final state exactly once, then book the job or call the next worker."""
        async with self.lock:
            rows = await self.store.select("attempts", {"id": attempt_id})
            if not rows or rows[0]["status"] in TERMINAL:
                return rows[0] if rows else None
            attempt = (await self.store.update(
                "attempts", {"id": attempt_id}, {"status": status, "outcome": reason, "updated_at": now()}))[0]
        job_id = attempt["job_id"]
        who = attempt["worker_name"] or telephony.mask(attempt["worker_phone"])
        if status == "accepted":
            await self.set_job(job_id, status="booked", worker_id=attempt["worker_id"], worker_name=who)
            await self.add_message(job_id, attempt_id, "event", f"{who} accepted. Job booked.")
        else:
            text = {
                "declined": f"{who} declined ({reason}).",
                "no_answer": f"{who} did not answer.",
                "no_decision": f"{who} ended the call without a decision." if reason != "Job cancelled" else f"Call to {who} ended.",
                "failed": f"Call to {who} failed: {reason}",
            }[status]
            await self.add_message(job_id, attempt_id, "event", text)
            if cascade:
                if S.simulate:
                    await self.start_next(job_id)
                else:
                    self.spawn(self.start_next(job_id))
        await self.hub.publish()
        return attempt

    async def on_call_status(self, attempt_id: str, call_status: str, error: str = ""):
        rows = await self.store.select("attempts", {"id": attempt_id})
        if not rows:
            return
        current = rows[0]["status"]
        if call_status == "answered" and current == "calling":
            await self.store.update("attempts", {"id": attempt_id}, {"status": "talking", "updated_at": now()})
            await self.hub.publish()
        elif call_status in ("busy", "no-answer", "canceled"):
            await self.finish_attempt(attempt_id, "no_answer", call_status)
        elif call_status == "failed":
            await self.finish_attempt(attempt_id, "failed", error or "call failed")
        elif call_status == "completed":
            await self.finish_attempt(attempt_id, "no_decision", "Hung up")

    # ---- sessions & tools --------------------------------------------
    def _session(self, attempt, job, worker, transport) -> Session:
        s = Session(attempt, job, worker, transport, hooks=self)
        self.sessions[attempt["id"]] = s
        return s

    async def live_session(self, attempt_id: str, transport):
        """Create the session for a connected phone call. Returns (session, greeting)."""
        rows = await self.store.select("attempts", {"id": attempt_id})
        if not rows:
            return None, ""
        attempt = rows[0]
        job = await self.get_job(attempt["job_id"])
        worker = {"name": attempt["worker_name"], "phone": attempt["worker_phone"]}
        session = self._session(attempt, job, worker, transport)
        greeting = greeting_text(job, worker, attempt["lang"] or "en")
        session.add_greeting(greeting)
        await self.store.update("attempts", {"id": attempt_id}, {"status": "talking", "updated_at": now()})
        await self.add_message(job["id"], attempt_id, "agent", greeting)
        return session, greeting

    async def sim_session(self, ref: str) -> Session | None:
        if ref == "latest":
            rows = [a for a in await self.store.select("attempts", order=("created_at", True), limit=10)
                    if a["status"] in ("calling", "talking")]
            if not rows:
                return None
            ref = rows[0]["id"]
        if ref in self.sessions:
            return self.sessions[ref]
        rows = await self.store.select("attempts", {"id": ref})
        if not rows:
            return None
        attempt = rows[0]
        job = await self.get_job(attempt["job_id"])
        worker = {"name": attempt["worker_name"], "phone": attempt["worker_phone"]}
        session = self._session(attempt, job, worker, SimTransport())
        session.set_language_state(attempt["lang"] or "en")
        msgs = await self.store.select("messages", {"attempt_id": ref}, order=("created_at", False))
        session.restore(msgs)
        return session

    async def run_tool(self, session: Session, name: str, args: dict) -> str:
        aid = session.attempt["id"]
        job = await self.get_job(session.job["id"])
        if name == "accept_job":
            session.ending = True
            if job["status"] != "calling":
                return json.dumps({"ok": False, "instruction":
                    "This job is no longer available. Apologise in one sentence and say goodbye."})
            await self.finish_attempt(aid, "accepted")
            return json.dumps({"ok": True, "instruction":
                f"Booked. In one or two short sentences confirm the area ({job['area']}), the time "
                f"({job['when_text']}) and the pay ({job['pay']} rupees), and that the customer "
                f"{job.get('customer') or ''} will be told. Then say goodbye. Do not ask a question."})
        if name == "decline_job":
            session.ending = True
            reason = args.get("reason", "other")
            await self.finish_attempt(aid, "declined", REASON_TEXT.get(reason, "declined"))
            return json.dumps({"ok": True, "instruction":
                "Noted. Thank the worker in one short sentence and say goodbye. Do not ask a question."})
        return json.dumps({"ok": False, "error": f"unknown tool {name}"})

    async def give_up(self, session: Session):
        await self.finish_attempt(session.attempt["id"], "no_decision", "No response")
