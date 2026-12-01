"""v0.9 student app: accounts, practice, mocks, custom tests, mastery, notifications, payments."""

import hashlib
import hmac
import json
import random
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.billing import Billing, BillingError
from prepzy_check.db import Store
from prepzy_check.mocks import Mocks
from prepzy_check.notifications import Notifications
from prepzy_check.practice import Practice, grade


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    db = Store(":memory:")
    client = TestClient(create_app(serve_web=False, db=db))
    tok = client.post("/v1/auth/signup", json={"email": "a@b.co", "password": "longpass1",
                                                "country": "US", "exam": "sat_math",
                                                "exam_date": "2027-03-13"}).json()["token"]
    return client, {"Authorization": f"Bearer {tok}"}, db


def _right(q):
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


def test_accounts(app):
    c, h, _ = app
    assert c.post("/v1/auth/signup", json={"email": "a@b.co", "password": "longpass1"}
                  ).status_code == 422                         # duplicate
    minor = c.post("/v1/auth/signup", json={"email": "k@b.co", "password": "longpass1",
                                             "birth_year": 2012})
    assert minor.status_code == 422 and "guardian" in minor.json()["detail"]
    assert c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "wrong"}
                  ).status_code == 401
    assert c.get("/v1/me", headers={"Authorization": "Bearer forged.1.x"}).status_code == 401
    # A correctly signed token for a non-existent/deleted account is also rejected.
    missing_account_token = c.app.state.accounts.token("s_nonexistent")
    assert c.get("/v1/me", headers={
        "Authorization": f"Bearer {missing_account_token}"
    }).status_code == 401
    assert c.post("/v1/practice/sessions", json={"cartridge": "sat_math", "length": 1},
                  headers={"Authorization": f"Bearer {missing_account_token}"}
                  ).status_code == 401
    assert c.get("/v1/me", headers=h).json()["entitlement"]["plan"] == "free"


def test_practice_session_diagnoses_and_free_limit(app):
    c, h, _ = app
    s = c.post("/v1/practice/sessions", json={"cartridge": "sat_math", "length": 20},
               headers=h).json()
    carts = c.app.state.cartridges
    for i in range(16):
        item = c.get(f"/v1/practice/sessions/{s['session_id']}/next", headers=h).json()["item"]
        q = carts["sat_math"].questions[item["id"]]
        wrong = next((t.answer for t in q.traps if t.misconception), None)
        resp = wrong if (i == 0 and wrong) else _right(q)
        r = c.post(f"/v1/practice/sessions/{s['session_id']}/answer", headers=h,
                   json={"item_id": item["id"], "response": str(resp), "seconds": 70})
        if i == 15:
            assert r.status_code == 402                       # free plan: 15 a day
            break
        assert r.status_code == 200
        if i == 0 and wrong:
            assert r.json()["misconception"] and r.json()["twin_id"]
    d = c.get("/v1/dashboard", params={"cartridge": "sat_math"}, headers=h).json()
    assert d["streak_days"] == 1 and d["this_week"]["answered"] == 15
    # the legacy /v1/notebook is gone (v0.13); the learning engine is the single source
    assert c.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).status_code == 200
    gone = c.get("/v1/notebook", params={"cartridge": "sat_math"}, headers=h)
    assert gone.status_code == 410 and "/v1/learning/mistakes" in gone.json()["detail"]


def test_sat_mock_routes_module_two_and_scores(app):
    c, h, db = app
    # Isolate result delivery from the separate daily-cap regression tests.
    c.put("/v1/notifications/preferences", headers=h,
          json={"daily_cap": 5, "quiet_start": 0, "quiet_end": 0})
    carts = c.app.state.cartridges
    m = c.post("/v1/mocks", params={"cartridge": "sat_math"}, headers=h).json()
    assert m["section"]["n"] == 22 and "reference" in m["section"]["tools"]
    for it in m["section"]["items"]:                           # ace module 1
        c.post(f"/v1/mocks/{m['id']}/answer", headers=h,
               json={"item_id": it["id"], "response": str(_right(carts["sat_math"].questions[it["id"]]))})
    first = m["section"]["items"][0]["id"]
    v = c.post(f"/v1/mocks/{m['id']}/answer", headers=h, json={"item_id": first, "flag": True}).json()
    assert first in v["section"]["flags"]
    assert c.post(f"/v1/mocks/{m['id']}/submit-section", headers=h).json()["next_section"] == "Module 2"
    assert c.get(f"/v1/mocks/{m['id']}", headers=h).json()["on_break"] is True   # no clock yet
    m2 = c.post(f"/v1/mocks/{m['id']}/start-next", headers=h).json()["section"]
    hard = sum(i["difficulty"] == "hard" for i in m2["items"])
    assert hard >= 6                                           # routed to the harder module
    assert c.get(f"/v1/mocks/{m['id']}/results", headers=h).status_code == 409   # not finished
    c.post(f"/v1/mocks/{m['id']}/submit-section", headers=h)
    res = c.get(f"/v1/mocks/{m['id']}/results", headers=h).json()
    lo, hi = res["score"]["range"]
    assert 200 <= lo <= res["score"]["estimate"] <= hi <= 800
    assert res["sections"][1]["route"] == "harder" and len(res["review"]) == 44
    assert any(n["kind"] == "mock_results" for n in
               c.get("/v1/notifications", headers=h).json()["items"])


def test_gmat_mock_is_sequential_with_three_changes():
    carts = __import__("prepzy_check.cartridge", fromlist=["load_all"]).load_all("cartridges", include_unserved=True)
    db = Store(":memory:")
    mocks = Mocks(db, carts, Practice(db, carts))
    m = mocks.create_mock("u", "gmat_quant", rng=random.Random(1))
    for _ in range(21):
        sec = m["section"]
        assert len(sec["items"]) == 1 or sec["phase"] == "review"
        qid = sec["items"][-1]["id"]
        m = mocks.answer("u", m["id"], qid, "A")
    assert m["section"]["phase"] == "review" and len(m["section"]["items"]) == 21
    ids = m["section"]["all_ids"]
    for k in range(3):
        mocks.answer("u", m["id"], ids[k], "B")
    with pytest.raises(ValueError):
        mocks.answer("u", m["id"], ids[3], "B")
    mocks.submit_section("u", m["id"])
    assert mocks.results("u", m["id"])["score"]["scale"] == [60, 90]


def test_custom_test_and_concept_card(app):
    c, h, _ = app
    t = c.post("/v1/custom-tests", headers=h, json={"cartridge": "sat_math", "length": 6,
                                                    "skills": ["percentages"],
                                                    "difficulty": "hard"}).json()
    assert {i["skill"] for i in t["section"]["items"]} == {"percentages"}
    assert {i["difficulty"] for i in t["section"]["items"]} == {"hard"}
    card = c.get("/v1/concepts/percentages", params={"cartridge": "sat_math"}, headers=h).json()
    assert card["key_idea"] and card["worked_example"] and card["traps"] and card["ladder"]
    levels = c.get("/v1/mastery", params={"cartridge": "sat_math"}, headers=h).json()
    assert {lv["level"] for lv in levels} == {"new"}




def test_check_is_reachable_and_metered_with_persisted_attempt(app):
    c, h, db = app
    body = {
        "cartridge": "sat_math",
        "question_id": "sat-alg-001",
        "working": "3x + 5 = 20\n3x = 16\nx = 16/3\nAnswer: C",
    }
    first = c.post("/v1/check", headers=h, json=body)
    assert first.status_code == 200
    result = first.json()
    assert result["verdict"] == "incorrect"
    assert result["attempt_id"] is not None
    assert result["first_wrong_step"]["basis"] == "proof"
    row = db.one("SELECT correct, item_id, response FROM attempts WHERE id=?", (result["attempt_id"],))
    assert row["correct"] == 0 and row["item_id"] == "sat-alg-001"

    for _ in range(2):
        assert c.post("/v1/check", headers=h, json=body).status_code == 200
    fourth = c.post("/v1/check", headers=h, json=body)
    assert fourth.status_code == 402
    usage = db.one("SELECT n FROM usage WHERE kind='check'")
    assert usage["n"] == 3


def test_custom_test_metering_only_for_costly_sets(app):
    c, h, db = app
    # Short untimed custom tests remain unmetered.
    assert c.post("/v1/custom-tests", headers=h,
                  json={"cartridge": "sat_math", "length": 6}).status_code == 200
    assert c.post("/v1/custom-tests", headers=h,
                  json={"cartridge": "sat_math", "length": 16}).status_code == 200
    # The second request is the one allowed free section unit; the next costly set is blocked.
    blocked = c.post("/v1/custom-tests", headers=h,
                     json={"cartridge": "sat_math", "length": 16})
    assert blocked.status_code == 402
    row = db.one("SELECT n FROM usage WHERE student=? AND kind='section'", (c.app.state.accounts.me(
        c.app.state.accounts.verify(h["Authorization"][7:]))["id"],))
    assert row["n"] == 1


def test_notification_rules():
    n = Notifications(Store(":memory:"))
    noon_ist = datetime(2026, 11, 9, 6, 30, tzinfo=timezone.utc)        # 12:00 in India
    a = n.notify("s", "x", "reminder", "t", "b", dedupe="k", now=noon_ist)
    assert a and n.notify("s", "x", "reminder", "t", "b", dedupe="k", now=noon_ist) is None
    assert n.notify("s", "y", "progress", "t", "b", now=noon_ist)
    assert n.notify("s", "z", "progress", "t", "b", now=noon_ist) is None      # cap of 2
    assert n.notify("s", "p", "transactional", "Paid", "b", now=noon_ist)      # always
    night = datetime(2026, 11, 9, 17, 30, tzinfo=timezone.utc)          # 23:00 in India
    n2 = Notifications(Store(":memory:"))
    n2.notify("s", "x", "reminder", "t", "b", now=night)
    assert n2.inbox("s", now=night)["items"] == []                      # held for quiet hours
    assert len(n2.inbox("s", now=night + timedelta(hours=9))["items"]) == 1
    n2.set_prefs("s", reminders=False)
    assert n2.notify("s", "x", "reminder", "t", "b", now=noon_ist + timedelta(days=1)) is None
    made = n.sweep("s2", exam_date=(noon_ist.date() + timedelta(days=7)).isoformat(),
                   cartridge=None, streak=3, practised_today=False, review_due=[],
                   pass_until=None, now=noon_ist)
    assert len(made) == 2 and n.sweep("s2", exam_date=None, cartridge=None, streak=3,
                                      practised_today=False, review_due=[], pass_until=None,
                                      now=noon_ist) == []


def _mock_http(handler):
    return httpx.MockTransport(handler)


def test_stripe_checkout_and_signed_webhook():
    db = Store(":memory:")
    paid = []
    env = {"STRIPE_SECRET_KEY": "sk", "STRIPE_WEBHOOK_SECRET": "whsec"}
    b = Billing(db, env, transport=_mock_http(lambda r: httpx.Response(
        200, json={"id": "cs_1", "url": "https://checkout.stripe.com/x"})),
        on_paid=lambda *a: paid.append(a))
    co = b.checkout("s", "pass_month", "US")
    assert co["provider"] == "stripe" and co["currency"] == "USD" and co["amount"] == 1400
    event = {"id": "evt_1", "type": "checkout.session.completed", "data": {"object": {
        "client_reference_id": co["ref"], "amount_total": 1400, "currency": "usd",
        "payment_status": "paid"}}}
    body = json.dumps(event).encode()
    ts = str(int(time.time()))
    sig = hmac.new(b"whsec", f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    with pytest.raises(BillingError):
        b.stripe_webhook(body, f"t={ts},v1=bad")
    assert b.stripe_webhook(body, f"t={ts},v1={sig}") is True
    assert b.stripe_webhook(body, f"t={ts},v1={sig}") is False          # replay ignored
    assert b.entitlement("s")["plan"] == "pass_month" and paid


def test_razorpay_order_verify_and_amount_tamper():
    db = Store(":memory:")
    env = {"RAZORPAY_KEY_ID": "rk", "RAZORPAY_KEY_SECRET": "rs", "RAZORPAY_WEBHOOK_SECRET": "rw"}
    b = Billing(db, env, transport=_mock_http(lambda r: httpx.Response(200, json={"id": "order_9"})))
    co = b.checkout("s", "pass_quarter", "IN")
    assert co["currency"] == "INR" and co["amount"] == 179900
    with pytest.raises(BillingError):
        b.razorpay_verify(co["ref"], "order_9", "pay_1", "forged")
    sig = hmac.new(b"rs", b"order_9|pay_1", hashlib.sha256).hexdigest()
    assert b.razorpay_verify(co["ref"], "order_9", "pay_1", sig) is True
    ent = b.entitlement("s")
    assert ent["plan"] == "pass_quarter" and ent["limits"]["practice"] > 1000
    co2 = b.checkout("s", "pass_month", "IN")                          # a webhook with a wrong amount
    hook = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_2", "amount": 100, "currency": "INR", "notes": {"ref": co2["ref"]}}}}}).encode()
    with pytest.raises(BillingError):
        b.razorpay_webhook(hook, hmac.new(b"rw", hook, hashlib.sha256).hexdigest())


def test_grade_formats():
    carts = __import__("prepzy_check.cartridge", fromlist=["load_all"]).load_all("cartridges", include_unserved=True)
    gre = carts["gre_quant"]
    multi = next(q for q in gre.questions.values() if q.answer_format == "multiple_choice_multi")
    assert grade(multi, sorted(multi.correct_choices)).correct
    assert not grade(multi, sorted(multi.correct_choices)[:1] + ["Z"]).correct


def test_signin_is_throttled_and_production_needs_secrets(app, monkeypatch):
    c, _, _ = app
    for _ in range(5):
        assert c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "nope-nope"}
                      ).status_code == 401
    r = c.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"})
    assert r.status_code == 429                      # even the right password waits now
    monkeypatch.setenv("PREPZY_ENV", "production")
    monkeypatch.delenv("PREPZY_AUTH_SECRET")
    with pytest.raises(RuntimeError):
        create_app(serve_web=False, db=Store(":memory:"))


def test_gre_mock_sections_follow_the_real_question_type_mix():
    from collections import Counter
    carts = __import__("prepzy_check.cartridge", fromlist=["load_all"]).load_all("cartridges", include_unserved=True)
    db = Store(":memory:")
    mocks = Mocks(db, carts, Practice(db, carts))
    m = mocks.create_mock("u", "gre_quant", rng=random.Random(4))
    c = Counter(i["answer_format"] for i in m["section"]["items"])
    assert m["section"]["n"] == 12
    assert 4 <= c["quantitative_comparison"] <= 5 and 1 <= c["multiple_choice_multi"] <= 2
    for it in m["section"]["items"]:
        mocks.answer("u", m["id"], it["id"], "A")
    mocks.submit_section("u", m["id"])
    s2 = mocks.start_next("u", m["id"])["section"]
    c2 = Counter(i["answer_format"] for i in s2["items"])
    assert s2["n"] == 15 and 5 <= c2["quantitative_comparison"] <= 6 and c2["multiple_choice_multi"] >= 2
