"""Formalisation probe (docs/59 section 4j): for every distinct typed question, ask each listed dated model to
formalise with the CURRENT prompt, let code solve it, and compare the key with the corpus key (built from a SymPy
formulation, not from a model's answer). Reports per model and per pair: mapped, key right, key wrong, agreement.
A formalisation is never a verdict; this measures only how often code can obtain a key and whether it is right.

    set -a; . ~/.secrets/prepzy.env; set +a
    PYTHONPATH=src python eval/checker/formalise_probe.py --models gpt-5.4-mini-2026-03-17 gpt-5.4-2026-03-05 --out reports/checker_eval/probe_x
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from prepzy_check import checker_v2, family_gen as fg          # noqa: E402

CORPUS = ROOT / "eval" / "checker" / "corpus"
LEDGER = fg.REPORTS / "spend_checker_v2_coverage.jsonl"       # `--ledger NAME` writes another job's ledger instead


def ledger_total() -> Decimal:
    return sum((Decimal(str(json.loads(x)["usd"])) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()), Decimal(0)) \
        if LEDGER.exists() else Decimal(0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--job-cap-usd", default="28", help="what this job may spend in total on the ledger (owner cap 40, stop 38, 10 held back)")
    ap.add_argument("--ledger", help="a separate job ledger under reports/generation/ (its own cap, --job-cap-usd)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args(argv)
    for m in a.models:
        if "nano" in m:
            fg.PRICES.setdefault(m, (Decimal("0.75"), Decimal("4.50")))      # not confirmed: metered at the mini price (overstates)
        fg.MAX_OUT.setdefault(m, 6000)
    global LEDGER
    if a.ledger:
        LEDGER = fg.REPORTS / a.ledger
    left = Decimal(a.job_cap_usd) - ledger_total()
    spend = fg.Spend(left, LEDGER)
    clients = {m: fg.Client(m, spend, fg.REPORTS / "cache") for m in a.models}
    rows = [json.loads(x) for p in sorted(CORPUS.glob("*.jsonl")) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    qs = {r["question"]: Fraction(r["key"]) for r in rows}
    from concurrent.futures import ThreadPoolExecutor

    def one(item):
        q, key = item
        out = {}
        for m, c in clients.items():
            try:
                reply, meta = c.ask("checker-v2-formalise", checker_v2.FORMAL_SYSTEM, json.dumps({"question": q}), checker_v2.CACHE_TAG)
            except fg.BudgetExceeded:
                raise
            if not isinstance(reply, dict):
                out[m] = ("no_reply", None, None)
                continue
            try:
                _, k = checker_v2.solve_model(reply, q)
                out[m] = ("right" if k == key else "WRONG", str(k), meta.get("snapshot"))
            except Exception as exc:                  # noqa: BLE001
                out[m] = ("abstain:" + str(exc)[:60], None, meta.get("snapshot"))
        return q, key, out
    with ThreadPoolExecutor(a.workers) as pool:
        res = list(pool.map(one, qs.items()))
    rep = {"questions": len(res), "models": {}, "pairs": {}, "snapshots": {}}
    for m in a.models:
        c = Counter(r[2][m][0].split(":")[0] for r in res)
        rep["models"][m] = dict(c)
        rep["snapshots"][m] = sorted({r[2][m][2] for r in res if r[2][m][2]})
    for i, m1 in enumerate(a.models):
        for m2 in a.models[i + 1:]:
            c = Counter()
            for q, key, o in res:
                (s1, k1, _), (s2, k2, _) = o[m1], o[m2]
                if k1 is None or k2 is None:
                    c["a formaliser failed"] += 1
                elif k1 != k2:
                    c["disagree"] += 1
                else:
                    c["agree_right" if k1 == str(key) else "AGREE_WRONG"] += 1
            rep["pairs"][f"{m1} + {m2}"] = dict(c)
    Path(a.out).with_suffix(".json").write_text(json.dumps({"summary": rep, "rows": [
        {"question": q, "key": str(k), "results": o} for q, k, o in res]}, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))
    print("job spend on ledger:", ledger_total())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
