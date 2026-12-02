"""Backlog section 6: two-minute notes, trap alerts, strategy cards, my revision sheet and flashcards.

The notes' worked examples go through the same code checks as bank items: they are parsed by the cartridge loader,
audited by bank_integrity.audit_question, typeset by the student page's own mx(), and every working line must be
accepted by the checker. Each trap's wrong line must be rejected by the checker. Student data is own-data only."""
from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient

from prepzy_check import bank_integrity, misconceptions, revision
from prepzy_check.api import create_app
from prepzy_check.cartridge import Cartridge
from prepzy_check.checker import Checker, CheckRequest
from prepzy_check.db import Store
from prepzy_check.learning import Learning
from prepzy_check.revision import Revision
from prepzy_check.revision_notes import NOTES, REVIEW, example_item

EXAMS = ("sat_math", "gre_quant", "gmat_quant")


@pytest.fixture(scope="module")
def note_world(cartridges):
    carts, items = dict(cartridges), {}
    for cid in EXAMS:
        items[cid] = [example_item(cid, n) for n in NOTES[cid]]
        carts[cid] = cartridges[cid].with_questions(items[cid])     # the loader's own validation runs here
    return carts, items, Checker(carts)


def test_every_skill_on_the_open_exams_has_exactly_one_note(cartridges):
    for cid in EXAMS:
        skills = [n["skill"] for n in NOTES[cid]]
        assert sorted(skills) == sorted(cartridges[cid].skills), cid
        assert len(skills) == len(set(skills))
    assert {c: len(NOTES[c]) for c in EXAMS} == {"sat_math": 21, "gre_quant": 18, "gmat_quant": 7}


def test_worked_examples_pass_the_bank_integrity_audit(note_world):
    carts, items, _ = note_world
    for cid in EXAMS:
        seen: dict[str, str] = {}
        for it in items[cid]:
            q = carts[cid].questions[it["id"]]
            assert bank_integrity.audit_question(q, carts[cid], {}, seen) == [], it["id"]


def test_checker_accepts_every_line_of_every_worked_example(note_world):
    _, items, checker = note_world
    for cid in EXAMS:
        for it in items[cid]:
            r = checker.check(CheckRequest(cartridge=cid, question_id=it["id"], working_text="\n".join(it["solution"])))
            assert r.verdict == "correct", (it["id"], r.verdict)
            assert all(ln.status in ("ok", "answer") for ln in r.lines), (it["id"], [ln.status for ln in r.lines])


def test_checker_rejects_every_trap_line(note_world):
    _, items, checker = note_world
    for cid in EXAMS:
        for n, it in zip(NOTES[cid], items[cid]):
            wrong = n["trap"]["wrong_line"]
            assert wrong, it["id"]
            r = checker.check(CheckRequest(cartridge=cid, question_id=it["id"],
                                           working_text="\n".join([it["solution"][0], wrong])))
            assert r.verdict == "incorrect" and r.lines[-1].status == "wrong", (it["id"], wrong)


def test_worked_examples_typeset_cleanly_on_the_student_page(note_world):
    carts, items, _ = note_world
    import shutil
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    for cid in EXAMS:
        base = carts[cid]
        only = Cartridge(id=cid, name=base.name, exam=base.exam, version=base.version,
                         content_areas=base.content_areas, skills=base.skills, answer_formats=base.answer_formats,
                         questions={i["id"]: base.questions[i["id"]] for i in items[cid]})
        assert bank_integrity.typeset_leftovers(only) == {}, cid


def test_traps_name_library_misconceptions_for_the_same_skill():
    """Where the hand-written mistake library has a misconception for a skill, the note's trap names one of them."""
    for cid in EXAMS:
        for n in NOTES[cid]:
            mid = n["trap"]["misconception"]
            library = [m.id for m in misconceptions.for_skill(n["skill"]) if not m.id.startswith("gen.")]
            if mid:
                m = misconceptions.get(mid)
                assert m is not None and m.skill == n["skill"], mid
            assert bool(mid) == bool(library), (cid, n["skill"], library)


def test_every_note_shows_reviewer_and_date_and_never_claims_a_human_review():
    assert REVIEW["label"] == "Prepzy team, 1 Dec 2026, pending review"
    for cid in EXAMS:
        for n in revision.notes(cid):
            assert n["review"]["status"] == "pending review" and n["review"]["date"] == "2026-12-01"


NO_PROMISE = re.compile(r"guarantee|\bpoints?\b|boost your score|raise your score|score of \d|\+\d+", re.I)


def test_strategy_cards_and_pacing_follow_the_official_timings_without_score_promises():
    sat, gre, gmat = (revision.strategy(c) for c in EXAMS)
    assert [(s["questions"], s["minutes"]) for s in sat["pacing"]["sections"]] == [(22, 35), (22, 35)]
    assert [(s["questions"], s["minutes"]) for s in gre["pacing"]["sections"]] == [(12, 21), (15, 26)]
    assert [(s["questions"], s["minutes"]) for s in gmat["pacing"]["sections"]] == [(21, 45)]
    assert sat["pacing"]["sections"][0]["seconds_per_question"] == 95
    assert gmat["pacing"]["sections"][0]["seconds_per_question"] == 129
    assert "try a negative, zero and a fraction" in gre["cards"][0]["title"].lower()
    assert "plug in an answer" in sat["cards"][0]["title"].lower()
    assert "no calculator" in gmat["cards"][0]["title"].lower()
    for s in (sat, gre, gmat):
        text = json.dumps(s["cards"]) + s["pacing"]["note"]
        assert not NO_PROMISE.search(text), NO_PROMISE.search(text)
    with pytest.raises(KeyError):
        revision.strategy("lsat")


# ------------------------------------------------------------------------------- the student's own data
WRONG = "20% of 40 = 8"


def _proven_wrong(L, cartridges, student, qid="sat-psd-001", line=WRONG, idem="k1"):
    q = cartridges["sat_math"].questions[qid]
    return L.observe(student, "sat_math", q, correct=False, response=None, misconception="pct.wrong_base",
                     source="check", proven=True, idem=idem,
                     detail={"input_mode": "typed", "first_error": {"line": 1, "text": line, "basis": "proof",
                                                                     "before": []}})


@pytest.fixture()
def L(cartridges):
    return Learning(Store(":memory:"), cartridges)


def test_flashcards_come_from_the_students_own_wrong_lines_with_the_bank_correction(L, cartridges):
    _proven_wrong(L, cartridges, "ann")
    rev = Revision(L.db, cartridges)
    cards = rev.flashcards("ann", "sat_math")["cards"]
    assert len(cards) == 1
    c = cards[0]
    assert c["front"] == WRONG
    assert c["back"]["corrected"] == "0.8P = 40" and c["back"]["corrected_source"] == "worked_solution"
    assert c["back"]["rule"] and c["back"]["mistake"] == misconceptions.get("pct.wrong_base").name
    assert rev.flashcards("ben", "sat_math")["cards"] == []             # nothing for another student


def test_a_verified_rewrite_becomes_the_back_of_the_card_and_raises_a_trap_alert(L, cartridges):
    mid = _proven_wrong(L, cartridges, "ann")["mistake"]["id"]
    rev = Revision(L.db, cartridges)
    assert rev.trap_alerts("ann", "sat_math") == []                     # no alert before a repair
    L.record_repair("ann", mid, "0.8P = 40\nP = 50", "correct")
    card = rev.flashcards("ann", "sat_math")["cards"][0]
    assert card["back"]["corrected"] == "0.8P = 40" and card["back"]["corrected_source"] == "your_rewrite"
    alerts = rev.trap_alerts("ann", "sat_math")
    assert len(alerts) == 1 and alerts[0]["misconception"]["id"] == "pct.wrong_base"
    assert alerts[0]["basis"] == "verified_rewrite" and alerts[0]["title"].startswith("Trap alert:")
    assert "{" not in (alerts[0]["check"] or "")
    assert rev.trap_alerts("ann", "sat_math", skill="linear_systems") == []
    assert rev.trap_alerts("ben", "sat_math") == []


def test_revision_sheet_lists_the_five_most_repeated_mistakes_with_rule_and_example(L, cartridges):
    _proven_wrong(L, cartridges, "ann")
    _proven_wrong(L, cartridges, "ann", qid="sat-psd-001", line="40 + 8 = 48", idem="k2")
    bank = cartridges["sat_math"].questions
    for i, (qid, m) in enumerate([(q.id, t.misconception) for q in bank.values() for t in q.traps
                                  if t.misconception and t.misconception != "pct.wrong_base"][:40]):
        L.observe("ann", "sat_math", bank[qid], correct=False, response="x", misconception=m, idem=f"p{i}")
    sheet = Revision(L.db, cartridges).sheet("ann", "sat_math")
    assert 1 <= len(sheet["items"]) <= 5
    times = [i["times"] for i in sheet["items"]]
    assert times == sorted(times, reverse=True)
    for it in sheet["items"]:
        assert it["rule"] and it["example"]
    pct = next(i for i in sheet["items"] if i["name"] == misconceptions.get("pct.wrong_base").name)
    assert pct["example"]["source"] == "your_working" and pct["example"]["wrong_line"] in (WRONG, "40 + 8 = 48")
    assert Revision(L.db, cartridges).sheet("ben", "sat_math")["items"] == []


# ------------------------------------------------------------------------------- the routes
@pytest.fixture()
def api(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    app = create_app(serve_web=False, db=Store(":memory:"))
    return TestClient(app), app


def _signup(c, email):
    r = c.post("/v1/auth/signup", json={"email": email, "password": "longpass1"})
    assert r.status_code == 200, r.text
    h = {"Authorization": "Bearer " + r.json()["token"]}
    return h, c.get("/v1/me", headers=h).json()["id"]


def test_routes_need_sign_in_cover_the_open_exams_and_return_only_own_data(api, cartridges):
    c, app = api
    assert c.get("/v1/revision/notes?cartridge=sat_math").status_code == 401
    ha, ann = _signup(c, "ann@example.test")
    hb, _ = _signup(c, "ben@example.test")
    r = c.get("/v1/revision/notes?cartridge=gre_quant", headers=ha).json()
    assert len(r["notes"]) == 18 and r["review"]["status"] == "pending review"
    n = c.get("/v1/revision/notes/percentages?cartridge=sat_math", headers=ha).json()
    assert n["example"]["solution"] and n["trap"]["misconception"]["id"] == "pct.wrong_base"
    assert c.get("/v1/revision/notes/nope?cartridge=sat_math", headers=ha).status_code == 404
    assert c.get("/v1/revision/strategy?cartridge=lsat", headers=ha).status_code == 404
    assert c.get("/v1/revision/strategy?cartridge=gmat_quant", headers=ha).json()["pacing"]["sections"][0][
        "questions"] == 21
    _proven_wrong(app.state.learning, cartridges, ann)
    assert len(c.get("/v1/revision/flashcards?cartridge=sat_math", headers=ha).json()["cards"]) == 1
    assert c.get("/v1/revision/flashcards?cartridge=sat_math", headers=hb).json()["cards"] == []
    assert len(c.get("/v1/revision/sheet?cartridge=sat_math", headers=ha).json()["items"]) == 1
    assert c.get("/v1/revision/sheet?cartridge=sat_math", headers=hb).json()["items"] == []
    assert c.get("/v1/revision/trap-alerts?cartridge=sat_math", headers=hb).json()["alerts"] == []
