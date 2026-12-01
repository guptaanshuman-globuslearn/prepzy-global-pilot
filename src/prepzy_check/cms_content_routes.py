"""CMS content routes (docs/48_CMS.md section 4): items, validation, revisions, verdicts, preview, history.

Every route calls `ctx.auth.require(request, permission)` before anything else (401 without a staff
session, 403 without the permission), then checks the exam scope: a cartridge or revision outside the
staff member's scope answers 404, so scope does not leak ids. Request bodies are read as plain JSON
objects and checked by hand after the gate, so an unauthenticated request never sees a 422.
The workflow itself lives in cms_content.py (ContentService, published as ctx.extras["content"]).
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Request

from prepzy_check.cms_content import (
    CHECKLIST,
    EDITABLE_STATES,
    OPEN_STATES,
    STATES,
    VALIDATION_CODES,
    ContentError,
    ContentService,
    _key_responses,
    _snippet,
    field_diff,
    fixed_form_position,
    question_to_item,
    summary_of,
)
from prepzy_check.errors import ApiError

MAX_PER_PAGE = 100
_BODY = Body(default=None)       # any JSON (or none): checked by hand after the staff gate, never a 422 first
_CODES = {403: "forbidden", 404: "not_found", 409: "conflict", 422: "invalid_input"}


def _fail(exc: ContentError) -> ApiError:
    return ApiError(exc.status, _CODES.get(exc.status, "invalid_input"), exc.message, **exc.extra)


def _int(value: Any, default: int, lo: int, hi: int | None = None) -> int:
    try:
        n = int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        raise ApiError(422, "invalid_input", "page and per_page must be whole numbers") from None
    n = max(lo, n)
    return min(hi, n) if hi is not None else n


def _truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _obj(body: Any) -> dict[str, Any]:
    if body is None:
        return {}
    if not isinstance(body, dict):
        raise ApiError(422, "invalid_input", "the request body must be a JSON object")
    return body


def build_cms_content_router(ctx) -> APIRouter:
    svc = ContentService(ctx.store, ctx.cartridges, auth=ctx.auth, extras=ctx.extras)
    ctx.extras["content"] = svc                  # allocation and dashboards use the same service
    r = APIRouter(prefix="/v1/cms")
    db = ctx.store

    # ------------------------------------------------------------------ gate and lookups
    def gate(request: Request, permission: str, cartridge: str | None = None):
        """401/403 from the staff session first; then a cartridge outside the scope is a 404."""
        staff = ctx.auth.require(request, permission)
        if cartridge is not None:
            scoped(staff, permission, cartridge)
        return staff

    def scoped(staff, permission: str, cartridge: str) -> None:
        if cartridge not in ctx.cartridges or not staff.can(permission, cartridge):
            raise ApiError(404, "not_found", "no such cartridge or item")

    def revision_for(staff, permission: str, rev_id: str):
        try:
            rid = int(str(rev_id))
        except ValueError:
            raise ApiError(404, "not_found", "no such revision") from None
        row = db.one("SELECT * FROM content_revisions WHERE id=?", (rid,))
        if row is None or not staff.can(permission, row["cartridge"]):
            raise ApiError(404, "not_found", "no such revision")
        return row

    def names(ids) -> dict[str, str]:
        ids = sorted({i for i in ids if i and i != "system"})
        if not ids:
            return {}
        marks = ",".join("?" * len(ids))
        rows = db.all(f"SELECT id, name, email FROM staff_users WHERE id IN ({marks})", tuple(ids))
        return {row["id"]: (row["name"] or row["email"]) for row in rows}

    def rev_summary(row, people: dict[str, str]) -> dict[str, Any]:
        v = json.loads(row["validation_json"] or "{}")
        item = json.loads(row["item_json"])
        return {"id": int(row["id"]), "cartridge": row["cartridge"], "item_id": row["item_id"],
                "is_new": bool(row["is_new"]), "state": row["state"], "note": row["note"],
                "author": row["author"], "author_name": people.get(row["author"], ""),
                "reviewer": row["reviewer"], "reviewer_name": people.get(row["reviewer"] or "", ""),
                "approver": row["approver"], "approver_name": people.get(row["approver"] or "", ""),
                "created": str(row["created"]), "updated": str(row["updated"]),
                "submitted_at": row["submitted_at"], "reviewed_at": row["reviewed_at"],
                "approved_at": row["approved_at"], "published_at": row["published_at"],
                "warnings_ack": bool(row["warnings_ack"]), "base_hash": row["base_hash"],
                "validation": {"status": summary_of(v), "errors": len(v.get("errors") or []),
                               "warnings": len(v.get("warnings") or [])},
                "snippet": _snippet(item.get("question", "")) if isinstance(item, dict) else ""}

    def rev_people(rows) -> dict[str, str]:
        return names(x for row in rows for x in (row["author"], row["reviewer"], row["approver"]))

    def revision_detail(staff, rid: int, extra: dict | None = None) -> dict[str, Any]:
        row = db.one("SELECT * FROM content_revisions WHERE id=?", (rid,))
        cid, iid = row["cartridge"], row["item_id"]
        item = json.loads(row["item_json"])
        base = json.loads(row["base_json"]) if row["base_json"] else None
        live_q = ctx.cartridges[cid].questions.get(iid) if cid in ctx.cartridges else None
        live_hash = svc.hash_of(cid, live_q) if live_q is not None else None
        if row["state"] in OPEN_STATES and cid in ctx.cartridges:
            validation = svc.validate(cid, item, item_id=iid, is_new=bool(row["is_new"]), exclude_revision=rid)
        else:
            validation = json.loads(row["validation_json"] or "{}")
        comments = db.all("SELECT id, staff_id, body, at FROM revision_comments WHERE revision_id=? ORDER BY id",
                          (rid,))
        people = names([row["author"], row["reviewer"], row["approver"], *(c["staff_id"] for c in comments)])
        mine = row["author"] == staff.id
        state = row["state"]
        can_review = (staff.can("content.review", cid) and not mine
                      and (state == "in_review" or (state == "reviewed" and staff.can("content.approve", cid))))
        out = {"revision": rev_summary(row, people), "item": item, "base_item": base,
               "diff": field_diff(base, item), "validation": validation,
               "comments": [{"id": int(c["id"]), "staff_id": c["staff_id"],
                             "name": people.get(c["staff_id"], "system" if c["staff_id"] == "system" else ""),
                             "body": c["body"], "at": str(c["at"])} for c in comments],
               "live_hash": live_hash,
               "stale": bool(state in OPEN_STATES and not row["is_new"] and live_hash != row["base_hash"]),
               "can": {"edit": mine and state in EDITABLE_STATES and staff.can("content.draft", cid),
                       "submit": mine and state in EDITABLE_STATES and staff.can("content.draft", cid),
                       "withdraw": mine and state in OPEN_STATES,
                       "review": can_review,
                       "approve": staff.can("content.approve", cid) and not mine and state == "reviewed",
                       "comment": True}}
        if extra:
            out.update(extra)
        return out

    def serving_states(cid: str) -> dict[str, tuple[str, str, str]]:
        return {row["item_id"]: (row["state"], row["reason"], str(row["updated"])) for row in db.all(
            "SELECT item_id, state, reason, updated FROM item_status WHERE cartridge=?", (cid,))}

    def last_verdicts(cid: str, item_id: str | None = None) -> dict[str, Any]:
        sql = "SELECT id, item_id, verdict, content_hash, reviewer, at FROM item_reviews WHERE cartridge=?"
        args: tuple = (cid,)
        if item_id is not None:
            sql, args = sql + " AND item_id=?", (cid, item_id)
        out: dict[str, Any] = {}
        for row in db.all(sql + " ORDER BY id", args):
            out[row["item_id"]] = row
        return out

    def open_reports(cid: str) -> dict[str, int]:
        return {row["item_id"]: int(row["n"]) for row in db.all(
            "SELECT item_id, COUNT(*) AS n FROM item_reports WHERE cartridge=? AND status='open' GROUP BY item_id",
            (cid,))}

    def open_revisions(cid: str) -> dict[str, int]:
        return {row["item_id"]: int(row["id"]) for row in db.all(
            "SELECT item_id, MAX(id) AS id FROM content_revisions WHERE cartridge=? AND state IN "
            "('draft','in_review','changes_requested','reviewed') GROUP BY item_id", (cid,))}

    def verdict_view(row, cid: str, q, people: dict[str, str] | None = None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {"verdict": row["verdict"], "at": str(row["at"]), "reviewer": row["reviewer"],
                **({"reviewer_name": people.get(row["reviewer"], "")} if people is not None else {}),
                "current": q is not None and row["content_hash"] == svc.hash_of(cid, q)}

    # ------------------------------------------------------------------ exams and items
    @r.get("/exams")
    def exams(request: Request) -> dict:
        staff = gate(request, "content.view")
        out = []
        for cid in staff.scope(sorted(ctx.cartridges)):
            cart = ctx.cartridges[cid]
            kinds = {"human": 0, "helper": 0, "template": 0}
            for q in cart.questions.values():
                kinds[svc.kind_of(cid, q)] += 1
            cms = len(svc._overlay.get(cid, {}))
            pulled = db.one("SELECT COUNT(*) AS n FROM item_status WHERE cartridge=? AND state='pulled'", (cid,))
            revs = db.one("SELECT COUNT(*) AS n FROM content_revisions WHERE cartridge=? AND state IN "
                          "('draft','in_review','changes_requested','reviewed')", (cid,))
            out.append({"id": cid, "name": cart.name, "exam": cart.exam, "items": len(cart.questions),
                        "by_source": {"file": len(cart.questions) - cms, "cms": cms}, "by_author_kind": kinds,
                        "pulled": int(pulled["n"]), "open_revisions": int(revs["n"]),
                        "skills": [{"id": k, "name": v.get("name", k), "content_area": v.get("content_area")}
                                   for k, v in cart.skills.items()],
                        "content_areas": list(cart.content_areas), "answer_formats": list(cart.answer_formats)})
        return {"exams": out, "validation_codes": VALIDATION_CODES, "checklist": list(CHECKLIST)}

    # ------------------------------------------------------------------ automated content review (v0.22.1)
    @r.get("/auto-review")
    def auto_review_status(request: Request) -> dict:
        """The file-based automated review (tools auto-review, docs/58), shown beside the CMS's own two-person
        workflow. It is a SEPARATE publishing path: items it serves were approved by code from model translations,
        never by a person, and are labelled so."""
        from prepzy_check import auto_review
        staff = gate(request, "content.view")
        out = []
        for cid in staff.scope(sorted(ctx.cartridges)):
            path = getattr(ctx.cartridges[cid], "path", None)
            if path is None or not (Path(path) / "review").is_dir():
                continue
            out.append({"cartridge": cid, **auto_review.status(path)})
        return {"cartridges": out, "publishing_path": "auto_review (code-approved; not human or SME verified)"}

    @r.get("/items")
    def list_items(request: Request, cartridge: str | None = None, q: str | None = None, skill: str | None = None,
                   content_area: str | None = None, serving: str | None = None, review: str | None = None,
                   source: str | None = None, author_kind: str | None = None, answer_format: str | None = None,
                   validation: str | None = None, page: str | None = None, per_page: str | None = None) -> dict:
        staff = gate(request, "content.view")
        if not cartridge:
            raise ApiError(422, "invalid_input", "name a cartridge")
        scoped(staff, "content.view", cartridge)
        page_n, size = _int(page, 1, 1), _int(per_page, 50, 1, MAX_PER_PAGE)
        cart = ctx.cartridges[cartridge]
        states = serving_states(cartridge)
        verdicts = last_verdicts(cartridge)
        reports = open_reports(cartridge)
        revs = open_revisions(cartridge)
        needle = (q or "").strip().casefold()
        picked = []
        for qu in cart.questions.values():
            if skill and qu.skill != skill or content_area and qu.content_area != content_area:
                continue
            if answer_format and qu.answer_format != answer_format:
                continue
            if needle and needle not in qu.id.casefold() and needle not in qu.question.casefold():
                continue
            if serving and states.get(qu.id, ("live",))[0] != serving:
                continue
            if source and svc.source_of(cartridge, qu.id) != source:
                continue
            if author_kind and svc.kind_of(cartridge, qu) != author_kind:
                continue
            if review:
                v = verdicts.get(qu.id)
                current = v is not None and v["content_hash"] == svc.hash_of(cartridge, qu)
                label = "unreviewed" if not current else v["verdict"]
                if review == "stale":
                    if v is None or current:
                        continue
                elif review == "reviewed":
                    if not current:
                        continue
                elif label != review:
                    continue
            if validation and svc.cached_validation(cartridge, qu) != validation:
                continue
            picked.append(qu)
        rows = []
        for qu in picked[(page_n - 1) * size: page_n * size]:
            st = states.get(qu.id, ("live", "", ""))
            rows.append({"item_id": qu.id, "skill": qu.skill, "content_area": qu.content_area,
                         "answer_format": qu.answer_format, "difficulty": qu.difficulty, "task_type": qu.task_type,
                         "snippet": _snippet(qu.question), "serving_state": st[0],
                         "source": svc.source_of(cartridge, qu.id), "author_kind": svc.kind_of(cartridge, qu),
                         "last_verdict": verdict_view(verdicts.get(qu.id), cartridge, qu),
                         "open_reports": reports.get(qu.id, 0), "open_revision_id": revs.get(qu.id),
                         "validation": svc.cached_validation(cartridge, qu)})
        return {"cartridge": cartridge, "page": page_n, "per_page": size, "total": len(picked), "items": rows}

    @r.get("/items/{cartridge}/{item_id}")
    def item_detail(request: Request, cartridge: str, item_id: str) -> dict:
        gate(request, "content.view", cartridge)
        try:
            qu, held = svc.question_or_held(cartridge, item_id)
            if held is None:
                validation = svc.validate_live(cartridge, item_id)
                item = svc.item_dict(cartridge, item_id)
            else:                                   # held back by the serve gate: shown read-only, never served from here
                raw = svc._raw_for(cartridge).get(item_id)
                item = dict(raw[0]) if raw is not None else question_to_item(qu)
                item.setdefault("exam", qu.exam)
                validation = svc.validate(cartridge, item, item_id=item_id, is_new=False)
        except ContentError as exc:
            raise _fail(exc) from exc
        st = db.one("SELECT state, reason, updated FROM item_status WHERE cartridge=? AND item_id=?",
                    (cartridge, item_id))
        revs = db.all("SELECT * FROM content_revisions WHERE cartridge=? AND item_id=? ORDER BY id DESC",
                      (cartridge, item_id))
        reviews = db.all("SELECT * FROM item_reviews WHERE cartridge=? AND item_id=? ORDER BY id DESC",
                         (cartridge, item_id))
        people = names([*(x for row in revs for x in (row["author"], row["reviewer"], row["approver"])),
                        *(row["reviewer"] for row in reviews)])
        h = svc.hash_of(cartridge, qu)
        from prepzy_check.reports import REASONS
        by_reason: dict[str, dict] = {}
        for row in db.all("SELECT reason, status, COUNT(*) AS n FROM item_reports WHERE cartridge=? AND item_id=? "
                          "GROUP BY reason, status", (cartridge, item_id)):
            e = by_reason.setdefault(row["reason"], {"label": REASONS.get(row["reason"], row["reason"]),
                                                     "open": 0, "total": 0})
            e["total"] += int(row["n"])
            if row["status"] == "open":
                e["open"] += int(row["n"])
        pub = db.one("SELECT revision_id, published_at FROM content_published WHERE cartridge=? AND item_id=?",
                     (cartridge, item_id))
        open_rev = next((int(row["id"]) for row in revs if row["state"] in OPEN_STATES), None)
        return {"cartridge": cartridge, "item_id": item_id, "item": item, "content_hash": h,
                "held_back": held, "read_only": held is not None,
                "source": svc.source_of(cartridge, item_id), "author_kind": svc.kind_of(cartridge, qu),
                "serving": {"state": st["state"] if st else "live", "reason": st["reason"] if st else "",
                            "updated": str(st["updated"]) if st else None},
                "validation": validation, "fixed_form": fixed_form_position(cartridge, qu),
                "published": ({"revision_id": int(pub["revision_id"]), "published_at": str(pub["published_at"])}
                              if pub else None),
                "open_revision_id": open_rev,
                "revisions": [rev_summary(row, people) for row in revs],
                "reviews": [{"id": int(row["id"]), "verdict": row["verdict"],
                             "checklist": json.loads(row["checklist"] or "{}"), "notes": row["notes"],
                             "reviewer": row["reviewer"], "reviewer_name": people.get(row["reviewer"], ""),
                             "at": str(row["at"]), "content_hash": row["content_hash"],
                             "current": row["content_hash"] == h} for row in reviews],
                "reports": {"open": sum(e["open"] for e in by_reason.values()),
                            "total": sum(e["total"] for e in by_reason.values()), "by_reason": by_reason}}

    @r.get("/items/{cartridge}/{item_id}/preview")
    def preview(request: Request, cartridge: str, item_id: str, revision: str | None = None) -> dict:
        staff = gate(request, "content.view", cartridge)
        from prepzy_check.practice import grade, public
        if revision:
            row = revision_for(staff, "content.view", revision)
            if row["cartridge"] != cartridge or row["item_id"] != item_id:
                raise ApiError(404, "not_found", "no such revision for this item")
            try:
                qu = ctx.cartridges[cartridge].item_to_question(json.loads(row["item_json"]))
            except Exception as exc:
                raise ApiError(422, "invalid_input", f"this revision does not load as a question: {exc}") from exc
        else:
            try:
                qu, _held = svc.question_or_held(cartridge, item_id)
            except ContentError as exc:
                raise _fail(exc) from exc

        def graded(resp: Any) -> dict | None:
            try:
                return dataclasses.asdict(grade(qu, resp))
            except (ValueError, TypeError, KeyError, ArithmeticError):
                return None

        keys = _key_responses(qu) or []
        traps = []
        for i, t in enumerate(qu.traps):
            resp: Any = t.answer
            if qu.answer_format == "multiple_choice_multi":
                resp = [x for x in str(t.answer).replace(",", " ").split() if x]
            traps.append({"index": i, "answer": t.answer, "choice_text": qu.choices.get(str(t.answer).upper()),
                          "error_type": t.error_type, "misconception": t.misconception, "feedback": graded(resp)})
        return {"cartridge": cartridge, "item_id": item_id, "revision_id": int(revision) if revision else None,
                "before": public(qu),
                "after": {"correct_answer": qu.display_answer(), "key_response": keys[0] if keys else None,
                          "on_correct": graded(keys[0]) if keys else None, "solution": list(qu.solution),
                          "faster_method": qu.faster_method, "traps": traps}}

    @r.get("/items/{cartridge}/{item_id}/history")
    def history(request: Request, cartridge: str, item_id: str) -> dict:
        gate(request, "content.view", cartridge)
        revs = db.all("SELECT * FROM content_revisions WHERE cartridge=? AND item_id=? ORDER BY id", (cartridge, item_id))
        live = ctx.cartridges[cartridge].questions.get(item_id)
        if live is None and not revs and svc.held_back(cartridge, item_id) is None:
            raise ApiError(404, "not_found", "no such item")
        reviews = db.all("SELECT * FROM item_reviews WHERE cartridge=? AND item_id=? ORDER BY id", (cartridge, item_id))
        audit = db.all("SELECT * FROM cms_audit WHERE cartridge=? AND item_id=? ORDER BY id", (cartridge, item_id))
        rev_ids = [int(x["id"]) for x in revs]
        comments = db.all(f"SELECT * FROM revision_comments WHERE revision_id IN ({','.join('?' * len(rev_ids))}) "
                          "ORDER BY id", tuple(rev_ids)) if rev_ids else []
        people = names([*(x for row in revs for x in (row["author"], row["reviewer"], row["approver"])),
                        *(x["reviewer"] for x in reviews), *(x["staff_id"] for x in audit),
                        *(x["staff_id"] for x in comments)])
        h = svc.hash_of(cartridge, live) if live is not None else None
        events: list[dict] = []
        for row in revs:
            events.append({"kind": "revision", "at": str(row["created"]), "revision_id": int(row["id"]),
                           "state": row["state"], "is_new": bool(row["is_new"]), "staff_id": row["author"],
                           "staff_name": people.get(row["author"], ""), "note": row["note"]})
        for row in reviews:
            events.append({"kind": "verdict", "at": str(row["at"]), "review_id": int(row["id"]),
                           "verdict": row["verdict"], "checklist": json.loads(row["checklist"] or "{}"),
                           "notes": row["notes"], "staff_id": row["reviewer"],
                           "staff_name": people.get(row["reviewer"], ""), "content_hash": row["content_hash"],
                           "current": row["content_hash"] == h})
        for row in comments:
            events.append({"kind": "comment", "at": str(row["at"]), "revision_id": int(row["revision_id"]),
                           "comment_id": int(row["id"]), "staff_id": row["staff_id"],
                           "staff_name": people.get(row["staff_id"], ""), "body": row["body"]})
        for row in audit:
            events.append({"kind": "audit", "at": str(row["at"]), "audit_id": int(row["id"]),
                           "action": row["action"], "staff_id": row["staff_id"],
                           "staff_name": people.get(row["staff_id"], ""), "detail": row["detail"]})
        order = {"revision": 0, "comment": 1, "verdict": 2, "audit": 3}
        events.sort(key=lambda e: (e["at"], order[e["kind"]]), reverse=True)
        return {"cartridge": cartridge, "item_id": item_id, "content_hash": h, "events": events}

    @r.post("/items/{cartridge}/{item_id}/verify")
    def verify(request: Request, cartridge: str, item_id: str, body: Any = _BODY) -> dict:
        staff = gate(request, "content.verify", cartridge)
        b = _obj(body)
        try:
            review = svc.verify(staff, cartridge, item_id, str(b.get("verdict") or ""), b.get("checklist"),
                                str(b.get("notes") or ""))
        except ContentError as exc:
            raise _fail(exc) from exc
        return {"cartridge": cartridge, "item_id": item_id, "review": review}

    # ------------------------------------------------------------------ validation and revisions
    @r.post("/validate")
    def validate(request: Request, body: Any = _BODY) -> dict:
        staff = gate(request, "content.view")
        b = _obj(body)
        cid = str(b.get("cartridge") or "")
        scoped(staff, "content.view", cid)
        item = b.get("item")
        iid = b.get("item_id") or None
        if iid is not None and iid not in ctx.cartridges[cid].questions:
            raise ApiError(404, "not_found", "no such item")
        if iid is not None and isinstance(item, dict):
            item = {**item, "id": iid}
        is_new = iid is None and not (isinstance(item, dict) and item.get("id") in ctx.cartridges[cid].questions)
        if is_new and isinstance(item, dict) and not item.get("id"):
            item = {**item, "id": f"cms-{cid}-new"}         # the real id is assigned when the revision is saved
        v = svc.validate(cid, item, item_id=iid, is_new=is_new)
        return {**v, "is_new": is_new}

    @r.post("/revisions")
    def create_revision(request: Request, body: Any = _BODY) -> dict:
        staff = gate(request, "content.draft")
        b = _obj(body)
        cid = str(b.get("cartridge") or "")
        scoped(staff, "content.draft", cid)
        try:
            rid = svc.create_revision(staff, cid, b.get("item"), item_id=b.get("item_id") or None,
                                      note=str(b.get("note") or ""))
        except ContentError as exc:
            raise _fail(exc) from exc
        return revision_detail(staff, rid)

    @r.get("/revisions")
    def list_revisions(request: Request, state: str | None = None, cartridge: str | None = None,
                       mine: str | None = None, item_id: str | None = None, page: str | None = None,
                       per_page: str | None = None) -> dict:
        staff = gate(request, "content.view")
        page_n, size = _int(page, 1, 1), _int(per_page, 50, 1, MAX_PER_PAGE)
        where, args = [], []
        if cartridge:
            scoped(staff, "content.view", cartridge)
            where.append("cartridge=?")
            args.append(cartridge)
        elif not staff.all_exams:
            scope = staff.scope(sorted(ctx.cartridges))
            if not scope:
                return {"page": page_n, "per_page": size, "total": 0, "revisions": []}
            where.append(f"cartridge IN ({','.join('?' * len(scope))})")
            args.extend(scope)
        if state:
            wanted = [s.strip() for s in state.split(",") if s.strip()]
            bad = [s for s in wanted if s not in STATES and s != "open"]
            if bad:
                raise ApiError(422, "invalid_input", f"unknown state: {', '.join(bad)}")
            if "open" in wanted:
                wanted = [s for s in wanted if s != "open"] + list(OPEN_STATES)
            where.append(f"state IN ({','.join('?' * len(wanted))})")
            args.extend(wanted)
        if _truthy(mine):
            where.append("author=?")
            args.append(staff.id)
        if item_id:
            where.append("item_id=?")
            args.append(item_id)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        total = db.one(f"SELECT COUNT(*) AS n FROM content_revisions{clause}", tuple(args))["n"]
        rows = db.all(f"SELECT * FROM content_revisions{clause} ORDER BY updated DESC, id DESC LIMIT ? OFFSET ?",
                      (*args, size, (page_n - 1) * size))
        people = rev_people(rows)
        return {"page": page_n, "per_page": size, "total": int(total),
                "revisions": [rev_summary(row, people) for row in rows]}

    @r.get("/revisions/{rev_id}")
    def get_revision(request: Request, rev_id: str) -> dict:
        staff = gate(request, "content.view")
        row = revision_for(staff, "content.view", rev_id)
        return revision_detail(staff, int(row["id"]))

    @r.put("/revisions/{rev_id}")
    def update_revision(request: Request, rev_id: str, body: Any = _BODY) -> dict:
        staff = gate(request, "content.draft")
        row = revision_for(staff, "content.draft", rev_id)
        b = _obj(body)
        try:
            svc.update_revision(staff, int(row["id"]), item=b.get("item"),
                                note=None if b.get("note") is None else str(b.get("note")),
                                rebase=bool(b.get("rebase")))
        except ContentError as exc:
            raise _fail(exc) from exc
        return revision_detail(staff, int(row["id"]))

    def _action(staff, rev_id: str, permission: str, fn) -> dict:
        row = revision_for(staff, permission, rev_id)
        try:
            extra = fn(staff, int(row["id"]))
        except ContentError as exc:
            raise _fail(exc) from exc
        return revision_detail(staff, int(row["id"]), extra if isinstance(extra, dict) else None)

    @r.post("/revisions/{rev_id}/submit")
    def submit(request: Request, rev_id: str) -> dict:
        return _action(gate(request, "content.draft"), rev_id, "content.draft", svc.submit)

    @r.post("/revisions/{rev_id}/review")
    def review(request: Request, rev_id: str, body: Any = _BODY) -> dict:
        staff = gate(request, "content.review")
        b = _obj(body)
        return _action(staff, rev_id, "content.review", lambda s, rid: svc.review(
            s, rid, str(b.get("decision") or ""), str(b.get("comment") or ""), bool(b.get("warnings_ack"))))

    @r.post("/revisions/{rev_id}/approve")
    def approve(request: Request, rev_id: str, body: Any = _BODY) -> dict:
        staff = gate(request, "content.approve")
        b = _obj(body)
        ov, mine = _override(staff, b)
        return _action(staff, rev_id, "content.approve",
                       lambda s, rid: {"published": svc.approve(s, rid, str(b.get("comment") or ""),
                                                                override=ov, self_approve=mine)})

    def _override(staff, b: dict) -> tuple[bool, bool]:
        """(override, self_approve): only the Owner (admin), only while the platform setting allows. self_approve is
        always False: owner decision D6 keeps the two-person rule for every identity, so the old platform switch
        `admin_self_approve` no longer waives it."""
        if not b.get("override"):
            return False, False
        ps = ctx.extras.get("platform")
        cfg = ps.get() if ps is not None else {"admin_override": True, "admin_self_approve": False}
        if staff.role not in ("admin", "owner"):
            raise ApiError(403, "forbidden", "only an admin can override the validator")
        if not cfg.get("admin_override"):
            raise ApiError(403, "forbidden", "the admin override is switched off in Platform settings")
        return True, False

    @r.post("/revisions/bulk-approve")
    def bulk_approve(request: Request, body: Any = _BODY) -> dict:
        """Approve and publish many revisions in one call. Each one is judged on its own (same rules as a single
        approve, or the admin override when `override` is true) and reported on its own: one failure never
        stops the rest."""
        staff = gate(request, "content.approve")
        b = _obj(body)
        ids = b.get("ids")
        if not isinstance(ids, list) or not ids or len(ids) > 500 or any(isinstance(i, bool) or not isinstance(i, int) for i in ids):
            raise ApiError(422, "invalid_input", "ids must be a list of 1 to 500 revision numbers")
        ov, mine = _override(staff, b)
        comment = str(b.get("comment") or "")
        results = []
        for rid in dict.fromkeys(ids):
            try:
                row = svc.revision(rid)
                if not staff.can("content.approve", row["cartridge"]):
                    raise ContentError(404, "no such revision")
                svc.approve(staff, rid, comment, override=ov, self_approve=mine)
                results.append({"id": rid, "ok": True, "cartridge": row["cartridge"], "item_id": row["item_id"]})
            except ContentError as exc:
                results.append({"id": rid, "ok": False, "status": exc.status, "error": exc.message})
            except Exception as exc:                        # noqa: BLE001 - report and carry on
                results.append({"id": rid, "ok": False, "status": 500, "error": str(exc)[:200]})
        done = sum(1 for x in results if x["ok"])
        ctx.auth.audit(staff.id, "content.bulk_approve", "", "",
                       f"{done} of {len(results)} published" + (" with admin override" if ov else ""))
        return {"published": done, "failed": len(results) - done, "override": ov, "results": results}

    @r.post("/revisions/{rev_id}/withdraw")
    def withdraw(request: Request, rev_id: str) -> dict:
        return _action(gate(request, "content.draft"), rev_id, "content.draft", svc.withdraw)

    @r.post("/revisions/{rev_id}/comments")
    def comment(request: Request, rev_id: str, body: Any = _BODY) -> dict:
        staff = gate(request, "content.view")
        b = _obj(body)
        return _action(staff, rev_id, "content.view",
                       lambda s, rid: {"comment_id": svc.comment(s, rid, str(b.get("body") or ""))})

    return r
