"""Routes for product analytics (analytics.py). No model is called here.

POST /v1/events        signed in; only the client-side steps in analytics.CLIENT_EVENTS, properties from
                       their allow-lists; at most analytics.CLIENT_EVENTS_PER_HOUR per student. Answers 202
                       with `recorded: false` when this student is not counted (possible minor, unknown age)
                       so the app behaves the same either way.
GET  /v1/admin/learning-loop  the mistake-fixing loop as a funnel (learning_metrics.py), same gate and rules
GET  /v1/admin/metrics aggregate metrics with Wilson intervals and small-cell suppression, behind
                       PREPZY_ADMIN_TOKEN with the north-star pattern (404 when unset, 401 otherwise).
"""

from __future__ import annotations

import hmac
import os
from typing import Callable

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from prepzy_check import analytics as analytics_mod


class EventBody(BaseModel):
    event: str = Field(min_length=1, max_length=40)
    props: dict[str, str | int] = Field(default_factory=dict, max_length=4)


def build_analytics_router(analytics: analytics_mod.Analytics, memory, student_of: Callable[[str | None], str],
                           env: dict | None = None, cartridges: dict | None = None) -> APIRouter:
    r = APIRouter()
    environ = env if env is not None else os.environ

    @r.post("/v1/events", status_code=202)
    def client_event(body: EventBody, authorization: str | None = Header(default=None)) -> JSONResponse:
        s = student_of(authorization)
        try:
            analytics_mod.validate(body.event, body.props, client=True)
        except analytics_mod.AnalyticsError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if analytics.client_events_last_hour(s) >= analytics_mod.CLIENT_EVENTS_PER_HOUR:
            raise HTTPException(status_code=429, detail="too many events: try again later",
                                headers={"Retry-After": "3600"})
        recorded = analytics.record(s, body.event, body.props, client=True)
        return JSONResponse(status_code=202, content={"ok": True, "recorded": recorded},
                            headers={"Cache-Control": "no-store"})

    @r.get("/v1/admin/metrics")
    def admin_metrics(weeks: int = Query(default=analytics_mod.WINDOW_WEEKS, ge=1, le=56),
                      x_admin_token: str | None = Header(default=None)) -> JSONResponse:
        expected = (environ.get("PREPZY_ADMIN_TOKEN") or "").strip()
        if not expected:
            raise HTTPException(status_code=404, detail="not found")
        if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), expected.encode()):
            raise HTTPException(status_code=401, detail="admin token required")
        return JSONResponse(analytics.metrics(memory, weeks=weeks), headers={"Cache-Control": "no-store"})

    @r.get("/v1/admin/learning-loop")
    def admin_learning_loop(weeks: int = Query(default=12, ge=1, le=56),
                            cartridge: str | None = Query(default=None, pattern=r"^[a-z0-9_]{2,40}$"),
                            x_admin_token: str | None = Header(default=None)) -> JSONResponse:
        """Is the mistake-fixing loop working? (learning_metrics.py; v0.22.1 Round 2)."""
        expected = (environ.get("PREPZY_ADMIN_TOKEN") or "").strip()
        if not expected:
            raise HTTPException(status_code=404, detail="not found")
        if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), expected.encode()):
            raise HTTPException(status_code=401, detail="admin token required")
        from prepzy_check.learning_metrics import learning_loop
        return JSONResponse(learning_loop(analytics.db, weeks=weeks, cartridge=cartridge, cartridges=cartridges),
                            headers={"Cache-Control": "no-store"})

    return r
