"""Shared helpers for the cross-module regression scenarios (tests/regression, docs/51).

Everything goes through the HTTP API with a TestClient, the way the app and the CMS drive it; direct
database writes are used only to make an otherwise random choice deterministic (which item a practice
session or a mock serves next), never to fake an outcome.
"""

from __future__ import annotations

import copy
import itertools
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

TESTS = Path(__file__).resolve().parent.parent
if str(TESTS) not in sys.path:                      # cms_helpers lives in tests/
    sys.path.insert(0, str(TESTS))

from cms_helpers import make_staff  # noqa: E402

from prepzy_check.api import create_app  # noqa: E402
from prepzy_check.db import Store  # noqa: E402
from prepzy_check.skill_profile import ProfileStore  # noqa: E402

PASSWORD = "longpass1-regression"
CONFIRM = "ERASE MY DATA"
_n = itertools.count(1)


def make_client(tmp_path, db: Store | None = None, *, name: str = "profiles") -> TestClient:
    """A full app (student API + CMS) on its own database and profile folder."""
    return TestClient(create_app(store=ProfileStore(tmp_path / name, b"0123456789abcdef-secret"),
                                 serve_web=False, db=db if db is not None else Store(":memory:")))


def student(client: TestClient, *, exam: str = "sat_math", email: str | None = None,
            birth_year: int = 1995) -> tuple[str, dict]:
    """(student_id, auth headers) for a new adult student."""
    email = email or f"reg{next(_n)}@example.test"
    r = client.post("/v1/auth/signup", json={"email": email, "password": PASSWORD, "country": "US",
                                             "exam": exam, "birth_year": birth_year})
    assert r.status_code == 200, r.text
    body = r.json()
    return body["student_id"], {"Authorization": "Bearer " + body["token"]}


def team(client: TestClient, exams=("sat_math",)) -> dict:
    """{role: headers} for a writer, a reviewer and an approver (three different people)."""
    return {role: make_staff(client, role, exams)[1] for role in ("writer", "reviewer", "approver")}


def cms_item(client: TestClient, headers: dict, cart: str, item_id: str) -> dict:
    r = client.get(f"/v1/cms/items/{cart}/{item_id}", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def publish(client: TestClient, crew: dict, cart: str, item: dict, item_id: str | None, *,
            ack: bool = True, note: str = "regression edit") -> dict:
    """Writer drafts, reviewer passes, approver publishes (the two-person rule end to end)."""
    body = {"cartridge": cart, "item": item, "note": note}
    if item_id:
        body["item_id"] = item_id
    r = client.post("/v1/cms/revisions", headers=crew["writer"], json=body)
    assert r.status_code == 200, r.text
    rid = r.json()["revision"]["id"]
    assert client.post(f"/v1/cms/revisions/{rid}/submit", headers=crew["writer"]).status_code == 200
    r = client.post(f"/v1/cms/revisions/{rid}/review", headers=crew["reviewer"],
                    json={"decision": "pass", "comment": "", "warnings_ack": ack})
    assert r.status_code == 200, r.text
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=crew["approver"], json={"comment": "ok"})
    assert r.status_code == 200, r.text
    return r.json()


def rekey_swap(item: dict, a: str, b: str) -> dict:
    """The same question with the texts of choices `a` (the key) and `b` swapped and the key moved to `b`:
    the correct number is unchanged, only its letter moves. Traps and the worked solution follow."""
    out = copy.deepcopy(item)
    out["choices"][a], out["choices"][b] = out["choices"][b], out["choices"][a]
    assert out["answer"] == {"choice": a}, out["answer"]
    out["answer"] = {"choice": b}
    for t in out.get("traps", []):
        if t["answer"] == b:
            t["answer"] = a
    out["solution"] = [s.replace(f"Answer: {a}", f"Answer: {b}") for s in out.get("solution", [])]
    return out


def practice_serve(client: TestClient, h: dict, cart: str, item_id: str) -> tuple[str, dict]:
    """Start a practice session and make `item_id` its current question, as the picker would."""
    r = client.post("/v1/practice/sessions", headers=h, json={"cartridge": cart, "mode": "adaptive", "length": 3})
    assert r.status_code == 200, r.text
    sid = r.json()["session_id"]
    with client.app.state.student_db.tx() as c:
        c.execute("UPDATE sessions SET current=? WHERE id=?", (item_id, sid))
    return sid, client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()["item"]


def mock_with_item(client: TestClient, h: dict, cart: str, item_id: str) -> str:
    """A section mock whose first question is `item_id` (the rest as the generator chose)."""
    r = client.post("/v1/mocks", params={"cartridge": cart}, headers=h)
    assert r.status_code == 200, r.text
    mid = r.json()["id"]
    db = client.app.state.student_db
    state = json.loads(db.one("SELECT state FROM mocks WHERE id=?", (mid,))["state"])
    items = state["sections"][0]["items"]
    if item_id in items:
        items.remove(item_id)
    items[0] = item_id
    with db.tx() as c:
        c.execute("UPDATE mocks SET state=? WHERE id=?", (json.dumps(state), mid))
    return mid


def finish_mock(client: TestClient, h: dict, mid: str) -> dict:
    """Submit every section (skipping breaks) and return the results."""
    for _ in range(12):
        r = client.post(f"/v1/mocks/{mid}/submit-section", headers=h)
        assert r.status_code == 200, r.text
        if r.json().get("finished"):
            break
        r = client.post(f"/v1/mocks/{mid}/start-next", headers=h)
        assert r.status_code == 200, r.text
        if r.json().get("finished"):
            break
    res = client.get(f"/v1/mocks/{mid}/results", headers=h)
    assert res.status_code == 200, res.text
    return res.json()


def mock_item_ids(client: TestClient, mid: str) -> set[str]:
    state = json.loads(client.app.state.student_db.one("SELECT state FROM mocks WHERE id=?", (mid,))["state"])
    out: set[str] = set()
    for sec in state["sections"]:
        out.update(i for i in sec.get("items", []) if isinstance(i, str))
        for q in sec.get("queue", []) or []:
            if isinstance(q, str):
                out.add(q)
    return out


def all_rows_text(db: Store) -> dict[str, str]:
    """{table: every row of it as JSON text} for every table in the database."""
    out = {}
    for t in db.all("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        rows = db.all(f"SELECT * FROM {t['name']}")
        out[t["name"]] = json.dumps([dict(zip(r.keys(), tuple(r))) for r in rows], default=str)
    return out


STRIPE_ENV = {"STRIPE_SECRET_KEY": "sk_test_x", "STRIPE_WEBHOOK_SECRET": "whsec_x"}


def buy_pass(client: TestClient, h: dict, plan: str = "pass_month") -> str:
    """Buy a pass the way production does: checkout (Stripe is a mock transport), then the signed
    `checkout.session.completed` webhook. Returns the checkout ref."""
    import hashlib
    import hmac
    import time

    import httpx
    billing = client.app.state.billing
    billing.env.update(STRIPE_ENV)
    billing._http = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"id": "cs_test_regression", "url": "https://checkout.stripe.com/x"})))
    r = client.post("/v1/billing/checkout", headers=h, json={"plan": plan})
    assert r.status_code == 200, r.text
    ref, amount = r.json()["ref"], r.json()["amount"]
    body = json.dumps({"id": "evt_" + ref, "type": "checkout.session.completed", "data": {"object": {
        "object": "checkout.session", "client_reference_id": ref, "amount_total": amount, "currency": "usd",
        "payment_status": "paid", "payment_intent": "pi_" + ref}}}).encode()
    t = str(int(time.time()))
    sig = hmac.new(STRIPE_ENV["STRIPE_WEBHOOK_SECRET"].encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    r = client.post("/v1/billing/webhooks/stripe", content=body, headers={"Stripe-Signature": f"t={t},v1={sig}"})
    assert r.status_code == 200 and r.json()["fulfilled"], r.text
    ent = client.get("/v1/billing/entitlement", headers=h).json()
    assert ent["plan"] == plan, ent
    return ref
