"""Routes for the standalone student app: accounts, practice, dashboard, notebook, billing.

Auth: `Authorization: Bearer <token>` from /v1/auth/signup or /v1/auth/signin. The skill
profile (BKT, misconceptions) is updated server-side from practice answers, so the dashboard,
plan, readiness and twins all see on-screen practice as well as photo checks.
"""

from __future__ import annotations

import os
import secrets
import json
import logging
from datetime import date, timedelta

from prepzy_check.learning import RULES_VERSION as learning_rules_version

from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from prepzy_check import misconceptions
from prepzy_check.accounts import (Accounts, AuthError, LOGIN_FAILS_PER_EMAIL, LOGIN_FAILS_PER_IP,
                                   RESET_LINK_MINUTES, RESETS_PER_EMAIL_PER_HOUR,
                                   RESETS_PER_IP_PER_HOUR, ResetLinkInvalid, SIGNUPS_PER_IP_PER_HOUR,
                                   Throttled, UNUSABLE_HASH)
from prepzy_check.billing import PLANS, Billing, BillingError
from prepzy_check.cartridge import Cartridge
from prepzy_check.db import Store
from prepzy_check import consent, erasure
from prepzy_check.guardian import (REQUESTS_PER_IP_PER_HOUR, REQUESTS_PER_STUDENT_PER_DAY, Guardian,
                                   mask_email as guardian_mask)
from prepzy_check.concepts import Concepts
from prepzy_check.impact import at_stake, readiness
from prepzy_check import intelligence
from prepzy_check.mocks import COVERAGE, EXTRA_TIME, FORMATS, FULL_EXAMS, MockError, Mocks
from prepzy_check.errors import ApiError
from prepzy_check.notifications import Mailer, Notifications
from prepzy_check import verification as verify_mod
from prepzy_check import marketing as marketing_mod
from prepzy_check.sso import SSO, SSOError
from prepzy_check.practice import Practice
from prepzy_check.skill_profile import ProfileStore, observe_skill


class GoalBody(BaseModel):
    exam: str = Field(max_length=16)
    target: float | None = None
    test_date: str | None = Field(default=None, max_length=10)
    hours_per_week: float = 6


class VerifyToken(BaseModel):
    token: str = Field(min_length=20, max_length=100)


class SignUp(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=200)
    name: str = Field(default="", max_length=80)
    country: str = Field(default="", max_length=2)
    exam: str = Field(default="", max_length=40)
    exam_date: str | None = None
    birth_year: int | None = Field(default=None, ge=1940, le=2025)
    guardian_email: str | None = Field(default=None, max_length=254)
    accept_terms: bool = False          # Session 1: the Terms and Privacy checkbox (required unless PREPZY_REQUIRE_TERMS=0)
    research_consent: bool | None = None  # optional, off unless ticked; None = the box was not shown, so nothing is recorded


class LegalChoice(BaseModel):
    accept: list[str] = Field(default_factory=list, max_length=2)     # "terms", "privacy"
    research: bool | None = None


class ForgotPassword(BaseModel):
    email: str = Field(max_length=254)


class ResetPassword(BaseModel):
    token: str = Field(max_length=300)
    new_password: str = Field(min_length=8, max_length=200)


class GuardianRequest(BaseModel):
    guardian_email: str | None = Field(default=None, max_length=254)


class GuardianToken(BaseModel):
    token: str = Field(max_length=300)


class GuardianConfirm(BaseModel):
    token: str = Field(max_length=300)
    agree: bool = False
    guardian_name: str = Field(default="", max_length=120)


class GuardianRevoke(BaseModel):
    token: str | None = Field(default=None, max_length=300)


class SetAge(BaseModel):
    birth_year: int = Field(ge=1940, le=2025)
    guardian_email: str | None = Field(default=None, max_length=254)


class SsoExchange(BaseModel):
    code: str = Field(max_length=100)


class RefreshBody(BaseModel):
    refresh_token: str = Field(max_length=200)


class LogoutBody(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=200)


class ChangePassword(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class SignIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class MeUpdate(BaseModel):
    """Right to correction (GDPR Art. 16, DPDP s.12, CCPA correction). Only fields that are sent
    change; `exam_date: null` clears the date. Email and birth year are not editable here."""
    name: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=2)
    exam: str | None = Field(default=None, max_length=40)
    exam_date: str | None = None


class ConsentBody(BaseModel):
    marketing_email: bool


class UnsubscribeBody(BaseModel):
    token: str = Field(max_length=200)


class ReviewReminderBody(BaseModel):
    review_reminder_email: bool


class EraseAccount(BaseModel):
    password: str = Field(max_length=200)
    confirm: str = Field(max_length=40)      # must be exactly "ERASE MY DATA"


class StartSession(BaseModel):
    cartridge: str
    mode: str = "adaptive"
    length: int | None = Field(default=None, ge=1, le=60)
    skill: str | None = None
    item_id: str | None = Field(default=None, max_length=120)
    misconception: str | None = Field(default=None, max_length=100)


class Answer(BaseModel):
    item_id: str = Field(max_length=80)
    response: str | list[str] = Field(max_length=40)
    seconds: float | None = Field(default=None, ge=0, le=3600)


class CustomTest(BaseModel):
    cartridge: str
    skills: list[str] | None = Field(default=None, max_length=40)
    length: int = Field(default=15, ge=3, le=60)
    difficulty: str = "mixed"
    minutes: int | None = Field(default=None, ge=0, le=240)
    include_mistakes: bool = False


class MockAnswer(BaseModel):
    item_id: str = Field(max_length=80)
    response: str | list[str] | None = None
    seconds: float | None = Field(default=None, ge=0, le=3600)
    flag: bool | None = None


class Prefs(BaseModel):
    reminders: bool | None = None
    progress: bool | None = None
    quiet_start: int | None = Field(default=None, ge=0, le=23)
    quiet_end: int | None = Field(default=None, ge=0, le=23)
    tz_minutes: int | None = Field(default=None, ge=-720, le=840)
    daily_cap: int | None = Field(default=None, ge=0, le=5)
    snooze_until: str | None = None


class LoopAnswer(BaseModel):
    item_id: str = Field(max_length=80)
    response: str | list[str] = Field(max_length=40)
    working: str | None = Field(default=None, max_length=4000)   # worked steps, asked for on a step-checkable transfer


class LoopHint(BaseModel):
    item_id: str = Field(max_length=80)


class Checkout(BaseModel):
    plan: str


class RazorpayPaid(BaseModel):
    ref: str
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


def build_router(cartridges: dict[str, Cartridge], store: Store, profiles: ProfileStore | None,
                 skill_names: dict[str, str],
                 external_checks_require_consent: bool = False,
                 photo_check_available: bool = False, ai_cost=None) -> APIRouter:
    secret = os.environ.get("PREPZY_AUTH_SECRET", "").encode()
    if len(secret) < 16:
        if os.environ.get("PREPZY_ENV") == "production":
            raise RuntimeError("PREPZY_AUTH_SECRET (16+ chars) is required in production")
        secret = secrets.token_bytes(32)    # dev only: tokens die on restart (docs/18)
    accounts = Accounts(store, secret)
    notes = Notifications(store)
    mailer = Mailer()
    from prepzy_check.review_reminders import ReviewReminders
    review_reminders = ReviewReminders(store, secret)   # release checklist B4: the daily "reviews due" email
    from prepzy_check.ratings import CALLS_PER_HOUR as RATING_CALLS, RatingError, Ratings
    ratings = Ratings(store)                            # 1 Dec owner request: in-app ratings (migration 0037)
    guardian = Guardian(store, secret)
    sso = SSO(store, accounts)
    verifier = verify_mod.Verification(store, accounts)
    consents = marketing_mod.Consents(store, secret)
    from prepzy_check import analytics as analytics_mod
    analytics = analytics_mod.Analytics(store, analytics_mod.analytics_secret(secret))
    from prepzy_check.funnel_events import Funnel
    funnel = Funnel(store, analytics)         # Round 5 (A6): allow-listed funnel events, outcomes from the ledger

    def on_paid(student: str, plan_name: str, until: str) -> None:
        notes.payment_received(student, plan_name, until)
        plan_id = analytics_mod.PLAN_ID_BY_NAME.get(plan_name)
        analytics.safe(student, "purchase", {"plan": plan_id} if plan_id else {})
        if plan_id:
            funnel.safe(student, "paid", {"plan": plan_id})

    billing = Billing(store, on_paid=on_paid, on_revoked=notes.pass_revoked,
                      on_failed=notes.payment_failed)
    from prepzy_check.platform import EXAM_NAMES, PlatformSettings, family_of
    platform = PlatformSettings(store)
    from prepzy_check.flags import Flags
    feature_flags = Flags(store)         # brief 8.2: CMS-controlled feature flags

    def exam_open(exam_or_cartridge: str | None) -> None:
        """403 when an admin has switched this exam off in the CMS (Platform settings), or when the exam or
        section is coming soon (catalog.py: only SAT, GRE and GMAT maths are open, v0.22.1)."""
        from prepzy_check import catalog
        if catalog.is_coming_soon(exam_or_cartridge):
            c_ = cartridges.get(exam_or_cartridge or "")
            name = c_.name if c_ is not None else EXAM_NAMES.get(family_of(exam_or_cartridge) or "", "This exam")
            raise ApiError(403, "coming_soon", f"{name} is coming soon. Maths for the SAT, GRE and GMAT is open now.")
        if not platform.is_open(exam_or_cartridge):
            name = EXAM_NAMES.get(family_of(exam_or_cartridge) or "", "This exam")
            raise ApiError(403, "forbidden", f"{name} is not offered right now. Choose another exam in Settings.")

    def photo_on() -> bool:
        return bool(photo_check_available() if callable(photo_check_available) else photo_check_available)
    practice = Practice(store, cartridges)
    from prepzy_check.learning import Learning
    learning = Learning(store, cartridges)
    learning.flag_on = lambda name, s: feature_flags.enabled(name, s)    # backlog section 5 flags (off by default)
    mocks = Mocks(store, cartridges, practice)
    concepts = Concepts(store, cartridges)
    concept_model = intelligence.ConceptModel(store, cartridges)
    goals = intelligence.Goals(store)
    planner = intelligence.StudyPlanner(store, cartridges, concept_model, goals)
    from prepzy_check.coach import Coach
    coach = Coach(store, cartridges, learning, planner, concepts)
    progress = intelligence.Progress(store, cartridges)
    from prepzy_check import ai_cost as ai_cost_mod
    ai_cost = ai_cost if ai_cost is not None else ai_cost_mod.AICost(store, mailer=mailer)

    def plan_of(student: str) -> str:
        return "free" if billing.entitlement(student)["plan"] == "free" else "paid"
    r = APIRouter()
    # Shared with legacy API routes so every student-data surface verifies the same bearer token.
    r.accounts = accounts
    r.analytics = analytics

    def student_of(authorization: str | None) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="sign in first")
        try:
            student = accounts.verify(authorization[7:])
            # A valid signature alone is insufficient: deleted/nonexistent accounts must
            # not retain access to student-data routes. Resolve identity against the DB.
            accounts.me(student)
            return student
        except AuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    def profile_of(student: str):
        if profiles is None:
            return None
        return profiles.load(student, profiles.issue_token(student))

    def observer(student: str):
        def observe(skill: str, correct: bool, misconception: str | None, qid: str) -> None:
            if profiles is None:
                return
            p = profile_of(student)
            observe_skill(p, skill, correct=correct, error_type=misconception)
            p.history[-1]["question_id"] = qid
            if misconception:
                p.misconceptions[misconception] = p.misconceptions.get(misconception, 0) + 1
            profiles.save(student, profiles.issue_token(student), p)
        return observe

    def after_answers(student: str, cartridge_id: str, skills: set[str]) -> None:
        """Celebrate a skill that just reached 'mastered' (deduplicated per skill)."""
        for m in concepts.mastery(student, cartridge_id):
            if m["skill"] in skills and m["level"] == "mastered":
                notes.mastered(student, m["name"], m["skill"])

    def cart(cid: str) -> Cartridge:
        c = cartridges.get(cid)
        if c is None:
            raise HTTPException(status_code=404, detail="unknown exam")
        return c

    def age_allows_external_working(student: str) -> bool:
        return consent.student_status(store, student) == consent.ALLOWED

    # ------------------------------------------------------------ accounts
    def client_ip(request: Request) -> str:
        # The socket peer. X-Forwarded-For is client-controlled, so it is never read here: behind a
        # load balancer, security.ClientIPMiddleware (PREPZY_TRUSTED_PROXIES) has already replaced the
        # peer with the real client address, and only when the peer is a configured proxy.
        return request.client.host if request.client else "unknown"

    def too_many(detail: str = "too many attempts: try again in 15 minutes",
                 seconds: int = 900) -> HTTPException:
        return HTTPException(status_code=429, detail=detail, headers={"Retry-After": str(seconds)})

    def public_gate(key: str) -> None:
        """Throttle token-guessing on routes that have no session (guardian and reset links)."""
        if accounts.blocked(key, LOGIN_FAILS_PER_IP):
            raise too_many()

    def datetime_ref() -> str:
        return secrets.token_hex(6)

    @r.post("/v1/auth/signup")
    def signup(body: SignUp, request: Request) -> dict:
        if consent.terms_required() and not body.accept_terms:
            raise ApiError(422, "terms_required", "please accept the Terms of Service and the Privacy Notice to "
                                                  "create an account")
        legal = {"accept_terms": body.accept_terms, "research_consent": body.research_consent}
        body = SignUp(**body.model_dump(exclude=set(legal)))
        ip_key = "signup-ip:" + client_ip(request)
        if accounts.blocked(ip_key, SIGNUPS_PER_IP_PER_HOUR, 3600):
            raise too_many("too many sign-ups from this network: try again later")
        accounts.record_failure(ip_key)
        if verify_mod.mode() == "verify":
            # v0.15: identical 202 reply for new and registered addresses (no enumeration)
            try:
                outcome, token = verifier.start_signup(**body.model_dump(exclude={"accept_terms",
                                                                                   "research_consent"}))
            except (AuthError, ValueError) as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            email = body.email.strip().lower()
            email_key = "signup-email:" + email
            if not accounts.blocked(email_key, verify_mod.SIGNUP_ATTEMPTS_PER_EMAIL_PER_HOUR, 3600):
                accounts.record_failure(email_key)
                if outcome == "new":
                    mailer.send(email, "Finish creating your Prepzy account",
                                f"Open this link within {verify_mod.PENDING_HOURS} hours to confirm your email and "
                                f"finish signing up:\n{mailer.public_url()}/verify#{token}\n\nIf you did not try "
                                f"to sign up, ignore this email and no account will be created.", kind="verify_signup")
                else:
                    mailer.send(email, "Someone tried to sign up with your email",
                                "Someone (perhaps you) tried to create a new Prepzy account with this address, "
                                "but you already have one. Sign in instead, or use 'Forgot password' on the sign-in "
                                f"screen:\n{mailer.public_url()}/signin\n\nIf this was not you, no action is needed.",
                                kind="signup_existing")
            return JSONResponse(status_code=202, content=verify_mod.CHECK_EMAIL)
        try:
            out = accounts.sign_up(**body.model_dump(exclude={"accept_terms", "research_consent"}))
        except (AuthError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if legal["accept_terms"]:
            for doc in consent.LEGAL_VERSIONS:
                consent.record_acceptance(store, out["student_id"], doc, True, "signup_checkbox")
        adult = body.birth_year is not None and not consent.possibly_minor(body.birth_year)
        if legal["research_consent"] is not None:     # only a choice the student was shown is recorded
            consent.record_acceptance(store, out["student_id"], "research", bool(legal["research_consent"]) and adult,
                                      "signup_checkbox")      # a possible minor's tick is never recorded as a yes
        analytics.safe(out["student_id"], "signup", {"method": "password"})
        funnel.safe(out["student_id"], "signup", {"method": "password"})
        try:      # a confirmation link, in the background: the student is already in and never waits for it
            started = verifier.start_verify(out["student_id"])
            if started:
                v_email, v_token = started
                mailer.send(v_email, "Confirm your Prepzy email",
                            f"Welcome to Prepzy. Confirm this address so you can always get back into your account "
                            f"(the link works for {verify_mod.PENDING_HOURS} hours):\n"
                            f"{mailer.public_url()}/verify#{v_token}", kind="verify_email")
        except Exception:                     # noqa: BLE001 - mail trouble never blocks sign-up
            logging.getLogger("prepzy.auth").exception("could not send the confirmation email")
        return out

    @r.post("/v1/auth/verify-email")
    def verify_email(body: VerifyToken, request: Request) -> dict:
        """Spend a verification link: finishes a pending sign-up (and signs in) or marks an
        existing account's address as verified."""
        ip_key = "verify-ip:" + client_ip(request)
        if accounts.blocked(ip_key, LOGIN_FAILS_PER_IP):
            raise too_many()
        try:
            out = verifier.finish_signup(body.token)
            if consent.terms_required():      # the pending sign-up could only start with the box ticked
                for doc in consent.LEGAL_VERSIONS:
                    consent.record_acceptance(store, out["student_id"], doc, True, "signup_checkbox")
            analytics.safe(out["student_id"], "signup", {"method": "email_link"})
            funnel.safe(out["student_id"], "signup", {"method": "email_link"})
            return out
        except verify_mod.LinkInvalid:
            pass
        try:
            verifier.finish_verify(body.token)
            return {"email_verified": True}
        except verify_mod.LinkInvalid as exc:
            accounts.record_failure(ip_key)
            raise ApiError(410, "verify_link_invalid", str(exc)) from exc

    @r.post("/v1/auth/verify-email/resend")
    def resend_verification(authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        key = "verify-resend:" + s
        if accounts.blocked(key, 3, 3600):
            raise too_many("a link was sent recently: check your inbox or try again in an hour", 3600)
        accounts.record_failure(key)
        started = verifier.start_verify(s)
        if started:
            email, token = started
            mailer.send(email, "Confirm your Prepzy email",
                        f"Open this link within {verify_mod.PENDING_HOURS} hours to confirm this address:\n"
                        f"{mailer.public_url()}/verify#{token}", kind="verify_email")
        return {"sent": bool(started), "email_verified": not started and verifier.verified(s)}

    @r.post("/v1/auth/signin")
    def signin(body: SignIn, request: Request) -> dict:
        email_key = "signin-email:" + body.email.strip().lower()
        ip_key = "signin-ip:" + client_ip(request)
        if (accounts.blocked(email_key, LOGIN_FAILS_PER_EMAIL)
                or accounts.blocked(ip_key, LOGIN_FAILS_PER_IP)):
            raise too_many("too many sign-in attempts: try again in 15 minutes")
        try:
            out = accounts.sign_in(body.email, body.password)
        except AuthError as exc:
            accounts.record_failure(email_key)
            accounts.record_failure(ip_key)
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        accounts.clear_failures(email_key)
        return out

    FORGOT_REPLY = {"sent": True, "message": "If an account exists for that address, a link to "
                    f"reset the password is on its way. It works for {RESET_LINK_MINUTES} minutes."}

    @r.post("/v1/auth/forgot")
    def forgot_password(body: ForgotPassword, request: Request) -> dict:
        """Start a password reset. The reply is identical for registered and unknown addresses, and
        for an address that has already asked too often (that case just sends nothing), so the
        endpoint cannot be used to find out who has an account."""
        ip_key = "forgot-ip:" + client_ip(request)
        email = body.email.strip().lower()
        if accounts.blocked(ip_key, RESETS_PER_IP_PER_HOUR, 3600):
            raise too_many("too many reset requests from this network: try again later", 3600)
        accounts.record_failure(ip_key)
        email_key = "forgot-email:" + email
        throttled = accounts.blocked(email_key, RESETS_PER_EMAIL_PER_HOUR, 3600)
        accounts.record_failure(email_key)
        token = None if throttled else accounts.request_reset(email)
        if token:
            link = f"{mailer.public_url()}/reset#{token}"
            mailer.send(email, "Reset your Prepzy password",
                        f"Someone asked to reset the password for this Prepzy account.\n\n"
                        f"Open this link within {RESET_LINK_MINUTES} minutes to choose a new one:\n"
                        f"{link}\n\nIt works once. If this was not you, ignore this email: your "
                        f"password has not changed.", kind="password_reset")
        return FORGOT_REPLY

    @r.post("/v1/auth/reset")
    def reset_password(body: ResetPassword, request: Request) -> dict:
        """Spend a reset link. Ends every session on every device; the student signs in again."""
        ip_key = "reset-ip:" + client_ip(request)
        if accounts.blocked(ip_key, LOGIN_FAILS_PER_IP):
            raise too_many()
        try:
            student = accounts.reset_password(body.token, body.new_password)
        except ResetLinkInvalid as exc:
            accounts.record_failure(ip_key)
            raise ApiError(410, "reset_link_invalid", str(exc)) from exc
        except AuthError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        row = store.one("SELECT email FROM accounts WHERE id=?", (student,))
        if row:
            accounts.clear_failures("signin-email:" + row["email"])    # a locked-out student can sign in now
        return {"reset": True}

    # ------------------------------------------------------------ single sign-on (sso.py)
    def sso_back(fragment: str, clear_cookie: bool = True) -> RedirectResponse:
        resp = RedirectResponse(url="/signin#" + fragment, status_code=303,
                                headers={"Cache-Control": "no-store"})
        if clear_cookie:
            resp.delete_cookie("pz_sso", path="/v1/auth/sso")
        return resp

    @r.get("/v1/auth/sso/providers")
    def sso_providers() -> dict:
        """Which provider buttons the app may show. Everything is false until configured."""
        return sso.enabled()

    @r.get("/v1/auth/sso/{provider}/start")
    def sso_start(provider: str, request: Request):
        ip_key = "sso-ip:" + client_ip(request)
        if provider not in ("google", "apple"):
            return sso_back("sso-error/unavailable")
        if accounts.blocked(ip_key, LOGIN_FAILS_PER_IP):
            return sso_back("sso-error/busy")
        accounts.record_failure(ip_key)
        try:
            url, binder = sso.start(provider)
        except SSOError as exc:
            return sso_back("sso-error/" + exc.reason)
        resp = RedirectResponse(url=url, status_code=302, headers={"Cache-Control": "no-store"})
        resp.set_cookie("pz_sso", binder, **sso.cookie_attrs())
        return resp

    async def sso_finish(provider: str, request: Request, params: dict):
        ip_key = "sso-ip:" + client_ip(request)
        if provider not in ("google", "apple"):
            return sso_back("sso-error/unavailable")
        if accounts.blocked(ip_key, LOGIN_FAILS_PER_IP):
            return sso_back("sso-error/busy")
        try:
            code = sso.callback(provider, params, request.cookies.get("pz_sso"))
        except SSOError as exc:
            accounts.record_failure(ip_key)
            return sso_back("sso-error/" + exc.reason)
        return sso_back("sso/" + code)

    @r.get("/v1/auth/sso/{provider}/callback")
    async def sso_callback_get(provider: str, request: Request):
        return await sso_finish(provider, request, dict(request.query_params))

    @r.post("/v1/auth/sso/{provider}/callback")
    async def sso_callback_post(provider: str, request: Request):
        """Apple returns the result as a form POST (response_mode=form_post)."""
        return await sso_finish(provider, request, {k: str(v) for k, v in (await request.form()).items()})

    @r.post("/v1/auth/sso/exchange")
    def sso_exchange(body: SsoExchange, request: Request) -> dict:
        """Trade the one-time code from the redirect for Prepzy tokens. Works once, for two minutes."""
        key = "sso-ex-ip:" + client_ip(request)
        public_gate(key)
        try:
            out = sso.exchange(body.code)
        except SSOError as exc:
            accounts.record_failure(key)
            raise ApiError(400, "sso_failed", "this sign-in link was already used or has expired") from exc
        row = store.one("SELECT birth_year FROM accounts WHERE id=?", (out["student_id"],))
        return {**out, "age_required": row["birth_year"] is None,
                "consent": guardian.status(out["student_id"])}

    @r.post("/v1/auth/refresh")
    def refresh(body: RefreshBody, request: Request) -> dict:
        """Trade a refresh token for a new access token AND a new refresh token (rotation)."""
        ip_key = "refresh-ip:" + client_ip(request)
        if accounts.blocked(ip_key, LOGIN_FAILS_PER_IP):
            raise too_many()
        try:
            return accounts.refresh(body.refresh_token)
        except AuthError as exc:
            accounts.record_failure(ip_key)
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    @r.post("/v1/auth/logout")
    def logout(body: LogoutBody | None = None,
               authorization: str | None = Header(default=None)) -> dict:
        """End this device's session now. Works with the refresh token alone when the access
        token has already expired. Idempotent."""
        if authorization and authorization.startswith("Bearer "):
            try:
                _, sid = accounts.verify_session(authorization[7:])
                accounts.logout(sid)
            except AuthError:
                pass                                  # already ended: nothing to revoke
        if body and body.refresh_token:
            accounts.logout_refresh(body.refresh_token)
        return {"signed_out": True}

    @r.post("/v1/auth/logout-all")
    def logout_all(authorization: str | None = Header(default=None)) -> dict:
        accounts.logout_all(student_of(authorization))
        return {"signed_out_everywhere": True}

    @r.post("/v1/auth/password")
    def change_password(body: ChangePassword, authorization: str | None = Header(default=None)
                        ) -> dict:
        """Change the password. Every existing token (all devices) stops working; the response
        carries a fresh session for this device."""
        s = student_of(authorization)
        key = "password:" + s
        if accounts.blocked(key, LOGIN_FAILS_PER_EMAIL):
            raise too_many()
        try:
            return accounts.change_password(s, body.current_password, body.new_password)
        except AuthError as exc:
            accounts.record_failure(key)
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @r.get("/v1/me")
    def me(authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        from prepzy_check.transcribe import routes as _tx_routes     # lazy, as before: avoids an import cycle
        ent = billing.entitlement(s)
        age_ok = age_allows_external_working(s)
        pw = store.one("SELECT pw_hash FROM accounts WHERE id=?", (s,))
        return {**accounts.me(s), "entitlement": ent, "consent": guardian.status(s),
                "phone_verify_required": False,     # phone verification is gone; kept for shape
                "legal": consent.legal_status(store, s),
                "has_password": bool(pw) and pw["pw_hash"] != UNUSABLE_HASH,
                "disabled_exams": list(platform.disabled()),
                "features": {"talk_it_through": False,     # the tutor is gone (maths-only web product); kept for shape
                    "photo_check": age_ok and photo_on(),
                    "photo_check_available": photo_on(),
                    "transcription_v2": _tx_routes.enabled() and photo_on()
                    and feature_flags.allows_any("transcription_v2", s, sorted(_tx_routes.SUPPORTED_CARTRIDGES)),
                    # a bank question is checked by code alone when outside AI is not cleared (api.py /v1/check)
                    "typed_check_bank": True,
                    "typed_check": age_ok if external_checks_require_consent else True}}

    @r.get("/v1/flags")
    def my_flags(authorization: str | None = Header(default=None)) -> dict:
        """Brief 8.2: the feature flags that apply to the signed-in student (exam- and plan-specific ones are
        evaluated for their current exam and plan)."""
        s = student_of(authorization)
        exam = (accounts.me(s) or {}).get("exam") or None
        return {"flags": feature_flags.for_student(s, exam=exam, plan=plan_of(s))}

    @r.post("/v1/me/legal")
    def legal_choice(body: LegalChoice, authorization: str | None = Header(default=None)) -> dict:
        """Accept the current Terms / Privacy versions (after a change), or turn research consent on or off."""
        s = student_of(authorization)
        for doc in body.accept:
            if doc not in consent.LEGAL_VERSIONS:
                raise ApiError(422, "unknown_document", f"unknown document {doc}")
            consent.record_acceptance(store, s, doc, True, consent.acceptance_method(store, s, doc))
        if body.research is not None:
            by = (store.one("SELECT birth_year FROM accounts WHERE id=?", (s,)) or {"birth_year": None})["birth_year"]
            if body.research and (by is None or consent.possibly_minor(by)):
                raise ApiError(422, "invalid_input", "research consent is for adults only")
            consent.record_acceptance(store, s, "research", body.research, "settings")
        return consent.legal_status(store, s)

    @r.post("/v1/me/age")
    def set_age(body: SetAge, authorization: str | None = Header(default=None)) -> dict:
        """Say how old you are, once. Needed after single sign-on (no birth year yet) and for older
        accounts without one. It cannot be changed afterwards, so it cannot be flipped to dodge the
        guardian rule. Under 18 needs a guardian email; asking the guardian is a separate step."""
        s = student_of(authorization)
        row = store.one("SELECT email, birth_year FROM accounts WHERE id=?", (s,))
        if row["birth_year"] is not None:
            raise ApiError(409, "age_already_set", "your age is already recorded and cannot be changed here")
        minor = consent.possibly_minor(body.birth_year)
        email = (body.guardian_email or "").strip()
        if minor:
            from prepzy_check.accounts import EMAIL
            if not EMAIL.match(email):
                raise ApiError(422, "guardian_email_required",
                               "students under 18 need a parent or guardian email")
            if email.lower() == row["email"].lower():
                raise ApiError(422, "guardian_email_same",
                               "use your parent or guardian's own email, not your own")
        with store.tx() as c:
            c.execute("UPDATE accounts SET birth_year=?, guardian_email=COALESCE(?, guardian_email) "
                      "WHERE id=? AND birth_year IS NULL", (body.birth_year, email or None, s))
        analytics.enroll(s)          # adults only: a sign-up event dated to the account's creation
        funnel.safe(s, "signup", {"method": "late"})
        return {**accounts.me(s), "consent": guardian.status(s)}

    # ------------------------------------------------------------ guardian consent (guardian.py)
    @r.get("/v1/guardian")
    def guardian_status(authorization: str | None = Header(default=None)) -> dict:
        return guardian.status(student_of(authorization))

    @r.post("/v1/guardian/request")
    def guardian_request(body: GuardianRequest, request: Request,
                         authorization: str | None = Header(default=None)) -> dict:
        """Email the guardian a single-use approval link (7 days). Asking again voids older links."""
        s = student_of(authorization)
        ip_key = "guardian-ip:" + client_ip(request)
        if (accounts.blocked(ip_key, REQUESTS_PER_IP_PER_HOUR, 3600)
                or accounts.blocked("guardian-req:" + s, REQUESTS_PER_STUDENT_PER_DAY, 86400)):
            raise too_many("too many approval emails requested: try again tomorrow", 3600)
        if not mailer.available:
            raise ApiError(503, "consent_email_unavailable",
                           "email is not set up on this server, so the approval link cannot be sent")
        token, email, first = guardian.request(s, body.guardian_email)
        accounts.record_failure(ip_key)
        accounts.record_failure("guardian-req:" + s)
        link = f"{mailer.public_url()}/guardian#{token}"
        who = first or "A student"
        mailer.send(email, "Please review a Prepzy account approval request",
                    f"{who} has asked you, as their parent or guardian, to approve the optional AI "
                    f"features of their Prepzy study account.\n\nRead what you would be approving, "
                    f"and approve or decline, here (the link works once and expires in 7 days):\n"
                    f"{link}\n\nIf you do not know this student, ignore this email and nothing "
                    f"will be switched on.", kind="guardian_request")
        return {"sent": True, "guardian_email_hint": guardian_mask(email), **guardian.status(s)}

    @r.post("/v1/guardian/preview")
    def guardian_preview(body: GuardianToken, request: Request) -> dict:
        """What the guardian reads before deciding. Does not spend the link."""
        public_gate("guardian-pub:" + client_ip(request))
        try:
            return guardian.preview(body.token)
        except ApiError:
            accounts.record_failure("guardian-pub:" + client_ip(request))
            raise

    @r.post("/v1/guardian/confirm")
    def guardian_confirm(body: GuardianConfirm, request: Request) -> dict:
        key = "guardian-pub:" + client_ip(request)
        public_gate(key)
        try:
            student, revoke_token = guardian.confirm(body.token, agree=body.agree,
                                                     guardian_name=body.guardian_name,
                                                     ip=client_ip(request))
        except ApiError as exc:
            if exc.code == "consent_link_invalid":
                accounts.record_failure(key)
            raise
        row = store.one("SELECT guardian_email FROM accounts WHERE id=?", (student,))
        notes.guardian_decision(student, "approved", datetime_ref())
        if row and row["guardian_email"]:
            mailer.send(row["guardian_email"], "Prepzy approval recorded",
                        "You approved the optional AI features of a Prepzy student account.\n\n"
                        "You can withdraw that approval at any time, and the features switch off at "
                        f"once, with this link:\n{mailer.public_url()}/guardian#{revoke_token}\n",
                        kind="guardian_confirmed")
        return {"approved": True}

    @r.post("/v1/guardian/decline")
    def guardian_decline(body: GuardianToken, request: Request) -> dict:
        key = "guardian-pub:" + client_ip(request)
        public_gate(key)
        try:
            student = guardian.decline(body.token)
        except ApiError:
            accounts.record_failure(key)
            raise
        notes.guardian_decision(student, "declined", datetime_ref())
        return {"declined": True}

    @r.post("/v1/guardian/revoke")
    def guardian_revoke(body: GuardianRevoke | None = None, request: Request = None,
                        authorization: str | None = Header(default=None)) -> dict:
        """Withdraw approval. A guardian uses the link from the confirmation email (token); the
        signed-in student can withdraw too. The AI features switch off at once. Idempotent."""
        if body and body.token:
            key = "guardian-pub:" + client_ip(request)
            public_gate(key)
            try:
                student, changed = guardian.revoke_by_token(body.token)
            except ApiError:
                accounts.record_failure(key)
                raise
            who = "guardian"
        else:
            student, changed, who = student_of(authorization), None, "student"
            changed = guardian.revoke_by_student(student)
        if changed:
            notes.guardian_decision(student, "revoked", datetime_ref())
        return {"revoked": True, "changed": bool(changed), "by": who}

    @r.patch("/v1/me")
    def update_me(body: MeUpdate, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        sent = body.model_fields_set
        try:
            accounts.update_profile(s, **{k: getattr(body, k) for k in sent})
        except AuthError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return accounts.me(s)

    # ------------------------------------------------------------ optional consents (marketing.py)
    @r.get("/v1/me/consents")
    def get_consents(authorization: str | None = Header(default=None)) -> dict:
        return consents.state(student_of(authorization))

    @r.put("/v1/me/consents")
    def put_consents(body: ConsentBody, authorization: str | None = Header(default=None)) -> dict:
        """Grant or withdraw marketing email. Off by default; withdrawing always works."""
        s = student_of(authorization)
        try:
            return consents.set(s, marketing_mod.MARKETING, body.marketing_email)
        except marketing_mod.ConsentRefused as exc:
            raise ApiError(409, "consent_not_applicable", str(exc)) from exc

    @r.post("/v1/consents/unsubscribe")
    def unsubscribe(body: UnsubscribeBody, request: Request) -> dict:
        """One-click withdrawal for the link in any marketing email; needs no sign-in."""
        key = "unsub-ip:" + client_ip(request)
        if accounts.blocked(key, LOGIN_FAILS_PER_IP):
            raise too_many()
        if not consents.unsubscribe(body.token):
            accounts.record_failure(key)
            raise ApiError(410, "consent_link_invalid", "this unsubscribe link is not valid")
        return {"marketing_email": False}

    @r.get("/v1/me/export")
    def export_me(authorization: str | None = Header(default=None)) -> Response:
        """Everything stored about the signed-in student (secrets such as the password hash
        are never included), as a downloadable JSON file."""
        s = student_of(authorization)
        body = json.dumps(erasure.export_student(store, profiles, s, secret), ensure_ascii=False, indent=2)
        return Response(content=body, media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="prepzy-export.json"',
                                 "Cache-Control": "no-store"})

    @r.post("/v1/me/erase")
    def erase_me(body: EraseAccount, authorization: str | None = Header(default=None)) -> dict:
        """Permanently erase the account and every record keyed on it. Needs the password
        again (a stolen token alone cannot destroy an account) and an explicit confirmation."""
        s = student_of(authorization)
        if accounts.blocked("erase:" + s, LOGIN_FAILS_PER_EMAIL):
            raise too_many()
        if body.confirm != "ERASE MY DATA":
            raise HTTPException(status_code=422, detail='type "ERASE MY DATA" to confirm')
        if not accounts.check_password(s, body.password):
            accounts.record_failure("erase:" + s)
            raise HTTPException(status_code=403, detail="password is wrong")
        return erasure.erase_student(store, profiles, s, secret)

    # ------------------------------------------------------------ practice
    def drill_available(student: str, mid: str) -> bool:
        try:
            return learning._choose(student, mid) is not None      # chooses, serves nothing, logs nothing
        except Exception:                                           # noqa: BLE001  (a hint for the UI, never an error)
            return False

    @r.post("/v1/practice/sessions")
    def start(body: StartSession, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cart(body.cartridge)
        exam_open(body.cartridge)
        if body.mode == "section":
            try:
                billing.consume(s, "section")
            except BillingError as exc:
                raise HTTPException(status_code=402, detail=str(exc)) from exc
        try:
            return practice.start(s, body.cartridge, body.mode, body.length, body.skill,
                                  item_id=body.item_id, misconception=body.misconception)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc).strip("'")) from exc

    @r.get("/v1/practice/sessions/{sid}/next")
    def next_item(sid: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        try:
            item = practice.next(s, sid)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown session") from exc
        return {"done": item is None, "item": item, "mode": practice._session(s, sid)["mode"]}

    def baseline_event(s: str, sid: str) -> None:
        """`baseline_done` (funnel_events.EVENTS): written where the one baseline completes, either at its last answer or when the
        student stops early and reads what was found (the summary marks it finished). Once per student; the funnel never breaks
        the answer, and consent rules are the funnel's own (adults only)."""
        try:
            row = practice._session(s, sid)
            if row["mode"] != "diagnostic":
                return
            n = store.one("SELECT COUNT(*) n FROM attempts WHERE session=?", (sid,))["n"]
            if n >= 1 and (bool(row["finished"]) or n >= row["length"]):
                funnel.safe(s, "baseline_done", {"questions": min(int(n), 12)}, exam=row["cartridge"])
        except Exception:        # noqa: BLE001 - the funnel never breaks the answer
            import logging
            logging.getLogger("prepzy.funnel").exception("baseline_done dropped")

    @r.post("/v1/practice/sessions/{sid}/answer")
    def answer(sid: str, body: Answer, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        try:      # B6: the same answer again (double click, retried request) replays the first result for free
            prior = practice.replay(s, sid, body.item_id, body.response)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown session or question") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if prior is not None:
            prior["cartridge"] = practice._session(s, sid)["cartridge"]
            return prior
        # Round 5 A5: the diagnostic (one per exam section, at most DIAGNOSTIC_LENGTH answers) never spends the daily
        # free practice allowance, so nobody meets a limit before their first full loop
        diagnostic = practice._session(s, sid)["mode"] == "diagnostic"
        try:
            if not diagnostic:
                billing.consume(s, "practice")
        except BillingError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        try:
            out = practice.answer(s, sid, body.item_id, body.response, body.seconds,
                                  observer(s))
            row = store.one("SELECT cartridge, skill FROM attempts WHERE session=? ORDER BY id "
                            "DESC LIMIT 1", (sid,))
            after_answers(s, row["cartridge"], {row["skill"]})
            out["cartridge"] = row["cartridge"]      # the app needs it to ask about / report this item
            if diagnostic:
                baseline_event(s, sid)
            # every practice answer is evidence for the learning engine
            q = practice._question(cartridges[row["cartridge"]], body.item_id)
            # one logical attempt: the attempts row id is the idempotency key shared with reconciliation
            # Session 4.4: a hint or the solution taken from the assistant for this item makes the answer "hinted"
            # (not independent): it never corroborates a pattern or counts towards mastery. The server decides.
            hinted = learning.hinted(s, body.item_id)
            res = learning.observe(s, row["cartridge"], q, correct=out["correct"],
                                   response=out.get("response"),
                                   misconception=out.get("misconception"), source="practice",
                                   independent=not hinted, idem=f"attempt:{out['attempt_id']}")
            out["hinted"] = hinted
            analytics.answer(s, "practice", out["correct"], out.get("misconception"))
            if res["mistake"]:
                m = res["mistake"]
                out["learning"] = {"mistake_id": m["id"], "evidence": m["evidence"],
                                   "state": m["state"], "name": m["name"],
                                   "next_step": m["next_step"],
                                   # v0.19: whether the fix loop has a fresh question to serve right now (twins
                                   # exist for templated skills only); the app offers "Fix this mistake now"
                                   # only then, instead of a button that leads to "no fresh question yet"
                                   "drill_available": drill_available(s, m["id"])}
            return out
        except KeyError as exc:
            if not diagnostic:
                billing.refund(s, "practice")              # a refused answer gives the unit back
            raise HTTPException(status_code=404, detail="unknown session or question") from exc
        except ValueError as exc:
            if not diagnostic:
                billing.refund(s, "practice")
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @r.get("/v1/practice/sessions/active")
    def active_sessions(authorization: str | None = Header(default=None)) -> dict:
        """C1: unfinished practice sets to resume after a refresh or on another device."""
        return {"sessions": practice.active(student_of(authorization))}

    @r.get("/v1/practice/sessions/{sid}/summary")
    def summary(sid: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        try:
            out = practice.summary(s, sid)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown session") from exc
        baseline_event(s, sid)
        return out

    # ------------------------------------------------------------ dashboard and notebook
    def streak(s: str) -> int:
        days = {row["d"] for row in store.all(
            "SELECT DISTINCT date(at) AS d FROM attempts WHERE student=?", (s,))}
        n, d = 0, date.today()
        if d.isoformat() not in days:
            d -= timedelta(days=1)           # today not practised yet: streak still alive
        while d.isoformat() in days:
            n, d = n + 1, d - timedelta(days=1)
        return n

    @r.get("/v1/dashboard")
    def dashboard(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        c = cart(cartridge)
        p = profile_of(s)
        try:
            funnel.sync(s)       # derived from the ledger (funnel_events.py); never breaks the dashboard
        except Exception:        # noqa: BLE001
            pass
        week = store.one("SELECT COUNT(*) n, COALESCE(SUM(correct),0) k FROM attempts WHERE "
                         "student=? AND cartridge=? AND at>=datetime('now','-7 days')",
                         (s, cartridge))
        open_mistakes = store.one("SELECT COUNT(*) n FROM attempts WHERE student=? AND "
                                  "cartridge=? AND correct=0", (s, cartridge))["n"]
        out = {"me": accounts.me(s), "entitlement": billing.entitlement(s),
               "open_mistakes": open_mistakes,
               "streak_days": streak(s),
               "this_week": {"answered": week["n"], "correct": week["k"]}}
        if p is not None:
            out["readiness"] = readiness(c, p)
            out["worth_most_points"] = [
                {"skill": i.skill, "name": i.name, "mastery": i.mastery,
                 "questions_at_stake": i.questions_at_stake} for i in at_stake(c, p)[:4]]
        return out

    # ------------------------------------------------------------ learner intelligence (v0.15)
    @r.get("/v1/skill-graph")
    def skill_graph() -> dict:
        """Every exam's skills mapped onto shared concepts, with prerequisite edges."""
        return intelligence.graph(cartridges)

    @r.get("/v1/intelligence/concepts")
    def my_concepts(authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        return {"concepts": sorted(concept_model.concepts(s).values(), key=lambda c: c["mastery"]),
                "note": "Mastery per concept across every exam you practise, with its 95% interval."}

    @r.get("/v1/goals")
    def get_goal(exam: str | None = None, authorization: str | None = Header(default=None)) -> dict:
        """`goal` is the active goal (kept for older clients); `current` is the goal for `exam` (default: the exam on
        the profile) and is null when the student has not planned for that exam yet; `by_exam` holds every goal."""
        s = student_of(authorization)
        ex = intelligence.goal_exam(exam) or planner.exam_of(s)
        return {"goal": goals.get(s), "exam": ex, "current": goals.get(s, ex) if ex else None,
                "by_exam": goals.all(s),
                "exams": {k: {"name": v["name"], "scale": v["scale"]}
                                                for k, v in intelligence.EXAMS.items()}}

    @r.put("/v1/goals")
    def put_goal(body: GoalBody, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        exam_open(body.exam)
        try:
            out = {"goal": goals.set(s, body.exam, body.target, body.test_date, body.hours_per_week)}
        except intelligence.GoalError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        analytics.safe(s, "plan_set", {"hours": analytics_mod.hours_bucket(body.hours_per_week)})
        return out

    @r.get("/v1/study-plan")
    def study_plan(exam: str | None = None, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        return planner.plan(s, exam=exam)

    @r.get("/v1/coach/plan")
    def coach_plan(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        """The study plan for one exam, explained: focus skills chosen from mastery, open mistakes and mock misses,
        each with the reasons and the path (understand, fix, practise, check). See coach.py."""
        s = student_of(authorization)
        cart(cartridge)
        return coach.plan(s, cartridge)

    @r.get("/v1/coach/library")
    def coach_library(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        """Every mistake pattern on one exam, where it was found, how it was worked on, and the analytics."""
        s = student_of(authorization)
        cart(cartridge)
        try:
            learning.reconcile(s, limit=50)
        except Exception:                        # noqa: BLE001 - the library must still load
            logging.getLogger("prepzy.learning").exception("learning reconcile failed")
        return coach.library(s, cartridge)

    @r.get("/v1/progress")
    def my_progress(exam: str | None = None, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cids = None
        if exam is not None:
            spec = intelligence.EXAMS.get(exam)
            if spec is None:
                raise HTTPException(status_code=404, detail="unknown exam")
            cids = [c for c in spec["sections"] + spec.get("extra", []) if c in cartridges]
        return progress.report(s, cids)

    @r.get("/v1/notebook", include_in_schema=False)
    def notebook_removed() -> JSONResponse:
        """Removed in v0.13. Its `progress_stage` was a weaker parallel mastery rule (no
        transfer step) and could disagree with the learning engine. Use /v1/learning/mistakes."""
        return JSONResponse(status_code=410, content={
            "detail": "GET /v1/notebook was removed; use GET /v1/learning/mistakes?cartridge=...",
            "code": "gone"})

    # ------------------------------------------------------------ mocks and custom tests
    @r.get("/v1/mocks/formats")
    def mock_formats() -> dict:
        return {cid: [{"name": f[0], "questions": f[1], "minutes": f[2] // 60,
                       "navigation": f[3], "adaptive": f[4] or f[3] == "sequential",
                       "answer_changes": f[5], "tools": f[6],
                       "coverage": COVERAGE.get(cid)} for f in spec]
                for cid, spec in FORMATS.items() if cid in cartridges}

    def mock_call(fn, *args, **kw):
        try:
            return fn(*args, **kw)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown exam") from exc
        except MockError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    def extra_ok(extra_time: float) -> None:
        if extra_time != 1.0 and extra_time not in EXTRA_TIME:
            raise HTTPException(status_code=422, detail="extra_time is 1, 1.25, 1.5 or 2")

    def with_extra(s: str, out: dict, extra_time: float) -> dict:
        """UX audit A9: the mock is made as usual, then its clocks are lengthened."""
        return mock_call(mocks.set_extra_time, s, out["id"], extra_time) if extra_time != 1.0 else out

    @r.post("/v1/mocks")
    def new_mock(cartridge: str, extra_time: float = 1.0, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        exam_open(cartridge)
        extra_ok(extra_time)
        try:
            billing.consume(s, "section")
        except BillingError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        return with_extra(s, mock_call(mocks.create_mock, s, cartridge), extra_time)

    @r.post("/v1/custom-tests")
    def new_custom(body: CustomTest, extra_time: float = 1.0, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        extra_ok(extra_time)
        metered = bool(body.minutes is not None and body.minutes > 0) or body.length > 15
        if metered:
            try:
                billing.consume(s, "section")
            except BillingError as exc:
                raise HTTPException(status_code=402, detail=str(exc)) from exc
        try:
            return with_extra(s, mock_call(mocks.create_custom, s, body.cartridge, skills=body.skills,
                                           length=body.length, difficulty=body.difficulty, minutes=body.minutes,
                                           include_mistakes=body.include_mistakes), extra_time)
        except HTTPException:
            if metered:
                billing.refund(s, "section")
            raise

    @r.get("/v1/mocks/full")
    def full_formats(authorization: str | None = Header(default=None)) -> dict:
        student_of(authorization)
        out = {}
        for eid, spec in FULL_EXAMS.items():
            avail = mocks.full_availability(eid)
            out[eid] = {"exam": spec["exam"], "name": spec["name"], "coverage": spec["coverage"],
                        "optional": spec.get("optional", []), "available": avail["available"],
                        "choose_order": bool(spec.get("choose_order")),
                        "missing": avail["missing"],
                        "minutes": sum(x[5] for x in spec["sections"]) // 60,
                        "sections": [{"key": x[3], "name": x[0], "cartridge": x[1], "questions": x[4],
                                      "minutes": x[5] // 60, "navigation": x[6],
                                      "adaptive": x[7] or x[6] == "sequential",
                                      "answer_changes": x[8], "tools": x[9],
                                      "break_after_minutes": x[10] // 60} for x in spec["sections"]]}
        return out

    @r.post("/v1/mocks/full")
    def new_full(exam: str, include_optional: bool = True, order: str | None = None,
                 break_after: str | None = None, form: str | None = None, extra_time: float = 1.0,
                 authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        exam_open(exam)
        extra_ok(extra_time)
        from prepzy_check import catalog
        if not catalog.full_mock_open(exam):
            raise ApiError(403, "coming_soon", "Full-length mocks are not offered. Take a maths section mock now.")
        if exam not in FULL_EXAMS:
            raise HTTPException(status_code=404, detail="unknown exam")
        if not mocks.full_availability(exam)["available"]:
            raise HTTPException(status_code=409, detail="this full-length test is not available yet")
        try:
            billing.consume(s, "section")
        except BillingError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        try:
            return with_extra(s, mock_call(mocks.create_full, s, exam, include_optional=include_optional,
                                           order=[k.strip() for k in order.split(",")] if order else None,
                                           break_after=break_after, form=form), extra_time)
        except HTTPException:
            billing.refund(s, "section")
            raise

    @r.get("/v1/mocks/{mid}")
    def mock_view(mid: str, authorization: str | None = Header(default=None)) -> dict:
        return mock_call(mocks.view, student_of(authorization), mid)

    @r.post("/v1/mocks/{mid}/answer")
    def mock_answer(mid: str, body: MockAnswer,
                    authorization: str | None = Header(default=None)) -> dict:
        return mock_call(mocks.answer, student_of(authorization), mid, body.item_id,
                         body.response, body.seconds, body.flag)

    @r.post("/v1/mocks/{mid}/submit-section")
    def mock_submit(mid: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        out = mock_call(mocks.submit_section, s, mid, observer=observer(s))
        if out["finished"]:
            finished_mock(s, mid)
        return out

    def finished_mock(s: str, mid: str) -> None:
        res = mocks.results(s, mid)
        notes.mock_ready(s, mid, res["score"])
        touched: dict[str, set[str]] = {}
        for e in res["review"]:
            cid = e.get("cartridge") or res["cartridge"]
            touched.setdefault(cid, set()).add(e["skill"])
            if e.get("your_answer") in (None, "", []) or e.get("withdrawn"):
                continue                       # a withdrawn item is never evidence about the student
            # the stored attempt (voided items have none) is the logical attempt and its key
            att = store.one("SELECT id FROM attempts WHERE student=? AND session=? AND item_id=? "
                            "ORDER BY id DESC LIMIT 1", (s, mid, e["id"]))
            if att is None:
                continue
            learning.observe(s, cid, mocks._q(cartridges[cid], e["id"]),
                             correct=e["correct"], response=str(e["your_answer"]),
                             misconception=e.get("misconception"), source="mock",
                             idem=f"attempt:{att['id']}")
        for cid, skills in touched.items():
            after_answers(s, cid, skills)

    @r.post("/v1/mocks/{mid}/start-next")
    def mock_start_next(mid: str, skip: bool = False,
                        authorization: str | None = Header(default=None)) -> dict:
        """End the between-sections pause: the next section's clock starts now (v0.15: a GET of
        the exam never starts a clock, so reloading the break screen is safe)."""
        s = student_of(authorization)
        out = mock_call(mocks.start_next, s, mid, skip=skip)
        if out.get("finished"):
            finished_mock(s, mid)
        return out

    @r.get("/v1/mocks/{mid}/results")
    def mock_results(mid: str, authorization: str | None = Header(default=None)) -> dict:
        return mock_call(mocks.results, student_of(authorization), mid)

    @r.get("/v1/history")
    def history(authorization: str | None = Header(default=None)) -> list[dict]:
        s = student_of(authorization)
        rows = [dict(row) for row in store.all(
            "SELECT id, cartridge, kind, created, finished FROM mocks WHERE student=? "
            "ORDER BY created DESC LIMIT 50", (s,))]
        # how a finished mock went, so the list says more than "Results" (attempts are stored at submit)
        for row in rows:
            if row["finished"]:
                a = store.one("SELECT COUNT(*) n, SUM(correct) k FROM attempts WHERE student=? AND session=?",
                              (s, row["id"]))
                row["answered"], row["right"] = int(a["n"] or 0), int(a["k"] or 0)
        return rows

    # ------------------------------------------------------------ concepts and mastery
    @r.get("/v1/mastery")
    def mastery(cartridge: str, authorization: str | None = Header(default=None)) -> list[dict]:
        s = student_of(authorization)
        cart(cartridge)
        out = concepts.mastery(s, cartridge)
        # v0.22.1 (E8): the level is a practice estimate; open mistake patterns on the skill are shown beside it so
        # "mastered" here never contradicts Fix my mistakes without saying why
        open_ = {}
        for m in learning.mistakes(s, cartridge):
            if m["state"] not in ("mastered",) and m["evidence"] != "unclassified":
                open_[m["skill"]] = open_.get(m["skill"], 0) + 1
        for row in out:
            row["open_patterns"] = open_.get(row["skill"], 0)
            row["estimate"] = "practice"
        return out

    @r.get("/v1/learning/state")
    def learning_state(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        """One read model of what Prepzy knows per skill, every estimate labelled with its meaning, model and
        evidence (v0.22.1, E8). Nothing here is merged into a single score."""
        s = student_of(authorization)
        c = cart(cartridge)
        practice = {m["skill"]: m for m in concepts.mastery(s, cartridge)}
        prof = profile_of(s)
        patterns: dict[str, list] = {}
        for m in learning.mistakes(s, cartridge):
            patterns.setdefault(m["skill"], []).append(
                {"id": m["id"], "name": m["name"], "misconception": m["misconception"], "evidence": m["evidence"], "state": m["state"],
                 "distinct_items": len(m["distinct_items"]), "next_step": m["next_step"]["action"],
                 "under_review": m.get("under_review", False), "last_seen": m["last_seen"],
                 "mastery_evidence": m.get("mastery_evidence"), "pattern": m.get("pattern"),
                 "objective": m.get("objective")})
        skills = []
        for skill, meta in c.skills.items():
            pm = practice.get(skill, {})
            bkt = prof.skills.get(skill) if prof is not None else None
            skills.append({
                "skill": skill, "name": meta["name"], "area": meta["content_area"],
                "practice_estimate": {"meaning": "how likely you are to answer a typical question on this skill now",
                                      "model": "adaptive ability model (Elo-style 3PL), uncalibrated",
                                      "level": pm.get("level"), "expected_success": pm.get("expected_success"),
                                      "answers": pm.get("answers", 0)},
                "checked_work_estimate": None if bkt is None else {
                    "meaning": "evidence from answers and checked working (Bayesian Knowledge Tracing)",
                    "model": "BKT with default, uncalibrated parameters: provisional",
                    "mastery": round(bkt.mastery, 3), "observations": bkt.observations},
                "mistake_patterns": patterns.get(skill, [])})
        return {"cartridge": cartridge, "rules_version": learning_rules_version, "skills": skills,
                "note": ("Practice estimates and mistake patterns measure different things: a skill can be "
                         "'mastered' in practice while one specific mistake on it is still being fixed. A pattern "
                         "counts as fixed only after fresh questions on your own, a delayed review and a different "
                         "kind of question.")}

    @r.get("/v1/concepts/{skill}")
    def concept(skill: str, cartridge: str,
                authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cart(cartridge)
        try:
            return concepts.card(s, cartridge, skill)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown skill") from exc

    # ------------------------------------------------------------ notifications
    @r.get("/v1/notifications")
    def inbox(cartridge: str | None = None,
              authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        me_ = accounts.me(s)
        today = store.one("SELECT 1 FROM attempts WHERE student=? AND date(at)=date('now')",
                          (s,)) is not None
        due = ([m["name"] for m in concepts.mastery(s, cartridge) if m["level"] == "review due"]
               if cartridge in cartridges else [])
        notes.sweep(s, exam_date=me_.get("exam_date"), cartridge=cartridge, streak=streak(s),
                    practised_today=today, review_due=due,
                    pass_until=billing.entitlement(s)["active_until"])
        return notes.inbox(s)

    @r.post("/v1/notifications/read")
    def read(nid: str | None = None, authorization: str | None = Header(default=None)) -> dict:
        return {"marked": notes.mark_read(student_of(authorization), nid)}

    @r.get("/v1/notifications/preferences")
    def get_prefs(authorization: str | None = Header(default=None)) -> dict:
        return notes.prefs(student_of(authorization))

    @r.put("/v1/notifications/preferences")
    def put_prefs(body: Prefs, authorization: str | None = Header(default=None)) -> dict:
        try:
            return notes.set_prefs(student_of(authorization), **body.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ------------------------------------------------------------ "reviews due" email (review_reminders.py, B4)
    @r.get("/v1/me/review-reminders")
    def get_review_reminders(authorization: str | None = Header(default=None)) -> dict:
        return review_reminders.pref(student_of(authorization))

    @r.put("/v1/me/review-reminders")
    def put_review_reminders(body: ReviewReminderBody, authorization: str | None = Header(default=None)) -> dict:
        """Switch the daily reviews-due email on or off (default: on for adults, off for possible minors)."""
        return review_reminders.set_pref(student_of(authorization), body.review_reminder_email)

    # ------------------------------------------------------------ in-app ratings (ratings.py, migration 0037)
    def rating_gate(student: str) -> None:
        key = "feedback:" + student
        if accounts.blocked(key, RATING_CALLS, 3600):
            raise too_many("too many rating requests: try again later", 3600)
        accounts.record_failure(key)        # every call counts towards the hourly cap

    def rating_call(fn):
        try:
            return fn()
        except RatingError as exc:
            raise ApiError(exc.status, exc.code, exc.message) from None

    @r.get("/v1/feedback/rating")
    def get_rating_status(authorization: str | None = Header(default=None)) -> dict:
        """Whether to ask today (at most once a day) and whether the quote opt-in may be offered (adults only)."""
        return ratings.status(student_of(authorization))

    @r.post("/v1/feedback/rating")
    def post_rating(body: dict, authorization: str | None = Header(default=None)) -> dict:
        """Store a 1-5 rating with an optional comment, or a skip; once per student per UTC day. No model."""
        student = student_of(authorization)
        rating_gate(student)
        return rating_call(lambda: ratings.submit(student, body))

    @r.get("/v1/feedback/publish-consent")
    def get_publish_consent(authorization: str | None = Header(default=None)) -> dict:
        return ratings.consent_view(student_of(authorization))

    @r.put("/v1/feedback/publish-consent")
    def put_publish_consent(body: dict, authorization: str | None = Header(default=None)) -> dict:
        """The student's own consent to quote their comments (first name and exam); refused for possible minors."""
        student = student_of(authorization)
        rating_gate(student)
        return rating_call(lambda: ratings.set_consent(student, bool((body or {}).get("publish_consent"))))

    # ------------------------------------------------------------ D45: keep handwritten pages 12 months (opt-in, adults)
    @r.get("/v1/me/handwriting-images")
    def get_handwriting_optin(authorization: str | None = Header(default=None)) -> dict:
        """Whether the choice is offered (adults only), the exact text and version, and the student's current answer."""
        from prepzy_check import handwriting_optin
        return handwriting_optin.status(store, student_of(authorization))

    @r.put("/v1/me/handwriting-images")
    def put_handwriting_optin(body: dict, authorization: str | None = Header(default=None)) -> dict:
        """Opt in or withdraw. Refused (403) for possible minors and unknown ages. Withdrawing clears every mark, so
        the next retention run deletes the kept uploads older than the ordinary 30 days. No model."""
        from prepzy_check import handwriting_optin
        student = student_of(authorization)
        rating_gate(student)                         # the same hourly cap as the other consent toggles
        b = body if isinstance(body, dict) else {}
        try:
            return handwriting_optin.set_choice(store, student, b.get("keep") is True, str(b.get("method") or ""))
        except handwriting_optin.OptInError as exc:
            raise ApiError(exc.status, exc.code, exc.message) from None

    _UNSUB_PAGE = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                   "<title>Prepzy review emails</title><body style='font-family:sans-serif;max-width:32rem;"
                   "margin:3rem auto;padding:0 1rem'>{body}</body>")

    @r.get("/v1/reminders/review/unsubscribe")
    def review_unsubscribe_page(token: str = "") -> Response:
        """The stop link in the email. A GET only shows a button (mail scanners follow links); the POST stops."""
        import html as html_mod
        t = html_mod.escape(token[:200], quote=True)
        body = ("<h1>Stop review reminder emails?</h1><form method=post>"
                f"<input type=hidden name=token value='{t}'><button type=submit>Stop these emails</button></form>"
                "<p>You can turn them back on in Settings.</p>")
        return Response(content=_UNSUB_PAGE.format(body=body), media_type="text/html")

    @r.post("/v1/reminders/review/unsubscribe")
    async def review_unsubscribe(request: Request) -> Response:
        """One-click stop for the review reminder email; needs no sign-in. Takes a form post or JSON {token}."""
        key = "unsub-ip:" + client_ip(request)
        if accounts.blocked(key, LOGIN_FAILS_PER_IP):
            raise too_many()
        token = request.query_params.get("token", "")
        try:
            if "json" in (request.headers.get("content-type") or ""):
                token = str((await request.json() or {}).get("token") or token)
            else:
                token = str((await request.form()).get("token") or token)
        except Exception:                                   # a malformed body is just an invalid link
            pass
        if not review_reminders.unsubscribe(token[:200]):
            accounts.record_failure(key)
            raise ApiError(410, "consent_link_invalid", "this link is not valid")
        if "json" in (request.headers.get("content-type") or ""):
            return JSONResponse({"review_reminder_email": False})
        return Response(content=_UNSUB_PAGE.format(body="<h1>Review reminder emails are off.</h1>"
                                                        "<p>You can turn them back on in Settings.</p>"),
                        media_type="text/html")

    # ------------------------------------------------------------ billing
    @r.get("/v1/plans")
    def plans() -> list[dict]:
        from prepzy_check.upgrade import advertised_features
        return [{"id": p.id, "name": p.name, "days": p.days, "price": p.price,
                 "features": advertised_features(p.features, False)} for p in PLANS.values()]

    @r.post("/v1/billing/checkout")
    def checkout(body: Checkout, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        country = accounts.me(s).get("country") or ""
        try:
            out = billing.checkout(s, body.plan, country)
        except BillingError as exc:
            if str(exc).startswith("payments are not configured"):
                # not the student's input: say plainly that nothing was charged (was 422 "check what you entered")
                raise ApiError(503, "payments_unavailable", "payments are not configured on this server") from exc
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        analytics.safe(s, "checkout_started", {"plan": body.plan})
        return out

    @r.post("/v1/billing/razorpay/verify")
    def razorpay_verify(body: RazorpayPaid, authorization: str | None = Header(default=None)
                        ) -> dict:
        s = student_of(authorization)
        try:
            billing.razorpay_verify(body.ref, body.razorpay_order_id, body.razorpay_payment_id,
                                    body.razorpay_signature)
        except BillingError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return billing.entitlement(s)

    @r.post("/v1/billing/webhooks/stripe")
    async def stripe_hook(request: Request, stripe_signature: str = Header(default="")) -> dict:
        try:
            changed = billing.stripe_webhook(await request.body(), stripe_signature)
            return {"fulfilled": changed, "changed": changed}
        except BillingError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @r.post("/v1/billing/webhooks/razorpay")
    async def razorpay_hook(request: Request,
                            x_razorpay_signature: str = Header(default="")) -> dict:
        try:
            changed = billing.razorpay_webhook(await request.body(), x_razorpay_signature)
            return {"fulfilled": changed, "changed": changed}
        except BillingError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @r.get("/v1/billing/entitlement")
    def entitlement(authorization: str | None = Header(default=None)) -> dict:
        return billing.entitlement(student_of(authorization))

    # ------------------------------------------------------------ the learning loop
    def loop_call(fn, *args):
        try:
            return fn(*args)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown mistake or question") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @r.get("/v1/learning/mistakes")
    def loop_mistakes(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cart(cartridge)
        try:
            learning.reconcile(s, limit=50)      # repair evidence an interrupted request left behind (E3)
        except Exception:                        # noqa: BLE001 - the list must still load
            logging.getLogger("prepzy.learning").exception("learning reconcile failed")
        return {"mistakes": learning.mistakes(s, cartridge),
                "next_action": learning.next_action(s, cartridge)}

    @r.get("/v1/learning/mistakes/{mid}")
    def loop_mistake(mid: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        return {**loop_call(learning.mistake, s, mid), "timeline": learning.timeline(s, mid)}

    @r.post("/v1/learning/mistakes/{mid}/next")
    def loop_next(mid: str, authorization: str | None = Header(default=None)) -> dict:
        from prepzy_check.practice import public
        s = student_of(authorization)
        m = loop_call(learning.mistake, s, mid)
        drilled = store.one("SELECT 1 FROM learning_events WHERE mistake_id=? AND kind LIKE 'served:%' LIMIT 1",
                            (mid,)) is not None
        q = loop_call(learning.next_item, s, mid)
        if q is not None and not drilled:
            analytics.safe(s, "fix_drill_started")
        card = concepts.card(s, m["cartridge"], m["skill"]) if m["skill"] in \
            cartridges[m["cartridge"]].skills else None
        return {"mistake": m, "item": public(q) if q else None,
                "show_working": bool(q is not None and m["next_step"]["action"] == "transfer" and learning.needs_working(q)),
                "key_idea": card["key_idea"] if card else None,
                "unavailable": None if q or m["next_step"]["action"] in ("wait", "none") else
                ("You fixed this on fresh questions. Prepzy does not yet have a different kind of question that "
                 "tests this exact mistake, so it is not marked mastered. It stays on your list, and if it comes "
                 "back it reopens." if m["next_step"]["action"] == "transfer" else
                 "No fresh question of the required kind exists for this skill yet. Your record "
                 "stays where it is; nothing is marked mastered without the check.")}

    @r.post("/v1/learning/mistakes/{mid}/hint")
    def loop_hint(mid: str, body: LoopHint, authorization: str | None = Header(default=None)
                  ) -> dict:
        return loop_call(learning.hint, student_of(authorization), mid, body.item_id)

    @r.post("/v1/learning/mistakes/{mid}/answer")
    def loop_answer(mid: str, body: LoopAnswer,
                    authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        before = loop_call(learning.mistake, s, mid)["state"]     # validate first: a 404 never costs a unit
        try:      # its own generous counter: fixing a mistake never eats the free practice allowance
            billing.consume(s, "remediation")
        except BillingError as exc:
            raise HTTPException(status_code=402, detail=str(exc)) from exc
        try:
            out = loop_call(learning.attempt, s, mid, body.item_id, body.response, None, body.working)
        except HTTPException:
            billing.refund(s, "remediation")                   # a refused answer gives the unit back
            raise
        if out.get("duplicate"):
            billing.refund(s, "remediation")                   # a replayed answer is not a new one
            out["replayed"] = True                             # B6: same contract as practice answers
        grade = out.get("grade") or {}
        analytics.answer(s, "fix", bool(out.get("correct")), grade.get("misconception"))
        try:
            funnel.sync(s)       # first_repair_success and transfer_success come from the ledger just written
        except Exception:        # noqa: BLE001 - the funnel never breaks the answer
            pass
        after = (out.get("mistake") or {}).get("state")
        if after != before and after in ("review_due", "provisionally_mastered", "mastered"):
            analytics.safe(s, "fix_drill_completed", {"outcome": after})
        return out

    from prepzy_check.reports import ItemReports
    from prepzy_check.trust_routes import build_trust_router
    item_reports = ItemReports(store, cartridges)
    from prepzy_check.mocks import exam_running
    r.trust_router = build_trust_router(item_reports, student_of, lambda s: exam_running(store, s))   # mounted by api.py
    from prepzy_check.memory import Memory
    from prepzy_check.memory_routes import build_memory_router
    memory = Memory(store, cartridges, secret)
    r.memory = memory
    from prepzy_check.personal import Personal
    personal = Personal(store, cartridges, learning.flag_on)      # backlog section 5: insights, remembered, reset
    r.personal = personal
    r.memory_router = build_memory_router(       # mounted by api.py
        memory, notes, store, student_of, personal=personal, profiles=profiles)
    r.ai_cost = ai_cost
    from prepzy_check.analytics_routes import build_analytics_router
    r.analytics_router = build_analytics_router(analytics, memory, student_of,       # mounted by api.py
                                                cartridges=cartridges)
    r.item_reports = item_reports
    r.learning = learning
    # ---- Round 5 (A5, A6): upgrade decision and prompts, the demo hand-off, the funnel
    from prepzy_check.cms_settings import CmsSettings
    from prepzy_check.commercial_routes import build_commercial_router
    from prepzy_check.upgrade import Upgrade
    cms_settings = CmsSettings(store)
    upgrade = Upgrade(store, billing, funnel, cms_settings, feature_flags)
    r.commercial_router = build_commercial_router(     # mounted by api.py
        store=store, funnel=funnel, upgrade=upgrade, billing=billing, accounts=accounts, student_of=student_of)
    r.funnel = funnel
    r.cms_settings = cms_settings
    r.upgrade = upgrade
    from prepzy_check.journey import Journey
    from prepzy_check.journey_routes import build_journey_router
    journey = Journey(store, cartridges, learning, drill_available)
    r.journey = journey
    r.journey_router = build_journey_router(journey, student_of, cart, planner.plan, profile_of)     # mounted by api.py (Round 5 A)
    r.billing = billing          # tests reach the configured instance
    r.feature_flags = feature_flags
    r.platform = platform        # exams on/off and admin overrides, shared with the CMS and the site
    r.mailer = mailer
    r.review_reminders = review_reminders
    r.guardian = guardian
    r.sso = sso
    return r
