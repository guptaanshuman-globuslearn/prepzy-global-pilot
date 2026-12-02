"""Round 5, Workstream A: the student journey (docs/62_ROUND5_JOURNEY_MAP.md).

A1 diagnostic, A2 first-session win, A3 Today card, A4 My Learning, A5 conversion. Everything is read from the real
practice engine and learner-evidence ledger; no model is called."""
from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.learning import _resolve as resolve_item
from prepzy_check.skill_profile import ProfileStore


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "v" * 32)
    monkeypatch.delenv("PREPZY_ENV", raising=False)
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path / "p", b"profile-secret-for-v25-tests")
    client = TestClient(create_app(serve_web=False, db=db, store=profiles))
    return client, db


def student(client, email="a@example.test", birth_year=1995, exam="sat_math"):
    r = client.post("/v1/auth/signup", json={"email": email, "password": "longpass1", "country": "US",
                                             "exam": exam, "birth_year": birth_year}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def trap_answer(q):
    """A wrong response that a declared trap names, else any wrong one."""
    for t in q.traps:
        if t.misconception and str(t.answer).strip():
            return str(t.answer), t.misconception
    return "zzz", None


def right_answer(q):
    if q.correct_choices:
        return sorted(q.correct_choices)[0]
    return q.correct_value


def run(client, h, sid, plan, cart="sat_math"):
    """plan: list of 'wrong' | 'right' | 'unnamed'; returns the answered items."""
    carts = client.app.state.cartridges
    out = []
    for how in plan:
        n = client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()
        if n["done"]:
            break
        it = n["item"]
        q = carts[cart].questions[it["id"]]
        if how == "right":
            resp = right_answer(q)
        elif how == "unnamed":
            resp = "zzz"
        else:
            resp, _ = trap_answer(q)
        r = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                        json={"item_id": it["id"], "response": resp, "seconds": 20})
        assert r.status_code == 200, r.text
        out.append((q, r.json()))
    return out


def start_diag(client, h, cart="sat_math"):
    r = client.post("/v1/practice/sessions", headers=h, json={"cartridge": cart, "mode": "diagnostic"})
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------------------------------------ A1
def test_diagnostic_is_one_set_of_ten_covering_different_skills(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    assert s["mode"] == "diagnostic" and s["length"] == 12 and s["answered"] == 0
    done = run(client, h, s["session_id"], ["right"] * 12)
    skills = [q.skill for q, _ in done]
    assert len(done) == 12 and len({q.id for q, _ in done}) == 12
    assert len(set(skills[:4])) == 4, "coverage first: the first four questions are on four different skills"
    assert client.get(f"/v1/practice/sessions/{s['session_id']}/next", headers=h).json()["done"] is True


def test_diagnostic_resumes_and_is_not_repeated(world):
    client, db = world
    _, h = student(client)
    a = start_diag(client, h)
    run(client, h, a["session_id"], ["right"] * 3)
    again = start_diag(client, h)
    assert again["session_id"] == a["session_id"] and again["answered"] == 3, "an unfinished diagnostic resumes"
    run(client, h, a["session_id"], ["right"] * 9)
    r = client.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "mode": "diagnostic"})
    assert r.status_code == 422 and "already done" in r.text
    # a different exam section has its own diagnostic
    assert client.post("/v1/practice/sessions", headers=h,
                       json={"cartridge": "gre_quant", "mode": "diagnostic"}).status_code == 200


def test_diagnostic_never_spends_the_daily_practice_allowance(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["right"] * 12)
    used = client.get("/v1/billing/entitlement", headers=h).json()["used_today"]
    assert used.get("practice", 0) == 0


def test_report_names_patterns_from_the_ledger_and_labels_the_evidence(world):
    client, db = world
    sid, h = student(client)
    s = start_diag(client, h)
    answered = run(client, h, s["session_id"], ["wrong"] * 6)
    rep = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    named_expected = {q.skill for q, _ in answered if trap_answer(q)[1]}
    assert rep["answered"] == 6 and rep["insight_ready"] is True and rep["can_stop"] is True and rep["provisional"] is True
    early = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    assert "provisional" in early["headline"].lower()
    assert len(rep["top_mistakes"]) <= 5
    for t in rep["top_mistakes"]:
        led = db.one("SELECT * FROM mistakes WHERE id=?", (t["mistake_id"],))
        assert led is not None and led["student"] == sid and t["state"] == led["state"]
        assert t["evidence"] == led["evidence"] and t["evidence_label"]
        assert t["skill"] in named_expected
        assert t["example"]["your_answer"] and t["example"]["correct_answer"]
    counts = [t["times_in_diagnostic"] for t in rep["top_mistakes"]]
    assert counts == sorted(counts, reverse=True), "ranked by how often it appeared in this set"
    assert "official" in rep["note"].lower()


def test_unnamed_misses_are_grouped_by_skill_and_never_invented_as_patterns(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["unnamed"] * 5)
    rep = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    assert rep["top_mistakes"] == [] and rep["unnamed_by_skill"]
    assert ("none matches" in rep["headline"] or "no mistake pattern is named" in rep["headline"].lower()) and rep["insight_ready"] is True


def test_no_insight_before_five_answers(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["wrong"] * 4)
    assert client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()["insight_ready"] is False


def test_a_perfect_set_does_not_overclaim(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["right"] * 12)
    rep = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    assert rep["finished"] is True and rep["top_mistakes"] == []
    assert "not proof" in rep["headline"]


def test_state_is_one_source_of_truth_so_today_never_asks_twice(world):
    client, db = world
    sid, h = student(client)
    st = client.get("/v1/journey/diagnostic", params={"cartridge": "sat_math"}, headers=h).json()
    assert st["status"] == "none" and st["needs_diagnostic"] is True
    s = start_diag(client, h)
    st = client.get("/v1/journey/diagnostic", params={"cartridge": "sat_math"}, headers=h).json()
    assert st["status"] == "in_progress" and st["needs_diagnostic"] is False
    run(client, h, s["session_id"], ["right"] * 12)
    st = client.get("/v1/journey/diagnostic", params={"cartridge": "sat_math"}, headers=h).json()
    assert st["status"] == "done" and st["baseline_done"] is True and st["needs_diagnostic"] is False
    # a student who already has 12 answers on an exam (the old Today baseline) is not asked either
    _, h2 = student(client, "b@example.test")
    s2 = client.post("/v1/practice/sessions", headers=h2, json={"cartridge": "gre_quant", "length": 12}).json()
    run(client, h2, s2["session_id"], ["right"] * 12, cart="gre_quant")
    st2 = client.get("/v1/journey/diagnostic", params={"cartridge": "gre_quant"}, headers=h2).json()
    assert st2["needs_diagnostic"] is False and st2["baseline_done"] is True


def test_diagnostic_writes_only_through_the_unchanged_ledger_paths(world):
    client, db = world
    sid, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["wrong"] * 5)
    kinds = {r["kind"] for r in db.all("SELECT DISTINCT kind FROM learning_events WHERE student=?", (sid,))}
    assert kinds <= {"attempt:practice", "diagnosis"}, kinds


def test_report_belongs_to_its_owner(world):
    client, db = world
    _, h = student(client)
    _, h2 = student(client, "other@example.test")
    s = start_diag(client, h)
    assert client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h2).status_code == 404


# ------------------------------------------------------------------------------------------------ A2


def diag_with_mistakes(client, h, n=8):
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["wrong"] * n)
    return s


def win(client, h, cart="sat_math"):
    return client.get("/v1/journey/first-win", params={"cartridge": cart}, headers=h).json()


def fix_once(client, h, mid, *, hint=False, correct=True):
    carts = client.app.state.cartridges
    nx = client.post(f"/v1/learning/mistakes/{mid}/next", headers=h).json()
    it = nx["item"]
    assert it is not None, nx
    q = resolve_item(carts[nx["mistake"]["cartridge"]], it["id"])
    if hint:
        assert client.post(f"/v1/learning/mistakes/{mid}/hint", headers=h, json={"item_id": it["id"]}).status_code == 200
    resp = right_answer(q) if correct else "zzz"
    body = {"item_id": it["id"], "response": resp}
    if nx.get("show_working"):
        body["working"] = None
    return client.post(f"/v1/learning/mistakes/{mid}/answer", headers=h, json=body)


def test_win_is_none_before_any_mistake(world):
    client, db = world
    _, h = student(client)
    w = win(client, h)
    assert w["stage"] == "none" and "mastery" in w["claim"].lower()


def test_win_found_shows_the_students_own_answer_and_the_codes_reason(world):
    client, db = world
    _, h = student(client)
    diag_with_mistakes(client, h)
    w = win(client, h)
    assert w["stage"] == "found" and w["after"] is None and w["mastered"] is False
    b = w["before"]
    assert b["your_answer"] and b["correct_answer"] and w["name"]
    assert w["evidence_label"] and "not mastery" in w["claim"].lower()


def test_win_fixed_once_needs_an_independent_correct_answer_and_never_says_mastered(world):
    client, db = world
    sid, h = student(client)
    diag_with_mistakes(client, h)
    w = win(client, h)
    assert w["can_fix_now"], "the first win picks a mistake that has a fresh question to serve"
    r = fix_once(client, h, w["mistake_id"])
    assert r.status_code == 200 and r.json()["correct"] is True
    w2 = win(client, h)
    assert w2["stage"] == "fixed_once" and w2["after"]["basis"] == "fresh_question" and w2["state"] != "mastered"
    assert w2["after"]["your_answer"] and w2["mastered"] is False
    assert w2["next"]["fresh_question"], "a fresh question is the next proof, named"
    assert "beaten" in w2["claim"] and "not mastery" in w2["claim"].lower()


def test_a_hinted_answer_is_practice_not_the_fix(world):
    client, db = world
    _, h = student(client)
    diag_with_mistakes(client, h)
    w = win(client, h)
    r = fix_once(client, h, w["mistake_id"], hint=True)
    assert r.json()["correct"] is True and r.json()["counted"] is False
    w2 = win(client, h)
    assert w2["stage"] == "found" and w2["after"]["hinted_only"] is True and "does not count" in w2["after"]["label"]


def test_win_reads_only_and_writes_nothing(world):
    client, db = world
    sid, h = student(client)
    diag_with_mistakes(client, h)
    before = [db.one(f"SELECT COUNT(*) n FROM {t}")["n"] for t in ("learning_events", "mistakes", "attempts")]
    for _ in range(3):
        win(client, h)
    after = [db.one(f"SELECT COUNT(*) n FROM {t}")["n"] for t in ("learning_events", "mistakes", "attempts")]
    assert before == after


def test_win_before_after_of_the_students_own_working_from_a_checked_repair(world):
    client, db = world
    sid, h = student(client)
    learning = client.app.state.learning
    carts = client.app.state.cartridges
    q = next(x for x in carts["sat_math"].questions.values() if any(t.misconception for t in x.traps))
    trap = next(t for t in q.traps if t.misconception)
    learning.observe(sid, "sat_math", q, correct=False, response=str(trap.answer), misconception=trap.misconception,
                     source="check", proven=True,
                     detail={"first_error": {"line": 2, "text": "x = 7", "before": ["2x + 3 = 11"]}})
    w = win(client, h)
    assert w["stage"] == "found" and w["before"]["kind"] == "working"
    assert w["before"]["lines"] == ["2x + 3 = 11", "x = 7"] and w["before"]["wrong_line"] == 2
    mid = w["mistake_id"]
    learning.record_repair(sid, mid, "2x = 8\nx = 4", "correct", {"first_wrong_line": None})
    w2 = win(client, h)
    assert w2["stage"] == "fixed_once" and w2["after"]["basis"] == "verified_rewrite"
    assert w2["after"]["your_working"] == "2x = 8\nx = 4" and w2["mastered"] is False
    assert w2["evidence"] == "confirmed" and w2["state"] != "mastered"


# ------------------------------------------------------------------------------------------------ A3
def today(client, h, cart="sat_math"):
    return client.get("/v1/journey/today", params={"cartridge": cart}, headers=h).json()


def test_today_resumes_the_one_baseline_and_never_asks_for_a_second(world):
    client, db = world
    _, h = student(client)
    t = today(client, h)
    p = t["primary"]
    assert p["kind"] == "practice" and p["minutes"] == 10 and p["why"] and t["priority_skills"] == [], "no separate baseline prompt on Today"
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["right"] * 4)
    p = today(client, h)["primary"]
    assert p["kind"] == "diagnostic" and p["what"] == "Finish your baseline (8 left)" and p["answered"] == 4 and p["minutes"] == 8
    run(client, h, s["session_id"], ["right"] * 8)
    assert today(client, h)["primary"]["kind"] == "practice", "after the diagnostic Today never asks for a second baseline"


def test_today_leads_with_the_ledgers_step_and_names_what_is_pending(world):
    client, db = world
    sid, h = student(client)
    diag_with_mistakes(client, h)
    t = today(client, h)
    p = t["primary"]
    assert p["kind"] == "remediate" and p["mistake_id"] and p["what"] and p["why"] and p["minutes"] >= 3
    na = client.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["next_action"]
    assert p["mistake_id"] == na["mistake_id"], "Today and the fix loop agree on the next step"
    assert t["pending_evidence"] and all(e["what"] for e in t["pending_evidence"])
    for e in t["pending_evidence"]:
        led = db.one("SELECT * FROM mistakes WHERE id=? AND student=?", (e["mistake_id"], sid))
        assert led is not None and led["state"] != "mastered" or e["action"] == "none"


def test_priority_skills_are_at_most_three_each_with_one_plain_line_and_evidence(world):
    client, db = world
    _, h = student(client)
    diag_with_mistakes(client, h, n=9)
    ps = today(client, h)["priority_skills"]
    assert 1 <= len(ps) <= 3
    for sk in ps:
        assert sk["line"] and "\n" not in sk["line"] and sk["name"]
        a = sk["evidence"][0]
        assert a["kind"] == "answers" and a["answered"] >= 1 and a["window_days"] == 30
        assert sk["start"]["skill"] == sk["skill"]
    # ordering: skills with open patterns before skills with only misses
    counts = [sum(1 for e in sk["evidence"] if e["kind"] == "pattern") for sk in ps]
    assert counts == sorted(counts, reverse=True)


def test_priority_skills_stay_silent_without_evidence(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["right"] * 12)
    assert today(client, h)["priority_skills"] == [], "no misses and no patterns: no skill is named"


# ------------------------------------------------------------------------------------------------ A4


def learning_of(client, h):
    return client.get("/v1/journey/my-learning", params={"cartridge": "sat_math"}, headers=h).json()


def master(client, h, mid):
    """Walk the real ladder (two fresh questions, a delayed review after the delay, a transfer question) with right
    answers. Returns True when the ledger says mastered; False when this pattern has no question of a required kind."""
    carts = client.app.state.cartridges
    learning = client.app.state.learning
    real = learning.clock.fn
    shift = [timedelta(0)]
    learning.clock.fn = lambda: real() + shift[0]
    try:
        for _ in range(6):
            m = client.get(f"/v1/learning/mistakes/{mid}", headers=h).json()
            if m["state"] == "mastered":
                return True
            if m["next_step"]["action"] == "wait":
                shift[0] += timedelta(days=4)
                continue
            nx = client.post(f"/v1/learning/mistakes/{mid}/next", headers=h).json()
            if nx["item"] is None:
                return False
            q = resolve_item(carts[m["cartridge"]], nx["item"]["id"])
            body = {"item_id": nx["item"]["id"], "response": right_answer(q)}
            if nx.get("show_working"):
                body["working"] = "\n".join(q.solution)          # the question's own worked solution: every step valid
            client.post(f"/v1/learning/mistakes/{mid}/answer", headers=h, json=body)
        return client.get(f"/v1/learning/mistakes/{mid}", headers=h).json()["state"] == "mastered"
    finally:
        learning.clock.fn = real


def test_my_learning_answers_four_questions_with_inspectable_cards(world):
    client, db = world
    sid, h = student(client)
    diag_with_mistakes(client, h, n=9)
    d = learning_of(client, h)
    assert set(d) >= {"struggling_with", "fixed", "keeps_returning", "what_next", "note"}
    assert d["struggling_with"] and d["fixed"] == []
    c = d["struggling_with"][0]
    led = db.one("SELECT * FROM mistakes WHERE id=?", (c["mistake_id"],))
    assert c["state"] == led["state"] and c["beaten"] is False and c["times_seen"] == led["occurrences"]
    assert [x["done"] for x in c["checks"]] == [False, False, False]
    assert c["timeline"] and all("text" in e and "at" in e for e in c["timeline"])
    assert d["what_next"]["primary"]["what"]


def test_a_pattern_is_beaten_only_through_the_real_mastery_path_and_reopens_honestly(world):
    client, db = world
    sid, h = student(client)
    diag_with_mistakes(client, h, n=12)
    ids = [c["mistake_id"] for c in learning_of(client, h)["struggling_with"]]
    done = None
    for mid in ids:
        if master(client, h, mid):
            done = mid
            break
    assert done, "at least one diagnosed pattern has every kind of question the ladder needs"
    d = learning_of(client, h)
    card = next(c for c in d["fixed"] if c["mistake_id"] == done)
    assert card["beaten"] is True and all(x["done"] for x in card["checks"]) and card["mastered_at"]
    assert db.one("SELECT state FROM mistakes WHERE id=?", (done,))["state"] == "mastered"
    assert all(c["mistake_id"] != done for c in d["struggling_with"] + d["keeps_returning"])
    # it comes back: the same trap on a new question, recorded through the ledger's own path
    learning = client.app.state.learning
    row = db.one("SELECT * FROM mistakes WHERE id=?", (done,))
    cart = client.app.state.cartridges["sat_math"]
    seen = {r["item_id"] for r in db.all("SELECT item_id FROM attempts WHERE student=?", (sid,))}
    q = next(x for x in cart.questions.values() if x.skill == row["skill"] and x.id not in seen
             and any(t.misconception == row["misconception"] for t in x.traps))
    learning.observe(sid, "sat_math", q, correct=False, response="x", misconception=row["misconception"], source="practice")
    d = learning_of(client, h)
    back = next(c for c in d["keeps_returning"] if c["mistake_id"] == done)
    assert back["returned"] is True and back["times_reopened"] == 1 and back["beaten"] is False
    assert not any(c["mistake_id"] == done for c in d["fixed"])
    assert [x["done"] for x in back["checks"]] == [False, False, False]


def test_a_guided_or_hinted_answer_never_makes_a_card_beaten(world):
    client, db = world
    _, h = student(client)
    diag_with_mistakes(client, h, n=9)
    mid = learning_of(client, h)["struggling_with"][0]["mistake_id"]
    fix_once(client, h, mid, hint=True)
    d = learning_of(client, h)
    assert d["fixed"] == [] and all(c["beaten"] is False for c in d["struggling_with"])


# ------------------------------------------------------------------------------------------------ owner deltas (18 Nov)
def test_resume_row_names_what_is_left_and_insights_say_likely(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["wrong"] * 6)
    t = today(client, h)
    assert t["primary"]["kind"] in ("remediate", "diagnostic") and t["diagnostic"]["status"] == "in_progress"
    assert t["diagnostic"]["length"] - t["diagnostic"]["answered"] == 6
    rep = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    assert "likely" in rep["headline"].lower() or "none matches" in rep["headline"] or "no mistake pattern is named" in rep["headline"].lower()
    for m in rep["top_mistakes"]:
        assert m["likely"] is True and "certain" in m["evidence_label"].lower() or m["evidence"] == "confirmed"


def test_recent_progress_lists_fixed_independently_due_and_returned(world):
    client, db = world
    sid, h = student(client)
    diag_with_mistakes(client, h, n=9)
    r0 = today(client, h)["recent"]
    assert r0["fixed_independently"] == []
    mid = client.get("/v1/journey/first-win", params={"cartridge": "sat_math"}, headers=h).json()["mistake_id"]
    fix_once(client, h, mid)
    r1 = today(client, h)["recent"]
    assert len(r1["fixed_independently"]) == 1 and r1["any"] is True
    assert set(r1) >= {"improved", "returned", "due_for_review"}


# ------------------------------------------------------------------------------------------------ Part 0 item 3: honest first five
def test_all_correct_first_five_says_no_clear_weakness_and_invents_none(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["right"] * 5)
    rep = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    assert rep["answered"] == 5 and rep["provisional"] is True and rep["first_five"] == "all_correct"
    assert rep["insight_ready"] is True, "the all-correct student still gets the provisional result"
    low = rep["headline"].lower()
    assert "provisional" in low and "no clear weakness has been identified yet" in low and "broader picture" in low
    assert rep["top_mistakes"] == [] and rep["unnamed_by_skill"] == []
    assert db.one("SELECT COUNT(*) n FROM mistakes WHERE student=(SELECT student FROM sessions WHERE id=?)",
                  (s["session_id"],))["n"] == 0


@pytest.mark.parametrize("how", ["wrong", "unnamed"])
def test_mostly_wrong_first_five_is_calm_and_names_no_pattern_from_one_answer(world, how):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], [how] * 5)
    rep = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    assert rep["first_five"] == "mostly_wrong" and rep["insight_ready"] is True and rep["provisional"] is True
    assert all(t["times_in_diagnostic"] >= 2 for t in rep["top_mistakes"]), "no pattern named from a single answer"
    text = rep["headline"].lower()
    for alarming in ("weak", "fail", "poor", "bad", "struggl", "behind"):
        assert alarming not in text, alarming
    if not rep["top_mistakes"]:
        assert "provisional" in rep["headline"].lower() and "broader picture" in rep["headline"].lower()
        assert rep["unnamed_by_skill"], "the misses are still listed, by skill, so nothing is hidden"


def test_a_mixed_first_five_is_unchanged(world):
    client, db = world
    _, h = student(client)
    s = start_diag(client, h)
    run(client, h, s["session_id"], ["right", "right", "right", "wrong", "right"])
    rep = client.get(f"/v1/journey/diagnostic/{s['session_id']}", headers=h).json()
    assert rep["first_five"] == "mixed"


def test_today_explains_its_recommendation_without_promising_a_gain(world):
    """S5 (freeze brief): the top action names why, its skill, current mastery and what is at stake (an estimate)."""
    client, db = world
    sid, h = student(client)
    p = today(client, h)["primary"]
    assert p["kind"] == "practice" and p["detail"]["skill_name"] and 0 <= p["detail"]["mastery"] <= 100
    assert p["detail"]["early"] is True and "not a promised gain" in p["detail"]["at_stake_line"]
    assert p["detail"]["evidence"] == 0 and "starting guess" in p["detail"]["at_stake_line"]
    diag_with_mistakes(client, h)
    p = today(client, h)["primary"]
    led = db.one("SELECT skill FROM mistakes WHERE id=?", (p["mistake_id"],))
    assert p["kind"] == "remediate" and p["detail"]["skill"] == led["skill"]
    assert p["detail"]["why_chosen"].startswith("You have an open mistake pattern")
    for banned in ("will improve", "guarantee", "boost your score"):
        assert banned not in p["detail"]["at_stake_line"].lower()
