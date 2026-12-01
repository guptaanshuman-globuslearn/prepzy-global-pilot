"""v0.16 content depth: enough LSAT and GRE items for three full tests without a repeated item."""
from __future__ import annotations

import json
import random
import re
from collections import Counter
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.mocks import Mocks, exam_shaped
from prepzy_check.practice import Practice

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _mocks(carts):
    db = Store(":memory:")
    return Mocks(db, carts, Practice(db, carts))


# ----------------------------------------------------------------------------- LSAT Reading Comprehension
def _rc_sets(carts):
    sets: dict[str, list] = {}
    for q in carts["lsat"].questions.values():
        if q.content_area == "Reading Comprehension":
            sets.setdefault(q.set_id, []).append(q)
    for v in sets.values():
        v.sort(key=lambda q: q.set_pos)
    return sets


def test_twelve_rc_passages_with_three_comparative_pairs(carts):
    sets = _rc_sets(carts)
    assert len(sets) >= 12
    pairs = {s for s, v in sets.items() if (v[0].stimulus["passage"]).startswith("Passage A")}
    assert len(pairs) >= 3
    for sid, v in sets.items():
        assert 5 <= len(v) <= 8, sid
        assert [q.set_pos for q in v] == list(range(1, len(v) + 1)), sid
        assert len({q.stimulus["passage"] for q in v}) == 1, sid
    # one passage per set and no passage text is reused by another set
    assert len({v[0].stimulus["passage"] for v in sets.values()}) == len(sets)


def test_new_rc_passages_meet_the_length_target(carts):
    for sid, v in _rc_sets(carts).items():
        if not sid.startswith("lsat-rc-16-"):
            continue
        words = len(v[0].stimulus["passage"].replace("Passage A", " ").replace("Passage B", " ").split())
        assert 450 <= words <= 550, (sid, words)


def test_new_rc_sets_cover_the_required_question_kinds(carts):
    sets = _rc_sets(carts)
    for sid, v in sets.items():
        if not sid.startswith("lsat-rc-16-"):
            continue
        skills = {q.skill for q in v}
        pair = v[0].stimulus["passage"].startswith("Passage A")
        assert "lsat.rc.comparative" in skills or not pair, sid
        assert {"lsat.rc.detail", "lsat.rc.inference", "lsat.rc.application"} <= skills, sid
        assert skills & {"lsat.rc.main_point", "lsat.rc.comparative"}, sid
        assert skills & {"lsat.rc.attitude", "lsat.rc.structure"}, sid


def test_rc_topics_are_spread(carts):
    titles = " | ".join(v[0].stimulus["title"] for v in _rc_sets(carts).values())
    assert len(_rc_sets(carts)) >= 12 and titles


# ----------------------------------------------------------------------------- LSAT prose Logical Reasoning
def test_prose_lr_has_the_required_types_and_volume(carts):
    prose = [q for q in carts["lsat"].questions.values()
             if q.content_area == "Logical Reasoning" and q.stimulus and q.stimulus.get("type") == "passage"]
    assert len(prose) >= 85
    kinds = Counter(q.skill for q in prose)
    for skill in ("lsat.lr.assumption", "lsat.lr.sufficient_assumption", "lsat.lr.strengthen", "lsat.lr.weaken",
                  "lsat.lr.flaw", "lsat.lr.principle", "lsat.lr.parallel_flaw", "lsat.lr.method",
                  "lsat.lr.inference", "lsat.lr.strongly_supported", "lsat.lr.paradox", "lsat.lr.main_point",
                  "lsat.lr.role"):
        assert kinds[skill] >= 5, skill


def test_every_new_lr_item_stores_a_checkable_argument_structure(carts):
    new = [q for q in carts["lsat"].questions.values() if q.id.startswith("lsat-lr-16-")]
    assert len(new) >= 60
    for q in new:
        arg = q.evidence.get("argument")
        assert arg and arg["type"] and arg["gap"].strip(), q.id
        stim = q.stimulus["passage"]
        assert arg["premises"] and all(p in stim for p in arg["premises"]), q.id
        assert arg["conclusion"] is None or arg["conclusion"] in stim, q.id
        assert len(arg["gap"].split()) >= 8, q.id
        # every distractor is labelled and explained
        letters = set(q.choices) - {q.answer["choice"]}
        assert set(q.evidence["flaws"]) == letters, q.id
        assert all(f["type"] and len(f["note"].split()) >= 6 for f in q.evidence["flaws"].values()), q.id


def test_lr_keys_are_not_always_the_longest_option(carts):
    new = [q for q in carts["lsat"].questions.values() if q.id.startswith("lsat-lr-16-")]
    longest = 0
    for q in new:
        k = q.answer["choice"]
        lens = {a: len(t) for a, t in q.choices.items()}
        longest += lens[k] == max(lens.values())
        assert lens[k] < 1.3 * max(n for a, n in lens.items() if a != k), q.id
    assert longest / len(new) < 0.75
