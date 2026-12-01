"""E2: every English item carries named, item-specific traps, and the audit enforces it."""
from __future__ import annotations

import copy
from dataclasses import replace
from pathlib import Path

import pytest

from prepzy_check import misconceptions
from prepzy_check.cartridge import Trap, load_all
from prepzy_check.content_audit import (ENGLISH_CARTRIDGES, ContentAudit, audit_cartridge, audit_question)
from prepzy_check.practice import grade

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _codes(cart, q):
    a = ContentAudit()
    audit_question(cart, q, a)
    return {i.code for i in [*a.errors, *a.warnings]}


def test_no_english_item_is_without_traps_and_audit_is_clean(carts):
    total = 0
    for cid in sorted(ENGLISH_CARTRIDGES):
        result = audit_cartridge(carts[cid])
        total += result.checked
        assert result.errors == [], (cid, result.errors[:3])
        assert result.warnings == [], (cid, result.warnings[:3])
        assert all(q.traps for q in carts[cid].questions.values()), cid
    assert total >= 217


def test_audit_reports_an_english_item_without_traps_with_its_own_code(carts):
    cart = carts["sat_rw"]
    q = replace(cart.questions["sat-rw-grammar-001"], traps=())
    assert "english_item_without_traps" in _codes(cart, q)


def test_audit_reports_generic_unknown_and_missing_diagnoses(carts):
    cart = carts["sat_rw"]
    base = cart.questions["sat-rw-grammar-001"]
    generic = misconceptions.get(base.traps[0].misconception).why
    q = replace(base, traps=(replace(base.traps[0], why=generic), *base.traps[1:]))
    assert "english_trap_generic_explanation" in _codes(cart, q)
    q = replace(base, traps=(replace(base.traps[0], misconception="eng.not.a.real.id"), *base.traps[1:]))
    assert "english_trap_unknown_misconception" in _codes(cart, q)
    q = replace(base, traps=(replace(base.traps[0], misconception=None), *base.traps[1:]))
    assert "english_trap_unmapped" in _codes(cart, q)
    q = replace(base, traps=base.traps[:1])          # two distractors left without a diagnosis
    assert "english_distractor_without_trap" in _codes(cart, q)
    q = replace(base, traps=(replace(base.traps[0], why="This explanation is unrelated."), *base.traps[1:]))
    assert "english_trap_not_specific" in _codes(cart, q)


def test_audit_reports_boilerplate_shared_between_items(carts):
    cart = carts["sat_rw"]
    a, b = cart.questions["sat-rw-grammar-001"], cart.questions["sat-rw-grammar-002"]
    b2 = replace(b, traps=(replace(b.traps[0], why=a.traps[0].why), *b.traps[1:]))
    small = replace(cart, questions={a.id: a, b2.id: b2})
    assert any(i.code == "english_shared_trap_explanation" for i in audit_cartridge(small).errors)


def test_every_trap_names_a_library_misconception_with_a_drill_and_unique_text(carts):
    seen: dict[str, str] = {}
    for cid in sorted(ENGLISH_CARTRIDGES):
        for q in carts[cid].questions.values():
            for t in q.traps:
                m = misconceptions.get(t.misconception)
                assert m is not None and m.drill, (q.id, t.misconception)
                assert t.why.strip() and t.corrected_step.strip(), q.id
                assert t.why != m.why, (q.id, "generic explanation")
                assert seen.setdefault(t.why, q.id) == q.id, (q.id, "shares text with", seen[t.why])


def test_every_choice_distractor_is_trapped_and_choosing_it_is_diagnosed(carts):
    checked = 0
    for cid in sorted(ENGLISH_CARTRIDGES):
        for q in carts[cid].questions.values():
            if q.answer_format not in {"multiple_choice_one", "multiple_choice_multi"}:
                continue
            wrong = set(q.choices) - set(q.correct_choices)
            assert wrong <= {str(t.answer).upper() for t in q.traps}, q.id
            for t in q.traps:
                response = [t.answer] if q.answer_format == "multiple_choice_one" else [t.answer, sorted(q.correct_choices)[0]]
                result = grade(q, response)
                assert not result.correct, (q.id, t.answer)
                assert result.misconception == t.misconception and result.why == t.why, (q.id, t.answer)
                checked += 1
    assert checked >= 250


def test_typed_format_traps_are_recognised_by_the_grader(carts):
    typed = {"word_completion", "word_order", "text_entry", "text_completion", "matching",
             "multi_blank_choice", "passage_select"}
    checked = 0
    for cid in sorted(ENGLISH_CARTRIDGES):
        for q in carts[cid].questions.values():
            if q.answer_format not in typed:
                continue
            assert q.traps, q.id
            for t in q.traps:
                result = grade(q, str(t.answer))
                assert not result.correct, (q.id, t.answer)
                assert result.misconception == t.misconception, (q.id, t.answer)
                checked += 1
    assert checked >= 100


def test_rewritten_items_have_a_single_defensible_key(carts):
    # authoring rule: the keyed text is never also offered twice, and a trap is never the key
    for cid in sorted(ENGLISH_CARTRIDGES):
        for q in carts[cid].questions.values():
            texts = [v.strip().casefold() for v in q.choices.values()]
            assert len(texts) == len(set(texts)), q.id
            assert not ({str(t.answer).upper() for t in q.traps} & set(q.correct_choices)), q.id
