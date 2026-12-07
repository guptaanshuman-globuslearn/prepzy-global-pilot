"""Build the v0.15 content: every exam's missing sections, reproducibly.

    python -m prepzy_check.tools build-v15            # rewrite the v15 files and manifests

Writes `generated/v15.jsonl` in the GRE Quant cartridge and updates its manifest:

  gre_quant     data-interpretation sets: one chart, three questions (data_insights.py)

(The v0.15 builds for GMAT Data Insights, ACT Science and the LSAT were removed with those sections.)

The build is deterministic (fixed seeds, no clock), so tests/test_v15_content.py rebuilds in
memory and compares with the committed files.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

def build() -> dict[str, list[dict[str, Any]]]:
    """Every v15 item, by cartridge (no files touched)."""
    from prepzy_check.data_insights import generate_gre_di, generate_gre_di_v16
    return {
        "gre_quant": unique_stems(generate_gre_di(seed=15, sets=30) + generate_gre_di_v16(seed=16, sets=12)),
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
    out: dict[str, dict[str, Any]] = {}
    gre = json.loads((root / "cartridges/gre_quant/cartridge.json").read_text(encoding="utf-8"))
    gre["skills"]["data_interpretation"] = {"name": "Data interpretation sets", "content_area": "Data Analysis"}
    out["gre_quant"] = gre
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
