"""Session 2 contract B: the diagnosis overlay names a misconception for a wrong answer no trap explains, from a
code-verified rule in cartridges/<cid>/generated/diagnosis_map.ndjson. Tests use a temporary map, never the real
cartridges tree."""
import json
import os
import time

import pytest

from prepzy_check import diagnosis
from prepzy_check.cartridge import load_cartridge
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning
from prepzy_check.practice import grade
from test_learning_loop import Tick

MC_ITEM = "sat-alg-001"        # key B; traps C (lin.move_term_keeps_sign), D (lin.stopped_early); A untrapped
SPR_ITEM = "sat-alg-002"       # key 7; traps 3 (sys.solved_other_variable), 6 (no misconception)


@pytest.fixture(scope="module")
def sat():
    return load_cartridge("cartridges/sat_math", include_unserved=True)


@pytest.fixture()
def overlay(tmp_path, monkeypatch):
    """Point the overlay at a temporary cartridges root; return a writer for its sat_math map."""
    monkeypatch.setattr(diagnosis, "ROOT", tmp_path)
    diagnosis.clear_cache()
    path = tmp_path / "sat_math" / "diagnosis" / diagnosis.FILENAME
    path.parent.mkdir(parents=True)
    writes = []

    def write(*rows):
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        writes.append(1)
        later = time.time() + 10 * len(writes)                         # a distinct mtime on every write
        os.utime(path, (later, later))
        return path
    yield write
    diagnosis.clear_cache()


def _row(item, answer, mis, rule="wrong rule"):
    return {"item_id": item, "answer": answer, "misconception": mis, "rule": rule,
            "provenance": {"source": "test"}}


def test_no_map_files_means_no_diagnosis(tmp_path, monkeypatch, sat):
    monkeypatch.setattr(diagnosis, "ROOT", tmp_path)
    diagnosis.clear_cache()
    assert diagnosis.lookup(MC_ITEM, "A") is None
    g = grade(sat.questions[MC_ITEM], "A")
    assert not g.correct and g.misconception is None and g.diagnosed_by is None


def test_a_choice_letter_matches_case_insensitively(overlay, sat):
    overlay(_row(MC_ITEM, "A", "exp.added_offset"))
    assert diagnosis.lookup(MC_ITEM, "a") == "exp.added_offset"
    assert diagnosis.lookup(MC_ITEM, ["A"]) == "exp.added_offset"
    assert diagnosis.lookup(MC_ITEM, "B") is None
    assert diagnosis.lookup("another-item", "A") is None
    g = grade(sat.questions[MC_ITEM], "a")
    assert not g.correct
    assert g.misconception == "exp.added_offset" and g.diagnosed_by == "verified_rule"
    from prepzy_check import plain_explanations
    assert g.correct_answer and g.solution == plain_explanations.solution(sat.questions[MC_ITEM])   # D37: what students read


@pytest.mark.parametrize("written, typed", [("0.5", "1/2"), ("1/2", ".5"), ("$40", "40"), ("40", "40%"),
                                            ("-3/4", "-0.75"), ("1,200", "1200")])
def test_numeric_answers_match_by_exact_value(overlay, written, typed):
    overlay(_row(SPR_ITEM, written, "pct.wrong_base"))
    assert diagnosis.lookup(SPR_ITEM, typed) == "pct.wrong_base"
    assert diagnosis.lookup(SPR_ITEM, "0.51") is None


def test_numeric_overlay_through_grade(overlay, sat):
    overlay(_row(SPR_ITEM, "1/2", "pct.wrong_base"))
    g = grade(sat.questions[SPR_ITEM], "0.5")
    assert not g.correct and g.misconception == "pct.wrong_base" and g.diagnosed_by == "verified_rule"
    assert g.drill                                                     # the library's drill comes with it


def test_an_unknown_misconception_is_ignored(overlay, sat):
    overlay(_row(MC_ITEM, "A", "not.in.the.library"), {"item_id": MC_ITEM}, _row(SPR_ITEM, "11", None))
    assert diagnosis.lookup(MC_ITEM, "A") is None
    assert diagnosis.lookup(SPR_ITEM, "11") is None
    g = grade(sat.questions[MC_ITEM], "A")
    assert g.misconception is None and g.diagnosed_by is None


def test_bad_lines_are_skipped_not_fatal(overlay):
    path = overlay(_row(MC_ITEM, "A", "exp.added_offset"))
    path.write_text("not json\n[1, 2]\n" + path.read_text(), encoding="utf-8")
    os.utime(path, (time.time() + 99, time.time() + 99))
    assert diagnosis.lookup(MC_ITEM, "A") == "exp.added_offset"


def test_a_trap_match_still_wins(overlay, sat):
    overlay(_row(MC_ITEM, "C", "exp.added_offset"), _row(SPR_ITEM, "3", "exp.added_offset"))
    g = grade(sat.questions[MC_ITEM], "C")
    assert g.misconception == "lin.move_term_keeps_sign" and g.diagnosed_by is None
    g = grade(sat.questions[SPR_ITEM], "3")
    assert g.misconception == "sys.solved_other_variable" and g.diagnosed_by is None


def test_correct_answers_are_never_diagnosed(overlay, sat):
    overlay(_row(MC_ITEM, "B", "exp.added_offset"), _row(SPR_ITEM, "7", "exp.added_offset"))
    for item, key in ((MC_ITEM, "B"), (SPR_ITEM, "7"), (SPR_ITEM, "14/2")):
        g = grade(sat.questions[item], key)
        assert g.correct and g.misconception is None and g.diagnosed_by is None


def test_typed_numeric_answers_match_trap_values_by_exact_value(sat):
    q = sat.questions[SPR_ITEM]
    for typed in ("3", "3.0", "6/2", "3.00"):
        g = grade(q, typed)
        assert not g.correct and g.misconception == "sys.solved_other_variable", typed


def test_the_cache_follows_the_file(overlay):
    overlay(_row(MC_ITEM, "A", "exp.added_offset"))
    assert diagnosis.lookup(MC_ITEM, "A") == "exp.added_offset"
    overlay(_row(MC_ITEM, "A", "pct.wrong_base"), _row(MC_ITEM, "D", "pct.wrong_base"))
    assert diagnosis.lookup(MC_ITEM, "A") == "pct.wrong_base"


def test_a_verified_rule_diagnosis_is_only_suspected(overlay, sat):
    overlay(_row(MC_ITEM, "A", "exp.added_offset"))
    q = sat.questions[MC_ITEM]
    g = grade(q, "A")
    L = Learning(Store(":memory:"), {"sat_math": sat}, Clock(Tick()))
    m = L.observe("s", "sat_math", q, correct=g.correct, response="A", misconception=g.misconception)["mistake"]
    assert m["misconception"] == "exp.added_offset"
    assert m["evidence"] == "suspected" and m["state"] == "detected"


def test_the_overlay_never_lands_where_the_bank_loader_reads_items():
    """generated/*.jsonl is loaded as bank items, so an overlay there would break every cartridge load."""
    from pathlib import Path

    from prepzy_check import diagnosis_gen
    assert "diagnosis" in Path(diagnosis.__file__).read_text() and not list(
        Path("cartridges").glob("*/generated/diagnosis_map.ndjson"))
    assert '"generated"' not in Path(diagnosis_gen.__file__).read_text()


def test_a_plain_trap_note_is_not_shown_once_its_option_changed(sat):
    """Code review, 1 Dec 2026: an edited option must not keep a stale plain note; nor the key's own option."""
    import dataclasses

    from prepzy_check import plain_explanations as P
    q = sat.questions[MC_ITEM]
    trap_c = next(t for t in q.traps if t.answer == "C")
    note = P._load(P._root()).get(q.id, {}).get("traps", {}).get("C")
    assert note and P.trap_why(q, "C", trap_c.why) == note                # live item: the plain note is shown
    changed = dataclasses.replace(q, choices={**q.choices, "C": "7"}, traps=tuple(t for t in q.traps if t.answer != "C"))
    assert P.trap_why(changed, "C", "orig") == "orig"                     # option edited, its trap gone: original
    assert P.trap_why(q, "B", "orig") == "orig"                           # the key's own option never gets a note
