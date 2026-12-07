"""Password reset: signed, expiring, single-use, no email enumeration, ends every session."""

import re
import time

import pytest
from fastapi.testclient import TestClient

from prepzy_check import retention
from prepzy_check.accounts import RESET_LINK_MINUTES
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.notifications import Mailer

PW = "OldPassword9!"


@pytest.fixture()
def env(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "r" * 32)
    monkeypatch.delenv("PREPZY_ENV", raising=False)
    from prepzy_check import app_routes
    monkeypatch.setattr(app_routes, "RESETS_PER_IP_PER_HOUR", 1000)    # the IP limit has its own test
    db = Store(":memory:")
    client = TestClient(create_app(serve_web=False, db=db))
    return client, db


def _signup(client, email="stu@example.test"):
    r = client.post("/v1/auth/signup", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    return r.json()


def _token_from_mail(client, email="stu@example.test"):
    mail = client.app.state.mailer.last(to=email, kind="password_reset")
    assert mail, "no reset mail was sent"
    return re.search(r"/reset#(pr1\.[\w.\-]+)", mail["body"]).group(1)


def test_reset_flow_changes_password_and_ends_every_session(env):
    c, _ = env
    s = _signup(c)
    assert c.post("/v1/auth/forgot", json={"email": "stu@example.test"}).status_code == 200
    token = _token_from_mail(c)
    r = c.post("/v1/auth/reset", json={"token": token, "new_password": "BrandNewPass1"})
    assert r.status_code == 200 and r.json() == {"reset": True}
    # the old password and the old session are dead; the new password works
    assert c.post("/v1/auth/signin", json={"email": "stu@example.test", "password": PW}).status_code == 401
    assert c.get("/v1/me", headers={"Authorization": "Bearer " + s["token"]}).status_code == 401
    assert c.post("/v1/auth/refresh", json={"refresh_token": s["refresh_token"]}).status_code == 401
    assert c.post("/v1/auth/signin", json={"email": "stu@example.test",
                                           "password": "BrandNewPass1"}).status_code == 200


def test_link_is_single_use(env):
    c, _ = env
    _signup(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    token = _token_from_mail(c)
    assert c.post("/v1/auth/reset", json={"token": token, "new_password": "FirstChoice99"}).status_code == 200
    again = c.post("/v1/auth/reset", json={"token": token, "new_password": "SecondChoice99"})
    assert again.status_code == 410 and again.json()["code"] == "reset_link_invalid"
    assert c.post("/v1/auth/signin", json={"email": "stu@example.test",
                                           "password": "FirstChoice99"}).status_code == 200


def test_link_expires(env):
    c, db = env
    _signup(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    token = _token_from_mail(c)
    # the expiry is inside the signed token; moving the clock past it must refuse the link
    exp = int(token.split(".")[2])
    real = time.time
    try:
        time.time = lambda: exp + 1
        r = c.post("/v1/auth/reset", json={"token": token, "new_password": "TooLateNow99"})
    finally:
        time.time = real
    assert r.status_code == 410 and r.json()["code"] == "reset_link_invalid"
    assert exp - int(real()) <= RESET_LINK_MINUTES * 60


def test_tampered_malformed_and_foreign_tokens_are_refused_identically(env):
    c, _ = env
    _signup(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    token = _token_from_mail(c)
    tag, rid, exp, mac = token.split(".")
    bad = [f"{tag}.{rid}.{int(exp) + 3600}.{mac}",          # extended expiry
           f"{tag}.{rid}.{exp}.{mac[:-1]}{'0' if mac[-1] != '0' else '1'}",
           f"{tag}.otherid.{exp}.{mac}", "garbage", "", "a.b.c", "pr1.x.y.z", token + ".extra"]
    bodies = set()
    for t in bad:
        r = c.post("/v1/auth/reset", json={"token": t, "new_password": "WontWork1234"})
        assert r.status_code in (410, 422), (t, r.status_code)
        if r.status_code == 410:
            bodies.add(r.text)
    assert len(bodies) == 1, "every refusal reads the same"
    # the real token still works afterwards
    assert c.post("/v1/auth/reset", json={"token": token, "new_password": "StillValid123"}).status_code == 200


def test_a_link_dies_when_the_password_changes_another_way(env):
    c, _ = env
    s = _signup(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    token = _token_from_mail(c)
    r = c.post("/v1/auth/password", headers={"Authorization": "Bearer " + s["token"]},
               json={"current_password": PW, "new_password": "ChangedElsewhere9"})
    assert r.status_code == 200
    assert c.post("/v1/auth/reset", json={"token": token, "new_password": "AttackerPass99"}).status_code == 410


def test_a_newer_link_does_not_revive_or_break_an_older_one_but_use_voids_all(env):
    c, _ = env
    _signup(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    first = _token_from_mail(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    second = _token_from_mail(c)
    assert first != second
    assert c.post("/v1/auth/reset", json={"token": second, "new_password": "UsedTheSecond1"}).status_code == 200
    assert c.post("/v1/auth/reset", json={"token": first, "new_password": "UsedTheFirst12"}).status_code == 410


def test_no_email_enumeration_in_responses_or_rate_limit_behaviour(env):
    c, _ = env
    _signup(c)
    known = c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    unknown = c.post("/v1/auth/forgot", json={"email": "nobody@example.test"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert c.app.state.mailer.last(to="nobody@example.test") is None
    # past the per-address limit the reply is still the same 200 body (it just sends nothing)
    replies = [c.post("/v1/auth/forgot", json={"email": "stu@example.test"}) for _ in range(5)]
    assert all(r.status_code == 200 and r.json() == known.json() for r in replies)
    sent = [m for m in c.app.state.mailer.outbox if m["to"] == "stu@example.test" and m.get("kind") != "verify_email"]
    assert len(sent) == 3
    # an address with no account is throttled the same way (identical behaviour either side)
    more = [c.post("/v1/auth/forgot", json={"email": "nobody@example.test"}) for _ in range(5)]
    assert all(r.status_code == 200 and r.json() == known.json() for r in more)


def test_work_is_the_same_for_known_and_unknown_addresses(env):
    c, db = env
    _signup(c)
    before = db.one("SELECT COUNT(*) n FROM password_resets")["n"]
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    c.post("/v1/auth/forgot", json={"email": "ghost@example.test"})
    assert db.one("SELECT COUNT(*) n FROM password_resets")["n"] == before + 2
    ghost = db.one("SELECT student FROM password_resets WHERE student=''")
    assert ghost is not None
    # a ghost row can never be redeemed
    acc = c.app.state.accounts
    tok = acc.request_reset("ghost2@example.test")
    assert tok is None


def test_ip_rate_limit_is_a_429_with_retry_after(env, monkeypatch):
    from prepzy_check import app_routes
    monkeypatch.setattr(app_routes, "RESETS_PER_IP_PER_HOUR", 10)
    c, _ = env
    for i in range(10):
        assert c.post("/v1/auth/forgot", json={"email": f"x{i}@example.test"}).status_code == 200
    r = c.post("/v1/auth/forgot", json={"email": "x11@example.test"})
    assert r.status_code == 429 and r.json()["code"] == "rate_limited" and r.json()["retry_after"] == 3600


def test_weak_new_password_is_refused_without_spending_the_link(env):
    c, _ = env
    _signup(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    token = _token_from_mail(c)
    assert c.post("/v1/auth/reset", json={"token": token, "new_password": "short"}).status_code == 422
    assert c.post("/v1/auth/reset", json={"token": token, "new_password": "LongEnough123"}).status_code == 200


def test_reset_clears_the_sign_in_lockout(env):
    c, _ = env
    _signup(c)
    for _ in range(5):
        c.post("/v1/auth/signin", json={"email": "stu@example.test", "password": "wrong-one-x"})
    assert c.post("/v1/auth/signin", json={"email": "stu@example.test", "password": PW}).status_code == 429
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    token = _token_from_mail(c)
    c.post("/v1/auth/reset", json={"token": token, "new_password": "FreshStart1234"})
    assert c.post("/v1/auth/signin", json={"email": "stu@example.test",
                                           "password": "FreshStart1234"}).status_code == 200


def test_expired_rows_are_purged_and_erasure_covers_the_table(env):
    c, db = env
    s = _signup(c)
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    with db.tx() as conn:
        conn.execute("UPDATE password_resets SET expires=?", (int(time.time()) - 3 * 86400,))
    assert retention.purge_expired(db)["password_resets"] >= 1
    c.post("/v1/auth/forgot", json={"email": "stu@example.test"})
    from prepzy_check import erasure
    assert erasure.COVERAGE["password_resets"] == erasure.DELETE
    r = c.post("/v1/me/erase", headers={"Authorization": "Bearer " + s["token"]},
               json={"password": PW, "confirm": "ERASE MY DATA"})
    assert r.status_code == 200
    assert db.one("SELECT COUNT(*) n FROM password_resets WHERE student=?", (s["student_id"],))["n"] == 0


def test_mailer_backends():
    dev = Mailer(env={})
    assert dev.send("a@x.test", "s", "link: http://x/#reset/abc") is True
    assert dev.last(to="a@x.test")["body"].endswith("abc")
    prod = Mailer(env={"PREPZY_ENV": "production"})
    assert prod.available is False and prod.send("a@x.test", "s", "secret link") is False
    assert prod.outbox == [], "production without SMTP must not keep or log links"
    assert Mailer(env={"PREPZY_ENV": "production", "PREPZY_SMTP_HOST": "smtp.example.test"}).available
