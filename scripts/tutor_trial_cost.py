"""Cost model for the one-time tutor trial (docs/64_TUTOR_TRIAL.md). No model is called.

Input tokens are MEASURED: the real tutor prompt (system text plus the JSON the tutor sends) is built by the real
ExamTutor from real wrong attempts on the live SAT Math, GRE Quant and GMAT Quant banks and counted with the repo's own
estimator (ai_cost.estimate_tokens, 4 characters per token, the same one the budget reservation uses). Output tokens
are an ASSUMPTION (no tutor traffic from a real model exists in this repository): a typical reply and the hard ceiling.
Prices are ai_cost.DEFAULT_PRICES (vendor list prices recorded for this release, marked [CONFIRM] in that file).

    PYTHONPATH=src:. python scripts/tutor_trial_cost.py            # writes reports/round5/tutor_trial_cost.json
"""
from __future__ import annotations

import json
import os
import statistics
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "round5" / "tutor_trial_cost.json"
PER_EXAM = 12
TYPICAL_OUT = 150          # assumption: a short Socratic reply as {"message": ..., "final_answer": null}
CEILING_OUT = 700          # exam_tutor.respond max_tokens today
TRIAL_OUT_CAP = 350        # the per-interaction cap proposed for the trial
MODELS = ("gpt-4.1-mini-2025-04-14", "gpt-5.4-mini-2026-03-17", "gpt-4.1-2025-04-14", "gpt-5.4-2026-03-05",
          "claude-haiku-4-5-20251001", "claude-sonnet-4-5-20250929")


def measure() -> dict:
    os.environ.setdefault("PREPZY_AUTH_SECRET", "t" * 32)
    os.environ.setdefault("PREPZY_REQUIRE_TERMS", "0")
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT))
    from fastapi.testclient import TestClient
    from doubt_solver_app.exam_tutor import ExamTutor
    from prepzy_check import ai_cost
    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    from prepzy_check.plugins import ScriptedLLM

    reply = {"message": "Let's start from the step where the quantity changed. What does the question say is being "
                        "compared, and which operation did you use first? " * 2, "final_answer": None}
    db = Store(":memory:")
    model = ScriptedLLM(reply)
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(model)))
    s = client.post("/v1/auth/signup", json={"email": "cost@example.test", "password": "longpass123",
                                             "birth_year": 1990}).json()
    h = {"Authorization": "Bearer " + s["token"]}
    from datetime import datetime, timedelta, timezone
    with db.tx() as c:
        c.execute("INSERT INTO subscriptions(student, plan, status, current_period_end) VALUES (?,?,?,?)",
                  (s["student_id"], "pass_month", "active", (datetime.now(timezone.utc) + timedelta(days=9)).isoformat()))
    rows = {}
    for cid in ("sat_math", "gre_quant", "gmat_quant"):
        cart = client.app.state.cartridges[cid]
        qs = [q for q in cart.questions.values()
              if q.answer_format in {"multiple_choice_one", "multiple_choice"} and q.choices
              and len(q.correct_choices) == 1][: PER_EXAM * 7: 7]
        t1, t2 = [], []
        for q in qs[:PER_EXAM]:
            sess = client.post("/v1/practice/sessions", headers=h, json={"cartridge": cid, "length": 1}).json()["session_id"]
            with db.tx() as c:
                c.execute("UPDATE sessions SET items=? WHERE id=?", (json.dumps([q.id]), sess))
            item = client.get(f"/v1/practice/sessions/{sess}/next", headers=h).json()["item"]
            wrong = next(k for k in q.choices if k not in q.correct_choices)
            att = client.post(f"/v1/practice/sessions/{sess}/answer", headers=h,
                              json={"item_id": item["id"], "response": wrong}).json()["attempt_id"]
            with db.tx() as c:
                c.execute("DELETE FROM usage WHERE kind='tutor'")   # the paid daily cap is not what is measured
            n0 = len(model.calls)
            st = client.post("/v1/tutor/start", headers=h, json={"attempt_id": att}).json()
            assert len(model.calls) > n0, st
            call = model.calls[n0]
            t1.append(ai_cost.estimate_tokens(call["system"]) + ai_cost.estimate_tokens(call["prompt"]))
            client.post(f"/v1/tutor/{st['thread_id']}/message", headers=h, json={"message": "Why is that step wrong?"})
            call = model.calls[n0 + 1]
            t2.append(ai_cost.estimate_tokens(call["system"]) + ai_cost.estimate_tokens(call["prompt"]))
        rows[cid] = {"n": len(t1), "turn1_input_tokens": {"mean": round(statistics.fmean(t1)), "max": max(t1)},
                     "turn2_input_tokens": {"mean": round(statistics.fmean(t2)), "max": max(t2)}}
    allt1 = [r["turn1_input_tokens"]["mean"] for r in rows.values()]
    allmax = [r["turn1_input_tokens"]["max"] for r in rows.values()]
    return {"by_exam": rows, "turn1_input_mean": round(statistics.fmean(allt1)), "turn1_input_max": max(allmax)}


def cost(model: str, tin: int, tout: int) -> Decimal:
    from prepzy_check import ai_cost
    p = ai_cost.DEFAULT_PRICES[model]
    return (Decimal(tin) * Decimal(p[0]) + Decimal(tout) * Decimal(p[1])) / Decimal(1_000_000)


def main() -> None:
    m = measure()
    tin_mean, tin_max = m["turn1_input_mean"], m["turn1_input_max"]
    table = {}
    for model in MODELS:
        table[model] = {
            "typical_usd": float(round(cost(model, tin_mean, TYPICAL_OUT), 6)),
            "ceiling_usd": float(round(cost(model, tin_max, TRIAL_OUT_CAP), 6)),
            "old_ceiling_usd": float(round(cost(model, tin_max, CEILING_OUT), 6)),
        }
    rep = {"method": "input tokens measured from the real tutor prompt (4 chars per token, ai_cost.estimate_tokens); "
                     "output tokens assumed; prices are ai_cost.DEFAULT_PRICES [CONFIRM]",
           "assumptions": {"typical_output_tokens": TYPICAL_OUT, "current_max_tokens": CEILING_OUT,
                           "trial_max_tokens": TRIAL_OUT_CAP},
           "measured": m, "cost_per_trial_usd": table}
    OUT.write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
