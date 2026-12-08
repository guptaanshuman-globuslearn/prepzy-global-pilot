"""Checker v2 routed-model pilot (Task 6, owner-approved 17 Nov 2026, US$10 cap, this pilot only).

A small, capped integration run THROUGH `/v1/check` (FastAPI test client, in-memory database, the production code path
including the consent gate, billing, the v2 hook, the five outputs and the off-bank evidence record) with cheaper
routed models, on a stratified sample of typed working on questions that are not in the bank. The checker flag is
turned on ONLY inside this throwaway test database; nothing in a real deployment is changed.

    set -a; . ~/.secrets/prepzy.env; set +a
    PYTHONPATH=src python eval/checker/pilot.py --config mini+nano --n 150 --cap-usd 5

Model calls use the existing `family_gen.Client` and `family_gen.Spend` (reply cache, snapshot pinning, cap, ledger
`reports/generation/spend_checker_pilot.jsonl`). The resolved model id of every call, the prompt and rule versions and
every validation failure are written to the per-item log. A timeout or a malformed reply abstains (the system holds
the check); a fault-injection pass at the end proves it through the same route, at no model cost.
"""
from __future__ import annotations

import argparse
import contextvars
import json
import os
import random
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval" / "checker"))

from score import rate  # noqa: E402

CONFIGS = {   # name -> (primary: formalises, parses and diagnoses, second formalisation)   D20: cheapest first
    "mini+nano": ("gpt-5.4-mini-2026-03-17", "gpt-5.4-nano-2026-03-17"),
    "mini+gpt54": ("gpt-5.4-mini-2026-03-17", "gpt-5.4-2026-03-05"),
    "gpt54+mini": ("gpt-5.4-2026-03-05", "gpt-5.4-mini-2026-03-17"),
}
# list prices per 1M tokens (input, output). The nano price is NOT confirmed: it is metered at the mini price, an
# upper bound, so the cap and the reported cost can only be too high.
PRICES = {"gpt-5.4-mini-2026-03-17": ("0.75", "4.50"), "gpt-5.4-nano-2026-03-17": ("0.75", "4.50"),
          "gpt-5.4-2026-03-05": ("2.50", "15.00")}
LEDGER = ROOT / "reports" / "generation" / "spend_checker_pilot.jsonl"
CACHE = ROOT / "reports" / "generation" / "cache_checker_pilot"

CURRENT: contextvars.ContextVar = contextvars.ContextVar("pilot_item", default=None)


def load_rows() -> list[dict]:
    corpus = ROOT / "eval" / "checker" / "corpus"
    return [json.loads(x) for p in sorted(corpus.glob("*.jsonl")) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def sample(rows: list[dict], n: int, seed: int) -> list[dict]:
    """Typed only. Stratified by exam x label (correct / wrong); within each cell at least a third are 'unfamiliar
    solutions' (a method or style other than the standard one), and the rest are drawn at random. Chosen by the
    labels, never by what the checker did with a row."""
    rng = random.Random(seed)
    typed = [r for r in rows if r["input_type"] == "typed"]
    cells: dict[tuple, list] = defaultdict(list)
    for r in typed:
        cells[(r["exam"], r["label"]["verdict"])].append(r)
    per = max(1, n // len(cells))
    out = []
    for key in sorted(cells):
        pool = cells[key]
        unusual = [r for r in pool if "unconventional" in r["style"] or "skipped" in r["style"]]
        take = rng.sample(unusual, min(len(unusual), (per + 2) // 3))
        rest = [r for r in pool if r not in take]
        take += rng.sample(rest, min(len(rest), per - len(take)))
        out += take
    rng.shuffle(out)
    return out


class Provider:
    """A ModelProvider (engine.providers.base) over `family_gen.Client`, so the pilot's calls are metered, cached and
    pinned by the existing classes. A failed call raises ProviderError (the checker then abstains)."""
    name = "openai-pilot"

    def __init__(self, model: str, client):
        self.model, self.client = model, client

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        from engine.providers.base import ModelResponse, ModelUsage, ProviderError
        d = json.loads(prompt)
        task = "diagnose" if "misconceptions" in d else "parse" if ("lines" in d and "variables" in d) else "formalise"
        t0 = time.time()
        payload, meta = self.client.ask(f"checker-pilot-{task}", system, prompt, "checker-pilot-" + self.client.version)
        if payload is None:
            raise ProviderError(str(meta.get("error") or "no JSON object in the reply"))
        rec = CURRENT.get()
        if rec is not None:
            rec.append({"task": task, "model": self.model, "resolved_model": meta.get("snapshot"),
                        "input_tokens": meta.get("input_tokens", 0), "output_tokens": meta.get("output_tokens", 0),
                        "usd": meta.get("usd"), "cached": bool(meta.get("cached")), "seconds": round(time.time() - t0, 2)})
        return ModelResponse(payload, usage=ModelUsage(model=self.model, resolved_model=str(meta.get("snapshot") or ""),
                                                       input_tokens=int(meta.get("input_tokens", 0)),
                                                       output_tokens=int(meta.get("output_tokens", 0))))


class Faulty:
    """Fault injection (no model call, no cost): a timeout or a malformed reply."""
    name = "faulty"

    def __init__(self, model: str, mode: str):
        self.model, self.mode = model, mode

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        from engine.providers.base import ModelResponse, ProviderError
        if self.mode == "timeout":
            raise TimeoutError("simulated timeout")
        if self.mode == "provider":
            raise ProviderError("simulated provider error")
        return ModelResponse(["not", "an", "object"])          # malformed: a JSON list, not an object


def build_app(tmp: Path):
    os.environ.setdefault("PREPZY_AUTH_SECRET", "p" * 32)
    from fastapi.testclient import TestClient
    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    from prepzy_check.flags import Flags
    from prepzy_check.plugins import ScriptedLLM, TranscriptReader
    from prepzy_check.skill_profile import ProfileStore
    db = Store(":memory:")
    app = create_app(llm=ScriptedLLM({"steps": [], "concept_tags": []}), reader=TranscriptReader(), db=db,
                     serve_web=False, store=ProfileStore(tmp / "p", b"profile-secret-for-the-checker-pilot"))
    app.state.checker.resolver = None            # an off-bank question is never extracted to a key: v2 judges it
    flags = Flags(db)
    for pct in (5, 25, 100):                      # throwaway test database only
        flags.update({"checker_v2": {"on": True, "percent": pct}}, "pilot")
    return TestClient(app), db, app


def new_student(client, db, i: int):
    r = client.post("/v1/auth/signup", json={"email": f"pilot{i}@example.test", "password": "CorrectHorse9!",
                                              "birth_year": 1990, "accept_terms": True})
    assert r.status_code == 200, r.text
    sid = r.json()["student_id"]
    with db.tx() as c:
        c.execute("INSERT INTO subscriptions(student, plan, status, provider, current_period_end) VALUES "
                  "(?, 'pass_month', 'active', 'stripe', '2099-01-01T00:00:00+00:00')", (sid,))
    return sid, {"Authorization": "Bearer " + r.json()["token"]}


def run_item(client, headers, row: dict, key: str) -> dict:
    log: list = []
    token = CURRENT.set(log)
    t0 = time.time()
    try:
        r = client.post("/v1/check", headers=headers, json={"cartridge": row["cartridge"], "question_text": row["question"],
                                                            "working": "\n".join(row["lines"]), "attempt_key": key})
    finally:
        CURRENT.reset(token)
    out = {"id": row["id"], "exam": row["exam"], "skill": row["skill"], "style": row["style"], "label": row["label"],
           "http": r.status_code, "seconds": round(time.time() - t0, 1), "calls": log}
    if r.status_code != 200:
        out["error"] = r.text[:300]
        return out
    j = r.json()
    v2 = j.get("v2")
    fw = j.get("first_wrong_step") or {}
    out.update({"verdict": j["verdict"], "by_v2": bool(v2), "first_wrong_line": fw.get("line_number"),
                "reason": next((t for t in j.get("decision_trace", []) if "checker v2" in t), None),
                "v2": v2, "headline": j.get("headline")})
    return out


def summarise(items: list[dict], cost: Decimal, config: str, models: tuple) -> dict:
    ok = [i for i in items if i["http"] == 200]
    judged = [i for i in ok if i["verdict"] in ("correct", "incorrect")]
    wrong = [i for i in judged if i["verdict"] == "correct" and i["label"]["verdict"] != "correct"]
    alarms = [i for i in judged if i["verdict"] == "incorrect" and i["label"]["verdict"] == "correct"]
    j_inc = [i for i in judged if i["label"]["verdict"] == "incorrect" and i["verdict"] == "incorrect"]
    j_cor = [i for i in judged if i["label"]["verdict"] == "correct"]
    loc_n = [i for i in j_inc if i["label"].get("first_wrong_line")]
    inc_all = [i for i in ok if i["label"]["verdict"] == "incorrect" and i["label"].get("first_wrong_line")]
    named = [i for i in j_inc if (i.get("v2") or {}).get("possible_misconception")]
    diag_n = [i for i in j_inc if i["label"].get("misconception")]
    flagged = [i for i in j_inc if i["first_wrong_line"]]
    failures = [c for i in ok for c in ((i.get("v2") or {}).get("validation_failures") or [])]
    models_seen = Counter((c.get("role"), c.get("model"), c.get("resolved_model")) for i in ok
                          for c in ((i.get("v2") or {}).get("models") or []))
    versions = Counter(((i.get("v2") or {}).get("version"), (i.get("v2") or {}).get("prompt_version")) for i in ok
                       if i.get("v2"))
    n = len(items)

    def by(key):
        g: dict = defaultdict(list)
        for i in ok:
            g[key(i)].append(i)
        out = {}
        for k, v in sorted(g.items()):
            jj = [x for x in v if x["verdict"] in ("correct", "incorrect")]
            out[str(k)] = {"n": len(v), "coverage": rate(len(jj), len(v)),
                           "wrong_verdicts": sum(1 for x in jj if x["verdict"] == "correct" and x["label"]["verdict"] != "correct"),
                           "false_alarms": sum(1 for x in jj if x["verdict"] == "incorrect" and x["label"]["verdict"] == "correct")}
        return out
    return {
        "config": config, "primary": models[0], "second": models[1], "items": n, "http_errors": n - len(ok),
        "judged": rate(len(judged), len(ok)), "abstained": rate(len(ok) - len(judged), len(ok)),
        "wrong_verdicts": rate(len(wrong), len([i for i in judged if i["label"]["verdict"] != "correct"])),
        "false_alarms": rate(len(alarms), len(j_cor)),
        "gate_zero_error_bar_met": not wrong and not alarms and not any(i["http"] != 200 for i in items),
        "localisation_of_judged_wrong": rate(sum(1 for i in loc_n if i["first_wrong_line"] == i["label"]["first_wrong_line"]), len(loc_n)),
        "localisation_of_all_wrong": rate(sum(1 for i in loc_n if i["first_wrong_line"] == i["label"]["first_wrong_line"]), len(inc_all)),
        "line_named_is_not_the_labelled_line": rate(sum(1 for i in flagged if i["first_wrong_line"] != i["label"].get("first_wrong_line")), len(flagged)),
        "misconception_named": len(named), "misconception_named_correctly": rate(
            sum(1 for i in named if i["v2"]["possible_misconception"]["id"] == i["label"].get("misconception")), len(named)),
        "labelled_misconceptions_found": rate(sum(1 for i in diag_n if (i.get("v2") or {}).get("possible_misconception") and
                                                  i["v2"]["possible_misconception"]["id"] == i["label"].get("misconception")), len(diag_n)),
        "validation_failures": dict(Counter(c.get("failure") for c in failures)),
        "models_seen_(role, requested, resolved)": [list(k) + [v] for k, v in models_seen.items()],
        "versions_seen_(checker, prompt)": [list(k) + [v] for k, v in versions.items()],
        "cost_usd": str(cost), "cost_per_item_usd": str((cost / n).quantize(Decimal("0.00001"))) if n else None,
        "cost_per_judged_check_usd": str((cost / len(judged)).quantize(Decimal("0.00001"))) if judged else None,
        "by_exam": by(lambda i: i["exam"]), "by_label": by(lambda i: i["label"]["verdict"]),
        "by_style_unfamiliar": by(lambda i: "unfamiliar solution" if ("unconventional" in i["style"] or "skipped" in i["style"]) else "standard"),
        "abstention_reasons": dict(Counter((i.get("reason") or "").split(": ")[-1] for i in ok if i["verdict"] not in ("correct", "incorrect"))),
        "wrong_verdict_ids": [i["id"] for i in wrong], "false_alarm_ids": [i["id"] for i in alarms],
    }


def fault_pass(client, db, rows: list[dict], app, models) -> list[dict]:
    """A timeout, a provider error and a malformed reply, through /v1/check: each must abstain (never correct or
    incorrect), cost nothing and leave no learning evidence."""
    sid, h = new_student(client, db, 999)
    out = []
    for mode in ("timeout", "provider", "malformed"):
        app.state.checker.v2_models = (Faulty(models[0], mode), Faulty(models[1], mode), None)
        r = run_item(client, h, rows[0], f"fault-{mode}-0001")
        out.append({"mode": mode, "http": r["http"], "verdict": r.get("verdict"), "by_v2": r.get("by_v2"),
                    "abstained_safely": r["http"] == 200 and r.get("verdict") not in ("correct", "incorrect") and not r.get("by_v2")})
    out.append({"evidence_rows_written": db.one("SELECT COUNT(*) n FROM offbank_evidence WHERE student=?", (sid,))["n"]})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", choices=sorted(CONFIGS), default="mini+nano")
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--seed", type=int, default=20261117)
    ap.add_argument("--cap-usd", default="5", help="this run's cap; the pilot's total is also held to --pilot-cap-usd")
    ap.add_argument("--pilot-cap-usd", default="10")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default=None)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ledger", default=str(LEDGER), help="spend ledger (pilot 2: spend_checker_pilot2.jsonl)")
    ap.add_argument("--cache", default=str(CACHE), help="reply cache dir (a fresh one makes cost real)")
    ap.add_argument("--disjoint-from-seed", type=int, help="exclude the rows the sample of this seed picks")
    a = ap.parse_args(argv)
    ledger_path, cache_path = Path(a.ledger), Path(a.cache)
    from prepzy_check import family_gen as fg
    from prepzy_check import checker_v2
    models = CONFIGS[a.config]
    for m, pr in PRICES.items():
        fg.PRICES[m] = tuple(Decimal(x) for x in pr)
        fg.MAX_OUT.setdefault(m, 6000)
    spent_before = sum((Decimal(str(json.loads(x)["usd"])) for x in ledger_path.read_text(encoding="utf-8").splitlines()), Decimal(0)) \
        if ledger_path.exists() else Decimal(0)
    left = Decimal(a.pilot_cap_usd) - spent_before
    if left <= 0:
        raise SystemExit(f"the pilot has spent US${spent_before} of its US${a.pilot_cap_usd} cap")
    spend = fg.Spend(min(Decimal(a.cap_usd), left), ledger_path)
    clients = {m: fg.Client(m, spend, cache_path) for m in set(models)}
    for c in clients.values():
        c.version = checker_v2.VERSION
    pool = load_rows()
    if a.disjoint_from_seed is not None:
        used = {r["id"] for r in sample(pool, a.n, a.disjoint_from_seed)}
        pool = [r for r in pool if r["id"] not in used]
    rows = sample(pool, a.n, a.seed)[:a.limit] if a.limit else sample(pool, a.n, a.seed)
    tmp = Path(tempfile.mkdtemp(prefix="pilot-"))
    client, db, app = build_app(tmp)
    app.state.checker.v2_models = (Provider(models[0], clients[models[0]]), Provider(models[1], clients[models[1]]), None)
    students = {}
    items: list[dict] = [None] * len(rows)                    # type: ignore[list-item]

    def work(idx: int) -> None:
        if idx // 20 not in students:                         # a student per 20 checks keeps each inside its daily allowance
            students.setdefault(idx // 20, new_student(client, db, idx // 20))
        sid, h = students[idx // 20]
        items[idx] = run_item(client, h, rows[idx], f"pilot-{a.config.replace('+', '_')}-{idx:04d}-{a.seed}")
    # create students up front on one thread (signup is not the thing being measured)
    for g in range((len(rows) + 19) // 20):
        students[g] = new_student(client, db, g)
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(work, range(len(rows))))
    cost = spend.spent
    summary = summarise(items, cost, a.config, models)
    summary["fault_injection"] = fault_pass(client, db, rows, app, models)
    summary["evidence_rows_written"] = db.one("SELECT COUNT(*) n FROM offbank_evidence")["n"]
    summary["mistake_records_suspected_only"] = db.one(
        "SELECT COUNT(*) n FROM mistakes WHERE evidence='suspected'")["n"], db.one(
        "SELECT COUNT(*) n FROM mistakes WHERE evidence!='suspected'")["n"]
    summary["pilot_ledger_total_usd"] = str(sum((Decimal(str(json.loads(x)["usd"])) for x in ledger_path.read_text(encoding="utf-8").splitlines()),
                                                Decimal(0))) if ledger_path.exists() else "0"
    out = Path(a.out or ROOT / "reports" / "checker_eval" / f"pilot_{a.config.replace('+', '_')}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    Path(str(out) + "_items.jsonl").write_text("".join(json.dumps(i, default=str) + "\n" for i in items), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("by_exam", "by_label", "by_style_unfamiliar")}, indent=1,
                     default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
