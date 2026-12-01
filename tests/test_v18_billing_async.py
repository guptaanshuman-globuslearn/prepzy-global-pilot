"""Stripe delayed payment methods (async succeeded / failed) and Razorpay webhook matching.

Every event below is a signed fixture payload built the way Stripe and Razorpay sign them, so
the real signature and tolerance checks in billing.py run on each call.
"""

import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from prepzy_check import retention
from prepzy_check.api import create_app
from prepzy_check.billing import Billing, BillingError
from prepzy_check.db import Store

ENV = {"STRIPE_SECRET_KEY": "sk", "STRIPE_WEBHOOK_SECRET": "whsec", "RAZORPAY_KEY_ID": "rk",
       "RAZORPAY_KEY_SECRET": "rs", "RAZORPAY_WEBHOOK_SECRET": "rw"}


def _billing(order_id="order_1"):
    db = Store(":memory:")
    paid, failed = [], []
    transport = httpx.MockTransport(lambda r: httpx.Response(
        200, json={"id": order_id, "url": "https://checkout.stripe.com/x"}))
    b = Billing(db, ENV, transport=transport, on_paid=lambda *a: paid.append(a),
                on_failed=lambda *a: failed.append(a))
    return b, db, paid, failed


def _stripe(b, body: dict, ts: int | None = None, key: bytes = b"whsec"):
    raw = json.dumps(body).encode()
    t = str(int(time.time()) if ts is None else ts)
    sig = hmac.new(key, f"{t}.".encode() + raw, hashlib.sha256).hexdigest()
    return b.stripe_webhook(raw, f"t={t},v1={sig}")


def _session(evt: str, etype: str, co: dict, payment_status: str, pi="pi_1") -> dict:
    return {"id": evt, "type": etype, "data": {"object": {
        "object": "checkout.session", "client_reference_id": co["ref"],
        "amount_total": co["amount"], "currency": "usd", "payment_status": payment_status,
        "payment_intent": pi}}}


def completed(co, payment_status="paid", evt="evt_done", pi="pi_1"):
    return _session(evt, "checkout.session.completed", co, payment_status, pi)


def succeeded(co, evt="evt_async_ok", pi="pi_1"):
    return _session(evt, "checkout.session.async_payment_succeeded", co, "paid", pi)


def failed_evt(co, evt="evt_async_fail", pi="pi_1"):
    return _session(evt, "checkout.session.async_payment_failed", co, "unpaid", pi)


def _status(db, co):
    return db.one("SELECT status FROM checkouts WHERE ref=?", (co["ref"],))["status"]


def _period_end(db, student="s"):
    return db.one("SELECT current_period_end FROM subscriptions WHERE student=?",
                  (student,))["current_period_end"]


# ------------------------------------------------------------------------------- Stripe
def test_completed_paid_grants_once():
    b, db, paid, _ = _billing()
    co = b.checkout("s", "pass_month", "US")
    assert _stripe(b, completed(co)) is True
    assert _status(db, co) == "paid" and b.entitlement("s")["plan"] == "pass_month"
    assert _stripe(b, completed(co)) is False                       # replay of the same event
    assert len(paid) == 1


def test_completed_unpaid_records_pending_and_grants_nothing():
    b, db, paid, failed = _billing()
    co = b.checkout("s", "pass_month", "US")
    assert _stripe(b, completed(co, "unpaid")) is False
    assert _status(db, co) == "pending"
    assert b.entitlement("s")["plan"] == "free" and not paid and not failed
    assert db.one("SELECT 1 FROM subscriptions WHERE student='s'") is None
    assert _stripe(b, completed(co, "unpaid")) is False             # replay: still pending
    assert _status(db, co) == "pending"


def test_async_succeeded_after_pending_grants_exactly_once():
    b, db, paid, _ = _billing()
    co = b.checkout("s", "pass_month", "US")
    _stripe(b, completed(co, "unpaid"))
    assert _stripe(b, succeeded(co)) is True
    assert _status(db, co) == "paid" and b.entitlement("s")["plan"] == "pass_month"
    end = _period_end(db)
    assert _stripe(b, succeeded(co)) is False                      # same event re-delivered
    assert _stripe(b, succeeded(co, evt="evt_async_ok_2")) is False  # a second, distinct event
    assert _stripe(b, completed(co, "unpaid")) is False             # completion replayed late
    assert _status(db, co) == "paid" and _period_end(db) == end and len(paid) == 1


def test_async_succeeded_before_completed_grants_once_and_late_completion_is_a_noop():
    b, db, paid, _ = _billing()
    co = b.checkout("s", "pass_quarter", "US")
    assert _stripe(b, succeeded(co)) is True                        # arrives first
    end = _period_end(db)
    assert _stripe(b, completed(co, "unpaid")) is False             # must not go back to pending
    assert _status(db, co) == "paid" and _period_end(db) == end
    assert b.entitlement("s")["plan"] == "pass_quarter" and len(paid) == 1


def test_paid_completion_then_stray_async_succeeded_does_not_double_grant():
    b, db, paid, _ = _billing()
    co = b.checkout("s", "pass_month", "US")
    assert _stripe(b, completed(co)) is True
    end = _period_end(db)
    assert _stripe(b, succeeded(co)) is False
    assert _period_end(db) == end and len(paid) == 1


def test_async_failed_marks_failed_grants_nothing_and_notifies_once():
    b, db, paid, failed = _billing()
    co = b.checkout("s", "pass_month", "US")
    _stripe(b, completed(co, "unpaid"))
    assert _stripe(b, failed_evt(co)) is False
    assert _status(db, co) == "failed" and b.entitlement("s")["plan"] == "free"
    assert failed == [("s", "1-month prep pass", co["ref"])] and not paid
    assert _stripe(b, failed_evt(co)) is False                      # replay: no second notice
    assert _stripe(b, completed(co, "unpaid", evt="evt_done_late")) is False
    assert _status(db, co) == "failed" and len(failed) == 1


def test_async_failed_before_completed_stays_failed():
    b, db, _, failed = _billing()
    co = b.checkout("s", "pass_month", "US")
    _stripe(b, failed_evt(co))
    _stripe(b, completed(co, "unpaid"))
    assert _status(db, co) == "failed" and len(failed) == 1
    assert b.entitlement("s")["plan"] == "free"


def test_async_failed_never_touches_a_paid_checkout():
    b, db, _, failed = _billing()
    co = b.checkout("s", "pass_month", "US")
    _stripe(b, completed(co))
    assert _stripe(b, failed_evt(co)) is False
    assert _status(db, co) == "paid" and not failed
    assert b.entitlement("s")["plan"] == "pass_month"


def test_no_payment_required_is_not_fulfilled():
    b, db, paid, _ = _billing()
    co = b.checkout("s", "pass_month", "US")
    assert _stripe(b, completed(co, "no_payment_required")) is False
    assert _status(db, co) == "created" and not paid


def test_async_events_reuse_signature_tolerance_and_amount_checks():
    b, db, paid, _ = _billing()
    co = b.checkout("s", "pass_month", "US")
    _stripe(b, completed(co, "unpaid"))
    with pytest.raises(BillingError, match="signature"):
        _stripe(b, succeeded(co), key=b"forged")
    with pytest.raises(BillingError, match="stale"):
        _stripe(b, succeeded(co), ts=int(time.time()) - 3600)
    with pytest.raises(BillingError, match="signature"):
        _stripe(b, failed_evt(co), key=b"forged")
    tampered = succeeded(co)
    tampered["data"]["object"]["amount_total"] = 1
    with pytest.raises(BillingError, match="amount"):
        _stripe(b, tampered)
    assert _status(db, co) == "pending" and not paid
    with pytest.raises(BillingError):                                # unknown checkout ref
        _stripe(b, completed({"ref": "co_nope", "amount": 1400}, "unpaid", evt="evt_x"))


def test_refund_after_async_success_still_revokes():
    b, db, _, _ = _billing()
    co = b.checkout("s", "pass_month", "US")
    _stripe(b, completed(co, "unpaid"))
    _stripe(b, succeeded(co))
    assert _stripe(b, {"id": "evt_ref", "type": "charge.refunded", "data": {"object": {
        "payment_intent": "pi_1", "amount": 1400, "amount_refunded": 1400}}}) is True
    assert _status(db, co) == "refunded" and b.entitlement("s")["plan"] == "free"


def test_webhook_route_sends_in_app_notice_on_failed_bank_payment(monkeypatch):
    for k, v in {"PREPZY_AUTH_SECRET": "x" * 32, **ENV}.items():
        monkeypatch.setenv(k, v)
    db = Store(":memory:")
    c = TestClient(create_app(serve_web=False, db=db))
    su = c.post("/v1/auth/signup", json={"email": "async@b.co", "password": "longpass1",
                                         "country": "US"}).json()
    h = {"Authorization": "Bearer " + su["token"]}
    ref = "co_async_route"
    with db.tx() as tx:
        tx.execute("INSERT INTO checkouts(ref, student, plan, provider, currency, amount) "
                   "VALUES (?,?,?,?,?,?)", (ref, su["student_id"], "pass_month", "stripe",
                                            "USD", 1400))
    co = {"ref": ref, "amount": 1400}

    def post(body):
        raw = json.dumps(body).encode()
        t = str(int(time.time()))
        sig = hmac.new(b"whsec", f"{t}.".encode() + raw, hashlib.sha256).hexdigest()
        return c.post("/v1/billing/webhooks/stripe", content=raw,
                      headers={"Stripe-Signature": f"t={t},v1={sig}"})

    r = post(completed(co, "unpaid"))
    assert r.status_code == 200 and r.json()["fulfilled"] is False
    assert post(failed_evt(co)).status_code == 200
    assert post(failed_evt(co)).status_code == 200                  # replay
    titles = [i["title"] for i in c.get("/v1/notifications", headers=h).json()["items"]]
    assert titles.count("Your payment did not go through") == 1
    assert c.get("/v1/billing/entitlement", headers=h).json()["plan"] == "free"
    assert db.one("SELECT status FROM checkouts WHERE ref=?", (ref,))["status"] == "failed"


def test_pending_and_failed_checkouts_are_purged_like_other_unpaid_ones():
    db = Store(":memory:")
    old = (datetime.now(timezone.utc) - timedelta(days=40)).strftime("%Y-%m-%d %H:%M:%S")
    with db.tx() as c:
        for ref, status in (("co_p", "pending"), ("co_f", "failed"), ("co_ok", "paid")):
            c.execute("INSERT INTO checkouts(ref, student, plan, provider, currency, amount, "
                      "status, created) VALUES (?,?,?,?,?,?,?,?)",
                      (ref, "s", "pass_month", "stripe", "USD", 1400, status, old))
    assert retention.purge_expired(db)["checkouts_unpaid"] == 2
    assert [r["ref"] for r in db.all("SELECT ref FROM checkouts")] == ["co_ok"]


# ------------------------------------------------------------------------------- Razorpay
def _rzp(b, body: dict):
    raw = json.dumps(body).encode()
    return b.razorpay_webhook(raw, hmac.new(b"rw", raw, hashlib.sha256).hexdigest())


def _captured(pay="pay_1", order="order_1", amount=179900, notes=None):
    return {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": pay, "order_id": order, "amount": amount, "currency": "INR", "status": "captured",
        "notes": [] if notes is None else notes}}}}


def test_razorpay_captured_without_notes_is_matched_by_order_id():
    """The checkout page passes no `notes`, so the payment entity can arrive with none. If the
    student closed the tab before the page confirmed, the webhook alone must grant."""
    b, db, paid, _ = _billing(order_id="order_1")
    co = b.checkout("r", "pass_quarter", "IN")
    assert _rzp(b, _captured()) is True
    assert _status(db, co) == "paid" and b.entitlement("r")["plan"] == "pass_quarter"
    assert _rzp(b, _captured()) is False and len(paid) == 1


def test_razorpay_captured_after_page_verify_is_a_quiet_noop():
    b, db, paid, _ = _billing(order_id="order_1")
    co = b.checkout("r", "pass_quarter", "IN")
    sig = hmac.new(b"rs", b"order_1|pay_1", hashlib.sha256).hexdigest()
    assert b.razorpay_verify(co["ref"], "order_1", "pay_1", sig) is True
    assert _rzp(b, _captured()) is False
    assert len(paid) == 1


def test_razorpay_authorized_event_grants_nothing():
    b, db, paid, _ = _billing(order_id="order_1")
    co = b.checkout("r", "pass_quarter", "IN")
    body = _captured()
    body["event"] = "payment.authorized"
    assert _rzp(b, body) is False and _status(db, co) == "created:order_1" and not paid


def test_razorpay_captured_with_unknown_order_and_no_notes_is_rejected():
    b, _, paid, _ = _billing(order_id="order_1")
    b.checkout("r", "pass_quarter", "IN")
    with pytest.raises(BillingError):
        _rzp(b, _captured(order="order_other"))
    assert not paid
