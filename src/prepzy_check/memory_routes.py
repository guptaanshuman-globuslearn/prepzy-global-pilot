"""Routes for the learning memory (memory.py) and "Ask Prepzy about this question" (assistant.py).

/v1/memory*                 the signed-in student's own data, computed by code; no model.
/v1/assistant/ask-question  after answering only, refused while a timed section runs. A model is
                            used only when the consent rule allows this student (consent.py) and
                            within the daily allowance and token budget (ai_cost.py); otherwise the
                            code-checked text is returned.
/v1/admin/north-star        aggregate counts only, behind PREPZY_ADMIN_TOKEN (404 when unset).
"""
from __future__ import annotations

import hmac
import json
import os
from typing import Callable

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from prepzy_check import assistant as assistant_mod
from prepzy_check import consent
from prepzy_check.errors import ApiError


class AskBody(BaseModel):
    cartridge: str = Field(min_length=1, max_length=60)
    item_id: str = Field(min_length=1, max_length=200)
    message: str | None = Field(default=None, max_length=2000)
    thread: str | None = Field(default=None, max_length=40)


class WeeklyEmailBody(BaseModel):
    weekly_email: bool


class ResetBody(BaseModel):
    confirm: str = Field(max_length=20)


class TokenBody(BaseModel):
    token: str = Field(min_length=8, max_length=200)


def build_memory_router(memory, helper, notes, store, student_of: Callable[[str | None], str],
                        plan_of: Callable[[str], str], env: dict | None = None, ai_cost=None,
                        personal=None, profiles=None) -> APIRouter:
    r = APIRouter()
    environ = env if env is not None else os.environ
    if ai_cost is None:
        from prepzy_check.ai_cost import AICost
        ai_cost = AICost(store)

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

    @r.post("/v1/assistant/ask-question")
    def ask_question(body: AskBody, authorization: str | None = Header(default=None)):
        s = student_of(authorization)
        consented = consent.student_status(store, s) == consent.ALLOWED
        use_ai = helper.ai_available and consented
        plan = plan_of(s)
        limit = assistant_mod.daily_limit(store, plan)
        try:
            # token budget, spend caps, usage and cost: the metered provider (ai_cost.py)
            with ai_cost.attribute(s, "ask_question", plan) as attr:
                thread, source, text, g = helper.ask_question(
                    s, body.cartridge, body.item_id, body.message, thread=body.thread, use_ai=use_ai,
                    daily_limit=limit)
        except assistant_mod.ExamRunning as exc:
            raise ApiError(409, "exam_running", str(exc)) from exc
        except assistant_mod.AssistantError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        refused = attr.refused or ("checked" if g.get("model_reply_discarded") else
                                   "allowance" if g.get("allowance_used") else None)
        meta = {"thread": thread, "source": source, "grounded": True,
                "history": (g["history"] or {}).get("summary"), "reply_id": helper.last_reply_id(s, thread),
                "ai_reason": assistant_mod.ai_reason(configured=helper.ai_available, consented=consented,
                                                     refused=refused, allowance_left=None, source=source)}

        def events():
            yield f"event: meta\ndata: {json.dumps(meta)}\n\n"
            for piece in assistant_mod.chunks(text):
                yield f"event: delta\ndata: {json.dumps({'text': piece})}\n\n"
            yield "event: done\ndata: {}\n\n"
        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    @r.get("/v1/admin/north-star")
    def admin_north_star(x_admin_token: str | None = Header(default=None)) -> dict:
        expected = (environ.get("PREPZY_ADMIN_TOKEN") or "").strip()
        if not expected:
            raise HTTPException(status_code=404, detail="not found")
        if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), expected.encode()):
            raise HTTPException(status_code=401, detail="admin token required")
        return memory.north_star(None)

    return r
