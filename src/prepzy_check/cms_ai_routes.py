"""CMS AI configuration routes (docs/48 section 9): catalog, per-feature provider/model, generation routes,
question generation into draft revisions, and the job list. The logic lives in ai_routing.py.

Every route calls `ctx.auth.require(request, permission)` first (401 without a staff session, 403 without the
permission) and only then reads the JSON body by hand, so an unauthenticated request never sees a 422.
API keys are never accepted, stored or returned: the catalog says only whether each key is configured.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from prepzy_check.ai_routing import FEATURES, AIRouting, RoutingError, generate
from prepzy_check.errors import ApiError
from prepzy_check.limits import LimitsError, UsageLimits
from prepzy_check.platform import PlatformError, PlatformSettings

_CODES = {403: "forbidden", 404: "not_found", 409: "conflict", 422: "invalid_input", 429: "rate_limited",
          503: "model_unavailable"}
JOBS_LIMIT = 100


PLATFORM_KEYS = ("disabled_exams", "admin_override", "admin_self_approve")


def _pick(view: Any, keys: Any) -> dict:
    """The before/after values of the settings a request touched, for the audit log."""
    out: dict[str, Any] = {}
    if not isinstance(view, dict):
        return out
    for k in keys:
        for src in (view, view.get("flags"), view.get("settings"), view.get("plans")):
            if isinstance(src, dict) and k in src:
                out[k] = src[k]
                break
    return out


def _fail(exc: RoutingError) -> ApiError:
    extra = dict(exc.extra)
    if exc.errors:
        extra["errors"] = exc.errors
    return ApiError(exc.status, _CODES.get(exc.status, "invalid_input"), exc.message, **extra)


async def _json(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
    if not isinstance(data, dict):
        raise ApiError(422, "invalid_input", "the request body must be a JSON object")
    return data


def build_cms_ai_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms/ai")

    def routing() -> AIRouting:
        """The app's routing (api.py puts it in ctx.extras); a CMS mounted alone gets its own (env only)."""
        got = ctx.extras.get("ai_routing")
        if got is None:
            got = ctx.extras["ai_routing"] = AIRouting(ctx.store)
        return got

    def limits() -> UsageLimits:
        """The app's usage limits (shared with billing through ctx.extras); a CMS mounted alone gets its own."""
        got = ctx.extras.get("usage_limits")
        if got is None:
            got = ctx.extras["usage_limits"] = UsageLimits(ctx.store)
        return got

    # ---------------------------------------------------------------- platform settings (v0.21)
    def platform() -> PlatformSettings:
        got = ctx.extras.get("platform")
        if got is None:
            got = ctx.extras["platform"] = PlatformSettings(ctx.store)
        return got

    @r.get("/platform")
    def platform_get(request: Request) -> dict:
        ctx.auth.require(request, "content.view")
        return platform().view(ctx.cartridges)

    @r.put("/platform")
    async def platform_put(request: Request) -> dict:
        staff = ctx.auth.require(request, "staff.manage")
        body = await _json(request)
        before = {k: v for k, v in platform().get(force=True).items() if k in PLATFORM_KEYS}
        try:
            after = platform().update(body, staff.id)
        except PlatformError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from None
        after = {k: v for k, v in after.items() if k in PLATFORM_KEYS}
        ctx.auth.audit(staff.id, "platform.update", "", "", json.dumps(
            {"request": body, "before": before, "after": after}, sort_keys=True))
        return platform().view(ctx.cartridges)

    # ---------------------------------------------------------------- feature flags (brief 8.2)
    def flags():
        from prepzy_check.flags import Flags
        got = ctx.extras.get("feature_flags")
        if got is None:
            got = ctx.extras["feature_flags"] = Flags(ctx.store)
        return got

    @r.get("/flags")
    def flags_get(request: Request) -> dict:
        ctx.auth.require(request, "ai.view")
        return flags().view()

    @r.put("/flags")
    async def flags_put(request: Request) -> dict:
        from prepzy_check.flags import FlagError
        staff = ctx.auth.require(request, "flags.manage")
        body = await _json(request)
        before = flags().view()
        try:
            out = flags().update(body, staff.id)
        except FlagError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from None
        ctx.auth.audit(staff.id, "flags.update", "", "", json.dumps(
            {"request": body, "before": _pick(before, body), "after": _pick(out, body)}, sort_keys=True, default=str))
        return out

    # ---------------------------------------------------------------- marketing chat (Session 4.4, D16)
    def site_chat():
        got = ctx.extras.get("site_chat")
        if got is None:
            from prepzy_check.site_chat import SiteChat
            got = ctx.extras["site_chat"] = SiteChat(ctx.store)
        return got

    @r.get("/site-chat")
    def site_chat_get(request: Request) -> dict:
        ctx.auth.require(request, "ai.view")
        sc = site_chat()
        return {**sc.settings.view(), "usage_today": sc.usage_today()}

    @r.put("/site-chat")
    async def site_chat_put(request: Request) -> dict:
        from prepzy_check.site_chat import SettingsError
        staff = ctx.auth.require(request, "limits.manage")
        body = await _json(request)
        before = site_chat().settings.view()
        try:
            out = site_chat().settings.update(body, staff.id)
        except SettingsError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from None
        ctx.auth.audit(staff.id, "site_chat.update", "", "", json.dumps(
            {"request": body, "before": _pick(before, body), "after": _pick(out, body)}, sort_keys=True, default=str))
        return out

    @r.get("/site-contacts")
    def site_contacts_get(request: Request) -> dict:
        ctx.auth.require(request, "ai.view")
        return {"contacts": site_chat().contacts()}

    # ---------------------------------------------------------------- usage limits (v0.20)
    @r.get("/limits")
    def limits_get(request: Request) -> dict:
        ctx.auth.require(request, "ai.view")
        return limits().view()

    @r.put("/limits")
    async def limits_put(request: Request) -> dict:
        staff = ctx.auth.require(request, "limits.manage")     # brief 8.2: Owner or Content lead
        body = await _json(request)
        before = limits().view()
        try:
            out = limits().update(body, staff.id)
        except LimitsError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from None
        keys = [k for k in ("free", "paid", "generation") if body.get(k) is not None]
        ctx.auth.audit(staff.id, "limits.update", "", "", json.dumps(
            {"request": {k: body.get(k) for k in keys}, "before": _pick(before, dict.fromkeys(keys)),
             "after": _pick(out, dict.fromkeys(keys))}, sort_keys=True, default=str))
        return out

    # ---------------------------------------------------------------- question bank coverage (v0.20)
    @r.get("/coverage")
    def ai_coverage(request: Request, cartridge: str = "") -> dict:
        """Live questions and open drafts per skill: where the bank is thin, for the Question studio."""
        staff = ctx.auth.require(request, "ai.view")
        cart = ctx.cartridges.get(cartridge)
        if cart is None or not staff.can("ai.view", cartridge):
            raise ApiError(404, "not_found", "no such cartridge")
        live: dict[str, int] = {}
        hard: dict[str, dict[str, int]] = {}
        for q in cart.questions.values():
            live[q.skill] = live.get(q.skill, 0) + 1
            d = hard.setdefault(q.skill, {})
            d[q.difficulty or "unrated"] = d.get(q.difficulty or "unrated", 0) + 1
        drafts: dict[str, int] = {}
        for row in ctx.store.all("SELECT item_json FROM content_revisions WHERE cartridge=? AND is_new=1 AND "
                                 "state NOT IN ('published','rejected','discarded','withdrawn')", (cartridge,)):
            try:
                sk = str(json.loads(row["item_json"]).get("skill") or "")
            except ValueError:
                continue
            drafts[sk] = drafts.get(sk, 0) + 1
        res = routing().resolve("question_generation", cartridge, None, None)
        max_run, daily = limits().generation(res.max_items_per_run, res.daily_item_cap)
        counts = sorted(live.values())
        median = counts[len(counts) // 2] if counts else 0
        skills = [{"skill": sid, "name": sdef.get("name") or sid, "content_area": sdef.get("content_area") or "",
                   "live": live.get(sid, 0), "drafts": drafts.get(sid, 0), "by_difficulty": hard.get(sid, {}),
                   "thin": live.get(sid, 0) < max(10, median // 2)}
                  for sid, sdef in cart.skills.items()]
        skills.sort(key=lambda x: (x["live"] + x["drafts"], x["name"]))
        return {"cartridge": cartridge, "name": cart.name, "total_live": len(cart.questions), "median_per_skill": median,
                "skills": skills,
                "generation": {"ready": bool(res.calls_a_server), "provider": res.provider, "model": res.model,
                               "key_configured": routing().key_configured(res.provider) if res.calls_a_server else False,
                               "max_items_per_run": max_run, "daily_item_cap": daily}}

    @r.get("/catalog")
    def ai_catalog(request: Request) -> dict:
        ctx.auth.require(request, "ai.view")
        return routing().catalog()

    @r.get("/features")
    def ai_features(request: Request) -> dict:
        ctx.auth.require(request, "ai.view")
        return {"features": routing().features()}

    @r.put("/features/{feature}")
    async def ai_feature_put(feature: str, request: Request) -> dict:
        staff = ctx.auth.require(request, "ai.configure")
        body = await _json(request)
        try:
            row = routing().set_feature(feature, body, staff.id)
        except RoutingError as exc:
            raise _fail(exc) from None
        ctx.auth.audit(staff.id, "ai.feature.update", "", "",
                       json.dumps({"feature": feature, "provider": row["provider"], "model": row["model"],
                                   "params": row["params"], "enabled": row["enabled"], "version": row["version"]},
                                  sort_keys=True))
        return row

    @r.get("/features/{feature}/history")
    def ai_feature_history(feature: str, request: Request) -> dict:
        ctx.auth.require(request, "ai.view")
        if feature not in FEATURES:
            raise ApiError(404, "not_found", "no such AI feature")
        return {"history": routing().history(feature)}

    @r.get("/generation-routes")
    def ai_routes_get(request: Request) -> dict:
        staff = ctx.auth.require(request, "ai.view")
        return {"routes": [x for x in routing().routes()
                           if x["cartridge"] == "*" or staff.can("ai.view", x["cartridge"])]}

    @r.put("/generation-routes")
    async def ai_routes_put(request: Request) -> dict:
        staff = ctx.auth.require(request, "ai.configure")
        body = await _json(request)
        try:
            routes = routing().set_routes(body, staff.id, ctx.cartridges)
        except RoutingError as exc:
            raise _fail(exc) from None
        ctx.auth.audit(staff.id, "ai.routes.replace", "", "",
                       json.dumps([{k: x[k] for k in ("cartridge", "content_area", "skill", "provider", "model",
                                                      "enabled", "max_items_per_run", "daily_item_cap")}
                                   for x in routes], sort_keys=True))
        return {"routes": routes}

    @r.post("/generate")
    async def ai_generate(request: Request) -> dict:
        staff = ctx.auth.require(request, "ai.generate")
        body = await _json(request)
        cid = str(body.get("cartridge") or "")
        if cid not in ctx.cartridges or not staff.can("ai.generate", cid):
            raise ApiError(404, "not_found", "no such cartridge")
        if not staff.can("content.draft", cid):
            raise ApiError(403, "forbidden", f"your role ({staff.role}) cannot content.draft for {cid}")
        content = ctx.extras.get("content")
        if content is None:
            raise ApiError(503, "service_unavailable", "the content service is not mounted")
        unknown = sorted(set(body) - {"cartridge", "content_area", "skill", "count", "instructions"})
        if unknown:
            raise ApiError(422, "invalid_input", f"unknown field(s): {', '.join(unknown)}")
        instructions = body.get("instructions") or ""
        if not isinstance(instructions, str):
            raise ApiError(422, "invalid_input", "instructions must be text")
        skill = body.get("skill") or None
        content_area = body.get("content_area")
        if content_area is None and skill and skill in ctx.cartridges[cid].skills:
            content_area = ctx.cartridges[cid].skills[skill].get("content_area")

        def work() -> dict:
            return generate(routing=routing(), content_svc=content, store=ctx.store, cartridges=ctx.cartridges,
                            staff=staff, cartridge=cid, content_area=str(content_area or ""),
                            skill=str(skill) if skill else None, count=body.get("count", 1),
                            instructions=instructions, audit=ctx.auth.audit, limits=limits())
        try:
            out = await run_in_threadpool(work)
        except RoutingError as exc:
            raise _fail(exc) from None
        if out["status"] in ("refused", "failed") and not out["created"]:
            raise ApiError(503, "model_unavailable", out["rejected"][0]["reason"] if out["rejected"] else
                           "the model call failed", job_id=out["job_id"], status=out["status"],
                           rejected=out["rejected"])
        return out

    @r.get("/jobs")
    def ai_jobs(request: Request) -> dict:
        staff = ctx.auth.require(request, "ai.view")
        rows = ctx.store.all("SELECT * FROM ai_generation_jobs ORDER BY at DESC, id DESC LIMIT ?",
                             (JOBS_LIMIT * 4,))
        jobs = []
        for j in rows:
            if not staff.can("ai.view", j["cartridge"]):
                continue
            try:                                             # the draft revisions the job created (detail_json)
                revisions = [int(x) for x in json.loads(j["detail_json"] or "{}").get("revisions", [])]
            except (ValueError, TypeError, AttributeError):
                revisions = []
            jobs.append({"id": j["id"], "cartridge": j["cartridge"], "content_area": j["content_area"],
                         "skill": j["skill"] or None, "provider": j["provider"], "model": j["model"],
                         "requested": int(j["requested"]), "created": int(j["created"]),
                         "rejected": int(j["rejected"]), "status": j["status"], "by": j["staff_id"], "at": j["at"],
                         "cost_usd": round(int(j["cost_micro_usd"] or 0) / 1e6, 6),
                         "estimated": bool(j["estimated"]), "revisions": revisions})
            if len(jobs) >= JOBS_LIMIT:
                break
        return {"jobs": jobs}

    return r
