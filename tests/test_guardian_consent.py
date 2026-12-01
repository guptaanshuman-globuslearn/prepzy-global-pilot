"""Guardian consent: ask, confirm, decline, revoke, with evidence. Minors stop being locked out."""

import hashlib
import re
import time

import pytest
from fastapi.testclient import TestClient

from prepzy_check import consent, erasure
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import ScriptedLLM, TranscriptReader
from prepzy_check.skill_profile import ProfileStore

PW = "CorrectHorse9!"
KID = "kid@example.test"
GUARD = "parent@example.test"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "g" * 32)
    monkeypatch.delenv("PREPZY_ENV", raising=False)
    db = Store(":memory:")
    llm = ScriptedLLM(lambda s, p: {})
    app = create_app(llm=llm, reader=TranscriptReader(), db=db, serve_web=False,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-guardian-flow"))
    return TestClient(app, raise_server_exceptions=False), db


def _signup(client, email=KID, **kw):
    r = client.post("/v1/auth/signup", json={"email": email, "password": PW, **kw})
    assert r.status_code == 200, r.text
    j = r.json()
    return j["student_id"], {"Authorization": "Bearer " + j["token"]}


def _minor(client, email=KID, year=2010):
    return _signup(client, email, birth_year=year, guardian_email=GUARD)


def _token(client, kind="guardian_request", to=GUARD):
    m = client.app.state.mailer.last(to=to, kind=kind)
    assert m, f"no {kind} mail"
    return re.search(r"/#guardian/((?:gc1|gr1)\.[\w.\-]+)", m["body"]).group(1)


def _approve(client, token, name="Parent Person", agree=True):
    return client.post("/v1/guardian/confirm", json={"token": token, "agree": agree,
                                                     "guardian_name": name})


def _typed_check_allowed(client, h):
    return client.get("/v1/me", headers=h).json()["features"]["typed_check"]


def test_minor_is_locked_out_then_unlocked_by_the_guardian_and_locked_again_on_revoke(env):
    c, db = env
    sid, h = _minor(c)
    assert _typed_check_allowed(c, h) is False
    assert c.get("/v1/guardian", headers=h).json()["state"] == "none"
    r = c.post("/v1/guardian/request", headers=h, json={})
    assert r.status_code == 200 and r.json()["state"] == "pending"
    assert r.json()["guardian_email_hint"] == "p***@example.test"
    assert _typed_check_allowed(c, h) is False                       # asking is not approving
    token = _token(c)
    assert _approve(c, token).json() == {"approved": True}
    assert _typed_check_allowed(c, h) is True
    assert consent.student_status(db, sid) == consent.ALLOWED
    assert db.one("SELECT guardian_consent_at a FROM accounts WHERE id=?", (sid,))["a"]
    me = c.get("/v1/me", headers=h).json()
    assert me["consent"]["state"] == "approved" and me["features"]["photo_check"] is True
    # revoke from the email link sent after approval
    revoke = _token(c, "guardian_confirmed")
    assert revoke.startswith("gr1.")
    out = c.post("/v1/guardian/revoke", json={"token": revoke}).json()
    assert out == {"revoked": True, "changed": True, "by": "guardian"}
    assert _typed_check_allowed(c, h) is False
    assert c.get("/v1/guardian", headers=h).json()["state"] == "revoked"
    again = c.post("/v1/guardian/revoke", json={"token": revoke}).json()    # idempotent
    assert again["revoked"] is True and again["changed"] is False


def test_consent_evidence_is_recorded_without_the_raw_ip_or_email(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    _approve(c, _token(c), name="  Asha   Rao ")
    row = dict(db.one("SELECT * FROM guardian_consents WHERE student=?", (sid,)))
    assert row["text_version"] == consent.CONSENT_TEXT_VERSION
    assert row["text_sha256"] == hashlib.sha256(consent.consent_text().encode()).hexdigest()
    assert row["guardian_name"] == "Asha Rao"
    assert row["confirmed_at"].startswith("20") and row["revoked_at"] is None
    assert row["guardian_email_hash"] == hashlib.sha256(GUARD.encode()).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{32}", row["ip_hash"])
    assert "testclient" not in " ".join(str(v) for v in row.values())
    assert GUARD not in " ".join(str(v) for v in row.values())


def test_ip_hash_is_keyed_and_stable(env):
    c, _ = env
    g = c.app.state.guardian
    assert g.ip_hash("1.2.3.4") == g.ip_hash("1.2.3.4") != g.ip_hash("1.2.3.5")


def test_link_is_single_use_and_a_second_click_cannot_double_record(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    token = _token(c)
    assert _approve(c, token).status_code == 200
    r = _approve(c, token)
    assert r.status_code == 410 and r.json()["code"] == "consent_link_invalid"
    assert db.one("SELECT COUNT(*) n FROM guardian_consents WHERE student=?", (sid,))["n"] == 1
    assert c.post("/v1/guardian/decline", json={"token": token}).status_code == 410


def test_expired_tampered_and_foreign_links_are_refused_identically(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    token = _token(c)
    tag, rid, exp, mac = token.split(".")
    bad = [f"{tag}.{rid}.{int(exp) + 86400}.{mac}", f"{tag}.{rid}.{exp}.{mac[:-1]}{'0' if mac[-1] != '0' else '1'}",
           f"{tag}.nope.{exp}.{mac}", "", "garbage", "gc1.a.b.c", token + "x", f"gr1.{rid}.{mac}"]
    bodies = set()
    for t in bad:
        for path in ("/v1/guardian/preview", "/v1/guardian/confirm", "/v1/guardian/decline"):
            r = c.post(path, json={"token": t, "agree": True, "guardian_name": "Real Parent"})
            assert r.status_code == 410, (path, t, r.status_code)
            bodies.add(r.text)
    assert len(bodies) == 1
    with db.tx() as conn:
        conn.execute("UPDATE guardian_requests SET expires=?", (int(time.time()) - 5,))
    # the expiry is inside the signed token too: a stored-row change alone is not what protects it
    real = time.time
    try:
        time.time = lambda: int(exp) + 5
        r = _approve(c, token)
    finally:
        time.time = real
    assert r.status_code == 410
    assert db.one("SELECT guardian_consent_at a FROM accounts WHERE id=?", (sid,))["a"] is None


def test_a_link_is_bound_to_the_guardian_email_so_changing_it_voids_the_old_link(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    first = _token(c)
    r = c.post("/v1/guardian/request", headers=h, json={"guardian_email": "other.parent@example.test"})
    assert r.status_code == 200
    assert _approve(c, first).status_code == 410                      # superseded
    second = _token(c, to="other.parent@example.test")
    assert _approve(c, second).status_code == 200


def test_approval_needs_the_box_ticked_and_a_name(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    token = _token(c)
    assert _approve(c, token, agree=False).status_code == 422
    assert _approve(c, token, name="x").status_code == 422
    assert db.one("SELECT guardian_consent_at a FROM accounts WHERE id=?", (sid,))["a"] is None
    assert _approve(c, token).status_code == 200                      # the link survived the mistakes


def test_preview_shows_the_text_and_does_not_spend_the_link(env):
    c, _ = env
    _, h = _signup(c, name="Mira Kapoor", birth_year=2010, guardian_email=GUARD)
    c.post("/v1/guardian/request", headers=h, json={})
    token = _token(c)
    for _ in range(3):
        p = c.post("/v1/guardian/preview", json={"token": token}).json()
        assert p["kind"] == "approve" and p["student_first_name"] == "Mira"
        assert p["text"] == consent.consent_text() and p["text_version"] == consent.CONSENT_TEXT_VERSION
        assert "Kapoor" not in str(p) and KID not in str(p)
    assert _approve(c, token).status_code == 200
    again = c.post("/v1/guardian/preview", json={"token": _token(c, "guardian_confirmed")}).json()
    assert again["kind"] == "revoke" and again["revoked"] is False


def test_decline_keeps_ai_features_off_and_tells_the_student(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    assert c.post("/v1/guardian/decline", json={"token": _token(c)}).json() == {"declined": True}
    assert _typed_check_allowed(c, h) is False
    assert c.get("/v1/guardian", headers=h).json()["state"] == "declined"
    titles = [i["title"] for i in c.get("/v1/notifications", headers=h, params={"cartridge": "sat_math"}).json()["items"]]
    assert "Your parent or guardian did not approve" in titles
    assert c.get("/v1/guardian", headers=h).json()["can_request"] is True    # may ask again


def test_student_can_withdraw_and_the_student_sees_the_notice(env):
    c, _ = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    _approve(c, _token(c))
    r = c.post("/v1/guardian/revoke", headers=h, json={})
    assert r.json() == {"revoked": True, "changed": True, "by": "student"}
    assert _typed_check_allowed(c, h) is False
    assert c.post("/v1/guardian/revoke", json={}).status_code == 401           # needs a session without a token
    titles = [i["title"] for i in c.get("/v1/notifications", headers=h, params={"cartridge": "sat_math"}).json()["items"]]
    assert "Parent approval was withdrawn" in titles
    # approving again after a withdrawal works with a fresh request
    c.post("/v1/guardian/request", headers=h, json={})
    assert _approve(c, _token(c)).status_code == 200 and _typed_check_allowed(c, h) is True


def test_under_13_unknown_age_and_adults_cannot_ask(env):
    c, db = env
    _, h13 = _signup(c, "young@example.test", birth_year=2018, guardian_email=GUARD)
    r = c.post("/v1/guardian/request", headers=h13, json={})
    assert r.status_code == 403 and r.json()["code"] == "under_13"
    _, hu = _signup(c, "unknown@example.test")
    r = c.post("/v1/guardian/request", headers=hu, json={"guardian_email": GUARD})
    assert r.status_code == 403 and r.json()["code"] == "age_unverified"
    _, ha = _signup(c, "adult@example.test", birth_year=1990)
    r = c.post("/v1/guardian/request", headers=ha, json={"guardian_email": GUARD})
    assert r.status_code == 409 and r.json()["code"] == "consent_not_applicable"
    assert c.get("/v1/guardian", headers=h13).json()["state"] == "under_13"
    assert c.get("/v1/guardian", headers=hu).json()["state"] == "unknown_age"
    assert c.get("/v1/guardian", headers=ha).json()["state"] == "adult"


def test_a_confirmation_can_never_unlock_an_under_13_account(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    token = _token(c)
    with db.tx() as conn:
        conn.execute("UPDATE accounts SET birth_year=2018 WHERE id=?", (sid,))     # became under 13
    r = _approve(c, token)
    assert r.status_code == 409 and r.json()["code"] == "consent_not_applicable"
    assert db.one("SELECT guardian_consent_at a FROM accounts WHERE id=?", (sid,))["a"] is None
    assert consent.student_status(db, sid) == consent.UNDER_13


def test_guardian_email_must_be_valid_and_not_the_students_own(env):
    c, _ = env
    _, h = _signup(c, birth_year=2010, guardian_email=GUARD)
    r = c.post("/v1/guardian/request", headers=h, json={"guardian_email": KID.upper()})
    assert r.status_code == 422 and r.json()["code"] == "guardian_email_same"
    r = c.post("/v1/guardian/request", headers=h, json={"guardian_email": "not-an-email"})
    assert r.status_code == 422 and r.json()["code"] == "guardian_email_required"


def test_requests_are_rate_limited_per_student(env):
    c, _ = env
    _, h = _minor(c)
    for _ in range(3):
        assert c.post("/v1/guardian/request", headers=h, json={}).status_code == 200
    r = c.post("/v1/guardian/request", headers=h, json={})
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"


def test_without_email_configured_in_production_the_request_fails_clearly_and_logs_no_link(
        tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "g" * 32)
    monkeypatch.setenv("PREPZY_ENV", "production")
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")   # this test is about the guardian email, not sign-up
    monkeypatch.delenv("PREPZY_SMTP_HOST", raising=False)
    db = Store(":memory:")
    c = TestClient(create_app(db=db, serve_web=False,
                              store=ProfileStore(tmp_path / "p", b"profile-secret-for-guardian-flow")),
                   raise_server_exceptions=False)
    _, h = _minor(c)
    r = c.post("/v1/guardian/request", headers=h, json={})
    assert r.status_code == 503 and r.json()["code"] == "consent_email_unavailable"
    assert c.app.state.mailer.outbox == []
    assert db.one("SELECT COUNT(*) n FROM guardian_requests")["n"] == 0


def test_set_age_once_for_accounts_without_a_birth_year(env):
    c, _ = env
    _, h = _signup(c, "sso-like@example.test")
    assert c.get("/v1/guardian", headers=h).json()["state"] == "unknown_age"
    r = c.post("/v1/me/age", headers=h, json={"birth_year": 2011})
    assert r.status_code == 422 and r.json()["code"] == "guardian_email_required"
    r = c.post("/v1/me/age", headers=h, json={"birth_year": 2011, "guardian_email": GUARD})
    assert r.status_code == 200 and r.json()["consent"]["state"] == "none"
    again = c.post("/v1/me/age", headers=h, json={"birth_year": 1990})
    assert again.status_code == 409 and again.json()["code"] == "age_already_set"
    _, h2 = _signup(c, "grown@example.test")
    assert c.post("/v1/me/age", headers=h2, json={"birth_year": 1990}).json()["consent"]["state"] == "adult"


def test_set_age_to_under_13_blocks_everything_and_asking_is_refused(env):
    c, _ = env
    _, h = _signup(c, "tiny@example.test")
    r = c.post("/v1/me/age", headers=h, json={"birth_year": 2018, "guardian_email": GUARD})
    assert r.status_code == 200 and r.json()["consent"]["state"] == "under_13"
    assert c.post("/v1/guardian/request", headers=h, json={}).status_code == 403


def test_public_token_routes_are_throttled_against_guessing(env):
    c, _ = env
    codes = [c.post("/v1/guardian/preview", json={"token": f"gc1.{i}.9.zz"}).status_code for i in range(32)]
    assert codes[:30] == [410] * 30 and codes[-1] == 429


def test_erasure_and_export_cover_the_consent_tables(env):
    c, db = env
    sid, h = _minor(c)
    c.post("/v1/guardian/request", headers=h, json={})
    _approve(c, _token(c))
    assert erasure.COVERAGE["guardian_requests"] == erasure.COVERAGE["guardian_consents"] == erasure.DELETE
    export = c.get("/v1/me/export", headers=h).json()
    assert export["tables"]["guardian_consents"][0]["text_version"] == consent.CONSENT_TEXT_VERSION
    assert c.post("/v1/me/erase", headers=h, json={"password": PW, "confirm": "ERASE MY DATA"}).status_code == 200
    for t in ("guardian_requests", "guardian_consents"):
        assert db.one(f"SELECT COUNT(*) n FROM {t} WHERE student=?", (sid,))["n"] == 0


def test_published_consent_text_is_pinned_by_hash():
    # If this fails you edited a published consent text. Add a new version instead: stored
    # evidence points at a version and the hash of what the guardian actually read.
    pinned = {"2026-11-v1": "f568e51539b2f94ad9933c8492e2e4f3cfacb14adb710182c035bc1bfbfc3901",
              "2026-11-v2": "b96738490c05ada63684f8df38c113a5c41ffaa1c08e6a434299ed46e306bcf2"}   # round 3: retention wording matches the Privacy Notice
    for version, digest in pinned.items():
        assert hashlib.sha256(consent.consent_text(version).encode()).hexdigest() == digest, version
    assert consent.CONSENT_TEXT_VERSION in pinned
    assert "parent or legal guardian" in consent.consent_text() and "withdraw" in consent.consent_text()
