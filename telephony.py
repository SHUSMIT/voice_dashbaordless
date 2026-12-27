"""Twilio helpers using plain REST (no SDK): place calls, build Media Streams TwiML."""
import hashlib
import hmac
import re
from xml.sax.saxutils import escape

import httpx

from config import S

_E164 = re.compile(r"^\+[1-9]\d{7,14}$")


def normalize_phone(raw: str) -> str | None:
    """'98765 43210' -> '+919876543210'. Returns None if it cannot be a valid number."""
    raw = (raw or "").strip()
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+"):
        candidate = "+" + digits
    elif len(digits) == 10 and digits[0] in "6789":
        candidate = "+91" + digits
    elif len(digits) == 12 and digits.startswith("91"):
        candidate = "+" + digits
    else:
        return None
    if not _E164.match(candidate):
        return None
    if S.allowed_prefixes and not any(candidate.startswith(p) for p in S.allowed_prefixes):
        return None
    return candidate


def mask(phone: str) -> str:
    return f"{phone[:3]} ••••• {phone[-4:]}" if phone and len(phone) > 7 else phone


def sign(attempt_id: str) -> str:
    return hmac.new(S.app_secret.encode(), attempt_id.encode(), hashlib.sha256).hexdigest()[:24]


def verify(attempt_id: str, sig: str) -> bool:
    return bool(attempt_id and sig) and hmac.compare_digest(sign(attempt_id), sig)


def ws_url() -> str:
    return S.public_url.replace("https://", "wss://").replace("http://", "ws://") + "/ws"


async def place_call(http: httpx.AsyncClient, to: str, attempt_id: str) -> str:
    sig = sign(attempt_id)
    q = f"a={attempt_id}&s={sig}"
    r = await http.post(
        f"{S.twilio_base}/2010-04-01/Accounts/{S.twilio_sid}/Calls.json",
        auth=(S.twilio_sid, S.twilio_token),
        data={
            "To": to,
            "From": S.twilio_number,
            "Url": f"{S.public_url}/twiml?{q}",
            "Method": "POST",
            "StatusCallback": f"{S.public_url}/twilio/status?{q}",
            "StatusCallbackMethod": "POST",
            "StatusCallbackEvent": ["initiated", "ringing", "answered", "completed"],
            "Timeout": str(S.ring_timeout),
            "TimeLimit": str(S.call_time_limit),
        },
    )
    body = r.json() if r.content else {}
    if r.status_code >= 400:
        raise RuntimeError(f"Twilio {body.get('code', r.status_code)}: {body.get('message', r.text[:160])}")
    return body["sid"]


async def hangup_call(http: httpx.AsyncClient, call_sid: str) -> None:
    await http.post(
        f"{S.twilio_base}/2010-04-01/Accounts/{S.twilio_sid}/Calls/{call_sid}.json",
        auth=(S.twilio_sid, S.twilio_token), data={"Status": "completed"},
    )


def _attr(value: str) -> str:
    return escape(value, {'"': "&quot;"})


def build_twiml(attempt_id: str, greeting: str, lang: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Response><Connect>'
        f'<Stream url="{_attr(ws_url())}">'
        f'<Parameter name="a" value="{_attr(attempt_id)}"/><Parameter name="s" value="{sign(attempt_id)}"/>'
        "</Stream></Connect></Response>"
    )


def build_hangup_twiml() -> str:
    return '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>'
