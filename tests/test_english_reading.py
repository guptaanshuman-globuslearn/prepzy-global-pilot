"""E1: entailment_v2 reading items. The key is entailed by a cited span, every distractor carries a
flaw label a reviewer can check, and no item is answerable by copying a phrase from the passage."""
from __future__ import annotations

import copy
import re
from dataclasses import replace
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.content_audit import ContentAudit, audit_question
from prepzy_check.english_content import validate_reading_item
from prepzy_check.english_reading import FLAWS, shared_run, tokens

ROOT = Path(__file__).resolve().parents[1]
VERBAL = ("sat_rw", "act_english", "gre_verbal", "gmat_verbal")


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _raw(q):
    return {"id": q.id, "exam": q.exam, "answer_format": q.answer_format, "stimulus": copy.deepcopy(q.stimulus),
            "evidence": copy.deepcopy(q.evidence), "answer": copy.deepcopy(q.answer),
            "choices": dict(q.choices), "key_check": q.key_check, "provenance": q.provenance,
            "traps": [{"answer": t.answer, "why": t.why, "misconception": t.misconception} for t in q.traps]}


def _v2(carts, cid=None, focus=None, fmt="multiple_choice_one"):
    for c, cart in carts.items():
        if cid and c != cid:
            continue
        for q in cart.questions.values():
            ev = q.evidence or {}
            if ev.get("contract") == "entailment_v2" and q.answer_format == fmt and (not focus or ev["focus"] == focus):
                return q
    raise AssertionError("no such item")


def test_every_verbal_passage_item_is_v2_and_valid(carts):
    n = 0
    for cid in VERBAL:
        for q in carts[cid].questions.values():
            if q.stimulus and q.stimulus.get("type") == "passage" and q.exam != "TOEFL":
                assert (q.evidence or {}).get("contract") == "entailment_v2", q.id
                validate_reading_item(_raw(q))
                n += 1
    assert n >= 60


def test_every_distractor_has_a_flaw_type_span_and_matching_trap(carts):
    for cid in VERBAL:
        for q in carts[cid].questions.values():
            ev = q.evidence or {}
            if ev.get("contract") != "entailment_v2":
                continue
            wrong = set(q.choices) - set(q.correct_choices)
            assert set(ev["flaws"]) == wrong, q.id
            for letter, flaw in ev["flaws"].items():
                assert flaw["type"] in FLAWS
                trap = next(t for t in q.traps if t.answer == letter)
                assert trap.why == flaw["note"], q.id
                if flaw["span"]:
                    assert flaw["span"] in q.stimulus["passage"], q.id
            for info in ev["keys"].values():
                assert all(s in q.stimulus["passage"] for s in info["spans"]), q.id


def test_no_option_can_be_found_by_copying_from_the_passage(carts):
    for cid in VERBAL:
        for q in carts[cid].questions.values():
            ev = q.evidence or {}
            if ev.get("contract") != "entailment_v2":
                continue
            passage = " ".join(q.stimulus["passage"].casefold().split())
            for letter, text in q.choices.items():
                if ev.get("focus") == "evidence_quantitative" and re.fullmatch(r"[\d.,% ]+", text):
                    continue
                assert " ".join(text.casefold().split()) not in passage, (q.id, letter)
                assert not shared_run(text, q.stimulus["passage"]), (q.id, letter)


def test_lexical_guess_does_not_beat_chance_by_much(carts):
    """Picking the option that overlaps the passage most must not reliably find the key."""
    hits = total = 0
    for cid in VERBAL:
        for q in carts[cid].questions.values():
            ev = q.evidence or {}
            if (ev.get("contract") != "entailment_v2" or q.answer_format != "multiple_choice_one"
                    or ev["focus"] in {"words_in_context", "evidence_quantitative"}):
                continue
            ptoks = set(tokens(q.stimulus["passage"]))
            score = {k: len(set(tokens(v)) & ptoks) / max(1, len(set(tokens(v)))) for k, v in q.choices.items()}
            best = max(score.values())
            top = [k for k, s in score.items() if s == best]
            total += 1
            hits += (next(iter(q.correct_choices)) in top) / len(top)
    assert total >= 50
    chance = sum(1 / len(q.choices) for cid in VERBAL for q in carts[cid].questions.values()
                 if (q.evidence or {}).get("contract") == "entailment_v2" and q.answer_format == "multiple_choice_one"
                 and q.evidence["focus"] not in {"words_in_context", "evidence_quantitative"}) / total
    assert hits / total <= chance + 0.25, (hits / total, chance)


def test_focus_coverage_for_sat_and_gre(carts):
    sat = {q.evidence["focus"] for q in carts["sat_rw"].questions.values() if (q.evidence or {}).get("contract") == "entailment_v2"}
    assert {"central_idea", "inference", "evidence_textual", "evidence_quantitative", "words_in_context",
            "purpose_structure", "cross_text"} <= sat
    gre = {q.evidence["focus"] for q in carts["gre_verbal"].questions.values() if (q.evidence or {}).get("contract") == "entailment_v2"}
    assert {"central_idea", "inference", "purpose_structure", "application"} <= gre


def test_gre_passages_are_separate_from_and_denser_than_sat(carts):
    def passages(cid):
        return {q.stimulus["passage"] for q in carts[cid].questions.values()
                if q.stimulus and q.stimulus.get("type") == "passage"}
    sat, gre = passages("sat_rw"), passages("gre_verbal")
    def grams(texts, n=5):
        out = set()
        for t in texts:
            tk = tokens(t)
            out |= {tuple(tk[i:i + n]) for i in range(len(tk) - n + 1)}
        return out
    assert not grams(sat) & grams(gre), "GRE and SAT must not share passage wording"
    words = lambda ps: sum(len(tokens(p)) for p in ps) / len(ps)          # noqa: E731
    # SAT passages were lengthened in v0.14 (real range 25-150 words), so the old 2x margin became 1.5x.
    assert words(gre) >= 1.5 * words(sat)
    assert min(len(tokens(p)) for p in gre) >= 90
    # GRE passages are argument-driven: each states a view and turns on a contrast or concession.
    turn = re.compile(r"\b(however|yet|but|although|though|rather|instead|whereas)\b", re.I)
    assert all(turn.search(p) for p in gre)


# ---------------------------------------------------------------- negative tests: the validator rejects
def test_validator_rejects_a_key_cited_to_a_span_not_in_the_passage(carts):
    raw = _raw(_v2(carts, "sat_rw", "inference"))
    letter = next(iter(raw["evidence"]["keys"]))
    raw["evidence"]["keys"][letter]["spans"] = ["a sentence that is not in the passage"]
    with pytest.raises(ValueError, match="exact passage spans"):
        validate_reading_item(raw)


def test_validator_rejects_a_distractor_without_a_flaw_label(carts):
    raw = _raw(_v2(carts, "sat_rw", "central_idea"))
    raw["evidence"]["flaws"].pop(next(iter(raw["evidence"]["flaws"])))
    with pytest.raises(ValueError, match="flaw label"):
        validate_reading_item(raw)


def test_validator_rejects_an_unknown_flaw_type(carts):
    raw = _raw(_v2(carts, "gre_verbal", "inference"))
    letter = next(iter(raw["evidence"]["flaws"]))
    raw["evidence"]["flaws"][letter]["type"] = "sounds_wrong"
    with pytest.raises(ValueError, match="flaw type"):
        validate_reading_item(raw)


def test_validator_rejects_a_contradiction_flaw_without_its_span(carts):
    raw = _raw(_v2(carts, "sat_rw", "inference"))
    letter = next(k for k, v in raw["evidence"]["flaws"].items() if v["type"] == "contradicted")
    raw["evidence"]["flaws"][letter]["span"] = None
    with pytest.raises(ValueError, match="must cite the passage span"):
        validate_reading_item(raw)


def test_validator_rejects_an_option_copied_verbatim_from_the_passage(carts):
    raw = _raw(_v2(carts, "sat_rw", "central_idea"))
    letter = next(iter(raw["evidence"]["flaws"]))
    sentence = raw["stimulus"]["passage"].split(". ")[1].rstrip(".")
    raw["choices"][letter] = sentence
    with pytest.raises(ValueError, match="verbatim|copies 5"):
        validate_reading_item(raw)


def test_validator_rejects_an_option_sharing_a_five_word_run(carts):
    raw = _raw(_v2(carts, "gre_verbal", "central_idea"))
    letter = next(iter(raw["evidence"]["flaws"]))
    words = raw["stimulus"]["passage"].split()
    raw["choices"][letter] = "It is true that " + " ".join(words[10:15]) + " in every case."
    with pytest.raises(ValueError, match="copies 5"):
        validate_reading_item(raw)


def test_validator_rejects_a_key_unrelated_to_its_cited_span(carts):
    raw = _raw(_v2(carts, "sat_rw", "central_idea"))
    letter = next(iter(raw["evidence"]["keys"]))
    raw["choices"][letter] = "Quarterly rainfall totals exceeded forecasts across northern provinces."
    with pytest.raises(ValueError, match="too little wording"):
        validate_reading_item(raw)


def test_validator_rejects_a_trap_that_does_not_mirror_its_flaw_note(carts):
    raw = _raw(_v2(carts, "sat_rw", "inference"))
    raw["traps"][0]["why"] = "This option is wrong."
    with pytest.raises(ValueError, match="flaw note"):
        validate_reading_item(raw)


def test_validator_rejects_a_quantitative_item_with_two_true_claims(carts):
    q = _v2(carts, "sat_rw", "evidence_quantitative")
    raw = _raw(q)
    computable = [k for k in raw["evidence"]["claims"] if k not in raw["evidence"]["keys"]]
    key_letter = next(iter(raw["evidence"]["keys"]))
    raw["evidence"]["claims"][computable[0]] = copy.deepcopy(raw["evidence"]["claims"][key_letter])
    with pytest.raises(ValueError, match="two answers are defensible"):
        validate_reading_item(raw)


def test_validator_rejects_a_false_quantitative_key(carts):
    raw = _raw(_v2(carts, "sat_rw", "evidence_quantitative"))
    letter = next(iter(raw["evidence"]["keys"]))
    raw["evidence"]["table"]["rows"] = {k: list(reversed(v)) for k, v in raw["evidence"]["table"]["rows"].items()}
    with pytest.raises(ValueError):
        validate_reading_item(raw)


def test_validator_rejects_cross_text_key_citing_only_one_text(carts):
    raw = _raw(_v2(carts, "sat_rw", "cross_text"))
    letter = next(iter(raw["evidence"]["keys"]))
    first = raw["stimulus"]["passage"].split("\n\n")[0]
    raw["evidence"]["keys"][letter]["spans"] = [raw["evidence"]["keys"][letter]["spans"][0]
                                                if raw["evidence"]["keys"][letter]["spans"][0] in first else
                                                next(s for s in raw["evidence"]["keys"][letter]["spans"] if s in first)]
    with pytest.raises(ValueError, match="both texts"):
        validate_reading_item(raw)


def test_validator_rejects_single_flaw_type_across_distractors(carts):
    raw = _raw(_v2(carts, "sat_rw", "inference"))
    for letter, info in raw["evidence"]["flaws"].items():
        info["type"] = "unsupported"
        info["span"] = None
    with pytest.raises(ValueError):
        validate_reading_item(raw)


def test_blank_item_rejects_an_option_that_is_in_the_passage(carts):
    q = next(q for q in carts["gre_verbal"].questions.values() if (q.evidence or {}).get("contract") == "blanks_v2")
    raw = _raw(q)
    raw["stimulus"]["passage"] += " The word " + raw["stimulus"]["options"]["1"]["A"] + " appears here."
    with pytest.raises(ValueError, match="lookup"):
        validate_reading_item(raw)


def test_audit_reports_a_v1_fact_lookup_passage_item_under_its_own_code(carts):
    cart = carts["sat_rw"]
    q = _v2(carts, "sat_rw", "central_idea")
    v1 = replace(q, evidence={"fact_value": "x", "support_span": "x"})
    audit = ContentAudit()
    audit_question(cart, v1, audit)
    assert "reading_literal_lookup" in {i.code for i in audit.errors}
