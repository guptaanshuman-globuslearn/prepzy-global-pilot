"""CMS: in-app ratings and student comments (1 Dec 2026, owner request; ratings.py, migration 0037).

  GET /v1/cms/ratings/summary       analytics.read   averages with n and a 95% interval per exam and screen; adults
                                                     only; groups under analytics.min_cell() students hidden
  GET /v1/cms/ratings/comments      support.lookup   recent comments (with the account email); every view audited
  GET /v1/cms/ratings/publishable   ratings.approve  comments whose students consented to being quoted (adults only),
                                                     as the site would show them (first name, exam); audited
  PUT /v1/cms/ratings/{rid}/approval ratings.approve Approve-for-site on or off (Owner only); audited
Nothing here reaches the public site."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Request

from prepzy_check.errors import ApiError
from prepzy_check.ratings import RatingError, Ratings


def build_cms_ratings_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms/ratings")
    ratings = Ratings(ctx.store)

    @r.get("/summary")
    def summary(request: Request) -> dict:
        ctx.auth.require(request, "analytics.read")
        from prepzy_check import analytics
        from prepzy_check.learning_metrics import adults
        try:
            days = max(1, min(365, int(request.query_params.get("days") or 90)))
        except ValueError:
            days = 90
        now = datetime.now(timezone.utc)
        since = (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        return {"days": days, "min_cell": analytics.min_cell(),
                "groups": ratings.summary(since, adults(ctx.store, now), analytics.min_cell()),
                "note": ("Adults only. Mean of 1-5 ratings with a 95% interval (normal approximation); skips are not "
                         "ratings. Groups with fewer students than the minimum are hidden.")}

    @r.get("/comments")
    def comments(request: Request) -> dict:
        staff = ctx.auth.require(request, "support.lookup")
        rows = ratings.comments()
        ctx.auth.audit(staff.id, "rating_comments_viewed", detail=f"{len(rows)} comments")
        return {"comments": rows}

    @r.get("/publishable")
    def publishable(request: Request) -> dict:
        staff = ctx.auth.require(request, "ratings.approve")
        rows = ratings.publishable()
        ctx.auth.audit(staff.id, "rating_publishable_viewed", detail=f"{len(rows)} comments")
        return {"comments": rows, "note": "Students who agreed to be quoted (first name and exam only). Adults only. "
                                          "Approval does not publish anything yet."}

    @r.put("/{rid}/approval")
    async def approval(rid: str, request: Request) -> dict:
        staff = ctx.auth.require(request, "ratings.approve")
        try:
            body = json.loads((await request.body()) or b"{}")
        except ValueError:
            raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
        on = bool((body or {}).get("approved")) if isinstance(body, dict) else False
        try:
            out = ratings.approve(rid[:64], on, staff.id)
        except RatingError as exc:
            raise ApiError(exc.status, exc.code, exc.message) from None
        ctx.auth.audit(staff.id, "rating_site_approved" if on else "rating_site_unapproved", item_id=rid[:64])
        return out

    return r
