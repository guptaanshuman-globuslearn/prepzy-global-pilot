"""Routes for the student funnel and the commercial engine (Round 5, A5 and A6). Built by app_routes.build_router.

POST /v1/onboarding/demo-attempt  hand over the static demo's result once, after sign-up and consent (contract C2)
GET  /v1/upgrade/decision         the informed free-versus-paid screen: free, paid and not available yet (upgrade.py)
POST /v1/upgrade/prompt           may an upgrade prompt be shown now? Server-side limits; records it when shown
POST /v1/upgrade/prompt/dismiss   the student closed the last prompt (doubles the wait)
POST /v1/funnel/event             the few client events (demo steps, upgrade views), allow-listed, adults only
GET  /v1/tutor-trial/status       whether the one free tutor reply is available (tutor_trial.py), decided in code
POST /v1/tutor-trial              use it: one reply, idempotent, token-limited, spend-capped
GET  /v1/admin/funnel             aggregate funnel and outcomes (admin token, small cells suppressed)
"""
from __future__ import annotations

import hmac
import os
from typing import Callable

from fastapi import APIRouter, Header, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from prepzy_check import catalog, consent
from prepzy_check import demo_attempt as demo_mod
from prepzy_check.errors import ApiError
from prepzy_check.funnel_events import CLIENT_EVENTS, Funnel, FunnelError
from prepzy_check.tutor_trial import TrialRefused, TutorTrial, thread_id_for

# trial refusal reason -> (HTTP status, registered error code)
TRIAL_ERRORS = {"off": (501, "feature_off"), "paid": (409, "conflict"), "age_or_consent": (403, "consent_required"),
                "tutor_unavailable": (503, "tutor_not_configured"), "first_loop_not_done": (409, "conflict"),
                "used": (402, "paid_feature"), "daily_limit": (503, "model_unavailable"),
                "daily_spend": (503, "model_unavailable"), "ai_paused": (503, "model_unavailable"),
                "model_unavailable": (503, "model_unavailable"), "bad_key": (422, "invalid_input"),
                "too_long": (422, "invalid_input")}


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


class TrialBody(BaseModel):
    attempt_id: int = Field(ge=1)
    idempotency_key: str = Field(min_length=8, max_length=64)


def build_commercial_router(*, store, funnel: Funnel, upgrade, trial: TutorTrial, billing, accounts, tutor, ai_cost,
                            student_of: Callable[[str | None], str], verified_handoff, store_reply,
                            env: dict | None = None) -> APIRouter:
    r = APIRouter()
    environ = env if env is not None else os.environ

    def plan_name(s: str) -> str:
        return billing.entitlement(s)["plan"]

    def store_reply_for(student: str, attempt_id: int, payload: dict):
        def _store(thread_id: str, history: list, result: dict) -> None:
            store_reply(student, thread_id, attempt_id, payload, history, result)
        return _store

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
    def decision(surface: str = Query(default="pricing", pattern="^(pricing|decision|tutor_trial)$"),
                 exam: str | None = Query(default=None, max_length=20),
                 authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        funnel.sync(s)
        me = accounts.me(s)
        plan = plan_name(s)
        t = trial.status(s, plan=plan)
        out = upgrade.decision(s, plan=plan, country=me.get("country"), exam=exam or me.get("exam"), trial=t)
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

    @r.get("/v1/tutor-trial/status")
    def trial_status(authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        funnel.sync(s)
        return JSONResponse(trial.status(s, plan=plan_name(s)), headers={"Cache-Control": "no-store"})

    @r.post("/v1/tutor-trial")
    def trial_start(body: TrialBody, authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        # the consent gate first, before anything else is read or any unit is touched (same rule as the paid tutor)
        gate = consent.student_status(store, s)
        if gate == consent.PHONE_REQUIRED:
            raise ApiError(403, "phone_required", consent.refusal(gate, "Talk it through"))
        if gate != consent.ALLOWED:
            raise ApiError(403, "consent_required", consent.TUTOR_AGE_DETAIL)
        funnel.sync(s)
        st = trial.status(s, plan=plan_name(s))
        again = trial.replay(s, thread_id_for(s, body.idempotency_key))
        if again is not None:
            return JSONResponse(again, headers={"Cache-Control": "no-store"})
        if not st["eligible"]:
            status, code = TRIAL_ERRORS.get(st["reason"], (409, "conflict"))
            raise ApiError(status, code, "the free tutor try is not available: " + st["reason"])
        payload = verified_handoff(s, body.attempt_id)         # the student's own wrong attempt, re-verified by code
        try:
            out = trial.run(s, body.idempotency_key, payload, tutor=tutor, ai_cost=ai_cost, store_reply=store_reply_for(s, body.attempt_id, payload))
        except TrialRefused as exc:
            status, code = TRIAL_ERRORS.get(exc.reason, (409, "conflict"))
            raise ApiError(status, code, exc.detail) from exc
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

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
