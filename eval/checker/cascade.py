"""Cost and coverage of the Checker v2 cascade against the two fixed pairs, on the same rows (R7 check, 18 Nov 2026).

    PYTHONPATH=src python eval/checker/cascade.py --out reports/checker_eval/v2_16_cascade [--cache-only]

Three checkers run on every row with the same code and the same dated models:
  cheap    gpt-5.4-2026-03-05 + gpt-5.4-mini-2026-03-17 as the two formalisers (80.0% typed in docs/59 4j)
  strong   gpt-5.4-2026-03-05 + gpt-5.5-2026-04-23 (89.4%)
  cascade  cheap first; the strong second formaliser only when the cheap pass abstains (`checker_v2.check_cascade`)
The line parser is gpt-5.4-mini-2026-03-17 throughout. Cost per check is the sum of the cost of the DISTINCT model calls
the check made (each reply's metered cost is stored with it in the reply cache, taken from the ledgers when it was first
paid); a repeated call inside one check is counted once. The misconception diagnosis is not part of a check's cost here.
New calls (cache misses) are metered into a separate ledger and capped; `--cache-only` makes none.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval" / "checker"))

import score as sc                      # noqa: E402
from prepzy_check import checker_v2, family_gen as fg   # noqa: E402

F1, CHEAP2, STRONG2, PARSE = ("gpt-5.4-2026-03-05", "gpt-5.4-mini-2026-03-17", "gpt-5.5-2026-04-23",
                              "gpt-5.4-mini-2026-03-17")
LEDGER = "spend_checker_r7chk.jsonl"


class Meter:
    """One row's distinct calls and their cost."""
    def __init__(self):
        self.calls: dict = {}

    def add(self, model, task, system, user, meta):
        self.calls[(model, task, hash(system), hash(user))] = (model, Decimal(str(meta.get("usd", "0"))),
                                                                  int(meta.get("input_tokens", 0)), int(meta.get("output_tokens", 0)))

    @property
    def usd(self):
        return sum((c[1] for c in self.calls.values()), Decimal(0))

    def by_model(self):
        out: dict = {}
        for m, u, *_ in self.calls.values():
            out[m] = out.get(m, Decimal(0)) + u
        return out


def build(cap: str, cache_only: bool):
    spend = fg.Spend(Decimal(0) if cache_only else Decimal(cap), None if cache_only else fg.REPORTS / LEDGER)
    clients = {m: fg.Client(m, spend, fg.REPORTS / "cache") for m in (F1, CHEAP2, STRONG2)}
    misses: list = []

    def asker(model, meter):
        def ask(task, system, user):
            try:
                payload, meta = clients[model].ask(f"checker-v2-{task}", system, user, checker_v2.CACHE_TAG)
            except fg.BudgetExceeded:
                if not cache_only:
                    raise
                misses.append((model, task))
                return None
            if payload is not None:
                meter.add(model, task, system, user, meta)
            return payload
        return ask
    return clients, spend, misses, asker


def run_rows(rows, mode, cap, cache_only, workers, kw):
    clients, spend, misses, asker = build(cap, cache_only)

    def one(row):
        meter = Meter()
        f1, cheap, strong, parse = (asker(F1, meter), asker(CHEAP2, meter), asker(STRONG2, meter), asker(PARSE, meter))

        def first(task, system, user):                   # formalise by the first model, parse by the parser
            return (f1 if task == "formalise" else parse)(task, system, user)
        if mode == "cheap":
            r = checker_v2.check(row["question"], row["lines"], first, cheap)
        elif mode == "strong":
            r = checker_v2.check(row["question"], row["lines"], first, strong)
        else:
            r = checker_v2.check_cascade(row["question"], row["lines"], first, cheap, strong, **kw)
        return {"verdict": r.verdict, "first_wrong_line": r.first_wrong_line, "misconception": None, "reason": r.reason,
                "notes": [r.reason or ""], "decision_trace": r.trace, "headline": "", "tier": r.tier,
                "usd": float(meter.usd), "calls": len(meter.calls), "by_model": {k: float(v) for k, v in meter.by_model().items()},
                "key": r.key}
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(one, rows))
    return results, spend, misses, clients


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--input-type", default="typed")
    ap.add_argument("--cap-usd", default="5")
    ap.add_argument("--cache-only", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--prompt", default="current", help="'v15' scores with the earlier formaliser prompt (code-only changes, reply cache)")
    ap.add_argument("--ids", help="a file with one row id per line: score only these rows")
    ap.add_argument("--modes", default="cheap,strong,cascade,cascade_mapping,cascade_dissent")
    a = ap.parse_args(argv)
    rows = [json.loads(x) for p in sorted(sc.CORPUS.glob("*.jsonl")) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.input_type != "all":
        rows = [r for r in rows if r["input_type"] == a.input_type]
    if a.ids:
        keep = set(Path(a.ids).read_text(encoding="utf-8").split())
        rows = [r for r in rows if r["id"] in keep]
    rows = rows[:a.limit] if a.limit else rows
    if a.prompt == "v15":
        checker_v2.FORMAL_SYSTEM = (ROOT / "eval" / "checker" / "prompts" / "formal_v15.txt").read_text(encoding="utf-8")
    kws = {"cheap": {}, "strong": {}, "cascade": {}, "cascade_mapping": {"escalate": "mapping"},
           "cascade_dissent": {"dissent_abstains": True}}
    summary, per_row = {}, {}
    for mode in a.modes.split(","):
        base = "cascade" if mode.startswith("cascade") else mode
        results, spend, misses, clients = run_rows(rows, base, a.cap_usd, a.cache_only, a.workers, kws[mode])
        rep = sc.score(rows, lambda r, m={id(r): x for r, x in zip(rows, results)}: m[id(r)])
        usd = [x["usd"] for x in results]
        usd_sorted = sorted(usd)
        n = len(usd)
        summary[mode] = {"report": rep["all"], "rows": n, "cost_total_usd": round(sum(usd), 4),
                         "cost_per_check_mean_usd": round(sum(usd) / n, 5),
                         "cost_per_check_median_usd": round(usd_sorted[n // 2], 5),
                         "cost_per_check_p95_usd": round(usd_sorted[int(n * .95)], 5),
                         "escalated": sum(1 for x in results if x["tier"] == "strong"),
                         "judged_by_cheap": sum(1 for x in results if x["tier"] in ("cheap", "single") and x["verdict"] != "abstain"),
                         "judged_by_strong": sum(1 for x in results if x["tier"] == "strong" and x["verdict"] != "abstain"),
                         "cache_misses": len(misses), "new_spend_usd": str(spend.spent),
                         "snapshots": {k: c.snapshot for k, c in clients.items()}}
        per_row[mode] = results
        print(mode, json.dumps({k: v for k, v in summary[mode].items() if k != "report"}), flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    with out.with_name(out.name + "_rows.jsonl").open("w", encoding="utf-8") as fh:
        for i, r in enumerate(rows):
            fh.write(json.dumps({"id": r["id"], "exam": r["exam"], "label": r["label"],
                                 **{m: {k: per_row[m][i][k] for k in ("verdict", "reason", "first_wrong_line", "tier", "usd", "calls", "key")}
                                    for m in per_row}}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
