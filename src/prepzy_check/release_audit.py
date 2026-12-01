"""One-command release audit for Prepzy Quant.

It combines deterministic content integrity with the labelled benchmark. A green content audit
is necessary but not sufficient for a production accuracy claim; the benchmark's strict gate is
kept separate and is never replaced by synthetic tests.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from prepzy_check.benchmark import production_gate, run, synthetic
from prepzy_check.cartridge import Cartridge
from prepzy_check.content_audit import audit_cartridge


@dataclass(frozen=True)
class ReleaseAudit:
    cartridge_id: str
    content_checked: int
    content_errors: int
    benchmark_cases: int
    production_passed: bool
    production_reasons: tuple[str, ...]
    benchmark: dict[str, Any]

    @property
    def passed(self) -> bool:
        return self.content_errors == 0 and self.production_passed


def audit_cartridge_release(cartridge: Cartridge, *, per_template: int = 60,
                            seed: int = 7) -> ReleaseAudit:
    content = audit_cartridge(cartridge)
    cases = [c for c in synthetic({cartridge.id: cartridge}, per_template, seed)]
    tallies = run({cartridge.id: cartridge}, cases, slices=("bank", "offbank"))
    relevant = [t for key, t in tallies.items() if key[0] == cartridge.id]
    # Production claims require every measured slice to pass. Empty slices are not passable.
    production_reasons: list[str] = []
    production_passed = True
    serialised: dict[str, Any] = {}
    for key, tally in tallies.items():
        ok, reasons = production_gate(tally)
        production_passed &= ok
        serialised["/".join(key)] = {
            "total": tally.total,
            "released": tally.released,
            "rates": {name: {
                "hits": rate.hits, "n": rate.n, "value": rate.value, "upper": rate.upper,
                "lower": rate.lower,
            } for name, rate in tally.rates().items()},
            "production_passed": ok,
            "production_reasons": reasons,
        }
        production_reasons.extend(f"{'/'.join(key)}: {r}" for r in reasons)
    if not relevant:
        production_passed = False
        production_reasons.append("no benchmark slices were produced")
    return ReleaseAudit(
        cartridge_id=cartridge.id,
        content_checked=content.checked,
        content_errors=len(content.errors),
        benchmark_cases=len(cases),
        production_passed=production_passed,
        production_reasons=tuple(production_reasons),
        benchmark=serialised,
    )


# ---------------------------------------------------------------------- model ids behind an alias (Round 4, Models)
def _since_last_release(record_path: str | Path | None = None) -> str:
    """The UTC day of the last release record: its `released_at` field when present, else the record file's
    modification day. No record: the whole ledger ("0000-00-00")."""
    path = Path(record_path or os.environ.get("PREPZY_RELEASE_RECORD", "release_record.json"))
    if not path.exists():
        return "0000-00-00"
    try:
        stamp = json.loads(path.read_text(encoding="utf-8")).get("released_at")
    except (ValueError, OSError):
        stamp = None
    if stamp:
        return str(stamp)[:10]
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")


def model_id_drift(store, since: str) -> dict[str, list[str]]:
    """{"provider/model": [resolved ids]} for every configured model (an undated alias such as gpt-6-luna, or any
    other id) whose responses named more than one model id in the cost ledger (ai_spend, migration 0023) on or
    after the UTC day `since`."""
    seen: dict[str, set[str]] = {}
    for r in store.all("SELECT provider, model, resolved_models FROM ai_spend WHERE day >= ? AND "
                       "resolved_models IS NOT NULL", (since[:10],)):
        ids = {x for x in str(r["resolved_models"] or "").split(",") if x}
        seen.setdefault(f"{r['provider']}/{r['model']}", set()).update(ids)
    return {k: sorted(v) for k, v in sorted(seen.items()) if len(v) > 1}


def check_model_ids(store, *, since: str | None = None,
                    record_path: str | Path | None = None) -> tuple[bool, list[str]]:
    """Release check: fails when the same configured model resolved to more than one model id since the last
    release record, so a silent change behind an alias cannot ship unnoticed (docs/06, "Undated aliases")."""
    since = since or _since_last_release(record_path)
    reasons = [f"{alias} resolved to {len(ids)} model ids since {since}: {', '.join(ids)}; re-run the benchmark "
               "for the new snapshot, then pin it or record the change in a new release record"
               for alias, ids in model_id_drift(store, since).items()]
    return not reasons, reasons


def main(argv: list[str] | None = None) -> int:
    """python -m prepzy_check.release_audit model-ids [--since YYYY-MM-DD] [--record release_record.json]"""
    import argparse

    from prepzy_check.db import Store
    ap = argparse.ArgumentParser(prog="python -m prepzy_check.release_audit")
    ap.add_argument("check", choices=["model-ids"])
    ap.add_argument("--since")
    ap.add_argument("--record")
    a = ap.parse_args(argv)
    ok, reasons = check_model_ids(Store(), since=a.since, record_path=a.record)
    print(json.dumps({"check": a.check, "passed": ok, "reasons": reasons}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
