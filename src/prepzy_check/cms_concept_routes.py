"""CMS: subject-matter-expert sign-off for cross-exam concept mappings (v0.22.1, Round 2).

Evidence from one exam reaches another (pooled concept mastery, borrowed skill estimates) only through a mapping
an approver signed off for exactly the concept it names (intelligence.ConceptMappings). Listing needs
content.view; a decision needs concepts.review and exam scope over the mapping's cartridge. Every decision is
audited and append-only."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Request

from prepzy_check.errors import ApiError
from prepzy_check.intelligence import ConceptMappings


def build_cms_concept_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms/concept-mappings")
    mappings = ConceptMappings(ctx.store)

    @r.get("")
    def listing(request: Request) -> dict:
        staff = ctx.auth.require(request, "content.view")
        allowed = set(staff.scope(list(ctx.cartridges)))
        rows = [m for m in mappings.listing(ctx.cartridges) if m["cartridge"] in allowed]
        counts: dict[str, int] = {}
        for m in rows:
            counts[m["status"]] = counts.get(m["status"], 0) + 1
        return {"mappings": rows, "counts": counts,
                "rule": "Evidence crosses exams only through approved mappings; unreviewed, rejected or changed "
                        "mappings keep a skill's evidence inside its own exam."}

    @r.post("/{mapping}/review")
    async def review(mapping: str, request: Request) -> dict:
        cid = mapping.split(":", 1)[0]
        staff = ctx.auth.require(request, "concepts.review", cid)
        try:
            body = json.loads(await request.body() or b"{}")
        except ValueError:
            raise ApiError(422, "invalid_input", "the request body is not valid JSON") from None
        if not isinstance(body, dict):
            raise ApiError(422, "invalid_input", "the request body must be a JSON object")
        try:
            out = mappings.review(mapping, str(body.get("decision") or ""), staff.id, body.get("note"))
        except KeyError:
            raise HTTPException(status_code=404, detail="no such concept mapping") from None
        except ValueError as exc:
            raise ApiError(422, "invalid_input", str(exc)) from None
        ctx.auth.audit(staff.id, "concept_mapping." + out["decision"], cid, mapping,
                       json.dumps({"concept": out["concept"], "note": body.get("note")}, sort_keys=True))
        return out

    return r
