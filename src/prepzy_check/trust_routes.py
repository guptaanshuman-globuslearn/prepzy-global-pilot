"""Routes for "Report a problem" (reports.py) and the admin triage endpoints. No model is called here.

Admin routes use the same style as /metrics: header `X-Admin-Token` compared in constant time with the
env var PREPZY_ADMIN_TOKEN. With the env var unset the admin routes answer 404, so they do not exist by
default; with it set, a missing or wrong token is 401.
"""

from __future__ import annotations

import hmac
import os
from typing import Callable

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from prepzy_check.reports import NOTE_MAX, REASONS, ItemReports, ReportError


class ReportBody(BaseModel):
    cartridge: str = Field(min_length=1, max_length=80)
    item_id: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=40)
    note: str | None = Field(default=None, max_length=NOTE_MAX)


class ResolveBody(BaseModel):
    cartridge: str = Field(min_length=1, max_length=80)
    item_id: str = Field(min_length=1, max_length=120)
    decision: str = Field(min_length=1, max_length=40)
    actor: str = Field(default="admin", max_length=32)
    detail: str = Field(default="", max_length=500)


def build_trust_router(reports: ItemReports, student_of: Callable[[str | None], str],
                       exam_running: Callable[[str], bool],
                       env: dict | None = None) -> APIRouter:
    r = APIRouter()
    environ = env if env is not None else os.environ

    def fail(exc: ReportError) -> HTTPException:
        return HTTPException(status_code=exc.status, detail=exc.message)

    def admin_gate(token: str | None) -> None:
        expected = (environ.get("PREPZY_ADMIN_TOKEN") or "").strip()
        if not expected:
            raise HTTPException(status_code=404, detail="not found")
        if not token or not hmac.compare_digest(token.encode(), expected.encode()):
            raise HTTPException(status_code=401, detail="admin token required")

    @r.get("/v1/items/report/reasons")
    def reasons() -> dict:
        return {"reasons": [{"id": k, "label": v} for k, v in REASONS.items()], "note_max": NOTE_MAX}

    @r.post("/v1/items/report")
    def report(body: ReportBody, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        if exam_running(s):
            raise HTTPException(status_code=409, detail="Reporting is switched off while a timed section is "
                                "running. Report it in the review afterwards.")
        try:
            reports.report(s, body.cartridge, body.item_id, body.reason, body.note)
        except ReportError as exc:
            raise fail(exc) from exc
        return {"ok": True, "status": "received", "message": "Thanks. A person will review this question."}

    @r.get("/v1/admin/reports")
    def admin_queue(status: str = "open", x_admin_token: str | None = Header(default=None)) -> dict:
        admin_gate(x_admin_token)
        try:
            return {"items": reports.queue(status)}
        except ReportError as exc:
            raise fail(exc) from exc

    @r.post("/v1/admin/reports/resolve")
    def admin_resolve(body: ResolveBody, x_admin_token: str | None = Header(default=None)) -> dict:
        admin_gate(x_admin_token)
        try:
            return reports.resolve(body.cartridge, body.item_id, body.decision, body.actor, body.detail)
        except ReportError as exc:
            raise fail(exc) from exc

    @r.get("/v1/admin/reports/audit")
    def admin_audit(cartridge: str, item_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
        admin_gate(x_admin_token)
        return {"audit": reports.audit(cartridge, item_id)}

    return r
