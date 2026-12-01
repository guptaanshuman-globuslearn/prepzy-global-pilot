#!/usr/bin/env python3
"""One script that writes every Session 1 bank report from the live files (no hand-edited counts):
reports/strict_5h_20261119/question_bank_integrity.{json,md} and review_queue.csv.
Tier per item: key_proved | approved_on_record | check_failed | human_review_required (src/prepzy_check/serve_gate.py)."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from prepzy_check import bank_integrity as B  # noqa: E402
from prepzy_check import serve_gate as G  # noqa: E402
from prepzy_check.cartridge import load_cartridge  # noqa: E402

OUT = ROOT / "reports" / "strict_5h_20261119"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    audit = B.run()
    rep: dict = {"rule": "servable = deterministic checks pass AND (key proved by code OR a person's approval on record)", "banks": {}}
    rows = []
    for cid in G.OPEN_BANKS:
        folder = ROOT / "cartridges" / cid
        cart = load_cartridge(folder, include_unserved=True)
        approvals = G.human_approvals(folder)
        items, tiers, eligible_by = {}, Counter(), defaultdict(int)
        by_skill: dict[str, Counter] = defaultdict(Counter)
        for q in cart.questions.values():
            errs = audit["banks"][cid]["items"][q.id]["errors"]
            tier, why = G.classify(q, errs, approvals)
            items[q.id] = {"tier": tier, "reason": why, "skill": q.skill, "format": q.answer_format}
            tiers[tier] += 1
            ok = tier in (G.KEY_PROVED, G.APPROVED)
            by_skill[q.skill][ok] += 1
            if ok:
                eligible_by[f"{q.skill} | {q.answer_format}"] += 1
            else:
                rows.append({"id": q.id, "exam": cid, "skill": q.skill, "stem": " ".join(q.question.split())[:300],
                             "key": json.dumps(q.answer, sort_keys=True), "explanation": " / ".join(q.solution)[:300], "reason": f"{tier}: {why}",
                             "worst_render_defect": ""})
        below = sorted(s for s, c in by_skill.items() if c[True] < G.FLOOR)
        h = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(folder.rglob("*.jsonl")))).hexdigest()
        rep["banks"][cid] = {"source_sha256": h, "scanned": len(cart.questions), "tiers": dict(tiers),
                             "eligible": tiers[G.KEY_PROVED] + tiers[G.APPROVED], "human_approvals_on_record": len(approvals),
                             "skills_below_floor": below, "floor": G.FLOOR, "eligible_by_skill_and_format": dict(sorted(eligible_by.items())),
                             "items": items}
    (OUT / "question_bank_integrity.json").write_text(json.dumps(rep, indent=1, sort_keys=True), encoding="utf-8")
    rows.sort(key=lambda r: (r["exam"], r["skill"], r["id"]))
    with (OUT / "review_queue.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    L = ["# Question bank: serve gate result", "", f"Rule: {rep['rule']}. Model agreement is never proof; a reviewer string naming a tool or model is not a person.", "",
         "| Bank | Scanned | Served (eligible) | key_proved | approved_on_record | check_failed | human_review_required | Skills under the 20-item floor |",
         "|---|---|---|---|---|---|---|---|"]
    for cid, b in rep["banks"].items():
        t = b["tiers"]
        L.append(f"| {cid} | {b['scanned']} | {b['eligible']} | {t.get(G.KEY_PROVED, 0)} | {t.get(G.APPROVED, 0)} | {t.get(G.FAILED, 0)} | "
                 f"{t.get(G.REVIEW, 0)} | {', '.join(b['skills_below_floor']) or 'none'} |")
    L += ["", "No person's approval is on record for any item in these banks, so `approved_on_record` is 0; every served item is served because code proved its key.",
          "`human_review_required` items are kept in the source files and listed in `review_queue.csv` (id, exam, skill, stem, key, explanation, reason).",
          "A skill with fewer than 20 served items shows \"not enough verified questions yet\" and is never backfilled.", "",
          "Limit of the proof: for model-translated items the given equations are the model's translation of the stem; code proves the key against those equations, not that the translation matches the stem. A person reviewing the queue is the remedy for that class, and none has done so.", "Proof used: SAT figure items are recomputed from the figure spec by independent code; other items qualify when every given equation holds at the answer's values (sympy, exact) and the keyed option or value equals one of those values.", ""]
    (OUT / "question_bank_integrity.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[4:8]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
