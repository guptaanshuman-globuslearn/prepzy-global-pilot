"""Canary (backlog section 9): one fixed bank question per open exam, checked end to end as typed working, hourly.

For every exam in catalog.LIVE the canary checks two pieces of working on its fixed question, code only (no model):
  right   the item's own worked solution        -> must be "correct", with no line marked wrong
  wrong   the solution with a trap's answer     -> must be "incorrect"
Anything else (a wrong verdict, a false alarm, an abstention, the question missing from the served bank or an open
exam with no canary question) fails the canary.

    GET /canary          `Authorization: Bearer $PREPZY_METRICS_TOKEN` (404 when no token is set, 401 without it).
                         200 {"ok": true, ...} or 503 {"ok": false, ...}. Runs against the cartridges this process
                         serves. No student data, no working beyond the bank's own solution, nothing stored.
    scripts/canary.py    the same from the command line (exit 0 / 1), locally or against a running server (--url).
"""

from __future__ import annotations

import hmac
import os
import threading

from fastapi import Request
from fastapi.responses import JSONResponse

from prepzy_check.catalog import LIVE
from prepzy_check.checker import Checker, CheckRequest
from prepzy_check.golden import GoldenCase, score

# Fixed, hand-picked seed items (simple, stable, verified keys with a curated trap). Change only with a reason.
CANARY = {"sat_math": "sat-alg-001", "gre_quant": "gre-alg-002", "gmat_quant": "gmat-ari-002"}


def _cases(cid: str, q) -> list[GoldenCase]:
    trap = q.traps[0]
    if q.choices:
        wrong = list(q.solution)
        if wrong and wrong[-1].strip().lower().startswith("answer"):
            wrong[-1] = f"Answer: {trap.answer}"
        else:
            wrong.append(f"Answer: {trap.answer}")
    else:
        wrong = [ln for ln in q.solution if not ln.strip().lower().startswith("answer")] + [f"Answer: {trap.answer}"]
    base = dict(cartridge=cid, question_id=q.id, key=dict(q.answer))
    return [GoldenCase(id=f"canary:{q.id}:right", kind="right", lines=list(q.solution), expect="correct", **base),
            GoldenCase(id=f"canary:{q.id}:wrong", kind="wrong", lines=wrong, expect="incorrect",
                       first_wrong_line=len(wrong), **base)]


def run(cartridges: dict, checker: Checker | None = None, exams=LIVE) -> dict:
    checker = checker or Checker(cartridges)          # code only: never a model call
    out: dict = {"ok": True, "exams": {}}
    for cid in exams:
        row: dict = {"question": CANARY.get(cid), "ok": False}
        out["exams"][cid] = row
        cart = cartridges.get(cid)
        q = cart.questions.get(CANARY[cid]) if cart is not None and cid in CANARY else None
        if q is None:
            row["problem"] = "no canary question for this exam" if cid not in CANARY else \
                "canary question is not in the served bank"
            out["ok"] = False
            continue
        if not q.solution or not q.traps:
            row["problem"] = "canary question has no solution or trap"
            out["ok"] = False
            continue
        problems = []
        for case in _cases(cid, q):
            try:
                result = checker.check(CheckRequest(cartridge=cid, question_id=q.id,
                                                    working_text="\n".join(case.lines)))
                status, detail = score(case, result)
                row[case.kind] = result.verdict
            except Exception as exc:                  # a crash is a failed canary, never a 500 with a stack
                status, detail = "error", type(exc).__name__
                row[case.kind] = "error"
            if status != "ok":
                problems.append(f"{case.kind}: {status} {detail}".strip())
        row["ok"] = not problems
        if problems:
            row["problem"] = "; ".join(problems)
            out["ok"] = False
    return out


def install_route(app, env=None) -> None:
    env = env if env is not None else os.environ
    lock = threading.Lock()
    cache: dict = {}

    @app.get("/canary", include_in_schema=False)
    def canary(request: Request):
        token = (env.get("PREPZY_METRICS_TOKEN") or "").strip()
        if not token:
            return JSONResponse({"detail": "not found", "code": "not_found"}, status_code=404)
        supplied = request.headers.get("authorization", "")
        if not (supplied.startswith("Bearer ") and hmac.compare_digest(supplied[7:].encode(), token.encode())):
            return JSONResponse({"detail": "metrics token required", "code": "unauthorized"}, status_code=401,
                                headers={"WWW-Authenticate": 'Bearer realm="metrics"'})
        cartridges = getattr(request.app.state, "cartridges", None) or {}
        with lock:
            if cache.get("src") is not cartridges:
                cache.update(src=cartridges, checker=Checker(cartridges))
            body = run(cartridges, cache["checker"])
        return JSONResponse(body, status_code=200 if body["ok"] else 503, headers={"Cache-Control": "no-store"})
