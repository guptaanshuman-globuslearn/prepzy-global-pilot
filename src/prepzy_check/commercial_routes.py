"""Routes for the student funnel and the commercial engine (Round 5, A5 and A6). Built by app_routes.build_router.

POST /v1/onboarding/demo-attempt  hand over the static demo's result once, after sign-up and consent (contract C2)
GET  /v1/upgrade/decision         the informed free-versus-paid screen: free, paid and not available yet (upgrade.py)
POST /v1/upgrade/prompt           may an upgrade prompt be shown now? Server-side limits; records it when shown
POST /v1/upgrade/prompt/dismiss   the student closed the last prompt (doubles the wait)
POST /v1/funnel/event             the few client events (demo steps, upgrade views), allow-listed, adults only
GET  /v1/admin/funnel             aggregate funnel and outcomes (admin token, small cells suppressed)
"""
from __future__ import annotations

import hmac
import os
from typing import Callable

from fastapi import APIRouter, Header, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from prepzy_check import catalog
from prepzy_check import demo_attempt as demo_mod
from prepzy_check.errors import ApiError
from prepzy_check.funnel_events import CLIENT_EVENTS, Funnel, FunnelError

class DemoAttemptBody(BaseModel):
    sample_id: str = Field(max_length=40)
    exam: str = Field(max_length=20)
    ran_at: str | None = Field(default=None, max_length=40)
    outcome: str = Field(max_length=20)
    first_wrong_line: int | None = None
    misconception_id: str | None = Field(default=None, max_length=80)
    anon_id: str | None = Field(default=None, max_length=32)


class FunnelBody(BaseModel):
    event: str = Field(min_length=1, max_length=30)
    props: dict[str, str | int] = Field(default_factory=dict, max_length=3)
    exam: str | None = Field(default=None, max_length=20)
    anon_id: str | None = Field(default=None, max_length=32)


def build_commercial_router(*, store, funnel: Funnel, upgrade, billing, accounts,
                            student_of: Callable[[str | None], str], env: dict | None = None) -> APIRouter:
    r = APIRouter()
    environ = env if env is not None else os.environ

    def plan_name(s: str) -> str:
        return billing.entitlement(s)["plan"]

    @r.post("/v1/onboarding/demo-attempt")
    def demo_attempt(body: DemoAttemptBody, authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        why = demo_mod.cleared(store, s)
        if why:
            raise ApiError(403, "consent_required", "the demo result is kept in your browser until the AI-processing "
                                                    "consent rules are met (" + why + ")")
        ids = demo_mod.pack_ids()
        if ids is None:                                        # fail closed: no verified pack, nothing is written
            raise ApiError(503, "demo_unavailable", "the demo hand-off is not available right now; nothing was saved")
        try:
            out = demo_mod.record(store, funnel, s, body.model_dump(), ids)
        except demo_mod.DemoAttemptError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from exc
        funnel.sync(s)
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

    @r.get("/v1/upgrade/decision")
    def decision(surface: str = Query(default="pricing", pattern="^(pricing|decision)$"),
                 exam: str | None = Query(default=None, max_length=20),
                 authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        funnel.sync(s)
        me = accounts.me(s)
        plan = plan_name(s)
        out = upgrade.decision(s, plan=plan, country=me.get("country"), exam=exam or me.get("exam"))
        if plan == "free":
            funnel.safe(s, "upgrade_view", {"surface": surface, "trigger": "manual"},
                        exam=exam if exam in catalog.LIVE else None)
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

    @r.post("/v1/upgrade/prompt")
    def prompt(authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        funnel.sync(s)
        out = upgrade.consider(s, plan=plan_name(s), country=accounts.me(s).get("country"))
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

    @r.post("/v1/upgrade/prompt/dismiss")
    def prompt_dismiss(authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        return JSONResponse({"dismissed": upgrade.dismiss(s)}, headers={"Cache-Control": "no-store"})

    @r.post("/v1/funnel/event", status_code=202)
    def client_event(body: FunnelBody, authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        try:
            recorded = funnel.record(s, body.event, body.props, exam=body.exam, anon_id=body.anon_id, client=True)
        except FunnelError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from exc
        return JSONResponse({"ok": True, "recorded": recorded, "allowed": sorted(CLIENT_EVENTS)},
                            status_code=202, headers={"Cache-Control": "no-store"})

    @r.get("/v1/admin/funnel")
    def admin_funnel(weeks: int = Query(default=12, ge=1, le=56), x_admin_token: str | None = Header(default=None)
                     ) -> JSONResponse:
        expected = (environ.get("PREPZY_ADMIN_TOKEN") or "").strip()
        if not expected:
            raise ApiError(404, "not_found", "not found")
        if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), expected.encode()):
            raise ApiError(401, "auth_required", "admin token required")
        return JSONResponse(funnel.report(weeks=weeks), headers={"Cache-Control": "no-store"})

    return r
