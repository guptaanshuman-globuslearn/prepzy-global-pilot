"""Session 2: the code gates behind model-drafted content. GPT drafts; code decides. No network in these tests."""
import copy
import json
import random
from decimal import Decimal
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.family_spec import Spec, SpecError, _Expr, load_dir, spec_sha, verify

SPEC = {
    "name": "g_test_fee", "cartridge": "gmat_quant", "skill": "equations_inequalities",
    "answer_format": "multiple_choice_one",
    "params": {"a": {"int": [3, 12]}, "x": {"int": [2, 15]}, "b": {"int": [5, 60]}},
    "derived": {"d": "a*x + b"}, "constraints": ["(d + b) % a == 0", "(d + b) / a != x", "d - b != x"],
    "words": {"who": ["gardener", "mechanic", "plumber"]},
    "unknown": "h", "givens": ["{a}*h + {b} = {d}"], "key": "x",
    "question": "A {who} charges a call-out fee of ${b} plus ${a} per hour. A job cost ${d} in total. "
                "How many hours did it take?",
    "solution": ["{a}h + {b} = {d}", "{a}h = {d} - {b}", "h = {x}"],
    "traps": [{"misconception": "lin.move_term_keeps_sign", "wrong_givens": ["{a}*h - {b} = {d}"],
               "why": "The fee {b} was added instead of subtracted.", "corrected": "{a}h = {d} - {b}"},
              {"misconception": "lin.stopped_early", "wrong_givens": ["h = {d} - {b}"],
               "why": "That is the cost of the hours.", "corrected": "divide by {a}"}]}


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


def test_a_correct_spec_passes_every_gate(carts):
    r = verify(copy.deepcopy(SPEC), carts, seeds=40)
    assert r["ok"], r["errors"]
    s = r["samples"][0]
    assert {m for m, _ in s["traps"]} == {"lin.move_term_keeps_sign", "lin.stopped_early"}


@pytest.mark.parametrize("change, fragment", [
    ({"key": "x + 1"}, "solving the givens gives"),                                   # the key is re-derived by code
    ({"key": "__import__('os').system('true')"}, "bad expression"),                   # nothing a model writes runs
    ({"key": "a.real"}, "not allowed"),
    ({"derived": {"d": "a*x + b", "key": "x"}}, "bad derived name"),
    ({"unknown": "e"}, "unknown must be one letter"),
    ({"givens": ["{a}*h + {b} = {d} + y"]}, "names other than h"),
    ({"traps": [{"misconception": "no.such", "wrong_givens": ["h = {d}"], "why": "w", "corrected": "c"}]},
     "not in the library"),
    ({"question": "A fee of ${b} plus ${a} an hour came to ${d}. Hours? {nope}"}, "unknown placeholder"),
    ({"solution": ["{a}h + {b} = {d}", "h = 1h"]}, "wording"),                         # printed maths lint
])
def test_a_spec_that_breaks_a_rule_is_rejected(carts, change, fragment):
    r = verify({**copy.deepcopy(SPEC), **change}, carts, seeds=10)
    assert not r["ok"] and fragment in " ".join(r["errors"]), r["errors"]


def test_a_trap_equal_to_the_key_or_with_no_variety_is_rejected(carts):
    same = copy.deepcopy(SPEC)
    same["traps"][1]["wrong_givens"] = ["{a}*h + {b} = {d}"]                           # gives the key itself
    assert not verify(same, carts, seeds=10)["ok"]
    flat = copy.deepcopy(SPEC)
    flat["params"] = {"a": {"int": [4, 4]}, "x": {"int": [5, 5]}, "b": {"int": [12, 12]}}
    flat["words"] = {"who": ["gardener"]}
    r = verify(flat, carts, seeds=40)
    assert not r["ok"] and "different questions" in " ".join(r["errors"])


def test_the_evaluator_is_exact_and_refuses_everything_else():
    from fractions import Fraction
    names = {"a", "b"}
    assert _Expr("a/b + gcd(a, 6)", names)({"a": Fraction(4), "b": Fraction(6)}) == Fraction(2, 3) + 2
    for bad in ("a.__class__", "[a]", "lambda: a", "open('x')", "a if b else 0", "(a for a in b)", "c + 1"):
        with pytest.raises(SpecError):
            _Expr(bad, names)
    with pytest.raises(SpecError):
        _Expr("sqrt(a)", names)({"a": Fraction(2), "b": Fraction(1)})


def test_only_specs_unchanged_since_verification_are_loaded(tmp_path, carts):
    good = copy.deepcopy(SPEC)
    good["content_area"] = "Algebra"
    good["provenance"] = {"spec_sha256": spec_sha(good), "source": "model-generated, code-verified",
                          "confirmation_independent": True, "drafter": "a", "confirmer": "b"}
    tampered = copy.deepcopy(good)
    tampered["name"] = "g_test_other"
    tampered["key"] = "x + 1"                                                          # edited after it was verified
    unconfirmed = copy.deepcopy(good)
    unconfirmed["name"] = "g_test_unconfirmed"
    unconfirmed["provenance"] = {**good["provenance"], "confirmation_independent": False}
    (tmp_path / "gmat_quant.json").write_text(json.dumps({"families": [good, tampered, unconfirmed]}))
    names = [t.name for t in load_dir(tmp_path)]
    assert names == ["g_test_fee"]
    item, _ = Spec(good).build_item(random.Random(1))
    assert item["provenance"]["source"] == "model_generated"
    assert item["provenance"]["label"] == "model-generated, code-verified"
    from prepzy_check.templates import Template
    from prepzy_check.twins import make_item
    twin = make_item(Template("g_test_fee", "gmat_quant", "equations_inequalities", "Algebra",
                              "multiple_choice_one", Spec(good).build_item, ()), 3)
    assert twin["provenance"]["label"] == "model-generated, code-verified"           # never "original_template"


def test_every_saved_family_still_passes_the_code_gates(carts):
    """The file's hash proves it was not edited by accident; this proves the content itself (Session 2 review)."""
    from prepzy_check.family_spec import FAMILIES_DIR
    for path in sorted(Path(FAMILIES_DIR).glob("*.json")):
        for raw in json.loads(path.read_text(encoding="utf-8"))["families"]:
            r = verify({k: v for k, v in raw.items() if k != "provenance"}, carts, seeds=25)
            assert r["ok"], (raw["name"], r["errors"])


def test_every_saved_family_is_verified_and_labelled(carts):
    from prepzy_check.family_spec import FAMILIES_DIR
    for path in sorted(Path(FAMILIES_DIR).glob("*.json")):
        for raw in json.loads(path.read_text(encoding="utf-8"))["families"]:
            p = raw["provenance"]
            assert p["source"] == "model-generated, code-verified" and p["confirmation_independent"] is True
            assert p["drafter"] != p["confirmer"] and p["spec_sha256"] == spec_sha(raw)


# ------------------------------------------------------------------ diagnosis proposals
def test_a_diagnosis_proposal_is_kept_only_when_code_reproduces_an_unlabelled_answer(carts):
    from prepzy_check.diagnosis_gen import verify_proposal
    q = carts["gre_quant"].questions["gre-quant-gen-rate-2026-0001"]     # 6 loaves in 2 hours; 6 hours? key 18
    allowed = {"rate.additive", "rate.inverted", "rate.scaled_wrong_way"}
    labelled = {t.answer for t in q.traps if t.misconception} | set(q.correct_choices)
    free = [k for k in q.choices if k not in labelled]
    assert free
    target = q.choices[free[0]]
    assert verify_proposal(q, {"misconception": "rate.additive", "wrong_equation": f"n = {target}"}, allowed) is None
    assert verify_proposal(q, {"misconception": "rate.inverted", "wrong_equation": "n = 6*2/6"}, allowed) is None
    assert verify_proposal(q, {"misconception": "not.allowed", "wrong_equation": "n = 6*6"}, allowed) is None
    hit = verify_proposal(q, {"misconception": "rate.additive", "wrong_equation": "n = 6*6"}, allowed)
    assert hit is None or (hit["answer"] in free and q.choices[hit["answer"]] == "36")


def test_spend_never_passes_the_cap():
    from prepzy_check.family_gen import BudgetExceeded, Spend
    s = Spend(Decimal("0.05"))
    with pytest.raises(BudgetExceeded):
        s.reserve("gpt-5.5-2026-04-23", 4000)                                         # 12k output could cost 0.36
    r = s.reserve("gpt-6-luna", 4000)
    s.settle("t", "gpt-6-luna", r, 1000, 1000)
    assert s.spent < Decimal("0.05")


def test_content_jobs_call_only_dated_models():
    """Owner decision D5 (16 Nov 2026): every model a content job calls is a dated snapshot, so a run is reproducible."""
    import re
    from prepzy_check import diagnosis_gen, family_gen
    dated = re.compile(r"^gpt-[0-9.]+(-[a-z]+)?-20\d\d-\d\d-\d\d$")
    for m in (family_gen.DRAFTER, family_gen.CONFIRMER, diagnosis_gen.PROPOSER, diagnosis_gen.CONFIRMER):
        assert dated.match(m), m
        assert m in family_gen.PRICES and m in family_gen.MAX_OUT
    assert family_gen.DRAFTER != family_gen.CONFIRMER and diagnosis_gen.PROPOSER != diagnosis_gen.CONFIRMER
