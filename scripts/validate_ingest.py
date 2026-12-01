#!/usr/bin/env python
"""Validate a JSONL batch of candidate items before it is filed under a cartridge.

    PYTHONPATH=src python scripts/validate_ingest.py BATCH.jsonl --exam sat_rw

Each row is checked exactly as the loader and the content audit would check a served item:
JSON parses, the id is new, the cartridge accepts the row (formats, skills, answer shape, passage
evidence contract) and the content audit (traps, provenance, key-length cue) reports no error and no
warning. The loader skips rows whose review_status is not "approved" without validating them, so this
script ignores review_status and validates every row. Exit status 0 means every row is clean.
Nothing is written."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check.cartridge import CartridgeError, load_cartridge          # noqa: E402
from prepzy_check.content_audit import ContentAudit, audit_question        # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("batch", help="JSONL file of candidate items")
    ap.add_argument("--exam", required=True, help="cartridge id, e.g. sat_rw, gmat_verbal, gre_quant")
    ap.add_argument("--cartridges", default=str(ROOT / "cartridges"))
    a = ap.parse_args(argv)
    cart = load_cartridge(Path(a.cartridges) / a.exam)
    seen: set[str] = set(cart.questions)
    bad = ok = 0
    for n, line in enumerate(Path(a.batch).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"line {n}: invalid JSON: {exc}")
            bad += 1
            continue
        qid = item.get("id", f"<line {n}>")
        if qid in seen:
            print(f"line {n} {qid}: duplicate id (already in the bank or earlier in this batch)")
            bad += 1
            continue
        seen.add(qid)
        item = {k: v for k, v in item.items() if k not in {"review_status", "review_note"}}
        try:
            q = cart.item_to_question(item)
        except (CartridgeError, KeyError, TypeError, ValueError) as exc:
            print(f"line {n} {qid}: rejected: {exc}")
            bad += 1
            continue
        audit = ContentAudit()
        audit_question(cart, q, audit)
        issues = [*audit.errors, *audit.warnings]
        for i in issues:
            print(f"line {n} {qid}: {i.severity.upper()} {i.code}: {i.message}")
        if issues:
            bad += 1
        else:
            ok += 1
    print(f"{a.exam}: {ok} clean, {bad} with problems")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
