"""Verified twin questions: "you made this mistake, now beat it on a fresh question".

After a mistake the student gets a new question that sets the SAME trap (the same
misconception from the mistake library) with new numbers and wording. The key, the traps and
the solution are computed by the template, so the twin is as trustworthy as the original. A
chatbot can write "a similar question" but cannot guarantee its answer key; this can.

Twins are stateless: the id `twin-<template>-<seed>` regenerates the identical item on any
server, so nothing is stored and a twin can be checked like any bank question.
"""

from __future__ import annotations

import hashlib
import copy
import random
import threading
from collections import OrderedDict
import re
from typing import Any

from prepzy_check.cartridge import Cartridge, Question
from prepzy_check.difficulty import prior
from prepzy_check.templates import TEMPLATES, Template

_ID = re.compile(r"^twin-([a-z0-9_]+)-(\d{1,12})$")   # g_* spec families carry underscores


def _templates(cartridge: Cartridge) -> dict[str, Template]:
    return {t.name: t for t in TEMPLATES if t.cartridge == cartridge.id}


_BUILT: OrderedDict = OrderedDict()           # (cartridge, template, seed) -> item; bounded LRU
_BUILT_MAX = 4096
_BUILT_LOCK = threading.Lock()


def make_item(template: Template, seed: int) -> dict[str, Any]:
    """The twin item for (template, seed), deterministic. Built once and copied after that (spec families solve
    their equations with SymPy, and resolve() rebuilds a twin on every hint and answer)."""
    key = (template.cartridge, template.name, seed, id(template.build))
    with _BUILT_LOCK:
        hit = _BUILT.get(key)
        if hit is not None:
            _BUILT.move_to_end(key)
            return copy.deepcopy(hit)
    item = _make_item(template, seed)
    with _BUILT_LOCK:
        _BUILT[key] = copy.deepcopy(item)
        while len(_BUILT) > _BUILT_MAX:
            _BUILT.popitem(last=False)
    return item


def _make_item(template: Template, seed: int) -> dict[str, Any]:
    rng = random.Random(f"twin-{seed}-{template.name}-{template.cartridge}")
    item, _ = template.build(rng)
    from prepzy_check.templates import _dedupe_traps
    _dedupe_traps(item)
    item.update(id=f"twin-{template.name}-{seed}", content_area=template.content_area,
                skill=template.skill, answer_format=template.answer_format,
                template=f"{template.cartridge}:{template.name}",
                # a family's own label wins (Session 2 review: spec families must read "model-generated,
                # code-verified", never "original_template")
                provenance={"source": "original_template", **(item.get("provenance") or {}),
                            "template": template.name, "seed": seed, "twin": True})
    item["difficulty"] = prior(item)
    return item


def resolve(cartridge: Cartridge, question_id: str) -> Question | None:
    """The twin with this id, regenerated, or None if the id is not a valid twin id."""
    m = _ID.match(question_id or "")
    if not m:
        return None
    template = _templates(cartridge).get(m.group(1))
    if template is None:
        return None
    return cartridge.item_to_question(make_item(template, int(m.group(2))))


def twin_for(cartridge: Cartridge, question: Question, *, misconception: str | None = None,
             attempt: int = 0, tries: int = 60, pulled: set[str] | None = None) -> Question | None:
    """A fresh question on the same skill that sets the same trap. Deterministic per
    (question, misconception, attempt), so "give me another" just increments attempt.

    `pulled` (reports.pulled_set) withholds twins: none for a pulled source item (its key is in
    doubt, so "beat this mistake" may rest on a wrong mark), none from a template with a pulled
    output, and never a pulled twin id."""
    from prepzy_check.reports import pulled_templates
    pulled = pulled or set()
    if question.id in pulled:
        return None
    bad_templates = pulled_templates(pulled)
    candidates = [t for t in _templates(cartridge).values() if t.skill == question.skill
                  and t.name not in bad_templates]
    if misconception:
        targeted = [t for t in candidates if misconception in t.misconceptions]
    if not misconception or not targeted:
        # families added only to set one trap (twin coverage, 2 Dec) never join the untargeted pool, so the twin
        # chosen for any other mistake stays what it was
        from prepzy_check.templates_twins import TARGETED_ONLY
        targeted = [t for t in candidates if t.name not in TARGETED_ONLY]
    candidates = targeted
    candidates = [t for t in candidates if not t.name.startswith("g_")] or candidates   # g_*: transfer first
    if not candidates:
        return None
    base = int(hashlib.sha256(f"{question.id}|{misconception}|{attempt}".encode())
               .hexdigest()[:8], 16)
    for k in range(tries):
        template = candidates[(base + k) % len(candidates)]
        seed = (base + 7919 * k) % 10**9
        item = make_item(template, seed)
        if item["question"] == question.question or item["id"] in pulled:
            continue
        if misconception and not any(t.get("misconception") == misconception
                                     for t in item.get("traps", [])):
            continue
        return cartridge.item_to_question(item)
    return None
