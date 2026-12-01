"""The learning loop: evidence before diagnosis, server-side independence, proof of mastery."""

from datetime import datetime, timedelta, timezone

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning, _template
from prepzy_check.practice import grade


class Tick:
    def __init__(self):
        self.t = datetime(2026, 11, 9, 10, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def key_of(q):
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


def wrong_with(q, misconception):
    return next(str(t.answer) for t in q.traps if t.misconception == misconception)


def items_with(carts, misconception, n=2):
    sat = carts["sat_math"]
    return [q for q in sat.questions.values()
            if any(t.misconception == misconception for t in q.traps)][:n]


M = "pct.wrong_base"


def first_mistake(L, carts):
    q = items_with(carts, M, 1)[0]
    r = L.observe("s", "sat_math", q, correct=False, response=wrong_with(q, M), misconception=M)
    return r["mistake"]


def test_grid_in_origin_gets_a_grid_in_twin_that_grades_by_value(L, carts):
    """A student-produced-response origin (no letter key) legitimately gets a grid-in twin from its own family; callers
    must key it by value, not by sorted(correct_choices)[0] (that flaked test_student_journey_across_features)."""
    q = next(q for q in items_with(carts, M, 1000) if not q.correct_choices)
    r = L.observe("s", "sat_math", q, correct=False, response=wrong_with(q, M), misconception=M)
    twin = L.next_item("s", r["mistake"]["id"])
    assert not twin.correct_choices and twin.correct_value
    assert L.attempt("s", r["mistake"]["id"], twin.id, key_of(twin))["correct"] is True


# ---------------------------------------------------------------- evidence before diagnosis
def test_one_trap_match_is_only_suspected(L, carts):
    m = first_mistake(L, carts)
    assert m["evidence"] == "suspected" and m["state"] == "detected"


def test_same_misconception_on_a_second_item_confirms(L, carts):
    a, b = items_with(carts, M, 2)
    L.observe("s", "sat_math", a, correct=False, response="x", misconception=M)
    again = L.observe("s", "sat_math", a, correct=False, response="x", misconception=M)
    assert again["mistake"]["evidence"] == "suspected"          # same item twice: not enough
    m = L.observe("s", "sat_math", b, correct=False, response="x", misconception=M)["mistake"]
    assert m["evidence"] == "confirmed" and m["state"] == "diagnosed"


def test_a_proven_checker_step_confirms_at_once(L, carts):
    q = items_with(carts, M, 1)[0]
    m = L.observe("s", "sat_math", q, correct=False, response="w", misconception=M,
                  source="check", proven=True)["mistake"]
    assert m["evidence"] == "confirmed"


def test_wrong_answer_without_a_trap_names_no_misconception(L, carts):
    q = carts["sat_math"].questions["sat-alg-001"]
    m = L.observe("s", "sat_math", q, correct=False, response="999",
                  misconception=None)["mistake"]
    assert m["evidence"] == "unclassified" and m["misconception"] is None
    assert "no pattern identified" in m["name"]
    assert L.next_action("s", "sat_math")["type"] == "practice"     # not sent to remediate


def test_unknown_misconception_ids_are_not_trusted(L, carts):
    q = items_with(carts, M, 1)[0]
    m = L.observe("s", "sat_math", q, correct=False, response="w",
                  misconception="made.up.by.a.model")["mistake"]
    assert m["misconception"] is None and m["evidence"] == "unclassified"


# ---------------------------------------------------------------- twins are exact and fresh
def test_twin_sets_the_same_trap_has_a_correct_key_and_is_fresh(L, carts):
    m = first_mistake(L, carts)
    t = L.next_item("s", m["id"])
    assert t.id != m["origin_item"] and t.skill == m["skill"]
    assert grade(t, key_of(t)).correct
    assert grade(t, wrong_with(t, M)).misconception == M


# ---------------------------------------------------------------- independence and mastery
def solve(L, mid, correct=True, hint=False):
    t = L.next_item("s", mid)
    if hint:
        L.hint("s", mid, t.id)
    return L.attempt("s", mid, t.id, key_of(t) if correct else wrong_with(t, M)), t


def test_hinted_success_does_not_count(L, carts):
    m = first_mistake(L, carts)
    r, _ = solve(L, m["id"], hint=True)
    assert r["correct"] and not r["independent"] and not r["counted"]
    assert r["mistake"]["streak"] == 0 and r["mistake"]["state"] == "practising"


def test_full_path_to_mastery_needs_four_independent_successes(L, carts):
    m = first_mistake(L, carts)
    r, _ = solve(L, m["id"])
    assert r["mistake"]["state"] == "practising"                # one right answer is not mastery
    r, _ = solve(L, m["id"])
    assert r["mistake"]["state"] == "review_due"
    assert L.next_item("s", m["id"]) is None                    # review locked until it is due
    with pytest.raises(ValueError):
        L.attempt("s", m["id"], "twin-pct-1", "A")
    L.tick.t += timedelta(days=3)
    r, _ = solve(L, m["id"])
    assert r["mistake"]["state"] == "provisionally_mastered"
    t = L.next_item("s", m["id"])
    from prepzy_check.learning import _resolve
    twins = {_template(_resolve(carts["sat_math"], e["item_id"])) for e in L.timeline("s", m["id"])
             if e["kind"].startswith("attempt:remediation")}
    origin_tpl = _template(carts["sat_math"].questions[m["origin_item"]])
    assert len(twins) == 1                                      # twins: one fixed template
    assert _template(t) not in twins | {origin_tpl}             # transfer: a different kind
    assert grade(t, key_of(t)).correct
    r = L.attempt("s", m["id"], t.id, key_of(t))
    assert r["mistake"]["state"] == "mastered" and r["mistake"]["mastered_at"]
    kinds = [e["kind"] for e in L.timeline("s", m["id"])]
    assert kinds.count("attempt:remediation:twin") == 2 and "attempt:remediation:transfer" in kinds


def test_a_miss_resets_the_streak_and_recurrence_reopens(L, carts):
    m = first_mistake(L, carts)
    solve(L, m["id"])
    r, _ = solve(L, m["id"], correct=False)                     # same trap again
    assert r["mistake"]["streak"] == 0 and r["mistake"]["evidence"] == "confirmed"
    for _ in range(2):
        solve(L, m["id"])
    L.tick.t += timedelta(days=3)
    solve(L, m["id"])
    t = L.next_item("s", m["id"])
    L.attempt("s", m["id"], t.id, key_of(t))
    q = items_with(carts, M, 3)[2]                              # weeks later, same mistake
    back = L.observe("s", "sat_math", q, correct=False, response="w", misconception=M)["mistake"]
    assert back["state"] == "reopened" and back["reopened"] == 1 and back["mastered_at"] is None


def test_each_item_counts_once_and_foreign_items_are_refused(L, carts):
    m = first_mistake(L, carts)
    r, t = solve(L, m["id"])
    before = L.mistake("s", m["id"])["streak"]
    again = L.attempt("s", m["id"], t.id, key_of(t))          # v0.22.1: replayed, never counted twice
    assert again["duplicate"] and L.mistake("s", m["id"])["streak"] == before
    other = next(q for q in carts["sat_math"].questions.values() if q.skill != m["skill"])
    with pytest.raises(ValueError):
        L.attempt("s", m["id"], other.id, key_of(other))
    with pytest.raises(KeyError):
        L.attempt("intruder", m["id"], t.id, key_of(t))          # another student's mistake


def test_only_the_served_item_counts_and_repeat_requests_return_it(L, carts):
    m = first_mistake(L, carts)
    t1 = L.next_item("s", m["id"])
    assert L.next_item("s", m["id"]).id == t1.id                # no shopping for an easier twin
    from prepzy_check.twins import make_item
    from prepzy_check.templates import TEMPLATES
    tpl = next(t for t in TEMPLATES if t.cartridge == "sat_math" and t.skill == m["skill"])
    other = carts["sat_math"].item_to_question(make_item(tpl, 424242))
    with pytest.raises(ValueError):
        L.attempt("s", m["id"], other.id, key_of(other))        # never served for this step
