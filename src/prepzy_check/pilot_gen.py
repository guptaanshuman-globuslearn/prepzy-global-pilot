"""Closed-pilot question job (30 Nov 2026, docs/PILOT_PROGRESS.md item 12): GRE quantitative comparison families and
the five SAT Math blueprint skills that had no questions.

It only wires the existing pipelines together; every safeguard is theirs and unchanged:
  * SAT skills   bank_gen.run_target: a model drafts a family spec, family_spec.verify checks keys and traps on 200
                 draws with the bank gates (every wrong option a named misconception, no draw below exam level, band
                 reached), a DIFFERENT dated model confirms, then bank_gen.materialise builds 10 items per family.
  * GRE QC       seed_gen_gre.run_qc / topup_family: as above, and every draw's key is PROVED by qc_proof (A/B/C over
                 the whole allowed set, D by two exact witnesses); materialise_qc writes items with their certificates.

Spend: every paid call goes to reports/generation/spend_pilot_bank.jsonl. --cap-usd caps one run; the whole job
never passes TOTAL_CAP_USD (the ledger is summed before each run). The OpenAI key is read from the environment only.

    PYTHONPATH=src python -m prepzy_check.pilot_gen plan
    OPENAI_API_KEY=... PYTHONPATH=src python -m prepzy_check.pilot_gen sat --cap-usd 5 --drafter gpt-5.4-mini-2026-03-17 --limit 5
    OPENAI_API_KEY=... PYTHONPATH=src python -m prepzy_check.pilot_gen qc --cap-usd 5 --drafter gpt-5.4-mini-2026-03-17
    OPENAI_API_KEY=... PYTHONPATH=src python -m prepzy_check.pilot_gen topup --cap-usd 3
    PYTHONPATH=src python -m prepzy_check.pilot_gen materialise
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal

from prepzy_check import bank_gen, seed_gen_gre as sg
from prepzy_check.family_gen import CONFIRMER, PRICES, REPORTS, ROOT, BudgetExceeded, Client, Spend

LEDGER = REPORTS / "spend_pilot_bank.jsonl"
DECISIONS = REPORTS / "pilot_questions_decisions.jsonl"
TOTAL_CAP_USD = Decimal("60")
DATED = [m for m in PRICES if m != "gpt-6-luna"]              # content jobs use dated snapshots only (D5)
CHEAPEST = min(DATED, key=lambda m: PRICES[m][1])

# What each new skill covers (docs/content/BLUEPRINTS.md section 1, College Board CB1/CB2). Every key is a number that
# code derives by solving equations, so the statistics skills ask for a computed value, not a verbal judgement.
SAT_NEW = {
    "linear_equations_two_variables":
        "Linear equations in two variables (one equation ax + by = c, NOT a system): combinations of two items at two "
        "prices or rates in context, the meaning of an intercept or of a coefficient, the value of one variable when "
        "the other is fixed, the change in y for a change in x, a solution pair, rewriting between forms.",
    "two_variable_data":
        "Two-variable data, models and scatterplots described in words or by the equation of a model (no figure): "
        "predict from a line or curve of best fit, interpret its slope or intercept in context, residual = actual minus "
        "predicted, the percent by which a prediction differs from an actual value, linear versus exponential models.",
    "inference_margin_of_error":
        "Inference from sample statistics and margin of error: estimate a population count from a random sample's "
        "proportion or mean, the plausible interval estimate (estimate plus or minus margin of error) and its ends, "
        "how a larger sample changes the margin of error, how many members of a population a sample result supports.",
    "statistical_claims":
        "Evaluating statistical claims (observational studies and randomized experiments): the question gives the "
        "design and data of a study or survey and asks for the single number a valid conclusion supports, for example "
        "the difference between the treatment and control group means, the share of a randomly sampled population, the "
        "number of a larger group the random sample's result can be generalized to, or a value inside a reported "
        "margin of error. The context states how participants were chosen and assigned.",
    "area_volume":
        "Area and volume (no figure; describe shapes in words): composite and partial areas, prisms, cylinders, cones, "
        "pyramids and spheres, finding a dimension from a given area or volume, the effect of scaling every length by "
        "k (area times k squared, volume times k cubed), and answers written as a multiple of pi asked as that multiple.",
}
# Difficulty targets per skill (owner decision D14: hard at least 30%, easy at most 25%): one band-1, two band-2 and
# three band-3 families. (band, answer format, slot); the slot only keeps the family names apart.
SAT_MIX = [(1, "multiple_choice", 0), (2, "multiple_choice", 0), (2, "student_produced_response", 1),
           (3, "multiple_choice", 0), (3, "student_produced_response", 1), (3, "multiple_choice", 2)]

_LOCK = threading.Lock()


def ledger_total() -> Decimal:
    if not LEDGER.exists():
        return Decimal(0)
    return sum((Decimal(str(json.loads(x).get("usd") or 0)) for x in LEDGER.read_text(encoding="utf-8").splitlines()
                if x.strip()), Decimal(0))


def log(entry: dict) -> None:
    with _LOCK, DECISIONS.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({**entry, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, default=str) + "\n")


def sat_targets(carts: dict) -> list[dict]:
    base = {(t["skill"], t["band"], t["answer_format"]): t for t in bank_gen.targets(carts, ["sat_math"])
            if t["skill"] in SAT_NEW}
    out = []
    for skill in SAT_NEW:
        for band, fmt, slot in SAT_MIX:
            t = dict(base[(skill, band, fmt)], slot=slot, notes=SAT_NEW[skill])
            out.append(t)
    return out


def saved_names(cid: str) -> set[str]:
    p = bank_gen.BANK_DIR / f"{cid}.json"
    return {f["name"] for f in json.loads(p.read_text(encoding="utf-8"))["families"]} if p.exists() else set()


def qc_jobs() -> list[dict]:
    """Remaining QC seeds (one family each), then a second family for every seed that already has one, with another
    answer letter, so the bank's QC keys stay balanced."""
    saved = {f["name"] for f in json.loads(sg.QC_PATH.read_text(encoding="utf-8"))["families"]} if sg.QC_PATH.exists() else set()
    done = sg.done_seed_ids()
    jobs = []
    for s in sg.load_seeds():
        if sg.generation_kind(s) != "qc":
            continue
        band = sg.BAND_OF[s["difficulty"]]
        first = sg.family_name(s, band)
        if s["seed_id"] not in done:
            jobs.append({"seed": s, "name": first, "letter": sg.required_letter(s["seed_id"]), "band": band})
        else:
            # the variant is one band harder when it can be (hard at least 30%, D14)
            vband = min(3, band + 1)
            name = f"g_xgre_s{sg.short(s['seed_id'])}_b{vband}v"
            first_letter = sg.required_letter(s["seed_id"])
            order = "DACB" if first_letter != "D" else "ACBD"
            n = int(hashlib.sha256((s["seed_id"] + "v").encode()).hexdigest()[:2], 16)
            letter = [x for x in order if x != first_letter][n % 3]
            jobs.append({"seed": s, "name": name, "letter": letter, "band": vband})
    return [j for j in jobs if j["name"] not in saved]


def _spend(cap: Decimal) -> Spend:
    room = TOTAL_CAP_USD - ledger_total()
    if room <= 0:
        raise SystemExit(f"refused: the job's total cap {TOTAL_CAP_USD} USD is used up ({ledger_total()})")
    return Spend(min(cap, room), None)


class _Ledgered:
    """A family_gen.Client that writes one ledger line per paid call (the bank_gen path has no wrapper of its own)."""

    def __init__(self, client: Client):
        self.client, self.model = client, client.model

    @property
    def snapshot(self):
        return self.client.snapshot

    def ask(self, task, system, user, version):
        payload, meta = self.client.ask(task, system, user, version)
        if not meta.get("cached") and meta.get("usd") is not None:
            with _LOCK, LEDGER.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"at": meta.get("at"), "task": task, "model": self.model, "snapshot": meta.get("snapshot"),
                                     "input_tokens": meta.get("input_tokens"), "output_tokens": meta.get("output_tokens"),
                                     "usd": meta.get("usd")}) + "\n")
        return payload, meta


def run_sat(cap: Decimal, drafter_model: str, limit: int | None, workers: int, rounds: int) -> dict:
    from prepzy_check.cartridge import load_all
    from prepzy_check.family_gen import existing_shapes_for
    carts = load_all(str(ROOT / "cartridges"), include_unserved=True)
    have = saved_names("sat_math")
    todo = [t for t in sat_targets(carts) if bank_gen._slug(t) not in have][:limit]
    spend = _spend(cap)
    drafter = _Ledgered(Client(drafter_model, spend, REPORTS / "cache", effort="medium"))
    confirmer = _Ledgered(Client(CONFIRMER, spend, REPORTS / "cache"))
    if drafter_model == CONFIRMER:
        raise SystemExit("the drafter must differ from the confirming model")
    bank_gen.DRAFTER = drafter_model                       # provenance records the model that really drafted
    shapes = existing_shapes_for(carts)
    accepted, rejected = [], []

    def one(t):
        try:
            return t, bank_gen.run_target(t, carts, drafter, confirmer, shapes, lambda e: log({"job": "sat", **e}), rounds)
        except BudgetExceeded as exc:
            return t, {"ok": False, "budget": str(exc), "slug": bank_gen._slug(t)}
        except Exception as exc:                                                    # noqa: BLE001
            return t, {"ok": False, "error": repr(exc)[:300], "slug": bank_gen._slug(t)}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for t, r in pool.map(one, todo):
            if r.get("ok"):
                bank_gen.save("sat_math", r["spec"], r.get("library") or [])
                accepted.append(f"{t['skill']}:b{t['band']}:{bank_gen._slug(t)}")
            else:
                rejected.append({k: r.get(k) for k in ("slug", "budget", "error", "last_errors")} | {"skill": t["skill"]})
    return {"targets": len(todo), "accepted": accepted, "rejected": rejected, "drafter": drafter_model,
            "confirmer": CONFIRMER, "spend_usd": str(spend.spent.quantize(Decimal("0.0001")))}


def run_qc(cap: Decimal, drafter_model: str, limit: int | None, workers: int, rounds: int) -> dict:
    from prepzy_check.cartridge import load_all
    from prepzy_check.family_gen import existing_shapes_for
    carts = load_all(str(ROOT / "cartridges"), include_unserved=True)
    jobs = qc_jobs()[:limit]
    spend = _spend(cap)
    drafter = sg.SeedClient(Client(drafter_model, spend, sg.CACHE, effort="medium"), LEDGER, "drafter")
    confirmer = sg.SeedClient(Client(CONFIRMER, spend, sg.CACHE), LEDGER, "confirmer")
    if drafter_model == CONFIRMER:
        raise SystemExit("the drafter must differ from the confirming model")
    shapes = existing_shapes_for(carts)
    accepted, rejected = [], []

    def one(j):
        sg._CTX.seed = j["seed"]
        try:
            return j, sg.run_qc(j["seed"], carts, drafter, confirmer, shapes, rounds, name=j["name"], letter=j["letter"],
                                band=j["band"])
        except BudgetExceeded as exc:
            return j, {"ok": False, "budget": str(exc), "slug": j["name"]}
        except Exception as exc:                                                    # noqa: BLE001
            return j, {"ok": False, "error": repr(exc)[:300], "slug": j["name"]}
        finally:
            sg._CTX.seed = None
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for j, r in pool.map(one, jobs):
            if r.get("ok") and sg.save(j["seed"], r):
                accepted.append(f"{j['name']}:{j['letter']}")
            else:
                rejected.append({k: r.get(k) for k in ("slug", "budget", "error", "last_errors")})
    return {"jobs": len(jobs), "accepted": accepted, "rejected": rejected, "drafter": drafter_model,
            "confirmer": CONFIRMER, "spend_usd": str(spend.spent.quantize(Decimal("0.0001")))}


def run_topup(cap: Decimal, drafter_model: str, workers: int, rounds: int) -> dict:
    from prepzy_check.cartridge import load_all
    carts = load_all(str(ROOT / "cartridges"), include_unserved=True)
    spend = _spend(cap)
    drafter = sg.SeedClient(Client(drafter_model, spend, sg.CACHE, effort="medium"), LEDGER, "drafter")
    confirmer = sg.SeedClient(Client(CONFIRMER, spend, sg.CACHE), LEDGER, "confirmer")
    res = sg.topup_all(carts, drafter, confirmer, workers, rounds)
    return {**res, "drafter": drafter_model, "spend_usd": str(spend.spent.quantize(Decimal("0.0001")))}


def materialise() -> dict:
    """SAT bank families and QC families -> items. bank_gen.materialise is deterministic, so existing rows are unchanged."""
    out = {"bank": bank_gen.materialise()}
    out["qc"] = sg.materialise_qc()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["plan", "sat", "qc", "topup", "materialise"])
    ap.add_argument("--cap-usd", type=Decimal, default=Decimal("5"))
    ap.add_argument("--drafter", default=CHEAPEST, help=f"dated drafter model (default the cheapest, {CHEAPEST})")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rounds", type=int, default=3)
    a = ap.parse_args(argv)
    if a.command == "plan":
        from prepzy_check.cartridge import load_all
        carts = load_all(str(ROOT / "cartridges"), include_unserved=True)
        have = saved_names("sat_math")
        print(json.dumps({"sat_targets": [bank_gen._slug(t) + f" {t['skill']} b{t['band']} {t['answer_format']}"
                                          for t in sat_targets(carts) if bank_gen._slug(t) not in have],
                          "qc_jobs": [f"{j['name']} {j['letter']} b{j['band']}" for j in qc_jobs()],
                          "ledger_usd": str(ledger_total()), "total_cap_usd": str(TOTAL_CAP_USD),
                          "cheapest_dated": CHEAPEST}, indent=1))
        return 0
    if a.command == "materialise":
        print(json.dumps(materialise(), indent=1))
        return 0
    if a.drafter not in DATED:
        raise SystemExit(f"{a.drafter} is not a dated, priced model: one of {DATED}")
    if not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("OPENAI_API_KEY is not set (give it for this command only; never write it to a file)")
    run = {"sat": lambda: run_sat(a.cap_usd, a.drafter, a.limit, a.workers, a.rounds),
           "qc": lambda: run_qc(a.cap_usd, a.drafter, a.limit, a.workers, a.rounds),
           "topup": lambda: run_topup(a.cap_usd, a.drafter, a.workers, a.rounds)}[a.command]
    res = run()
    res["ledger_total_usd"] = str(ledger_total())
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (REPORTS / f"pilot-questions-{a.command}-{stamp}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
