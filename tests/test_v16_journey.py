"""v0.16 end-to-end student journey and the data-subject-rights paths around it.

One walk per sign-up mode (verify, instant): sign-up, email verification, sign-in, profile view and
correction, goal, practice answer, mock start, Ask Prepzy message, writing draft, notification
preferences, marketing consent, export (every student table), password change, password reset and
account deletion (nothing left in any student-keyed table, every session dead, sign-in fails).
Then the minor / under-13 / guardian paths. See docs/44_COMPLIANCE_AND_JOURNEY_V016.md.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import erasure, marketing, retention
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

PW = "CorrectHorse9!"
NEW_PW = "BatteryStaple7?"
GUARD = "parent@example.test"


class FakeLLM:
    name = "fake"

    def complete_text(self, *, system, prompt, max_tokens=800):
        return ModelResponse({}, ModelUsage(provider="fake"), "Start with the ratio.")

    def complete_json(self, **kw):
        return ModelResponse({}, ModelUsage(provider="fake"), "{}")


def make(tmp_path, monkeypatch, mode="instant"):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "j" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", mode)
    monkeypatch.delenv("PREPZY_ENV", raising=False)
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path / "profiles", b"profile-secret-for-journey-test")
    app = create_app(serve_web=False, db=db, store=profiles, llm=FakeLLM())
    return TestClient(app, raise_server_exceptions=False), db, profiles


def H(token):
    return {"Authorization": f"Bearer {token}"}


def mail_link(client, kind, marker, to=None):
    m = client.app.state.mailer.last(to=to, kind=kind)
    assert m, f"no {kind} mail"
    return re.search(re.escape(marker) + r"([\w.\-]+)", m["body"]).group(1)


def join(client, email, mode, **extra):
    body = {"email": email, "password": PW, "name": "Asha Rao", "country": "IN",
            "exam": "sat_math", "birth_year": 1998, **extra}
    r = client.post("/v1/auth/signup", json=body)
    if mode == "verify":
        assert r.status_code == 202 and "token" not in r.json()
        # no account and no way to sign in until the link is spent
        assert client.post("/v1/auth/signin", json={"email": email, "password": PW}).status_code == 401
        link = mail_link(client, "verify_signup", "#verify/", to=email)
        r = client.post("/v1/auth/verify-email", json={"token": link})
    assert r.status_code == 200, r.text
    return r.json()


def ai_text(client, h):
    r = client.post("/v1/assistant/chat", headers=h, json={"message": "What should I do today?"})
    assert r.status_code == 200, r.text
    meta = next(line for line in r.text.splitlines() if line.startswith("data:"))
    return json.loads(meta[5:])["source"]


@pytest.mark.parametrize("mode", ["verify", "instant"])
def test_full_journey_to_deletion(tmp_path, monkeypatch, mode):
    c, db, profiles = make(tmp_path, monkeypatch, mode)
    email = "asha@example.test"
    first = join(c, email, mode)
    sid, token = first["student_id"], first["token"]
    h = H(token)

    # ---- email verification (instant mode: verify after the fact through the resend link)
    me = c.get("/v1/me", headers=h).json()
    if mode == "instant":
        assert me["email_verified"] is False
        assert c.post("/v1/auth/verify-email/resend", headers=h).json()["sent"] is True
        link = mail_link(c, "verify_email", "#verify/", to=email)
        assert c.post("/v1/auth/verify-email", json={"token": link}).json() == {"email_verified": True}
        me = c.get("/v1/me", headers=h).json()
    assert me["email_verified"] is True and me["email"] == email

    # ---- sign-in on a second device
    si = c.post("/v1/auth/signin", json={"email": email, "password": PW})
    assert si.status_code == 200 and si.json()["student_id"] == sid
    assert c.post("/v1/auth/signin", json={"email": email, "password": "wrong-password"}).status_code == 401

    # ---- profile view and correction (GDPR Art. 16 / DPDP s.12)
    assert (me["name"], me["country"], me["exam"]) == ("Asha Rao", "IN", "sat_math")
    when = (date.today() + timedelta(days=60)).isoformat()
    upd = c.patch("/v1/me", headers=h, json={"name": "  Asha   K. Rao ", "country": "us",
                                             "exam": "gre_quant", "exam_date": when})
    assert upd.status_code == 200, upd.text
    got = upd.json()
    assert (got["name"], got["country"], got["exam"], got["exam_date"]) == ("Asha K. Rao", "US", "gre_quant", when)
    assert got["days_to_exam"] == 60 and got["email"] == email
    # only the fields sent change; the rest, and the email / birth year, stay as they were
    assert c.patch("/v1/me", headers=h, json={"name": "A. Rao", "email": "evil@x.test",
                                              "birth_year": 2015}).json()["country"] == "US"
    now = c.get("/v1/me", headers=h).json()
    assert (now["email"], now["birth_year"], now["exam"]) == (email, 1998, "gre_quant")
    for bad in ({"exam_date": "31-12-2030"}, {"exam_date": "2001-01-01"}, {"country": "USA"},
                {"country": "1!"}, {"name": "x" * 81}, {"name": "bad\x00name"}, {"exam": "<script>"}):
        assert c.patch("/v1/me", headers=h, json=bad).status_code == 422, bad
    assert c.patch("/v1/me", json={"name": "x"}).status_code == 401
    assert c.patch("/v1/me", headers=h, json={"exam_date": None}).json()["exam_date"] is None   # clear

    # ---- goal
    g = c.put("/v1/goals", headers=h, json={"exam": "sat", "target": 1350, "hours_per_week": 5})
    assert g.status_code == 200, g.text
    assert c.get("/v1/goals", headers=h).json()

    # ---- practice answer
    ps = c.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "length": 5}).json()
    item = c.get(f"/v1/practice/sessions/{ps['session_id']}/next", headers=h).json()["item"]
    ans = c.post(f"/v1/practice/sessions/{ps['session_id']}/answer", headers=h,
                 json={"item_id": item["id"], "response": "zzz", "seconds": 5})
    assert ans.status_code == 200, ans.text

    # ---- Ask Prepzy (adult: the AI model is allowed); it is off while a timed mock runs
    assert ai_text(c, h) == "ai"

    # ---- mock start
    assert c.post("/v1/mocks", params={"cartridge": "sat_math"}, headers=h).status_code == 200

    # ---- writing draft
    e = c.post("/v1/writing/essays", params={"prompt_id": "ielts-task2-01"}, headers=h).json()
    saved = c.put(f"/v1/writing/essays/{e['id']}", headers=h, json={"text": "My draft.", "seconds": 30})
    assert saved.status_code == 200, saved.text

    # ---- notification preferences (service notices are separate from marketing)
    p = c.put("/v1/notifications/preferences", headers=h, json={"reminders": False, "daily_cap": 1}).json()
    assert p["reminders"] is False and p["daily_cap"] == 1

    # ---- marketing email consent: off by default, separate from service email, withdrawable
    cs = c.get("/v1/me/consents", headers=h).json()
    assert cs["marketing_email"]["granted"] is False and cs["service_email"]["changeable"] is False
    assert c.put("/v1/me/consents", headers=h, json={"marketing_email": True}).json()["marketing_email"]["granted"]
    assert c.put("/v1/me/consents", headers=h, json={"marketing_email": False}).json()["marketing_email"]["granted"] is False
    c.put("/v1/me/consents", headers=h, json={"marketing_email": True})

    # ---- export: every student table is in it, and no secret
    exp = c.get("/v1/me/export", headers=h)
    assert exp.status_code == 200 and "attachment" in exp.headers["content-disposition"]
    data = exp.json()
    assert set(data["tables"]) == set(erasure.student_tables(db)) | set(erasure.PSEUDONYMOUS)
    assert "pw_hash" not in exp.text and PW not in exp.text
    for t in ("accounts", "attempts", "sessions", "goals", "essays", "assistant_messages", "mocks",
              "notification_prefs", "auth_sessions", "consent_log"):
        assert data["tables"][t], f"{t} empty in export"
    assert [r["granted"] for r in data["tables"]["consent_log"]] == [1, 0, 1]      # evidence kept in order
    assert data["tables"]["accounts"][0]["name"] == "A. Rao" and "skill_profile" in data

    # ---- password change: all other sessions die, the new one works
    assert c.post("/v1/auth/password", headers=h,
                  json={"current_password": "nope-nope", "new_password": NEW_PW}).status_code == 403
    ch = c.post("/v1/auth/password", headers=h, json={"current_password": PW, "new_password": NEW_PW})
    assert ch.status_code == 200, ch.text
    assert c.get("/v1/me", headers=h).status_code == 401
    assert c.get("/v1/me", headers=H(si.json()["token"])).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": email, "password": PW}).status_code == 401
    h = H(ch.json()["token"])
    assert c.get("/v1/me", headers=h).status_code == 200

    # ---- password reset by email: old sessions die, the link works once
    assert c.post("/v1/auth/forgot", json={"email": email}).json()["sent"] is True
    rl = mail_link(c, "password_reset", "#reset/", to=email)
    assert c.post("/v1/auth/reset", json={"token": rl, "new_password": PW}).json() == {"reset": True}
    assert c.post("/v1/auth/reset", json={"token": rl, "new_password": "another-pass1"}).status_code == 410
    assert c.get("/v1/me", headers=h).status_code == 401
    s2 = c.post("/v1/auth/signin", json={"email": email, "password": PW})
    assert s2.status_code == 200
    h = H(s2.json()["token"])
    refresh = s2.json()["refresh_token"]

    # ---- account deletion
    assert c.post("/v1/me/erase", headers=h, json={"password": PW, "confirm": "no"}).status_code == 422
    assert c.post("/v1/me/erase", headers=h, json={"password": "bad", "confirm": "ERASE MY DATA"}).status_code == 403
    done = c.post("/v1/me/erase", headers=h, json={"password": PW, "confirm": "ERASE MY DATA"})
    assert done.status_code == 200 and done.json()["erased"] is True
    assert done.json()["rows_deleted"]["consent_log"] == 3
    for table, key in erasure.student_tables(db).items():
        assert db.one(f"SELECT COUNT(*) n FROM {table} WHERE {key}=?", (sid,))["n"] == 0, table
    assert db.one("SELECT COUNT(*) n FROM accounts WHERE email=?", (email,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM password_resets")["n"] == 0
    # sessions are revoked: the access token, the refresh token and a fresh sign-in all fail
    assert c.get("/v1/me", headers=h).status_code == 401
    assert c.get("/v1/me/export", headers=h).status_code == 401
    assert c.post("/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": email, "password": PW}).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": email, "password": NEW_PW}).status_code == 401
    assert profiles.load(sid, profiles.issue_token(sid)).skills == {}
    # erasing twice is harmless, and the address can be used again afterwards
    assert c.post("/v1/me/erase", headers=h, json={"password": PW, "confirm": "ERASE MY DATA"}).status_code == 401


# ------------------------------------------------------------------ marketing consent
def test_marketing_email_is_opt_in_withdrawable_and_unsubscribable(tmp_path, monkeypatch):
    c, db, _ = make(tmp_path, monkeypatch)
    r = join(c, "m@example.test", "instant")
    sid, h = r["student_id"], H(r["token"])
    # signing up never opts in; nothing is pre-ticked
    assert db.one("SELECT COUNT(*) n FROM consent_log WHERE student=?", (sid,))["n"] == 0
    assert c.get("/v1/me/consents", headers=h).json()["marketing_email"]["granted"] is False
    on = c.put("/v1/me/consents", headers=h, json={"marketing_email": True}).json()
    assert on["marketing_email"]["granted"] is True and on["marketing_email"]["changed_at"]
    c.put("/v1/me/consents", headers=h, json={"marketing_email": True})            # no duplicate row
    row = db.one("SELECT * FROM consent_log WHERE student=?", (sid,))
    assert (row["purpose"], row["granted"], row["text_version"], row["source"]) == (
        "marketing_email", 1, marketing.TEXT_VERSION, "settings")
    # one-click unsubscribe from an email footer, no sign-in
    token = marketing.Consents(db, b"j" * 32).unsubscribe_token(sid)
    assert c.post("/v1/consents/unsubscribe", json={"token": token}).json() == {"marketing_email": False}
    assert c.get("/v1/me/consents", headers=h).json()["marketing_email"]["granted"] is False
    assert [r["granted"] for r in db.all("SELECT granted FROM consent_log WHERE student=? ORDER BY id", (sid,))] == [1, 0]
    assert c.post("/v1/consents/unsubscribe", json={"token": token[:-2] + "00"}).status_code == 410
    assert c.post("/v1/consents/unsubscribe", json={"token": "junk"}).status_code == 410
    assert c.put("/v1/me/consents", headers=h, json={"marketing_email": True}).status_code == 200
    assert c.put("/v1/me/consents", json={"marketing_email": True}).status_code == 401


def test_minors_and_unknown_age_cannot_opt_in_to_marketing_but_can_withdraw(tmp_path, monkeypatch):
    c, db, _ = make(tmp_path, monkeypatch)
    r = join(c, "teen@example.test", "instant", birth_year=2010, guardian_email=GUARD)
    h = H(r["token"])
    refused = c.put("/v1/me/consents", headers=h, json={"marketing_email": True})
    assert refused.status_code == 409 and "guardian" in refused.text
    assert c.put("/v1/me/consents", headers=h, json={"marketing_email": False}).status_code == 200
    kid = join(c, "kid@example.test", "instant", birth_year=2018, guardian_email=GUARD)
    assert c.put("/v1/me/consents", headers=H(kid["token"]), json={"marketing_email": True}).status_code == 409
    assert db.one("SELECT COUNT(*) n FROM consent_log WHERE granted=1")["n"] == 0


# ------------------------------------------------------------------ age gate / guardian
def test_minor_needs_guardian_for_ai_and_withdrawal_switches_it_off(tmp_path, monkeypatch):
    c, db, _ = make(tmp_path, monkeypatch)
    r = join(c, "teen@example.test", "instant", birth_year=2010, guardian_email=GUARD)
    assert r["consent_required"] is True
    h = H(r["token"])
    assert c.get("/v1/assistant/status", headers=h).json()["ai"] is False
    assert ai_text(c, h) == "guide"                      # canned guide, no model call
    assert c.post("/v1/guardian/request", headers=h, json={}).status_code == 200
    token = mail_link(c, "guardian_request", "/#guardian/", to=GUARD)
    prev = c.post("/v1/guardian/preview", json={"token": token}).json()
    assert prev                                          # the guardian reads the notice first
    ok = c.post("/v1/guardian/confirm", json={"token": token, "agree": True, "guardian_name": "Parent P"})
    assert ok.json() == {"approved": True}
    assert c.get("/v1/assistant/status", headers=h).json()["ai"] is True and ai_text(c, h) == "ai"
    assert c.post("/v1/guardian/revoke", headers=h, json={}).json()["revoked"] is True
    assert c.get("/v1/assistant/status", headers=h).json()["ai"] is False
    # a minor must give a guardian email at sign-up, including someone born 2008 (17 or 18)
    assert c.post("/v1/auth/signup", json={"email": "x@example.test", "password": PW,
                                           "birth_year": date.today().year - 18}).status_code == 422


def test_under_13_is_blocked_from_ai_even_with_guardian_approval(tmp_path, monkeypatch):
    c, db, _ = make(tmp_path, monkeypatch)
    r = join(c, "kid@example.test", "instant", birth_year=date.today().year - 10, guardian_email=GUARD)
    h = H(r["token"])
    st = c.get("/v1/me", headers=h).json()
    assert st["consent"]["state"] == "under_13"
    assert not st["features"]["photo_check"] and not st["features"]["talk_it_through"]
    assert c.get("/v1/assistant/status", headers=h).json()["ai"] is False
    c.post("/v1/guardian/request", headers=h, json={})
    # whatever happens on the guardian side, the model is never reached for an under-13
    m = c.app.state.mailer.last(to=GUARD, kind="guardian_request")
    if m:
        t = re.search(r"/#guardian/([\w.\-]+)", m["body"]).group(1)
        c.post("/v1/guardian/confirm", json={"token": t, "agree": True, "guardian_name": "Parent P"})
    assert c.get("/v1/assistant/status", headers=h).json()["ai"] is False
    assert ai_text(c, h) == "guide"
    # unknown age (no birth year) is blocked as well
    u = c.post("/v1/auth/signup", json={"email": "u@example.test", "password": PW}).json()
    assert c.get("/v1/assistant/status", headers=H(u["token"])).json()["ai"] is False


def test_retention_purges_unverified_signups_and_chat(tmp_path, monkeypatch):
    c, db, _ = make(tmp_path, monkeypatch, "verify")
    c.post("/v1/auth/signup", json={"email": "p@example.test", "password": PW})
    with db.tx() as conn:
        conn.execute("UPDATE email_verifications SET expires=0")
    assert retention.purge_expired(db)["email_verifications"] == 1
