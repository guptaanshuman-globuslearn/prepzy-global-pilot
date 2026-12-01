"""One age / guardian-consent rule for every route that sends student data to an external model.

Before v0.13 the rule was written three times (checker gate in api.py, `tutor_age_allowed` and
`age_allows_external_working` in app_routes.py) and the copies disagreed: the tutor gate let an
under-13 account through once a consent was recorded, the checker gate never did. Now there is
one function and every gate calls it.

Rule (fail closed, conservative because only the BIRTH YEAR is stored, so a student of unknown
exact age may be up to a year younger than `year - birth_year`):
  * birth year unknown                       -> blocked ("age not verified")
  * possibly under 13                        -> blocked, consent or not (COPPA / DPDP verifiable
                                                parental consent is not implemented)
  * possibly under 18 (India's DPDP age)     -> allowed only with `guardian_consent_at` set
  * otherwise                                -> allowed
`guardian_consent_at` is written only by the guardian flow (guardian.py): the student asks, a signed
single-use link goes to the guardian's email, and the guardian confirms on a page that shows the
consent text. That is email-link consent: it shows control of the mailbox, not the guardian's
identity or relationship to the child. Whether it meets India's DPDP Act (under 18) is a question
for counsel (docs/34). It can never unlock an under-13 account.
"""

from __future__ import annotations

from datetime import date

ADULT_AGE = 18          # DPDP Act s.2(f): a child is under 18


def possibly_minor(birth_year: int | None, today_year: int | None = None) -> bool:
    """True when the student MAY be under 18 (only the birth year is known, so assume the younger
    reading). Sign-up, the age route and verified sign-up use this to demand a guardian email.
    v0.16 fix: they used `year - birth_year < 18`, so someone born 2008 (17 or 18) was treated as an
    adult at sign-up but was blocked from AI features by the stricter gate below. The AI gate and the
    guardian page keep their wider `<= 18` band (fail closed, pinned by test_guardian_gates)."""
    return birth_year is not None and (today_year or date.today().year) - int(birth_year) - 1 < ADULT_AGE


UNKNOWN, UNDER_13, NEEDS_CONSENT, ALLOWED = "unknown", "under_13", "needs_consent", "allowed"
# Optional extra condition (PREPZY_REQUIRE_PHONE_VERIFY=1, whatsapp_otp.py): an age-cleared student whose WhatsApp number
# is not verified yet. Every AI gate compares with ALLOWED, so this fails closed everywhere without a second rule.
PHONE_REQUIRED = "needs_phone"

# What the guardian is shown and asked to agree to. The version and a SHA-256 of the exact text are
# stored with every consent, so the evidence says precisely what was agreed. Changing the text means
# adding a new version here (never editing an old one).
CONSENT_TEXT_VERSION = "2026-11-v2"   # v2 (16 Nov 2026): retention wording matches the Privacy Notice
CONSENT_TEXTS: dict[str, str] = {
    "2026-11-v1": (
        "Prepzy is a study app for students preparing for exams such as the SAT, ACT, GRE and GMAT. "
        "A student has created an account and says you are their parent or legal guardian.\n\n"
        "What approving switches on. Practice questions and mock exams work without your approval. "
        "Your approval switches on the optional AI features: reading photographs of the student's "
        "handwritten working, AI-assisted checking of typed working, essay feedback and the "
        "Talk it through tutor. For these, the student's working, photos, essays or messages are sent "
        "to an AI model provider that Prepzy uses, so that it can read or comment on them. Prepzy "
        "decides every right-or-wrong verdict with its own code, not with the AI model.\n\n"
        "What Prepzy keeps. The account (name, email, birth year, exam), the student's answers and "
        "progress, and, for a short time, text read from photos. Original photos are not stored.\n\n"
        "Your rights. You can withdraw approval at any time from the link in the confirmation email; "
        "the AI features then switch off straight away. The student can download or erase all of "
        "their data from Settings.\n\n"
        "By approving you confirm that you are this student's parent or legal guardian, that you are "
        "an adult, and that you have read this."),
}
# v2: v1 said "Original photos are not stored", which contradicted the Privacy Notice once handwriting review
# (transcription V2) keeps the photographed pages for 30 days. v1 stays here because approvals given under it
# store its fingerprint.
CONSENT_TEXTS["2026-11-v2"] = CONSENT_TEXTS["2026-11-v1"].replace(
    "progress, and, for a short time, text read from photos. Original photos are not stored.",
    "progress. Text read from a photo check is deleted within 20 minutes and the photo itself is not stored. "
    "When handwriting review is used, the photographed pages, what was read from them and the versions the "
    "student confirms are kept for 30 days after upload and then deleted together.")
assert CONSENT_TEXTS["2026-11-v2"] != CONSENT_TEXTS["2026-11-v1"]


def consent_text(version: str = CONSENT_TEXT_VERSION) -> str:
    return CONSENT_TEXTS[version]


def external_processing_status(birth_year: int | None, guardian_consent_at: str | None,
                               today_year: int | None = None) -> str:
    if birth_year is None:
        return UNKNOWN
    conservative_age = (today_year or date.today().year) - int(birth_year) - 1
    if conservative_age <= 12:
        return UNDER_13
    if conservative_age <= ADULT_AGE:        # deliberately one year wider than possibly_minor()
        return ALLOWED if guardian_consent_at else NEEDS_CONSENT
    return ALLOWED


def student_status(store, student: str) -> str:
    row = store.one("SELECT birth_year, guardian_consent_at, phone_verified_at FROM accounts WHERE id=?", (student,))
    if row is None:
        return UNKNOWN
    status = external_processing_status(row["birth_year"], row["guardian_consent_at"])
    if status == ALLOWED and phone_verify_required() and not row["phone_verified_at"]:
        return PHONE_REQUIRED
    return status


def phone_verify_required(env=None) -> bool:
    import os
    env = os.environ if env is None else env
    return (env.get("PREPZY_REQUIRE_PHONE_VERIFY") or "").strip().lower() in {"1", "true", "yes", "on"}


TUTOR_AGE_DETAIL = "Talk it through is disabled until adult age is verified or guardian consent is recorded"


def tutor_detail(store, student: str) -> str:
    """The 403 text for the tutor gate: the age/guardian sentence, or the phone one when that is what is missing."""
    st = student_status(store, student)
    return refusal(st, "Talk it through") if st == PHONE_REQUIRED else TUTOR_AGE_DETAIL


def refusal(status: str, purpose: str) -> str:
    return {UNKNOWN: f"{purpose} is disabled until your age is verified.",
            UNDER_13: f"{purpose} is not available for accounts under 13.",
            NEEDS_CONSENT: f"{purpose} is disabled until verified guardian consent is recorded.",
            PHONE_REQUIRED: f"{purpose} needs your WhatsApp number to be verified first. Open Settings to verify it.",
            }[status]


# ---------------------------------------------------------------------- Terms, Privacy and research consent (Session 1)
# The version of each public document a student accepts. A change of wording means a new version here, and every
# signed-in student is asked to accept again (GET /v1/me -> legal.required). Research consent is a separate, optional
# choice (off unless the student turns it on); the research export includes only students who said yes.
LEGAL_VERSIONS = {"terms": "2026-11-10-draft-0.2", "privacy": "2026-11-10-draft-0.2"}
RESEARCH_TEXT_VERSION = "research-2026-11-v1"
RESEARCH_TEXT = ("Help improve Prepzy's teaching: allow your de-identified practice records (no name, email or "
                 "working) to be included in research exports about how students fix mistakes. Optional; you can "
                 "turn it off at any time in Settings, and later exports will leave you out.")


def terms_required() -> bool:
    """Whether sign-up must carry the Terms and Privacy acceptance (on unless PREPZY_REQUIRE_TERMS=0)."""
    import os
    return os.environ.get("PREPZY_REQUIRE_TERMS", "1") != "0"


def record_acceptance(store, student: str, document: str, accepted: bool, method: str,
                      version: str | None = None) -> None:
    if document not in (*LEGAL_VERSIONS, "research"):
        raise ValueError(f"unknown document {document}")
    version = version or (RESEARCH_TEXT_VERSION if document == "research" else LEGAL_VERSIONS[document])
    last = store.one("SELECT version, accepted FROM legal_acceptance WHERE student=? AND document=? "
                     "ORDER BY id DESC LIMIT 1", (student, document))
    if last and last["version"] == version and bool(last["accepted"]) == bool(accepted):
        return                                   # idempotent: the same answer to the same version is one record
    with store.tx() as conn:
        conn.execute("INSERT INTO legal_acceptance(student, document, version, accepted, method) VALUES (?,?,?,?,?)",
                     (student, document, version, int(bool(accepted)), method))


def is_sso_account(store, student: str) -> bool:
    return store.one("SELECT 1 FROM sso_identities WHERE student=?", (student,)) is not None


def acceptance_method(store, student: str, document: str) -> str:
    """How a Terms/Privacy acceptance is recorded: a single sign-on account's first acceptance of a document is its
    sign-up acceptance ("sso_signup", given at the server-enforced step after the provider sign-in); any later one
    is a re-acceptance of a new version."""
    first = store.one("SELECT 1 FROM legal_acceptance WHERE student=? AND document=?", (student, document)) is None
    return "sso_signup" if first and is_sso_account(store, student) else "reaccept_prompt"


def legal_status(store, student: str) -> dict:
    latest = {}
    for r in store.all("SELECT document, version, accepted, at FROM legal_acceptance WHERE student=? ORDER BY id",
                       (student,)):
        latest[r["document"]] = r
    required = [d for d, v in LEGAL_VERSIONS.items()
                if not (d in latest and latest[d]["accepted"] and latest[d]["version"] == v)]
    research = latest.get("research")
    return {"versions": dict(LEGAL_VERSIONS), "required": required,
            "first_time": not any(d in latest for d in LEGAL_VERSIONS),
            "research": bool(research and research["accepted"]),
            "research_text": RESEARCH_TEXT, "research_version": RESEARCH_TEXT_VERSION}


def research_consenters(db) -> set[str]:
    """Students whose latest research choice is yes AND was made when they were certainly an adult (the conservative
    birth-year rule): a yes given as a possible minor never starts counting on a later birthday."""
    born = {r["id"]: r["birth_year"] for r in db.all("SELECT id, birth_year FROM accounts")}
    latest: dict[str, tuple[int, str]] = {}
    for r in db.all("SELECT student, accepted, at FROM legal_acceptance WHERE document='research' ORDER BY id"):
        latest[r["student"]] = (int(r["accepted"]), str(r["at"]))
    out = set()
    for s, (a, at) in latest.items():
        by = born.get(s)
        if a and by is not None and int(at[:4]) - int(by) - 1 >= ADULT_AGE:
            out.add(s)
    return out


TRANSCRIPTION_CONSENT_VERSIONS = {"2026-11-v2"}     # texts that disclose the 30-day keeping of handwriting pages


def guardian_text_version(store, student: str) -> str | None:
    row = store.one("SELECT text_version FROM guardian_consents WHERE student=? ORDER BY confirmed_at DESC LIMIT 1",
                    (student,))
    return row["text_version"] if row else None


def transcription_consent_ok(store, student: str) -> bool:
    """Handwriting review keeps photographed pages for 30 days. A guardian who approved the v1 text (which said
    photos are not stored) has not agreed to that: a possible minor needs approval of a text that says so."""
    acc = store.one("SELECT birth_year FROM accounts WHERE id=?", (student,))
    if acc is None or not possibly_minor(acc["birth_year"]):
        return True
    return guardian_text_version(store, student) in TRANSCRIPTION_CONSENT_VERSIONS


# ---------------------------------------------------------------------- Stale Terms / Privacy gate (Round 4, 2.1.1)
# When a document changes version, a signed-in student must accept again before using the product. The rule is
# enforced on the server, not only by the app's banner: every /v1/ route that takes a student Bearer token answers
# 403 {"code": "legal_reaccept_required", "required": [...]} until the student accepts, except the routes below,
# which a student needs to read and accept the documents, manage their age and guardian consent, sign out, or
# exercise their data rights (export, erase, withdraw marketing consent). Which routes take a student token is read
# from the routes themselves (an `authorization` header parameter), so a new route is gated unless it is listed
# here (tests/test_v24_stale_terms.py pins this).
LEGAL_GATE_ALLOW: frozenset[str] = frozenset({
    "/v1/me", "/v1/me/legal", "/v1/me/age", "/v1/me/export", "/v1/me/erase", "/v1/me/consents",
    "/v1/flags", "/v1/guardian", "/v1/guardian/request", "/v1/guardian/revoke",
})
LEGAL_GATE_ALLOW_PREFIXES: tuple[str, ...] = ("/v1/auth/", "/v1/cms/", "/v1/admin/", "/v1/billing/webhooks/")


def _header_params(dependant) -> set[str]:
    names = {p.name for p in dependant.header_params}
    for sub in dependant.dependencies:
        names |= _header_params(sub)
    return names


def takes_student_token(route) -> bool:
    dep = getattr(route, "dependant", None)
    return dep is not None and "authorization" in _header_params(dep)


def legal_gated(path: str) -> bool:
    """Whether a /v1/ route that takes a student token is behind the re-acceptance gate (by its path template)."""
    return (path.startswith("/v1/") and path not in LEGAL_GATE_ALLOW
            and not path.startswith(LEGAL_GATE_ALLOW_PREFIXES))


def _all_routes(routes) -> list:
    out = []
    for r in routes:
        if hasattr(r, "methods") and hasattr(r, "path"):
            out.append(r)
        elif hasattr(r, "original_router"):
            out.extend(_all_routes(r.original_router.routes))
    return out


def gated_routes(app) -> list:
    return [r for r in _all_routes(app.routes) if takes_student_token(r) and legal_gated(r.path)]


def install_legal_gate(app, store, accounts) -> None:
    """One middleware for every gated route (see LEGAL_GATE_ALLOW). Requests without a valid token pass through so
    the route still answers 401 as before; the gate only speaks for a signed-in student with documents to accept."""
    from starlette.responses import JSONResponse
    from starlette.routing import Match
    cache: list = []

    @app.middleware("http")
    async def legal_reaccept_gate(request, call_next):
        auth = request.headers.get("authorization") or ""
        if not (request.url.path.startswith("/v1/") and auth.startswith("Bearer ")):
            return await call_next(request)
        # PREPZY_REQUIRE_TERMS=0 (old tests only) relaxes the gate for password accounts, never for single sign-on
        # ones: an SSO sign-up has no checkbox, so this step is its only acceptance.
        if not cache:
            cache.append(gated_routes(app))
        if not any(r.matches(request.scope)[0] == Match.FULL for r in cache[0]):
            return await call_next(request)
        try:
            student = accounts.verify(auth[7:])
            accounts.me(student)
        except Exception:                                    # noqa: BLE001 - the route answers 401 itself
            return await call_next(request)
        if not (terms_required() or is_sso_account(store, student)):
            return await call_next(request)
        required = legal_status(store, student)["required"]
        if not required:
            return await call_next(request)
        return JSONResponse({"detail": "Please read and accept the updated Terms and Privacy Notice to continue.",
                             "code": "legal_reaccept_required", "required": required}, status_code=403)
