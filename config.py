"""Settings. Everything comes from environment variables (or a local .env file)."""
import os
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(Path(__file__).parent / ".env")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def flag(name: str, default: bool = False) -> bool:
    raw = env(name)
    if not raw:
        return default
    return raw.lower() in ("1", "true", "yes", "on")


def number(name: str, default: int) -> int:
    try:
        return int(env(name, str(default)))
    except ValueError:
        return default


class Settings:
    # Brain
    sarvam_key = env("SARVAM_API_KEY")
    sarvam_model = env("SARVAM_MODEL", "sarvam-105b")
    sarvam_base = env("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")

    # Telephony
    twilio_sid = env("TWILIO_ACCOUNT_SID")
    twilio_token = env("TWILIO_AUTH_TOKEN")
    twilio_number = env("TWILIO_PHONE_NUMBER")
    twilio_base = env("TWILIO_API_BASE", "https://api.twilio.com").rstrip("/")
    public_url = (env("PUBLIC_URL") or env("RENDER_EXTERNAL_URL")).rstrip("/")

    inbound_number = env("TWILIO_INBOUND_NUMBER") or twilio_number
    default_language = env("CALL_LANGUAGE", "hi")
    phone_callbacks = flag("PHONE_CALLBACKS")
    silence_seconds = number("SILENCE_SECONDS", 9)

    # Storage
    db_path = env("DB_PATH", "kaamcall-in.db")

    # Behaviour
    mode = env("MODE", "auto").lower()  # auto | sim | live
    max_cascade = number("MAX_CASCADE", 4)
    max_calls_per_day = number("MAX_CALLS_PER_DAY", 60)
    call_time_limit = number("CALL_TIME_LIMIT", 240)
    ring_timeout = number("RING_TIMEOUT", 25)
    allowed_prefixes = [p.strip() for p in env("ALLOWED_COUNTRY_CODES", "+1,+91").split(",") if p.strip()]
    passcode = env("DISPATCH_PASSCODE")
    app_secret = env("APP_SECRET") or env("TWILIO_AUTH_TOKEN") or "kaamcall-dev-secret"

    @property
    def live_ready(self) -> bool:
        return all([self.sarvam_key, self.twilio_sid, self.twilio_token, self.twilio_number, self.public_url])

    @property
    def simulate(self) -> bool:
        if self.mode == "sim":
            return True
        if self.mode == "live":
            return False
        return not self.live_ready


S = Settings()

if S.mode == "live" and not S.live_ready:
    raise SystemExit(
        "MODE=live needs SARVAM_API_KEY, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER and PUBLIC_URL."
    )
