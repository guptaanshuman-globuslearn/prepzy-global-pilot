"""v0.17 content: ACT Reading paired passages, LSAT parallel reasoning and evaluate.

Counts, the one-answer property, passage evidence, family presence, committed-file reproducibility
and a clean content audit for exactly the new items.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from prepzy_check import act_reading_v17 as ar
from prepzy_check import lsat_v17_lr as lr
from prepzy_check.cartridge import load_all
from prepzy_check.content_audit import ContentAudit, audit_question

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _new(cart, prefix):
    return [q for q in cart.questions.values() if q.id.startswith(prefix)]


# ----------------------------------------------------------------------------- ACT Reading paired passages
def test_three_paired_sets_of_nine_are_in_the_bank(carts):
    qs = _new(carts["act_english"], "act-read-17-")
    assert len(qs) == 27
    sets: dict[str, list] = {}
    for q in qs:
        sets.setdefault(q.set_id, []).append(q)
    assert len(sets) == 3
    for sid, v in sets.items():
        assert sorted(q.set_pos for q in v) == list(range(1, 10)), sid
        assert len({q.stimulus["passage"] for q in v}) == 1, sid


def test_each_set_is_two_passages_of_real_length_with_the_real_mix(carts):
    qs = _new(carts["act_english"], "act-read-17-")
    for sid in {q.set_id for q in qs}:
        v = [q for q in qs if q.set_id == sid]
        a, b = ar.split_pair(v[0].stimulus["passage"])
        assert 350 <= len(a.split()) <= 450 and 350 <= len(b.split()) <= 450, sid
        scope = Counter(q.evidence["paired"]["scope"] for q in v)
        assert scope == {"A": 3, "B": 3, "both": 3}, (sid, scope)


def test_every_reading_key_cites_evidence_in_the_passage_it_names(carts):
    for q in _new(carts["act_english"], "act-read-17-"):
        a, b = ar.split_pair(q.stimulus["passage"])
        scope = q.evidence["paired"]["scope"]
        assert q.evidence["contract"] == "entailment_v2"
        spans = [s for k in q.evidence["keys"].values() for s in k["spans"]]
        assert spans and all(s in q.stimulus["passage"] for s in spans), q.id
        if scope == "A":
            assert all(s in a for s in spans), q.id
            assert "Passage B" not in q.question
        elif scope == "B":
            assert all(s in b for s in spans), q.id
            assert "Passage A" not in q.question
        else:
            assert any(s in a for s in spans) and any(s in b for s in spans), q.id
        assert all(len(k["rationale"].split()) >= 8 for k in q.evidence["keys"].values()), q.id


def test_reading_items_have_one_key_and_named_explained_distractors(carts):
    for q in _new(carts["act_english"], "act-read-17-"):
        assert len(q.choices) == 4 and len(q.correct_choices) == 1, q.id
        wrong = set(q.choices) - set(q.correct_choices)
        assert set(q.evidence["flaws"]) == wrong, q.id
        assert {str(t.answer) for t in q.traps} == wrong, q.id
        assert all(f["type"] and len(f["note"].split()) >= 6 for f in q.evidence["flaws"].values()), q.id
        assert len({f["type"] for f in q.evidence["flaws"].values()}) >= 2, q.id
        assert all(t.misconception for t in q.traps), q.id


def test_paired_check_rejects_a_key_from_the_wrong_passage():
    item = ar.act_reading_v17()[0]                    # a Passage A item
    bad = json.loads(json.dumps(item))
    a, b = ar.split_pair(bad["stimulus"]["passage"])
    k = next(iter(bad["evidence"]["keys"]))
    bad["evidence"]["keys"][k]["spans"] = [b.split(". ")[0]]
    with pytest.raises(ValueError):
        ar.paired_check(bad)


# ----------------------------------------------------------------------------- LSAT parallel reasoning and evaluate
def test_families_and_counts(carts):
    new = _new(carts["lsat"], "lsat-lr-17-")
    kinds = Counter(q.skill for q in new)
    assert kinds["lsat.lr.parallel"] >= 12
    assert kinds["lsat.lr.evaluate"] >= 6
    assert len(new) == 20
    assert {"lsat.lr.parallel", "lsat.lr.evaluate"} <= set(carts["lsat"].skills)
    assert all(len(q.choices) == 5 and len(q.correct_choices) == 1 for q in new)


def test_parallel_key_is_decided_by_form_matching_not_assertion(carts):
    par = [q for q in _new(carts["lsat"], "lsat-lr-17-p")]
    assert len(par) >= 12
    for q in par:
        lr.reverify_parallel({"id": q.id, "evidence": q.evidence, "answer": q.answer})
        f = q.evidence["form"]
        stem = (f["stem"]["premises"], f["stem"]["conclusion"])
        from prepzy_check.logic import _t
        arg = lambda rec: ([_t(p) for p in rec["premises"]], _t(rec["conclusion"]))  # noqa: E731
        matches = [k for k, rec in f["options"].items() if lr.form_signature(arg(rec)) == lr.form_signature(arg(f["stem"]))]
        assert matches == [q.answer["choice"]], q.id
        assert f["stem"]["valid"] is True


def test_parallel_wrong_options_include_invalid_lookalikes_and_other_valid_patterns(carts):
    for q in _new(carts["lsat"], "lsat-lr-17-p"):
        opts = q.evidence["form"]["options"]
        wrong = {k: v for k, v in opts.items() if k != q.answer["choice"]}
        assert any(not v["valid"] for v in wrong.values()), q.id
        assert any(v["valid"] for v in wrong.values()), q.id
        assert len({q.evidence["flaws"][k]["type"] for k in wrong}) >= 2, q.id


def test_form_engine_distinguishes_patterns_that_look_alike():
    from prepzy_check.logic import L, conj, disj, imp, neg
    a, b = L(0), L(1)
    mt = ([imp(a, b), neg(b)], neg(a))
    mp = ([imp(a, b), a], b)
    inverse = ([imp(a, b), neg(a)], neg(b))
    mt_renamed = ([imp(L(5), L(7)), neg(L(7))], neg(L(5)))
    assert lr.form_signature(mt) == lr.form_signature(mt_renamed)
    assert lr.form_signature(mt) != lr.form_signature(mp)
    assert lr.is_valid(mt) and lr.is_valid(mp) and not lr.is_valid(inverse)
    # the same argument in different words is caught by the lenient test
    not_both = ([neg(conj(a, b)), a], neg(b))
    cond_form = ([imp(b, neg(a)), b], neg(a))                  # if B then not A; B; so not A
    assert lr.logically_parallel(not_both, cond_form)
    assert not lr.logically_parallel(not_both, ([disj(a, b), neg(a)], b))


def test_prose_must_state_its_formula():
    atoms = [(("the pump is on",), ("the pump is off",)), (("the tank fills",), ("the tank stays empty",))]
    ok = lr.text_matches_formula("If the pump is on, the tank fills.", lr.imp(lr.L(0), lr.L(1)), atoms)
    bad = lr.text_matches_formula("If the pump is off, the tank fills.", lr.imp(lr.L(0), lr.L(1)), atoms)
    assert ok and not bad


def test_evaluate_items_have_a_two_sided_key_and_idle_distractors(carts):
    ev = _new(carts["lsat"], "lsat-lr-17-e")
    assert len(ev) >= 6
    for q in ev:
        e = q.evidence["evaluate"]
        assert {e["key"]["if_yes"], e["key"]["if_no"]} == {"strengthens", "weakens"}, q.id
        assert set(e["distractors"]) == set(q.choices) - set(q.correct_choices), q.id
        for d in e["distractors"].values():
            assert {d["if_yes"], d["if_no"]} != {"strengthens", "weakens"}
            assert "neutral" in (d["if_yes"], d["if_no"])
        arg = q.evidence["argument"]
        stim = q.stimulus["passage"]
        assert all(p in stim for p in arg["premises"]) and arg["conclusion"] in stim
        assert q.question.startswith("Which one of the following would be most useful to know")
        assert all(t.startswith("Whether ") for t in q.choices.values())


def test_every_lr_item_cites_evidence_and_names_every_distractor(carts):
    for q in _new(carts["lsat"], "lsat-lr-17-"):
        spans = [s for k in q.evidence["keys"].values() for s in k["spans"]]
        assert spans and all(s in q.stimulus["passage"] for s in spans), q.id
        assert set(q.evidence["flaws"]) == set(q.choices) - set(q.correct_choices), q.id
        assert all(len(f["note"].split()) >= 6 for f in q.evidence["flaws"].values()), q.id
        assert len({f["note"] for f in q.evidence["flaws"].values()}) == 4, q.id


def test_option_texts_are_unique_and_keys_are_not_always_the_longest(carts):
    new = _new(carts["lsat"], "lsat-lr-17-")
    longest = 0
    for q in new:
        assert len({t.casefold() for t in q.choices.values()}) == 5, q.id
        lens = {a: len(t) for a, t in q.choices.items()}
        k = q.answer["choice"]
        longest += lens[k] == max(lens.values())
    assert longest / len(new) < 0.75


# ----------------------------------------------------------------------------- audit and reproducibility
def test_content_audit_is_clean_for_the_new_items(carts):
    for cid, prefix in (("act_english", "act-read-17-"), ("lsat", "lsat-lr-17-")):
        audit = ContentAudit()
        for q in _new(carts[cid], prefix):
            audit_question(carts[cid], q, audit)
        assert audit.checked >= 20
        assert not audit.errors and not audit.warnings, [(i.question_id, i.code) for i in audit.errors + audit.warnings]


def test_ids_are_new_and_committed_files_match_the_builders(carts):
    from prepzy_check import content_v15
    on_disk = {json.loads(x)["id"]: json.loads(x) for x in
               (ROOT / "cartridges/lsat/generated/v15.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    built = {r["id"]: r for r in content_v15.build()["lsat"] if r["id"].startswith("lsat-lr-17-")}
    assert len(built) == 20
    for qid, row in built.items():
        assert on_disk[qid] == json.loads(json.dumps(row)), qid
    from prepzy_check import english_coverage
    files: dict[str, str] = {}
    english_coverage.build_coverage(files)
    act_text = files["cartridges/act_english/generated/coverage2026.jsonl"]
    assert act_text == (ROOT / "cartridges/act_english/generated/coverage2026.jsonl").read_text(encoding="utf-8")
    ids = [r["id"] for r in ar.act_reading_v17()]
    assert len(ids) == len(set(ids)) == 27
    assert all(f'"id": "{i}"' in act_text for i in ids)
