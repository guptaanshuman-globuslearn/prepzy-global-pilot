"""Refunds and disputes revoke entitlement idempotently; signatures are still enforced."""

import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.billing import Billing, BillingError
from prepzy_check.db import Store

ENV = {"STRIPE_SECRET_KEY": "sk", "STRIPE_WEBHOOK_SECRET": "whsec", "RAZORPAY_KEY_ID": "rk",
       "RAZORPAY_KEY_SECRET": "rs", "RAZORPAY_WEBHOOK_SECRET": "rw"}


def _billing(db=None, revoked=None):
    db = db or Store(":memory:")
    transport = httpx.MockTransport(lambda r: httpx.Response(
        200, json={"id": "order_1", "url": "https://checkout.stripe.com/x"}))
    return Billing(db, ENV, transport=transport,
                   on_revoked=(lambda *a: revoked.append(a)) if revoked is not None else None), db


def _stripe(b, body: dict, sig: str | None = None):
    raw = json.dumps(body).encode()
    ts = str(int(time.time()))
    good = hmac.new(b"whsec", f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    return b.stripe_webhook(raw, f"t={ts},v1={sig or good}")


def _pay_stripe(b, student="s", plan="pass_month", evt="evt_pay", pi="pi_1"):
    co = b.checkout(student, plan, "US")
    _stripe(b, {"id": evt, "type": "checkout.session.completed", "data": {"object": {
        "client_reference_id": co["ref"], "amount_total": co["amount"], "currency": "usd",
        "payment_status": "paid", "payment_intent": pi}}})
    return co


def _refund(pi="pi_1", amount=1400, refunded=1400, evt="evt_ref"):
    return {"id": evt, "type": "charge.refunded", "data": {"object": {
        "payment_intent": pi, "amount": amount, "amount_refunded": refunded}}}


def _dispute(pi="pi_1", evt="evt_dis"):
    return {"id": evt, "type": "charge.dispute.created", "data": {"object": {
        "payment_intent": pi, "amount": 1400}}}


def test_full_stripe_refund_revokes_once_and_replays_are_noops():
    seen = []
    b, db = _billing(revoked=seen)
    co = _pay_stripe(b)
    assert b.entitlement("s")["plan"] == "pass_month"
    assert _stripe(b, _refund()) is True
    assert b.entitlement("s")["plan"] == "free"
    assert db.one("SELECT status FROM checkouts WHERE ref=?", (co["ref"],))["status"] == "refunded"
    assert len(seen) == 1 and seen[0][0] == "s"
    assert _stripe(b, _refund()) is False                       # same event id replayed
    assert _stripe(b, _refund(evt="evt_ref_2")) is False         # different event, same payment
    assert len(seen) == 1 and b.entitlement("s")["plan"] == "free"


def test_partial_refund_does_not_revoke():
    b, _ = _billing()
    _pay_stripe(b)
    assert _stripe(b, _refund(refunded=500)) is False
    assert b.entitlement("s")["plan"] == "pass_month"


def test_dispute_revokes_and_later_events_cannot_restore_or_double_revoke():
    b, db = _billing()
    co = _pay_stripe(b)
    assert _stripe(b, _dispute()) is True
    assert b.entitlement("s")["plan"] == "free"
    assert db.one("SELECT status FROM checkouts WHERE ref=?", (co["ref"],))["status"] == "disputed"
    assert _stripe(b, _dispute(evt="evt_dis2")) is False
    assert _stripe(b, _refund()) is False                        # already revoked
    # replaying the ORIGINAL payment event (new id, e.g. a forged/re-sent one) cannot re-grant
    with pytest.raises(BillingError):
        _stripe(b, {"id": "evt_pay_again", "type": "checkout.session.completed", "data": {"object": {
            "client_reference_id": co["ref"], "amount_total": 1400, "currency": "usd",
            "payment_status": "paid", "payment_intent": "pi_1"}}})
    assert b.entitlement("s")["plan"] == "free"
    # a dispute that is later WON does not auto-restore access (documented support decision)
    assert _stripe(b, {"id": "evt_won", "type": "charge.dispute.closed",
                       "data": {"object": {"payment_intent": "pi_1", "status": "won"}}}) is False
    assert b.entitlement("s")["plan"] == "free"


def test_signatures_are_still_required_for_refund_and_dispute_events():
    b, _ = _billing()
    _pay_stripe(b)
    for body in (_refund(), _dispute()):
        with pytest.raises(BillingError):
            _stripe(b, body, sig="0" * 64)
    raw = json.dumps(_refund()).encode()
    with pytest.raises(BillingError):                            # stale timestamp, valid mac
        ts = str(int(time.time()) - 4000)
        mac = hmac.new(b"whsec", f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
        b.stripe_webhook(raw, f"t={ts},v1={mac}")
    with pytest.raises(BillingError):
        b.razorpay_webhook(raw, "bad")
    assert b.entitlement("s")["plan"] == "pass_month"


def test_refund_before_payment_event_leaves_a_tombstone_so_late_payment_grants_nothing():
    b, db = _billing()
    co = b.checkout("s", "pass_month", "US")
    assert _stripe(b, _refund(pi="pi_early")) is False           # nothing to revoke yet
    _stripe(b, {"id": "evt_late", "type": "checkout.session.completed", "data": {"object": {
        "client_reference_id": co["ref"], "amount_total": 1400, "currency": "usd",
        "payment_status": "paid", "payment_intent": "pi_early"}}})
    assert b.entitlement("s")["plan"] == "free"
    assert db.one("SELECT status FROM checkouts WHERE ref=?", (co["ref"],))["status"] == "refunded"


def test_refund_removes_only_the_unused_part_of_that_pass_when_passes_are_stacked():
    b, db = _billing()
    _pay_stripe(b, evt="e1", pi="pi_a")                           # starts now, 30 days
    _pay_stripe(b, evt="e2", pi="pi_b")                           # stacks: days 30-60
    before = datetime.fromisoformat(b.entitlement("s")["active_until"])
    assert _stripe(b, _refund(pi="pi_b", evt="r1")) is True
    after = datetime.fromisoformat(b.entitlement("s")["active_until"])
    assert abs((before - after).total_seconds() - 30 * 86400) < 5
    assert b.entitlement("s")["plan"] == "pass_month"             # first pass still valid
    assert _stripe(b, _refund(pi="pi_a", evt="r2")) is True
    assert b.entitlement("s")["plan"] == "free"


def test_refunding_an_already_finished_pass_does_not_shorten_a_later_one():
    b, db = _billing()
    co_a = _pay_stripe(b, evt="e1", pi="pi_a")
    with db.tx() as c:                                            # pass A ended 10 days ago
        c.execute("UPDATE checkouts SET period_start=?, period_end=? WHERE ref=?",
                  ((datetime.now(timezone.utc) - timedelta(days=40)).isoformat(),
                   (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(), co_a["ref"]))
        c.execute("UPDATE subscriptions SET current_period_end=? WHERE student='s'",
                  ((datetime.now(timezone.utc) - timedelta(days=10)).isoformat(),))
    _pay_stripe(b, evt="e2", pi="pi_b")
    until = b.entitlement("s")["active_until"]
    assert _stripe(b, _refund(pi="pi_a", evt="r1")) is True
    assert b.entitlement("s")["active_until"] == until


def _rzp(b, body: dict, key=b"rw"):
    raw = json.dumps(body).encode()
    return b.razorpay_webhook(raw, hmac.new(key, raw, hashlib.sha256).hexdigest())


def _pay_rzp(b, student="r", pay="pay_1"):
    co = b.checkout(student, "pass_quarter", "IN")
    sig = hmac.new(b"rs", f"order_1|{pay}".encode(), hashlib.sha256).hexdigest()
    assert b.razorpay_verify(co["ref"], "order_1", pay, sig) is True
    return co


def test_razorpay_refund_and_dispute_revoke_idempotently():
    seen = []
    b, db = _billing(revoked=seen)
    _pay_rzp(b)
    refund = {"event": "refund.processed", "payload": {
        "refund": {"entity": {"id": "rfnd_1", "payment_id": "pay_1", "amount": 179900}},
        "payment": {"entity": {"id": "pay_1", "amount": 179900}}}}
    partial = {"event": "refund.processed", "payload": {
        "refund": {"entity": {"id": "rfnd_0", "payment_id": "pay_1", "amount": 100}},
        "payment": {"entity": {"id": "pay_1", "amount": 179900}}}}
    assert _rzp(b, partial) is False and b.entitlement("r")["plan"] == "pass_quarter"
    with pytest.raises(BillingError):
        _rzp(b, refund, key=b"wrong")
    assert _rzp(b, refund) is True and b.entitlement("r")["plan"] == "free"
    assert _rzp(b, refund) is False and len(seen) == 1
    # a late payment.captured webhook for the refunded payment cannot re-grant
    co = db.one("SELECT ref FROM checkouts")["ref"]
    assert _rzp(b, {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_1", "amount": 179900, "currency": "INR", "notes": {"ref": co}}}}}) is False
    assert b.entitlement("r")["plan"] == "free"


def test_razorpay_dispute_revokes():
    b, _ = _billing()
    _pay_rzp(b, pay="pay_9")
    d = {"event": "payment.dispute.created", "payload": {"dispute": {"entity": {
        "id": "disp_1", "payment_id": "pay_9"}}}}
    assert _rzp(b, d) is True and b.entitlement("r")["plan"] == "free"
    assert _rzp(b, d) is False
    lost = {"event": "payment.dispute.lost", "payload": {"dispute": {"entity": {
        "id": "disp_1", "payment_id": "pay_9"}}}}
    assert _rzp(b, lost) is False and b.entitlement("r")["plan"] == "free"


def test_webhook_route_revokes_notifies_and_survives_account_erasure(tmp_path, monkeypatch):
    for k, v in {"PREPZY_AUTH_SECRET": "x" * 32, **ENV}.items():
        monkeypatch.setenv(k, v)
    db = Store(":memory:")
    client = TestClient(create_app(serve_web=False, db=db))
    su = client.post("/v1/auth/signup", json={"email": "p@b.co", "password": "longpass1",
                                              "country": "US"}).json()
    h = {"Authorization": "Bearer " + su["token"]}
    billing = client.app.state.billing
    billing.http = None
    ref = "co_route"
    with db.tx() as c:
        c.execute("INSERT INTO checkouts(ref, student, plan, provider, currency, amount) "
                  "VALUES (?,?,?,?,?,?)", (ref, su["student_id"], "pass_month", "stripe", "USD", 1400))

    def post(body, sig=None):
        raw = json.dumps(body).encode()
        ts = str(int(time.time()))
        mac = sig or hmac.new(b"whsec", f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
        return client.post("/v1/billing/webhooks/stripe", content=raw,
                           headers={"Stripe-Signature": f"t={ts},v1={mac}"})

    assert post({"id": "e1", "type": "checkout.session.completed", "data": {"object": {
        "client_reference_id": ref, "amount_total": 1400, "currency": "usd",
        "payment_status": "paid", "payment_intent": "pi_r"}}}).json()["changed"] is True
    assert client.get("/v1/billing/entitlement", headers=h).json()["plan"] == "pass_month"
    assert post(_refund(pi="pi_r"), sig="0" * 64).status_code == 400
    assert post(_refund(pi="pi_r")).json()["changed"] is True
    assert post(_refund(pi="pi_r")).json()["changed"] is False
    assert client.get("/v1/billing/entitlement", headers=h).json()["plan"] == "free"
    inbox = client.get("/v1/notifications", headers=h).json()["items"]
    assert any(i["title"] == "Your prep pass was ended" for i in inbox)
    assert post(_dispute(pi="pi_r", evt="late")).json()["changed"] is False   # already revoked


def test_refund_for_an_erased_account_updates_the_record_but_notifies_nobody():
    seen = []
    b, db = _billing(revoked=seen)
    _pay_stripe(b, student="s_real", pi="pi_e")
    with db.tx() as c:                         # what erasure does to the retained payment row
        c.execute("UPDATE checkouts SET student='erased_abc'")
        c.execute("DELETE FROM subscriptions")
    assert _stripe(b, _refund(pi="pi_e")) is True
    assert db.one("SELECT status FROM checkouts")["status"] == "refunded" and seen == []
