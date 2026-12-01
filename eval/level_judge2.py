"""Second judge for the independent level audit (Task 3): a dated OpenAI model solves each blind item and judges its
level against docs/content/BLUEPRINTS.md, in the review schema `level-compare --judge2` reads.

    set -a; . ~/.secrets/prepzy.env; set +a
    PYTHONPATH=src python eval/level_judge2.py --model gpt-5.4-mini-2026-03-17 --out judge2_mini --cap-usd 5

It sees only the blind batches (no key, no skill, no origin). Every call is logged to reports/generation/spend.jsonl.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from prepzy_check.family_gen import REPORTS, ROOT, Client, Spend

IND = ROOT / "reports" / "level_audit" / "independent"
VERSION = "level-judge2-2026-11-17.1"
SYSTEM = """You are an independent exam-level reviewer for SAT Math, GRE Quant and GMAT Quant practice items.
Solve the item yourself first, then judge it against the level standard below. Reply with one JSON object:
{"my_answer": "...", "level": "below|at|above", "ambiguity": true|false, "grammar_ok": true|false, "note": "one line"}
my_answer: the option letter (multi-answer: "A, C"), or the number/fraction for numeric entry.
level: "below" = easier or shorter than the real exam for that section (trivially one step, drill-like, off-syllabus);
"at" = within the real exam's range; "above" = harder than the real exam.
ambiguity: true if more than one answer is defensible or the question is under-specified. grammar_ok: false if the stem
or choices have grammar, typo or formatting defects. Be strict like a test-prep editor. Do not guess an intended key.

LEVEL STANDARD
""" + (ROOT / "docs" / "content" / "BLUEPRINTS.md").read_text(encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cap-usd", type=Decimal, required=True)
    ap.add_argument("--batches", default="all")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args(argv)
    spend = Spend(a.cap_usd, REPORTS / "spend.jsonl")
    client = Client(a.model, spend, REPORTS / "cache")
    files = sorted((IND / "blind").glob("batch_*.json"))
    if a.batches != "all":
        want = {f"batch_{int(x):02d}.json" for x in a.batches.split(",")}
        files = [f for f in files if f.name in want]
    out = IND / "reviews" / a.out
    out.mkdir(parents=True, exist_ok=True)
    failed = 0

    def judge(item: dict) -> dict:
        nonlocal failed
        user = json.dumps({k: v for k, v in item.items() if k != "id"}, ensure_ascii=False)
        payload, meta = client.ask("level-judge2", SYSTEM, user, VERSION)
        if not isinstance(payload, dict) or payload.get("level") not in ("below", "at", "above"):
            failed += 1
            return {"id": item["id"], "my_answer": "", "key_right": None, "level": "at", "ambiguity": True,
                    "grammar_ok": True, "note": "judge failed: " + str(meta.get("error", "bad reply"))}
        return {"id": item["id"], "my_answer": str(payload.get("my_answer", "")), "key_right": None,
                "level": payload["level"], "ambiguity": bool(payload.get("ambiguity")),
                "grammar_ok": bool(payload.get("grammar_ok", True)), "note": str(payload.get("note", ""))[:300]}

    for f in files:
        items = json.loads(f.read_text(encoding="utf-8"))
        with ThreadPoolExecutor(a.workers) as ex:
            recs = list(ex.map(judge, items))
        (out / f.name).write_text(json.dumps(recs, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"model": a.model, "snapshot": client.snapshot, "failed": failed,
                      "spend_usd": str(spend.spent.quantize(Decimal("0.0001")))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
