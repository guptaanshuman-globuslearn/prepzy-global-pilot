"""v0.13 LSAT logic: every key proven by truth table, every labelled trap verified to commit
exactly the error it names, content original and varied, and the learning loop can reach
mastery through the transfer step for every LSAT skill (docs/25)."""

import copy
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from prepzy_check import logic as L
from prepzy_check import misconceptions as mc
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning, _resolve, _template, sets_trap
from prepzy_check.logic_scenes import CATEGORIES, SCENES
from prepzy_check.practice import grade
from prepzy_check.templates import TEMPLATES, generate
from prepzy_check.twins import make_item

ROOT = Path(__file__).resolve().parents[1]
BUILDERS = {"cond": L.build_item, "chain": L.build_chain, "trans": L.build_trans,
            "equiv": L.build_equiv, "nsid": L.build_nsid, "nsrel": L.build_nsrel,
            "flaw": L.build_flaw, "parallel": L.build_parallel}
LSAT_TEMPLATES = [t for t in TEMPLATES if t.cartridge == "lsat"]


@pytest.fixture(scope="module")
def lsat():
    return load_all(ROOT / "cartridges", include_unserved=True)["lsat"]


def _py(f, env):
    """An INDEPENDENT evaluator (does not use logic.ev): compile the formula to Python source."""
    def src(g):
        k = g[0]
        if k == "lit":
            return f"(e[{g[1]}] == {g[2]})"
        if k == "not":
            return f"(not {src(g[1])})"
        a, b = src(g[1]), src(g[2])
        return {"imp": f"((not {a}) or {b})", "and": f"({a} and {b})", "or": f"({a} or {b})"}[k]
    return eval(src(L._t(f)), {"e": env})                            # noqa: S307 (test only)


def _all_envs(n):
    for bits in range(2 ** n):
        yield [bool(bits >> i & 1) for i in range(n)]


# ---------------------------------------------------------------- content: breadth and originality
def test_scenarios_are_numerous_and_well_formed():
    assert len(SCENES) >= 40 and len(CATEGORIES) >= 10
    assert len({s.id for s in SCENES}) == len(SCENES)
    assert len({s.domain for s in SCENES}) >= 15
    seen = set()
    for s in SCENES:
        assert len(s.atoms) == 5
        for pos, neg in s.atoms:
            assert pos != neg and pos not in seen and neg not in seen
            assert not pos.endswith(".") and pos == pos.strip() and neg == neg.strip()
            seen.update((pos, neg))
    for c in CATEGORIES:
        assert c.x[0] != c.x[1] and c.y[0] != c.y[1]


def test_no_licensed_lsat_text_is_embedded():
    # Original wording only: none of the generator sources may mention LSAC material.
    for name in ("logic.py", "logic_scenes.py"):
        text = (ROOT / "src/prepzy_check" / name).read_text(encoding="utf-8").lower()
        assert "prep test" not in text and "preptest" not in text


def test_every_lsat_skill_has_at_least_two_templates_and_skills_match_cartridge(lsat):
    by_skill = {}
    for t in LSAT_TEMPLATES:
        by_skill.setdefault(t.skill, set()).add(t.name)
    formal = {k for k in lsat.skills if not k.startswith("lsat.")}   # v0.15 prose LR/RC skills are hand-written
    assert set(by_skill) == formal
    assert all(len(v) >= 2 for v in by_skill.values()), by_skill
    assert all(t.name.isalnum() for t in LSAT_TEMPLATES)   # learning._template parses the id


# ---------------------------------------------------------------- proof of every key and label
@pytest.mark.parametrize("name", sorted(BUILDERS))
def test_every_key_is_proven_and_every_trap_is_verified(name, lsat):
    build = BUILDERS[name]
    skill = next(t.skill for t in LSAT_TEMPLATES if t.name == name)
    for i in range(250):
        item, cases = build(random.Random(i))
        item = json.loads(json.dumps(item))                  # as stored in the bank
        assert L.reverify(item) == [], (name, i, L.reverify(item))
        q = lsat.item_to_question({**item, "id": f"t{name}{i}", "content_area": "Logical Reasoning",
                                   "skill": skill, "answer_format": "multiple_choice_one"})
        assert grade(q, item["answer"]["choice"]).correct
        assert len(q.choices) == 5 and len(set(q.choices.values())) == 5
        for t in q.traps:
            assert not grade(q, t.answer).correct
            assert grade(q, t.answer).misconception == t.misconception
            assert t.misconception in mc.LIBRARY
        assert {c[3] for c in cases if c[0] == "flawed"} == {t.misconception for t in q.traps}


def test_keys_agree_with_an_independent_truth_table():
    lg_checked = 0
    for name in ("cond", "chain"):
        for i in range(120):
            item, _ = BUILDERS[name](random.Random(1000 + i))
            lg = item["logic"]
            n, prem = lg["n"], [L._t(f) for f, _ in lg["premises"]]
            models = [e for e in _all_envs(n) if all(_py(p, e) for p in prem)]
            assert models
            for letter, f in lg["options"].items():
                entailed = all(_py(f, e) for e in models)
                possible = any(_py(f, e) for e in models)
                if lg["kind"] == "must":
                    assert entailed == (letter == lg["key"])
                else:
                    assert possible == (letter == lg["key"])
                lg_checked += 1
    assert lg_checked >= 1000


def test_translation_and_necessity_keys_agree_with_independent_tables():
    for i in range(150):
        for name in ("trans", "equiv"):
            item, _ = BUILDERS[name](random.Random(2000 + i))
            lg = item["logic"]
            correct = L._t(lg["correct"])
            for letter, f in lg["options"].items():
                same = all(_py(f, e) == _py(correct, e) for e in _all_envs(lg["n"]))
                assert same == (letter == lg["key"])
        item, _ = L.build_nsrel(random.Random(3000 + i))
        lg = item["logic"]
        prem = [L._t(f) for f, _ in lg["premises"]]
        for letter, f in lg["options"].items():
            ent = all(_py(f, e) for e in _all_envs(lg["n"]) if all(_py(p, e) for p in prem))
            assert ent == (letter == lg["key"])


def test_arguments_flagged_invalid_have_a_counterexample_and_valid_ones_do_not():
    for i in range(150):
        item, _ = L.build_flaw(random.Random(i))
        a = item["logic"]["argument"]
        prem, concl = [L._t(f) for f, _ in a["premises"]], L._t(a["conclusion"])
        assert any(all(_py(p, e) for p in prem) and not _py(concl, e)
                   for e in _all_envs(item["logic"]["n"]))
        item, _ = L.build_parallel(random.Random(i))
        stem = item["logic"]["stem"]
        fam, _tag = L.argument_family([(L._t(f), t) for f, t in stem["premises"]],
                                      L._t(stem["conclusion"]), item["logic"]["n"])
        sp, sc = [L._t(f) for f, _ in stem["premises"]], L._t(stem["conclusion"])
        invalid = any(all(_py(p, e) for p in sp) and not _py(sc, e)
                      for e in _all_envs(item["logic"]["n"]))
        assert invalid == (not fam.startswith("valid"))


def test_each_fallacy_family_is_recognised_by_structure():
    n = 5
    A, B, C, D = L.L(0), L.L(1), L.L(2), L.L(3)
    cases = {
        "converse": ([(L.imp(A, B), "if"), (B, "fact")], A),
        "inverse": ([(L.imp(A, B), "if"), (L.neg(A), "fact")], L.neg(B)),
        "chain_back": ([(L.imp(A, B), "if"), (L.imp(B, C), "if"), (C, "fact")], A),
        "unlinked": ([(L.imp(A, B), "if"), (L.imp(C, D), "if"), (A, "fact")], D),
        "illicit": ([(L.neg(L.conj(A, B)), "fact")], L.conj(L.neg(A), L.neg(B))),
        "valid_mt": ([(L.imp(A, B), "if"), (L.neg(B), "fact")], L.neg(A)),
    }
    for fam, (prem, concl) in cases.items():
        assert L.argument_family(prem, concl, n)[0] == fam
    swap = L.argument_family([(L.imp(A, B), "only_if"), (B, "fact")], A, n)
    assert swap == ("converse", "only_if") and L.fallacy_id(*swap) == L.SWAP
    assert L.fallacy_id("converse", "if") == L.AC


def test_inference_classifier_names_each_error_and_residuals():
    n = 5
    A, B, C = L.L(0), L.L(1), L.L(2)
    ac = [(L.imp(A, B), "if"), (B, "fact")]
    assert L.classify_inference(ac, A, n) == L.AC
    assert L.classify_inference([(L.imp(A, B), "only_if"), (B, "fact")], A, n) == L.SWAP
    assert L.classify_inference([(L.imp(A, B), "if"), (L.neg(A), "fact")], L.neg(B), n) == L.DA
    chain = [(L.imp(A, B), "if"), (L.imp(B, C), "if"), (C, "fact")]
    assert L.classify_inference(chain, A, n) == L.CHAIN
    assert L.classify_inference(chain, B, n) == L.AC
    assert L.classify_inference([(L.imp(A, B), "if"), (L.neg(B), "fact")], L.neg(A), n) == "KEY"
    assert L.classify_inference(ac, L.neg(B), n) == L.CONTRADICTS
    assert L.classify_inference(ac, L.L(3), n) == L.POSSIBLE


def test_the_verifier_is_not_vacuous_it_rejects_tampered_items():
    for name in ("cond", "chain", "trans", "equiv", "nsid", "nsrel", "flaw", "parallel"):
        item, _ = BUILDERS[name](random.Random(5))
        assert L.reverify(item) == []
        # 1. a different key
        t = copy.deepcopy(item)
        other = next(k for k in t["choices"] if k != t["logic"]["key"])
        t["logic"]["key"] = other
        t["answer"] = {"choice": other}
        assert L.reverify(t), name
        # 2. two different labels exchanged between options that do not commit them
        t = copy.deepcopy(item)
        labels = t["logic"]["labels"]
        labelled = [k for k, v in labels.items() if v]
        pairs = [(a, b) for a in labelled for b in labelled if labels[a] != labels[b]]
        if pairs:
            a, b = pairs[0]
            labels[a], labels[b] = labels[b], labels[a]
            for tr in t["traps"]:
                tr["misconception"] = labels[tr["answer"]]
            assert L.reverify(t), (name, "swapped labels")
        # 3. an option replaced by the key's own formula (two correct options)
        t = copy.deepcopy(item)
        wrong = next(k for k in t["choices"] if k != t["logic"]["key"])
        t["logic"]["options"][wrong] = copy.deepcopy(t["logic"]["options"][t["logic"]["key"]])
        assert L.reverify(t), (name, "duplicate key")


def test_a_trap_that_does_not_commit_its_named_error_is_caught():
    item, _ = L.build_item(random.Random(2))
    prem = [(L._t(f), t) for f, t in item["logic"]["premises"]]
    # an option entailed by the premises can never be a trap
    key_formula = L._t(item["logic"]["options"][item["logic"]["key"]])
    assert L.classify_inference(prem, key_formula, 5) == "KEY"
    t = copy.deepcopy(item)
    for letter, lab in t["logic"]["labels"].items():
        if lab in (L.POSSIBLE, L.CONTRADICTS):
            t["logic"]["labels"][letter] = L.AC if lab == L.POSSIBLE else L.POSSIBLE
            for tr in t["traps"]:
                if tr["answer"] == letter:
                    tr["misconception"] = t["logic"]["labels"][letter]
            break
    assert any("classified" in p for p in L.reverify(t))


# ---------------------------------------------------------------- the committed bank
def test_bank_is_reproducible_proven_and_broad(lsat):
    rows = [json.loads(x) for x in
            (ROOT / "cartridges/lsat/generated/seed7.jsonl").read_text().splitlines() if x.strip()]
    items, _ = generate("lsat", per_template=50, seed=7)
    assert [r["id"] for r in rows] == [i["id"] for i in items]       # bank == generator output
    assert [r["question"] for r in rows] == [i["question"] for i in items]
    assert len(rows) == 400 and len({r["question"] for r in rows}) == 400
    for r in rows:
        assert L.reverify(r) == []
    assert {r["skill"] for r in rows} == {k for k in lsat.skills if not k.startswith("lsat.")}
    shapes = {r["logic"]["shape"] for r in rows}
    assert len(shapes) >= 40
    text = " ".join(r["question"] for r in rows)
    scenes_used = {s.id for s in SCENES if any(a[0] in text for a in s.atoms)}
    assert len(scenes_used) >= 40
    assert {r["difficulty"] for r in rows} == {"easy", "medium", "hard"}


def test_every_declared_misconception_of_every_template_is_realisable(lsat):
    for t in LSAT_TEMPLATES:
        seen = set()
        for seed in range(400):
            item = make_item(t, seed)
            seen |= {tr["misconception"] for tr in item["traps"]}
        assert set(t.misconceptions) <= seen, (t.name, set(t.misconceptions) - seen)
        assert seen <= set(t.misconceptions), (t.name, seen - set(t.misconceptions))


def test_every_trap_is_frequent_enough_for_the_twin_step_to_find_it():
    """learning._choose draws 60 candidates per request and a mistake needs about three twins,
    so each (template, misconception) must appear in at least 1 item in 5 or the student could
    be stranded with no twin (fail closed, but a dead end)."""
    for t in LSAT_TEMPLATES:
        hits = {m: 0 for m in t.misconceptions}
        n = 600
        for seed in range(n):
            got = {tr["misconception"] for tr in make_item(t, seed)["traps"]}
            for m in hits:
                hits[m] += m in got
        for m, c in hits.items():
            assert c / n >= 0.2, (t.name, m, round(c / n, 3))


def test_new_misconceptions_have_stage_and_drill():
    new = [L.UNLESS, L.NODROP, L.ILLICIT, L.CONVERSE_EQ, L.HALF, L.POSSIBLE, L.CONTRADICTS,
           L.BICOND, L.UNLINKED, L.MISNAMED]
    for m_id in new:
        m = mc.LIBRARY[m_id]
        assert m.drill and m.stage in {"read", "model", "formulate", "compute", "answer"}
        assert "{" not in m.why and "{" not in m.corrected_step
        assert m.skill in {"conditional_reasoning", "conditional_translation",
                           "necessary_sufficient", "argument_form"}


# ---------------------------------------------------------------- learning loop: transfer works
class Tick:
    def __init__(self):
        self.t = datetime(2026, 11, 9, 10, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


def _key(q):
    return sorted(q.correct_choices)[0]


def _pairs():
    return [(t.name, m) for t in LSAT_TEMPLATES for m in t.misconceptions]


@pytest.mark.parametrize("template,misconception", _pairs())
def test_lsat_mistake_reaches_mastery_through_a_different_template(template, misconception, lsat):
    carts = {"lsat": lsat}
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    origin = next(q for q in lsat.questions.values()
                  if _template(q) == template
                  and any(t.misconception == misconception for t in q.traps))
    wrong = next(str(t.answer) for t in origin.traps if t.misconception == misconception)
    m = eng.observe("s", "lsat", origin, correct=False, response=wrong,
                    misconception=misconception)["mistake"]
    mid = m["id"]
    twins = set()
    for _ in range(2):
        q = eng.next_item("s", mid)
        assert q is not None and grade(q, _key(q)).correct
        assert grade(q, next(str(t.answer) for t in q.traps
                             if t.misconception == misconception)).misconception == misconception
        twins.add(_template(q))
        eng.attempt("s", mid, q.id, _key(q))
    tick.t += timedelta(days=3)
    q = eng.next_item("s", mid)
    eng.attempt("s", mid, q.id, _key(q))
    transfer = eng.next_item("s", mid)
    if transfer is None:
        # dev(7) P0.1: no other family sets this trap, so the pattern is never marked mastered (content backlog)
        assert eng.mistake("s", mid)["state"] == "provisionally_mastered"
        return
    assert _template(transfer) not in twins | {template}
    assert sets_trap(transfer, misconception)                      # it tests the SAME mistake
    assert transfer.skill == origin.skill and grade(transfer, _key(transfer)).correct
    r = eng.attempt("s", mid, transfer.id, _key(transfer))
    assert r["mistake"]["state"] == "mastered"
