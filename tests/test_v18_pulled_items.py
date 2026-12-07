"""Pulled items (reports.py) stay out of every place that hands a student a NEW item.

Twins skip pulled sources, pulled ids and templates with a pulled output; the legacy
/v1/next-question, /v1/plan, /v1/twin, the question browser, the concept card and the learning loop
honour the same predicate.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import reports as R
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning, _template
from prepzy_check.mocks import Mocks
from prepzy_check.practice import Practice, grade
from prepzy_check.skill_profile import ProfileStore

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _world(carts):
    db = Store(":memory:")
    p = Practice(db, carts)
    return db, Mocks(db, carts, p), R.ItemReports(db, carts)


def pull_admin(rep, cartridge, item_id):
    """Pull through the admin triage path (a confirmed error keeps the item pulled)."""
    out = rep.resolve(cartridge, item_id, "confirmed_error", "admin_t", "key under review")
    assert out["state"] == "pulled"


def pull_auto(rep, cartridge, item_id):
    """Pull through the automatic path: three distinct students with an accuracy reason."""
    for i in range(R.pull_threshold()):
        out = rep.report(f"s_rep{i}", cartridge, item_id, "wrong_answer")
    assert out["pulled"] is True


# ------------------------------------------------------------------------------------ twins
def _twin_case(carts):
    """A sat_math item, a trap answer that names a misconception, and its twin."""
    cart = carts["sat_math"]
    for q in sorted(cart.questions.values(), key=lambda q: q.id):
        for tr in q.traps:
            g = grade(q, str(tr.answer))
            if g.misconception:
                from prepzy_check.twins import twin_for
                t = twin_for(cart, q, misconception=g.misconception)
                if t is not None:
                    return q, str(tr.answer), g.misconception, t
    raise AssertionError("no twin case")


def test_twin_for_skips_pulled_source_pulled_ids_and_pulled_templates(carts):
    from prepzy_check.twins import twin_for
    cart = carts["sat_math"]
    q, _, mc, t = _twin_case(carts)
    assert twin_for(cart, q, misconception=mc, pulled={q.id}) is None
    other = twin_for(cart, q, misconception=mc, pulled={t.id})
    assert other is None or (other.id != t.id and _template(other) != _template(t))
    assert R.withheld({t.id}, f"twin-{_template(t)}-12345")     # a sibling twin of a pulled one
    assert not R.withheld({t.id}, q.id)                          # a stored item keeps its own state


def _one_item_mock(m, cart, q):
    v = m.create_custom("stu", cart.id, length=3, rng=random.Random(1))
    st = m._load("stu", v["id"])
    st["sections"][0]["items"] = [q.id]
    st["sections"][0]["n"] = 1
    m._save(v["id"], st)
    return v["id"]


def test_mock_review_twins_skip_pulled_items_and_templates(carts):
    from prepzy_check.twins import resolve
    db, m, rep = _world(carts)
    cart = carts["sat_math"]
    q, wrong, mc, t = _twin_case(carts)
    mid = _one_item_mock(m, cart, q)
    m.answer("stu", mid, q.id, wrong)
    m.submit_section("stu", mid)
    assert m.results("stu", mid)["review"][0]["twin_id"] == t.id
    # the twin's own id pulled: the review offers no twin from that template
    pull_admin(rep, cart.id, t.id)
    tid = m.results("stu", mid)["review"][0]["twin_id"]
    assert tid is None or (tid != t.id and _template(resolve(cart, tid)) != _template(t))
    # and targeted practice refuses a sibling twin of the pulled one
    p = Practice(db, carts)
    with pytest.raises(ValueError):
        p.start("stu", cart.id, "targeted", item_id=f"twin-{_template(t)}-777", misconception=mc)


def test_mock_review_offers_no_twin_for_a_pulled_source(carts):
    db, m, rep = _world(carts)
    cart = carts["sat_math"]
    q, wrong, mc, _ = _twin_case(carts)
    mid = _one_item_mock(m, cart, q)
    m.answer("stu", mid, q.id, wrong)
    m.submit_section("stu", mid)
    assert m.results("stu", mid)["review"][0]["twin_id"]
    pull_admin(rep, cart.id, q.id)                           # pulled after the test was submitted
    entry = m.results("stu", mid)["review"][0]
    assert entry["twin_id"] is None and entry["correct"] is False   # the submitted result stands


def test_practice_answer_and_mistake_twins_skip_pulled_templates(carts):
    db, _, rep = _world(carts)
    cart = carts["sat_math"]
    q, wrong, mc, t = _twin_case(carts)
    p = Practice(db, carts)
    p.record("stu", cart, q, grade(q, wrong), None, "sess", None)
    assert p._mistake_twins(cart, "stu", 5)
    pull_admin(rep, cart.id, t.id)
    assert all(_template(p._question(cart, i)) != _template(t) for i in p._mistake_twins(cart, "stu", 5))
    with pytest.raises(KeyError):
        p._question(cart, t.id, serving=True)
    assert p._question(cart, t.id).id == t.id                 # answering an already-served id still works
    pull_admin(rep, cart.id, q.id)
    assert p._mistake_twins(cart, "stu", 5) == []


# ------------------------------------------------------------------------------------ learning loop
def test_learning_loop_replaces_a_pending_twin_that_was_pulled(carts):
    from datetime import datetime, timezone
    db = Store(":memory:")
    L = Learning(db, carts, Clock(lambda: datetime(2026, 11, 9, 10, tzinfo=timezone.utc)))
    rep = R.ItemReports(db, carts)
    M = "pct.wrong_base"
    q = next(q for q in carts["sat_math"].questions.values() if any(t.misconception == M for t in q.traps))
    wrong = next(str(t.answer) for t in q.traps if t.misconception == M)
    mk = L.observe("s", "sat_math", q, correct=False, response=wrong, misconception=M)["mistake"]
    t = L.next_item("s", mk["id"])
    assert t is not None and L.next_item("s", mk["id"]).id == t.id   # pending: same item again
    pull_admin(rep, "sat_math", t.id)
    t2 = L.next_item("s", mk["id"])
    assert t2 is None or (t2.id != t.id and _template(t2) != _template(t))
    pull_admin(rep, "sat_math", q.id)                         # the origin's key is under review
    assert L._choose("s", mk["id"]) is None


# ------------------------------------------------------------------------------------ routes
@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.delenv("PREPZY_REPORT_PULL_THRESHOLD", raising=False)
    db = Store(":memory:")
    c = TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"), serve_web=False, db=db))
    r = c.post("/v1/auth/signup", json={"email": "p@b.co", "password": "longpass1", "country": "US",
                                        "exam": "sat_math"}).json()
    return c, db, {"Authorization": "Bearer " + r["token"]}


def test_legacy_next_question_never_recommends_a_pulled_item(client):
    c, db, h = client
    rep = R.ItemReports(db, c.app.state.cartridges)
    first = c.get("/v1/next-question", params={"cartridge_id": "sat_math", "limit": 10}, headers=h).json()
    assert first
    top = first[0]["id"]
    pull_auto(rep, "sat_math", top)
    again = c.get("/v1/next-question", params={"cartridge_id": "sat_math", "limit": 10}, headers=h).json()
    assert top not in {r["id"] for r in again} and len(again) == len(first)
    skill = first[0]["skill"]
    by_skill = c.get("/v1/next-question", params={"cartridge_id": "sat_math", "limit": 10, "skill": skill},
                     headers=h).json()
    assert top not in {r["id"] for r in by_skill}
    plan = c.get("/v1/plan", params={"cartridge_id": "sat_math"}, headers=h).json()
    assert top not in {r["id"] for r in plan["retention_checks"]}


def test_twin_route_and_question_browser_honour_pulls(client, carts):
    c, db, h = client
    cart = c.app.state.cartridges["sat_math"]
    rep = R.ItemReports(db, c.app.state.cartridges)
    q, _, mc, t = _twin_case({"sat_math": cart})
    assert c.get("/v1/twin", params={"cartridge_id": "sat_math", "question_id": q.id,
                                     "misconception": mc}).json()["id"] == t.id
    pull_admin(rep, "sat_math", q.id)
    assert c.get("/v1/twin", params={"cartridge_id": "sat_math", "question_id": q.id,
                                     "misconception": mc}).status_code == 404
    listed = c.get("/v1/cartridges/sat_math/questions", params={"limit": 200}).json()
    assert q.id not in {r["id"] for r in listed} and len(listed) == 200
    found = c.get("/v1/cartridges/sat_math/questions", params={"q": q.question, "limit": 5}).json()
    assert q.id not in {r["id"] for r in found}


def test_concept_card_worked_example_is_never_a_pulled_item(client):
    c, db, h = client
    from prepzy_check.concepts import Concepts
    carts = c.app.state.cartridges
    con = Concepts(db, carts)
    skill = next(iter(carts["sat_math"].skills))
    first = con.card("s", "sat_math", skill)
    worked = first["worked_example"]["id"]
    pull_admin(R.ItemReports(db, carts), "sat_math", worked)
    second = con.card("s", "sat_math", skill)
    assert second["worked_example"]["id"] != worked
    assert worked not in {x["id"] for x in second["ladder"]} if "ladder" in second else True


# ---------------------------------------------------------------- v0.19.1: the checker refuses a pulled item
def _usage(db):
    return [tuple(r) for r in db.all("SELECT * FROM usage ORDER BY 1, 2, 3")]


def test_typed_check_refuses_a_pulled_bank_question_by_id_and_by_text_and_uses_no_check(client):
    c, db, h = client
    rep = R.ItemReports(db, c.app.state.cartridges)
    cart = c.app.state.cartridges["sat_math"]
    q = next(x for x in cart.questions.values() if x.choices and len(x.question) > 60)
    assert c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": q.id,
                                                "working": "x = 1"}).status_code == 200
    used = _usage(db)
    attempts = db.one("SELECT COUNT(*) AS n FROM attempts WHERE item_id=?", (q.id,))["n"]
    pull_admin(rep, "sat_math", q.id)
    for body in ({"question_id": q.id}, {"question_text": q.question}):
        r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "working": "x = 1", **body})
        assert r.status_code == 409 and r.json()["code"] == "item_withdrawn", r.text
        assert "withdrawn" in r.json()["detail"] and "verdict" not in r.json()
    assert _usage(db) == used                                   # the check unit was returned
    assert db.one("SELECT COUNT(*) AS n FROM attempts WHERE item_id=?", (q.id,))["n"] == attempts
    with db.tx() as conn:                                       # restored: checked again
        conn.execute("UPDATE item_status SET state='live' WHERE cartridge='sat_math' AND item_id=?", (q.id,))
    assert c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": q.id,
                                                "working": "x = 1"}).status_code == 200


def test_photo_preview_refuses_a_pulled_bank_question_before_reading_the_photo(client):
    c, db, _ = client
    r = c.post("/v1/auth/signup", json={"email": "adult@b.co", "password": "longpass1", "country": "US",
                                        "exam": "sat_math", "birth_year": 1990}).json()
    h = {"Authorization": "Bearer " + r["token"]}
    rep = R.ItemReports(db, c.app.state.cartridges)
    qid = sorted(c.app.state.cartridges["sat_math"].questions)[5]
    pull_admin(rep, "sat_math", qid)
    used = _usage(db)
    r = c.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math", "question_id": qid},
               files={"photos": ("a.png", b"\x89PNG\r\n", "image/png")})
    assert r.status_code == 409 and r.json()["code"] == "item_withdrawn", r.text
    assert _usage(db) == used
