"""Run the CURRENT live typed checker path (Checker V1, the path /v1/check takes with the checker_v2 flag off) on the
labelled corpus and write one result row per working, in the same shape as the Checker V2 rows
(reports/checker_eval/v2_15_strong_rows.jsonl). No checker change. Used for the first-wrong-step baseline
(docs/59 section 4k, docs/70).

    PYTHONPATH=src python eval/checker/run_v1_rows.py --mode code --out reports/checker_eval/v1_code_rows.jsonl
    PYTHONPATH=src python eval/checker/run_v1_rows.py --mode model --out reports/checker_eval/v1_model_rows.jsonl

--mode code   the path with no model key: api.py builds Checker(resolver=OffBankResolver([RuleExtractor()])), no llm.
--mode model  the path with a model key: the same plus LLMExtractor and the step judge on one model. Only dated snapshots
              (owner decision D5); every call is metered and cached; a cap in US$ stops the run.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
CORPUS = ROOT / "eval" / "checker" / "corpus"
CACHE_TAG = "v1-live-2026-11-18.1"


def corpus_rows() -> list[dict]:
    return [json.loads(x) for p in sorted(CORPUS.glob("*.jsonl")) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


class _Payload:
    def __init__(self, payload, usage=None):
        self.payload, self.usage = payload, usage


def metered_provider(model: str, spend, cache_dir: Path, ledger_task: str):
    """A ModelProvider-shaped object (complete_json) over the metered, cached family_gen client."""
    from engine.providers.base import ModelUsage, ProviderError
    from prepzy_check import family_gen as fg
    client = fg.Client(model, spend, cache_dir)
    state = {"exhausted": 0}

    class P:
        name = model
        def complete_json(self, *, system: str, prompt: str, max_tokens: int = 2000, **_):
            try:
                payload, meta = client.ask(ledger_task, system, prompt, CACHE_TAG)
            except fg.BudgetExceeded:
                state["exhausted"] += 1          # the checker swallows provider faults: the run is refused afterwards
                raise
            if payload is None:
                raise ProviderError(meta.get("error") or "no reply")
            return _Payload(payload, ModelUsage())
    p = P()
    p.model = model
    p.client = client
    p.state = state
    return p


def build_checker(mode: str, model: str | None, cap: str, ledger: str):
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker
    from prepzy_check.offbank import LLMExtractor, OffBankResolver, RuleExtractor
    carts = load_all(str(ROOT / "cartridges"))
    if mode == "code":
        return Checker(carts, resolver=OffBankResolver([RuleExtractor()])), None
    from prepzy_check import family_gen as fg
    if not re.search(r"\d{4}-\d{2}-\d{2}$", model or ""):
        raise SystemExit("only dated snapshots may be used (owner decision D5)")
    # list prices per 1M tokens; the nano price is NOT confirmed, so it is metered at the mini price (an overstatement)
    fg.PRICES.setdefault(model, (Decimal("0.75"), Decimal("4.50")))
    fg.MAX_OUT.setdefault(model, 6000)
    spend = fg.Spend(Decimal(cap), fg.REPORTS / ledger)
    prov = metered_provider(model, spend, fg.REPORTS / "cache", "v1-live")
    return Checker(carts, llm=prov, resolver=OffBankResolver([RuleExtractor(), LLMExtractor(prov)])), (spend, prov)


def run_row(chk: Checker, row: dict) -> dict:
    from prepzy_check.checker import CheckRequest
    try:
        r = chk.check(CheckRequest(cartridge=row["cartridge"], question_text=row["question"],
                                   working_text="\n".join(row["lines"])))
    except Exception as exc:                                    # noqa: BLE001 - recorded, never hidden
        return {"verdict": "error", "reason": type(exc).__name__, "first_wrong_line": None, "basis": None,
                "misconception": None, "evidence": None, "decision_trace": [str(exc)[:200]], "answer_status": None}
    d = r.model_dump() if hasattr(r, "model_dump") else dict(r)
    fw = d.get("first_wrong_step") or {}
    trace = [str(t) for t in (d.get("decision_trace") or [])]
    ans = next((t.split(":", 1)[1].strip().split(" ")[0] for t in trace if t.startswith("answer:")), None)
    return {"verdict": d.get("verdict"), "reason": None, "first_wrong_line": fw.get("line_number") if fw else None,
            "basis": fw.get("basis") if fw else None,
            "misconception": d.get("misconception") or (fw.get("misconception") if fw else None),
            "evidence": (fw.get("reason") if fw else None), "answer_status": ans, "decision_trace": trace,
            "keyed": bool(d.get("question") and (d["question"] or {}).get("id") is not None) if isinstance(d.get("question"), dict) else None,
            "headline": d.get("headline")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("code", "model"), default="code")
    ap.add_argument("--model", help="dated snapshot, mode model only")
    ap.add_argument("--cap-usd", default="8")
    ap.add_argument("--ledger", default="spend_v1_baseline.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--input-type", help="only rows of this input type (typed, typed_ocr_noise)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--stride", type=int, default=1, help="every Nth row (cost probe)")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    rows = corpus_rows()[::a.stride]
    if a.input_type:
        rows = [r for r in rows if r["input_type"] == a.input_type]
    rows = rows[: a.limit] if a.limit else rows
    chk, extra = build_checker(a.mode, a.model, a.cap_usd, a.ledger)
    if a.mode == "model":
        with ThreadPoolExecutor(a.workers) as pool:
            results = list(pool.map(lambda r: run_row(chk, r), rows))
    else:
        results = [run_row(chk, r) for r in rows]
    if extra and extra[1].state["exhausted"]:
        raise SystemExit(f"the cap was reached ({extra[1].state['exhausted']} calls refused): no rows written; replies are cached, rerun")
    Path(a.out).write_text("".join(json.dumps({"id": r["id"], "exam": r["exam"], "input": r["input_type"], "label": r["label"], **res}) + "\n"
                                   for r, res in zip(rows, results)), encoding="utf-8")
    if extra:
        print("spent", extra[0].spent, "snapshot", extra[1].client.snapshot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
