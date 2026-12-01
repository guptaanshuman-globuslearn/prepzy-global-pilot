"""Round 1 (Final brief s6, s7, s9): remediation episodes, honest pattern tiers, the same-generator rule, and the
repair step for a proven wrong line."""
from datetime import timedelta

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning, _template
from test_learning_loop import M, Tick, key_of, wrong_with
from test_v22_modalities import QID, WRONG, world  # noqa: F401  (fixture)


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def by_family(carts):
    fam = {}
    for q in carts["sat_math"].questions.values():
        if any(t.misconception == M for t in q.traps):
            fam.setdefault(_template(q), []).append(q)
    return fam


def test_two_questions_from_the_same_generator_do_not_confirm_a_pattern(L, carts):
    fam = by_family(carts)
    same = next(qs for f, qs in fam.items() if not f.startswith("hand:") and len(qs) >= 2)
    other = next(qs[0] for f, qs in fam.items() if f != _template(same[0]))
    for q in same[:2]:
        m = L.observe("s", "sat_math", q, correct=False, response=wrong_with(q, M), misconception=M)["mistake"]
    assert m["evidence"] == "suspected" and m["pattern"]["level"] == "possible" and m["pattern"]["contexts"] == 1
    m = L.observe("s", "sat_math", other, correct=False, response=wrong_with(other, M), misconception=M)["mistake"]
    assert m["evidence"] == "confirmed" and m["pattern"]["level"] == "recurring" and m["pattern"]["contexts"] == 2


def test_pattern_language_grows_with_evidence(L, carts):
    q = next(qs[0] for qs in by_family(carts).values())
    m = L.observe("s", "sat_math", q, correct=False, response="x", misconception=M)["mistake"]
    assert m["pattern"] == {"level": "incident", "label": "Seen once so far", "occurrences": 1, "contexts": 1}
    unclassified = L.observe("s", "sat_math", carts["sat_math"].questions["sat-alg-001"], correct=False,
                             response="A", misconception=None)["mistake"]
    assert unclassified["pattern"]["level"] == "skill_gap"


def _master(L, mid):
    for _ in range(2):
        q = L.next_item("s", mid)
        L.attempt("s", mid, q.id, key_of(q))
    L.tick.t += timedelta(days=3, minutes=1)
    for _ in range(2):
        q = L.next_item("s", mid)
        L.attempt("s", mid, q.id, key_of(q))


def test_each_attempt_to_fix_a_pattern_is_its_own_episode(L, carts):
    fam = list(by_family(carts).values())
    a, b, c = fam[0][0], fam[1][0], fam[2][0]
    L.observe("s", "sat_math", a, correct=False, response="x", misconception=M)
    mid = L.observe("s", "sat_math", b, correct=False, response="x", misconception=M)["mistake"]["id"]
    _master(L, mid)
    assert L.mistake("s", mid)["state"] == "mastered"
    L.tick.t += timedelta(days=10)
    m = L.observe("s", "sat_math", c, correct=False, response="x", misconception=M)["mistake"]
    assert m["state"] == "reopened" and m["pattern"]["level"] == "returned"
    eps = L.episodes("s", mid)
    assert [(e["number"], e["reason"], e["state"]) for e in eps] == [(1, "first", "completed"), (2, "recurred", "open")]
    assert eps[0]["independent_successes"] == 4 and eps[0]["close_reason"] == "mastered"
    assert L.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND episode_id IS NULL", (mid,))["n"] == 0


def test_a_proven_wrong_line_can_be_repaired_and_repair_never_counts_as_mastery(world):  # noqa: F811
    client, db, _, account = world
    sid, h = account("repair@example.test")
    working = ["0.8P = 40", "P = 40*0.8", "P = 32", "Answer: A"]
    r = client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": QID, "working": "\n".join(working)})
    assert r.json()["first_wrong_step"]["basis"] == "proof" and r.json()["first_wrong_step"]["line_number"] == 2
    m = client.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["mistakes"][0]
    assert m["repair"] and m["repair"]["text"] == "P = 40*0.8" and m["repair"]["before"] == ["0.8P = 40"]
    bad = client.post(f"/v1/learning/mistakes/{m['id']}/repair", headers=h, json={"working": "P = 40 - 8\nAnswer: A"})
    assert bad.status_code == 200 and not bad.json()["repaired"] and bad.json()["mistake"]["repair"]
    assert bad.json()["first_wrong_step"]["line_number"] == 2                 # counted with the kept line before it
    good = client.post(f"/v1/learning/mistakes/{m['id']}/repair", headers=h,
                       json={"working": "P = 40/0.8\nP = 50\nAnswer: C"}).json()
    assert good["repaired"] and good["mistake"]["repair"] is None
    assert good["mistake"]["streak"] == 0 and good["mistake"]["state"] == m["state"]      # not mastery evidence
    ev = db.all("SELECT correct, independent FROM learning_events WHERE student=? AND kind='repair' ORDER BY at, id", (sid,))
    assert [(e["correct"], e["independent"]) for e in ev] == [(0, 0), (1, 0)]
    assert client.post(f"/v1/learning/mistakes/{m['id']}/repair", headers=h, json={"working": "P = 50"}).status_code == 409


def test_a_look_again_result_offers_no_repair(world):  # noqa: F811
    """Only a PROVEN wrong line can be repaired; a 'take another look' result never invents one."""
    client, db, _, account = world
    sid, h = account("lookagain@example.test")
    r = client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": QID, "working": "\n".join(WRONG)})
    if r.json()["first_wrong_step"]["basis"] in ("proof", "known_trap"):
        pytest.skip("this working is proven wrong in this configuration")
    m = client.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["mistakes"][0]
    assert m["repair"] is None


def test_a_final_answer_mistake_offers_no_line_to_repair(L, carts):
    q = next(qs[0] for qs in by_family(carts).values())
    m = L.observe("s", "sat_math", q, correct=False, response="x", misconception=M)["mistake"]
    assert m["repair"] is None


# ---------------------------------------------------------------- constructed evidence at the transfer check
def _to_transfer(L, mid):
    for _ in range(2):
        q = L.next_item("s", mid)
        L.attempt("s", mid, q.id, key_of(q))
    L.tick.t += timedelta(days=3, minutes=1)
    q = L.next_item("s", mid)
    L.attempt("s", mid, q.id, key_of(q))
    assert L.mistake("s", mid)["state"] == "provisionally_mastered"
    return L.next_item("s", mid)


def _mistake(L, carts, m=M):
    fam = {}
    for q in carts["sat_math"].questions.values():
        if any(t.misconception == m for t in q.traps):
            fam.setdefault(_template(q), []).append(q)
    fam = list(fam.values())
    L.observe("s", "sat_math", fam[0][0], correct=False, response="x", misconception=m)
    return L.observe("s", "sat_math", fam[1][0], correct=False, response="x", misconception=m)["mistake"]["id"]


def test_a_step_checkable_transfer_needs_verified_working_to_count(L, carts):
    verdicts = {"v": "look_again"}
    L.work_checker = lambda cart, item, working: verdicts["v"]
    mid = _mistake(L, carts, "lin.move_term_keeps_sign")         # linear equations: two step-checkable families
    t = _to_transfer(L, mid)
    assert L.needs_working(t), "the transfer check prefers a question whose steps the checker can verify"
    with pytest.raises(ValueError):
        L.attempt("s", mid, t.id, key_of(t))                              # no working: refused, nothing recorded
    r = L.attempt("s", mid, t.id, key_of(t), working="some working")
    assert r["correct"] and not r["counted"] and r["mistake"]["state"] == "provisionally_mastered"
    t2 = L.next_item("s", mid)
    assert t2.id != t.id
    verdicts["v"] = "correct"
    r = L.attempt("s", mid, t2.id, key_of(t2), working="some verified working")
    assert r["counted"] and r["mistake"]["state"] == "mastered"
    assert r["mistake"]["mastery_evidence"] == ("worked" if L.needs_working(t2) else "answer")


def test_verified_working_on_the_first_transfer_masters_with_worked_evidence(L, carts):
    L.work_checker = lambda cart, item, working: "correct"
    mid = _mistake(L, carts, "lin.move_term_keeps_sign")
    t = _to_transfer(L, mid)
    r = L.attempt("s", mid, t.id, key_of(t), working="5x + 3 = 18\n5x = 15\nx = 3")
    assert r["working_verdict"] == "correct" and r["mistake"]["mastery_evidence"] == "worked"


def test_without_a_step_checker_mastery_is_labelled_answer_checked(L, carts):
    mid = _mistake(L, carts)
    t = _to_transfer(L, mid)
    r = L.attempt("s", mid, t.id, key_of(t))
    assert r["mistake"]["state"] == "mastered" and r["mistake"]["mastery_evidence"] == "answer"
