"""HTTP API and the one-page web app.

    uvicorn prepzy_check.api:app --app-dir src --port 8000    # then open http://localhost:8000

Endpoints (JSON; shapes in docs/08_API_AND_WEB.md):

    GET    /health
    GET    /v1/cartridges                         loaded exams, content areas, formats
    GET    /v1/cartridges/{id}/questions?q=...    search a cartridge (never returns answers)
    POST   /v1/check                              typed working
    POST   /v1/check/photo                        photos of working (needs a PhotoReader)
    GET    /v1/profile                            the signed-in student's skill profile
    DELETE /v1/profile                            erase it (minors / GDPR / DPDP)
    GET    /v1/misconceptions/{id}                a mistake-library entry and its drill

Off-bank questions (not in a cartridge) are extracted and verified by code (offbank.py);
pass offbank=False to switch that off. Every student-data endpoint requires a registered account and a signed Authorization: Bearer
token. The server resolves the student identity from that token; client-supplied identity
headers are never accepted.

To plug in your models:

    from prepzy_check.api import create_app
    app = create_app(llm=MyLLM(), reader=VisionLLMReader(MyLLM()))
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from time import gmtime, perf_counter, strftime

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from engine.providers.base import ModelProvider, ProviderError
from prepzy_check import consent, misconceptions
from prepzy_check.cartridge import load_all
from prepzy_check.accounts import AuthError
from prepzy_check.observability import METRICS, normalise_verdict
from prepzy_check.checker import Checker, CheckRequest, ItemWithdrawn, NoReaderError
from prepzy_check.adaptive import recommend
from prepzy_check.impact import at_stake, readiness
from prepzy_check.twins import twin_for, resolve as resolve_twin
from prepzy_check.release import RELEASE_VERSION, build_record
from prepzy_check.practice import grade as grade_practice
from prepzy_check.offbank import LLMExtractor, OffBankResolver, RuleExtractor
from prepzy_check.plugins import PhotoReader
from prepzy_check.billing import BillingError
from prepzy_check.result import CheckResult
from prepzy_check.skill_profile import AccessDenied, ProfileStore, observe, observe_skill
from engine.pipeline.reader import prepare_image
from prepzy_english.models import EnglishTask
from prepzy_english.provider import LLMEnglishScorer, RUBRICS
from prepzy_english.registry import CalibrationRegistry
from prepzy_english.calibration import CalibrationGate
from prepzy_english.scoring import score_submission, validate_audio_evidence

ROOT = Path(__file__).resolve().parents[2]
CARTRIDGES = Path(os.environ.get("CARTRIDGES_DIR", ROOT / "cartridges"))
WEB = ROOT / "web" / "index.html"

MAX_TEXT = 12000              # characters of typed working
MAX_PHOTO_BYTES = 8_000_000  # per photo
MAX_PHOTOS = 4


class CheckBody(BaseModel):
    cartridge: str = Field(examples=["sat_math"])
    question_id: str | None = Field(default=None, examples=["sat-psd-001"])
    question_text: str | None = Field(default=None, max_length=2000)
    working: str = Field(max_length=MAX_TEXT, examples=["20% of 40 = 8\n40 + 8 = 48\nAnswer: B"])
    seconds_spent: float | None = Field(default=None, ge=0, le=3600)
    # v0.22.1: one logical submission = one key, made by the app; a retry sends the same key and is not counted again
    attempt_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{8,64}$")


class GuidedStart(BaseModel):
    cartridge: str = Field(min_length=2, max_length=40)
    question_id: str = Field(min_length=1, max_length=120)


class GuidedStep(BaseModel):
    working: str = Field(min_length=1, max_length=6000)


class RepairBody(BaseModel):
    working: str = Field(min_length=1, max_length=4000)


class PhotoConfirmBody(BaseModel):
    preview_id: str = Field(min_length=20, max_length=100)
    working: str = Field(min_length=1, max_length=12000)


class ObserveBody(BaseModel):
    cartridge: str = Field(min_length=1, max_length=80)
    question_id: str = Field(min_length=1, max_length=100)
    response: str | list[str] = Field(max_length=40)


class EnglishObjectiveAttempt(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    response: str | list[str] = Field(max_length=40)


class EnglishObjectiveBody(BaseModel):
    cartridge: str = Field(min_length=1, max_length=80)
    items: list[EnglishObjectiveAttempt] = Field(min_length=1, max_length=60)


class EnglishScoreBody(BaseModel):
    task: EnglishTask
    response: str = Field(min_length=1, max_length=12000)


class EnglishAudioBody(BaseModel):
    task: EnglishTask
    media_type: str
    duration_seconds: float = Field(gt=0, le=900)
    sample_rate_hz: int = Field(ge=8000, le=192000)
    channels: int = Field(ge=1, le=2)
    transcript: str = Field(min_length=1, max_length=20000)
    transcript_confidence: float = Field(ge=0, le=1)
    speech_quality: float = Field(ge=0, le=1)
    silence_ratio: float = Field(ge=0, le=1)


def _default_store(db: "Store | None" = None) -> ProfileStore | None:
    """The skill-profile store for this deployment. PREPZY_PROFILE_STORE=db|file|auto (default auto):
    auto uses the database when it is Postgres (containers, shared by every instance, backed up with
    the database) and JSON files under PROFILE_DIR otherwise (development)."""
    secret = os.environ.get("PROFILE_SECRET")
    if not secret:
        return None
    mode = (os.environ.get("PREPZY_PROFILE_STORE") or "auto").strip().lower()
    if mode not in {"auto", "db", "file"}:
        raise RuntimeError("PREPZY_PROFILE_STORE must be auto, db or file")
    if db is not None and (mode == "db" or (mode == "auto" and db.dialect == "postgres")):
        from prepzy_check.skill_profile import DbProfileStore
        return DbProfileStore(db, secret.encode())
    return ProfileStore(os.environ.get("PROFILE_DIR", ROOT / ".profiles"), secret.encode())


def _skills_available(c) -> dict[str, dict[str, object]]:
    from prepzy_check import serve_gate
    n: dict[str, int] = {}
    for q in c.questions.values():
        n[q.skill] = n.get(q.skill, 0) + 1
    gated = c.id in serve_gate.OPEN_BANKS
    return {s: {"verified": n.get(s, 0), "enough": (n.get(s, 0) >= serve_gate.FLOOR) if gated else True} for s in c.skills}


def _needs_visual(question) -> bool:
    """True when the question is only answerable with its figure or table in view (the bank browser cannot show one)."""
    stim = question.stimulus
    return isinstance(stim, dict) and bool(stim.get("figure") or stim.get("table"))


def create_app(*, llm: ModelProvider | None = None, reader: PhotoReader | None = None,
               cartridges_dir: Path = CARTRIDGES, store: ProfileStore | None = None,
               offbank: bool = True, title: str = "Prepzy Check v2: SAT, GRE, GMAT",
               serve_web: bool = True, db: "Store | None" = None,
               tutor_service=None) -> FastAPI:
    cartridges = load_all(cartridges_dir)
    from prepzy_check.db import Store
    student_db = db or Store()
    # v0.18 AI cost control: every model call goes through one metered wrapper (budgets, caps, cost)
    from prepzy_check import ai_cost as ai_cost_mod
    ai_ledger = ai_cost_mod.AICost(student_db)
    llm = ai_cost_mod.metered(llm, ai_ledger)
    # v0.19: each AI feature resolves its provider and model per call from the CMS configuration, with the
    # start-up provider as the environment fallback (ai_routing.py, docs/48 section 9). Still metered.
    from prepzy_check import ai_routing
    routing = ai_routing.AIRouting(student_db, ledger=ai_ledger, base=llm)

    def routed(feature: str, default=None):
        default = llm if default is None else default
        return routing.routed(feature, default) if default is not None else None
    from prepzy_check.plugins import VisionLLMReader
    if llm is not None and isinstance(reader, VisionLLMReader) and getattr(reader._reader, "_provider", None):
        reader._reader._provider = routed("photo_reading", reader._reader._provider)
    # v0.21: with no start-up model (PREPZY_LLM unset) photo checking used to stay off even after an admin chose
    # a model for "Photo reading" in the CMS. When a provider key is present the reader now follows the CMS
    # setting per call; while that setting is off the photo routes answer as before (paused, no unit used).
    cms_photo = False
    if llm is None and reader is None and any(routing.key_configured(p) for p in ai_routing.SERVER_PROVIDERS):
        reader = VisionLLMReader(routing.routed("photo_reading", None))
        cms_photo = True

    def photo_ready() -> bool:
        if not cms_photo:
            return reader is not None
        try:
            res = routing.resolve("photo_reading")
            return bool(res.calls_a_server and routing.key_configured(res.provider))
        except Exception:                                   # noqa: BLE001 - unreadable config: photo stays off
            return False
    extractors = [RuleExtractor()] + ([LLMExtractor(routed("typed_extraction"))] if llm is not None else [])
    checker = Checker(cartridges, llm=routed("typed_extraction"), reader=reader,
                      resolver=OffBankResolver(extractors) if offbank else None,
                      vision_llm=routing.routed("photo_reading", None) if cms_photo else routed("photo_reading"))

    def _pulled(cartridge_id: str) -> set[str]:
        """Items pulled by question reports (reports.py): never served as a new item."""
        from prepzy_check.reports import pulled_set
        return pulled_set(app.state.student_db, cartridge_id)
    checker.pulled = _pulled          # typed and photo checks refuse a pulled bank question (v0.19.1)
    # Round 4 Checker v2 (docs/59): two routed models, used only when the checker_v2 flag is on for the student and
    # the CMS has given the two features two different models
    checker.v2_models = (routing.routed("checker_v2_primary", None), routing.routed("checker_v2_second", None),
                         routing.routed("checker_v2_parse", None))
    from prepzy_check.flags import Flags as _Flags
    v2_flags = _Flags(student_db)

    def require_photo_not_paused() -> None:
        """'Pause now' on the handwriting flag (docs/65a section 5) stops every photo read, the older one-reader
        photo routes too, not only /v1/transcriptions (pilot smoke test, finding 3). A flag that was never set or is
        simply off leaves the older photo check as it was."""
        if v2_flags.configured("transcription_v2") and v2_flags.get("transcription_v2").get("paused"):
            raise HTTPException(status_code=503, detail="Photo reading is paused for now. Please type your working.")

    def offbank_v2_for(student_id: str | None) -> bool:
        if llm is None or not student_id or not v2_flags.enabled("checker_v2", student_id):
            return False
        try:
            a, b = (m.model for m in checker.v2_models[:2])
        except Exception:                                   # noqa: BLE001 - not configured: v1 only
            return False
        return bool(a and b and a != b)
    store = store if store is not None else _default_store(student_db)
    calibration_registry = None
    calibration_path = os.environ.get("PREPZY_ENGLISH_CALIBRATION_FILE")
    if calibration_path:
        try:
            calibration_registry = CalibrationRegistry.from_json(calibration_path)
        except (OSError, ValueError, TypeError) as exc:
            raise RuntimeError(f"invalid English calibration registry: {exc}") from exc
    skill_names = {k: v["name"] for c in cartridges.values() for k, v in c.skills.items()}
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Scheduled retention purge (retention.py): OCR rows, expired tickets, old logs.
        import time as _time
        from prepzy_check import retention
        task = asyncio.create_task(retention.purge_loop(_app.state.student_db))

        async def reconcile_loop():                  # dev(7) P0.2: finish checks a failure left half-recorded
            while True:
                try:
                    if getattr(_app.state, "reconcile_checks", None):
                        await asyncio.to_thread(_app.state.reconcile_checks)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logging.getLogger("prepzy.check").exception("check reconciliation failed")
                await asyncio.sleep(retention.PURGE_INTERVAL_SECONDS)
        recon = asyncio.create_task(reconcile_loop())
        _app.state.retention_task = task            # /readyz checks it is still alive (observability.py)
        _app.state.retention_started = _time.time()
        _app.state.retention_interval = retention.PURGE_INTERVAL_SECONDS
        try:
            yield
        finally:
            for t in (task, recon):
                t.cancel()
                try:
                    await t
                except asyncio.CancelledError:
                    pass

    app = FastAPI(title=title, version=RELEASE_VERSION, lifespan=lifespan)
    app.state.checker = checker
    app.state.cartridges = cartridges
    from prepzy_check import errors as api_errors
    api_errors.install(app)          # every error body also carries a stable `code` (errors.py)

    def run(request: CheckRequest, using: Checker | None = None) -> CheckResult:
        try:
            result = (using or checker).check(request)
            METRICS.observe_verdict(normalise_verdict(result.verdict))
            return result
        except NoReaderError as exc:
            raise HTTPException(status_code=501, detail=str(exc)) from exc
        except ProviderError as exc:
            raise HTTPException(status_code=503, detail=f"model unavailable: {exc}") from exc
        except ItemWithdrawn as exc:
            raise api_errors.ApiError(409, "item_withdrawn", str(exc), check_refunded=True) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    def load_profile(student_id: str | None, token: str | None):
        if store is None:
            raise HTTPException(status_code=501, detail="profiles are off (set PROFILE_SECRET)")
        try:
            return store.load(student_id or "", token or "")
        except AccessDenied as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    SOURCE = {"typed": "typed", "photo": "photo", "photo_confirmed": "photo_confirmed",
              "transcription:photo": "transcription_photo", "transcription:pdf": "transcription_pdf",
              "transcription:ink": "transcription_ink"}

    CHECK_LEASE_SECONDS = 120                  # a claim older than this belongs to a request that died

    def _ts(delta: int = 0) -> str:
        return (datetime.now(timezone.utc) + timedelta(seconds=delta)).strftime("%Y-%m-%d %H:%M:%S")

    def _attempt_row(student_id: str, key: str):
        return app.state.student_db.one("SELECT * FROM check_attempts WHERE student=? AND attempt_key=?",
                                        (student_id, key))

    def replay_check(student_id: str, attempt_key: str | None) -> CheckResult | None:
        """The stored result of a logical check already done (a retry): nothing is checked, billed or counted.
        A check whose result is stored but whose downstream writes did not all finish is completed first."""
        if not attempt_key:
            return None
        row = _attempt_row(student_id, attempt_key)
        if row is None or not row["result_json"] or row["state"] not in ("checked", "completed"):
            return None
        if row["state"] == "checked":
            return finish_check(student_id, attempt_key)
        return CheckResult.model_validate_json(row["result_json"])

    def claim_check(student_id: str, key: str, input_mode: str, cartridge: str | None,
                    question_id: str | None) -> dict:
        """Claim one logical check BEFORE billing or checking (dev(7) review P0.2). Returns the row:
        state 'new' (this request owns it), 'replay' (done before: use the stored result), or raises 409 when
        another request is still working on the same key. A claim whose lease ran out, or a failed check, is
        taken over by this request; whether the unit was already consumed travels with the row."""
        db = app.state.student_db
        with db.tx() as conn:
            inserted = conn.execute(
                "INSERT INTO check_attempts(student, attempt_key, input_mode, cartridge, question_id, state, "
                "lease_until) VALUES (?,?,?,?,?,?,?) ON CONFLICT (student, attempt_key) DO NOTHING",
                (student_id, key, input_mode, cartridge, question_id, "processing", _ts(CHECK_LEASE_SECONDS))).rowcount
            row = dict(conn.execute("SELECT * FROM check_attempts WHERE student=? AND attempt_key=?",
                                    (student_id, key)).fetchone())
            if inserted == 1:
                return {**row, "claim": "new"}
            if row["state"] in ("checked", "completed") and row["result_json"]:
                return {**row, "claim": "replay"}
            if row["state"] == "processing" and (row["lease_until"] or "") > _ts():
                raise api_errors.ApiError(409, "check_in_progress", "This check is still being worked on. Try again "
                                          "in a moment; it will not be checked or counted twice.")
            # a dead request's claim (lease over) or a failed check: this request takes it over
            taken = conn.execute("UPDATE check_attempts SET state='processing', lease_until=? WHERE student=? AND "
                                 "attempt_key=? AND state=?", (_ts(CHECK_LEASE_SECONDS), student_id, key,
                                                               row["state"])).rowcount
            if taken != 1:
                raise api_errors.ApiError(409, "check_in_progress", "This check is still being worked on. Try again "
                                          "in a moment; it will not be checked or counted twice.")
        return {**row, "claim": "new"}

    def bill_check(student_id: str, key: str | None) -> None:
        """Consume this logical check's one unit, once: a taken-over claim that already paid is not billed again."""
        if key:
            row = _attempt_row(student_id, key)
            if row is not None and row["billed"]:
                return
        app.state.billing.consume(student_id, "check")
        if key:
            with app.state.student_db.tx() as conn:
                conn.execute("UPDATE check_attempts SET billed=1 WHERE student=? AND attempt_key=?", (student_id, key))

    def fail_check(student_id: str, key: str | None, refund: bool = True) -> None:
        """The check itself did not finish: give the unit back and let a retry with the same key start again."""
        if refund:
            row = _attempt_row(student_id, key) if key else None
            if key is None or (row is not None and row["billed"]):
                app.state.billing.refund(student_id, "check")
        if key:
            with app.state.student_db.tx() as conn:
                conn.execute("UPDATE check_attempts SET state='failed', billed=0, lease_until=NULL WHERE student=? "
                             "AND attempt_key=? AND state='processing'", (student_id, key))

    def remember(result: CheckResult, student_id: str | None, token: str | None,
                 input_mode: str = "typed", attempt_key: str | None = None) -> CheckResult:
        """Record one logical check in EVERY store, exactly once (dev(6) P1, dev(7) P0.2). The checker's result is
        stored FIRST (state 'checked'); then each downstream write (learning event, analytics, skill profile,
        attempts row) runs once and is marked done in `steps`. If one fails, the result is still returned and a
        retry with the same key (or reconcile_checks) finishes only the missing writes."""
        if not student_id or store is None:
            return result
        key = attempt_key or f"chk:{result.check_id}"
        row = _attempt_row(student_id, key)
        if row is None:
            row = claim_check(student_id, key, input_mode, result.question.cartridge if result.question else None,
                              result.question.question_id if result.question else None)
        if row["state"] in ("checked", "completed") and row["result_json"]:
            return replay_check(student_id, key) or result      # recorded before: nothing new anywhere
        with app.state.student_db.tx() as conn:
            conn.execute("UPDATE check_attempts SET result_json=?, state='checked', lease_until=NULL WHERE "
                         "student=? AND attempt_key=?", (result.model_dump_json(), student_id, key))
        return finish_check(student_id, key, token)

    def finish_check(student_id: str, key: str, token: str | None = None) -> CheckResult:
        """Run every downstream write of a stored check that has not run yet; mark the check completed when all
        have. Safe to call any number of times."""
        row = _attempt_row(student_id, key)
        result = CheckResult.model_validate_json(row["result_json"])
        done = set(filter(None, (row["steps"] or "").split(",")))
        mode = row["input_mode"]
        token = token or store.issue_token(student_id)

        def step(name, fn):
            if name in done:
                return
            fn()
            done.add(name)
            with app.state.student_db.tx() as conn:
                conn.execute("UPDATE check_attempts SET steps=? WHERE student=? AND attempt_key=?",
                             (",".join(sorted(done)), student_id, key))

        def learn():
            if result.question and result.question.cartridge:
                if result.question.question_id:
                    _learn_from_check(student_id, result.question.cartridge, result, input_mode=mode, key=key)
                else:
                    _learn_offbank(student_id, result.question.cartridge, result, input_mode=mode)

        def analyse():
            if result.verdict in ("correct", "incorrect"):
                app.state.analytics.answer(student_id, SOURCE.get(mode, "photo"), result.verdict == "correct",
                                           result.misconception)

        def profile_step():
            profile = load_profile(student_id, token)
            if observe(profile, result):
                store.save(student_id, token or "", profile)
            result.profile = profile.summary(skill_names)

        def attempt_step():
            # A signed-in bank question checked from the standalone checker is a real learning attempt too
            # (notebook, "Talk it through"). Off-bank checks have no stable item id and are not inserted.
            qid = result.question.question_id if result.question else None
            if qid and result.student_answer is not None:
                with app.state.student_db.tx() as conn:
                    cur = conn.execute(
                        "INSERT INTO attempts(student, cartridge, item_id, skill, correct, response, misconception) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (student_id, result.question.cartridge, qid, result.question.skill,
                         int(result.answer_status == "correct"), str(result.student_answer), result.misconception))
                    result.attempt_id = int(cur.lastrowid)
                    conn.execute("UPDATE check_attempts SET attempt_row=? WHERE student=? AND attempt_key=?",
                                 (result.attempt_id, student_id, key))

        def outcome_step():
            # daily verdict count for the pilot monitor (migration 0031): counts only, never the working
            with app.state.student_db.tx() as conn:
                conn.execute("INSERT INTO check_outcomes(student, day, verdict, input_mode, n) VALUES (?,?,?,?,1) "
                             "ON CONFLICT(student, day, verdict, input_mode) DO UPDATE SET n = check_outcomes.n + 1",
                             (student_id, strftime("%Y-%m-%d", gmtime()), result.verdict, mode or "typed"))
                # the same count per exam section (migration 0034): abstention by exam and input mode
                conn.execute("INSERT INTO check_outcomes_exam(student, day, cartridge, verdict, input_mode, n) "
                             "VALUES (?,?,?,?,?,1) ON CONFLICT(student, day, cartridge, verdict, input_mode) "
                             "DO UPDATE SET n = check_outcomes_exam.n + 1",
                             (student_id, strftime("%Y-%m-%d", gmtime()),
                              (result.question.cartridge if result.question and getattr(result.question, "cartridge", None)
                               else "off_bank"), result.verdict, mode or "typed"))

        try:
            for name, fn in (("learning", learn), ("analytics", analyse), ("profile", profile_step),
                             ("attempt", attempt_step), ("outcome", outcome_step)):
                step(name, fn)
        except HTTPException:
            raise
        except Exception:                          # the result is stored; the missing writes finish on a retry
            logging.getLogger("prepzy.check").exception("check %s: a downstream write failed; will resume", key)
            return result
        if result.attempt_id is None and row["attempt_row"]:
            result.attempt_id = row["attempt_row"]
        if result.profile is None:
            try:
                result.profile = load_profile(student_id, token).summary(skill_names)
            except HTTPException:
                pass
        with app.state.student_db.tx() as conn:
            conn.execute("UPDATE check_attempts SET result_json=?, state='completed' WHERE student=? AND "
                         "attempt_key=?", (result.model_dump_json(), student_id, key))
        return result

    def reconcile_checks(older_than_seconds: int = CHECK_LEASE_SECONDS) -> dict:
        """Finish stored checks whose downstream writes did not all run, and release claims of requests that
        died before a result (their unit is refunded). Run by the daily jobs; safe to repeat."""
        db = app.state.student_db
        cut = _ts(-older_than_seconds)
        finished = released = 0
        for r in db.all("SELECT student, attempt_key FROM check_attempts WHERE state='checked'"):
            if finish_check(r["student"], r["attempt_key"]) is not None:
                finished += 1
        for r in db.all("SELECT student, attempt_key FROM check_attempts WHERE state='processing' AND "
                        "lease_until < ?", (cut,)):
            fail_check(r["student"], r["attempt_key"])
            released += 1
        return {"finished": finished, "released": released}

    app.state.reconcile_checks = reconcile_checks

    # the student app: accounts, on-screen practice, dashboard, notebook, payments (v0.9)
    from prepzy_check.app_routes import build_router
    if tutor_service is None and llm is not None:
        tutor_service = _exam_tutor(routed("talk_it_through"))
    elif getattr(tutor_service, "provider", None) is not None:
        tutor_service.provider = routed("talk_it_through",
                                        ai_cost_mod.metered(tutor_service.provider, ai_ledger))
    if store is None:
        # practice needs a profile store for readiness and plans; a dev store uses a random
        # secret (profiles reset on restart) unless PROFILE_SECRET is set
        store = ProfileStore(os.environ.get("PROFILE_DIR", ROOT / ".data" / "profiles"),
                             os.urandom(32))
    app.state.profiles = store
    student_router = build_router(cartridges, student_db, store, skill_names, tutor=tutor_service,
                                  llm=routed("assistant_chat"), question_llm=routed("ask_question"),
                                  external_checks_require_consent=llm is not None,
                                  photo_check_available=photo_ready, ai_cost=ai_ledger)
    ai_ledger.mailer = student_router.mailer          # spend alerts use the app's mail settings
    app.state.ai_cost = ai_ledger
    app.state.ai_routing = routing
    app.state.verified_handoff = student_router.verified_handoff
    app.state.student_db = student_db
    # OCR text from student photos is readable for 15 minutes; rows are deleted after 20.
    # Purge once now; the lifespan task repeats it on an interval (retention.py).
    from prepzy_check.retention import purge_expired
    purge_expired(student_db)
    app.state.billing = student_router.billing
    app.state.tutor = tutor_service
    accounts = student_router.accounts
    app.state.accounts = accounts
    app.state.mailer = student_router.mailer
    app.state.guardian = student_router.guardian
    app.state.sso = student_router.sso
    app.include_router(student_router)
    app.include_router(student_router.phone_router)       # WhatsApp phone verification (whatsapp_otp.py)
    app.state.phone_verifier = student_router.phone_verifier
    app.include_router(student_router.trust_router)       # v0.17 report a problem + admin triage
    app.include_router(student_router.memory_router)      # v0.17 learning memory + ask about a question
    app.include_router(student_router.journey_router)     # Round 5 A: diagnostic report, win, Today, My Learning
    app.include_router(student_router.revision_router)    # backlog 6: notes, strategy, trap alerts, sheet, flashcards
    app.include_router(ai_cost_mod.build_ai_cost_router(ai_ledger))   # v0.18 /v1/admin/ai-cost

    def ai_scope(student_id: str, feature: str):
        """Charge model calls in this block to the student's token budget (and the global caps)."""
        plan = "free" if app.state.billing.entitlement(student_id)["plan"] == "free" else "paid"
        return ai_ledger.attribute(student_id, feature, plan)

    def ai_paused_reason(attr) -> str | None:
        """Why the metered provider refused a call in this scope, as the app's three cases (v0.19):
        `budget_daily` / `budget_monthly` (this student's token allowance) or `paused` (a spend cap, or a
        cost setting that makes every call refuse). None when nothing was refused."""
        refused = getattr(attr, "refused", None)
        if not refused:
            return None
        return refused if refused in ("budget_daily", "budget_monthly") else "paused"

    def ai_paused_error(attr, what: str) -> HTTPException | None:
        """A photo cannot be read without the model, so a refused call still fails closed with 503 and the
        check unit is returned; but the body says it is a pause (not an outage) and what works meanwhile:
        typed working on a bank question is checked by code alone."""
        reason = ai_paused_reason(attr)
        if reason is None:
            return None
        status = ai_ledger.budget_status(attr.student, attr.plan or "free") if attr.student else {}
        resets = (status.get("monthly_resets_at") if reason == "budget_monthly" else
                  status.get("daily_resets_at") if reason == "budget_daily" else None)
        why = {"budget_daily": "today's AI allowance for this account is used up",
               "budget_monthly": "this month's AI allowance for this account is used up",
               "paused": "AI features are paused for a while"}[reason]
        return api_errors.ApiError(
            503, "ai_paused", f"AI reading is paused: {why}. {what} was not run and no check was used. "
            "Type your working for a question from the bank to have it checked by code.",
            reason=reason, resets_at=resets, check_refunded=True)
    app.include_router(student_router.analytics_router)   # v0.18 product analytics + admin metrics
    app.include_router(student_router.commercial_router)  # Round 5: funnel, upgrade decision and prompts, tutor trial, demo hand-off
    from prepzy_check.cms_routes import build_cms                   # v0.19 content management (docs/48)
    app.state.cms, cms_router = build_cms(student_db, app.state.cartridges)
    app.state.cms.extras["ai_routing"] = routing                    # /v1/cms/ai/* (cms_ai_routes.py)
    app.include_router(cms_router)
    _cms_content = app.state.cms.extras.get("content")     # published overlays (cms_content.py)
    app.state.cms.extras["usage_limits"] = app.state.billing.limits     # one cache for the app and the CMS
    app.state.cms.extras["ai_cost"] = ai_ledger                          # control room: spend against caps
    app.state.cms.extras["feature_flags"] = student_router.feature_flags   # one flag cache for the app and the CMS
    app.state.cms.extras["platform"] = student_router.platform           # exams on/off, admin overrides (v0.21)
    # Session 4.4: the marketing chat (site facts only, no account, its own CMS limits, switch and spend cap; D16)
    from prepzy_check.site_chat import SiteChat
    from prepzy_check.site_chat_routes import build_router as build_site_chat_router
    app.state.site_chat = SiteChat(student_db, llm=routed("site_chat"), ledger=ai_ledger)
    app.state.cms.extras["site_chat"] = app.state.site_chat              # /v1/cms/ai/site-chat (cms_ai_routes.py)
    app.include_router(build_site_chat_router(app.state.site_chat))
    # 1 Dec 2026 (owner request): "Request a demo" on the home page; public, no model, rate-limited (demo_requests.py)
    from prepzy_check.demo_requests import DemoRequests, build_router as build_demo_router
    app.state.demo_requests = DemoRequests(student_db, mailer=student_router.mailer)
    app.include_router(build_demo_router(app.state.demo_requests))
    from prepzy_check import platform as platform_mod
    platform_mod.activate(student_router.platform)                       # the marketing site reads it too

    @app.get("/v1/platform")
    def platform_public() -> dict[str, object]:
        """What the student app needs before sign-in: which exams are switched off, and which exams and sections
        are coming soon (catalog.py)."""
        from prepzy_check import catalog
        return {"disabled_exams": list(student_router.platform.disabled()), **catalog.view()}

    def require_live(cartridge_id: str | None) -> None:
        """Checking is open for SAT, GRE and GMAT maths only (catalog.py); other sections are coming soon."""
        from prepzy_check import catalog
        if catalog.is_coming_soon(cartridge_id):
            raise api_errors.ApiError(403, "coming_soon", "Checking for this exam is coming soon. Maths for the SAT, "
                                                          "GRE and GMAT is open now.")

    class _LimitsProfileMiddleware:
        """Tell limits.py whether this request came from this machine (the socket peer, never a header),
        so `PREPZY_LIMITS_PROFILE=auto` gives a developer on localhost the generous local limits."""

        def __init__(self, inner):
            self.inner = inner

        async def __call__(self, scope, receive, send):
            if scope["type"] != "http":
                await self.inner(scope, receive, send)
                return
            from prepzy_check import limits as limits_mod
            token = limits_mod.mark_request((scope.get("client") or ("",))[0])
            try:
                await self.inner(scope, receive, send)
            finally:
                limits_mod.reset_request(token)

    app.add_middleware(_LimitsProfileMiddleware)

    @app.middleware("http")
    async def cms_content_refresh(request, call_next):
        """Apply content another process published: reads cms_meta at most every 5 s (docs/48 section 4)."""
        if _cms_content is not None:
            try:
                _cms_content.maybe_refresh()
            except Exception:            # noqa: BLE001 - stale content for 5 s beats a failed request
                logging.getLogger("prepzy.cms.content").exception("overlay refresh failed")
        return await call_next(request)
    app.state.analytics = student_router.analytics
    app.state.learning = student_router.learning
    app.state.funnel = student_router.funnel                   # Round 5 (A6)
    app.state.cms_settings = student_router.cms_settings       # Round 5 (A5): upgrade and tutor-trial settings

    def _learn_from_check(student_id: str, cartridge_id: str, result: CheckResult, *,
                          input_mode: str = "typed", key: str = "") -> None:
        """A checker verdict is learning evidence, whatever the input modality. A proven wrong step (proof /
        known_trap) confirms a misconception at once; 'take another look' only suggests one; a held or
        unconfirmed reading is no evidence. Re-checking the same working on the same question is one logical
        attempt (idempotency key = hash of question, verdict and the working as read), so a retry, a repeated
        check or the same working typed and photographed never counts twice (E4)."""
        qid = result.question.question_id
        cart_ = cartridges.get(cartridge_id)
        if not qid or cart_ is None or result.verdict not in ("correct", "incorrect"):
            return
        from prepzy_check.twins import resolve as _twin
        q = cart_.questions.get(qid) or _twin(cart_, qid)
        if q is None:
            return
        idem = "check:" + (key or result.check_id)
        step = result.first_wrong_step
        proven = bool(step and step.basis in ("proof", "known_trap"))
        detail = {"input_mode": input_mode}
        if proven:
            # what the student wrote at the first proven error: the repair step asks them to fix this line
            detail["first_error"] = {"line": step.line_number, "text": step.text[:300], "basis": step.basis,
                                     "before": [ln.text[:300] for ln in result.lines[:step.index]][:30]}
        app.state.learning.observe(
            student_id, cartridge_id, q, correct=result.verdict == "correct", response=None,
            misconception=result.misconception, source="check", proven=proven, idem=idem, detail=detail)

    ASSISTED_MODES = {"guided", "guided_step", "hinted", "hint", "stuck"}      # never independent evidence

    def _learn_offbank(student_id: str, cartridge_id: str, result: CheckResult, *, input_mode: str = "typed") -> None:
        """A judged check on a question that is not in the bank is learning evidence too (migration 0026, docs/59
        4e). A check that was held or abstained is not evidence. Idempotent through the attempt id (a hash of the
        question and the working as read), so a retry or the same working typed and photographed counts once."""
        if result.verdict not in ("correct", "incorrect") or not (result.question and result.question.question):
            return
        step = result.first_wrong_step
        proven = step if (step is not None and step.basis in ("proof", "known_trap")) else None
        v2 = result.v2 or {}
        pm = v2.get("possible_misconception")
        app.state.learning.observe_offbank(
            student_id, cartridge_id, question=result.question.question, lines=[ln.text for ln in result.lines],
            input_mode=input_mode, verdict=result.verdict,
            checker_version=(result.engine or {}).get("checker") or "checker-v1",
            prompt_version=v2.get("prompt_version"),
            proven_error=({"line": proven.line_number, "basis": proven.basis,
                           "violated_relation": proven.evidence} if proven else None),
            error_line_text=proven.text if proven else None,
            diagnosis=({**pm, "basis": (v2.get("diagnosis_confidence") or {}).get("basis")} if pm else None),
            assisted=input_mode in ASSISTED_MODES, assisted_by=input_mode if input_mode in ASSISTED_MODES else None)

    def bearer_student(authorization: str | None) -> str:
        """Resolve a registered student from a signed Bearer token; never accept a client id."""
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="sign in first")
        try:
            student_id = accounts.verify(authorization[7:])
            accounts.me(student_id)  # a correctly signed token must still identify an account
            return student_id
        except AuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    def require_external_check_consent(student_id: str, purpose: str = "Photo checking") -> None:
        """Fail closed before student working, handwritten images or essays reach an external
        model. One shared rule for every such route (consent.py)."""
        status = consent.student_status(app.state.student_db, student_id)
        if status != consent.ALLOWED:
            raise HTTPException(status_code=403, detail=consent.refusal(status, purpose))

    def ledger_outcomes(student_id: str, cartridge_id: str) -> dict[str, dict]:
        """T2: per misconception, whether its repair succeeded and whether it held at the delayed review, read from
        the learning ledger (mistakes table) for adaptive.recommend. Empty when the ledger is not there."""
        try:
            rows = app.state.student_db.all("SELECT misconception, state, reopened FROM mistakes WHERE student=? AND "
                                            "cartridge=? AND misconception IS NOT NULL", (student_id, cartridge_id))
        except Exception:                                    # noqa: BLE001 - a fresh database without the ledger
            return {}
        out: dict[str, dict] = {}
        for r in rows:
            st = r["state"]
            out[r["misconception"]] = {
                "repaired": st in ("review_due", "provisionally_mastered", "mastered"),
                "review_passed": True if st in ("provisionally_mastered", "mastered")
                else False if (st == "reopened" or int(r["reopened"] or 0) > 0) else None}
        return out

    def profile_for_bearer(authorization: str | None):
        student_id = bearer_student(authorization)
        token = store.issue_token(student_id)
        return student_id, token, load_profile(student_id, token)

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"ok": True, "release": RELEASE_VERSION, "cartridges": sorted(cartridges), "llm": llm is not None,
                "reader": photo_ready(), "offbank": offbank, "profiles": store is not None}

    @app.get("/v1/release")
    def release_identity() -> dict[str, object]:
        """Expose non-secret release identity for support and reproducibility."""
        record = build_record(Path(__file__).resolve().parents[2])
        return record.as_dict()

    @app.get("/v1/cartridges")
    def list_cartridges() -> list[dict[str, object]]:
        return [{"id": c.id, "name": c.name, "exam": c.exam, "version": c.version,
                 "content_areas": list(c.content_areas), "answer_formats": list(c.answer_formats),
                 "questions": len(c.questions), "source_note": c.source_note,
                 # per skill: how many verified questions can be served; under the floor the app says "not enough verified questions yet"
                 "skills_available": _skills_available(c)}
                for c in cartridges.values()]

    @app.get("/v1/cartridges/{cartridge_id}/questions")
    def questions(cartridge_id: str, q: str = "", limit: int = 50) -> list[dict[str, object]]:
        cartridge = cartridges.get(cartridge_id)
        if cartridge is None:
            raise HTTPException(status_code=404, detail="unknown cartridge")
        limit = max(1, min(limit, 200))
        pulled = _pulled(cartridge_id)               # the browser never offers a pulled item
        # The browser shows text and choices only, so it never offers a question that depends on a figure or a table:
        # a student could not see what "in the figure shown" refers to. Practice shows the figure; this list cannot.
        hidden = pulled | {question.id for question in cartridge.questions.values() if _needs_visual(question)}
        found = (cartridge.search(q, limit=limit + len(hidden)) if q.strip()
                 else [(question, None) for question in cartridge.questions.values()
                       if question.id not in hidden][:limit])
        found = [(question, score) for question, score in found if question.id not in hidden][:limit]
        # The answer key, traps and solution never leave the server before a check
        return [{"id": question.id, "question": question.question, "choices": question.choices,
                 "content_area": question.content_area, "answer_format": question.answer_format,
                 "score": score} for question, score in found]

    @app.post("/v1/check", response_model=CheckResult)
    def check(body: CheckBody, authorization: str | None = Header(default=None)) -> CheckResult:
        student_id = bearer_student(authorization)
        require_live(body.cartridge)
        key = f"typed:{body.attempt_key}" if body.attempt_key else None
        if key and claim_check(student_id, key, "typed", body.cartridge, body.question_id)["claim"] == "replay":
            return replay_check(student_id, key)          # a retry of a recorded check: not checked, billed or counted
        # A question from the bank can be checked by code alone (proofs and the answer key: the repair checker below,
        # no outside AI). A student whose consent for outside AI is not in place yet, such as a minor waiting for a
        # guardian, gets that check instead of a refusal; nothing they write leaves Prepzy. Questions outside the bank
        # still need the model to read them, so they keep the consent gate.
        code_only = (llm is not None and bool(body.question_id) and body.cartridge in cartridges
                     and body.question_id in cartridges[body.cartridge].questions
                     and consent.student_status(app.state.student_db, student_id) != consent.ALLOWED)
        try:
            if llm is not None and not code_only:
                require_external_check_consent(student_id, "AI-assisted typed checking")
            bill_check(student_id, key)
        except BillingError as exc:
            fail_check(student_id, key, refund=False)
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        except Exception:
            fail_check(student_id, key, refund=False)
            raise
        try:
            with ai_scope(student_id, "check") as attr:
                result = run(CheckRequest(cartridge=body.cartridge, question_id=body.question_id,
                                          question_text=body.question_text, working_text=body.working,
                                          seconds_spent=body.seconds_spent,
                                          offbank_v2=False if code_only else offbank_v2_for(student_id)),
                             using=repair_checker if code_only else None)
            if code_only:
                result.checked_by = "code_only"
        except HTTPException as exc:
            fail_check(student_id, key)                   # the unit goes back; a retry with this key starts again
            if exc.status_code == 503 and getattr(exc, "code", None) != "item_withdrawn":
                raise ai_paused_error(attr, "The typed check") or exc from exc
            raise
        except Exception:
            fail_check(student_id, key)
            raise
        # typed working never needs the model: a refused call (budget or spend cap) leaves the code-only
        # path (proofs and the answer key), and the result says so instead of failing (v0.19)
        result.ai_paused = ai_paused_reason(attr)
        return remember(result, student_id, store.issue_token(student_id), "typed", key)

    @app.post("/v1/check/report")
    def check_report(body: dict, authorization: str | None = Header(default=None)) -> dict:
        """"This verdict looks wrong" (closed pilot, freeze brief M4). The report is built from the student's own check
        as Prepzy recorded it (check_attempts keeps it for one day), never from text the browser sends, so staff see
        exactly the question, working, verdict and input mode that were judged. One report per check."""
        student_id = bearer_student(authorization)
        check_id = str((body or {}).get("check_id") or "").strip()
        note = " ".join(str((body or {}).get("note") or "").split())[:500]
        if not re.fullmatch(r"[0-9a-f]{8,32}", check_id):
            raise HTTPException(status_code=422, detail="check_id is required")
        row = None
        for r in app.state.student_db.all("SELECT input_mode, cartridge, question_id, result_json FROM check_attempts "
                                          "WHERE student=? AND result_json IS NOT NULL", (student_id,)):
            try:
                data = json.loads(r["result_json"])
            except ValueError:
                continue
            if data.get("check_id") == check_id:
                row = (r, data)
                break
        if row is None:
            raise HTTPException(status_code=404, detail="That check can no longer be reported (reports are kept for a "
                                "day after the check). Please use Report a problem on the question instead.")
        r, data = row
        working = "\n".join(str(ln.get("text") or "") for ln in (data.get("lines") or []))
        with app.state.student_db.tx() as conn:
            conn.execute("INSERT INTO check_verdict_reports(id, student, check_id, cartridge, question_id, input_mode, "
                         "verdict, working, note) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(student, check_id) DO UPDATE "
                         "SET note=excluded.note", ("cvr_" + secrets.token_urlsafe(10), student_id, check_id,
                                                   r["cartridge"], r["question_id"], r["input_mode"],
                                                   str(data.get("verdict") or ""), working[:12000], note))
        return {"reported": True, "message": "Thanks. A person on the Prepzy team will look at this check."}

    @app.post("/v1/check/photo", response_model=CheckResult)
    async def check_photo(cartridge: str = Form(...), question_id: str | None = Form(None),
                          question_text: str | None = Form(None),
                          photos: list[UploadFile] = File(...),
                          question_photo: UploadFile | None = File(None),
                          attempt_key: str | None = Form(None, pattern=r"^[A-Za-z0-9_-]{8,64}$"),
                          authorization: str | None = Header(default=None)) -> CheckResult:
        student_id = bearer_student(authorization)
        require_live(cartridge)
        key = f"photo:{attempt_key}" if attempt_key else None
        if key and claim_check(student_id, key, "photo", cartridge, question_id)["claim"] == "replay":
            return replay_check(student_id, key)
        try:
            return await _check_photo_claimed(student_id, key, cartridge, question_id, question_text, photos,
                                              question_photo)
        except BaseException:
            fail_check(student_id, key, refund=False)     # anything before billing (or re-raised after a refund)
            raise

    async def _check_photo_claimed(student_id, key, cartridge, question_id, question_text, photos, question_photo):
        require_photo_not_paused()
        require_external_check_consent(student_id, "Photo checking")
        if len(photos) > MAX_PHOTOS:
            raise HTTPException(status_code=413, detail=f"at most {MAX_PHOTOS} photos")
        images = []
        for photo in photos:
            data = await photo.read(MAX_PHOTO_BYTES + 1)
            if len(data) > MAX_PHOTO_BYTES:
                raise HTTPException(status_code=413, detail="photo too large")
            images.append(data)
        question_image = None
        if question_photo is not None:
            qdata = await question_photo.read(MAX_PHOTO_BYTES + 1)
            if len(qdata) > MAX_PHOTO_BYTES:
                raise HTTPException(status_code=413, detail="question photo too large")
            try:
                question_image = prepare_image(qdata, max_side_px=2000).data
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        try:
            bill_check(student_id, key)
        except BillingError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        try:
            with ai_scope(student_id, "photo_check") as attr:
                result = run(CheckRequest(cartridge=cartridge, question_id=question_id,
                                          question_text=question_text, images=images,
                                          question_image=question_image))
        except HTTPException as exc:
            fail_check(student_id, key)
            if exc.status_code == 503 and getattr(exc, "code", None) != "item_withdrawn":
                raise ai_paused_error(attr, "The photo check") or exc from exc
            raise
        except Exception:
            fail_check(student_id, key)
            raise
        return remember(result, student_id, store.issue_token(student_id), "photo", key)

    @app.post("/v1/check/photo/preview")
    async def check_photo_preview(cartridge: str = Form(...), question_id: str | None = Form(None),
                                  question_text: str | None = Form(None),
                                  photos: list[UploadFile] = File(...),
                                  authorization: str | None = Header(default=None)) -> dict[str, object]:
        """Read a photo and return editable lines before any verdict is produced.

        The check unit is consumed here because handwriting transcription can call a paid
        vision model. The account-bound preview ticket carries that paid unit to confirmation.
        """
        started = perf_counter()
        student_id = bearer_student(authorization)
        require_live(cartridge)
        require_photo_not_paused()
        require_external_check_consent(student_id, "Photo checking")
        if cartridge not in cartridges:
            raise HTTPException(status_code=422, detail="unknown cartridge")
        if not photos or len(photos) > MAX_PHOTOS:
            raise HTTPException(status_code=413, detail=f"upload between 1 and {MAX_PHOTOS} photos")
        images: list[bytes] = []
        for photo in photos:
            data = await photo.read(MAX_PHOTO_BYTES + 1)
            if len(data) > MAX_PHOTO_BYTES:
                raise HTTPException(status_code=413, detail="photo too large")
            images.append(data)
        if question_id:
            from prepzy_check.reports import withheld as _withheld
            if _withheld(_pulled(cartridge), question_id):
                raise api_errors.ApiError(409, "item_withdrawn", "This question has been withdrawn while we "
                                          "check a problem students reported with it, so it is not being "
                                          "marked. No check was used.", check_refunded=True)
        try:
            app.state.billing.consume(student_id, "check")
        except BillingError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        try:
            with ai_scope(student_id, "photo_check") as attr:
                read = checker.read_working(
                    CheckRequest(cartridge=cartridge, question_id=question_id,
                                 question_text=question_text, images=images), question_text)
        except NoReaderError as exc:
            app.state.billing.refund(student_id, "check")
            raise HTTPException(status_code=501, detail=str(exc)) from exc
        except ProviderError as exc:
            app.state.billing.refund(student_id, "check")
            paused = ai_paused_error(attr, "The photo was not read, the check")
            if paused is not None:
                raise paused from exc
            raise HTTPException(status_code=503, detail=f"photo reader unavailable: {exc}") from exc
        except ValueError as exc:
            app.state.billing.refund(student_id, "check")
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception:
            # any other reader failure (an OCR service answering in an unexpected shape, a bug): the
            # student must not pay for a check that never ran
            app.state.billing.refund(student_id, "check")
            raise
        lines = [{"text": line, "read_confidence": read.confidence[i],
                  "needs_attention": read.confidence[i] < 0.8}
                 for i, line in enumerate(read.lines)]
        preview_id = secrets.token_urlsafe(24)
        try:
            with app.state.student_db.tx() as conn:
                conn.execute(
                    "INSERT INTO photo_check_previews(id, student, cartridge, question_id, "
                    "question_text, lines_json, status) VALUES (?,?,?,?,?,?,'ready')",
                    (preview_id, student_id, cartridge, question_id, question_text,
                     json.dumps(lines, ensure_ascii=False)),
                )
                conn.execute("DELETE FROM photo_check_previews WHERE created < datetime('now','-20 minutes')")
        except Exception:
            app.state.billing.refund(student_id, "check")
            raise
        return {"preview_id": preview_id, "lines": lines,
                "message": "Review and correct every line before running the check.",
                "server_latency_ms": round((perf_counter() - started) * 1000, 1)}

    @app.get("/v1/check/photo/preview/{preview_id}")
    def get_photo_preview(preview_id: str,
                          authorization: str | None = Header(default=None)) -> dict[str, object]:
        student_id = bearer_student(authorization)
        row = app.state.student_db.one(
            "SELECT lines_json FROM photo_check_previews WHERE id=? AND student=? "
            "AND status='ready' AND created >= datetime('now','-15 minutes')",
            (preview_id, student_id),
        )
        if row is None:
            raise HTTPException(status_code=404, detail="photo review expired or unavailable")
        return {"preview_id": preview_id, "lines": json.loads(row["lines_json"]),
                "message": "Review and correct every line before running the check."}

    @app.post("/v1/check/photo/confirm", response_model=CheckResult)
    def check_photo_confirm(body: PhotoConfirmBody,
                            authorization: str | None = Header(default=None)) -> CheckResult:
        """Run the proof checker on student-confirmed OCR text, using its prepaid check ticket."""
        student_id = bearer_student(authorization)
        require_external_check_consent(student_id, "Photo checking")
        with app.state.student_db.tx() as conn:
            row = conn.execute(
                "SELECT * FROM photo_check_previews WHERE id=? AND student=? "
                "AND created >= datetime('now','-15 minutes')",
                (body.preview_id, student_id),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="photo review expired; upload the photos again")
            if row["status"] == "used" and row["result_json"]:
                # The browser may have lost the successful response. Return the exact result
                # already produced for this ticket; never run the checker or bill twice.
                return CheckResult.model_validate_json(row["result_json"])
            if row["status"] != "ready":
                raise HTTPException(status_code=409, detail="this photo check has already been used")
            conn.execute("UPDATE photo_check_previews SET status='processing' WHERE id=?",
                         (body.preview_id,))
        try:
            with ai_scope(student_id, "photo_check") as attr:
                result = run(CheckRequest(cartridge=row["cartridge"], question_id=row["question_id"],
                                          question_text=row["question_text"],
                                          working_text=body.working))
            result.ai_paused = ai_paused_reason(attr)      # confirmed text is checked by code alone
            result = remember(result, student_id, store.issue_token(student_id), "photo_confirmed",
                              f"preview:{body.preview_id}")
        except Exception as exc:
            with app.state.student_db.tx() as conn:
                conn.execute("UPDATE photo_check_previews SET status='ready' WHERE id=? "
                             "AND status='processing'", (body.preview_id,))
            if getattr(exc, "code", None) == "item_withdrawn":     # pulled after the photo was read
                app.state.billing.refund(student_id, "check")
            raise
        with app.state.student_db.tx() as conn:
            conn.execute("UPDATE photo_check_previews SET status='used', result_json=? WHERE id=?",
                         (result.model_dump_json(), body.preview_id))
            # Keep only a short window of ticket metadata and the OCR transcription needed for
            # refresh recovery; original image bytes are never persisted in this table.
            conn.execute("DELETE FROM photo_check_previews WHERE created < datetime('now','-20 minutes')")
        return result

    # v0.22 maths handwriting transcription (transcribe/, docs/54). Off unless PREPZY_TRANSCRIPTION_V2=1.
    from prepzy_check.transcribe import routes as tx_routes

    def _tx_reader():
        """Two readers by default when both are configured: the vision model's reading shown first, and a
        line accepted without asking only if Mathpix read the same (transcribe/consensus.py, docs/55 s.7).
        PREPZY_TRANSCRIPTION_READERS=single keeps the one configured reader."""
        if not photo_ready():
            return None
        from prepzy_check.plugins import MathpixReader as _Mathpix
        from prepzy_check.plugins import VisionLLMReader as _Vision
        from prepzy_check.transcribe.consensus import ConsensusReader
        mode = os.environ.get("PREPZY_TRANSCRIPTION_READERS", "consensus").strip().lower()
        if mode == "consensus" and isinstance(checker.reader, _Mathpix) and llm is not None:
            return ConsensusReader(_Vision(routed("photo_reading")), checker.reader)
        return checker.reader

    def _tx_withdrawn(cartridge_id: str, question_id: str | None) -> bool:
        from prepzy_check.reports import withheld as _withheld
        return bool(question_id) and _withheld(_pulled(cartridge_id), question_id)
    app.include_router(tx_routes.build_router(tx_routes.Deps(
        db=app.state.student_db, cartridges=cartridges, bearer_student=bearer_student,
        require_consent=require_external_check_consent, billing=lambda: app.state.billing,
        reader=_tx_reader, ai_scope=ai_scope,
        ai_paused_error=ai_paused_error, run_check=run,
        remember=lambda result, sid, mode="handwriting", key=None: remember(result, sid, store.issue_token(sid), mode,
                                                                         key),
        withdrawn=_tx_withdrawn, verifier_version=RELEASE_VERSION)))

    repair_checker = Checker(cartridges)              # code only: a repair is judged by proofs and the key
    repair_checker.pulled = _pulled

    def _work_verdict(cartridge_id: str, item_id: str, working: str) -> str | None:
        """Constructed-work evidence for the transfer check: the same code-only checker as every check."""
        try:
            return repair_checker.check(CheckRequest(cartridge=cartridge_id, question_id=item_id,
                                                     working_text=working)).verdict
        except Exception:                               # noqa: BLE001 - no verdict is not evidence
            return None
    app.state.learning.work_checker = _work_verdict

    # Solve it step by step (guided.py): the Prepzy.ai doubt-solver flow on SAT/GRE/GMAT bank questions, with the
    # stored verified solution and the code-only checker deciding every step
    from prepzy_check.concepts import KEY_IDEAS
    from prepzy_check.guided import Guided

    def _guided_check(cartridge_id: str, item_id: str, working: str):
        try:
            return repair_checker.check(CheckRequest(cartridge=cartridge_id, question_id=item_id,
                                                     working_text=working))
        except Exception:                               # noqa: BLE001 - no verdict, never a guess
            return None
    guided = Guided(app.state.student_db, cartridges, _guided_check, app.state.learning, KEY_IDEAS.get)
    app.state.guided = guided

    def _guided_call(fn, *args):
        try:
            return fn(*args)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/v1/guided")
    def guided_start(body: GuidedStart, authorization: str | None = Header(default=None)) -> dict:
        student_id = bearer_student(authorization)
        require_live(body.cartridge)
        return _guided_call(guided.start, student_id, body.cartridge, body.question_id)

    @app.get("/v1/guided/{sid}")
    def guided_view(sid: str, authorization: str | None = Header(default=None)) -> dict:
        return _guided_call(guided.view, bearer_student(authorization), sid)

    @app.post("/v1/guided/{sid}/step")
    def guided_step(sid: str, body: GuidedStep, authorization: str | None = Header(default=None)) -> dict:
        return _guided_call(guided.step, bearer_student(authorization), sid, body.working)

    @app.post("/v1/guided/{sid}/hint")
    def guided_hint(sid: str, authorization: str | None = Header(default=None)) -> dict:
        return _guided_call(guided.hint, bearer_student(authorization), sid)

    @app.post("/v1/guided/{sid}/reveal")
    def guided_reveal(sid: str, authorization: str | None = Header(default=None)) -> dict:
        return _guided_call(guided.reveal, bearer_student(authorization), sid)

    @app.post("/v1/learning/mistakes/{mid}/repair")
    def learning_repair(mid: str, body: RepairBody, authorization: str | None = Header(default=None)) -> dict:
        """Repair the first proven wrong line (Final brief s7 step 3). The student's working before that line is
        kept and the rewritten part is checked by the same deterministic checker as every other check. A repair is
        guided correction: it never counts towards mastery."""
        student_id = bearer_student(authorization)
        learning = app.state.learning
        try:
            ctx = learning.repair_context(student_id, mid)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown mistake") from exc
        if ctx is None:
            raise api_errors.ApiError(409, "nothing_to_repair", "there is no line to repair for this mistake right now")
        working = "\n".join([*ctx["before"], *[ln for ln in body.working.splitlines() if ln.strip()]])
        try:
            result = repair_checker.check(CheckRequest(cartridge=ctx["cartridge"], question_id=ctx["item_id"],
                                                       working_text=working))
        except Exception as exc:                       # a pulled question, or nothing readable: no verdict
            raise api_errors.ApiError(409, "repair_unavailable", "this step cannot be checked right now") from exc
        step = result.first_wrong_step
        out = learning.record_repair(student_id, mid, body.working, result.verdict,
                                     {"first_wrong_line": step.line_number if step else None})
        msg = {"correct": "That step is right now, and the working reaches the answer.",
               "incorrect": (f"Not yet: line {step.line_number} still does not follow." if step else
                             "Not yet: the working does not reach the right answer.")}.get(
            result.verdict, "We could not check this line. Write it as an equation, or skip to a fresh question.")
        return {**out, "message": msg,
                "first_wrong_step": step.model_dump() if (step and result.verdict == "incorrect") else None}

    @app.get("/v1/next-question")
    def next_question(cartridge_id: str, authorization: str | None = Header(default=None),
                      limit: int = 5, skill: str | None = None) -> list[dict[str, object]]:
        cartridge = cartridges.get(cartridge_id)
        if cartridge is None:
            raise HTTPException(status_code=404, detail="unknown cartridge")
        student_id, _, profile = profile_for_bearer(authorization)
        if skill is not None and skill not in cartridge.skills:
            raise HTTPException(status_code=422, detail="unknown skill for cartridge")
        recommendations = recommend(cartridge, profile, limit=max(1, min(limit, 10)), skill=skill,
                                    exclude=_pulled(cartridge_id),
                                    outcomes=ledger_outcomes(student_id, cartridge_id))
        return [{
            "id": r.question.id,
            "question": r.question.question,
            "choices": r.question.choices,
            "content_area": r.question.content_area,
            "skill": r.question.skill,
            "difficulty": r.question.difficulty,
            "reason": r.reason,
            "target_mastery": round(r.target_mastery, 3),
            "mode": r.mode,
        } for r in recommendations]

    @app.get("/v1/twin")
    def twin(cartridge_id: str, question_id: str, misconception: str | None = None,
             attempt: int = 0) -> dict[str, object]:
        """A fresh, verified question that sets the same trap (twins.py). No student data."""
        cartridge = cartridges.get(cartridge_id)
        if cartridge is None:
            raise HTTPException(status_code=404, detail="unknown cartridge")
        question = cartridge.questions.get(question_id) or resolve_twin(cartridge, question_id)
        if question is None:
            raise HTTPException(status_code=404, detail="unknown question")
        t = twin_for(cartridge, question, misconception=misconception,
                     attempt=max(0, min(attempt, 1000)), pulled=_pulled(cartridge_id))
        if t is None:
            raise HTTPException(status_code=404, detail="no checked twin is available for this question")
        return {"id": t.id, "question": t.question, "choices": t.choices, "skill": t.skill,
                "difficulty": t.difficulty, "sets_trap": misconception}

    @app.get("/v1/plan")
    def plan(cartridge_id: str, authorization: str | None = Header(default=None)
             ) -> dict[str, object]:
        """Today's plan: fix recurring mistakes with twins, then the skills worth most points,
        then retention checks, plus a practice readiness range."""
        cartridge = cartridges.get(cartridge_id)
        if cartridge is None:
            raise HTTPException(status_code=404, detail="unknown cartridge")
        _, _, profile = profile_for_bearer(authorization)
        fix = []
        recent = [h for h in reversed(profile.history) if h.get("misconception")]
        seen: set[str] = set()
        for h in recent:
            m = h["misconception"]
            qid = h.get("question_id") or ""
            question = cartridge.questions.get(qid) or resolve_twin(cartridge, qid)
            if question is None or m in seen or profile.misconceptions.get(m, 0) < 1:
                continue
            seen.add(m)
            t = twin_for(cartridge, question, misconception=m,
                         attempt=profile.misconceptions[m], pulled=_pulled(cartridge_id))
            lib = misconceptions.get(m)
            fix.append({"misconception": m, "name": lib.name if lib else m,
                        "times": profile.misconceptions[m],
                        "twin_question_id": t.id if t else None,
                        "drill": list(lib.drill) if lib else []})
            if len(fix) == 3:
                break
        stakes = at_stake(cartridge, profile)[:3]
        practise = [{"skill": s.skill, "name": s.name, "mastery": s.mastery,
                     "questions_at_stake": s.questions_at_stake} for s in stakes]
        recheck = [{"id": r.question.id, "skill": r.target_skill}
                   for r in recommend(cartridge, profile, limit=10, exclude=_pulled(cartridge_id))
                   if r.mode == "retention"][:3]
        return {"fix_my_mistakes": fix, "worth_most_points": practise,
                "retention_checks": recheck, "readiness": readiness(cartridge, profile)}

    @app.get("/v1/profile")
    def get_profile(authorization: str | None = Header(default=None)) -> dict[str, object]:
        _, _, profile = profile_for_bearer(authorization)
        return profile.summary(skill_names)

    @app.delete("/v1/profile")
    def erase_profile(authorization: str | None = Header(default=None)) -> dict[str, bool]:
        student_id = bearer_student(authorization)
        token = store.issue_token(student_id)
        load_profile(student_id, token)          # authorises
        store.erase(student_id, token)
        return {"erased": True}

    # Global skill endpoints share the token-gated profile store. (v0.7 kept a second,
    # unauthenticated in-memory model keyed by a raw student_id: anyone could read or write any
    # student's record, and memory grew without bound. Fixed in v0.8.)
    @app.post("/v1/global/observe")
    def global_observe(body: ObserveBody, authorization: str | None = Header(default=None)
                       ) -> dict[str, object]:
        student_id, token, profile = profile_for_bearer(authorization)
        cartridge = cartridges.get(body.cartridge)
        if cartridge is None or body.question_id not in cartridge.questions:
            raise HTTPException(status_code=404, detail="unknown cartridge or question")
        question = cartridge.questions[body.question_id]
        verdict = grade_practice(question, body.response)
        try:
            state = observe_skill(profile, question.skill, correct=verdict.correct,
                                  error_type=verdict.misconception)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if verdict.misconception:
            profile.misconceptions[verdict.misconception] = profile.misconceptions.get(verdict.misconception, 0) + 1
        store.save(student_id, token, profile)
        return {"skill_id": question.skill, "correct": verdict.correct,
                "misconception": verdict.misconception, "mastery": round(state.mastery, 4),
                "profile": profile.summary(skill_names)}

    @app.get("/v1/global/next-skill")
    def global_next_skill(skills: str, authorization: str | None = Header(default=None)
                          ) -> dict[str, object]:
        _, _, profile = profile_for_bearer(authorization)
        candidates = [x.strip() for x in skills.split(",") if x.strip()][:200]
        if not candidates:
            raise HTTPException(status_code=422, detail="give at least one skill")
        pick = min(candidates, key=lambda k: (profile.skills[k].mastery if k in profile.skills
                                              else -1.0, k))
        return {"skill_id": pick, "profile": profile.summary(skill_names)}

    @app.post("/v1/english/score")
    def english_score(body: EnglishScoreBody,
                      authorization: str | None = Header(default=None)) -> dict[str, object]:
        """Score a text response. The release gate remains closed until calibrated.

        This endpoint intentionally does not accept a client-supplied score. The server obtains
        criterion scores from the configured model and applies the autonomous release policy.
        """
        student_id = bearer_student(authorization)
        from prepzy_check import catalog as _catalog
        if not _catalog.english_open():
            raise api_errors.ApiError(403, "coming_soon", "Writing and speaking practice are coming soon, with the "
                                                          "English sections.")
        if llm is None:
            raise HTTPException(status_code=503, detail="English scoring model is not configured")
        task = body.task
        response = body.response
        if task in {EnglishTask.IELTS_SPEAKING, EnglishTask.TOEFL_TAKE_INTERVIEW}:
            raise HTTPException(status_code=422, detail="speaking tasks require the audio scoring endpoint")
        scorer_llm = routed("english_scoring")          # provider and model chosen per call (ai_routing.py)
        model_version = getattr(scorer_llm, "name", None)
        evidence = (calibration_registry.get(task.value, model_version, criteria=RUBRICS[task])
                    if calibration_registry else None)
        # Never spend a model call when the server has no eligible calibration evidence.
        # The client cannot supply calibration_ok, model_version or calibration_version.
        if evidence is None:
            result = score_submission(task, response, model_scores=None, calibration_ok=False,
                                      model_version=model_version)
            return result.model_dump()
        # The essay is about to go to an external model: same age/guardian gate as the checker.
        # (The abstain path above sends nothing anywhere, so it needs no consent.)
        require_external_check_consent(student_id, "AI English scoring")
        try:
            with ai_scope(student_id, "english_score"):
                scored = LLMEnglishScorer(scorer_llm).score(task, response)
        except ai_cost_mod.AIRefused:
            # over the student's token budget or a global spend cap: the scorer abstains, as without a model
            return score_submission(task, response, model_scores=None, calibration_ok=False,
                                    model_version=model_version).model_dump()
        result = score_submission(
            task, response,
            model_scores=scored,
            calibration_ok=True,
            calibration_version=evidence.calibration_version,
            model_version=model_version,
            gate=CalibrationGate(),
        )
        return result.model_dump()

    @app.post("/v1/english/objective-score")
    def english_objective_score(body: EnglishObjectiveBody,
                                authorization: str | None = Header(default=None)) -> dict[str, object]:
        """Grade only server-bank item ids. Client-supplied expected answers are never accepted."""
        student_id = bearer_student(authorization)
        try:
            app.state.billing.consume(student_id, "check")
        except BillingError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        cartridge = cartridges.get(body.cartridge)
        if cartridge is None or cartridge.id not in {"sat_rw", "act_english", "gre_verbal", "gmat_verbal", "ielts_english", "toefl_english"}:
            raise HTTPException(status_code=422, detail="unknown English cartridge")
        results = []
        pulled = _pulled(cartridge.id)
        for attempt in body.items:
            question = cartridge.questions.get(attempt.id)
            if question is None:
                raise HTTPException(status_code=404, detail=f"unknown item: {attempt.id}")
            if attempt.id in pulled:
                # its key is under review: listed, never scored (reports.py)
                results.append({"id": attempt.id, "correct": None, "correct_answer": None,
                                "misconception": None, "withdrawn": True})
                continue
            verdict = grade_practice(question, attempt.response)
            results.append({"id": attempt.id, "correct": verdict.correct,
                            "correct_answer": verdict.correct_answer,
                            "misconception": verdict.misconception})
        scored = [x for x in results if not x.get("withdrawn")]
        total = len(scored)
        raw = sum(int(x["correct"]) for x in scored)
        return {"cartridge": cartridge.id, "raw_score": raw, "max_score": total,
                "proportion": raw / total if total else None, "reported_score": None,
                "withdrawn": len(results) - total,
                "score_scale": "raw_items_only_not_an_exam_score", "items": results}

    @app.post("/v1/english/speaking/validate")
    def english_speaking_validate(body: EnglishAudioBody,
                                  authorization: str | None = Header(default=None)) -> dict[str, object]:
        bearer_student(authorization)
        from prepzy_check import catalog as _catalog
        if not _catalog.english_open():
            raise api_errors.ApiError(403, "coming_soon", "Writing and speaking practice are coming soon, with the "
                                                          "English sections.")
        if body.task not in {EnglishTask.IELTS_SPEAKING, EnglishTask.TOEFL_LISTEN_AND_REPEAT, EnglishTask.TOEFL_TAKE_INTERVIEW}:
            raise HTTPException(status_code=422, detail="task is not a speaking task")
        from prepzy_english.models import AudioEvidence
        audio = AudioEvidence(media_type=body.media_type, duration_seconds=body.duration_seconds,
                               sample_rate_hz=body.sample_rate_hz, channels=body.channels,
                               transcript=body.transcript, transcript_confidence=body.transcript_confidence,
                               speech_quality=body.speech_quality, silence_ratio=body.silence_ratio)
        ok, reasons = validate_audio_evidence(audio)
        return {"status": "ready" if ok else "abstain", "input_quality": round((body.transcript_confidence + body.speech_quality + (1-body.silence_ratio))/3, 4), "reasons": reasons}

    @app.get("/v1/misconceptions/{misconception_id}")
    def misconception(misconception_id: str) -> dict[str, object]:
        m = misconceptions.get(misconception_id)
        if m is None:
            raise HTTPException(status_code=404, detail="unknown misconception")
        return {"id": m.id, "name": m.name, "error_type": m.error_type, "stage": m.stage,
                "drill": list(m.drill)}

    if serve_web:
        from prepzy_check.site_routes import site_router; app.include_router(site_router)  # public site, SEO + llms.txt (docs/32)
        @app.get("/")
        def index(host: str | None = Header(default=None)):
            from prepzy_check.site_routes import is_site_host
            if is_site_host(host):                             # marketing host root: one indexable home (docs/50)
                return RedirectResponse("/home", status_code=301)
            return FileResponse(WEB.parent / "app.html",       # the student app (v0.9)
                                headers={"Cache-Control": "no-cache"})

        from prepzy_check.web_routes import build_web_router
        app.include_router(build_web_router(WEB.parent))     # manifest, service worker, icons, store files

        @app.get("/check")
        def checker_page() -> RedirectResponse:
            # Keep old links working, but avoid a second checker UI with a separate auth flow.
            return RedirectResponse(url="/#check", status_code=307)

    @app.middleware("http")
    async def latency_metrics(request, call_next):
        """Record privacy-preserving route latency for the checking journey only."""
        tracked = {
            "/v1/check": "typed_check",
            "/v1/check/photo": "photo_check_legacy",
            "/v1/check/photo/preview": "photo_read_preview",
            "/v1/check/photo/confirm": "photo_check_confirm",
        }
        feature = tracked.get(request.url.path)
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            if feature:
                response.headers["X-Prepzy-Latency-Ms"] = str(round((perf_counter() - started) * 1000, 1))
            return response
        finally:
            if feature and hasattr(app.state, "student_db"):
                try:
                    duration = round((perf_counter() - started) * 1000, 1)
                    with app.state.student_db.tx() as conn:
                        cur = conn.execute("INSERT INTO request_latency(feature, duration_ms, status) "
                                           "VALUES (?,?,?)", (feature, duration, status))
                        if cur.lastrowid % 100 == 0:
                            conn.execute("DELETE FROM request_latency WHERE created < datetime('now','-30 days')")
                except Exception:
                    # Metrics must never turn a successful check into a failed response.
                    pass

    # Round 4 (2.1.1): a student with Terms/Privacy to re-accept gets 403 legal_reaccept_required on every gated route.
    consent.install_legal_gate(app, app.state.student_db, accounts)

    # Edge and observability (v0.16). Added last, so they wrap everything above; ClientIP is outermost.
    from prepzy_check import observability, security
    env = os.environ
    observability.install_routes(app, RELEASE_VERSION, env)
    security.install_headers(app, env, WEB.parent if serve_web else None)
    app.add_middleware(observability.RequestContextMiddleware)
    security.install_client_ip(app, env)
    return app



def _exam_tutor(llm):
    """The in-process "Talk it through" tutor (doubt_solver_app/exam_tutor.py). That folder sits beside src/ and
    is not part of the wheel: the image puts it on PYTHONPATH (Dockerfile), a checkout started from elsewhere
    gets the repository root added here. Where it is truly absent the app still starts and Talk it through
    answers "unavailable" (tutor_access, 501) instead of the whole service failing at import (v0.19)."""
    import importlib
    import logging
    import sys
    try:
        return importlib.import_module("doubt_solver_app.exam_tutor").ExamTutor(llm)
    except ModuleNotFoundError as exc:
        if exc.name not in ("doubt_solver_app", "doubt_solver_app.exam_tutor"):
            raise                                    # a real missing dependency inside the tutor: do not hide it
    if (ROOT / "doubt_solver_app" / "exam_tutor.py").is_file() and str(ROOT) not in sys.path:
        sys.path.append(str(ROOT))
        importlib.invalidate_caches()
        try:
            return importlib.import_module("doubt_solver_app.exam_tutor").ExamTutor(llm)
        except ModuleNotFoundError as exc:
            if exc.name not in ("doubt_solver_app", "doubt_solver_app.exam_tutor"):
                raise
    logging.getLogger("prepzy.api").warning(
        "doubt_solver_app is not importable: Talk it through is off (put the repository root on PYTHONPATH)")
    return None


def _app_from_env() -> FastAPI:
    """PREPZY_LLM=anthropic|openai + PREPZY_LLM_MODEL turn on photo reading, LLM extraction and
    English scoring (engine/providers/http.py); PREPZY_MATHPIX_APP_ID/KEY make Mathpix the photo
    reader. Without them the app runs keyless."""
    from prepzy_check import ai_cost, config, observability
    from prepzy_check.plugins import MathpixReader, VisionLLMReader
    config.enforce_production()          # refuses to start in production with default/missing secrets
    observability.configure_logging()
    # the one place the model is chosen: pinned id, wrapped for metering (bound to the store in create_app)
    llm = ai_cost.provider_from_env()
    # v0.15: Mathpix is the primary handwriting reader when configured; the vision LLM otherwise
    reader = MathpixReader.from_env() or (VisionLLMReader(llm) if llm is not None else None)
    return create_app(llm=llm, reader=reader)


app = _app_from_env()
