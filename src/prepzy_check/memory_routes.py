"""Routes for the learning memory (memory.py).

/v1/memory*                 the signed-in student's own data, computed by code; no model.
/v1/admin/north-star        aggregate counts only, behind PREPZY_ADMIN_TOKEN (404 when unset).
"""
from __future__ import annotations

import hmac
import os
from typing import Callable

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field



class WeeklyEmailBody(BaseModel):
    weekly_email: bool


class ResetBody(BaseModel):
    confirm: str = Field(max_length=20)


class TokenBody(BaseModel):
    token: str = Field(min_length=8, max_length=200)


def build_memory_router(memory, notes, store, student_of: Callable[[str | None], str],
                        env: dict | None = None, personal=None, profiles=None) -> APIRouter:
    r = APIRouter()
    environ = env if env is not None else os.environ

    @r.get("/v1/memory")
    def memory_view(authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        out = memory.timeline(s)
        out["north_star"] = memory.north_star(s)
        return out

    @r.get("/v1/memory/weekly")
    def memory_weekly(authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        rep = memory.weekly_report(s)
        try:
            memory.notify_weekly(s, notes)             # once per week; preferences enforced inside
        except Exception:                               # the report itself must never fail on this
            pass
        rep["email"] = memory.email_pref(s)
        return rep

    @r.put("/v1/memory/weekly/email")
    def memory_weekly_email(body: WeeklyEmailBody, authorization: str | None = Header(default=None)) -> dict:
        return memory.set_email_pref(student_of(authorization), body.weekly_email)

    @r.post("/v1/memory/weekly/unsubscribe")
    def memory_weekly_unsubscribe(body: TokenBody) -> dict:
        if not memory.unsubscribe(body.token):
            raise HTTPException(status_code=400, detail="that link is not valid")
        return {"ok": True, "message": "Weekly emails are off. You can turn them back on in Settings."}

    @r.get("/v1/memory/patterns")
    def memory_patterns(tz_minutes: int = Query(default=0, ge=-720, le=840),
                        authorization: str | None = Header(default=None)) -> dict:
        return memory.patterns(student_of(authorization), tz_minutes)

    # backlog section 5 (personal.py): the student's own data only, computed by code
    @r.get("/v1/memory/insights")
    def memory_insights(authorization: str | None = Header(default=None)) -> dict:
        if personal is None:
            raise HTTPException(status_code=404, detail="not found")
        return personal.insights(student_of(authorization))

    @r.get("/v1/memory/remembered")
    def memory_remembered(authorization: str | None = Header(default=None)) -> dict:
        if personal is None:
            raise HTTPException(status_code=404, detail="not found")
        return personal.remembered(student_of(authorization))

    @r.post("/v1/memory/reset")
    def memory_reset(body: ResetBody, authorization: str | None = Header(default=None)) -> dict:
        from prepzy_check.personal import FLAG_RESET
        s = student_of(authorization)
        if personal is None or not personal.flag_on(FLAG_RESET, s):
            raise HTTPException(status_code=403, detail="Resetting what Prepzy remembers is not switched on yet.")
        if body.confirm != "RESET":
            raise HTTPException(status_code=422, detail="confirm the reset first")
        return personal.reset(s, profiles)

    @r.get("/v1/admin/north-star")
    def admin_north_star(x_admin_token: str | None = Header(default=None)) -> dict:
        expected = (environ.get("PREPZY_ADMIN_TOKEN") or "").strip()
        if not expected:
            raise HTTPException(status_code=404, detail="not found")
        if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), expected.encode()):
            raise HTTPException(status_code=401, detail="admin token required")
        return memory.north_star(None)

    return r
