"""Run the Checker V2 cascade (check_cascade, typed input) on a frozen split of the held-out pilot corpus.

    set -a; . /home/claude/.secrets/prepzy.env; set +a
    PYTHONPATH=src:. python eval/checker_heldout/run_heldout.py --split test [--limit N] [--deadline-s 480]

Pair as documented (docs/59 4l, docs/71 option B): first pass gpt-5.4-2026-03-05 + gpt-5.4-mini-2026-03-17 as the two
formalisers; gpt-5.5-2026-04-23 replaces the mini as second formaliser only when the first pass abstains; the line parser
is gpt-5.4-mini-2026-03-17. No checker code, prompt or option is changed here. Results are appended per row to
eval/checker_heldout/data/results_<split>.jsonl and resume (a row already there is skipped; replies are cached).
A refused call (cap) stops the run: that row is NOT recorded as an abstention.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C   # noqa: E402
from common import DATA, EXAMS, read_jsonl   # noqa: E402

fg = C.fg
from prepzy_check import checker_v2   # noqa: E402

F1, CHEAP2, STRONG2, PARSE = ("gpt-5.4-2026-03-05", "gpt-5.4-mini-2026-03-17", "gpt-5.5-2026-04-23",
                              "gpt-5.4-mini-2026-03-17")


class Stop(Exception):
    pass


def cause_of(res) -> str | None:
    if res.verdict != "abstain":
        return None
    if res.formal_keys is not None:
        return "models_disagreed"
    return {"could_not_parse": "could_not_parse", "could_not_map_question": "could_not_map_question",
            "no_proof": "no_proof_available"}.get(res.reason or "", res.reason or "other")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("test", "dev"), required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--deadline-s", type=float, default=480)
    ap.add_argument("--exam", action="append")
    a = ap.parse_args(argv)
    man = json.loads((C.OUTR / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for cid in a.exam or list(EXAMS):
        f = DATA / f"frozen_{a.split}_{cid}.jsonl"
        if hashlib.sha256(f.read_bytes()).hexdigest() != man["exams"][cid]["sha256"][f.name]:
            raise SystemExit(f"{f.name} differs from the frozen manifest: refusing to run")
        rows += read_jsonl(f)
    random.Random(20261119).shuffle(rows)                 # interleave exams so partial results stay representative
    out_path = DATA / f"results_{a.split}.jsonl"
    done = {r["id"] for r in read_jsonl(out_path)}
    todo = [r for r in rows if r["id"] not in done][: a.limit or None]
    spend = C.make_spend()
    cl = {m: C.client(m, spend) for m in (F1, CHEAP2, STRONG2)}
    lock = threading.Lock()
    dl = C.Deadline(a.deadline_s)
    stopped = {"cap": 0}

    class Meter:
        def __init__(self):
            self.calls, self.errors, self.snaps = {}, 0, set()

        def usd(self):
            return float(sum((v for v in self.calls.values()), Decimal(0)))

    def asker(model, meter):
        def ask(task, system, user):
            try:
                payload, meta = cl[model].ask(f"checker-v2-{task}", system, user, checker_v2.CACHE_TAG)
            except fg.BudgetExceeded:
                stopped["cap"] += 1
                raise Stop()
            if payload is None:
                meter.errors += 1
            meter.calls[(model, task, hash(system), hash(user))] = Decimal(str(meta.get("usd", "0"))) if payload is not None or meta.get("usd") else Decimal(0)
            if meta.get("snapshot"):
                meter.snaps.add(meta["snapshot"])
            return payload
        return ask

    def one(row):
        if dl.over() or stopped["cap"]:
            return None
        m = Meter()
        f1, cheap, strong, parse = asker(F1, m), asker(CHEAP2, m), asker(STRONG2, m), asker(PARSE, m)

        def first(task, system, user):
            return (f1 if task == "formalise" else parse)(task, system, user)
        try:
            r = checker_v2.check_cascade(row["question"], row["lines"], first, cheap, strong)
        except Stop:
            return None
        rec = {"id": row["id"], "exam": row["exam"], "split": row["split"], "qid": row["qid"], "skill": row["skill"],
               "style": row["style"], "label": row["label"], "verdict": r.verdict, "reason": r.reason, "cause": cause_of(r),
               "first_wrong_line": r.first_wrong_line, "tier": r.tier, "key": r.key, "student_answer": r.student_answer,
               "formal_keys": list(r.formal_keys) if r.formal_keys else None, "line_status": r.line_status,
               "first_wrong_evidence": r.first_wrong_evidence, "trace": [t[:300] for t in r.trace][:8],
               "usd": m.usd(), "calls": len(m.calls), "api_errors": m.errors, "snapshots": sorted(m.snaps)}
        with lock:
            with out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec
    with ThreadPoolExecutor(a.workers) as pool:
        res = list(pool.map(one, todo))
    ran = [r for r in res if r]
    print(f"split {a.split}: ran {len(ran)} of {len(todo)} pending ({len(done)} done before); "
          f"cap-refused calls {stopped['cap']}; spend this run {spend.spent:.4f}; ledger total {C.ledger_total()}; "
          f"resolved ids {{{', '.join(f'{k}: {v.snapshot}' for k, v in cl.items())}}}; "
          f"api errors {sum(r['api_errors'] for r in ran)}", flush=True)


if __name__ == "__main__":
    main()
