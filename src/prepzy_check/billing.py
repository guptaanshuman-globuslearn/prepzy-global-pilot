"""Payments and entitlements: prep passes through Stripe (international) and Razorpay (India).

Why passes, not subscriptions: test prep runs in cycles (weeks to the exam date), parents buy
for a cycle, and nothing renews silently. A pass extends access by its days; buying again
stacks on top of the remaining time.

Flow (both providers use hosted checkout, so card data never reaches this server):
  1. POST /v1/billing/checkout  -> we record a checkout ref and create a Stripe Checkout
                                    Session (URL to redirect to) or a Razorpay Order (opened
                                    by Razorpay's checkout script in the page)
  2. provider confirms          -> Stripe webhook `checkout.session.completed` with
                                    `payment_status` "paid" (cards, wallets), or Razorpay
                                    webhook `payment.captured` / the page posts the signed
                                    payment back to /v1/billing/razorpay/verify
     Stripe delayed methods (v0.18; bank debits such as ACH, SEPA, Bacs): the session completes
     with `payment_status` "unpaid"; the checkout is marked `pending` and nothing is granted.
     Stripe later sends `checkout.session.async_payment_succeeded` (fulfil, as for a paid
     completion) or `checkout.session.async_payment_failed` (checkout marked `failed`, nothing
     granted, the student gets an in-app notice). Either async event may arrive before the
     completion; a completion that arrives late never moves a paid or failed checkout back to
     pending, and a completed+succeeded pair grants exactly once. `no_payment_required` is never
     fulfilled: every session we create has a fixed, non-zero amount and no discounts, so a
     zero-total session cannot be one of ours.
     Checkout states: created (Razorpay: created:<order id>) -> pending -> paid | failed;
     paid -> refunded | disputed.
  3. we verify the signature (HMAC-SHA256, Stripe events within a 300 s tolerance), check
     amount and currency against our record, de-duplicate by event id, and extend the pass.
     A Razorpay `payment.captured` is matched to its checkout by the `ref` note or, when the
     payment carries no notes, by its order id; once the page has confirmed the payment the
     webhook is a no-op (same payment id).
  4. refunds and disputes (v0.13): a FULL refund, or any dispute/chargeback opened, revokes the
     entitlement that purchase granted (only its unconsumed days, so later passes survive).
     Stripe `charge.refunded`, `charge.dispute.created`; Razorpay `refund.processed`,
     `payment.dispute.created`, `payment.dispute.lost`. Each is signature-verified like a
     payment, de-duplicated by event id, and idempotent: replays and re-deliveries change
     nothing. A refund that arrives before its payment event leaves a tombstone, so the late
     payment event cannot grant access. A dispute later WON does not restore access by itself
     (support decision; see docs/29).

Configuration (environment):
  STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET
  RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET
  PREPZY_PUBLIC_URL (for Stripe success/cancel redirects)
Prices live in PLANS below; amounts are in the currency's minor unit (cents, paise).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx

from prepzy_check.db import Store
from prepzy_check.limits import UNLIMITED, UsageLimits


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    days: int
    price: dict[str, int]          # currency -> minor units
    features: tuple[str, ...]


PLANS: dict[str, Plan] = {
    "pass_month": Plan("pass_month", "1-month prep pass", 30,
                       {"INR": 69900, "USD": 1400},
                       ("Unlimited adaptive practice", "Full timed sections",
                        "Twin questions for every mistake", "30 photo checks a day",
                        "Talk it through mistake tutor")),
    "pass_quarter": Plan("pass_quarter", "3-month prep pass", 90,
                         {"INR": 179900, "USD": 3500},
                         ("Everything in the 1-month pass", "Best for a full prep cycle")),
}

FREE_LIMITS = {"practice": 15, "check": 3, "section": 1, "tutor": 0,       # per day
               "remediation": 200,      # mistake-fixing loop answers: never eat the practice allowance
               "assistant": 15}         # Ask Prepzy messages (was assistant.DAILY_AI_MESSAGES; now CMS-editable)
PAID_LIMITS = {"practice": 10_000, "check": 30, "section": 50, "tutor": 20, "remediation": UNLIMITED,
               "assistant": 150}


class BillingError(Exception):
    pass


def _tombstone(payment_ref: str) -> str:
    return f"tombstone:{payment_ref}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Billing:
    def __init__(self, store: Store, env: dict[str, str] | None = None,
                 transport: httpx.BaseTransport | None = None, on_paid=None,
                 on_revoked=None, on_failed=None) -> None:
        self.db = store
        self.on_paid = on_paid            # callback(student, plan_name, until_iso)
        self.on_revoked = on_revoked      # callback(student, plan_name, reason, ref)
        self.on_failed = on_failed        # callback(student, plan_name, ref): delayed payment failed
        self.env = dict(os.environ if env is None else env)
        # effective daily allowances: CMS override, then the limits profile, then FREE_LIMITS / PAID_LIMITS
        self.limits = UsageLimits(store, os.environ if env is None else self.env)
        self._http = httpx.Client(timeout=20.0, transport=transport)

    def _plan_limits(self, paid: bool) -> dict:
        """Effective allowances, plus kinds the limits profile and CMS overrides do not manage yet
        (`remediation`): unlimited under the local profile, else the published value."""
        limits = self.limits.plan("paid" if paid else "free")
        std = PAID_LIMITS if paid else FREE_LIMITS
        local = self.limits.profile() == "local"
        for k, v in std.items():
            limits.setdefault(k, UNLIMITED if local else v)
        return limits

    def plan_limits(self, paid: bool) -> dict:
        """The effective daily allowances of the free or the paid plan (CMS overrides and profile applied)."""
        return self._plan_limits(paid)

    @staticmethod
    def _student_overrides(conn, student: str) -> dict[str, int]:
        """Unexpired per-student daily limits set in the CMS (cms_control.py, brief 4.6d); they replace the plan's
        value for that kind, up or down. Never raises: no table or a bad row means no override."""
        try:
            now = _now().strftime("%Y-%m-%d %H:%M:%S")
            return {r["kind"]: int(r["daily_limit"]) for r in conn.execute(
                "SELECT kind, daily_limit FROM student_limit_overrides WHERE student=? AND expires > ?",
                (student, now)).fetchall()}
        except Exception:                                   # noqa: BLE001
            return {}

    # ---------------------------------------------------------------- entitlements
    def entitlement(self, student: str) -> dict:
        row = self.db.one("SELECT plan, status, current_period_end FROM subscriptions "
                          "WHERE student=?", (student,))
        active = (row is not None and row["status"] == "active" and row["current_period_end"]
                  and datetime.fromisoformat(row["current_period_end"]) > _now())
        limits = self._plan_limits(bool(active))
        with self.db.tx() as c:
            for k, v in self._student_overrides(c, student).items():
                if k in limits:
                    limits[k] = v
        day = _now().strftime("%Y-%m-%d")
        used = {r["kind"]: r["n"] for r in self.db.all(
            "SELECT kind, n FROM usage WHERE student=? AND day=?", (student, day))}
        return {"plan": row["plan"] if active else "free", "active_until":
                row["current_period_end"] if active else None,
                "limits": limits, "used_today": {k: used.get(k, 0) for k in limits}}

    def consume(self, student: str, kind: str) -> dict:
        """Atomically check today's allowance and count one use.

        The entitlement and usage check happen inside the same SQLite transaction so two
        concurrent requests cannot both observe the last available unit and overspend it.
        """
        if kind not in FREE_LIMITS:
            raise BillingError(f"unknown usage kind: {kind}")
        day = _now().strftime("%Y-%m-%d")
        with self.db.tx() as c:
            row = c.execute(
                "SELECT plan, status, current_period_end FROM subscriptions WHERE student=?",
                (student,),
            ).fetchone()
            active = bool(
                row is not None and row["status"] == "active" and row["current_period_end"]
                and datetime.fromisoformat(row["current_period_end"]) > _now()
            )
            plan = row["plan"] if active else "free"
            limits = self._plan_limits(active)
            for k, v in self._student_overrides(c, student).items():
                if k in limits:
                    limits[k] = v
            limit = limits[kind]
            used_row = c.execute(
                "SELECT n FROM usage WHERE student=? AND kind=? AND day=?",
                (student, kind, day),
            ).fetchone()
            used = int(used_row["n"]) if used_row else 0
            if used >= limit:
                raise BillingError(f"daily {kind} limit reached on the {plan} plan")
            c.execute(
                "INSERT INTO usage(student, kind, day, n) VALUES (?,?,?,1) "
                "ON CONFLICT(student, kind, day) DO UPDATE SET n=usage.n+1",
                (student, kind, day),
            )
            return {
                "plan": plan,
                "active_until": row["current_period_end"] if active else None,
                "limits": limits,
                "used_today": {kind: used + 1},
            }

    def refund(self, student: str, kind: str) -> None:
        """Return a previously consumed unit after a provider-side failure."""
        day = _now().strftime("%Y-%m-%d")
        with self.db.tx() as c:
            c.execute(
                "UPDATE usage SET n=n-1 WHERE student=? AND kind=? AND day=? AND n>0",
                (student, kind, day),
            )
            c.execute(
                "DELETE FROM usage WHERE student=? AND kind=? AND day=? AND n<=0",
                (student, kind, day),
            )

    def _extend(self, conn, student: str, plan: Plan, provider: str, ref: str
                ) -> tuple[str, str]:
        """Add the plan's days; returns the (start, end) this purchase occupies."""
        row = conn.execute("SELECT current_period_end, status FROM subscriptions WHERE student=?",
                           (student,)).fetchone()
        start = _now()
        if row and row["status"] == "active" and row["current_period_end"]:
            start = max(start, datetime.fromisoformat(row["current_period_end"]))
        end = (start + timedelta(days=plan.days)).isoformat()
        conn.execute("INSERT INTO subscriptions(student, plan, status, provider, provider_ref, "
                     "current_period_end) VALUES (?,?,?,?,?,?) ON CONFLICT(student) DO UPDATE "
                     "SET plan=excluded.plan, status='active', provider=excluded.provider, "
                     "provider_ref=excluded.provider_ref, current_period_end=excluded."
                     "current_period_end, updated=datetime('now')",
                     (student, plan.id, "active", provider, ref, end))
        return start.isoformat(), end

    def _fulfil(self, provider: str, event_id: str, ref: str, amount: int, currency: str,
                event_type: str, payment_ref: str = "") -> bool:
        """Idempotent: a repeated event or a mismatched amount changes nothing."""
        with self.db.tx() as c:
            if c.execute("SELECT 1 FROM payment_events WHERE provider=? AND event_id=?",
                         (provider, event_id)).fetchone():
                return False
            co = c.execute("SELECT * FROM checkouts WHERE ref=? AND provider=?",
                           (ref, provider)).fetchone()
            if co is None or co["status"] in ("paid", "refunded", "disputed"):
                raise BillingError("unknown or already-paid checkout")
            if co["amount"] != amount or co["currency"].upper() != currency.upper():
                raise BillingError("amount or currency does not match the checkout")
            c.execute("INSERT INTO payment_events(provider, event_id, type) VALUES (?,?,?)",
                      (provider, event_id, event_type))
            if payment_ref and c.execute(
                    "SELECT 1 FROM payment_events WHERE provider=? AND event_id=?",
                    (provider, _tombstone(payment_ref))).fetchone():
                # the refund/dispute for this payment was processed before its payment event
                c.execute("UPDATE checkouts SET status='refunded', provider_payment=? WHERE ref=?",
                          (payment_ref, ref))
                return False
            c.execute("UPDATE checkouts SET status='paid', provider_payment=? WHERE ref=?",
                      (payment_ref or None, ref))
            start, end = self._extend(c, co["student"], PLANS[co["plan"]], provider, ref)
            c.execute("UPDATE checkouts SET period_start=?, period_end=? WHERE ref=?",
                      (start, end, ref))
        if self.on_paid is not None:
            ent = self.entitlement(co["student"])
            self.on_paid(co["student"], PLANS[co["plan"]].name, ent["active_until"] or "")
        return True

    # ---------------------------------------------------------------- refunds and disputes
    def _revoke(self, provider: str, event_id: str, event_type: str, payment_ref: str,
                reason: str, new_status: str) -> bool:
        """Idempotently take back what one payment granted. Returns True only when access changed."""
        if not payment_ref:
            return False
        notify = None
        with self.db.tx() as c:
            if c.execute("SELECT 1 FROM payment_events WHERE provider=? AND event_id=?",
                         (provider, event_id)).fetchone():
                return False                                       # replay: no-op
            c.execute("INSERT INTO payment_events(provider, event_id, type) VALUES (?,?,?)",
                      (provider, event_id, event_type))
            co = c.execute("SELECT * FROM checkouts WHERE provider=? AND provider_payment=?",
                           (provider, payment_ref)).fetchone()
            if co is None:
                # payment event not seen yet (out-of-order delivery): block it when it arrives
                c.execute("INSERT INTO payment_events(provider, event_id, type) VALUES (?,?,?) "
                          "ON CONFLICT DO NOTHING", (provider, _tombstone(payment_ref), event_type))
                return False
            if co["status"] != "paid":
                return False                       # already refunded/disputed, or never paid
            c.execute("UPDATE checkouts SET status=? WHERE ref=?", (new_status, co["ref"]))
            plan = PLANS[co["plan"]]
            now = _now()
            sub = c.execute("SELECT current_period_end, status FROM subscriptions WHERE student=?",
                            (co["student"],)).fetchone()
            if sub is not None and sub["current_period_end"] and co["period_end"]:
                # remove only the part of this pass that has not been used yet
                lo = max(now, datetime.fromisoformat(co["period_start"]))
                unused = datetime.fromisoformat(co["period_end"]) - lo
                if unused.total_seconds() > 0:
                    end = datetime.fromisoformat(sub["current_period_end"]) - unused
                    c.execute("UPDATE subscriptions SET current_period_end=?, status=?, "
                              "updated=datetime('now') WHERE student=?",
                              (end.isoformat(), "active" if end > now else "revoked",
                               co["student"]))
            if not co["student"].startswith("erased_"):      # never notify a deleted account
                notify = (co["student"], plan.name, reason, co["ref"])
        if self.on_revoked is not None and notify is not None:
            self.on_revoked(*notify)
        return True

    # ---------------------------------------------------------------- checkout
    def checkout(self, student: str, plan_id: str, country: str = "") -> dict:
        plan = PLANS.get(plan_id)
        if plan is None:
            raise BillingError("unknown plan")
        india = country.upper() == "IN"
        provider, currency = ("razorpay", "INR") if india else ("stripe", "USD")
        amount = plan.price[currency]
        ref = "co_" + secrets.token_hex(10)
        with self.db.tx() as c:
            c.execute("INSERT INTO checkouts(ref, student, plan, provider, currency, amount) "
                      "VALUES (?,?,?,?,?,?)", (ref, student, plan.id, provider, currency, amount))
        if provider == "stripe":
            return self._stripe_session(ref, plan, amount, currency)
        return self._razorpay_order(ref, plan, amount, currency)

    def _need(self, *keys: str) -> list[str]:
        missing = [k for k in keys if not self.env.get(k)]
        if missing:
            raise BillingError(f"payments are not configured: set {', '.join(missing)}")
        return [self.env[k] for k in keys]

    def _stripe_session(self, ref: str, plan: Plan, amount: int, currency: str) -> dict:
        (key,) = self._need("STRIPE_SECRET_KEY")
        base = self.env.get("PREPZY_PUBLIC_URL", "http://localhost:8000").rstrip("/")
        form = {"mode": "payment", "client_reference_id": ref, "metadata[ref]": ref,
                "line_items[0][quantity]": "1",
                "line_items[0][price_data][currency]": currency.lower(),
                "line_items[0][price_data][unit_amount]": str(amount),
                "line_items[0][price_data][product_data][name]": f"Prepzy {plan.name}",
                "success_url": f"{base}/app/settings?paid=1#plan", "cancel_url": f"{base}/app/settings#plan"}
        r = self._http.post("https://api.stripe.com/v1/checkout/sessions", data=form,
                            headers={"Authorization": f"Bearer {key}",
                                     "Idempotency-Key": ref})
        if r.status_code != 200:
            raise BillingError(f"Stripe error {r.status_code}")
        return {"provider": "stripe", "ref": ref, "url": r.json()["url"],
                "amount": amount, "currency": currency}

    def _razorpay_order(self, ref: str, plan: Plan, amount: int, currency: str) -> dict:
        key_id, key_secret = self._need("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET")
        r = self._http.post("https://api.razorpay.com/v1/orders", auth=(key_id, key_secret),
                            json={"amount": amount, "currency": currency, "receipt": ref,
                                  "notes": {"ref": ref, "plan": plan.id}})
        if r.status_code != 200:
            raise BillingError(f"Razorpay error {r.status_code}")
        order = r.json()["id"]
        with self.db.tx() as c:
            c.execute("UPDATE checkouts SET status='created:' || ? WHERE ref=?", (order, ref))
        return {"provider": "razorpay", "ref": ref, "order_id": order, "key_id": key_id,
                "amount": amount, "currency": currency, "name": f"Prepzy {plan.name}"}

    # ---------------------------------------------------------------- confirmations
    def stripe_webhook(self, payload: bytes, signature: str, tolerance: int = 300) -> bool:
        (secret,) = self._need("STRIPE_WEBHOOK_SECRET")
        parts = dict(p.split("=", 1) for p in signature.split(",") if "=" in p)
        ts, sig = parts.get("t", ""), parts.get("v1", "")
        expected = hmac.new(secret.encode(), f"{ts}.".encode() + payload,
                            hashlib.sha256).hexdigest()
        if not ts.isdigit() or not hmac.compare_digest(expected, sig):
            raise BillingError("bad Stripe signature")
        if abs(time.time() - int(ts)) > tolerance:
            raise BillingError("stale Stripe event")
        event = json.loads(payload)
        etype = event.get("type")
        obj = (event.get("data") or {}).get("object") or {}
        if etype == "charge.refunded":
            amount, refunded = int(obj.get("amount") or 0), int(obj.get("amount_refunded") or 0)
            if amount <= 0 or refunded < amount:
                return False                      # partial refund: support decides, access stays
            return self._revoke("stripe", event["id"], etype, obj.get("payment_intent") or "",
                                "Your payment was refunded.", "refunded")
        if etype == "charge.dispute.created":
            return self._revoke("stripe", event["id"], etype, obj.get("payment_intent") or "",
                                "Your payment is under dispute with the card issuer.", "disputed")
        ref = obj.get("client_reference_id") or ""
        if etype == "checkout.session.completed":
            status = obj.get("payment_status")
            if status == "paid":
                return self._fulfil("stripe", event["id"], ref, int(obj.get("amount_total", -1)),
                                    obj.get("currency", ""), etype,
                                    obj.get("payment_intent") or "")
            if status == "unpaid":                      # delayed method: wait for the async event
                return self._stripe_mark(event["id"], etype, ref, "pending")
            return False                                # no_payment_required: never one of ours
        if etype == "checkout.session.async_payment_succeeded":
            co = self.db.one("SELECT status FROM checkouts WHERE ref=? AND provider='stripe'",
                             (ref,))
            if co is not None and co["status"] == "paid":
                return False                            # already granted (e.g. a paid completion)
            return self._fulfil("stripe", event["id"], ref, int(obj.get("amount_total", -1)),
                                obj.get("currency", ""), etype, obj.get("payment_intent") or "")
        if etype == "checkout.session.async_payment_failed":
            return self._stripe_mark(event["id"], etype, ref, "failed")
        return False

    def _stripe_mark(self, event_id: str, event_type: str, ref: str, new_status: str) -> bool:
        """Record a Stripe checkout as `pending` or `failed`. Grants nothing, so returns False.

        Only moves forward: `pending` is set from `created`, `failed` from `created` or `pending`.
        A late or replayed event never touches a paid, refunded, disputed or failed checkout.
        """
        allowed = ("created",) if new_status == "pending" else ("created", "pending")
        notify = None
        with self.db.tx() as c:
            if c.execute("SELECT 1 FROM payment_events WHERE provider='stripe' AND event_id=?",
                         (event_id,)).fetchone():
                return False                                       # replay: no-op
            co = c.execute("SELECT * FROM checkouts WHERE ref=? AND provider='stripe'",
                           (ref,)).fetchone()
            if co is None:
                raise BillingError("unknown checkout")
            c.execute("INSERT INTO payment_events(provider, event_id, type) VALUES (?,?,?)",
                      ("stripe", event_id, event_type))
            if co["status"] not in allowed:
                return False
            c.execute("UPDATE checkouts SET status=? WHERE ref=?", (new_status, ref))
            if new_status == "failed" and not co["student"].startswith("erased_"):
                notify = (co["student"], PLANS[co["plan"]].name, ref)
        if self.on_failed is not None and notify is not None:
            self.on_failed(*notify)
        return False

    def razorpay_verify(self, ref: str, order_id: str, payment_id: str, signature: str) -> bool:
        """The page posts what Razorpay's checkout returned; signature proves it."""
        _, key_secret = self._need("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET")
        expected = hmac.new(key_secret.encode(), f"{order_id}|{payment_id}".encode(),
                            hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature or ""):
            raise BillingError("bad Razorpay signature")
        co = self.db.one("SELECT * FROM checkouts WHERE ref=?", (ref,))
        if co is None or co["status"] != f"created:{order_id}":
            if co is not None and co["status"] in ("paid", "refunded", "disputed"):
                return False
            raise BillingError("order does not belong to this checkout")
        return self._fulfil("razorpay", payment_id, ref, co["amount"], co["currency"],
                            "checkout.verified", payment_id)

    def razorpay_webhook(self, payload: bytes, signature: str) -> bool:
        (secret,) = self._need("RAZORPAY_WEBHOOK_SECRET")
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature or ""):
            raise BillingError("bad Razorpay webhook signature")
        event = json.loads(payload)
        name = event.get("event")
        body = event.get("payload") or {}
        if name == "refund.processed":
            ent = (body.get("refund") or {}).get("entity") or {}
            pay = (body.get("payment") or {}).get("entity") or {}
            paid_amount = int(pay.get("amount") or 0)
            if paid_amount <= 0:
                co = self.db.one("SELECT amount FROM checkouts WHERE provider='razorpay' AND "
                                 "provider_payment=?", (ent.get("payment_id") or "",))
                paid_amount = int(co["amount"]) if co else 0
            if paid_amount <= 0 or int(ent.get("amount") or 0) < paid_amount:
                return False                      # partial refund: support decides, access stays
            return self._revoke("razorpay", f"{name}:{ent.get('id', '')}", name,
                                ent.get("payment_id") or "", "Your payment was refunded.",
                                "refunded")
        if name in ("payment.dispute.created", "payment.dispute.lost"):
            ent = (body.get("dispute") or {}).get("entity") or {}
            return self._revoke("razorpay", f"{name}:{ent.get('id', '')}", name,
                                ent.get("payment_id") or "",
                                "Your payment is under dispute with the card issuer.", "disputed")
        if name != "payment.captured":
            return False
        pay = body["payment"]["entity"]
        if self.db.one("SELECT 1 FROM payment_events WHERE provider='razorpay' AND event_id=?",
                       (pay["id"],)):
            return False                          # the page (or an earlier delivery) confirmed it
        notes = pay.get("notes")
        ref = (notes.get("ref", "") if isinstance(notes, dict) else "")
        if not ref and pay.get("order_id"):
            # the checkout page passes no notes, so the payment entity may carry none: match the
            # order we created (status 'created:<order id>')
            row = self.db.one("SELECT ref FROM checkouts WHERE provider='razorpay' AND status=?",
                              (f"created:{pay['order_id']}",))
            ref = row["ref"] if row else ""
        co = self.db.one("SELECT status FROM checkouts WHERE ref=?", (ref,))
        if co is not None and co["status"] in ("paid", "refunded", "disputed"):
            return False                          # the page already confirmed it
        return self._fulfil("razorpay", pay["id"], ref, int(pay["amount"]), pay["currency"],
                            name, pay["id"])
