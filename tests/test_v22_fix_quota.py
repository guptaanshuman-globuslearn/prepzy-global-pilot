"""Brief 2.4: fix-loop answers use their own `remediation` counter, never the free practice allowance."""

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.billing import FREE_LIMITS, PAID_LIMITS, Billing
from prepzy_check.db import Store
from prepzy_check.limits import UNLIMITED


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "standard")
    return TestClient(create_app(serve_web=False, db=Store(":memory:")))


def _student(c, email="fix@example.test"):
    tok = c.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!",
                                          "birth_year": 1995}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def _mistake(c, h) -> str:
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": "sat-psd-001",
                                             "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"})
    assert r.status_code == 200
    return c.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["mistakes"][0]["id"]


def _used(c, h, kind):
    return c.get("/v1/me", headers=h).json()["entitlement"]["used_today"].get(kind, 0)


def _set_usage(c, kind, n):
    with c.app.state.student_db.tx() as conn:
        conn.execute("INSERT INTO usage(student, kind, day, n) SELECT id, ?, strftime('%Y-%m-%d','now'), ? "
                     "FROM accounts WHERE true ON CONFLICT(student, kind, day) DO UPDATE SET n=excluded.n", (kind, n))


def _serve_and_answer(c, h, mid):
    it = c.post(f"/v1/learning/mistakes/{mid}/next", headers=h).json()["item"]
    assert it is not None
    hint = c.post(f"/v1/learning/mistakes/{mid}/hint", headers=h, json={"item_id": it["id"]})
    assert hint.status_code == 200
    return c.post(f"/v1/learning/mistakes/{mid}/answer", headers=h,
                  json={"item_id": it["id"], "response": "A"})


def test_limits_define_remediation_generously():
    assert FREE_LIMITS["remediation"] == 200
    assert PAID_LIMITS["remediation"] >= UNLIMITED


def test_student_out_of_practice_can_still_fix_mistakes(client):
    h = _student(client)
    mid = _mistake(client, h)
    _set_usage(client, "practice", FREE_LIMITS["practice"])               # whole free allowance used
    r = _serve_and_answer(client, h, mid)
    assert r.status_code == 200, r.text
    assert _used(client, h, "practice") == FREE_LIMITS["practice"]
    assert _used(client, h, "remediation") == 1


def test_fix_loop_never_touches_the_practice_counter(client):
    h = _student(client)
    mid = _mistake(client, h)
    before = _used(client, h, "practice")
    for _ in range(2):
        assert _serve_and_answer(client, h, mid).status_code == 200
    assert _used(client, h, "practice") == before == 0
    assert _used(client, h, "remediation") == 2
    ent = client.get("/v1/me", headers=h).json()["entitlement"]
    assert ent["limits"]["remediation"] == 200 and ent["limits"]["practice"] == FREE_LIMITS["practice"]


def test_remediation_has_its_own_limit_and_returns_402(client):
    h = _student(client)
    mid = _mistake(client, h)
    _set_usage(client, "remediation", FREE_LIMITS["remediation"])
    r = _serve_and_answer(client, h, mid)
    assert r.status_code == 402 and r.json()["code"] == "quota_exceeded"
    assert "remediation" in r.json()["detail"]
    assert _used(client, h, "practice") == 0


def test_remediation_works_under_the_local_profile():
    """The local profile's plan table predates `remediation`; consume must still find a limit."""
    db = Store(":memory:")
    b = Billing(db, env={"PREPZY_LIMITS_PROFILE": "local"})
    out = b.consume("s1", "remediation")
    assert out["limits"]["remediation"] >= UNLIMITED
    assert b.entitlement("s1")["used_today"]["remediation"] == 1


def test_a_refused_or_replayed_fix_answer_costs_no_unit(client):
    """Session 2 review: the unit was spent before validation; 404s, wrong items and replays now cost nothing."""
    from prepzy_check.limits import KINDS, LOCAL_PLAN
    assert "remediation" in KINDS and "remediation" in LOCAL_PLAN       # visible on the CMS limits screen
    h = _student(client)
    mid = _mistake(client, h)
    assert client.post("/v1/learning/mistakes/mk_nope/answer", headers=h,
                       json={"item_id": "x", "response": "A"}).status_code == 404
    assert client.post(f"/v1/learning/mistakes/{mid}/answer", headers=h,
                       json={"item_id": "not-served", "response": "A"}).status_code in (409, 422)
    assert _used(client, h, "remediation") == 0
    _serve_and_answer(client, h, mid)
    assert _used(client, h, "remediation") == 1
    q = client.post(f"/v1/learning/mistakes/{mid}/next", headers=h).json()["item"]
    if q:                                                   # answer, then send the same answer again
        body = {"item_id": q["id"], "response": "A"}
        client.post(f"/v1/learning/mistakes/{mid}/answer", headers=h, json=body)
        client.post(f"/v1/learning/mistakes/{mid}/answer", headers=h, json=body)
        assert _used(client, h, "remediation") == 2
