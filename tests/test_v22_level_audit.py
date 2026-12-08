"""Brief A2: every maths item is levelled by code; a bank may not get further below exam level (ratchet), and the
brief's target (at most 10% below level, no single-step "hard" item) is tracked as a known failure until A4 lands."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from prepzy_check import level_audit as la
from prepzy_check.cartridge import load_all

ROOT = Path(__file__).resolve().parents[1]
BASE = json.loads((ROOT / "reports/level_audit/baseline.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def report():
    return la.run(load_all(ROOT / "cartridges", include_unserved=True))


def _q(question, solution, difficulty="medium", **kw):
    base = dict(id="x-gen-lin-0001", question=question, solution=tuple(solution), difficulty=difficulty, skill="s",
                answer_format="multiple_choice_one", choices={}, traps=(), provenance={}, set_id=None, stimulus=None)
    return SimpleNamespace(**{**base, **kw})


def test_a_bare_drill_is_below_level_and_a_multi_step_context_item_is_not():
    drill = la.audit_item(_q("What value of x satisfies 7x + 8 = 71?", ["7x + 8 = 71", "7x = 63 (subtract 8)",
                                                                          "x = 9", "Answer: D"], "hard"))
    assert drill["steps"] == 2 and drill["below_exam_level"] and not drill["hard_single_step"]
    one = la.audit_item(_q("If (x^5)^4 x^2 = x^p, what is p?", ["x^22", "Answer: E"], "hard"))
    assert one["below_exam_level"] and one["hard_single_step"]
    rich = la.audit_item(_q(
        "A store sells notebooks for $3 each and pens for $2 each. A teacher spent $46 on 18 items for her class. "
        "How many notebooks did she buy?",
        ["n + p = 18", "3n + 2p = 46", "3n + 2(18 - n) = 46", "n + 36 = 46", "n = 10", "Answer: 10"]))
    assert rich["context"] and rich["steps"] == 5 and not rich["below_exam_level"] and rich["band"] >= 2


def test_every_item_in_every_maths_bank_is_levelled_by_code(report):
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    for cid in la.MATHS:
        assert len(report["rows"][cid]) == len(carts[cid].questions)
        for r in report["rows"][cid]:
            assert r["provenance"] == {"by": "code", "rules_version": la.RULES_VERSION}
            assert r["band"] in (1, 2, 3)


def test_no_bank_gets_further_below_exam_level(report):
    """Ratchet: the baseline may be lowered as A3/A4 land, never raised. Re-record it only with a better bank."""
    for cid, e in report["exams"].items():
        b = BASE["baseline"][cid]
        assert e["below_exam_level"] <= b["below_exam_level"], cid
        assert e["hard_single_step"] <= b["hard_single_step"], cid
    assert report["cross_exam"]["sat_shared_with_gre_or_gmat"] <= BASE["baseline"]["sat_shared_with_gre_or_gmat"]


def test_no_stem_is_shared_between_sat_and_gre_or_gmat(report):
    assert report["cross_exam"]["sat_shared_with_gre_or_gmat"] == 0                 # brief A7


def test_sat_gre_and_gmat_quant_banks_meet_the_brief_threshold(report):
    for cid in ("sat_math", "gre_quant", "gmat_quant"):
        e = report["exams"][cid]
        assert e["below_share"] <= la.THRESHOLD_BELOW and e["hard_single_step"] == 0, cid


def test_padding_a_solution_does_not_raise_the_band():
    """Round 3 follow-up: the band counts distinct operations, so extra lines that repeat or restate do not inflate it."""
    lean = ["x = 4 - 1 = 3", "Answer: 9"]
    padded = ["x = 4 - 1", "x = 3", "x = 3", "so x is 3", "x = 4 - 1 = 3", "x = 3 (checked)", "Answer: 9"]
    stem = "What is the value of x if x = 4 - 1?" + " Give your answer as an integer." * 3
    a = la.audit_item(_q(stem, lean))
    b = la.audit_item(_q(stem, padded))
    assert b["steps"] > a["steps"]                          # lines are reported, and padding raises them
    assert a["n_ops"] == b["n_ops"] and a["band"] == b["band"] and a["below_exam_level"] == b["below_exam_level"]


def test_distinct_operations_are_counted_once_each_and_implicit_ones_are_seen():
    one = la.audit_item(_q("What is 7 + 8 + 9 + 10 + 11?", ["7 + 8 = 15", "15 + 9 = 24", "24 + 10 = 34", "34 + 11 = 45",
                                                         "Answer: 45"]))
    assert one["operations"] == ["add"] and one["n_ops"] == 1 and one["below_exam_level"]
    iso = la.audit_item(_q("A price is 20% more than before and is now $144. What was it?",
                           ["New price = 1.2 × original", "1.2P = 144", "P = 120", "Answer: 120"]))
    assert {"multiply", "divide"} <= set(iso["operations"])                 # isolating a coefficient divides


@pytest.mark.xfail(strict=True, reason="Known: GMAT Data Insights is below level; its formats (tables, multi-source, "
                                       "two-part) are not expressible in the spec format yet. Strict: remove when it passes.")
def test_gmat_data_insights_meets_the_brief_threshold(report):
    e = report["exams"]["gmat_di"]
    assert e["below_share"] <= la.THRESHOLD_BELOW and e["hard_single_step"] == 0
