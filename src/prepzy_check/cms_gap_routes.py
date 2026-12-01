"""CMS routes for content-gap feedback (freeze brief Q2; logic in content_gaps.py).

GET  /v1/cms/coverage/gaps?cartridge=ID   the needed-generation list: skills students fail repeatedly (adults only,
                                          small groups hidden) and skill x difficulty bands with few served questions
POST /v1/cms/coverage/gaps/request        "Generate": opens a WRITE BATCH (a draft generation request) for one skill in
                                          the existing work queue. No model is called and nothing is published; every
                                          draft written for it goes through review and two-person approval as usual.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Request

from prepzy_check import content_gaps
from prepzy_check.cms_allocation import AllocError
from prepzy_check.errors import ApiError

MAX_REQUEST = 50


def build_cms_gap_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms/coverage")

    def cart_for(staff, permission: str, cartridge) -> object:
        cart = ctx.cartridges.get(cartridge) if isinstance(cartridge, str) else None
        if cart is None or not staff.can(permission, cartridge):
            raise ApiError(404, "not_found", "no such cartridge")
        return cart

    @r.get("/gaps")
    def gaps(request: Request, cartridge: str = "") -> dict:
        staff = ctx.auth.require(request, "content.view")
        out = content_gaps.report(ctx.store, cart_for(staff, "content.view", cartridge))
        out["can_request"] = bool(staff.can("work.manage", cartridge))
        return out

    @r.post("/gaps/request")
    async def request_drafts(request: Request) -> dict:
        staff = ctx.auth.require(request, "work.manage")
        raw = await request.body()
        try:
            body = json.loads(raw) if raw.strip() else {}
        except ValueError:
            raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
        if not isinstance(body, dict):
            raise ApiError(422, "invalid_input", "the request body must be a JSON object")
        unknown = sorted(set(body) - {"cartridge", "skill", "difficulty", "count", "note"})
        if unknown:
            raise ApiError(422, "invalid_input", f"unknown field(s): {', '.join(unknown)}")
        cart = cart_for(staff, "work.manage", body.get("cartridge"))
        skill = body.get("skill")
        if not isinstance(skill, str) or skill not in cart.skills:
            raise ApiError(422, "invalid_input", "name a skill of this exam")
        count = body.get("count", 5)
        if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_REQUEST:
            raise ApiError(422, "invalid_input", f"count must be a whole number from 1 to {MAX_REQUEST}")
        band = body.get("difficulty")
        if band is not None and (not isinstance(band, str) or len(band) > 20):
            raise ApiError(422, "invalid_input", "difficulty must be a short label")
        note = str(body.get("note") or "")[:200]
        alloc = ctx.extras.get("allocation")
        if alloc is None:
            raise ApiError(503, "service_unavailable", "the work queue is not mounted")
        name = f"Needed generation: {skill}" + (f" ({band})" if band else "") + (f": {note}" if note else "")
        try:
            batch = alloc.create_batch(staff, {"cartridge": cart.id, "name": name[:120], "kind": "write",
                                               "filter": {"count": count, "skill": [skill]}})
        except AllocError as exc:
            raise ApiError(exc.status, "invalid_input" if exc.status == 422 else "conflict", exc.message) from None
        ctx.auth.audit(staff.id, "coverage.gap_request", cart.id, "",
                       f"batch {batch.get('id')}: {count} draft(s) requested for {skill}" + (f" ({band})" if band else ""))
        return {"batch_id": batch.get("id"), "created_tasks": batch.get("created_tasks"), "kind": "write",
                "note": "Draft request opened in the work queue. Nothing is generated or published: each draft goes "
                        "through review and a second person's approval."}

    return r
