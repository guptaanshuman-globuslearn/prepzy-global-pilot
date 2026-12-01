"""WhatsApp phone verification: a one-time code sent through AiSensy (docs/WHATSAPP_VERIFICATION.md).

A signed-in student gives a phone number, consents to receive one WhatsApp message, gets a 6 digit code and
types it back. Success sets `accounts.phone_verified_at`. Nothing here is on by default for the student: it is
an optional step, and `PREPZY_REQUIRE_PHONE_VERIFY=1` makes it a condition of the AI features (consent.py).

Security rules (each is pinned by tests/test_whatsapp_otp.py):
  * the code is 6 digits from `secrets.randbelow` (a CSPRNG) and is never stored: only a salted HMAC-SHA256
    (per-row random salt, server-side key derived from PREPZY_AUTH_SECRET) is kept, and compared in constant time;
  * a code lives 10 minutes, allows 5 attempts, works once; a new code retires every older one;
  * a number can be sent a code every 60 seconds at most, and at most 5 times in 24 hours; the same 5 per
    24 hours applies per client address and per account (all keyed hashes, never the raw values);
  * the phone number is validated as E.164 and stored only as an HMAC pseudonym plus a masked display value
    (`+91*******210`). The full number is held in memory for the one provider call and is never logged;
  * fail closed: with no provider configured, or a provider error, the code is retired and the student is told
    to try again. No code is ever returned in an API reply, and no development shortcut exists in the routes.

The provider is an interface (`OtpProvider`). `AiSensyProvider` is the real one; `FakeProvider` is for tests and
is never selected by environment variables.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from typing import Callable, Protocol

from prepzy_check.db import Store

log = logging.getLogger("prepzy.whatsapp_otp")

CODE_DIGITS = 6
CODE_TTL_SECONDS = 600            # a code is valid for 10 minutes
MAX_ATTEMPTS = 5                  # wrong guesses allowed per code
RESEND_COOLDOWN_SECONDS = 60      # between two sends to the same number (or by the same account)
DAY_SECONDS = 86400
MAX_SENDS_PER_DAY = 5             # per number, per client address and per account, rolling 24 hours
CONSENT_PURPOSE = "whatsapp_verify"
CONSENT_TEXT_VERSION = "2026-11-wa-v1"
CONSENT_TEXT = ("I agree that Prepzy sends one WhatsApp message with a verification code to this number, through "
                "AiSensy, a WhatsApp Business messaging provider. The number is used only to verify it is mine.")
DEFAULT_AISENSY_URL = "https://backend.aisensy.com/campaign/t1/api/v2"
AISENSY_USER_NAME = "Prepzy student"      # userName is required by AiSensy; no real name is sent (data minimisation)

E164 = re.compile(r"^\+[1-9][0-9]{7,14}$")


# ---------------------------------------------------------------------------------------------- errors
class PhoneError(Exception):
    """Base class: `.message` is safe to show to the student."""
    status, code = 422, "invalid_input"

    def __init__(self, message: str, **extra) -> None:
        super().__init__(message)
        self.message = message
        self.extra = extra


class PhoneInvalid(PhoneError):
    status, code = 422, "phone_invalid"


class ConsentMissing(PhoneError):
    status, code = 422, "phone_consent_required"


class PhoneRateLimited(PhoneError):
    status, code = 429, "phone_rate_limited"

    def __init__(self, message: str, retry_after: int, reason: str) -> None:
        super().__init__(message, retry_after=int(retry_after), reason=reason)
        self.retry_after = int(retry_after)
        self.reason = reason


class PhoneSendFailed(PhoneError):
    status, code = 503, "phone_send_failed"


class PhoneCodeWrong(PhoneError):
    status, code = 422, "phone_code_wrong"


class PhoneCodeExpired(PhoneError):
    status, code = 410, "phone_code_expired"


class PhoneCodeLocked(PhoneError):
    status, code = 429, "phone_code_locked"


class PhoneTaken(PhoneError):
    status, code = 409, "phone_taken"


class ProviderError(Exception):
    """A provider failure. `kind` is one of config, auth, rejected, transient; the text never holds a key,
    a phone number or a response body."""

    def __init__(self, kind: str, status: int | None = None) -> None:
        super().__init__(f"{kind}" + (f" (http {status})" if status else ""))
        self.kind, self.status = kind, status


# ------------------------------------------------------------------------------------- number handling
def normalize_phone(raw: str) -> str:
    """The number in E.164 (`+` and 8 to 15 digits, first digit not 0). Spaces, dots, dashes and brackets are
    ignored and a leading `00` is read as `+`. A number without its country code is refused, never guessed."""
    s = str(raw or "").strip()
    if len(s) > 32:
        raise PhoneInvalid("Enter your number with the country code, for example +91 98765 43210.")
    s = re.sub(r"[\s.\-()]", "", s)
    if s.startswith("00"):
        s = "+" + s[2:]
    if not E164.match(s):
        raise PhoneInvalid("Enter your number with the country code, for example +91 98765 43210.")
    return s


def mask_phone(phone: str | None) -> str:
    """`+919876543210` -> `+91*******210`: country digits and the last three. Safe to log and to display."""
    d = re.sub(r"\D", "", str(phone or ""))
    if len(d) < 8:
        return "***"
    return "+" + d[:2] + "*" * (len(d) - 5) + d[-3:]


def require_enabled(env=None) -> bool:
    env = os.environ if env is None else env
    return (env.get("PREPZY_REQUIRE_PHONE_VERIFY") or "").strip().lower() in {"1", "true", "yes", "on"}


# ------------------------------------------------------------------------------------------- providers
class OtpProvider(Protocol):
    def send_otp(self, phone_e164: str, code: str) -> None:
        """Deliver `code` to the number by WhatsApp. Raise ProviderError when it could not be handed over."""


class FakeProvider:
    """For tests: nothing leaves the machine. `outbox` holds what would have been sent."""

    def __init__(self) -> None:
        self.outbox: list[dict] = []
        self.fail_kind: str | None = None

    def send_otp(self, phone_e164: str, code: str) -> None:
        if self.fail_kind:
            raise ProviderError(self.fail_kind, 500 if self.fail_kind == "transient" else None)
        self.outbox.append({"phone": phone_e164, "code": code})

    def last_code(self, phone_e164: str | None = None) -> str:
        rows = [m for m in self.outbox if phone_e164 in (None, m["phone"])]
        return rows[-1]["code"]


class AiSensyProvider:
    """AiSensy "API campaign" (POST AISENSY_URL). The campaign must be Live and linked to an APPROVED
    authentication template. Fields follow AiSensy's published reference (apiKey, campaignName, destination,
    userName, source, templateParams); `buttons` carries the same code for the template's Copy code button in
    the WhatsApp Cloud API shape, which AiSensy's public reference does not document: compare it with the
    "Test Campaign" script in your AiSensy dashboard and switch it off with AISENSY_COPY_CODE_BUTTON=0 if the
    template rejects it. No live call has been made from this code base (docs/WHATSAPP_VERIFICATION.md)."""

    def __init__(self, api_key: str, campaign_name: str, url: str = DEFAULT_AISENSY_URL, *,
                 copy_code_button: bool = True, http=None, timeout: float = 10.0) -> None:
        self._api_key, self._campaign, self._url = api_key, campaign_name, url
        self._button, self._http, self._timeout = copy_code_button, http, timeout

    @classmethod
    def from_env(cls, env=None, http=None) -> "AiSensyProvider | None":
        env = os.environ if env is None else env
        key = (env.get("AISENSY_API_KEY") or "").strip()
        campaign = (env.get("AISENSY_CAMPAIGN_NAME") or "").strip()
        if not key or not campaign:
            return None
        url = (env.get("AISENSY_URL") or "").strip() or DEFAULT_AISENSY_URL
        button = (env.get("AISENSY_COPY_CODE_BUTTON") or "1").strip().lower() not in {"0", "false", "no", "off"}
        return cls(key, campaign, url, copy_code_button=button, http=http)

    def _client(self):
        if self._http is None:
            import httpx
            self._http = httpx.Client(timeout=self._timeout, follow_redirects=False)
        return self._http

    def payload(self, phone_e164: str, code: str) -> dict:
        body = {"apiKey": self._api_key, "campaignName": self._campaign, "destination": phone_e164,
                "userName": AISENSY_USER_NAME, "source": "prepzy-phone-verify", "templateParams": [code]}
        if self._button:
            body["buttons"] = [{"type": "button", "sub_type": "url", "index": 0,
                                "parameters": [{"type": "text", "text": code}]}]
        return body

    def send_otp(self, phone_e164: str, code: str) -> None:
        if not self._url.lower().startswith("https://"):
            raise ProviderError("config")                    # the key is never sent over plain http
        try:
            resp = self._client().post(self._url, json=self.payload(phone_e164, code), timeout=self._timeout)
        except Exception as exc:                             # noqa: BLE001 - timeouts, DNS, TLS: all "transient"
            log.warning("aisensy transport error: %s", type(exc).__name__)   # class only: messages can echo URLs
            raise ProviderError("transient") from None
        status = int(getattr(resp, "status_code", 0) or 0)
        if status in (401, 403):
            raise ProviderError("auth", status)
        if status == 429 or status >= 500:
            raise ProviderError("transient", status)
        if not 200 <= status < 300:
            raise ProviderError("rejected", status)
        try:                                                 # a 2xx that says it failed is a failure
            data = resp.json()
        except Exception:                                    # noqa: BLE001 - an empty or non-JSON 200 is accepted
            return
        if isinstance(data, dict) and str(data.get("success", "")).strip().lower() == "false":
            raise ProviderError("rejected", status)


def provider_from_env(env=None, http=None) -> OtpProvider | None:
    return AiSensyProvider.from_env(env, http)


# --------------------------------------------------------------------------------------------- service
class PhoneVerifier:
    def __init__(self, store: Store, secret: bytes, provider: Callable[[], OtpProvider | None] | OtpProvider | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        if len(secret) < 16:
            raise ValueError("a secret of at least 16 bytes is required")
        self.db, self._clock = store, clock
        self._key = hmac.new(secret, b"prepzy|whatsapp-otp|v1", hashlib.sha256).digest()
        self._provider = provider if callable(provider) and not hasattr(provider, "send_otp") else (lambda: provider)

    def use_provider(self, provider: "OtpProvider | None") -> None:
        """Swap the provider (tests, or an operator wiring a different gateway in code)."""
        self._provider = lambda: provider

    # ---- keyed hashes (never the raw number, address or code)
    def _mac(self, *parts: str) -> str:
        return hmac.new(self._key, "|".join(parts).encode(), hashlib.sha256).hexdigest()

    def phone_hash(self, phone_e164: str) -> str:
        return self._mac("phone", phone_e164)

    def _code_hash(self, salt: str, student: str, phone_hash: str, code: str) -> str:
        return self._mac("code", salt, student, phone_hash, code)

    # ---- status
    def status(self, student: str) -> dict:
        row = self.db.one("SELECT phone_masked, phone_verified_at FROM accounts WHERE id=?", (student,))
        verified = bool(row and row["phone_verified_at"])
        return {"verified": verified, "masked": row["phone_masked"] if verified else None,
                "verified_at": row["phone_verified_at"] if verified else None, "required": require_enabled(),
                "code_digits": CODE_DIGITS, "code_ttl_seconds": CODE_TTL_SECONDS,
                "resend_cooldown_seconds": RESEND_COOLDOWN_SECONDS}

    def verified(self, student: str) -> bool:
        row = self.db.one("SELECT phone_verified_at FROM accounts WHERE id=?", (student,))
        return bool(row and row["phone_verified_at"])

    # ---- send
    def send(self, student: str, phone: str, *, ip: str, consent: bool) -> dict:
        phone_e164 = normalize_phone(phone)
        masked = mask_phone(phone_e164)
        if consent is not True:
            raise ConsentMissing("Please agree to receive one WhatsApp message with a code at this number.")
        ph, iph = self.phone_hash(phone_e164), self._mac("ip", ip or "unknown")
        current = self.db.one("SELECT phone_hash, phone_verified_at FROM accounts WHERE id=?", (student,))
        if current and current["phone_verified_at"] and current["phone_hash"] == ph:
            return {"sent": False, "already_verified": True, "masked": masked}
        now = int(self._clock())
        code = "".join(str(secrets.randbelow(10)) for _ in range(CODE_DIGITS))
        salt, otp_id = secrets.token_hex(16), "otp_" + secrets.token_hex(12)
        with self.db.tx() as c:                              # count and insert in one serialised transaction
            self._check_limits(c, student, ph, iph, now)
            c.execute("UPDATE phone_otps SET consumed_at=? WHERE student=? AND consumed_at IS NULL", (now, student))
            c.execute("INSERT INTO phone_otps(id, student, phone_hash, phone_masked, ip_hash, salt, code_hash, "
                      "status, created, expires, attempts) VALUES (?,?,?,?,?,?,?, 'sent', ?, ?, 0)",
                      (otp_id, student, ph, masked, iph, salt, self._code_hash(salt, student, ph, code),
                       now, now + CODE_TTL_SECONDS))
            c.execute("INSERT INTO consent_log(student, purpose, granted, at, text_version, source) "
                      "VALUES (?,?,1, datetime('now'), ?, 'settings')", (student, CONSENT_PURPOSE, CONSENT_TEXT_VERSION))
        try:
            provider = self._provider()
            if provider is None:
                raise ProviderError("config")
            provider.send_otp(phone_e164, code)
        except ProviderError as exc:
            self._retire(otp_id, failed=True)
            log.warning("whatsapp otp not sent to %s: %s", masked, exc)
            raise PhoneSendFailed("We could not send the WhatsApp message just now. Please try again in a "
                                  "minute.") from None
        except Exception as exc:                             # noqa: BLE001 - fail closed on anything unexpected
            self._retire(otp_id, failed=True)
            log.warning("whatsapp otp not sent to %s: %s", masked, type(exc).__name__)
            raise PhoneSendFailed("We could not send the WhatsApp message just now. Please try again in a "
                                  "minute.") from None
        log.info("whatsapp otp sent to %s", masked)
        return {"sent": True, "masked": masked, "expires_in": CODE_TTL_SECONDS,
                "resend_after": RESEND_COOLDOWN_SECONDS, "code_digits": CODE_DIGITS}

    def _retire(self, otp_id: str, failed: bool = False) -> None:
        with self.db.tx() as c:
            c.execute("UPDATE phone_otps SET consumed_at=?, status=? WHERE id=?",
                      (int(self._clock()), "failed" if failed else "sent", otp_id))

    def _check_limits(self, c, student: str, ph: str, iph: str, now: int) -> None:
        """Raise PhoneRateLimited. Sends that the provider refused (status 'failed') cost the student nothing."""
        cut = now - RESEND_COOLDOWN_SECONDS
        for col, val in (("phone_hash", ph), ("student", student)):
            row = c.execute(f"SELECT MAX(created) AS last_sent FROM phone_otps WHERE {col}=? AND status='sent' "
                            f"AND created>?", (val, cut)).fetchone()
            last = row["last_sent"] if row is not None else None
            if last is not None:
                wait = max(1, int(last) + RESEND_COOLDOWN_SECONDS - now)
                raise PhoneRateLimited(f"A code was just sent. You can ask for another in {wait} seconds.", wait,
                                       "cooldown")
        for col, val, what in (("phone_hash", ph, "this number"), ("ip_hash", iph, "this network"),
                               ("student", student, "this account")):
            rows = c.execute(f"SELECT created FROM phone_otps WHERE {col}=? AND status='sent' AND created>? "
                             f"ORDER BY created", (val, now - DAY_SECONDS)).fetchall()
            if len(rows) >= MAX_SENDS_PER_DAY:
                wait = max(1, int(rows[len(rows) - MAX_SENDS_PER_DAY]["created"]) + DAY_SECONDS - now)
                raise PhoneRateLimited(f"Too many codes have been requested for {what} today. Try again later.",
                                       wait, "daily")

    # ---- verify
    def verify(self, student: str, code: str) -> dict:
        now = int(self._clock())
        row = self.db.one("SELECT id, phone_hash, phone_masked, salt, code_hash, expires, attempts FROM phone_otps "
                          "WHERE student=? AND status='sent' AND consumed_at IS NULL ORDER BY created DESC LIMIT 1",
                          (student,))
        if row is None:
            raise PhoneCodeExpired("There is no active code. Ask for a new one.")
        if int(row["expires"]) <= now:
            self._retire(row["id"])
            raise PhoneCodeExpired("That code has expired. Ask for a new one.")
        with self.db.tx() as c:                              # count the guess before judging it: no free retries
            n = c.execute("UPDATE phone_otps SET attempts=attempts+1 WHERE id=? AND consumed_at IS NULL "
                          "AND attempts<?", (row["id"], MAX_ATTEMPTS)).rowcount
        if n != 1:
            raise PhoneCodeLocked("Too many wrong codes. Ask for a new code.")
        attempts = int(row["attempts"]) + 1
        offered = self._code_hash(row["salt"], student, row["phone_hash"], str(code or "").strip())
        if not hmac.compare_digest(offered.encode(), str(row["code_hash"]).encode()):
            if attempts >= MAX_ATTEMPTS:
                self._retire(row["id"])
                log.warning("whatsapp otp locked after %d wrong codes for %s", attempts, row["phone_masked"])
                raise PhoneCodeLocked("Too many wrong codes. Ask for a new code.")
            raise PhoneCodeWrong("That code is not right. Check the message and try again.",
                                 attempts_left=MAX_ATTEMPTS - attempts)
        with self.db.tx() as c:                              # single use: only one caller can flip this row
            won = c.execute("UPDATE phone_otps SET consumed_at=? WHERE id=? AND consumed_at IS NULL",
                            (now, row["id"])).rowcount
        if won != 1:
            raise PhoneCodeExpired("That code was already used. Ask for a new one.")
        taken = self.db.one("SELECT 1 FROM accounts WHERE phone_hash=? AND id<>? AND phone_verified_at IS NOT NULL",
                            (row["phone_hash"], student))
        if taken is not None:
            raise PhoneTaken("This number is already verified on another Prepzy account.")
        try:
            with self.db.tx() as c:
                c.execute("UPDATE accounts SET phone_hash=?, phone_masked=?, phone_verified_at=datetime('now') "
                          "WHERE id=?", (row["phone_hash"], row["phone_masked"], student))
        except Exception as exc:                             # noqa: BLE001 - the unique index is the backstop
            if "unique" in str(exc).lower() or type(exc).__name__ in {"IntegrityError", "UniqueViolation"}:
                raise PhoneTaken("This number is already verified on another Prepzy account.") from None
            raise
        log.info("whatsapp number verified: %s", row["phone_masked"])
        return self.status(student)

    # ---- withdraw
    def remove(self, student: str) -> dict:
        """Forget the verified number (a student can withdraw it at any time)."""
        with self.db.tx() as c:
            c.execute("UPDATE accounts SET phone_hash=NULL, phone_masked=NULL, phone_verified_at=NULL WHERE id=?",
                      (student,))
            c.execute("DELETE FROM phone_otps WHERE student=? AND consumed_at IS NULL", (student,))
        return self.status(student)

