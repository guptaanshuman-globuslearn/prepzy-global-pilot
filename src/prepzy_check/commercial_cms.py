"""CMS view and controls for the funnel and the commercial settings (Round 5, A5/A6).

GET  /v1/cms/commercial          the upgrade-prompt and tutor-trial settings (values, bounds), the funnel counts
                                 (aggregates, small cells suppressed) and the pending change requests of this kind
POST /v1/cms/commercial/changes  request a change to those settings; a DIFFERENT human approves it in the existing
                                 change queue (POST /v1/cms/changes/{id}/decide), and only then is it applied

The settings live in the registry (cms_settings.py) and are marked `two_person`: a direct PUT /v1/cms/settings is refused
for them, so every change has a requester, an approver and an audit entry. No student data is shown.
"""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Request

from prepzy_check import cms_control
from prepzy_check.cms_settings import REGISTRY, CmsSettings, SettingsError
from prepzy_check.errors import ApiError
from prepzy_check.funnel_events import Funnel

KIND = "commercial_setting"
GROUPS = ("Tutor trial", "Upgrade prompts", "Ask Prepzy")


def keys() -> list[str]:
    return sorted(k for k, s in REGISTRY.items() if s.group in GROUPS)


def _apply(staff, row: dict) -> dict:
    payload = json.loads(row["payload"] or "{}")
    settings = _SETTINGS[0]
    try:
        settings.update(payload.get("settings") or {}, staff, via_queue=True)
    except SettingsError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "applied": payload.get("settings")}


_SETTINGS: list[CmsSettings] = []
if KIND not in cms_control.KINDS:
    cms_control.register_kind(KIND, "Change an upgrade-prompt or tutor-trial setting", "limits.manage", _apply)


def build_commercial_cms_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms")
    settings = ctx.extras.get("cms_settings")
    if settings is None:
        settings = ctx.extras["cms_settings"] = CmsSettings(ctx.store)
    _SETTINGS[:] = [settings]
    funnel = Funnel(ctx.store, None)

    @r.get("/commercial")
    def view(request: Request) -> dict:
        staff = ctx.auth.require(request, "settings.view")
        rows = [dict(s.public(), value=settings.get(s.key), editable=False) for s in REGISTRY.values() if s.group in GROUPS]
        pending = [x for x in ctx.store.all("SELECT id, reason, payload, requested_by, requested_at FROM cms_change_requests "
                                            "WHERE kind=? AND status='pending' ORDER BY id DESC", (KIND,))]
        return {"settings": sorted(rows, key=lambda x: (x["group"], x["label"])),
                "pending": [{"id": p["id"], "reason": p["reason"], "requested_by": p["requested_by"],
                             "requested_at": p["requested_at"], "settings": json.loads(p["payload"]).get("settings")}
                            for p in pending],
                "funnel": funnel.report(),
                "how": "Changes need a request and a different person to approve it (two-person rule).",
                "can_request": bool(staff.can("changes.request"))}

    @r.post("/commercial/changes")
    async def request_change(request: Request) -> dict:
        staff = ctx.auth.require(request, "changes.request")
        raw = await request.body()
        try:
            body: Any = json.loads(raw) if raw.strip() else {}
        except ValueError:
            raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
        changes, reason = (body or {}).get("settings"), (body or {}).get("reason")
        if not isinstance(changes, dict) or not changes:
            raise ApiError(422, "invalid_input", "send settings: an object of setting and value")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > cms_control.REASON_MAX:
            raise ApiError(422, "invalid_input", "a reason is required")
        clean = {}
        for k, v in changes.items():
            if k not in keys():
                raise ApiError(422, "invalid_input", f"{k} is not a commercial setting")
            try:
                clean[k] = REGISTRY[k].check(v)
            except SettingsError as exc:
                raise ApiError(422, "invalid_input", str(exc)) from None
        with ctx.store.tx() as c:
            rid = c.execute("INSERT INTO cms_change_requests(kind, cartridge, payload, reason, requested_by) VALUES (?,?,?,?,?)",
                            (KIND, "", json.dumps({"items": [f"{k} = {v}" for k, v in clean.items()], "settings": clean}),
                             reason.strip(), staff.id)).lastrowid
        ctx.auth.audit(staff.id, f"change.{KIND}.request", "", "", f"request {rid}: {sorted(clean)}: {reason.strip()[:200]}")
        return {"id": rid, "status": "pending", "settings": clean}

    return r
