"""Score a checker on the labelled corpus (Round 4, Session 4.1b). No model calls in the default (baseline) mode.

    PYTHONPATH=src python eval/checker/score.py --out reports/checker_eval/baseline

Metrics per exam, skill and input type, with exact 95% (Clopper-Pearson) bounds:
  coverage          share of working the checker judged (verdict correct or incorrect; anything else abstains)
  wrong_verdict     said "correct" on incorrect working, among judged incorrect working
  false_alarm       said "incorrect" on correct working, among judged correct working
  localisation      first wrong line found exactly, among judged incorrect working with a known injected line
  diagnosis         misconception named correctly, among judged rows with an injected named misconception
  abstention reasons (parse, mapping, no proof, other) from the result's notes and decision trace
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

CORPUS = ROOT / "eval" / "checker" / "corpus"
JUDGED = {"correct", "incorrect", "error_found"}


def cp_bounds(k: int, n: int) -> tuple[float, float]:
    from scipy.stats import beta
    if n == 0:
        return 0.0, 1.0
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def rate(k: int, n: int) -> dict:
    lo, hi = cp_bounds(k, n)
    return {"k": k, "n": n, "value": round(k / n, 4) if n else None, "lower95": round(lo, 4), "upper95": round(hi, 4)}


def abstain_reason(res) -> str:
    text = " ".join([*(res.get("notes") or []), *(res.get("decision_trace") or []), res.get("headline") or ""]).lower()
    if any(w in text for w in ("could not read", "parse", "not understood", "unreadable")):
        return "could_not_parse"
    if any(w in text for w in ("no extractor", "not in the bank", "could not match", "which question", "no key",
                               "not recognised", "unrecognised")):
        return "could_not_map_question"
    if any(w in text for w in ("could not prove", "not prove", "take another look", "look again", "unverified")):
        return "no_proof"
    return "other"


def baseline_checker():
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker, CheckRequest
    chk = Checker(load_all(str(ROOT / "cartridges")))

    def run(row: dict) -> dict:
        r = chk.check(CheckRequest(cartridge=row["cartridge"], question_text=row["question"],
                                   working_text="\n".join(row["lines"])))
        d = r.model_dump() if hasattr(r, "model_dump") else dict(r)
        fw = d.get("first_wrong_step") or {}
        return {"verdict": d.get("verdict"), "first_wrong_line": (fw.get("line_number") if fw else None),
                "misconception": d.get("misconception") or (fw.get("misconception") if fw else None),
                "notes": d.get("notes"), "decision_trace": d.get("decision_trace"), "headline": d.get("headline")}
    return run


LEDGER = "spend.jsonl"             # `--ledger NAME` writes a separate job ledger under reports/generation/


def job_spent():
    """What the Checker v2 evaluation job has spent across every run so far (the ledger), so a run cannot pass the
    job's cap even when each run has its own cap (found in Session 4.1: the job went over by US$4.70)."""
    from decimal import Decimal
    from prepzy_check import family_gen as fg
    total = Decimal(0)
    path = fg.REPORTS / LEDGER
    for line in (path.read_text(encoding="utf-8").splitlines() if path.exists() else []):
        r = json.loads(line)
        if str(r.get("task", "")).startswith("checker-v2"):
            total += Decimal(str(r.get("usd", 0)))
    return total


MODELS = {"formal1": "gpt-5.4-2026-03-05", "formal2": "gpt-6-luna", "parse": "gpt-5.4-mini-2026-03-17", "parse2": None}   # --formal1/--formal2/--parse-model


def v2_checker(cap: str = "40", job_cap: str = "40", cache_only: bool = False):
    """Checker v2 with metered, cached model calls: formalisers gpt-5.4-2026-03-05 and gpt-6-luna (two different
    models must agree on the key), parser gpt-5.4-mini-2026-03-17."""
    from decimal import Decimal
    from prepzy_check import checker_v2, family_gen as fg
    for m, pr in (("gpt-5.4-mini-2026-03-17", ("0.75", "4.50")), ("gpt-6-luna", ("0.10", "0.50"))):
        fg.PRICES.setdefault(m, tuple(Decimal(x) for x in pr))
        fg.MAX_OUT.setdefault(m, 6000)
    if cache_only:
        # re-score from the stored model replies: a call that is not in the cache is NOT made (cap 0, no ledger); it is
        # counted and the run says so. Code-only changes are measured this way at zero cost (Task 6).
        spend = fg.Spend(Decimal(0), None)
    else:
        left = Decimal(job_cap) - job_spent()
        if left <= 0:
            raise SystemExit(f"the Checker v2 evaluation job has spent {job_spent():.2f} of its US${job_cap} cap (D12)")
        spend = fg.Spend(min(Decimal(cap), left), fg.REPORTS / LEDGER)
    misses: list = []
    for m in [x for x in MODELS.values() if x]:
        fg.PRICES.setdefault(m, (Decimal("0.75"), Decimal("4.50")) if "nano" in m else fg.PRICES.get(m, (Decimal("5.00"), Decimal("30.00"))))
        fg.MAX_OUT.setdefault(m, 6000)
    big = fg.Client(MODELS["formal1"], spend, fg.REPORTS / "cache")
    luna = fg.Client(MODELS["formal2"], spend, fg.REPORTS / "cache")
    mini = fg.Client(MODELS["parse"], spend, fg.REPORTS / "cache")
    p2c = fg.Client(MODELS["parse2"], spend, fg.REPORTS / "cache") if MODELS["parse2"] else None
    p2_calls = []

    def a_p2(task, system, user):
        p2_calls.append(1)
        return call(p2c, task, system, user)

    def call(client, task, system, user):
        try:
            return client.ask(f"checker-v2-{task}", system, user, checker_v2.CACHE_TAG)[0]
        except fg.BudgetExceeded:
            if not cache_only:
                raise
            misses.append(task)                       # not in the cache: no call is made; the row abstains
            return None

    def a1(task, system, user):
        return call(big if task == "formalise" else mini, task, system, user)

    def a2(task, system, user):
        return call(luna, task, system, user)

    from prepzy_check import misconceptions as mc
    from prepzy_check.cartridge import load_all
    carts = load_all(str(ROOT / "cartridges"))
    lib = {cid: [{"id": m.id, "name": m.name} for s in carts[cid].skills for m in mc.for_skill(s)]
           for cid in ("sat_math", "gre_quant", "gmat_quant")}

    def run(row: dict) -> dict:
        r = checker_v2.check(row["question"], row["lines"], a1, a2, ask_parse2=a_p2 if p2c else None)
        mis = None
        if r.verdict == "incorrect" and r.student_answer is not None:
            mis = checker_v2.diagnose(row["question"], row["lines"], r.student_answer, lib.get(row["cartridge"], []),
                                      lambda t, s, u: call(mini, t, s, u))
        return {"verdict": "abstain" if r.verdict == "abstain" else r.verdict, "first_wrong_line": r.first_wrong_line,
                "misconception": mis, "notes": [r.reason or ""], "decision_trace": r.trace, "headline": "",
                "reason": r.reason, "evidence": r.first_wrong_evidence,
                "inconsistent": list(r.inconsistent) if r.inconsistent else None}
    run.spend = spend
    run.misses = misses
    run.clients = {"formal1": big, "formal2": luna, "parse": mini, **({"parse2": p2c} if p2c else {})}
    run.p2_calls = p2_calls
    return run


def score(rows: list[dict], check) -> dict:
    groups: dict[tuple, list] = defaultdict(list)
    for row in rows:
        res = check(row)
        judged = res["verdict"] in JUDGED
        said_correct = res["verdict"] == "correct"
        lab = row["label"]
        rec = {"judged": judged, "truth_correct": lab["verdict"] == "correct", "said_correct": said_correct,
               "loc_ok": judged and not said_correct and lab.get("first_wrong_line") is not None
               and res["first_wrong_line"] == lab["first_wrong_line"],
               "loc_n": judged and not said_correct and lab["verdict"] == "incorrect"
               and lab.get("first_wrong_line") is not None,
               # a line shown as wrong that is not the labelled first wrong line (on correct working any line is)
               "flag_n": judged and not said_correct and res["first_wrong_line"] is not None,
               "flag_bad": judged and not said_correct and res["first_wrong_line"] is not None
               and (lab["verdict"] == "correct" or res["first_wrong_line"] != lab.get("first_wrong_line")),
               # localisation among ALL labelled-wrong working with a known injected line (an abstention is a miss)
               "locall_n": lab["verdict"] == "incorrect" and lab.get("first_wrong_line") is not None,
               "locall_ok": judged and not said_correct and lab["verdict"] == "incorrect"
               and lab.get("first_wrong_line") is not None and res["first_wrong_line"] == lab["first_wrong_line"],
               # a misconception was named: was it the injected one? (precision of a naming)
               "named": judged and not said_correct and bool(res.get("misconception")),
               "named_ok": judged and not said_correct and bool(res.get("misconception"))
               and res["misconception"] == lab.get("misconception"),
               "diag_n": judged and lab["verdict"] == "incorrect" and bool(lab.get("misconception")),
               "diag_ok": judged and bool(lab.get("misconception")) and res["misconception"] == lab["misconception"],
               "reason": None if judged else (res.get("reason") or abstain_reason(res))}
        for key in (("all",), ("exam", row["exam"]), ("input", row["input_type"]),
                    ("exam_input", row["exam"], row["input_type"]), ("exam_skill", row["exam"], row["skill"])):
            groups[key].append(rec)
    out = {}
    for key, recs in sorted(groups.items()):
        n = len(recs)
        judged = [r for r in recs if r["judged"]]
        inc = [r for r in judged if not r["truth_correct"]]
        cor = [r for r in judged if r["truth_correct"]]
        out["|".join(key)] = {
            "working": n, "coverage": rate(len(judged), n),
            "wrong_verdict": rate(sum(r["said_correct"] for r in inc), len(inc)),
            "false_alarm": rate(sum(not r["said_correct"] for r in cor), len(cor)),
            "wrong_line_flagged": rate(sum(r["flag_bad"] for r in recs), sum(r["flag_n"] for r in recs)),
            "localisation": rate(sum(r["loc_ok"] for r in recs), sum(r["loc_n"] for r in recs)),
            "localisation_all_wrong": rate(sum(r["locall_ok"] for r in recs), sum(r["locall_n"] for r in recs)),
            "abstention": rate(n - len(judged), n),
            "misconception_named_correctly_when_named": rate(sum(r["named_ok"] for r in recs),
                                                             sum(r["named"] for r in recs)),
            "diagnosis": rate(sum(r["diag_ok"] for r in recs if r["diag_n"]), sum(r["diag_n"] for r in recs)),
            "abstention_reasons": dict(Counter(r["reason"] for r in recs if r["reason"]))}
    return out


def markdown(rep: dict, title: str) -> str:
    """Coverage, safety (wrong verdicts, false alarms), localisation and diagnosis are separate columns and separate
    tables: coverage is never localisation. Every figure carries n and an exact 95% interval."""
    def f(x):
        return "n/a" if x["value"] is None else f"{x['value']:.1%} ({x['k']}/{x['n']}; 95% {x['lower95']:.1%}-{x['upper95']:.1%})"

    def table(keys, heading):
        out = [f"## {heading}", "",
               "| Slice | Working | Coverage (judged) | Abstention | Wrong verdicts | False alarms | "
               "Line named is not the labelled line |", "|---|---|---|---|---|---|---|"]
        for k in keys:
            v = rep[k]
            out.append(f"| {k} | {v['working']} | {f(v['coverage'])} | {f(v['abstention'])} | {f(v['wrong_verdict'])} | "
                       f"{f(v['false_alarm'])} | {f(v['wrong_line_flagged'])} |")
        out += ["", "| Slice | First wrong line found, of judged wrong working | First wrong line found, of ALL wrong "
                "working (abstentions count as misses) | Misconception named correctly, of the labelled ones | "
                "Named correctly, of those named |", "|---|---|---|---|---|"]
        for k in keys:
            v = rep[k]
            out.append(f"| {k} | {f(v['localisation'])} | {f(v['localisation_all_wrong'])} | {f(v['diagnosis'])} | "
                       f"{f(v['misconception_named_correctly_when_named'])} |")
        return out + [""]
    plain = [k for k in rep if not k.startswith("exam_skill")]
    lines = [f"# {title}", "", "Synthetic, model-written working on questions NOT in Prepzy's bank (eval/checker/README.md). "
             "All of it is unfamiliar-question working; the familiar (bank) slice is not part of this corpus.", ""]
    lines += table([k for k in plain if k == "all" or k.startswith("exam|") or k.startswith("input|")],
                   "Overall, by exam and by input (typed vs typed with OCR-like noise)")
    lines += table([k for k in plain if k.startswith("exam_input")], "By exam and input")
    lines += table([k for k in rep if k.startswith("exam_skill")], "By exam and skill")
    lines += ["## Abstained because", ""]
    for k in plain:
        if k == "all" or k.startswith("exam|"):
            lines.append(f"- {k}: {rep[k]['abstention_reasons']}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "reports" / "checker_eval" / "baseline"))
    ap.add_argument("--title", default="Checker baseline on the unfamiliar-working corpus")
    ap.add_argument("--v2", action="store_true", help="score Checker v2 (model parse, code proof)")
    ap.add_argument("--corpus", default=str(CORPUS))
    ap.add_argument("--sample", type=int, help="a stratified random sample of this many rows per exam")
    ap.add_argument("--cap-usd", default="40")
    ap.add_argument("--job-cap-usd", default="40", help="the job's total cap across runs (D12); raise only with approval")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ledger", default="spend.jsonl", help="the spend ledger of this job under reports/generation/")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--formal1", help="first formaliser (also names the variables the parse uses)")
    ap.add_argument("--formal2", help="second formaliser (must differ)")
    ap.add_argument("--parse-model", help="the line parser and diagnoser")
    ap.add_argument("--parse2-model", help="a second, different line parser: lines whose proof leans on a mapped question variable need both to agree")
    ap.add_argument("--input-type", help="score only rows of this input type (typed, typed_ocr_noise)")
    ap.add_argument("--cache-only", action="store_true",
                    help="re-score from the stored model replies only: no model call is possible and nothing is spent")
    ap.add_argument("--rows-out", help="also write each row's result (id, label, verdict, reason, trace) as JSONL")
    a = ap.parse_args(argv)
    rows = [json.loads(x) for p in sorted(Path(a.corpus).glob("*.jsonl")) for x in p.read_text(encoding="utf-8").splitlines()
            if x.strip()]
    if a.sample:
        import random
        rng = random.Random(7)
        by: dict[str, list] = defaultdict(list)
        for r in rows:
            by[r["exam"]].append(r)
        rows = [r for v in by.values() for r in rng.sample(v, min(a.sample, len(v)))]
    if a.input_type:
        rows = [r for r in rows if r["input_type"] == a.input_type]
    rows = rows[:a.limit] if a.limit else rows
    for key, val in (("formal1", a.formal1), ("formal2", a.formal2), ("parse", a.parse_model), ("parse2", a.parse2_model)):
        if val:
            import re as _re
            if not _re.search(r"\d{4}-\d{2}-\d{2}$", val):
                raise SystemExit(f"{val}: only dated snapshots may be used (owner decision D5)")
            MODELS[key] = val
    if MODELS["formal1"] == MODELS["formal2"]:
        raise SystemExit("the two formalisers must be different models")
    global LEDGER
    LEDGER = a.ledger
    chk = v2_checker(a.cap_usd, a.job_cap_usd, a.cache_only) if a.v2 else baseline_checker()
    if a.v2:                                           # model calls are slow: run them in parallel, score after
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.workers) as pool:
            results = list(pool.map(chk, rows))
        memo = {id(r): res for r, res in zip(rows, results)}
        if a.rows_out:
            Path(a.rows_out).write_text("".join(json.dumps({"id": r["id"], "exam": r["exam"], "input": r["input_type"],
                                                            "label": r["label"], **{k: res.get(k) for k in (
                                                                "verdict", "reason", "first_wrong_line", "misconception", "evidence", "inconsistent",
                                                                "decision_trace")}}) + "\n"
                                                for r, res in zip(rows, results)), encoding="utf-8")
        rep = score(rows, lambda r: memo[id(r)])
    else:
        rep = score(rows, chk)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    out.with_suffix(".md").write_text(markdown(rep, a.title), encoding="utf-8")
    if a.v2 and getattr(chk, "p2_calls", None) is not None:
        print("second-parser calls (one per row that needed it):", len(chk.p2_calls))
    if a.v2:
        snaps = {k: c.snapshot for k, c in chk.clients.items()}
        print("requested models:", MODELS, "resolved ids:", snaps, "spent this run:", f"{chk.spend.spent:.4f}")
        Path(a.out).with_suffix(".models.json").write_text(json.dumps({"requested": MODELS, "resolved": snaps,
                                                                       "spent_usd": str(chk.spend.spent)}), encoding="utf-8")
    if a.v2 and a.cache_only:
        print(f"cache misses (calls not made): {len(chk.misses)}")
    print(markdown({k: v for k, v in rep.items() if not k.startswith("exam_skill")}, a.title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
