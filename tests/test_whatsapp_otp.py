"""WhatsApp phone verification (whatsapp_otp.py, whatsapp_routes.py): every limit, expiry, replay, lockout, masking,
the provider contract, fail-closed behaviour and the optional PREPZY_REQUIRE_PHONE_VERIFY gate.

Nothing here calls AiSensy: the AiSensy provider is exercised against a fake HTTP client only. The first test file
to add to a real-key check is scripts/ (see docs/WHATSAPP_VERIFICATION.md section 8)."""

import json
import logging
import re

import pytest
from fastapi.testclient import TestClient

from prepzy_check import consent, erasure, retention, whatsapp_otp as wa
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

PHONE = "+919876543210"
PHONE2 = "+14155550123"


class Clock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    mp.setenv("PREPZY_AUTH_SECRET", "w" * 32)
    mp.delenv("PREPZY_REQUIRE_PHONE_VERIFY", raising=False)
    tmp = tmp_path_factory.mktemp("wa")
    db = Store(":memory:")
    profiles = ProfileStore(tmp, b"0123456789abcdef-secret")
    client = TestClient(create_app(store=profiles, serve_web=False, db=db))
    yield client, db, profiles
    mp.undo()


@pytest.fixture()
def ctx(env):
    """The shared app with clean limit state, a fake provider and a controllable clock."""
    client, db, profiles = env
    v = client.app.state.phone_verifier
    with db.tx() as c:
        c.execute("DELETE FROM phone_otps")
        c.execute("DELETE FROM auth_throttle")
        c.execute("UPDATE accounts SET phone_hash=NULL, phone_masked=NULL, phone_verified_at=NULL")
    fake, clock = wa.FakeProvider(), Clock()
    v.use_provider(fake)
    v._clock = clock
    yield client, db, v, fake, clock
    v.use_provider(None)
    v._clock = __import__("time").time


_n = [0]


def student(client, birth_year=1995, **extra):
    _n[0] += 1
    r = client.post("/v1/auth/signup", json={"email": f"wa{_n[0]}@example.test", "password": "longpass1",
                                             "country": "IN", "birth_year": birth_year, "exam": "sat_math",
                                             **extra}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def send(client, h, phone=PHONE, consent_=True):
    return client.post("/v1/auth/phone/send", json={"phone": phone, "consent": consent_}, headers=h)


def verify(client, h, code):
    return client.post("/v1/auth/phone/verify", json={"code": code}, headers=h)


# ---------------------------------------------------------------------------------------------- numbers
@pytest.mark.parametrize("raw,expected", [
    ("+919876543210", "+919876543210"), ("+91 98765-43210", "+919876543210"),
    ("(+1) 415.555.0123", "+14155550123"), ("00447911123456", "+447911123456"),
])
def test_e164_normalisation(raw, expected):
    assert wa.normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["", "9876543210", "+0123456789", "+91", "+9198765", "+1234567890123456",
                                 "+91 98765 abc10", "++919876543210", "+91 9876543210 ext 5", "x" * 60, "+9" + "1" * 14 + "9"])
def test_bad_numbers_are_refused(raw):
    with pytest.raises(wa.PhoneInvalid):
        wa.normalize_phone(raw)


def test_masking_keeps_country_and_last_three_only():
    assert wa.mask_phone(PHONE) == "+91*******210"
    assert PHONE[3:10] not in wa.mask_phone(PHONE)
    assert wa.mask_phone("123") == "***" and wa.mask_phone(None) == "***"


# ------------------------------------------------------------------------------------------ happy path
def test_send_then_verify_sets_the_verified_number(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    assert client.get("/v1/me", headers=h).json()["phone_verified"] is False
    r = send(client, h, "+91 98765 43210")
    assert r.status_code == 200
    body = r.json()
    assert body == {"sent": True, "masked": "+91*******210", "expires_in": 600, "resend_after": 60, "code_digits": 6}
    code = fake.last_code(PHONE)
    assert re.fullmatch(r"\d{6}", code) and code not in json.dumps(body)       # the code is never in a reply
    ok = verify(client, h, code)
    assert ok.status_code == 200 and ok.json()["verified"] is True and ok.json()["masked"] == "+91*******210"
    me = client.get("/v1/me", headers=h).json()
    assert me["phone_verified"] is True and me["phone_masked"] == "+91*******210"
    assert me["phone_verify_required"] is False
    row = db.one("SELECT phone_hash, phone_masked, phone_verified_at FROM accounts WHERE id=?", (sid,))
    assert row["phone_hash"] == v.phone_hash(PHONE) and row["phone_verified_at"]


def test_codes_are_six_digits_and_vary_including_leading_zeros(ctx):
    client, db, v, fake, clock = ctx
    seen = set()
    for _ in range(15):
        sid, h = student(client)
        assert send(client, h, "+91 98765 43211").status_code == 200
        seen.update(m["code"] for m in fake.outbox)
        clock.advance(7 * 86400)                       # keep clear of every limit between students
        with db.tx() as c:
            c.execute("DELETE FROM auth_throttle")
    assert all(re.fullmatch(r"\d{6}", c) for c in seen) and len(seen) > 10


def test_nothing_secret_is_stored(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    code = fake.last_code()
    dump = json.dumps({t: [dict(r) for r in db.all(f"SELECT * FROM {t}")] for t in ("phone_otps", "accounts", "consent_log")},
                      default=str)
    for table in ("phone_otps", "accounts", "consent_log"):          # the code is no column value anywhere
        for r in db.all(f"SELECT * FROM {table}"):
            assert code not in [str(x) for x in tuple(r)]
    assert f'"{code}"' not in dump
    assert PHONE not in dump and PHONE[1:] not in dump and "9876543210" not in dump
    row = db.one("SELECT * FROM phone_otps WHERE student=?", (sid,))
    assert re.fullmatch(r"[0-9a-f]{64}", row["code_hash"]) and re.fullmatch(r"[0-9a-f]{32}", row["salt"])
    assert row["code_hash"] == v._code_hash(row["salt"], sid, v.phone_hash(PHONE), code)     # salted keyed hash
    assert row["phone_masked"] == "+91*******210" and row["expires"] - row["created"] == 600


def test_the_same_code_hashes_differently_for_different_salts(ctx):
    client, db, v, fake, clock = ctx
    a = v._code_hash("a" * 32, "s", "p", "123456")
    b = v._code_hash("b" * 32, "s", "p", "123456")
    assert a != b and a != v._code_hash("a" * 32, "s", "p", "123457")


def test_consent_is_required_and_recorded(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    r = send(client, h, consent_=False)
    assert r.status_code == 422 and r.json()["code"] == "phone_consent_required" and not fake.outbox
    assert client.post("/v1/auth/phone/send", json={"phone": PHONE}, headers=h).status_code == 422
    assert send(client, h).status_code == 200
    row = db.one("SELECT granted, text_version, source FROM consent_log WHERE student=? AND purpose='whatsapp_verify'",
                 (sid,))
    assert row["granted"] == 1 and row["text_version"] == wa.CONSENT_TEXT_VERSION


def test_routes_need_a_signed_in_student(ctx):
    client, *_ = ctx
    assert client.post("/v1/auth/phone/send", json={"phone": PHONE, "consent": True}).status_code == 401
    assert client.post("/v1/auth/phone/verify", json={"code": "123456"}).status_code == 401
    assert client.delete("/v1/auth/phone").status_code == 401


def test_an_invalid_number_is_a_422_with_a_code(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    r = send(client, h, "98765 43210")
    assert r.status_code == 422 and r.json()["code"] == "phone_invalid" and not fake.outbox


# --------------------------------------------------------------------------------------- wrong codes
def test_wrong_code_counts_down_and_five_wrong_codes_lock_the_code(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    good = fake.last_code()
    bad = "000000" if good != "000000" else "111111"
    for left in (4, 3, 2, 1):
        r = verify(client, h, bad)
        assert r.status_code == 422 and r.json()["code"] == "phone_code_wrong" and r.json()["attempts_left"] == left
    r = verify(client, h, bad)
    assert r.status_code == 429 and r.json()["code"] == "phone_code_locked"
    # locked for good: even the right code no longer works, and nothing was verified
    r = verify(client, h, good)
    assert r.status_code == 410 and r.json()["code"] == "phone_code_expired"
    assert client.get("/v1/me", headers=h).json()["phone_verified"] is False
    # a fresh code (after the cooldown) works again
    clock.advance(61)
    assert send(client, h).status_code == 200
    assert verify(client, h, fake.last_code()).status_code == 200


def test_a_non_numeric_guess_counts_as_an_attempt(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    r = verify(client, h, "abcdef")
    assert r.json()["code"] == "phone_code_wrong" and r.json()["attempts_left"] == 4


def test_verify_with_no_code_asked_for(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    r = verify(client, h, "123456")
    assert r.status_code == 410 and r.json()["code"] == "phone_code_expired"


def test_a_code_cannot_be_used_by_another_student(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    _, h2 = student(client)
    send(client, h)
    r = verify(client, h2, fake.last_code())
    assert r.status_code == 410                       # the other student has no code at all
    assert client.get("/v1/me", headers=h2).json()["phone_verified"] is False


# ----------------------------------------------------------------------------------- expiry, replay
def test_code_expires_after_ten_minutes(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    code = fake.last_code()
    clock.advance(599)
    # still valid one second before the end (a wrong guess keeps it alive)
    assert verify(client, h, "000000" if code != "000000" else "111111").json()["code"] == "phone_code_wrong"
    clock.advance(1)
    r = verify(client, h, code)
    assert r.status_code == 410 and r.json()["code"] == "phone_code_expired"
    assert client.get("/v1/me", headers=h).json()["phone_verified"] is False


def test_code_valid_just_before_expiry(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    clock.advance(599)
    assert verify(client, h, fake.last_code()).status_code == 200


def test_a_code_works_once_replay_fails(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    code = fake.last_code()
    assert verify(client, h, code).status_code == 200
    r = verify(client, h, code)
    assert r.status_code == 410 and r.json()["code"] == "phone_code_expired"


def test_replay_after_removing_the_number_still_fails(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    code = fake.last_code()
    assert verify(client, h, code).status_code == 200
    assert client.delete("/v1/auth/phone", headers=h).json()["verified"] is False
    assert verify(client, h, code).status_code == 410


def test_single_use_holds_when_two_requests_race(ctx):
    """The consume step is one conditional UPDATE: only the first of two verifications of the same code wins."""
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    row = db.one("SELECT id FROM phone_otps WHERE student=?", (sid,))
    with db.tx() as c:
        first = c.execute("UPDATE phone_otps SET consumed_at=1 WHERE id=? AND consumed_at IS NULL", (row["id"],)).rowcount
        second = c.execute("UPDATE phone_otps SET consumed_at=2 WHERE id=? AND consumed_at IS NULL", (row["id"],)).rowcount
    assert (first, second) == (1, 0)


def test_a_new_code_retires_the_old_one(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    old = fake.last_code()
    clock.advance(61)
    send(client, h)
    new = fake.last_code()
    if old != new:                                     # (1 in a million they are the same)
        assert verify(client, h, old).json()["code"] == "phone_code_wrong"
    assert verify(client, h, new).status_code == 200


# ------------------------------------------------------------------------------------------- limits
def test_resend_cooldown_is_sixty_seconds(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    assert send(client, h).status_code == 200
    clock.advance(30)
    r = send(client, h)
    assert r.status_code == 429 and r.json()["code"] == "phone_rate_limited" and r.json()["reason"] == "cooldown"
    assert r.json()["retry_after"] == 30 and r.headers["retry-after"] == "30"
    assert len(fake.outbox) == 1
    clock.advance(30)
    assert send(client, h).status_code == 200 and len(fake.outbox) == 2


def test_cooldown_applies_to_the_number_across_accounts(ctx):
    client, db, v, fake, clock = ctx
    _, h1 = student(client)
    _, h2 = student(client)
    assert send(client, h1).status_code == 200
    r = send(client, h2)                               # another account, same number, same minute
    assert r.status_code == 429 and r.json()["reason"] == "cooldown"


def test_five_sends_per_number_per_day(ctx):
    client, db, v, fake, clock = ctx
    # a different account and address each time, so only the per-number cap can be the one that bites
    for i in range(5):
        sid, _ = student(client)
        assert v.send(sid, PHONE, ip=f"10.0.0.{i}", consent=True)["sent"]
        clock.advance(61)
    sid, h = student(client)
    r = send(client, h)
    assert r.status_code == 429 and r.json()["reason"] == "daily"
    assert len(fake.outbox) == 5
    clock.advance(86400)                               # the window rolls: allowed again
    assert send(client, h).status_code == 200


def test_five_sends_per_ip_per_day_across_numbers_and_accounts(ctx):
    client, db, v, fake, clock = ctx
    for i in range(5):
        sid, _ = student(client)
        v.send(sid, f"+9198765432{i:02d}", ip="203.0.113.9", consent=True)
        clock.advance(61)
    sid, _ = student(client)
    with pytest.raises(wa.PhoneRateLimited) as e:
        v.send(sid, "+919876543299", ip="203.0.113.9", consent=True)
    assert e.value.reason == "daily"
    v.send(sid, "+919876543299", ip="203.0.113.10", consent=True)         # another address is not affected
    assert len(fake.outbox) == 6


def test_five_sends_per_account_per_day_across_numbers(ctx):
    client, db, v, fake, clock = ctx
    sid, _ = student(client)
    for i in range(5):
        v.send(sid, f"+9198765433{i:02d}", ip=f"198.51.100.{i}", consent=True)
        clock.advance(61)
    with pytest.raises(wa.PhoneRateLimited):
        v.send(sid, "+919876543399", ip="198.51.100.77", consent=True)


def test_the_route_throttles_bursts_from_one_address(ctx):
    client, db, v, fake, clock = ctx
    _, h = student(client)
    codes = []
    for _ in range(25):
        codes.append(send(client, h, "bad").status_code)          # invalid numbers still count towards the burst cap
    assert codes[:20] == [422] * 20 and set(codes[20:]) == {429}


def test_retry_after_is_reported_for_the_daily_cap(ctx):
    client, db, v, fake, clock = ctx
    sid, _ = student(client)
    for i in range(5):
        v.send(sid, f"+9198765434{i:02d}", ip="192.0.2.1", consent=True)
        clock.advance(61)
    with pytest.raises(wa.PhoneRateLimited) as e:
        v.send(sid, PHONE, ip="192.0.2.1", consent=True)
    assert 0 < e.value.retry_after <= 86400


# ------------------------------------------------------------------------------------- fail closed
def test_no_provider_configured_fails_closed(ctx):
    client, db, v, fake, clock = ctx
    v.use_provider(None)
    sid, h = student(client)
    r = send(client, h)
    assert r.status_code == 503 and r.json()["code"] == "phone_send_failed"
    row = db.one("SELECT status, consumed_at FROM phone_otps WHERE student=?", (sid,))
    assert row["status"] == "failed" and row["consumed_at"]
    assert verify(client, h, "123456").status_code == 410


@pytest.mark.parametrize("kind", ["transient", "auth", "rejected", "config"])
def test_provider_errors_fail_closed_and_cost_nothing(ctx, kind):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    fake.fail_kind = kind
    r = send(client, h)
    assert r.status_code == 503 and r.json()["code"] == "phone_send_failed"
    assert kind not in r.text and "http" not in r.text.lower()
    fake.fail_kind = None
    assert send(client, h).status_code == 200          # no cooldown and no daily count for a send that never went
    assert len(fake.outbox) == 1
    assert verify(client, h, fake.last_code()).status_code == 200


def test_an_unexpected_provider_exception_also_fails_closed(ctx):
    client, db, v, fake, clock = ctx

    class Boom:
        def send_otp(self, phone, code):
            raise RuntimeError("connection to " + phone + " exploded with " + code)

    v.use_provider(Boom())
    sid, h = student(client)
    r = send(client, h)
    assert r.status_code == 503 and PHONE not in r.text
    assert db.one("SELECT status FROM phone_otps WHERE student=?", (sid,))["status"] == "failed"


def test_an_unconfigured_environment_has_no_provider(monkeypatch):
    for k in ("AISENSY_API_KEY", "AISENSY_CAMPAIGN_NAME", "AISENSY_URL"):
        monkeypatch.delenv(k, raising=False)
    assert wa.provider_from_env() is None
    monkeypatch.setenv("AISENSY_API_KEY", "k" * 20)
    assert wa.provider_from_env() is None             # the campaign name is missing too


# -------------------------------------------------------------------------------------- one number, one account
def test_a_number_verified_elsewhere_is_refused(ctx):
    client, db, v, fake, clock = ctx
    _, h1 = student(client)
    _, h2 = student(client)
    send(client, h1)
    assert verify(client, h1, fake.last_code()).status_code == 200
    clock.advance(61)
    send(client, h2)                                    # the person who owns the number proves possession
    r = verify(client, h2, fake.last_code())
    assert r.status_code == 409 and r.json()["code"] == "phone_taken"
    assert client.get("/v1/me", headers=h2).json()["phone_verified"] is False


def test_sending_to_an_already_verified_number_sends_nothing(ctx):
    client, db, v, fake, clock = ctx
    _, h = student(client)
    send(client, h)
    verify(client, h, fake.last_code())
    n = len(fake.outbox)
    r = send(client, h)
    assert r.json()["already_verified"] is True and len(fake.outbox) == n


def test_changing_to_another_number_replaces_the_verified_one(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    verify(client, h, fake.last_code())
    clock.advance(61)
    assert send(client, h, PHONE2).status_code == 200
    r = verify(client, h, fake.last_code(PHONE2))
    assert r.json()["masked"] == "+14******123"
    assert db.one("SELECT phone_hash FROM accounts WHERE id=?", (sid,))["phone_hash"] == v.phone_hash(PHONE2)


# --------------------------------------------------------------------------------------------- logs
def test_logs_never_hold_the_code_or_the_full_number(ctx, caplog):
    client, db, v, fake, clock = ctx
    caplog.set_level(logging.DEBUG)
    sid, h = student(client)
    send(client, h, "+91 98765 43210")
    good = fake.last_code()
    bad = "000000" if good != "000000" else "111111"
    for _ in range(5):
        verify(client, h, bad)                           # wrong x4 then locked
    clock.advance(61)
    fake.fail_kind = "transient"
    send(client, h)                                      # a provider failure
    fake.fail_kind = None
    clock.advance(61)
    send(client, h)
    verify(client, h, fake.last_code())                  # success
    send(client, h, "bad number")
    text = "\n".join(r.getMessage() + " " + str(r.args) for r in caplog.records)
    assert caplog.records, "expected the module to log"
    for secret in (good, fake.last_code(), "+919876543210", "919876543210", "9876543210", "98765 43210"):
        assert secret not in text, secret
    assert "+91*******210" in text


def test_aisensy_failures_log_no_key_no_number_no_body(caplog):
    caplog.set_level(logging.DEBUG)

    class Http:
        def post(self, url, json=None, timeout=None):
            raise OSError("cannot reach " + json["apiKey"] + " " + json["destination"])

    p = wa.AiSensyProvider("SECRET-KEY-123", "camp", http=Http())
    with pytest.raises(wa.ProviderError) as e:
        p.send_otp(PHONE, "654321")
    blob = caplog.text + str(e.value) + repr(e.value)
    for secret in ("SECRET-KEY-123", PHONE, "654321"):
        assert secret not in blob
    assert e.value.kind == "transient"


# -------------------------------------------------------------------------------- AiSensy provider
class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class Http:
    def __init__(self, resp):
        self.resp, self.calls = resp, []

    def post(self, url, json=None, timeout=None):
        self.calls.append({"url": url, "json": json, "timeout": timeout})
        return self.resp


def test_aisensy_request_shape():
    http = Http(Resp(200, {"success": "true"}))
    p = wa.AiSensyProvider("KEY", "prepzy_phone_otp", http=http)
    p.send_otp(PHONE, "123456")
    call = http.calls[0]
    assert call["url"] == "https://backend.aisensy.com/campaign/t1/api/v2" and call["timeout"] == 10
    body = call["json"]
    assert body["apiKey"] == "KEY" and body["campaignName"] == "prepzy_phone_otp"
    assert body["destination"] == PHONE and body["templateParams"] == ["123456"]
    assert body["userName"] == "Prepzy student" and "Asha" not in json.dumps(body)
    assert body["buttons"] == [{"type": "button", "sub_type": "url", "index": 0,
                                "parameters": [{"type": "text", "text": "123456"}]}]


def test_aisensy_copy_code_button_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("AISENSY_API_KEY", "KEY")
    monkeypatch.setenv("AISENSY_CAMPAIGN_NAME", "c")
    monkeypatch.setenv("AISENSY_COPY_CODE_BUTTON", "0")
    http = Http(Resp(200, {}))
    p = wa.AiSensyProvider.from_env(http=http)
    p.send_otp(PHONE, "123456")
    assert "buttons" not in http.calls[0]["json"] and http.calls[0]["url"] == wa.DEFAULT_AISENSY_URL


def test_aisensy_url_override_and_https_only(monkeypatch):
    monkeypatch.setenv("AISENSY_API_KEY", "KEY")
    monkeypatch.setenv("AISENSY_CAMPAIGN_NAME", "c")
    monkeypatch.setenv("AISENSY_URL", "http://insecure.example/api")
    http = Http(Resp(200, {}))
    p = wa.AiSensyProvider.from_env(http=http)
    with pytest.raises(wa.ProviderError) as e:
        p.send_otp(PHONE, "123456")
    assert e.value.kind == "config" and not http.calls                  # the key never goes over plain http
    monkeypatch.setenv("AISENSY_URL", "https://example.test/api")
    http2 = Http(Resp(200, {}))
    wa.AiSensyProvider.from_env(http=http2).send_otp(PHONE, "123456")
    assert http2.calls[0]["url"] == "https://example.test/api"


@pytest.mark.parametrize("status,body,kind", [
    (401, None, "auth"), (403, None, "auth"), (429, None, "transient"), (500, None, "transient"),
    (503, None, "transient"), (400, {"message": "Campaign not live"}, "rejected"), (404, None, "rejected"),
    (200, {"success": "false", "message": "template params"}, "rejected"),
    (200, {"success": False}, "rejected"),
])
def test_aisensy_error_classification(status, body, kind):
    p = wa.AiSensyProvider("KEY", "c", http=Http(Resp(status, body)))
    with pytest.raises(wa.ProviderError) as e:
        p.send_otp(PHONE, "123456")
    assert e.value.kind == kind and "KEY" not in str(e.value) and "Campaign" not in str(e.value)


@pytest.mark.parametrize("body", [{"success": "true"}, {"success": True, "submitted_message_id": "x"}, None, {}])
def test_aisensy_2xx_is_a_success(body):
    wa.AiSensyProvider("KEY", "c", http=Http(Resp(200, body))).send_otp(PHONE, "123456")


def test_aisensy_through_the_service_end_to_end(ctx):
    client, db, v, fake, clock = ctx
    http = Http(Resp(200, {"success": "true"}))
    v.use_provider(wa.AiSensyProvider("KEY", "c", http=http))
    sid, h = student(client)
    assert send(client, h).status_code == 200
    sent_code = http.calls[0]["json"]["templateParams"][0]
    assert verify(client, h, sent_code).status_code == 200


# ----------------------------------------------------------------------- optional gate for AI features
def test_gate_is_off_by_default_and_on_with_the_flag(ctx, monkeypatch):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    assert consent.student_status(db, sid) == consent.ALLOWED
    monkeypatch.setenv("PREPZY_REQUIRE_PHONE_VERIFY", "1")
    assert consent.student_status(db, sid) == consent.PHONE_REQUIRED
    me = client.get("/v1/me", headers=h).json()
    assert me["phone_verify_required"] is True and me["phone_verified"] is False
    st = client.get("/v1/assistant/status", headers=h).json()
    assert st["ai"] is False and st["consent"] == consent.PHONE_REQUIRED
    from prepzy_check import assistant
    assert assistant.ai_reason(configured=True, consented=False, phone_needed=True, refused=None,
                               allowance_left=5, source="guide") == "phone"
    assert "phone" in assistant.AI_REASONS
    send(client, h)
    verify(client, h, fake.last_code())
    assert consent.student_status(db, sid) == consent.ALLOWED
    assert client.get("/v1/assistant/status", headers=h).json()["consent"] == consent.ALLOWED


def test_the_gate_does_not_lift_an_age_block(ctx, monkeypatch):
    client, db, v, fake, clock = ctx
    monkeypatch.setenv("PREPZY_REQUIRE_PHONE_VERIFY", "1")
    sid, h = student(client, birth_year=2015, guardian_email="parent@example.test")   # possibly under 13
    send(client, h)
    verify(client, h, fake.last_code())              # verified, and still blocked by the age rule
    assert consent.student_status(db, sid) == consent.UNDER_13


def test_ai_routes_say_phone_required(ctx, monkeypatch):
    client, db, v, fake, clock = ctx
    monkeypatch.setenv("PREPZY_REQUIRE_PHONE_VERIFY", "1")
    sid, h = student(client)
    r = client.post("/v1/tutor-trial", json={"idempotency_key": "k" * 12, "attempt_id": 1}, headers=h)
    assert r.status_code == 403 and r.json()["code"] == "phone_required"
    assert "WhatsApp" in r.json()["detail"]
    assert consent.refusal(consent.PHONE_REQUIRED, "Photo checking").startswith("Photo checking needs your WhatsApp")
    from prepzy_check import errors
    assert errors.classify(403, consent.refusal(consent.PHONE_REQUIRED, "Photo checking")) == "phone_required"
    # practice is not an AI feature and stays open
    assert client.post("/v1/practice/sessions", json={"cartridge": "sat_math", "length": 3}, headers=h).status_code == 200


def test_production_config_requires_aisensy_when_the_gate_is_on():
    from prepzy_check import config
    base = {"PREPZY_REQUIRE_PHONE_VERIFY": "1"}
    errs, _ = config.check(base)
    assert any("PREPZY_REQUIRE_PHONE_VERIFY" in e for e in errs)
    errs, _ = config.check({"AISENSY_API_KEY": "k"})
    assert any("AiSensy" in e for e in errs)
    errs, _ = config.check({"AISENSY_API_KEY": "CHANGE_ME_aisensy", "AISENSY_CAMPAIGN_NAME": "c"})
    assert any("placeholder" in e for e in errs)
    errs, _ = config.check({"AISENSY_API_KEY": "k", "AISENSY_CAMPAIGN_NAME": "c", "AISENSY_URL": "http://x"})
    assert any("AISENSY_URL" in e for e in errs)
    errs, _ = config.check({"AISENSY_API_KEY": "k", "AISENSY_CAMPAIGN_NAME": "c", "PREPZY_REQUIRE_PHONE_VERIFY": "1"})
    assert not any("AISENSY" in e or "PHONE" in e or "AiSensy" in e for e in errs)


# ------------------------------------------------------------- erasure, export, retention, removal
def test_export_shows_the_masked_number_and_no_hashes_then_erasure_removes_everything(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    other, h2 = student(client)
    send(client, h)
    verify(client, h, fake.last_code())
    clock.advance(61)
    send(client, h, PHONE2)                             # a pending code for another number too
    data = client.get("/v1/me/export", headers=h).json()
    acct = data["tables"]["accounts"][0]
    assert acct["phone_masked"] == "+91*******210" and acct["phone_verified_at"]
    assert "phone_hash" not in acct
    otps = data["tables"]["phone_otps"]
    assert len(otps) == 2 and all(set(o) >= {"phone_masked", "created", "expires", "status"} for o in otps)
    blob = json.dumps(data)
    assert v.phone_hash(PHONE) not in blob and PHONE not in blob and "code_hash" not in blob and '"salt"' not in blob
    assert client.get("/v1/me/export", headers=h2).json()["tables"]["phone_otps"] == []
    r = client.post("/v1/me/erase", json={"password": "longpass1", "confirm": "ERASE MY DATA"}, headers=h)
    assert r.status_code == 200
    assert db.one("SELECT COUNT(*) n FROM phone_otps WHERE student=?", (sid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM accounts WHERE id=?", (sid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM accounts WHERE phone_hash=?", (v.phone_hash(PHONE),))["n"] == 0
    # the number is free again: another account can verify it
    clock.advance(61)
    send(client, h2)
    assert verify(client, h2, fake.last_code()).status_code == 200


def test_erasure_covers_the_new_table_and_redacts_the_secrets():
    assert erasure.COVERAGE["phone_otps"] == erasure.DELETE
    assert {("accounts", "phone_hash"), ("phone_otps", "code_hash"), ("phone_otps", "salt"),
            ("phone_otps", "phone_hash"), ("phone_otps", "ip_hash")} <= erasure.EXPORT_REDACT


def test_retention_purges_old_codes_only(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    now = int(clock())
    with db.tx() as c:
        c.execute("UPDATE phone_otps SET created=?, expires=?", (now - 3 * 86400, now - 3 * 86400 + 600))
    clock.advance(61)
    sid2, h2 = student(client)
    send(client, h2, PHONE2)
    from datetime import datetime, timezone
    out = retention.purge_expired(db, datetime.fromtimestamp(clock(), timezone.utc))
    assert out["phone_otps"] == 1
    assert db.one("SELECT COUNT(*) n FROM phone_otps")["n"] == 1
    assert {"phone_otps", "accounts.phone_*"} <= set(retention.POLICY) and retention.PHONE_OTP_DAYS >= 1


def test_a_student_can_remove_the_number(ctx):
    client, db, v, fake, clock = ctx
    sid, h = student(client)
    send(client, h)
    verify(client, h, fake.last_code())
    r = client.delete("/v1/auth/phone", headers=h)
    assert r.status_code == 200 and r.json()["verified"] is False and r.json()["masked"] is None
    row = db.one("SELECT phone_hash, phone_masked, phone_verified_at FROM accounts WHERE id=?", (sid,))
    assert tuple(row) == (None, None, None)


def test_migration_adds_the_columns_and_unique_pseudonym(ctx):
    client, db, v, fake, clock = ctx
    cols = {r["name"] for r in db.all("PRAGMA table_info(accounts)")}
    assert {"phone_hash", "phone_masked", "phone_verified_at"} <= cols
    a, _ = student(client)
    b, _ = student(client)
    with db.tx() as c:
        c.execute("UPDATE accounts SET phone_hash='same' WHERE id=?", (a,))
    import sqlite3
    with pytest.raises(sqlite3.IntegrityError):     # (psycopg's UniqueViolation on the Postgres job)
        with db.tx() as c:
            c.execute("UPDATE accounts SET phone_hash='same' WHERE id=?", (b,))
