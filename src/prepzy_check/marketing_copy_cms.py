"""CMS routes for marketing copy (docs/48 section 4.6c, first slice): view, request a change, roll back.

GET  /v1/cms/marketing-copy           every editable block: live text, default, limit, where it shows, pending requests
POST /v1/cms/marketing-copy/changes   request a change (permission marketing.edit); a DIFFERENT person approves it in the
                                      change queue and only then does it go live on every page
POST /v1/cms/marketing-copy/rollback  request a return to the previous published set (same two-person approval)
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Request

from prepzy_check import cms_control
from prepzy_check import marketing_copy as MC
from prepzy_check.errors import ApiError

_STORE: list = []


def _apply(staff, row: dict) -> dict:
    payload = json.loads(row["payload"] or "{}")
    try:
        live = MC.publish(_STORE[0], payload.get("copy") or {}, rollback=bool(payload.get("rollback")))
    except MC.CopyError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "applied": live}


if MC.KIND not in cms_control.KINDS:
    cms_control.register_kind(MC.KIND, "Change marketing copy", "marketing.edit", _apply)


def build_marketing_copy_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms")
    _STORE[:] = [ctx.store]
    MC.attach(ctx.store)

    @r.get("/marketing-copy")
    def view(request: Request) -> dict:
        staff = ctx.auth.require(request, "content.view")
        if not (staff.can("settings.view") or staff.can("marketing.edit")):
            raise ApiError(403, "forbidden", f"your role ({staff.role}) cannot see the site copy")
        pending = ctx.store.all("SELECT id, reason, payload, requested_by, requested_at FROM cms_change_requests "
                                "WHERE kind=? AND status='pending' ORDER BY id DESC", (MC.KIND,))
        return {"blocks": [{"key": b.key, "label": b.label, "where": b.where, "max_len": b.max_len, "default": b.default,
                            "live": MC.get(b.key), "changed": MC.get(b.key) != b.default} for b in MC.REGISTRY.values()],
                "pending": [{"id": p["id"], "reason": p["reason"], "requested_by": p["requested_by"],
                             "requested_at": p["requested_at"], "change": json.loads(p["payload"])} for p in pending],
                "how": "A change needs a different person to approve it, then it shows on every page. Claims (numbers, rankings, "
                       "guarantees) are refused here."}

    async def _body(request: Request) -> dict:
        raw = await request.body()
        try:
            body = json.loads(raw) if raw.strip() else {}
        except ValueError:
            raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
        return body if isinstance(body, dict) else {}

    def _queue(staff, payload: dict, reason, items: list[str]) -> dict:
        if not isinstance(reason, str) or not reason.strip() or len(reason) > cms_control.REASON_MAX:
            raise ApiError(422, "invalid_input", "a reason is required")
        with ctx.store.tx() as c:
            rid = c.execute("INSERT INTO cms_change_requests(kind, cartridge, payload, reason, requested_by) VALUES (?,?,?,?,?)",
                            (MC.KIND, "", json.dumps({"items": items, **payload}), reason.strip(), staff.id)).lastrowid
        ctx.auth.audit(staff.id, f"change.{MC.KIND}.request", "", "", f"request {rid}: {items}: {reason.strip()[:200]}")
        return {"id": rid, "status": "pending", **payload}

    @r.post("/marketing-copy/changes")
    async def request_change(request: Request) -> dict:
        staff = ctx.auth.require(request, "marketing.edit")
        body = await _body(request)
        copy = body.get("copy")
        if not isinstance(copy, dict) or not copy:
            raise ApiError(422, "invalid_input", "send copy: an object of block key and text")
        clean = {}
        for k, v in copy.items():
            try:
                clean[k] = MC.check(k, v)
            except MC.CopyError as exc:
                raise ApiError(422, "invalid_input", str(exc)) from None
        return _queue(staff, {"copy": clean}, body.get("reason"), [f"{k}: {v[:80]}" for k, v in clean.items()])

    @r.post("/marketing-copy/rollback")
    async def rollback(request: Request) -> dict:
        staff = ctx.auth.require(request, "marketing.edit")
        body = await _body(request)
        return _queue(staff, {"rollback": True}, body.get("reason"), ["roll back to the previous published copy"])

    return r
