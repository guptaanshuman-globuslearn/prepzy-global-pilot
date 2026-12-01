"""Owner-only CMS screens (freeze brief T1 rest): commercial settings, and resuming a paused Checker V2.

GET  /v1/cms/owner/commercial              prices and pass lengths (billing.PLANS: set in code, shown read-only), the free
                                           plan's daily allowances (standard, override, effective)
PUT  /v1/cms/owner/commercial/free-limits  change the free plan's daily allowances; the paid and generation overrides are
                                           kept as they are. Audited with the old and new values.
GET  /v1/cms/owner/checker-v2              rollout status: the flag, judged checks, unresolved wrong verdicts and false alarms
POST /v1/cms/owner/checker-v2/resume       un-pause Checker V2 at its current stage; a reason is required; audited. Refused
                                           while a reviewed wrong verdict or false alarm is unresolved (flags.py guard)

Every route needs `flags.manage`, which only the Owner holds (cms_roles.py). The two-person commercial settings
(upgrade prompts, tutor trial, the chat's pasted-question policy) are NOT changed here: they still go through
POST /v1/cms/commercial/changes and a different person's approval in the change queue.
"""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Request

from prepzy_check import cms_control
from prepzy_check.errors import ApiError

OWNER_PERMISSION = "flags.manage"


async def _json(request: Request) -> dict[str, Any]:
    raw = await request.body()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
    if not isinstance(data, dict):
        raise ApiError(422, "invalid_input", "the request body must be a JSON object")
    return data


def _reason(body: dict) -> str:
    reason = body.get("reason")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > cms_control.REASON_MAX:
        raise ApiError(422, "invalid_input", "a reason is required (audit trail)")
    return reason.strip()


def build_cms_owner_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms/owner")

    def limits():
        from prepzy_check.limits import UsageLimits
        got = ctx.extras.get("usage_limits")
        if got is None:
            got = ctx.extras["usage_limits"] = UsageLimits(ctx.store)
        return got

    def flags():
        from prepzy_check.flags import Flags
        got = ctx.extras.get("feature_flags")
        if got is None:
            got = ctx.extras["feature_flags"] = Flags(ctx.store)
        return got

    def commercial_view() -> dict:
        from prepzy_check.billing import PLANS
        lv = limits().view()
        return {"plans": [{"id": p.id, "name": p.name, "days": p.days, "price": dict(p.price),
                           "features": list(p.features)} for p in PLANS.values()],
                "plans_note": "Prices and pass lengths are set in code (billing.py) and checked against every payment; "
                              "changing them needs a release, not a CMS edit.",
                "free_limits": lv["plans"]["free"], "unlimited_value": lv["unlimited_value"],
                "profile": lv["profile"], "updated": lv.get("updated"), "updated_by": lv.get("updated_by"),
                "two_person_note": "Upgrade prompts, the tutor trial and the chat policy change only through a request "
                                   "that a different person approves."}

    @r.get("/commercial")
    def commercial(request: Request) -> dict:
        ctx.auth.require(request, OWNER_PERMISSION)
        return commercial_view()

    @r.put("/commercial/free-limits")
    async def free_limits(request: Request) -> dict:
        from prepzy_check.limits import KINDS, LimitsError
        staff = ctx.auth.require(request, OWNER_PERMISSION)
        body = await _json(request)
        reason = _reason(body)
        free = body.get("free")
        if not isinstance(free, dict) or not free:
            raise ApiError(422, "invalid_input", "send free: an object of allowance and value (null follows the profile)")
        unknown = sorted(set(free) - set(KINDS))
        if unknown:
            raise ApiError(422, "invalid_input", f"unknown allowance: {', '.join(unknown)}")
        over = limits().overrides(force=True)
        before = {k: (over.get("free") or {}).get(k) for k in KINDS}
        merged = {k: v for k, v in (over.get("free") or {}).items() if k in KINDS}
        merged.update(free)
        new_body = {"free": merged}
        for section in ("paid", "generation"):               # untouched sections keep their overrides
            if isinstance(over.get(section), dict):
                new_body[section] = over[section]
        try:
            limits().update(new_body, staff.id)
        except LimitsError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from None
        after_over = limits().overrides(force=True)
        after = {k: (after_over.get("free") or {}).get(k) for k in KINDS}
        ctx.auth.audit(staff.id, "commercial.free_limits.update", "", "", json.dumps(
            {"reason": reason, "before": before, "after": after}, sort_keys=True))
        return commercial_view()

    @r.get("/checker-v2")
    def checker_v2(request: Request) -> dict:
        from prepzy_check import checker_rollout
        ctx.auth.require(request, OWNER_PERMISSION)
        try:
            st = checker_rollout.status(ctx.store, flags())
            rows = ctx.store.all("SELECT id, evidence_id, outcome, source, reviewer, note, created FROM checker_v2_audit "
                                 "WHERE resolved=0 AND outcome IN ('wrong_verdict','false_alarm') ORDER BY created DESC "
                                 "LIMIT 100")
        except Exception as exc:                              # noqa: BLE001 - tables missing: say so, never guess
            raise ApiError(503, "service_unavailable", f"the Checker V2 records cannot be read: {type(exc).__name__}") from None
        f = flags().get("checker_v2")
        st["flag"].update(resumed_at=f.get("resumed_at"), resumed_by=f.get("resumed_by"))
        st["unresolved_rows"] = [dict(x) for x in rows]
        st["may_resume"] = bool(f.get("paused")) and not any(st["unresolved"].values())
        st["how"] = ("Resuming serves Checker V2 again at its current stage. It is refused while any reviewed wrong "
                     "verdict or false alarm is unresolved (owner decision D13: the bar is zero).")
        return st

    @r.post("/checker-v2/resume")
    async def checker_v2_resume(request: Request) -> dict:
        from prepzy_check.flags import FlagError
        staff = ctx.auth.require(request, OWNER_PERMISSION)
        body = await _json(request)
        reason = _reason(body)
        before = {k: flags().get("checker_v2").get(k) for k in ("on", "percent", "paused", "paused_reason")}
        try:
            after_flag = flags().resume_checker_v2(staff.id)
        except FlagError as exc:
            raise ApiError(409, "conflict", str(exc)) from None
        after = {k: after_flag.get(k) for k in ("on", "percent", "paused", "paused_reason")}
        ctx.auth.audit(staff.id, "checker_v2.resume", "", "", json.dumps(
            {"reason": reason, "before": before, "after": after}, sort_keys=True, default=str))
        return {"flag": after, "resumed": True}

    return r
