"""dev(7) review P0.1: a transfer question must test the SAME misconception, from a different family. Without one,
the pattern is never marked mastered."""
import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning, _template, sets_trap
from test_learning_loop import Tick


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def _at_transfer(L, carts, cid, mis):
    origin = next(q for q in carts[cid].questions.values() if any(t.misconception == mis for t in q.traps))
    mid = L.observe("s", cid, origin, correct=False, response="x", misconception=mis)["mistake"]["id"]
    with L.db.tx() as c:
        c.execute("UPDATE mistakes SET state='provisionally_mastered', streak=0 WHERE id=?", (mid,))
    return mid, origin


# the four counterexamples the dev(7) review reproduced (each once got a transfer question testing another error)
CASES = [("sat_math", "lin.move_term_keeps_sign"), ("gre_quant", "pctchg.new_as_base"),
         ("gmat_quant", "mean.total_from_wrong_count"), ("gmat_di", "ds.combined_too_early")]


@pytest.mark.parametrize("cid, mis", CASES)
def test_a_transfer_question_tests_the_same_misconception_or_none_is_served(L, carts, cid, mis):
    mid, origin = _at_transfer(L, carts, cid, mis)
    q = L._choose("s", mid)
    if q is not None:
        assert sets_trap(q, mis), (q.id, [t.misconception for t in q.traps])
        assert _template(q) != _template(origin)
    else:
        assert L.next_item("s", mid) is None
        assert L.mistake("s", mid)["state"] == "provisionally_mastered"        # never mastered without it


def test_without_a_targeted_transfer_the_record_is_never_mastered(L, carts):
    """A pattern with no second family that sets its trap stays 'fixed on fresh questions'. The pair is taken from
    the live gap list (Session 2 review: a hard-coded pair silently stopped testing anything once it was covered)."""
    from prepzy_check.learning_metrics import transfer_coverage
    from prepzy_check.templates import TEMPLATES
    cov = transfer_coverage(carts, ["sat_math", "gre_quant", "gmat_quant"])
    pairs = [(cid, g.split(":", 1)) for cid, v in cov.items() for g in v["gaps"]
             if any(t.cartridge == cid and t.skill == g.split(":", 1)[0] and g.split(":", 1)[1] in t.misconceptions
                    for t in TEMPLATES)]
    pairs = [(cid, (skill, mis)) for cid, (skill, mis) in pairs
             if not mis.startswith("gen.")              # round 3: generated misconceptions are their own category
             and any(t.misconception == mis for q in carts[cid].questions.values() if q.skill == skill for t in q.traps)]
    if not pairs:
        pytest.skip("every pair has a targeted transfer")
    cid, (skill, mis) = pairs[0]
    mid, _ = _at_transfer(L, carts, cid, mis)
    assert L.next_item("s", mid) is None
    assert L.mistake("s", mid)["state"] == "provisionally_mastered"


def test_near_identical_hand_written_questions_are_one_family(carts):
    import dataclasses
    q = next(q for q in carts["sat_math"].questions.values() if _template(q).startswith("hand:"))
    twin = dataclasses.replace(q, id=q.id + "-copy", question=q.question.replace("3", "7").replace("5", "9"))
    other = dataclasses.replace(q, id=q.id + "-other", question="A completely different situation about trains.")
    assert _template(twin) == _template(q) and _template(other) != _template(q)
    declared = dataclasses.replace(q, learning={"template_family": "pct-discount"})
    assert _template(declared) == "pct-discount"


def test_a_pasted_percent_decrease_question_is_keyed_as_a_positive_percent(carts):
    """Found while adding the transfer families: off-bank, 'fell from 200 to 100; by what percent did it decrease?'
    was keyed -50, so a correct '50' was marked incorrect (a false accusation)."""
    from prepzy_check.checker import Checker, CheckRequest
    from prepzy_check.offbank import OffBankResolver
    ch = Checker(carts, resolver=OffBankResolver())

    def check(text, answer):
        return ch.check(CheckRequest(cartridge="gre_quant", question_text=text, working_text=f"Answer: {answer}"))
    down = "A shop's monthly sales fell from 200 to 100 units. By what percent did they decrease?"
    assert check(down, 50).verdict == "correct"
    wrong = check(down, 100)
    assert wrong.verdict == "incorrect" and wrong.misconception == "pctchg.new_as_base"
    up = "The price of a book rises from $80 to $100. By what percent did the price increase?"
    assert check(up, 25).verdict == "correct" and check(up, 20).verdict == "incorrect"


def test_a_pasted_transfer_question_is_never_keyed_from_its_text(carts):
    """Session 2: model-drafted transfer wording is not keyed off-bank (one misread would accuse a correct answer)."""
    from prepzy_check.checker import Checker, CheckRequest
    from prepzy_check.offbank import OffBankResolver
    from prepzy_check.templates import TEMPLATES
    from prepzy_check.twins import make_item
    fam = next((t for t in TEMPLATES if t.cartridge == "sat_math" and t.name.startswith("g_")), None)
    if fam is None:
        pytest.skip("no transfer families saved")
    item = make_item(fam, 3)
    key = item["answer"].get("choice") or item["answer"].get("value")
    r = Checker(carts, resolver=OffBankResolver()).check(CheckRequest(
        cartridge="sat_math", question_text=item["question"], working_text=f"Answer: {key}"))
    assert r.verdict not in ("incorrect",), r.verdict                       # never an accusation
