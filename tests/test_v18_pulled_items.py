"""Pulled items (reports.py) stay out of every place that hands a student a NEW item.

Fixed forms (IELTS full tests, TOEFL Form A) leave a pulled item out of a new attempt and score a
shortened form, never on the full form's scale; an item pulled while a section is open is voided at
submit; twins skip pulled sources, pulled ids and templates with a pulled output; the legacy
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
from prepzy_check.mocks import Mocks, MockError, toefl_module_ids
from prepzy_check.practice import Practice, grade
from prepzy_check.skill_profile import ProfileStore

ROOT = Path(__file__).resolve().parents[1]
GT = "ielts_gt_reading_full"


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


def _ielts_right(q):
    a = q.answer
    if "pairs" in a:
        return [f"{k}:{v}" for k, v in a["pairs"].items()]
    if "text" in a:
        return a["text"]
    if "choices" in a:
        return ",".join(a["choices"])
    return a.get("choice") or a.get("value")


def _toefl_key(q):
    if q.answer_format == "word_completion":
        return list(q.answer["parts"])
    if q.answer_format == "word_order":
        return list(q.answer["order"])
    return q.answer["choice"]


# ------------------------------------------------------------------------------------ IELTS forms
@pytest.mark.parametrize("exam", ["ielts_listening_full", "ielts_reading_full", GT])
def test_new_ielts_attempt_leaves_the_pulled_item_out_and_scores_a_shortened_form(carts, exam):
    db, m, rep = _world(carts)
    form = m.forms(exam)[0]
    full = m._form_items(exam, form)
    gone = full[5]
    pull_admin(rep, "ielts_english", gone)
    v = m.create_full("stu", exam, form=form)
    st = m._load("stu", v["id"])
    sec = st["sections"][0]
    assert gone not in sec["items"] and len(sec["items"]) == 39 and sec["n"] == 39
    assert [w["id"] for w in sec["withdrawn"]] == [gone] and sec["full_n"] == 40
    assert gone not in {i["id"] for i in v["section"]["items"]}
    assert v["section"]["withdrawn"] == [{"number": 6}] and v["section"]["withdrawn_note"]
    with pytest.raises(MockError, match="not in the current section"):
        m.answer("stu", v["id"], gone, "anything")
    for qid in sec["items"]:
        _, q = m.item(st, qid)
        m.answer("stu", v["id"], qid, _ielts_right(q))
    m.submit_section("stu", v["id"])
    res = m.results("stu", v["id"])
    sc = res["score"]
    assert sc["raw"] == {**sc["raw"], "correct": 39, "of": 39}
    assert sc["shortened"] is True and sc["withdrawn"] == 1 and sc["full_length"] == 40
    assert sc["band"] is None and "Shortened form" in sc["note"] and "no band" in sc["note"]
    assert "out of 40" not in sc["note"]
    assert sum(p["of"] for p in sc["raw"]["by_part"]) == 39
    assert gone not in {e["id"] for e in res["review"]}
    assert res["sections"][0]["of"] == 39 and res["sections"][0]["withdrawn"] == 1
    # no evidence is recorded for the withdrawn item
    assert db.one("SELECT COUNT(*) n FROM attempts WHERE item_id=?", (gone,))["n"] == 0


def test_unshortened_ielts_result_is_unchanged(carts):
    _, m, _ = _world(carts)
    v = m.create_full("stu", GT)
    st = m._load("stu", v["id"])
    assert len(st["sections"][0]["items"]) == 40 and st["sections"][0]["withdrawn"] == []
    m.submit_section("stu", v["id"])
    sc = m.results("stu", v["id"])["score"]
    assert sc["shortened"] is False and sc["raw"]["of"] == 40 and "out of 40" in sc["note"]


def test_form_choice_prefers_a_form_with_nothing_withdrawn(carts):
    _, m, rep = _world(carts)
    exam = "ielts_reading_full"
    forms = m.forms(exam)
    assert len(forms) >= 2
    for f in forms[:-1]:
        pull_admin(rep, "ielts_english", m._form_items(exam, f)[0])
    for seed in range(8):
        v = m.create_full(f"s{seed}", exam, rng=random.Random(seed))
        assert m._load(f"s{seed}", v["id"])["spec"]["form"] == forms[-1]


def test_item_pulled_while_the_ielts_test_is_open_is_shown_but_voided(carts):
    db, m, rep = _world(carts)
    v = m.create_full("stu", GT)
    st = m._load("stu", v["id"])
    items = st["sections"][0]["items"]
    late = items[0]
    for qid in items:
        _, q = m.item(st, qid)
        m.answer("stu", v["id"], qid, _ielts_right(q))
    pull_auto(rep, "ielts_english", late)                    # mid-session: the student already saw it
    assert late in m._load("stu", v["id"])["sections"][0]["items"]
    m.submit_section("stu", v["id"])
    res = m.results("stu", v["id"])
    sc = res["score"]
    assert (sc["raw"]["correct"], sc["raw"]["of"]) == (39, 39) and sc["shortened"] is True
    entry = next(e for e in res["review"] if e["id"] == late)
    assert entry["withdrawn"] is True and entry["correct"] is None and entry["solution"] == []
    assert entry["twin_id"] is None and entry["why"] == R.WITHDRAWN_NOTE
    assert db.one("SELECT COUNT(*) n FROM attempts WHERE item_id=?", (late,))["n"] == 0
    # a section already submitted keeps its result when another item is pulled afterwards
    pull_admin(rep, "ielts_english", items[1])
    again = m.results("stu", v["id"])["score"]
    assert (again["raw"]["correct"], again["raw"]["of"]) == (39, 39)


# ------------------------------------------------------------------------------------ TOEFL Form A
def test_new_toefl_attempt_leaves_pulled_items_out_of_router_and_second_module(carts):
    db, m, rep = _world(carts)
    cart = carts["toefl_english"]
    router = toefl_module_ids(cart, "reading", "router")
    upper = toefl_module_ids(cart, "reading", "upper")
    gone_r = next(i for i in router if cart.questions[i].answer_format != "word_completion")
    gone_u = upper[-1]
    pull_admin(rep, cart.id, gone_r)
    pull_auto(rep, cart.id, gone_u)
    v = m.create_toefl("stu", "reading")
    mid = v["id"]
    assert gone_r not in v["section"]["all_ids"] and len(v["section"]["all_ids"]) == len(router) - 1
    assert v["section"]["withdrawn"] and v["section"]["withdrawn_note"]
    for it in v["section"]["items"]:
        m.answer("stu", mid, it["id"], _toefl_key(cart.questions[it["id"]]))
    m.submit_section("stu", mid)
    sec0 = m._load("stu", mid)["sections"][0]
    assert sec0["accuracy"] == 1.0                           # routing uses the remaining items only
    v2 = m.start_next("stu", mid)
    assert v2["section"]["route"] == "harder"
    assert gone_u not in v2["section"]["all_ids"] and len(v2["section"]["all_ids"]) == len(upper) - 1
    for it in v2["section"]["items"]:
        m.answer("stu", mid, it["id"], _toefl_key(cart.questions[it["id"]]))
    m.submit_section("stu", mid)
    res = m.results("stu", mid)
    t = res["toefl"]
    assert t["band_estimate"] is None and res["score"] is None
    assert t["shortened"] is True and t["withdrawn"] == 2 and "Shortened form" in t["note"]
    assert all(s["correct"] == s["of"] for s in t["stages"])
    assert sum(s["of"] for s in t["stages"]) == 50 - 2
    assert [s["withdrawn"] for s in t["stages"]] == [1, 1]
    assert all(s["full_of"] > s["of"] for s in t["stages"])


def test_toefl_writing_set_and_mid_session_void(carts):
    _, m, rep = _world(carts)
    cart = carts["toefl_english"]
    ids = toefl_module_ids(cart, "writing", None)
    pull_admin(rep, cart.id, ids[0])
    v = m.create_toefl("w", "writing")
    assert v["section"]["n"] == 9 and ids[0] not in v["section"]["all_ids"]
    for qid in v["section"]["all_ids"]:
        m.answer("w", v["id"], qid, _toefl_key(cart.questions[qid]))
    pull_admin(rep, cart.id, ids[1])                         # pulled while the set is open
    m.submit_section("w", v["id"])
    t = m.results("w", v["id"])["toefl"]
    assert (t["stages"][0]["correct"], t["stages"][0]["of"]) == (8, 8) and t["withdrawn"] == 2


def test_fixed_form_with_every_item_pulled_is_refused(carts):
    _, m, rep = _world(carts)
    for qid in m._form_items(GT, m.forms(GT)[0]):
        with rep.db.tx() as c:
            rep._set_state(c, "ielts_english", qid, "pulled", "t")
    with pytest.raises(MockError, match="withdrawn"):
        m.create_full("stu", GT)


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


def test_twin_route_question_browser_and_objective_score_honour_pulls(client, carts):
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
    # objective-score: a pulled item is listed as withdrawn and not scored
    eng = c.app.state.cartridges["sat_rw"]
    a, b = sorted(eng.questions)[:2]
    pull_admin(rep, "sat_rw", a)
    body = {"cartridge": "sat_rw", "items": [
        {"id": a, "response": eng.questions[a].answer.get("choice", "A")},
        {"id": b, "response": eng.questions[b].answer.get("choice", "A")}]}
    r = c.post("/v1/english/objective-score", json=body, headers=h)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["max_score"] == 1 and out["withdrawn"] == 1
    assert next(i for i in out["items"] if i["id"] == a)["withdrawn"] is True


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
