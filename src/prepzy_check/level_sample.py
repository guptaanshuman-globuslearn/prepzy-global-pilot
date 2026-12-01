"""Independent level audit, step 1 (brief A8 / Session 4.3 d): draw the sample reviewers will read.

Answers the owner's question "are we sure all questions in the bank are SAT, GRE and GMAT level?" with an outside
reading, not another count by the generator's own proxy. This module only DRAWS the sample:

  * 100 SERVED items per bank (SAT Math, GRE Quant, GMAT Quant): the bank as `load_all` serves it, after the
    retired overlay. Items are already concrete instances (template families are stored as seeded items), so what a
    student would see is what is sampled.
  * stratified by skill and difficulty, proportional to the served bank, every skill represented
  * GRE: quantitative comparison (QC) items are drawn as their own stratum, at least QC_MIN (15) although they are
    only about 2.5% of the served bank, so QC can be judged on its own. This oversamples QC by design; every item
    carries a `weight` (stratum size / items drawn) so a bank-level estimate can be re-weighted
  * origins covered: generated spec families, template families, older imported (AQuA-RAT, CRMQ) and hand items.
    `origin` is recorded in the key only. A repair step guarantees MIN_ORIGIN items of each origin that has enough
    items to bear it (swapped inside the same skill, never dropping a skill)
  * seeded: the same seed over the same served bank gives the same sample and the same blind ids

Writes (the key file must NOT be read by reviewers):
  blind/batch_NN.json   25 items each, what a student sees: id (opaque), exam, stem, answer format, choices,
                        a data table when the item has one. No key, no solution, no skill, difficulty, origin, family.
  sample_key.json       blind id -> item id, skill, difficulty, origin, family, the code key, the solution, weight.
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from prepzy_check import level_audit as la

BANKS: dict[str, str] = {"sat_math": "SAT Math", "gre_quant": "GRE Quant", "gmat_quant": "GMAT Quant"}
PER_BANK = 100
BATCH_SIZE = 25
QC_MIN = 15
MIN_ORIGIN = 5            # items of each origin in a bank's sample ...
MIN_ORIGIN_POP = 10       # ... when the bank serves at least this many items of that origin
SAMPLE_VERSION = "level-sample-2026-11-17.1"
QC = "quantitative_comparison"
ORIGINS = ("spec_family", "template", "imported", "hand")

FORMAT_TEXT = {
    "multiple_choice": "Multiple choice: select one answer. Reply with its letter.",
    "multiple_choice_one": "Multiple choice: select one answer. Reply with its letter.",
    "multiple_choice_multi": "Select one or more answers (no partial credit). Reply with all correct letters, e.g. A, C.",
    QC: "Quantitative comparison: reply A, B, C or D.",
    "numeric_entry": "Numeric entry: reply with a number (integer, decimal or fraction).",
    "student_produced_response": "Student-produced response: no choices; reply with a number (integer, decimal or fraction).",
}


def origin(q) -> str:
    """spec_family (generated from a model-drafted spec family, id family `g_*`), template (hand-coded template
    family, including the data-set builder), imported (licensed dataset item) or hand (older authored seed)."""
    p = q.provenance or {}
    if p.get("dataset"):
        return "imported"
    if "-gen-" in q.id:
        return "spec_family" if la.family(q).startswith("g_") else "template"
    if p.get("source") == "original_template":
        return "template"
    return "hand"


def alloc(sizes: dict, total: int, floor: tuple = ()) -> dict:
    """Largest-remainder proportional allocation of `total` over groups, capped at each group's size; groups in
    `floor` get at least one when they exist."""
    total = min(total, sum(sizes.values()))
    n = sum(sizes.values()) or 1
    raw = {k: total * v / n for k, v in sizes.items()}
    out = {k: min(int(raw[k]), sizes[k]) for k in sizes}
    for k in floor:
        if k in sizes and out[k] == 0:
            out[k] = 1
    order = sorted(sizes, key=lambda k: (-(raw[k] - int(raw[k])), str(k)))
    while sum(out.values()) < total:
        grown = False
        for k in order:
            if sum(out.values()) >= total:
                break
            if out[k] < sizes[k]:
                out[k] += 1
                grown = True
        if not grown:
            break
    while sum(out.values()) > total:                  # a floor pushed us over: take from the largest quota
        k = max((k for k in out if out[k] > 1 and k not in floor), key=lambda k: (out[k] - raw[k], str(k)),
                default=None)
        if k is None:
            break
        out[k] -= 1
    return out


def _by(items, keyf) -> dict:
    d = defaultdict(list)
    for q in items:
        d[keyf(q)].append(q)
    return d


def draw_bank(cid: str, questions: dict, seed: int, per_bank: int = PER_BANK, qc_min: int = QC_MIN,
              min_origin: int = MIN_ORIGIN) -> tuple[list, dict]:
    rng = random.Random(f"{SAMPLE_VERSION}|{seed}|{cid}")
    items = sorted(questions.values(), key=lambda q: q.id)
    qc = [q for q in items if q.answer_format == QC]
    rest = [q for q in items if q.answer_format != QC]
    chosen: list = []
    n_qc = min(len(qc), max(qc_min, round(per_bank * len(qc) / len(items)))) if qc else 0
    if n_qc:
        groups = _by(qc, lambda q: (q.skill, q.difficulty or "unlabelled"))
        quota = alloc({k: len(v) for k, v in groups.items()}, n_qc)
        for k in sorted(groups):
            chosen += rng.sample(groups[k], quota[k])
    covered = {q.skill for q in chosen}
    by_skill = _by(rest, lambda q: q.skill)
    skills = alloc({k: len(v) for k, v in by_skill.items()}, per_bank - len(chosen),
                   floor=tuple(sorted(s for s in by_skill if s not in covered)))
    for s in sorted(by_skill):
        by_diff = _by(by_skill[s], lambda q: q.difficulty or "unlabelled")
        quota = alloc({k: len(v) for k, v in by_diff.items()}, skills.get(s, 0))
        for d in sorted(by_diff):
            chosen += rng.sample(by_diff[d], quota[d])
    swaps = _repair_origins(chosen, rest, rng, min_origin)
    return chosen, {"qc_drawn": sum(q.answer_format == QC for q in chosen), "origin_swaps": swaps,
                    "served": len(items)}


def _repair_origins(chosen: list, rest: list, rng: random.Random, minimum: int) -> int:
    pop = Counter(origin(q) for q in rest)
    swaps = 0
    for o in sorted(pop):
        if pop[o] < MIN_ORIGIN_POP:
            continue
        while sum(origin(q) == o for q in chosen) < minimum:
            have = {q.id for q in chosen}
            cands = [q for q in rest if origin(q) == o and q.id not in have]
            rng.shuffle(cands)
            counts = Counter(origin(q) for q in chosen)
            skill_n = Counter(q.skill for q in chosen)
            done = False
            for c in cands:
                victims = [v for v in chosen if v.answer_format != QC and v.skill == c.skill and origin(v) != o
                           and counts[origin(v)] > minimum and skill_n[v.skill] >= 2]
                if victims:
                    victims.sort(key=lambda v: (v.difficulty != c.difficulty, -counts[origin(v)], v.id))
                    chosen.remove(victims[0])
                    chosen.append(c)
                    swaps += 1
                    done = True
                    break
            if not done:
                break
    return swaps


def blind_id(seed: int, item_id: str) -> str:
    return "Q-" + hashlib.sha256(f"{SAMPLE_VERSION}|{seed}|{item_id}".encode()).hexdigest()[:8]


def _stimulus_view(q) -> dict | None:
    fig = (q.stimulus or {}).get("figure") or {}
    if not fig:
        return None
    out = {"table": fig.get("data_table"), "alt": fig.get("alt"), "caption": fig.get("caption")}
    return {k: v for k, v in out.items() if v}


def blind_view(q, bid: str, exam: str) -> dict[str, Any]:
    """Only what a student sees. The id is opaque; nothing here names the skill, difficulty, family or source."""
    view = {"id": bid, "exam": exam, "answer_format": FORMAT_TEXT.get(q.answer_format, q.answer_format),
            "stem": q.question}
    if q.choices:
        view["choices"] = dict(q.choices)
    stim = _stimulus_view(q)
    if stim:
        view["data"] = stim
    return view


def key_of(q) -> dict[str, Any]:
    if q.correct_choices:
        return {"kind": "choice", "letters": sorted(q.correct_choices), "display": q.display_answer()}
    return {"kind": "value", "value": q.correct_value, "accept": [str(x) for x in q.answer.get("accept", [])],
            "tolerance": q.tolerance, "display": q.display_answer()}


def draw(carts: dict, seed: int, per_bank: int = PER_BANK) -> dict[str, Any]:
    rows: list[dict] = []
    meta: dict[str, Any] = {}
    for cid, exam in BANKS.items():
        chosen, info = draw_bank(cid, carts[cid].questions, seed, per_bank)
        pop = Counter((q.answer_format == QC, q.skill, q.difficulty or "unlabelled")
                      for q in carts[cid].questions.values())
        got = Counter((q.answer_format == QC, q.skill, q.difficulty or "unlabelled") for q in chosen)
        order = random.Random(f"{SAMPLE_VERSION}|{seed}|{cid}|order")
        chosen.sort(key=lambda q: q.id)
        order.shuffle(chosen)
        meta[cid] = {**info, "drawn": len(chosen),
                     "skills_served": len({q.skill for q in carts[cid].questions.values()}),
                     "skills_drawn": len({q.skill for q in chosen})}
        for q in chosen:
            k = (q.answer_format == QC, q.skill, q.difficulty or "unlabelled")
            rows.append({"id": q.id, "blind_id": blind_id(seed, q.id), "bank": cid, "exam": exam,
                         "skill": q.skill, "difficulty": q.difficulty, "origin": origin(q), "family": la.family(q),
                         "answer_format": q.answer_format, "qc": q.answer_format == QC,
                         "weight": round(pop[k] / got[k], 4), "key": key_of(q), "solution": list(q.solution),
                         "_q": q})
    ids = [r["blind_id"] for r in rows]
    assert len(set(ids)) == len(ids), "blind id collision: change the seed"
    n_batches = 0
    for cid in BANKS:                                       # batches never mix banks
        part = [r for r in rows if r["bank"] == cid]
        for i in range(0, len(part), BATCH_SIZE):
            n_batches += 1
            for r in part[i:i + BATCH_SIZE]:
                r["batch"] = f"batch_{n_batches:02d}"
    return {"version": SAMPLE_VERSION, "seed": seed, "per_bank": per_bank, "rows": rows, "meta": meta}


def composition(rows: list[dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for cid in BANKS:
        rs = [r for r in rows if r["bank"] == cid]
        out[cid] = {"items": len(rs), "qc": sum(r["qc"] for r in rs),
                    "by_skill": dict(sorted(Counter(r["skill"] for r in rs).items())),
                    "by_difficulty": dict(sorted(Counter(r["difficulty"] or "unlabelled" for r in rs).items())),
                    "by_origin": dict(sorted(Counter(r["origin"] for r in rs).items())),
                    "by_format": dict(sorted(Counter(r["answer_format"] for r in rs).items())),
                    "skill_difficulty": {s: dict(sorted(Counter(r["difficulty"] or "unlabelled" for r in rs
                                                                if r["skill"] == s).items()))
                                         for s in sorted({r["skill"] for r in rs})}}
    return out


def write(result: dict[str, Any], out_dir: str | Path, force: bool = False) -> Path:
    out = Path(out_dir)
    key_path = out / "sample_key.json"
    if key_path.exists() and not force:
        raise FileExistsError(f"{key_path} exists: the audit sample is frozen once reviewers start. "
                              "Pass --force to redraw (this invalidates any reviews).")
    (out / "blind").mkdir(parents=True, exist_ok=True)
    for old in (out / "blind").glob("batch_*.json"):
        old.unlink()
    rows = result["rows"]
    for b in sorted({r["batch"] for r in rows}):
        items = [blind_view(r["_q"], r["blind_id"], r["exam"]) for r in rows if r["batch"] == b]
        (out / "blind" / f"{b}.json").write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
    keyed = [{k: v for k, v in r.items() if k != "_q"} for r in rows]
    doc = {"WARNING": "Reviewers must not read this file: it holds the keys, solutions, skills, difficulty and origin.",
           "version": result["version"], "seed": result["seed"], "per_bank": result["per_bank"],
           "meta": result["meta"], "composition": composition(rows), "items": keyed}
    key_path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return key_path
