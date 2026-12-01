"""Auth lifecycle: expiry, refresh rotation, logout, password change, rate limiting."""

import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from prepzy_check import accounts as accounts_mod
from prepzy_check import retention
from prepzy_check.accounts import Accounts
from prepzy_check.api import create_app
from prepzy_check.db import Store


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    db = Store(":memory:")
    client = TestClient(create_app(serve_web=False, db=db))
    return client, db


def _bearer(tok):
    return {"Authorization": "Bearer " + tok}


def _signup(client, email="a@b.co"):
    r = client.post("/v1/auth/signup", json={"email": email, "password": "longpass1"})
    assert r.status_code == 200, r.text
    return r.json()


def _me(client, tok):
    return client.get("/v1/me", headers=_bearer(tok)).status_code


def test_signup_and_signin_issue_short_access_and_refresh_tokens(env):
    c, _ = env
    s = _signup(c)
    assert s["expires_in"] == accounts_mod.ACCESS_TOKEN_SECONDS <= 3600
    assert s["refresh_token"].startswith("rt_") and s["refresh_token"] != s["token"]
    assert _me(c, s["token"]) == 200
    i = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).json()
    assert _me(c, i["token"]) == 200 and i["token"] != s["token"]


def test_expired_access_token_is_rejected_but_refresh_recovers(env):
    c, _ = env
    s = _signup(c)
    acc = c.app.state.accounts
    sid = s["token"].split(".")[3]
    old = acc._access(s["student_id"], sid, 0, now=int(time.time()) - 2 * accounts_mod.ACCESS_TOKEN_SECONDS)
    r = c.get("/v1/me", headers=_bearer(old))
    assert r.status_code == 401 and "expired" in r.json()["detail"]
    fresh = c.post("/v1/auth/refresh", json={"refresh_token": s["refresh_token"]})
    assert fresh.status_code == 200 and _me(c, fresh.json()["token"]) == 200


def test_refresh_rotates_and_reuse_of_a_spent_token_kills_the_session(env):
    c, _ = env
    s = _signup(c)
    r1 = c.post("/v1/auth/refresh", json={"refresh_token": s["refresh_token"]}).json()
    assert r1["refresh_token"] != s["refresh_token"]
    # the spent token is replayed (copied by an attacker): rejected AND the session ends
    replay = c.post("/v1/auth/refresh", json={"refresh_token": s["refresh_token"]})
    assert replay.status_code == 401
    assert _me(c, r1["token"]) == 401
    assert c.post("/v1/auth/refresh", json={"refresh_token": r1["refresh_token"]}).status_code == 401
    assert c.post("/v1/auth/refresh", json={"refresh_token": "rt_nonsense"}).status_code == 401


def test_refresh_token_expiry_and_absolute_session_cap(env):
    c, db = env
    s = _signup(c)
    with db.tx() as conn:
        conn.execute("UPDATE refresh_tokens SET expires=?", (int(time.time()) - 5,))
    assert c.post("/v1/auth/refresh", json={"refresh_token": s["refresh_token"]}).status_code == 401
    s2 = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).json()
    with db.tx() as conn:
        conn.execute("UPDATE auth_sessions SET expires=? WHERE sid=?",
                     (int(time.time()) - 5, s2["token"].split(".")[3]))
    assert c.post("/v1/auth/refresh", json={"refresh_token": s2["refresh_token"]}).status_code == 401
    assert _me(c, s2["token"]) == 401


def test_logout_revokes_this_device_immediately_and_only_this_device(env):
    c, _ = env
    _signup(c)
    phone = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).json()
    laptop = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).json()
    assert c.post("/v1/auth/logout", headers=_bearer(phone["token"])).status_code == 200
    assert _me(c, phone["token"]) == 401                       # not "until it expires"
    assert c.post("/v1/auth/refresh", json={"refresh_token": phone["refresh_token"]}).status_code == 401
    assert _me(c, laptop["token"]) == 200
    # logging out twice, or with a dead token, is harmless; refresh token alone also works
    assert c.post("/v1/auth/logout", headers=_bearer(phone["token"])).status_code == 200
    assert c.post("/v1/auth/logout", json={"refresh_token": laptop["refresh_token"]}).status_code == 200
    assert _me(c, laptop["token"]) == 401


def test_logout_all_ends_every_session(env):
    c, _ = env
    a = _signup(c)
    b = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).json()
    assert c.post("/v1/auth/logout-all").status_code == 401
    assert c.post("/v1/auth/logout-all", headers=_bearer(a["token"])).status_code == 200
    assert _me(c, a["token"]) == 401 and _me(c, b["token"]) == 401
    assert c.post("/v1/auth/refresh", json={"refresh_token": b["refresh_token"]}).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).status_code == 200


def test_password_change_invalidates_all_old_tokens(env):
    c, _ = env
    a = _signup(c)
    b = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).json()
    body = {"current_password": "longpass1", "new_password": "brand-new-pass2"}
    assert c.post("/v1/auth/password", json=body).status_code == 401
    bad = c.post("/v1/auth/password", headers=_bearer(a["token"]),
                 json={"current_password": "WRONG-pass", "new_password": "brand-new-pass2"})
    assert bad.status_code == 403 and _me(c, a["token"]) == 200
    assert c.post("/v1/auth/password", headers=_bearer(a["token"]),
                  json={"current_password": "longpass1", "new_password": "short"}).status_code == 422
    r = c.post("/v1/auth/password", headers=_bearer(a["token"]), json=body)
    assert r.status_code == 200
    assert _me(c, a["token"]) == 401 and _me(c, b["token"]) == 401          # both old devices
    assert c.post("/v1/auth/refresh", json={"refresh_token": a["refresh_token"]}).status_code == 401
    assert _me(c, r.json()["token"]) == 200                                 # this device continues
    assert c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "brand-new-pass2"}).status_code == 200


def test_tampered_legacy_and_foreign_tokens_fail_closed_never_500(env):
    c, db = env
    a = _signup(c)
    other = _signup(c, "o@b.co")
    parts = a["token"].split(".")
    cases = [
        a["token"][:-1] + ("0" if a["token"][-1] != "0" else "1"),            # bad mac
        ".".join(parts[:2] + ["1"] + parts[3:]),                              # token_version edited
        ".".join([other["student_id"]] + parts[1:]),                          # swapped identity
        ".".join(parts[:3] + [other["token"].split(".")[3], parts[4]]),       # swapped session
        "s_x.9999999999.deadbeef",                                            # legacy 3-part
        "é.é.é.é.é", "....", "", "Bearer", "a.b.c.d.e.f",
    ]
    for t in cases:
        r = c.get("/v1/me", headers={"Authorization": ("Bearer " + t).encode("latin-1")})
        assert r.status_code == 401, (t, r.status_code)
    with pytest.raises(accounts_mod.AuthError):
        c.app.state.accounts.verify("é.é.é.é.é")
    assert _me(c, a["token"]) == 200


def test_signin_rate_limit_per_email_survives_restart_and_success_resets(env):
    c, db = env
    _signup(c)
    for _ in range(4):
        assert c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "nope-nope"}).status_code == 401
    ok = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"})
    assert ok.status_code == 200                                              # success clears the count
    for _ in range(5):
        assert c.post("/v1/auth/signin", json={"email": "A@B.co", "password": "nope-nope"}).status_code == 401
    r = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"})
    assert r.status_code == 429 and r.headers["retry-after"]
    # the counter lives in the database, not process memory: a new Accounts object still blocks
    assert Accounts(db, b"y" * 32).blocked("signin-email:a@b.co", 5)
    assert "a@b.co" not in str(db.all("SELECT key FROM auth_throttle")[0]["key"])      # hashed


def test_signin_rate_limit_per_ip_across_many_emails(env):
    c, _ = env
    for i in range(accounts_mod.LOGIN_FAILS_PER_IP):
        assert c.post("/v1/auth/signin", json={"email": f"u{i}@b.co", "password": "x" * 9}).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": "fresh@b.co", "password": "x" * 9}).status_code == 429
    # a spoofed X-Forwarded-For does not buy a fresh quota
    r = c.post("/v1/auth/signin", json={"email": "fresh2@b.co", "password": "x" * 9},
               headers={"X-Forwarded-For": "203.0.113.9"})
    assert r.status_code == 429


def test_signup_is_rate_limited_per_ip(env):
    c, _ = env
    codes = [c.post("/v1/auth/signup", json={"email": f"n{i}@b.co", "password": "longpass1"}).status_code
             for i in range(accounts_mod.SIGNUPS_PER_IP_PER_HOUR + 1)]
    assert codes[:-1] == [200] * accounts_mod.SIGNUPS_PER_IP_PER_HOUR and codes[-1] == 429


def test_unknown_email_costs_the_same_hash_work_and_gives_the_same_message(env, monkeypatch):
    c, _ = env
    _signup(c)
    burned = []
    monkeypatch.setattr(accounts_mod, "_burn_time", lambda pw: burned.append(pw))
    ghost = c.post("/v1/auth/signin", json={"email": "ghost@b.co", "password": "whatever1"})
    wrong = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "whatever1"})
    assert ghost.status_code == wrong.status_code == 401
    assert ghost.json() == wrong.json() and burned == ["whatever1"]
    # the real dummy path runs without error
    accounts_mod._burn_time("x")


def test_auth_tables_are_purged_by_retention(env):
    c, db = env
    s = _signup(c)
    now = int(time.time())
    with db.tx() as conn:
        conn.execute("INSERT INTO auth_sessions(sid, student, created, expires, revoked_at) "
                     "VALUES ('dead', ?, 1, ?, NULL)", (s["student_id"], now - 3 * 86400))
        conn.execute("INSERT INTO auth_sessions(sid, student, created, expires, revoked_at) "
                     "VALUES ('rev', ?, 1, ?, ?)", (s["student_id"], now + 86400, now - 3 * 86400))
        conn.execute("INSERT INTO refresh_tokens(hash, sid, student, expires) VALUES ('h','dead',?,?)",
                     (s["student_id"], now - 3 * 86400))
        conn.execute("INSERT INTO auth_throttle(key, at) VALUES ('k', ?)", (now - 7200,))
        conn.execute("INSERT INTO auth_throttle(key, at) VALUES ('k2', ?)", (now,))
    out = retention.purge_expired(db)
    assert out["auth_sessions"] == 2 and out["refresh_tokens"] == 1 and out["auth_throttle"] == 1
    assert _me(c, s["token"]) == 200                          # live session untouched
