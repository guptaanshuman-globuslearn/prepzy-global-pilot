"""Maths coverage for the learning loop (v0.22.1): every SAT Math, GRE Quant and GMAT Quant skill can serve fresh
twins and a transfer question from a DIFFERENT template family, every misconception the bank diagnoses on a skill
has a twin family that sets that exact trap, and every family is verified by code over many seeds."""
from datetime import timedelta

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning, _template
from prepzy_check.practice import grade
from prepzy_check.templates import TEMPLATES
from prepzy_check.twins import make_item

MATH = ("sat_math", "gre_quant", "gmat_quant")
SEEDS = range(1, 61)
# Allowed exception (2 Dec, twin coverage): skills added to the SAT syllabus on 30 Nov with NO items at all, served
# or held. With nothing to answer, no student can make a mistake on them, so there is no mistake to twin and no
# "Beat this mistake" to offer; their content is the unreviewed bank work on branch wip-gre-qc-sat-skills-2026-12-01.
# test_skills_without_content_really_have_none fails the moment one gets an item, which ends the exception.
NO_CONTENT_YET = {
    "sat_math": {s: "added 30 Nov without items; content awaits review (wip-gre-qc-sat-skills-2026-12-01)"
                 for s in ("linear_equations_two_variables", "two_variable_data", "inference_margin_of_error",
                           "statistical_claims", "area_volume")},
}


def _content_skills(cart):
    return [s for s in cart.skills if s not in NO_CONTENT_YET.get(cart.id, {})]


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


def _key(q):
    if q.answer_format == "multiple_choice_multi":
        return sorted(q.correct_choices)
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


@pytest.mark.parametrize("tpl", [t for t in TEMPLATES if t.cartridge in MATH], ids=lambda t: f"{t.cartridge}:{t.name}")
def test_every_family_is_verified_by_code_on_many_seeds(carts, tpl):
    cart = carts[tpl.cartridge]
    assert tpl.skill in cart.skills and tpl.answer_format in cart.answer_formats
    seen_traps, questions = set(), set()
    for seed in SEEDS:
        q = cart.item_to_question(make_item(tpl, seed))
        questions.add(q.question)
        assert grade(q, _key(q)).correct, (tpl.name, seed, q.question)
        if q.choices:
            assert len(set(q.choices.values())) == len(q.choices) >= 4, (tpl.name, seed, q.choices)
        answers = set()
        for t in q.traps:
            assert t.misconception in tpl.misconceptions, (tpl.name, t.misconception)
            g = grade(q, str(t.answer))
            assert not g.correct and g.misconception == t.misconception, (tpl.name, seed, t)
            assert str(t.answer) not in answers
            answers.add(str(t.answer))
            seen_traps.add(t.misconception)
    assert seen_traps == set(tpl.misconceptions), (tpl.name, set(tpl.misconceptions) - seen_traps)
    # families added for coverage must give plenty of fresh questions; older families keep their ids (a twin id
    # must regenerate the same question forever), so they are held to the lower bar they already meet
    need = 20 if tpl.build.__module__.endswith("templates_v22") else 10
    assert len(questions) >= need, f"{tpl.name}: only {len(questions)} distinct questions in {len(SEEDS)} seeds"


@pytest.mark.parametrize("cid", MATH)
def test_every_skill_has_two_template_families(carts, cid):
    fams = {}
    for t in TEMPLATES:
        if t.cartridge == cid:
            fams.setdefault(t.skill, set()).add(t.name)
    thin = {s: sorted(fams.get(s, ())) for s in _content_skills(carts[cid]) if len(fams.get(s, ())) < 2}
    assert not thin, thin


@pytest.mark.parametrize("cid", MATH)
def test_skills_without_content_really_have_none(carts, cid):
    """The exception above is only for a skill with no item in any file: once an item exists, a student can make a
    mistake on it, and that mistake needs a twin family (the tests above then apply)."""
    for skill, reason in NO_CONTENT_YET.get(cid, {}).items():
        assert reason and skill in carts[cid].skills
        have = [q.id for q in carts[cid].questions.values() if q.skill == skill]
        assert not have, f"{cid}:{skill} now has items {have[:3]}: remove it from NO_CONTENT_YET"


@pytest.mark.parametrize("cid", MATH)
def test_every_misconception_the_bank_diagnoses_has_a_twin_family(carts, cid):
    pairs = {(q.skill, t.misconception) for q in carts[cid].questions.values() for t in q.traps if t.misconception}
    missing = sorted((s, m) for s, m in pairs
                     if not any(t.cartridge == cid and t.skill == s and m in t.misconceptions for t in TEMPLATES))
    assert not missing, missing


class Tick:
    def __init__(self):
        from datetime import datetime, timezone
        self.t = datetime(2026, 11, 16, 9, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


# dev(7) review P0.1: mastery needs a transfer question that tests the SAME misconception from a different family.
# Baseline of patterns that have one (learning_metrics.transfer_coverage); it may only go up as content is added.
TARGETED_TRANSFER_FLOOR = {"sat_math": 61, "gre_quant": 54, "gmat_quant": 23, "gmat_di": 3}
# Session 2 target: EVERY diagnosed pair has a targeted transfer, except these named gaps, each with its reason. A gap
# not on this list fails the build; closing one means deleting its line. "Different kind" is judged by an independent
# model (same calculation re-worded is rejected), which is why some pairs stayed open after six drafting rounds.
_REWORDED = "every draft was the same calculation re-worded or failed a gate (6 rounds); queued"
NAMED_GAPS = {
    "sat_math:linear_functions:slope.inverted": _REWORDED,
    "sat_math:linear_functions:slope.sign_mismatch": _REWORDED,
    "sat_math:linear_inequalities:ineq.boundary_included": "inequalities are not in the spec format yet",
    "gre_quant:primes_factors:multi.picked_multiples": _REWORDED,
    "gre_quant:probability:prob.forgot_complement": _REWORDED,
    "gre_quant:probability:prob.part_over_part": _REWORDED,
    "gre_quant:word_problems_arithmetic:work.added_times": _REWORDED,
    "gre_quant:word_problems_arithmetic:work.averaged_times": _REWORDED,
    **{f"gmat_di:di_msr:di.msr.{m}": "multi-source tables are not in the spec format; no generator family"
       for m in ("complement", "miscount", "missed_condition", "missed_source", "order_of_operations",
                 "wrong_quantity")},
}


@pytest.mark.parametrize("cid", MATH)
def test_the_full_loop_reaches_mastery_only_through_a_targeted_transfer(carts, cid):
    """For each skill: a diagnosed mistake -> two fresh twins -> delayed review -> transfer. Where the bank has a
    second family that sets the same trap, the transfer question comes from it and the pattern is mastered; where it
    has none, no transfer question is served and the pattern is never marked mastered."""
    from prepzy_check.learning import sets_trap
    from prepzy_check.learning_metrics import transfer_coverage
    gaps = set(transfer_coverage(carts, [cid])[cid]["gaps"])
    cart = carts[cid]
    failures, mastered = {}, 0
    for skill in _content_skills(cart):
        tick = Tick()
        L = Learning(Store(":memory:"), carts, Clock(tick))
        origin = next((q for q in cart.questions.values() if q.skill == skill and any(t.misconception for t in q.traps)),
                      None) or next(q for q in cart.questions.values() if q.skill == skill)
        mis = next((t.misconception for t in origin.traps if t.misconception), None)
        targeted = mis is None or f"{skill}:{mis}" not in gaps
        mid = L.observe("s", cid, origin, correct=False, response="x", misconception=mis, proven=True)["mistake"]["id"]
        used = set()
        for step in ("twin", "twin", "review", "transfer"):
            if step == "review":
                tick.t += timedelta(days=3, minutes=1)
            q = L.next_item("s", mid)
            if q is None:
                if step == "transfer" and not targeted and L.mistake("s", mid)["state"] == "provisionally_mastered":
                    break                                        # honest stop: no targeted transfer exists
                failures[skill] = f"no {step} item"
                break
            if step == "transfer" and not sets_trap(q, mis):
                failures[skill] = f"transfer {q.id} does not test {mis}"
                break
            used.add((step, _template(q)))
            r = L.attempt("s", mid, q.id, _key(q))
            if not r["counted"]:
                failures[skill] = f"{step} not counted"
                break
        m = L.mistake("s", mid)
        if skill in failures:
            continue
        if not targeted:
            if m["state"] == "mastered":
                failures[skill] = f"mastered without a transfer that tests {mis}"
            continue
        twin_fams = {f for s, f in used if s != "transfer"}
        transfer = {f for s, f in used if s == "transfer"}
        if m["state"] != "mastered" or transfer & twin_fams or _template(origin) in transfer:
            failures[skill] = f"state {m['state']}, transfer family {transfer} vs {twin_fams}"
        mastered += 1
    assert not failures, failures


def test_every_diagnosed_pair_has_a_targeted_transfer_except_the_named_gaps(carts):
    from prepzy_check.learning_metrics import transfer_coverage
    got = {f"{cid}:{g}" for cid, v in transfer_coverage(carts, [*MATH, "gmat_di"]).items() for g in v["gaps"]}
    # Round 3: misconceptions proposed with the exam-level bank (gen.*) exist in one family each, so they have no
    # transfer family yet; such a pattern honestly stops at "fixed on fresh questions" (never "mastered"). They are
    # a named category, reported by learning_metrics, not a silent gap.
    got = {g for g in got if ":gen." not in g}
    assert got <= set(NAMED_GAPS), sorted(got - set(NAMED_GAPS))


@pytest.mark.parametrize("cid", [*MATH, "gmat_di"])
def test_targeted_transfer_coverage_never_shrinks(carts, cid):
    from prepzy_check.learning_metrics import transfer_coverage
    got = transfer_coverage(carts, [cid])[cid]
    assert got["with_targeted_transfer"] >= TARGETED_TRANSFER_FLOOR[cid], got


def test_committed_coverage_items_match_the_builder():
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, str(root / "scripts/build_math_coverage.py"), "--check"], capture_output=True,
                       text=True, env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin"}, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("cid", MATH)
def test_every_maths_skill_has_enough_items_to_practise(carts, cid):
    thin = {s: n for s in _content_skills(carts[cid])
            if (n := sum(1 for q in carts[cid].questions.values() if q.skill == s)) < 40}
    assert not thin, thin


@pytest.mark.parametrize("tpl", [t for t in TEMPLATES if t.cartridge in MATH and t.build.__module__.endswith("templates_v22")],
                         ids=lambda t: f"{t.cartridge}:{t.name}")
def test_new_families_pass_the_cms_validator_and_their_givens_hold_at_the_key(carts, tpl):
    """The same validation a staff-written item gets (schema, key accepted by the marking code, no trap accepted,
    givens true at the key values), so the checker can prove a student's line right or wrong."""
    from prepzy_check.cms_content import validate_item
    cart = carts[tpl.cartridge]
    for seed in range(1, 16):
        item = make_item(tpl, seed)
        res = validate_item(cart, item, item_id=item["id"])
        errs = res["errors"] if isinstance(res, dict) else res.errors
        assert not errs, (tpl.name, seed, errs)


def test_the_checker_never_accuses_correct_working_and_names_every_trap(carts):
    """On fresh twins of every new family: the family's own worked solution is judged correct (no false
    accusation), and each trap answer is judged incorrect with exactly that misconception."""
    from prepzy_check.checker import CheckRequest, Checker
    from prepzy_check.twins import resolve
    ch = Checker(carts)
    bad = []
    for t in [t for t in TEMPLATES if t.build.__module__.endswith("templates_v22")]:
        for seed in (3, 9, 27):
            tid = f"twin-{t.name}-{seed}"
            q = resolve(carts[t.cartridge], tid)
            good = "\n".join([*[s for s in q.solution if not s.startswith("Answer")], f"Answer: {_key(q)}"])
            r = ch.check(CheckRequest(cartridge=t.cartridge, question_id=tid, working_text=good))
            if r.verdict != "correct":
                bad.append((tid, "good", r.verdict))
            for tr in q.traps:
                r = ch.check(CheckRequest(cartridge=t.cartridge, question_id=tid, working_text=f"Answer: {tr.answer}"))
                if r.verdict != "incorrect" or r.misconception != tr.misconception:
                    bad.append((tid, tr.misconception, r.verdict, r.misconception))
    assert not bad, bad


def test_qc_twins_use_the_four_statements_and_a_proved_key(carts):
    """Twin coverage (2 Dec): GRE quantitative comparison twins come from the saved QC families. Every twin shows the
    four fixed QC statements, carries its qc_proof certificate, and code proves the key from it (no sampling)."""
    from prepzy_check import qc_proof
    from prepzy_check.seed_gen_gre import QC_CHOICES, qc_templates
    names = {t.name for t in qc_templates()}
    fams = [t for t in TEMPLATES if t.cartridge == "gre_quant" and t.answer_format == "quantitative_comparison"
            and t.name in names]
    assert len(fams) >= 20, sorted(names)
    for t in fams:
        for seed in (1, 2, 3):
            item = make_item(t, seed)
            assert item["choices"] == QC_CHOICES, t.name
            ok, why = qc_proof.prove(item["key_check"], item["answer"]["choice"])
            assert ok, (t.name, seed, why)
            assert item["provenance"]["label"] == "model-generated, code-verified", t.name
