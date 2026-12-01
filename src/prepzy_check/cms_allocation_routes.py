"""CMS allocation routes (docs/48_CMS.md sections 5 and 6): serving, reports, batches, work, dashboards.

Every handler calls `ctx.auth.require(request, permission)` FIRST (401 without a staff session, 403 without
the permission), and only then reads the JSON body and query values, so nothing answers 422 before the
staff gate. Cartridges outside the caller's scope answer 404. Logic lives in cms_allocation.py.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request

from prepzy_check.cms_allocation import AllocError, Allocation, _bool, _int


def build_cms_allocation_router(ctx) -> APIRouter:
    alloc = Allocation(ctx.store, ctx.cartridges, ctx.auth, ctx.extras)
    ctx.extras["allocation"] = alloc
    ctx.extras.setdefault("on_published", []).append(alloc.on_published)
    ctx.extras.setdefault("on_verdict", []).append(alloc.on_verdict)
    r = APIRouter()

    def gate(request: Request, permission: str):
        staff = ctx.auth.require(request, permission)
        alloc.sync_report_pulls()
        return staff

    def run(fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        except AllocError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.message) from exc

    async def body_of(request: Request) -> dict:
        raw = await request.body()
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="body must be JSON") from exc
        if not isinstance(data, dict):
            raise HTTPException(status_code=422, detail="body must be a JSON object")
        return data

    def paging(request: Request, default: int = 50, cap: int = 200) -> tuple[int, int]:
        q = request.query_params
        return (run(lambda: _int(q.get("page"), "page", 1, 100_000, 1)),
                run(lambda: _int(q.get("per_page"), "per_page", 1, cap, default)))

    # ------------------------------------------------------------------ serving
    @r.get("/v1/cms/serving")
    def serving(request: Request) -> dict:
        staff = gate(request, "content.view")
        page, per_page = paging(request)
        q = request.query_params
        return run(lambda: alloc.serving(staff, q.get("cartridge") or None, q.get("state") or None, page, per_page))

    @r.post("/v1/cms/serving/pull")
    async def pull(request: Request) -> dict:
        staff = gate(request, "serving.pull")
        b = await body_of(request)
        return run(lambda: alloc.pull(staff, b.get("cartridge"), b.get("item_id"), b.get("reason")))

    @r.post("/v1/cms/serving/restore")
    async def restore(request: Request) -> dict:
        staff = gate(request, "serving.restore")
        b = await body_of(request)
        return run(lambda: alloc.restore(staff, b.get("cartridge"), b.get("item_id"), b.get("reason")))

    # ------------------------------------------------------------------ student reports
    @r.get("/v1/cms/reports")
    def reports(request: Request) -> dict:
        staff = gate(request, "reports.view")
        q = request.query_params
        return run(lambda: alloc.report_queue(staff, q.get("cartridge") or None, q.get("status") or None))

    @r.post("/v1/cms/reports/resolve")
    async def resolve(request: Request) -> dict:
        staff = gate(request, "reports.resolve")
        b = await body_of(request)
        return run(lambda: alloc.resolve_report(staff, b.get("cartridge"), b.get("item_id"), b.get("decision"),
                                                b.get("detail")))

    # ------------------------------------------------------------------ batches
    @r.post("/v1/cms/batches")
    async def create_batch(request: Request) -> dict:
        staff = gate(request, "work.manage")
        b = await body_of(request)
        return run(lambda: alloc.create_batch(staff, b))

    @r.post("/v1/cms/batches/presets/human-review-sample")
    async def preset_sample(request: Request) -> dict:
        staff = gate(request, "work.manage")
        b = await body_of(request)
        return run(lambda: alloc.human_review_sample(staff, b))

    @r.get("/v1/cms/batches")
    def batches(request: Request) -> dict:
        staff = gate(request, "work.manage")
        page, per_page = paging(request)
        return run(lambda: alloc.batches(staff, page, per_page))

    @r.get("/v1/cms/batches/{batch_id}")
    def batch(batch_id: str, request: Request) -> dict:
        staff = gate(request, "work.manage")
        return run(lambda: alloc.batch(staff, batch_id))

    # ------------------------------------------------------------------ work
    @r.get("/v1/cms/work")
    def work(request: Request) -> dict:
        staff = gate(request, "work.view_own")
        page, per_page = paging(request)
        q = request.query_params
        return run(lambda: alloc.work(staff, _bool(q.get("mine"), "mine", True), q.get("status") or None,
                                      q.get("cartridge") or None, page, per_page))

    def _action(name: str):
        def handler(task_id: str, request: Request) -> dict:
            staff = gate(request, "work.view_own")
            return run(lambda: alloc.task_action(staff, task_id, name))
        handler.__name__ = f"work_{name}"
        return handler

    for _name in ("claim", "release", "skip"):
        r.add_api_route(f"/v1/cms/work/{{task_id}}/{_name}", _action(_name), methods=["POST"])

    @r.post("/v1/cms/work/{task_id}/reassign")
    async def reassign(task_id: str, request: Request) -> dict:
        staff = gate(request, "work.manage")
        b = await body_of(request)
        return run(lambda: alloc.reassign(staff, task_id, b.get("assignee")))

    # ------------------------------------------------------------------ dashboards, team, audit
    @r.get("/v1/cms/dashboard")
    def dashboard(request: Request) -> dict:
        staff = gate(request, "content.view")
        return run(lambda: alloc.dashboard(staff))

    @r.get("/v1/cms/team")
    def team(request: Request) -> dict:
        staff = gate(request, "dashboard.team")
        page, per_page = paging(request)
        return run(lambda: alloc.team(staff, page, per_page))

    @r.get("/v1/cms/audit")
    def audit(request: Request) -> dict:
        staff = gate(request, "audit.view")
        page, per_page = paging(request)
        q = request.query_params
        return run(lambda: alloc.audit_rows(staff, q.get("cartridge") or None, q.get("staff") or None, page, per_page))

    return r
