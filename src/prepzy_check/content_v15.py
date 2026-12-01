"""Build the v0.15 content: every exam's missing sections, reproducibly.

    python -m prepzy_check.tools build-v15            # rewrite the v15 files and manifests

Writes `generated/v15.jsonl` in each touched cartridge and updates the manifests it extends:

  gmat_di       Table Analysis, Graphics Interpretation, Two-Part Analysis, Multi-Source
                Reasoning (data_insights.py): Data Insights is no longer Data Sufficiency only
  gre_quant     data-interpretation sets: one chart, three questions (data_insights.py)
  act_science   new cartridge: the optional ACT Science section (act_science.py)
  (act_english  ACT English and Reading v15 items are built by the English builder,
                english_coverage.py, so the English reproducibility contract still holds)
  lsat          Reading Comprehension (four passages, one comparative pair) and prose Logical
                Reasoning (assumption, strengthen, weaken, flaw, main conclusion) (lsat_v15.py)

The build is deterministic (fixed seeds, no clock), so tests/test_v15_content.py rebuilds in
memory and compares with the committed files.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

GMAT_DI_SKILLS = {
    "di_table_analysis": {"name": "Table Analysis", "content_area": "Table Analysis"},
    "di_graphics": {"name": "Graphics Interpretation", "content_area": "Graphics Interpretation"},
    "di_two_part": {"name": "Two-Part Analysis", "content_area": "Two-Part Analysis"},
    "di_msr": {"name": "Multi-Source Reasoning", "content_area": "Multi-Source Reasoning"},
}


def build() -> dict[str, list[dict[str, Any]]]:
    """Every v15 item, by cartridge (no files touched)."""
    from prepzy_check import act_science
    from prepzy_check.data_insights import generate_gmat_di, generate_gre_di, generate_gre_di_v16
    from prepzy_check.lsat_v15 import lsat_prose_lr, lsat_rc
    return {
        "gmat_di": unique_stems(generate_gmat_di(seed=15, per_type=30)),
        "gre_quant": unique_stems(generate_gre_di(seed=15, sets=30) + generate_gre_di_v16(seed=16, sets=12)),
        "act_science": unique_stems(act_science.generate(seed=15, rounds=4)),
        "lsat": unique_stems(lsat_rc() + lsat_prose_lr()),
    }


def unique_stems(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Make repeated stems unique ("For each statement, select Yes...") by naming the stimulus,
    then numbering: the exact-text lookup that finds a typed question needs unique stems."""
    counts: dict[str, int] = {}
    for it in items:
        counts[it["question"]] = counts.get(it["question"], 0) + 1
    seen: dict[str, int] = {}
    for it in items:                       # every trap also says what the right step was
        for t in it.get("traps") or []:
            if not str(t.get("corrected_step", "")).strip() and it.get("solution"):
                t["corrected_step"] = " ".join(it["solution"])[:400]
    for it in items:
        q = it["question"]
        if counts[q] > 1:
            title = (it.get("stimulus") or {}).get("title") or "data set"
            seen[q] = seen.get(q, 0) + 1
            it["question"] = f"{q} ({title}, set {seen[q]})"
    return items


def manifests(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    """The manifests as v0.15 extends them (read from disk, extended idempotently)."""
    from prepzy_check import act_science
    from prepzy_check.lsat_v15 import LR_SKILLS, RC, RC_SKILLS
    out: dict[str, dict[str, Any]] = {}
    di = json.loads((root / "cartridges/gmat_di/cartridge.json").read_text(encoding="utf-8"))
    di["name"] = "GMAT Data Insights"
    di["version"] = "2026.11-v15"
    di["source_note"] = ("Original Data Insights items in all five question types. Data Sufficiency keys by "
                         "prepzy_check.ds; Table Analysis, Graphics Interpretation, Two-Part Analysis and "
                         "Multi-Source Reasoning keys computed from the displayed data by "
                         "prepzy_check.data_insights. Not official GMAC items.")
    for area in ("Table Analysis", "Graphics Interpretation", "Two-Part Analysis", "Multi-Source Reasoning"):
        if area not in di["content_areas"]:
            di["content_areas"].append(area)
    for fmt in ("multi_blank_choice", "multiple_choice_one"):
        if fmt not in di["answer_formats"]:
            di["answer_formats"].append(fmt)
    di["skills"].update(GMAT_DI_SKILLS)
    out["gmat_di"] = di
    gre = json.loads((root / "cartridges/gre_quant/cartridge.json").read_text(encoding="utf-8"))
    gre["skills"]["data_interpretation"] = {"name": "Data interpretation sets", "content_area": "Data Analysis"}
    out["gre_quant"] = gre
    out["act_science"] = act_science.manifest()
    ls = json.loads((root / "cartridges/lsat/cartridge.json").read_text(encoding="utf-8"))
    ls["name"] = "LSAT Logical Reasoning and Reading Comprehension"
    ls["version"] = "2026.11-v15"
    ls["source_note"] = ("Original LSAT items. Formal-logic Logical Reasoning items are proven by truth table "
                         "(prepzy_check.logic). Prose Logical Reasoning and Reading Comprehension items are "
                         "hand-written and pass the entailment_v2 evidence contract (prepzy_check.lsat_v15). "
                         "Not LSAC items.")
    if RC not in ls["content_areas"]:
        ls["content_areas"].append(RC)
    for sk, name in LR_SKILLS.items():
        ls["skills"][sk] = {"name": name, "content_area": "Logical Reasoning"}
    for sk, name in RC_SKILLS.items():
        ls["skills"][sk] = {"name": name, "content_area": RC}
    out["lsat"] = ls
    return out


def write(root: Path = ROOT) -> dict[str, int]:
    from prepzy_check.cartridge import load_cartridge
    items = build()
    mans = manifests(root)
    counts = {}
    for cid, man in mans.items():
        folder = root / "cartridges" / cid
        (folder / "generated").mkdir(parents=True, exist_ok=True)
        (folder / "cartridge.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n",
                                               encoding="utf-8")
    for cid, rows in items.items():
        folder = root / "cartridges" / cid
        (folder / "generated").mkdir(parents=True, exist_ok=True)
        path = folder / "generated" / "v15.jsonl"
        path.write_text("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
                        encoding="utf-8")
        load_cartridge(folder, include_unserved=True)  # validate everything that was written
        counts[cid] = len(rows)
    return counts
