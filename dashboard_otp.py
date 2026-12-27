"""Twilio Verify for dashboard login only. No OTP values are stored by KaamCall."""
import asyncio
from dataclasses import dataclass
from datetime import datetime
import logging
import secrets
import time

import httpx
from fastapi import HTTPException

from config import S, env

LIFETIME = 300
COOLDOWN = 60
MAX_TRIES = 5
MAX_SENDS = 5


@dataclass
class Challenge:
    phone: str
    sid: str
    expires: float
    fields: dict | None
    attempts: int = 0


# One gateway process, as with dashboard sessions. Restarting invalidates tickets.
pending: dict[str, Challenge] = {}
sent: dict[str, list[float]] = {}
locks = [asyncio.Lock() for _ in range(64)]


def lock(phone):
    return locks[hash(phone) % len(locks)]


def expired():
    return HTTPException(410, "This code is no longer valid. Request a new one.")


async def verify_api(endpoint, **fields):
    service = env("TWILIO_VERIFY_SERVICE_SID")
    if not service or not S.twilio_sid or not S.twilio_token:
        raise HTTPException(503, "SMS sign-in is not configured.")
    url = f"https://verify.twilio.com/v2/Services/{service}/{endpoint}"
    try:
        async with httpx.AsyncClient(timeout=10, auth=(S.twilio_sid, S.twilio_token)) as client:
            response = await client.post(url, data=fields)
        data = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "SMS verification unavailable. Try again shortly.") from None
    if response.is_success:
        return data
    error = data.get("code")
    logging.warning("Verify HTTP %s, provider error %s", response.status_code, error)
    if response.status_code == 404 and endpoint != "Verifications":
        if endpoint.startswith("Verifications/"):
            return {}
        raise expired()
    if response.status_code == 429 or error in (60202, 60203):
        raise HTTPException(429, "Too many attempts. Please wait before trying again.")
    raise HTTPException(503, "SMS verification failed. Please try again later.")


async def send(phone, fields=None):
    async with lock(phone):
        now = time.monotonic()
        for key, item in list(pending.items()):
            if item.expires + 600 < now:
                pending.pop(key, None)
        for number, history in list(sent.items()):
            if history[-1] <= now - 3600:
                del sent[number]
        history = [t for t in sent.get(phone, []) if t > now - 3600]
        if history and now - history[-1] < COOLDOWN:
            raise HTTPException(429, "Please wait a minute before requesting another code.")
        if len(history) >= MAX_SENDS:
            raise HTTPException(429, "Text limit reached. Try again in an hour.")
        for key, item in list(pending.items()):
            if item.phone == phone:
                await verify_api("Verifications/" + item.sid, Status="canceled")
                pending.pop(key, None)
        sent[phone] = history + [now]
        result = await verify_api("Verifications", To=phone, Channel="sms")
        if result.get("status") != "pending" or not result.get("sid"):
            raise HTTPException(503, "Could not send a code. Try again later.")
        # Verify can reuse a still-active verification after a server restart.
        # Never start a fresh five-minute deadline for an older provider code.
        try:
            created = datetime.fromisoformat(result["date_created"].replace("Z","+00:00")).timestamp()
        except (KeyError, ValueError, TypeError, AttributeError):
            raise HTTPException(503, "Could not validate the code issue time.") from None
        remaining = min(LIFETIME, created + LIFETIME - time.time())
        if remaining <= 0:
            await verify_api("Verifications/" + result["sid"], Status="canceled")
            raise expired()
        ticket = secrets.token_urlsafe(32)
        pending[ticket] = Challenge(phone, result["sid"], time.monotonic()+remaining, fields)
        return {"ticket":ticket, "expires_in":int(remaining), "resend_after":COOLDOWN}


async def check(ticket, code):
    item = pending.get(ticket)
    if item is None:
        raise expired()
    async with lock(item.phone):
        if pending.get(ticket) is not item or time.monotonic() >= item.expires or item.attempts >= MAX_TRIES:
            raise expired()
        item.attempts += 1
        result = await verify_api("VerificationCheck", VerificationSid=item.sid, Code=code)
        if time.monotonic() >= item.expires:
            raise expired()
        if (result.get("status") != "approved" or result.get("sid") != item.sid
                or result.get("to") != item.phone):
            if item.attempts >= MAX_TRIES:
                raise expired()
            raise HTTPException(400, "Incorrect code. Check the SMS and try again.")
        pending.pop(ticket)
        return item
