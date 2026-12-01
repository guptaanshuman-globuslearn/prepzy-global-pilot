"""Single entry point that regenerates every committed English content file.

``build_english_files()`` is pure (no reads of committed outputs, no writes): it returns
``{repo-relative path: exact file text}``. ``scripts/build_english_banks.py`` writes it to disk and
``tests/test_english_reproducible.py`` proves the committed files equal it. Edit content in the
builders, never in the generated files.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from prepzy_check import english_content as ec
from prepzy_check import english_coverage


def _jsonl(rows: list[dict[str, Any]]) -> str:
    return "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows)


_SRC = Path(__file__).resolve().parents[2] / "content" / "english_src"


def _blueprint(files: dict[str, str]) -> str:
    """content/english_blueprint.json = hand-written ledger text + counts measured from the banks."""
    blueprint = json.loads((_SRC / "blueprint_base.json").read_text(encoding="utf-8"))
    rows: dict[str, list[dict[str, Any]]] = {}
    for rel, text in files.items():
        parts = rel.split("/")
        if rel.endswith(".jsonl") and parts[0] == "cartridges":
            rows.setdefault(parts[1], []).extend(json.loads(x) for x in text.splitlines() if x.strip())
    for entry in blueprint["exams"]:
        banked = rows.get(entry["cartridge_id"], [])
        entry["item_count"] = len(banked)
        entry["banked_task_type_counts"] = dict(sorted(Counter(r["task_type"] for r in banked).items()))
    return json.dumps(blueprint, indent=2, ensure_ascii=False) + "\n"


def build_english_files(seed: int = 2026) -> dict[str, str]:
    files: dict[str, str] = {}
    for cid, rows in ec.build_seed_banks(seed).items():
        files[f"cartridges/{cid}/generated/seed2026.jsonl"] = _jsonl(rows)
    english_coverage.build_coverage(files)
    from prepzy_check import ielts_tests
    files.update(ielts_tests.build_ielts_files())
    from prepzy_check import toefl_ms_bank
    files["cartridges/toefl_english/generated/multistage2026.jsonl"] = _jsonl(toefl_ms_bank.build_toefl_ms())
    manifest_key = next(k for k in files if k.endswith("cartridges/toefl_english/cartridge.json"))
    files[manifest_key] = toefl_ms_bank.extend_manifest(files[manifest_key])
    files["content/english_blueprint.json"] = _blueprint(files)
    return dict(sorted(files.items()))
