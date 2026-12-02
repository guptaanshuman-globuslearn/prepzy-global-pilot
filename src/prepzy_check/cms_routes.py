"""Mounts the CMS (docs/48_CMS.md): /v1/cms/* JSON routes and the /cms page.

One shared `CMS` context is built once per app and handed to each sub-router. Each sub-router lives in
its own module, owned by one area: auth (cms_auth_routes.py), content (cms_content_routes.py),
allocation and dashboards (cms_allocation_routes.py). Every route calls `ctx.auth.require(request,
permission, cartridge)` first.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter

from prepzy_check.cms_auth import StaffAuth
from prepzy_check.db import Store


@dataclass
class CMS:
    store: Store
    cartridges: dict[str, Any]          # the live dict shared with practice, mocks, learning (app.state.cartridges)
    auth: StaffAuth
    extras: dict[str, Any] = field(default_factory=dict)   # services sub-routers publish for each other


def build_cms(store: Store, cartridges: dict[str, Any]) -> tuple[CMS, APIRouter]:
    ctx = CMS(store=store, cartridges=cartridges, auth=StaffAuth(store, set(cartridges)))
    r = APIRouter()
    from prepzy_check.cms_auth_routes import build_cms_auth_router
    from prepzy_check.cms_content_routes import build_cms_content_router
    from prepzy_check.cms_allocation_routes import build_cms_allocation_router
    r.include_router(build_cms_auth_router(ctx))
    r.include_router(build_cms_content_router(ctx))
    r.include_router(build_cms_allocation_router(ctx))
    from prepzy_check.cms_ai_routes import build_cms_ai_router; r.include_router(build_cms_ai_router(ctx))  # docs/48 s.9
    from prepzy_check.cms_concept_routes import build_cms_concept_router
    r.include_router(build_cms_concept_router(ctx))                  # v0.22.1 Round 2: concept-mapping sign-off
    from prepzy_check.cms_control_routes import build_cms_control_router
    r.include_router(build_cms_control_router(ctx))                 # Round 4 session 4.6: control room, settings, changes
    from prepzy_check.commercial_cms import build_commercial_cms_router
    from prepzy_check.marketing_copy_cms import build_marketing_copy_router
    r.include_router(build_marketing_copy_router(ctx))
    r.include_router(build_commercial_cms_router(ctx))              # Round 5: funnel and commercial settings (two-person)
    from prepzy_check.cms_owner_routes import build_cms_owner_router
    r.include_router(build_cms_owner_router(ctx))                   # T1 rest: owner-only commercial and Checker V2 screens
    from prepzy_check.cms_gap_routes import build_cms_gap_router
    r.include_router(build_cms_gap_router(ctx))                     # Q2: content-gap feedback (draft requests only)
    from prepzy_check.cms_ratings_routes import build_cms_ratings_router
    r.include_router(build_cms_ratings_router(ctx))                 # 1 Dec owner request: in-app ratings and comments
    from prepzy_check.cms_gate_routes import build_cms_gate_router
    r.include_router(build_cms_gate_router(ctx))                    # backlog 3.1: question-gates audit (read-only)
    from prepzy_check.demo_requests import build_cms_demo_router
    r.include_router(build_cms_demo_router(ctx))                    # 1 Dec: demo requests (support.lookup, audited)
    from prepzy_check.cms_handwriting_routes import build_cms_handwriting_router
    r.include_router(build_cms_handwriting_router(ctx))             # D45: opted-in handwriting images export (Owner, audited)
    content = ctx.extras.get("content")
    if content is not None and "validation_failures" not in ctx.extras:
        # dashboards show the cached count of items failing validation (never runs the validator)
        ctx.extras["validation_failures"] = lambda cid: content.validation_counts(cid, run=False)["errors"]
    return ctx, r
