"""CMS route for the question-gates audit (backlog 3.1; logic and CLI in question_gates.py).

GET /v1/cms/question-gates?cartridge=ID[&gate=g3_distractors]
    Staff with content.view on the exam. Read-only: the committed report (reports/question_gates/) for one open exam,
    and up to MAX_ROWS flagged item ids for one gate. Every view is audited. Nothing here changes an item or serving.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Request

from prepzy_check import question_gates
from prepzy_check.errors import ApiError

MAX_ROWS = 100


def build_cms_gate_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms")

    @r.get("/question-gates")
    def gates(request: Request, cartridge: str = "", gate: str = "") -> dict:
        staff = ctx.auth.require(request, "content.view")
        if cartridge not in question_gates.OPEN or not staff.can("content.view", cartridge):
            raise ApiError(404, "not_found", "no question-gates report for this exam")
        if gate and gate not in question_gates.GATES:
            raise ApiError(422, "invalid_input", "unknown gate")
        summary = question_gates.load_summary(cartridge)
        if summary is None:
            raise ApiError(404, "not_found", "the report has not been generated for this exam")
        rows: list[dict] = []
        if gate:
            path = question_gates.ROOT / "reports" / "question_gates" / f"{cartridge}.flags.ndjson"
            for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
                row = json.loads(line)
                if gate in row.get("flags", {}):
                    rows.append({"id": row["id"], "skill": row.get("skill"), "difficulty": row.get("difficulty"),
                                 "detail": row["flags"][gate]})
                    if len(rows) >= MAX_ROWS:
                        break
        ctx.auth.audit(staff.id, "question_gates.view", cartridge, "", f"gate {gate}" if gate else "summary")
        return {"cartridge": cartridge, "summary": summary, "gate": gate or None, "flagged": rows,
                "max_rows": MAX_ROWS, "how": "python -m prepzy_check.question_gates --exam all --out reports/question_gates/"}

    return r
