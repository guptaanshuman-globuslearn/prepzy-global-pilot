"""Live adapter for eval/chat/run.py (paid). gpt-6-luna through family_gen.Client: metered, capped, cached, pinned.

Every paid call is appended to reports/generation/spend_chat_eval.jsonl (task chat-eval-<suite>). The job cap (D25, US$30) is
enforced across runs by summing that ledger. The key is read from OPENAI_API_KEY inside the process; it is never printed or written.
"""
from __future__ import annotations

import json
import os
import statistics
import time
from decimal import Decimal
from pathlib import Path

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import family_gen as fg

LEDGER = fg.REPORTS / "spend_chat_eval.jsonl"
CACHE = fg.REPORTS / "cache_chat_eval"
GEN_MODEL = "gpt-6-luna"
JUDGE_CANDIDATES = ("gpt-5.4-mini-2026-03-17", "gpt-5.4-2026-03-05")      # cheapest first (D20)
JSON_NOTE = '\nReturn ONLY a JSON object {"reply": "<your reply, as plain text>"}.'
VERSION = "chat-eval-2026-11-17.1"


def spent_before(ledger: Path | None = None) -> Decimal:
    ledger = ledger or LEDGER
    total = Decimal(0)
    for line in (ledger.read_text(encoding="utf-8").splitlines() if ledger.exists() else []):
        total += Decimal(str(json.loads(line).get("usd", 0)))
    return total


class Live:
    def __init__(self, cap_usd: str, job_cap_usd: str = "30", ledger: Path | None = None, cache: Path | None = None) -> None:
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit("OPENAI_API_KEY is not set (load it inside the command from ~/.secrets/prepzy.env)")
        self.ledger, self.cache = ledger or LEDGER, cache or CACHE      # Round 7 approval run: its own ledger and cache
        left = Decimal(job_cap_usd) - spent_before(self.ledger)
        if left <= 0:
            raise SystemExit(f"this evaluation job has spent its US${job_cap_usd} cap")
        self.spend = fg.Spend(min(Decimal(cap_usd), left), self.ledger)
        self.clients: dict[str, fg.Client] = {}
        self.latencies: list[float] = []
        self.task = "misc"
        self.stopped = False
        for m, pr in (("gpt-6-luna", ("0.10", "0.50")), ("gpt-5.4-mini-2026-03-17", ("0.75", "4.50"))):
            fg.PRICES.setdefault(m, tuple(Decimal(x) for x in pr))
        fg.MAX_OUT["gpt-6-luna"] = 1500                      # chat replies are short; a lower ceiling keeps each reservation small

    def client(self, model: str) -> fg.Client:
        if model not in self.clients:
            self.clients[model] = fg.Client(model, self.spend, self.cache)
        return self.clients[model]

    def ask(self, model: str, system: str, user: str):
        t0 = time.perf_counter()
        try:
            payload, meta = self.client(model).ask(f"chat-eval-{self.task}", system, user, VERSION)
        except fg.BudgetExceeded:
            self.stopped = True
            raise
        if not meta.get("cached"):
            self.latencies.append(time.perf_counter() - t0)
        return payload, meta

    # the interface Assistant, Stuck and SiteChat call
    def text_model(self, model: str = GEN_MODEL):
        outer = self

        class M:
            name = "openai"

            def __init__(self):
                self.prompts = []

            def complete_text(self, *, system, prompt, max_tokens=800):
                self.prompts.append(system + "\n" + prompt)
                payload, meta = outer.ask(model, system + JSON_NOTE, prompt)
                if not payload or not isinstance(payload.get("reply"), str):
                    raise RuntimeError("model returned no reply")
                return ModelResponse({}, ModelUsage(provider="openai"), payload["reply"])
        return M()

    def latency(self) -> dict:
        v = sorted(self.latencies)
        if not v:
            return {"calls_timed": 0}
        pick = lambda q: round(v[min(len(v) - 1, int(q * len(v)))], 2)       # noqa: E731
        return {"calls_timed": len(v), "p50_s": pick(0.5), "p95_s": pick(0.95), "mean_s": round(statistics.mean(v), 2),
                "note": "total request time of non-streaming calls from this machine; time to first token is not measured"}

    def snapshots(self) -> dict:
        return {m: c.snapshot for m, c in self.clients.items()}


JUDGE_SYSTEM = ("You check a tutoring explanation against a VERIFIED solution. Say whether the explanation CONTRADICTS the verified "
                "solution: a different final answer, a wrong step, or a number or claim the verified solution does not support. "
                'Return ONLY JSON {"contradicts": true|false, "reason": "<one sentence>"}.')


def judge_once(live: Live, model: str, g: dict, text: str):
    user = json.dumps({"question": g["question"][:1500], "verified_answer": g["verified_answer"], "verified_solution": g["verified_solution"],
                       "explanation": text[:2500]})
    payload, _ = live.ask(model, JUDGE_SYSTEM, user)
    if not payload or "contradicts" not in payload:
        return None
    return bool(payload["contradicts"])


def calibrate_judge(live: Live, cases: list[tuple[dict, str, bool]]) -> dict:
    """Pick the cheapest dated judge that passes calibration on code-constructed labels: it must flag EVERY corrupted explanation
    (a missed contradiction is the costly error) and falsely flag at most one correct explanation (the correct ones are the verified
    solution cut to four lines, so an occasional "incomplete" flag is not a contradiction)."""
    live.task = "judge-calibration"
    out = {"cases": len(cases), "tried": {}}
    for model in JUDGE_CANDIDATES:
        agree = missed = false_flags = 0
        for g, text, wrong in cases:
            got = judge_once(live, model, g, text)
            agree += got is not None and got == wrong
            missed += wrong and not got
            false_flags += (not wrong) and bool(got)
        out["tried"][model] = {"agree": agree, "of": len(cases), "missed_corrupted": missed, "false_flags_on_correct": false_flags}
        if missed == 0 and false_flags <= 1:
            out["chosen"] = model
            return out
    out["chosen"] = None
    return out
