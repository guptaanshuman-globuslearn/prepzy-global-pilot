"""Guardian-consent / minors audit: every route is classified, and every route that sends student
data to an external model refuses unknown-age, under-13 and un-consented minors before the model
(or any paid unit) is touched."""

import json

import pytest
from fastapi.testclient import TestClient

from prepzy_check import consent
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import ScriptedLLM, TranscriptReader
from prepzy_check.skill_profile import ProfileStore

PUBLIC = "public"            # no student data in or out
SIGNED = "provider_signed"   # payment provider webhooks: HMAC verified, no student session
ACCOUNT = "account"          # signed-in; stores/returns the student's own data; NO external model
ADMIN = "admin_token"        # operator-only: X-Admin-Token header, 404 when PREPZY_ADMIN_TOKEN is unset
STAFF = "staff_session"     # v0.19 CMS: staff session (cms_auth.py), never a student session; no student data out
MODEL = "model_gated"        # sends student content to an external model: consent gate required

CLASSIFICATION = {
    "/": PUBLIC, "/check": PUBLIC, "/health": PUBLIC, "/v1/release": PUBLIC,
    "/v1/cartridges": PUBLIC, "/v1/cartridges/{cartridge_id}/questions": PUBLIC,
    "/v1/misconceptions/{misconception_id}": PUBLIC, "/v1/plans": PUBLIC,
    "/v1/mocks/formats": PUBLIC, "/v1/toefl/speaking": PUBLIC, "/v1/ielts/speaking": PUBLIC, "/v1/skill-graph": PUBLIC, "/v1/writing/prompts": PUBLIC, "/v1/twin": PUBLIC, "/v1/notebook": PUBLIC,
    "/v1/auth/signup": PUBLIC, "/v1/auth/signin": PUBLIC, "/v1/auth/refresh": PUBLIC,
    "/v1/auth/logout": PUBLIC, "/v1/auth/forgot": PUBLIC, "/v1/auth/reset": PUBLIC,
    "/v1/auth/verify-email": PUBLIC, "/v1/auth/verify-email/resend": ACCOUNT,
    # guardian approval links are opened by the guardian, who has no student session
    # static files for installing the app and the store-wrapper association files (web_routes.py)
    "/manifest.webmanifest": PUBLIC, "/sw.js": PUBLIC, "/offline.html": PUBLIC, "/favicon.ico": PUBLIC,
    "/icons/{name}": PUBLIC, "/fonts/{name}": PUBLIC, "/.well-known/assetlinks.json": PUBLIC,
    "/.well-known/apple-app-site-association": PUBLIC,
    "/v1/auth/sso/providers": PUBLIC, "/v1/auth/sso/{provider}/start": PUBLIC,
    "/v1/auth/sso/{provider}/callback": PUBLIC, "/v1/auth/sso/exchange": PUBLIC,
    "/v1/guardian/preview": PUBLIC, "/v1/guardian/confirm": PUBLIC, "/v1/guardian/decline": PUBLIC,
    "/v1/billing/webhooks/stripe": SIGNED, "/v1/billing/webhooks/razorpay": SIGNED,
    # --- signed in, no external model
    "/v1/auth/logout-all": ACCOUNT, "/v1/guardian": ACCOUNT, "/v1/guardian/request": ACCOUNT,
    "/v1/guardian/revoke": ACCOUNT, "/v1/me/age": ACCOUNT, "/v1/auth/password": ACCOUNT, "/v1/me": ACCOUNT,
    "/v1/me/consents": ACCOUNT, "/v1/consents/unsubscribe": ACCOUNT,
    "/v1/me/erase": ACCOUNT, "/v1/me/export": ACCOUNT, "/v1/billing/checkout": ACCOUNT,
    "/v1/billing/entitlement": ACCOUNT, "/v1/billing/razorpay/verify": ACCOUNT,
    "/v1/check/photo/preview/{preview_id}": ACCOUNT,       # reads the student's own stored OCR text
    "/v1/concepts/{skill}": ACCOUNT, "/v1/custom-tests": ACCOUNT, "/v1/dashboard": ACCOUNT,
    "/v1/english/objective-score": ACCOUNT, "/v1/english/speaking/validate": ACCOUNT,
    "/v1/global/next-skill": ACCOUNT, "/v1/global/observe": ACCOUNT, "/v1/history": ACCOUNT,
    "/v1/learning/mistakes": ACCOUNT, "/v1/learning/state": ACCOUNT, "/v1/learning/mistakes/{mid}/repair": ACCOUNT, "/v1/learning/mistakes/{mid}": ACCOUNT,
    "/v1/guided": ACCOUNT, "/v1/guided/{sid}": ACCOUNT, "/v1/guided/{sid}/step": ACCOUNT,
    "/v1/guided/{sid}/hint": ACCOUNT, "/v1/guided/{sid}/reveal": ACCOUNT,
    "/v1/learning/mistakes/{mid}/answer": ACCOUNT, "/v1/learning/mistakes/{mid}/hint": ACCOUNT,
    "/v1/learning/mistakes/{mid}/next": ACCOUNT, "/v1/mastery": ACCOUNT, "/v1/mocks": ACCOUNT,
    "/v1/mocks/{mid}": ACCOUNT, "/v1/mocks/{mid}/answer": ACCOUNT,
    "/v1/mocks/{mid}/results": ACCOUNT, "/v1/mocks/{mid}/submit-section": ACCOUNT,
    "/v1/mocks/{mid}/play": ACCOUNT,
    "/v1/mocks/{mid}/start-next": ACCOUNT, "/v1/mocks/full": ACCOUNT,
    "/v1/mocks/toefl": ACCOUNT, "/v1/mocks/{mid}/play": ACCOUNT, "/v1/toefl/audio/{audio_id}": ACCOUNT,
    "/v1/intelligence/concepts": ACCOUNT, "/v1/goals": ACCOUNT, "/v1/study-plan": ACCOUNT,
    "/v1/progress": ACCOUNT, "/v1/assistant/status": ACCOUNT, "/v1/assistant/chat": ACCOUNT,
    "/v1/assistant/stuck": ACCOUNT, "/v1/assistant/threads/{thread}": ACCOUNT, "/v1/assistant/threads/{thread}/interrupt": ACCOUNT, "/v1/writing/essays": ACCOUNT, "/v1/writing/essays/{eid}": ACCOUNT,
    "/v1/next-question": ACCOUNT, "/v1/notifications": ACCOUNT,
    "/v1/notifications/preferences": ACCOUNT, "/v1/notifications/read": ACCOUNT,
    "/v1/plan": ACCOUNT, "/v1/practice/sessions": ACCOUNT,
    "/v1/practice/sessions/{sid}/answer": ACCOUNT, "/v1/practice/sessions/{sid}/next": ACCOUNT,
    "/v1/practice/sessions/{sid}/summary": ACCOUNT, "/v1/profile": ACCOUNT,
    "/v1/practice/sessions/active": ACCOUNT, "/v1/me/legal": ACCOUNT, "/v1/flags": ACCOUNT,   # round 3
    "/v1/check/report": ACCOUNT,      # pilot M4: stores the student's own recorded check; no model is called
    # --- external model: consent-gated
    "/v1/check": MODEL, "/v1/check/photo": MODEL, "/v1/check/photo/preview": MODEL,
    "/v1/check/photo/confirm": MODEL, "/v1/english/score": MODEL, "/v1/tutor/start": MODEL,
    "/v1/tutor/{thread_id}/message": MODEL, "/v1/tutor/{thread_id}": MODEL,
}
# --- WhatsApp phone verification (whatsapp_routes.py, docs/WHATSAPP_VERIFICATION.md): signed-in; stores the student's own
# phone pseudonym; the number (not working, photos or essays) goes to the WhatsApp messaging provider, never to an AI model.
CLASSIFICATION.update({p: ACCOUNT for p in ("/v1/auth/phone/send", "/v1/auth/phone/verify", "/v1/auth/phone")})
# --- public marketing site (site_routes.py): static pages, SEO and llms files. No student data
# in or out, no model. Added for the v0.14 web track (intended change: new routes to classify).
CLASSIFICATION.update({p: PUBLIC for p in (
    "/home", "/trust", "/how-we-verify", "/exams/{slug}", "/legal/{doc}", "/assets/{name}", "/site/demo_pack.json", "/favicon.svg",
    "/robots.txt", "/sitemap.xml", "/llms.txt", "/llms-full.txt")})
# --- v0.19 SEO/GEO (site_routes.py, docs/50): exam index, fact sheet, guides, OG images, the cited benchmark
# report, and the trailing-slash 301s. Static public content, no student data, no model (intended change).
CLASSIFICATION.update({p: PUBLIC for p in (
    "/facts", "/exams", "/guides", "/guides/{slug}", "/assets/og/{name}", "/evidence/{name}",
    "/home/", "/trust/", "/how-we-verify/", "/facts/", "/exams/", "/guides/", "/exams/{slug}/", "/guides/{slug}/", "/legal/{doc}/")})
# --- v0.16 operations (observability.py): liveness, readiness and token-gated metrics. They carry no
# student data and call no model (intended change: new routes to classify).
CLASSIFICATION.update({p: PUBLIC for p in ("/healthz", "/readyz", "/metrics", "/canary")})   # /canary: metrics token, no student data
# --- v0.17 learning memory (memory_routes.py). The memory views are computed by code from the student's
# own rows. ask-question follows /v1/assistant/chat: the route decides `use_ai` from consent.py, so a
# minor without consent gets the code-checked text and no model call (tests/test_v17_memory.py).
CLASSIFICATION.update({"/v1/memory": ACCOUNT, "/v1/memory/weekly": ACCOUNT, "/v1/memory/weekly/email": ACCOUNT,
                       "/v1/memory/patterns": ACCOUNT, "/v1/assistant/ask-question": ACCOUNT,
                       "/v1/memory/weekly/unsubscribe": PUBLIC, "/v1/admin/north-star": ADMIN})
# backlog section 5 (personal.py): the student's own read-outs and reset, computed by code
CLASSIFICATION.update({"/v1/memory/insights": ACCOUNT, "/v1/memory/remembered": ACCOUNT, "/v1/memory/reset": ACCOUNT})
# release checklist B4 (review_reminders.py): the student's own on/off switch, and the signed stop link in the email
CLASSIFICATION.update({"/v1/me/review-reminders": ACCOUNT, "/v1/reminders/review/unsubscribe": PUBLIC})
# 1 Dec owner request (ratings.py, migration 0037): the student's own rating, comment and quote consent; no model
CLASSIFICATION.update({"/v1/feedback/rating": ACCOUNT, "/v1/feedback/publish-consent": ACCOUNT})
# D45 (handwriting_optin.py, migration 0039): the student's own choice to keep handwritten pages 12 months; adults only, no model
CLASSIFICATION.update({"/v1/me/handwriting-images": ACCOUNT})
# backlog section 6 (revision_routes.py): signed-in, own data only, no external model
CLASSIFICATION.update({p: ACCOUNT for p in ("/v1/revision/notes", "/v1/revision/notes/{skill}", "/v1/revision/strategy",
                                             "/v1/revision/trap-alerts", "/v1/revision/sheet", "/v1/revision/flashcards")})


# --- v0.17 "Report a problem" (trust_routes.py): student reports (no model), public reasons list, and
# token-gated operator triage (intended change: new routes to classify).
CLASSIFICATION.update({"/v1/items/report": ACCOUNT, "/v1/items/report/reasons": PUBLIC,
                       "/v1/admin/reports": ADMIN, "/v1/admin/reports/resolve": ADMIN,
                       "/v1/admin/reports/audit": ADMIN})
# v0.18 AI cost control: aggregate spend per feature and model, no student identifiers.
CLASSIFICATION.update({"/v1/admin/ai-cost": ADMIN})
# --- v0.18 product analytics (analytics_routes.py): client-side steps from the signed-in app (allow-listed
# enums only, adults only, no model) and token-gated aggregate metrics. /admin is a static page that holds no
# data; everything it shows comes from the ADMIN routes (intended change: new routes to classify).
CLASSIFICATION.update({"/v1/events": ACCOUNT, "/v1/admin/metrics": ADMIN, "/admin": PUBLIC,
                       "/v1/admin/learning-loop": ADMIN})  # v0.22.1 Round 2
# Round 5 Workstream A (journey_routes.py, funnel): read models over the student's own rows; no model.
CLASSIFICATION.update({"/v1/journey/diagnostic": ACCOUNT, "/v1/journey/diagnostic/{sid}": ACCOUNT,
                       "/v1/journey/first-win": ACCOUNT, "/v1/journey/today": ACCOUNT,
                       "/v1/journey/my-learning": ACCOUNT, "/v1/journey/onboarding": ACCOUNT})
# Session 4.4 marketing chat (site_chat_routes.py): public, no account, no student data, facts only; the model (if any)
# sees only the visitor's one question and the site's own facts (tests/test_v24_site_chat.py)
CLASSIFICATION.update({"/v1/site/chat/config": PUBLIC, "/v1/site/chat": PUBLIC, "/v1/site/contact": PUBLIC})
# 1 Dec 2026 "Request a demo" (demo_requests.py): public, no account, no model; rate-limited per network and per email,
# honeypot. The CMS list (/v1/cms/demo-requests*) is STAFF by the rule below (tests/test_demo_requests.py)
CLASSIFICATION.update({"/v1/demo-requests": PUBLIC})
# Round 5 (A5, A6): the funnel, the upgrade decision and prompts (no model), the demo hand-off, the one-time tutor trial
# (a model route: consent gate first, then eligibility; docs/64_TUTOR_TRIAL.md) and the aggregate admin funnel.
CLASSIFICATION.update({"/v1/onboarding/demo-attempt": ACCOUNT, "/v1/upgrade/decision": ACCOUNT,
                       "/v1/upgrade/prompt": ACCOUNT, "/v1/upgrade/prompt/dismiss": ACCOUNT,
                       "/v1/funnel/event": ACCOUNT, "/v1/tutor-trial/status": ACCOUNT, "/v1/tutor-trial": MODEL,
                       "/v1/admin/funnel": ADMIN})
# v0.21 platform switches: which exams are off, needed before sign-in; no student data in or out.
CLASSIFICATION.update({"/v1/platform": PUBLIC})
# v0.22 maths transcription (docs/54): reading a photo/PDF and checking the confirmed lines can call a model;
# reading the stored transcription, its page images and confirming lines are the student's own data only.
CLASSIFICATION.update({"/v1/transcriptions": MODEL, "/v1/transcriptions/{sid}/check": MODEL,
                       "/v1/transcriptions/{sid}": ACCOUNT, "/v1/transcriptions/{sid}/pages/{index}": ACCOUNT,
                       "/v1/transcriptions/{sid}/confirm": ACCOUNT})   # DELETE /v1/transcriptions/{sid}: same path, ACCOUNT
# v0.19: /cms is a static staff page (web/cms.html) that holds no data; everything it shows comes from STAFF routes.
CLASSIFICATION.update({"/cms": PUBLIC})

# v0.19 CMS (docs/48): every /v1/cms/* route except sign-in needs a staff session. Rule enforced below.
CMS_PUBLIC = {"/v1/cms/auth/sign-in",
              # v0.22.1 development sign-in: on/off only; the sign-in itself answers 404 unless PREPZY_CMS_DEV_LOGIN=1
              # outside production (tests/test_v22_cms_dev_login.py)
              "/v1/cms/auth/dev", "/v1/cms/auth/dev-sign-in"}


def _cms_class(path):
    if path.startswith("/v1/cms/"):
        return PUBLIC if path in CMS_PUBLIC or path.startswith("/v1/cms/auth/") and path.endswith(
            ("/sign-in", "/totp")) else STAFF
    return None


def api_routes(app):
    """Every APIRoute, including those mounted through include_router (newer FastAPI wraps them)."""
    out = []

    def walk(routes):
        for r in routes:
            if hasattr(r, "path"):
                out.append(r)
            elif hasattr(r, "original_router"):
                walk(r.original_router.routes)      # nested include_router (the CMS mounts sub-routers)
    walk(app.routes)
    return [r for r in out if hasattr(r, "methods")]


class CountingTutor:
    available = True

    def __init__(self):
        self.calls = 0

    def respond(self, *a, **k):
        self.calls += 1
        raise AssertionError("tutor reached a model for a non-consented account")


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")       # v0.22 routes answer (they 404 when off)
    cal = tmp_path / "cal.json"
    from prepzy_english.models import EnglishTask
    from prepzy_english.rubrics import RUBRICS
    names = [str(n) for n in RUBRICS[EnglishTask.IELTS_WRITING_TASK2]]
    cal.write_text(json.dumps([{
        "task": "ielts_writing_task2", "model_version": "scripted", "calibration_version": "c1",
        "n": 60000, "mae": 0.0, "exact_error": 0.0,
        "criteria": {n: {"n": 60000, "mae": 0.0, "exact_error": 0.0} for n in names}}]))
    monkeypatch.setenv("PREPZY_ENGLISH_CALIBRATION_FILE", str(cal))
    llm = ScriptedLLM(lambda s, p: {"criteria": {n: 6 for n in names}})
    db = Store(":memory:")
    tutor = CountingTutor()
    app = create_app(llm=llm, reader=TranscriptReader(), db=db, serve_web=True,
                     tutor_service=tutor,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-guardian-gates"))
    return TestClient(app, raise_server_exceptions=False), db, llm, tutor


def _account(client, email, **kw):
    r = client.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!", **kw})
    assert r.status_code == 200, r.text
    return r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}


def _calls(client, headers, db, sid):
    with db.tx() as c:
        c.execute("INSERT OR REPLACE INTO tutor_threads(id, student, attempt_id, payload, history) "
                  "VALUES ('tt_gate', ?, 1, '{}', '[]')", (sid,))
    essay = "A sufficiently long response. " * 60
    jpg = ("photos", ("w.jpg", b"not-an-image", "image/jpeg"))
    return {
        # an off-bank question: the model has to read it, so the consent gate applies (a bank question is checked by
        # code alone for these students, see test_bank_questions_are_checked_by_code_alone_for_every_uncleared_student)
        "/v1/check": lambda: client.post("/v1/check", headers=headers, json={
            "cartridge": "sat_math", "working": "3x=15\nx=5",
            "question_text": "A shop sells 3 pens for 15 dollars. How much does one pen cost?"}),
        "/v1/check/photo": lambda: client.post("/v1/check/photo", headers=headers,
            data={"cartridge": "sat_math"}, files=[jpg]),
        "/v1/check/photo/preview": lambda: client.post("/v1/check/photo/preview", headers=headers,
            data={"cartridge": "sat_math"}, files=[jpg]),
        "/v1/check/photo/confirm": lambda: client.post("/v1/check/photo/confirm", headers=headers,
            json={"preview_id": "p" * 30, "working": "x=5"}),
        "/v1/english/score": lambda: client.post("/v1/english/score", headers=headers, json={
            "task": "ielts_writing_task2", "response": essay}),
        "/v1/tutor/start": lambda: client.post("/v1/tutor/start", headers=headers,
            json={"attempt_id": 1}),
        "/v1/tutor/{thread_id}/message": lambda: client.post("/v1/tutor/tt_gate/message",
            headers=headers, json={"message": "help"}),
        "/v1/tutor/{thread_id}": lambda: client.get("/v1/tutor/tt_gate", headers=headers),
        "/v1/tutor-trial": lambda: client.post("/v1/tutor-trial", headers=headers,
            json={"attempt_id": 1, "idempotency_key": "gate-key-0001"}),
        "/v1/transcriptions": lambda: client.post("/v1/transcriptions", headers=headers,
            data={"cartridge": "sat_math"}, files=[("files", ("w.jpg", b"not-an-image", "image/jpeg"))]),
        "/v1/transcriptions/{sid}/check": lambda: client.post("/v1/transcriptions/tx_none/check",
            headers=headers, json={"version": 1}),
    }


def test_every_route_is_classified_so_new_routes_cannot_skip_the_consent_review(world):
    client, *_ = world
    paths = {r.path for r in api_routes(client.app)}
    paths -= {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
    assert len(paths) > 50, "route discovery failed (included routers not flattened?)"
    unclassified = sorted(p for p in paths - set(CLASSIFICATION) if _cms_class(p) is None)
    assert not unclassified, f"classify these routes in CLASSIFICATION (is a model called? is data collected?): {unclassified}"
    assert not sorted(set(CLASSIFICATION) - paths), "classification names routes that no longer exist"
    assert {p for p, c in CLASSIFICATION.items() if c == MODEL} == {
        "/v1/check", "/v1/check/photo", "/v1/check/photo/preview", "/v1/check/photo/confirm",
        "/v1/english/score", "/v1/tutor/start", "/v1/tutor/{thread_id}/message",
        "/v1/tutor/{thread_id}", "/v1/tutor-trial", "/v1/transcriptions", "/v1/transcriptions/{sid}/check"}


def test_every_non_public_route_refuses_requests_without_a_valid_session(world):
    client, *_ = world
    forged = {"Authorization": "Bearer forged.1.2.3.4"}
    for r in api_routes(client.app):
        if CLASSIFICATION.get(r.path) not in (ACCOUNT, MODEL):
            continue
        path = r.path.replace("{thread_id}", "tt_x").replace("{", "x").replace("}", "")
        for method in r.methods - {"HEAD", "OPTIONS"}:
            for headers in ({}, forged):
                resp = client.request(method, path, headers=headers, json={})
                # 401 from the auth check, or 422 when the body fails validation first: never data
                assert resp.status_code in (401, 422), (method, r.path, resp.status_code)


def test_admin_routes_refuse_requests_without_the_admin_token(world, monkeypatch):
    client, *_ = world
    routes = [r for r in api_routes(client.app) if CLASSIFICATION.get(r.path) == ADMIN]
    assert len(routes) == 8     # north-star, 3 report triage, ai-cost, metrics, learning-loop, funnel
    for env_token in (None, "t" * 24):
        if env_token:
            monkeypatch.setenv("PREPZY_ADMIN_TOKEN", env_token)
        else:
            monkeypatch.delenv("PREPZY_ADMIN_TOKEN", raising=False)
        for r in routes:
            for method in r.methods - {"HEAD", "OPTIONS"}:
                for headers in ({}, {"X-Admin-Token": "wrong"}, {"Authorization": "Bearer forged.1.2.3.4"}):
                    resp = client.request(method, r.path, headers=headers,
                                          json={"cartridge": "sat_math", "item_id": "x", "decision": "fixed"},
                                          params={"cartridge": "sat_math", "item_id": "x"})
                    assert resp.status_code == (401 if env_token else 404), (method, r.path, resp.status_code)


NOT_ALLOWED = ["unknown_age", "under_13_with_guardian", "under_13_even_with_consent",
               "minor_16_no_consent"]


@pytest.mark.parametrize("who", NOT_ALLOWED)
def test_model_routes_fail_closed_before_any_model_or_paid_unit(world, who):
    client, db, llm, tutor = world
    kw = {"unknown_age": {}, "under_13_with_guardian": {"birth_year": 2018,
          "guardian_email": "g@example.test"}, "under_13_even_with_consent": {"birth_year": 2018,
          "guardian_email": "g@example.test"}, "minor_16_no_consent": {"birth_year": 2010,
          "guardian_email": "g@example.test"}}[who]
    sid, headers = _account(client, f"{who}@example.test", **kw)
    with db.tx() as c:
        if who == "under_13_even_with_consent":
            c.execute("UPDATE accounts SET guardian_consent_at='2026-01-01T00:00:00Z' WHERE id=?", (sid,))
        c.execute("INSERT INTO subscriptions(student, plan, status, provider, current_period_end) "
                  "VALUES (?, 'pass_month', 'active', 'stripe', '2099-01-01T00:00:00+00:00')", (sid,))
    for route, call in _calls(client, headers, db, sid).items():
        resp = call()
        assert resp.status_code == 403, (route, resp.status_code, resp.text)
    assert llm.calls == [] and tutor.calls == 0
    assert db.one("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=?", (sid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM llm_usage WHERE student=?", (sid,))["n"] == 0


def test_consented_minor_and_adult_pass_the_gate_on_every_model_route(world):
    client, db, llm, tutor = world
    sid_m, hm = _account(client, "m@example.test", birth_year=2010, guardian_email="g@example.test")
    with db.tx() as c:
        c.execute("UPDATE accounts SET guardian_consent_at='2026-01-01T00:00:00Z' WHERE id=?", (sid_m,))
        # round 3: handwriting review needs the guardian's approval of the text that discloses photo keeping (v2)
        c.execute("INSERT INTO guardian_consents(id, student, request_id, guardian_email_hash, guardian_name, "
                  "confirmed_at, ip_hash, text_version, text_sha256) VALUES ('gc_t', ?, 'r', 'h', 'n', "
                  "'2026-01-01T00:00:00Z', 'i', '2026-11-v2', 's')", (sid_m,))
    sid_a, ha = _account(client, "a@example.test", birth_year=1990)
    for sid, h in ((sid_m, hm), (sid_a, ha)):
        for route, call in _calls(client, h, db, sid).items():
            assert call().status_code != 403, (sid, route)       # may fail later (402, 404...) but not on consent
    assert llm.calls                                             # the English model path was reached


def test_shared_rule_matches_each_age_band():
    s = consent.external_processing_status
    y = 2026
    assert s(None, None, y) == consent.UNKNOWN
    assert s(2018, "2026-01-01", y) == consent.UNDER_13          # consent never unlocks under-13
    assert s(2013, None, y) == consent.UNDER_13                  # 12 or 13: treated as under 13
    assert s(2012, None, y) == consent.NEEDS_CONSENT
    assert s(2010, None, y) == consent.NEEDS_CONSENT
    assert s(2010, "2026-01-01", y) == consent.ALLOWED
    assert s(2007, None, y) == consent.NEEDS_CONSENT             # may still be 18 or under
    assert s(2006, None, y) == consent.ALLOWED
    assert s(1990, None, y) == consent.ALLOWED


def test_cms_staff_routes_refuse_requests_without_a_staff_session(world):
    """v0.19: a student session, a forged token or nothing at all never reaches CMS data (docs/48)."""
    client, *_ = world
    sid, h = _student_headers(client)
    routes = [r for r in api_routes(client.app) if _cms_class(r.path) == STAFF]
    assert routes, "CMS routes missing"
    for r in routes:
        path = r.path.replace("{", "x").replace("}", "")
        for method in r.methods - {"HEAD", "OPTIONS"}:
            for headers in ({}, h, {"X-Staff-Token": "forged"}, {"X-Admin-Token": "t" * 24}):
                resp = client.request(method, path, headers=headers, json={})
                assert resp.status_code in (401, 422), (method, r.path, resp.status_code)
                assert resp.status_code != 422 or "staff" not in resp.text


def _student_headers(client):
    r = client.post("/v1/auth/signup", json={"email": "cmsgate@b.co", "password": "longpass1",
                                             "country": "US", "exam": "sat_math"}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


# ---- Task 6 (migration 0026): off-bank learning evidence is student data written only behind the consent gate
@pytest.mark.parametrize("who", NOT_ALLOWED)
def test_off_bank_evidence_is_never_written_for_an_account_the_consent_gate_refuses(world, who):
    client, db, llm, tutor = world
    kw = {"unknown_age": {}, "under_13_with_guardian": {"birth_year": 2018, "guardian_email": "g@example.test"},
          "under_13_even_with_consent": {"birth_year": 2018, "guardian_email": "g@example.test"},
          "minor_16_no_consent": {"birth_year": 2010, "guardian_email": "g@example.test"}}[who]
    sid, headers = _account(client, f"ob-{who}@example.test", **kw)
    r = client.post("/v1/check", headers=headers, json={
        "cartridge": "sat_math", "working": "3*7 + 4 = 25\nAnswer: 25",
        "question_text": "A club sells 3 tickets for 7 dollars each and adds a 4 dollar fee. What is the total cost?"})
    assert r.status_code == 403
    assert db.one("SELECT COUNT(*) n FROM offbank_evidence WHERE student=?", (sid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM mistakes WHERE student=?", (sid,))["n"] == 0


def test_off_bank_evidence_table_is_in_erasure_export_and_retention():
    from prepzy_check import erasure, retention
    assert erasure.COVERAGE["offbank_evidence"] == erasure.DELETE
    assert {"proven_error", "diagnosis"} <= erasure.JSON_COLUMNS
    assert "offbank_evidence" in retention.POLICY and retention.OFFBANK_TEXT_DAYS <= 30


@pytest.mark.parametrize("who", NOT_ALLOWED)
def test_bank_questions_are_checked_by_code_alone_for_every_uncleared_student(world, who):
    """Pilot plan, Phase 2: a student whose consent for outside AI is not in place (a minor waiting for a guardian,
    an under-13, an unknown age) can still check typed working on a BANK question. Proofs and the answer key decide;
    no model is called and nothing is sent outside Prepzy."""
    client, db, llm, tutor = world
    kw = {"unknown_age": {}, "under_13_with_guardian": {"birth_year": 2018, "guardian_email": "g@example.test"},
          "under_13_even_with_consent": {"birth_year": 2018, "guardian_email": "g@example.test"},
          "minor_16_no_consent": {"birth_year": 2010, "guardian_email": "g@example.test"}}[who]
    sid, headers = _account(client, f"bank-{who}@example.test", **kw)
    qid = sorted(client.app.state.cartridges["sat_math"].questions)[0]
    r = client.post("/v1/check", headers=headers, json={"cartridge": "sat_math", "question_id": qid,
                                                       "working": "3x = 15\nx = 5"})
    assert r.status_code == 200, r.text
    assert r.json()["checked_by"] == "code_only"
    assert llm.calls == [] and tutor.calls == 0
    assert db.one("SELECT COUNT(*) n FROM llm_usage WHERE student=?", (sid,))["n"] == 0
    assert client.get("/v1/me", headers=headers).json()["features"]["typed_check_bank"] is True
