"""Run the transcription pilot (docs/65): read the synthetic set with each engine, score fidelity.

    set -a; . ~/.secrets/prepzy.env; set +a
    PYTHONPATH=src python scripts/transcription_pilot/run_pilot.py SET_DIR --read mini_repo,mini_faithful,mathpix
    PYTHONPATH=src python scripts/transcription_pilot/run_pilot.py SET_DIR --score OUT.json

Engines (a reader name -> what reads):
  mini_repo       gpt-5.4-mini-2026-03-17 with the shipped prompt (engine/prompts/read_working.md), VisionLLMReader
  mini_faithful   the same model with engine/prompts/read_working_faithful.md (never correct, never add, mark ? )
  mini_faithful2  ... with read_working_faithful2.md (adds a worked example of the blotted digit it must not recover)
  nano_repo / nano_faithful2   gpt-5.4-nano-2026-03-17 (cheapest dated candidate, second evaluation)
  big_repo / big_faithful   gpt-5.4-2026-03-05 (only run when the mini model fails the gate, D20)
  mathpix         the shipped MathpixReader (/v3/text, word_data rows)
  X+Y             the shipped ConsensusReader: X is the primary, Y the verifier; agreement per line, else asked
Every OpenAI call is charged to a Spend (cap) and appended to reports/generation/spend_transcription_pilot.jsonl;
replies are cached under SET_DIR/cache, so re-scoring costs nothing. Keys come from the environment only.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = Path(os.environ.get("PREPZY_PILOT_LEDGER") or ROOT / "reports" / "generation" / "spend_transcription_pilot.jsonl")
MINI, BIG = "gpt-5.4-mini-2026-03-17", "gpt-5.4-2026-03-05"
NANO = "gpt-5.4-nano-2026-03-17"
# Price registered for the metering of the nano snapshot. OpenAI's model page lists US$0.20 in / US$1.25 out per 1M
# tokens but labels it the Batch price, so the metering uses TWICE that (a conservative upper bound, never an
# under-count). The ledger carries input and output tokens, so the cost can be recomputed at any price.
NANO_PRICE = ("0.40", "2.50")


def build(name: str, spend, cache: Path, mathpix_cap: Decimal, state: dict):
    from engine.prompts import load_prompt
    from engine.providers.http import OpenAIProvider
    from decimal import Decimal as D
    from prepzy_check import family_gen, plugins
    from prepzy_check.transcribe import pilot
    family_gen.PRICES.setdefault(NANO, (D(NANO_PRICE[0]), D(NANO_PRICE[1])))
    family_gen.MAX_OUT.setdefault(NANO, 6000)
    from prepzy_check.transcribe.consensus import ConsensusReader
    if name in state:
        return state[name]
    if "+" in name:
        a, b = name.split("+", 1)
        r = ConsensusReader(build(a, spend, cache, mathpix_cap, state), build(b, spend, cache, mathpix_cap, state))
    elif name.endswith("_split"):       # diagnostic: the same reads with multi-line rows split on newlines (code only)
        r = pilot.SplitRows(build(name[:-6], spend, cache, mathpix_cap, state), name)
    elif name == "mathpix":
        mp = plugins.MathpixReader(os.environ.get("PREPZY_MATHPIX_APP_ID") or os.environ["MATHPIX_APP_ID"],
                                    os.environ.get("PREPZY_MATHPIX_APP_KEY") or os.environ["MATHPIX_APP_KEY"], timeout=60.0)
        url = os.environ.get("MATHPIX_URL", "").strip()
        if url:
            mp.URL = url if url.rstrip("/").endswith("/v3/text") else url.rstrip("/") + "/v3/text"
        r = pilot.CachedReader(pilot.MeteredMathpix(mp, LEDGER, "tx-pilot:mathpix", mathpix_cap), "mathpix", cache)
        state["_mathpix"] = r._inner
    else:
        size, prompt = name.split("_", 1)
        model = {"mini": MINI, "big": BIG, "nano": NANO}[size]
        prov = pilot.MeteredProvider(OpenAIProvider(model, os.environ["OPENAI_API_KEY"], timeout=180.0, retries=2),
                                     spend, f"tx-pilot:{name}")
        reader = plugins.VisionLLMReader(prov)
        if prompt in ("faithful", "faithful2"):
            reader._reader._system = load_prompt("read_working_" + prompt)
        elif prompt != "repo":
            raise SystemExit(f"unknown engine {name}")
        r = pilot.CachedReader(reader, name, cache)
        state.setdefault("_providers", {})[name] = prov
    state[name] = r
    return r


def read_set(set_dir: Path, names: list[str], limit: int | None, cap: Decimal, mathpix_cap: Decimal, workers: int):
    from prepzy_check.family_gen import Spend
    from prepzy_check.transcribe import ingest, pipeline
    man = json.loads((set_dir / "manifest.json").read_text())["images"][:limit]
    spend = Spend(cap=cap, ledger=LEDGER)
    state: dict = {}
    pages = {m["image"]: ingest.ingest([(set_dir / m["image"]).read_bytes()])[1] for m in man}
    out_dir = set_dir / "results"
    out_dir.mkdir(exist_ok=True)
    for name in names:
        reader = build(name, spend, set_dir / "cache", mathpix_cap, state)

        def one(m, reader=reader):
            try:
                rd = pipeline.read_pages(reader, pages[m["image"]], None, env={})[0]
                return m["image"], {"status": rd.status, "error": rd.error, "latency_ms": rd.latency_ms, "lines": rd.lines}
            except Exception as exc:    # a provider error is recorded, never replaced by invented text
                return m["image"], {"status": "error", "error": type(exc).__name__ + ": " + str(exc)[:160], "lines": []}
        with ThreadPoolExecutor(workers) as pool:
            res = dict(pool.map(one, man))
        slim = {k: {**v, "lines": [{kk: vv for kk, vv in ln.items() if kk in {"latex", "state", "reasons", "confidence", "candidates", "key", "no_default"}}
                                   for ln in v["lines"]]} for k, v in res.items()}
        (out_dir / f"{name}.json").write_text(json.dumps(slim))
        errs = sum(1 for v in res.values() if v["status"] != "read")
        print(f"{name}: {len(res)} images, {errs} not read; spent so far ${spend.spent:.4f}", flush=True)
    meta = {"openai_usd": str(spend.spent.quantize(Decimal('0.0001'))), "by_task": {k: {**{kk: (str(vv) if kk == 'usd' else vv) for kk, vv in v.items()}} for k, v in spend.by_task.items()},
            "resolved_models": {n: sorted(p.resolved) for n, p in state.get("_providers", {}).items()},
            "calls": {n: p.calls for n, p in state.get("_providers", {}).items()}}
    if "_mathpix" in state:
        meta["mathpix_requests"] = state["_mathpix"].requests
        meta["mathpix_usd_assumed"] = str(state["_mathpix"].spent)
    print(json.dumps(meta))


def score_set(set_dir: Path, names: list[str], limit: int | None) -> dict:
    from prepzy_check.transcribe import pilot
    man = json.loads((set_dir / "manifest.json").read_text())
    images = man["images"][:limit]
    out = {}
    for name in names:
        f = set_dir / "results" / f"{name}.json"
        if not f.exists():
            continue
        res = json.loads(f.read_text())
        for suffix, ignore in (("", frozenset()), ("@no_quality_flag", frozenset({"page_quality"}))):
            if suffix and "+" not in name:
                continue                      # the second gate view only differs for the two-reader designs
            t = pilot.Tally()
            for m in images:
                r = res[m["image"]]
                pilot.score_page(t, m, r["lines"], status=r["status"], ignore=ignore)
            out[name + suffix] = pilot.summarise(t)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("set_dir", type=Path)
    ap.add_argument("--read", default="")
    ap.add_argument("--score", default="", help="comma list of engines to score (default: all with results)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--cap-usd", default="5.0")
    ap.add_argument("--mathpix-cap-usd", default="1.0")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.read:
        read_set(a.set_dir, a.read.split(","), a.limit, Decimal(a.cap_usd), Decimal(a.mathpix_cap_usd), a.workers)
    names = a.score.split(",") if a.score else sorted(p.stem for p in (a.set_dir / "results").glob("*.json"))
    if a.out or not a.read:
        rep = score_set(a.set_dir, names, a.limit)
        text = json.dumps(rep, indent=1)
        if a.out:
            a.out.write_text(text)
        else:
            print(text)


if __name__ == "__main__":
    main()
