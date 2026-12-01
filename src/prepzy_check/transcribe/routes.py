"""/v1/transcriptions: upload -> read -> review/confirm -> check, behind PREPZY_TRANSCRIPTION_V2 (docs/54).

    POST /v1/transcriptions                       photos/PDF -> submission with version 1 (lines, candidates)
    GET  /v1/transcriptions/{id}                  the latest version, candidates, pages, history
    GET  /v1/transcriptions/{id}/pages/{n}        the page view (owner only, never cached)
    POST /v1/transcriptions/{id}/confirm          the student's choices/edits -> a new version
    POST /v1/transcriptions/{id}/check            hand the accepted/confirmed version to the existing checker

The check unit is taken when the photo is read (a paid model may be called) and given back if reading
fails. Checking a version is refused (409) while any line still needs the student, so an uncertain
reading never reaches the checker as if it were verified. The checker itself is the existing one, used
exactly as typed working is: this module never decides correctness.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Callable

from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from prepzy_check.errors import ApiError
from prepzy_check.transcribe import ingest, pipeline, store, structure

MAX_VERSIONS = 30                  # confirmations per submission; stops a loop from filling the table
# Handwriting is read only for the sections whose working the checker proves (the same four as the app's
# CHECKER_EXAMS and the public site). Verbal and English sections have no working to check.
SUPPORTED_CARTRIDGES = frozenset({"sat_math", "act_math", "gre_quant", "gmat_quant"})


def enabled(env=None) -> bool:
    env = os.environ if env is None else env
    return env.get("PREPZY_TRANSCRIPTION_V2", "").strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Deps:
    db: object
    cartridges: dict
    bearer_student: Callable[[str | None], str]
    require_consent: Callable[[str, str], None]
    billing: Callable[[], object]
    reader: Callable[[], object | None]
    ai_scope: Callable[[str, str], object]
    ai_paused_error: Callable[[object, str], HTTPException | None]
    run_check: Callable[[object], object]           # api.run: CheckRequest -> CheckResult
    remember: Callable[[object, str], object]
    withdrawn: Callable[[str, str | None], bool]
    verifier_version: str


class Action(BaseModel):
    key: str = Field(max_length=40)
    action: str = Field(pattern="^(confirm|choose|edit|remove|insert_after|replace_text)$")
    rank: int | None = Field(default=None, ge=1, le=20)
    text: str | None = Field(default=None, max_length=12000)     # 500 per line is enforced in pipeline


class ConfirmBody(BaseModel):
    version: int = Field(ge=1)
    actions: list[Action] = Field(min_length=1, max_length=200)


class CheckBody(BaseModel):
    version: int = Field(ge=1)


def build_router(deps: Deps) -> APIRouter:
    router = APIRouter()
    from prepzy_check.flags import Flags
    flags = Flags(deps.db)              # staged rollout and automatic pause (owner decision D8)

    def gate() -> None:
        if not enabled():
            raise HTTPException(status_code=404, detail="Not Found")

    def owned(sid: str, student: str):
        row = store.submission(deps.db, sid, student)
        if row is None:                   # another student's id looks exactly like a missing one
            raise HTTPException(status_code=404, detail="transcription not found")
        return row

    def view(sid: str, student: str) -> dict:
        sub = owned(sid, student)
        latest = store.latest_version(deps.db, sid, student)
        cands = store.candidates(deps.db, sid, student)
        lines = json.loads(latest["lines_json"]) if latest else []
        for ln in lines:
            ln["candidates"] = cands.get(ln["key"], [])
        sig = None
        result = None
        if latest is not None:
            sig = store.signature(pipeline.handoff_text(lines), deps.verifier_version)
            done = store.handoff_for(deps.db, sid, student, latest["version_no"], sig)
            result = json.loads(done["result_json"]) if done and done["result_json"] else None
        return {
            "id": sid, "status": sub["status"], "cartridge": sub["cartridge"], "question_id": sub["question_id"],
            "modality": sub["modality"], "created": sub["created"],
            "version": latest["version_no"] if latest else None,
            "version_status": latest["status"] if latest else None,
            "ready_to_check": bool(latest and latest["status"] == "accepted"),
            "lines": lines,
            "structures": json.loads(latest["structures_json"]) if latest else [],
            "pages": [{"index": p["page_index"], "source_page": p["source_page"],
                       "width": p["view_width"], "height": p["view_height"],
                       "quality": json.loads(p["quality_json"])} for p in store.pages(deps.db, sid, student)],
            "originals": [{"index": a["asset_index"], "media_type": a["media_type"], "bytes": a["size_bytes"],
                           "sha256": a["sha256"]} for a in store.assets(deps.db, sid, student)],
            "runs": [dict(r) for r in store.runs(deps.db, sid, student)],
            "history": [dict(v) for v in store.versions(deps.db, sid, student)],
            "result": result,
            "message": ("Every line is accepted or confirmed: you can check it." if latest and latest["status"] ==
                        "accepted" else "Check each highlighted line against your page before checking."),
        }

    @router.post("/v1/transcriptions")
    async def create(cartridge: str = Form(...), question_id: str | None = Form(None),
                     question_text: str | None = Form(None, max_length=4000),
                     files: list[UploadFile] = File(...),
                     authorization: str | None = Header(default=None)) -> dict:
        gate()
        student = deps.bearer_student(authorization)
        if not flags.allows("transcription_v2", student, exam=cartridge):
            raise HTTPException(status_code=404, detail="Not Found")      # outside the rollout cohort, or paused
        deps.require_consent(student, "Photo checking")
        from prepzy_check import consent as consent_mod
        if not consent_mod.transcription_consent_ok(deps.db, student):
            raise HTTPException(status_code=403, detail="Your guardian approved an earlier consent text that said "
                                "photos are not stored. Handwriting review keeps your pages for 30 days, so please "
                                "ask your guardian to approve again from Settings.")
        if cartridge not in deps.cartridges:
            raise HTTPException(status_code=422, detail="unknown cartridge")
        if cartridge not in SUPPORTED_CARTRIDGES:
            raise ApiError(422, "exam_not_supported", "Handwritten working is checked for SAT Math, ACT Math, "
                           "GRE Quant and GMAT Quant.")
        from prepzy_check import catalog
        if catalog.is_coming_soon(cartridge):
            raise ApiError(403, "coming_soon", "Checking for this exam is coming soon. Maths for the SAT, GRE and "
                                               "GMAT is open now.")
        if question_id and deps.withdrawn(cartridge, question_id):
            raise HTTPException(status_code=409, detail="This question has been withdrawn while we check a "
                                "problem reported with it. No check was used.")
        if not files or len(files) > ingest.MAX_FILES + 1:          # + 1: the on-screen pad's stroke record
            raise ApiError(422, "upload_rejected", f"Upload between 1 and {ingest.MAX_FILES} files.")
        uploads = []
        for f in files:
            data = await f.read(ingest.MAX_FILE_BYTES + 1)
            if len(data) > ingest.MAX_FILE_BYTES:
                raise ApiError(422, "upload_rejected", f"Each file must be under "
                               f"{ingest.MAX_FILE_BYTES // 1_000_000} MB. Crop the page or upload fewer pages.")
            uploads.append(data)
        try:
            assets, pages = ingest.ingest(uploads)
        except ingest.IngestError as exc:
            raise ApiError(422, "upload_rejected", str(exc)) from exc
        reader = deps.reader()
        if reader is None:
            raise HTTPException(status_code=501, detail="handwriting reading is not available on this server")
        billing = deps.billing()
        try:
            billing.consume(student, "check")
        except Exception as exc:          # BillingError: the daily/plan limit
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        sid = None
        try:
            sid = store.create_submission(deps.db, student, cartridge, question_id, question_text, assets, pages)
            from engine.providers.base import ProviderError
            with deps.ai_scope(student, "photo_check") as attr:
                try:
                    readings = pipeline.read_pages(reader, pages, question_text)
                except ProviderError as exc:
                    paused = deps.ai_paused_error(attr, "The photo was not read, the check")
                    raise (paused or HTTPException(status_code=503, detail="the handwriting reader is "
                                                   "unavailable; no check was used")) from exc
            config = {"accept": pipeline.accept_threshold(),
                      "question_context": pipeline.question_context_enabled(),
                      "transform": "tx-transform-1"}
            lines, unreadable = [], 0
            for r in readings:
                store.record_reading(deps.db, sid, student, r, config)
                lines.extend(r.lines)
                unreadable += r.status == "unreadable"
            stored = pipeline.version_lines(lines)
            status = pipeline.version_status(stored, unreadable)
            store.add_version(deps.db, sid, student, parent_no=None, method="recognition", actor="reader",
                              lines=stored, structures=structure.structures(stored),
                              parser_version=structure.PARSER_VERSION, status=status)
            store.set_status(deps.db, sid, "unreadable" if status == "unreadable" else "review")
        except BaseException:
            # The pages were not read (a reader outage, a pause, a bug): the unit goes back and the student's
            # pages are deleted now, since nothing was produced to review and they must upload again anyway.
            # Only the submission row stays (status failed, unit refunded) until the retention purge, as the
            # record that a unit was taken and returned. An upload refused before reading (IngestError,
            # unsupported exam, limits) stores nothing at all.
            billing.refund(student, "check")
            if sid is not None:
                try:
                    store.discard_evidence(deps.db, sid, student)
                    store.set_status(deps.db, sid, "failed", "refunded")
                except Exception:          # noqa: BLE001 - the refund matters more than the clean-up
                    pass
            raise
        return view(sid, student)

    @router.get("/v1/transcriptions/{sid}")
    def get(sid: str, authorization: str | None = Header(default=None)) -> dict:
        gate()
        return view(sid, deps.bearer_student(authorization))

    @router.get("/v1/transcriptions/{sid}/pages/{index}")
    def page(sid: str, index: int, authorization: str | None = Header(default=None)) -> Response:
        gate()
        student = deps.bearer_student(authorization)
        owned(sid, student)
        data = store.page_view(deps.db, sid, student, index)
        if data is None:
            raise HTTPException(status_code=404, detail="page not found")
        return Response(content=data, media_type="image/jpeg",
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

    @router.delete("/v1/transcriptions/{sid}")
    def discard(sid: str, authorization: str | None = Header(default=None)) -> dict:
        """The student discards an upload: the originals, readings and versions are deleted now, not at the
        30-day purge. A check unit already used for reading is not returned (the reading happened)."""
        gate()
        student = deps.bearer_student(authorization)
        if not store.delete_submission(deps.db, sid, student):
            raise HTTPException(status_code=404, detail="transcription not found")
        return {"deleted": True}

    @router.post("/v1/transcriptions/{sid}/confirm")
    def confirm(sid: str, body: ConfirmBody, authorization: str | None = Header(default=None)) -> dict:
        gate()
        student = deps.bearer_student(authorization)
        owned(sid, student)
        latest = store.latest_version(deps.db, sid, student)
        if latest is None:
            raise HTTPException(status_code=409, detail="nothing has been read yet")
        if body.version != latest["version_no"]:
            raise ApiError(409, "version_changed", "this transcription changed in another window; reload it",
                           headers={"X-Current-Version": str(latest["version_no"])})
        if latest["version_no"] >= MAX_VERSIONS:
            raise HTTPException(status_code=409, detail="too many changes to one upload; upload the page again")
        try:
            lines = pipeline.apply_confirmations(json.loads(latest["lines_json"]),
                                                 store.candidates(deps.db, sid, student),
                                                 [a.model_dump() for a in body.actions])
        except pipeline.ConfirmationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        status = pipeline.version_status(lines)
        try:
            store.add_version(deps.db, sid, student, parent_no=latest["version_no"], method="student_review",
                              actor="student", lines=lines, structures=structure.structures(lines),
                              parser_version=structure.PARSER_VERSION, status=status)
        except store.VersionConflict as exc:
            raise ApiError(409, "version_changed", "this transcription changed in another window; reload it") from exc
        return view(sid, student)

    @router.post("/v1/transcriptions/{sid}/check")
    def check(sid: str, body: CheckBody, authorization: str | None = Header(default=None)):
        gate()
        student = deps.bearer_student(authorization)
        deps.require_consent(student, "Photo checking")
        sub = owned(sid, student)
        if sub["unit_state"] == "refunded":
            raise HTTPException(status_code=409, detail="this upload was not read; upload it again")
        latest = store.latest_version(deps.db, sid, student)
        if latest is None or body.version != latest["version_no"]:
            raise ApiError(409, "version_changed", "check the latest version of your working; reload it")
        if latest["status"] != "accepted":
            raise ApiError(409, "lines_need_you", "some lines still need you: confirm, correct or remove them first")
        lines = json.loads(latest["lines_json"])
        text = pipeline.handoff_text(lines)
        if not text:
            raise HTTPException(status_code=409, detail="there is no working left to check")
        sig = store.signature(text, deps.verifier_version)
        done = store.handoff_for(deps.db, sid, student, latest["version_no"], sig)
        if done is not None and done["result_json"]:
            return json.loads(done["result_json"])        # same text, same verifier: never run or bill twice
        from prepzy_check.checker import CheckRequest
        with deps.ai_scope(student, "photo_check"):
            result = deps.run_check(CheckRequest(cartridge=sub["cartridge"], question_id=sub["question_id"],
                                                 question_text=sub["question_text"],
                                                 working_text="\n".join(text)))
        result = deps.remember(result, student, f"transcription:{sub['modality']}", f"tx:{sid}:{latest['version_no']}")
        payload = json.loads(result.model_dump_json())
        payload["transcription"] = {"id": sid, "version": latest["version_no"], "signature": sig}
        store.record_handoff(deps.db, sid, student, latest["version_no"], sig, deps.verifier_version,
                             json.dumps(payload))
        store.set_status(deps.db, sid, "checked", "used")
        return payload

    return router
