# 08 · API and web pages

Status: current for v0.19.1. One application serves every page and every route below.

```bash
pip install -r requirements.txt
PYTHONPATH=src uvicorn prepzy_check.api:app --port 8000     # http://localhost:8000
```

FastAPI serves interactive documentation at `/docs` and the schema at `/openapi.json`.

## 1. Pages

| Path | File | For | Notes |
|---|---|---|---|
| `/` | `web/app.html` | students | The student app (installable PWA, no build step): onboarding, Today, practice, mock exams, Check my working, mistakes memory, My plan, progress, Ask Prepzy, writing, plans, Settings. On a split-host deployment the marketing host's `/` answers 301 to `/home` |
| `/check` | | | Redirects (307) to `/#check` |
| `/cms` | `web/cms.html` | staff | The content management system (docs/48). No-index, no-store, strict CSP |
| `/admin` | `web/admin.html` | operator | Metrics, report triage and AI cost. The page is static; its data routes need the header `X-Admin-Token` |
| `/home`, `/exams`, `/exams/<exam>`, `/guides`, `/guides/<slug>`, `/facts`, `/trust`, `/legal/<doc>` | generated into `web/` by `scripts/build_site.py` | the public | The marketing site (docs/50), with `/sitemap.xml`, `/robots.txt`, `/llms.txt`, `/llms-full.txt` |

## 2. How a request is authorised

| Access (as used in the route table) | Meaning |
|---|---|
| public | No session. No student data in or out |
| student session | `Authorization: Bearer <access token>` from `POST /v1/auth/signin` (short-lived, refreshed by `POST /v1/auth/refresh`). A client-supplied student id is never accepted |
| student session + consent gate | As above, and the route can send student content to a model: the student must be an adult or have guardian consent, and the call is metered against the AI budget and spend caps. Without a model the route uses its code-built path |
| staff session | Cookie `prepzy_staff` (with header `X-CMS: 1` on changes) or header `X-Staff-Token`, after password and TOTP (docs/48 section 3). A student session never works here |
| operator token | Header `X-Admin-Token` equal to `PREPZY_ADMIN_TOKEN`; when that variable is unset these routes answer 404 |
| provider signature | Payment webhooks: the provider's HMAC signature is verified; no session |

`GET /metrics` needs `Authorization: Bearer $PREPZY_METRICS_TOKEN` (404 when the variable is unset, 401 without
the token). Every class above is asserted per route by `tests/test_guardian_gates.py`, which fails when a new
route is not classified.

## 3. Errors

Every error body carries a stable machine-readable `code` next to the human `detail`
(`src/prepzy_check/errors.py`), for example `{"detail": "...", "code": "quota_exceeded", "reset_at": "..."}`.
The app maps each code to a message; `tests/test_error_codes.py` fails when a raise site has no code or a
code has no message. Common statuses: 401 no or expired session; 402 free limit reached or paid feature;
403 consent or age; 409 state conflict (for example `exam_running`); 413 too many or too large photos (at most
4, 8 MB each); 422 invalid input; 429 rate limited (`retry_after`); 501 no photo reader configured; 503
`ai_paused`, `model_unavailable`, `payments_unavailable`, `demo_unavailable`.

## 4. Checking working

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/v1/check` | JSON `{cartridge, question_id?, question_text?, working, seconds_spent?}` (working up to 12,000 characters) | `CheckResult` |
| POST | `/v1/check/photo/preview` | multipart: `cartridge`, `question_id?`, `question_text?`, `photos` (1 to 4), `question_photo?` | The lines as read, for the student to review and correct; a short-lived, single-use `preview_id`. One check unit is used here |
| GET | `/v1/check/photo/preview/{preview_id}` | | The stored reading (readable for 15 minutes) |
| POST | `/v1/check/photo/confirm` | JSON `{preview_id, working}` | `CheckResult` for the confirmed text, decided by code; no second unit |
| POST | `/v1/check/photo` | multipart as for preview | `CheckResult` in one step |
| GET | `/v1/cartridges`, `/v1/cartridges/{id}/questions?q=&limit=` | | Banks and questions (text and choices only, **never answers**) |

All check routes need a student session and use one unit of the plan's daily allowance. A bank question that
has been pulled is refused. When AI is paused the typed check still runs on proofs and the key, and the photo
routes answer `503 ai_paused` with the unit returned (docs/49 section 3).

## `CheckResult` (abridged)

```json
{
  "check_id": "3f9c1a2b7d4e",
  "verdict": "incorrect",
  "headline": "Your answer is incorrect. Line 2 is wrong.",
  "question": {"cartridge": "sat_math", "question_id": "sat-alg-001", "matched_by": "id",
               "exam": "SAT", "content_area": "Algebra",
               "skill": "linear_equations_one_variable", "answer_format": "multiple_choice",
               "question": "...", "choices": {"A": "3", "B": "5", "C": "25/3", "D": "15"}},
  "lines": [{"index": 0, "text": "3x + 5 = 20", "read_confidence": 1.0, "status": "ok"},
            {"index": 1, "text": "3x = 25", "read_confidence": 1.0, "status": "wrong"}],
  "student_answer": "C",
  "answer_status": "incorrect",
  "first_wrong_step": {"index": 1, "line_number": 2, "text": "3x = 25", "basis": "proof",
                       "error_type": "slip", "engine_error_type": "sign",
                       "reason": "...", "evidence": "x = 5 makes the line before true, but not this line.",
                       "hint": "..."},
  "explanation": {"what_went_wrong": "...", "corrected_step": "3x = 20 - 5 = 15",
                  "correct_answer": "B (5)", "full_solution": ["..."], "faster_method": "..."},
  "lines_to_confirm": [],
  "notes": [],
  "doubt_solver": {"url": null, "payload": {"contract": "prepzy.doubt_solver.handoff/1", "...": "..."}},
  "decision_trace": ["question: sat-alg-001 by id", "...", "decision: line 2 proven wrong"],
  "engine": {"verdict": "error_found", "status": "verified", "confidence": 0.97, "versions": {}},
  "mistakes": ["... every proven error, the first of which is first_wrong_step"],
  "possible_mistakes": [], "remediation": [],
  "coaching": [], "misconception": null, "profile": null, "attempt_id": 4812, "ai_paused": null
}
```

The full schema is `src/prepzy_check/result.py`. The meaning of `verdict`, `basis` and line
`status` is in [01](01_PRODUCT_FLOW.md). `attempt_id` is set when the check maps to a bank question (the
attempt then appears in the notebook and can open "Talk it through"). `ai_paused` is `budget_daily`,
`budget_monthly` or `paused` when a model call was refused and the result comes from the code-only path
(docs/49 section 3).

## 5. Route table

Generated from the running application (215 routes at v0.19.0), not maintained by hand: the paths and methods
are read from `create_app().routes`, the access class from `CLASSIFICATION` in `tests/test_guardian_gates.py`
(CMS routes are staff-session by prefix). To list the API routes of your build:

```bash
PYTHONPATH=src PREPZY_DB=:memory: python -c "
import logging; logging.disable(logging.CRITICAL)
from prepzy_check.api import create_app
for p, ops in sorted(create_app().openapi()['paths'].items()):
    print(' '.join(m.upper() for m in sorted(ops)), p)"
```

(`openapi()` leaves out the pages and static files; `/openapi.json` on a running instance gives the same list
with request and response schemas.) "Module" is the file under `src/prepzy_check/` that defines the route.
Routes added after v0.19.0 appear in that output before they appear here.

### Pages, probes and static files

| Method | Path | Access | Module |
|---|---|---|---|
| GET | `/` | public | `api` |
| GET | `/.well-known/apple-app-site-association` | public | `web_routes` |
| GET | `/.well-known/assetlinks.json` | public | `web_routes` |
| GET | `/admin` | public | `web_routes` |
| GET | `/assets/og/{name}` | public | `site_routes` |
| GET | `/assets/{name}` | public | `site_routes` |
| GET | `/check` | public | `api` |
| GET | `/cms` | public | `web_routes` |
| GET | `/docs` | public (framework) | `fastapi.applications` |
| GET | `/docs/oauth2-redirect` | public (framework) | `fastapi.applications` |
| GET | `/evidence/{name}` | public | `site_routes` |
| GET | `/exams` | public | `site_routes` |
| GET | `/exams/` | public | `site_routes` |
| GET | `/exams/{slug}` | public | `site_routes` |
| GET | `/exams/{slug}/` | public | `site_routes` |
| GET | `/facts` | public | `site_routes` |
| GET | `/facts/` | public | `site_routes` |
| GET | `/favicon.ico` | public | `web_routes` |
| GET | `/favicon.svg` | public | `site_routes` |
| GET | `/fonts/{name}` | public | `web_routes` |
| GET | `/guides` | public | `site_routes` |
| GET | `/guides/` | public | `site_routes` |
| GET | `/guides/{slug}` | public | `site_routes` |
| GET | `/guides/{slug}/` | public | `site_routes` |
| GET | `/health` | public | `api` |
| GET | `/healthz` | public | `observability` |
| GET | `/home` | public | `site_routes` |
| GET | `/home/` | public | `site_routes` |
| GET | `/icons/{name}` | public | `web_routes` |
| GET | `/legal/{doc}` | public | `site_routes` |
| GET | `/legal/{doc}/` | public | `site_routes` |
| GET | `/llms-full.txt` | public | `site_routes` |
| GET | `/llms.txt` | public | `site_routes` |
| GET | `/manifest.webmanifest` | public | `web_routes` |
| GET | `/metrics` | public | `observability` |
| GET | `/offline.html` | public | `web_routes` |
| GET | `/openapi.json` | public (framework) | `fastapi.applications` |
| GET | `/readyz` | public | `observability` |
| GET | `/redoc` | public (framework) | `fastapi.applications` |
| GET | `/robots.txt` | public | `site_routes` |
| GET | `/sitemap.xml` | public | `site_routes` |
| GET | `/sw.js` | public | `web_routes` |
| GET | `/trust` | public | `site_routes` |
| GET | `/trust/` | public | `site_routes` |

### Checking and question banks

| Method | Path | Access | Module |
|---|---|---|---|
| GET | `/v1/cartridges` | public | `api` |
| GET | `/v1/cartridges/{cartridge_id}/questions` | public | `api` |
| POST | `/v1/check` | student session + consent gate (may call a model) | `api` |
| POST | `/v1/check/photo` | student session + consent gate (may call a model) | `api` |
| POST | `/v1/check/photo/confirm` | student session + consent gate (may call a model) | `api` |
| POST | `/v1/check/photo/preview` | student session + consent gate (may call a model) | `api` |
| GET | `/v1/check/photo/preview/{preview_id}` | student session | `api` |
| POST | `/v1/english/objective-score` | student session | `api` |
| POST | `/v1/english/score` | student session + consent gate (may call a model) | `api` |
| POST | `/v1/english/speaking/validate` | student session | `api` |
| GET | `/v1/global/next-skill` | student session | `api` |
| POST | `/v1/global/observe` | student session | `api` |
| GET | `/v1/misconceptions/{misconception_id}` | public | `api` |
| GET | `/v1/next-question` | student session | `api` |
| GET | `/v1/plan` | student session | `api` |
| DELETE | `/v1/profile` | student session | `api` |
| GET | `/v1/profile` | student session | `api` |
| GET | `/v1/release` | public | `api` |
| GET | `/v1/twin` | public | `api` |

### Accounts, consent and data rights

| Method | Path | Access | Module |
|---|---|---|---|
| POST | `/v1/auth/forgot` | public | `app_routes` |
| POST | `/v1/me/legal` | student session | `app_routes` (accept new Terms/Privacy versions; research consent on/off; `GET /v1/me` returns `legal.required`) |
| GET | `/v1/flags` | student session | `app_routes` (feature flags that apply to this student, `flags.py`) |
| POST | `/v1/auth/logout` | public | `app_routes` |
| POST | `/v1/auth/logout-all` | student session | `app_routes` |
| POST | `/v1/auth/password` | student session | `app_routes` |
| POST | `/v1/auth/refresh` | public | `app_routes` |
| POST | `/v1/auth/reset` | public | `app_routes` |
| POST | `/v1/auth/signin` | public | `app_routes` |
| POST | `/v1/auth/signup` | public | `app_routes` |
| POST | `/v1/auth/sso/exchange` | public | `app_routes` |
| GET | `/v1/auth/sso/providers` | public | `app_routes` |
| GET | `/v1/auth/sso/{provider}/callback` | public | `app_routes` |
| POST | `/v1/auth/sso/{provider}/callback` | public | `app_routes` |
| GET | `/v1/auth/sso/{provider}/start` | public | `app_routes` |
| POST | `/v1/auth/verify-email` | public | `app_routes` |
| POST | `/v1/auth/verify-email/resend` | student session | `app_routes` |
| POST | `/v1/consents/unsubscribe` | student session | `app_routes` |
| GET | `/v1/guardian` | student session | `app_routes` |
| POST | `/v1/guardian/confirm` | public | `app_routes` |
| POST | `/v1/guardian/decline` | public | `app_routes` |
| POST | `/v1/guardian/preview` | public | `app_routes` |
| POST | `/v1/guardian/request` | student session | `app_routes` |
| POST | `/v1/guardian/revoke` | student session | `app_routes` |
| GET | `/v1/me` | student session | `app_routes` |
| PATCH | `/v1/me` | student session | `app_routes` |
| POST | `/v1/me/age` | student session | `app_routes` |
| GET | `/v1/me/consents` | student session | `app_routes` |
| PUT | `/v1/me/consents` | student session | `app_routes` |
| POST | `/v1/me/erase` | student session | `app_routes` |
| GET | `/v1/me/export` | student session | `app_routes` |
| GET | `/v1/memory` | student session | `memory_routes` |
| GET | `/v1/memory/patterns` | student session | `memory_routes` |
| GET | `/v1/memory/weekly` | student session | `memory_routes` |
| PUT | `/v1/memory/weekly/email` | student session | `memory_routes` |
| POST | `/v1/memory/weekly/unsubscribe` | public | `memory_routes` |

### Practice, mocks and writing

| Method | Path | Access | Module |
|---|---|---|---|
| GET | `/v1/concepts/{skill}` | student session | `app_routes` |
| GET | `/v1/practice/sessions/active` | student session | `app_routes` (unfinished sets with progress, for "Continue your set") |
| POST | `/v1/custom-tests` | student session | `app_routes` |
| GET | `/v1/ielts/speaking` | public | `app_routes` |
| POST | `/v1/mocks` | student session | `app_routes` |
| GET | `/v1/mocks/formats` | public | `app_routes` |
| GET | `/v1/mocks/full` | student session | `app_routes` |
| POST | `/v1/mocks/full` | student session | `app_routes` |
| GET | `/v1/mocks/toefl` | student session | `app_routes` |
| POST | `/v1/mocks/toefl` | student session | `app_routes` |
| GET | `/v1/mocks/{mid}` | student session | `app_routes` |
| POST | `/v1/mocks/{mid}/answer` | student session | `app_routes` |
| POST | `/v1/mocks/{mid}/play` | student session | `app_routes` |
| GET | `/v1/mocks/{mid}/results` | student session | `app_routes` |
| POST | `/v1/mocks/{mid}/start-next` | student session | `app_routes` |
| POST | `/v1/mocks/{mid}/submit-section` | student session | `app_routes` |
| POST | `/v1/practice/sessions` | student session | `app_routes` |
| POST | `/v1/practice/sessions/{sid}/answer` | student session | `app_routes` |
| GET | `/v1/practice/sessions/{sid}/next` | student session | `app_routes` |
| GET | `/v1/practice/sessions/{sid}/summary` | student session | `app_routes` |
| GET | `/v1/toefl/audio/{audio_id}` | student session | `app_routes` |
| GET | `/v1/toefl/speaking` | public | `app_routes` |
| GET | `/v1/writing/essays` | student session | `app_routes` |
| POST | `/v1/writing/essays` | student session | `app_routes` |
| GET | `/v1/writing/essays/{eid}` | student session | `app_routes` |
| PUT | `/v1/writing/essays/{eid}` | student session | `app_routes` |
| GET | `/v1/writing/prompts` | public | `app_routes` |

### Learning, memory, plan and progress

| Method | Path | Access | Module |
|---|---|---|---|
| GET | `/v1/dashboard` | student session | `app_routes` |
| GET | `/v1/goals` | student session | `app_routes` |
| PUT | `/v1/goals` | student session | `app_routes` |
| GET | `/v1/history` | student session | `app_routes` |
| GET | `/v1/intelligence/concepts` | student session | `app_routes` |
| GET | `/v1/learning/mistakes` | student session | `app_routes` |
| GET | `/v1/learning/mistakes/{mid}` | student session | `app_routes` |
| POST | `/v1/learning/mistakes/{mid}/answer` | student session | `app_routes` |
| POST | `/v1/learning/mistakes/{mid}/hint` | student session | `app_routes` |
| POST | `/v1/learning/mistakes/{mid}/next` | student session | `app_routes` |
| GET | `/v1/mastery` | student session | `app_routes` |
| GET | `/v1/notebook` | public | `app_routes` |
| GET | `/v1/notifications` | student session | `app_routes` |
| GET | `/v1/notifications/preferences` | student session | `app_routes` |
| PUT | `/v1/notifications/preferences` | student session | `app_routes` |
| POST | `/v1/notifications/read` | student session | `app_routes` |
| GET | `/v1/progress` | student session | `app_routes` |
| GET | `/v1/skill-graph` | public | `app_routes` |
| GET | `/v1/study-plan` | student session | `app_routes` |

### Ask Prepzy and Talk it through

| Method | Path | Access | Module |
|---|---|---|---|
| POST | `/v1/assistant/ask-question` | student session | `memory_routes` |
| POST | `/v1/assistant/chat` | student session | `app_routes` |
| GET | `/v1/assistant/status` | student session | `app_routes` |
| GET | `/v1/assistant/threads/{thread}` | student session | `app_routes` |
| POST | `/v1/assistant/threads/{thread}/interrupt` | student session | `app_routes` |
| POST | `/v1/tutor/start` | student session + consent gate (may call a model) | `app_routes` |
| GET | `/v1/tutor/{thread_id}` | student session + consent gate (may call a model) | `app_routes` |
| POST | `/v1/tutor/{thread_id}/message` | student session + consent gate (may call a model) | `app_routes` |

### Billing

| Method | Path | Access | Module |
|---|---|---|---|
| POST | `/v1/billing/checkout` | student session | `app_routes` |
| GET | `/v1/billing/entitlement` | student session | `app_routes` |
| POST | `/v1/billing/razorpay/verify` | student session | `app_routes` |
| POST | `/v1/billing/webhooks/razorpay` | provider signature | `app_routes` |
| POST | `/v1/billing/webhooks/stripe` | provider signature | `app_routes` |
| GET | `/v1/plans` | public | `app_routes` |

### Reports and analytics events

| Method | Path | Access | Module |
|---|---|---|---|
| POST | `/v1/events` | student session | `analytics_routes` |
| POST | `/v1/items/report` | student session | `trust_routes` |
| GET | `/v1/items/report/reasons` | public | `trust_routes` |

### Operator (`/admin` screen)

| Method | Path | Access | Module |
|---|---|---|---|
| GET | `/v1/admin/ai-cost` | operator token | `ai_cost` |
| GET | `/v1/admin/metrics` | operator token | `analytics_routes` |
| GET | `/v1/admin/north-star` | operator token | `memory_routes` |
| GET | `/v1/admin/reports` | operator token | `trust_routes` |
| GET | `/v1/admin/reports/audit` | operator token | `trust_routes` |
| POST | `/v1/admin/reports/resolve` | operator token | `trust_routes` |

### CMS (`/cms` screen, docs/48)

| Method | Path | Access | Module |
|---|---|---|---|
| GET | `/v1/cms/ai/catalog` | staff session | `cms_ai_routes` |
| GET | `/v1/cms/ai/features` | staff session | `cms_ai_routes` |
| PUT | `/v1/cms/ai/features/{feature}` | staff session | `cms_ai_routes` |
| GET | `/v1/cms/ai/features/{feature}/history` | staff session | `cms_ai_routes` |
| POST | `/v1/cms/ai/generate` | staff session | `cms_ai_routes` |
| GET | `/v1/cms/ai/generation-routes` | staff session | `cms_ai_routes` |
| PUT | `/v1/cms/ai/generation-routes` | staff session | `cms_ai_routes` |
| GET | `/v1/cms/ai/jobs` | staff session | `cms_ai_routes` |
| GET | `/v1/cms/audit` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/auth/password` | staff session | `cms_auth_routes` |
| POST | `/v1/cms/auth/sign-in` | public (starts a staff session) | `cms_auth_routes` |
| POST | `/v1/cms/auth/sign-out` | staff session | `cms_auth_routes` |
| POST | `/v1/cms/auth/totp` | staff session | `cms_auth_routes` |
| GET | `/v1/cms/batches` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/batches` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/batches/presets/human-review-sample` | staff session | `cms_allocation_routes` |
| GET | `/v1/cms/batches/{batch_id}` | staff session | `cms_allocation_routes` |
| GET | `/v1/cms/dashboard` | staff session | `cms_allocation_routes` |
| GET | `/v1/cms/exams` | staff session | `cms_content_routes` |
| GET | `/v1/cms/items` | staff session | `cms_content_routes` |
| GET | `/v1/cms/items/{cartridge}/{item_id}` | staff session | `cms_content_routes` |
| GET | `/v1/cms/items/{cartridge}/{item_id}/history` | staff session | `cms_content_routes` |
| GET | `/v1/cms/items/{cartridge}/{item_id}/preview` | staff session | `cms_content_routes` |
| POST | `/v1/cms/items/{cartridge}/{item_id}/verify` | staff session | `cms_content_routes` |
| GET | `/v1/cms/me` | staff session | `cms_auth_routes` |
| GET | `/v1/cms/reports` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/reports/resolve` | staff session | `cms_allocation_routes` |
| GET | `/v1/cms/revisions` | staff session | `cms_content_routes` |
| POST | `/v1/cms/revisions` | staff session | `cms_content_routes` |
| GET | `/v1/cms/revisions/{rev_id}` | staff session | `cms_content_routes` |
| PUT | `/v1/cms/revisions/{rev_id}` | staff session | `cms_content_routes` |
| POST | `/v1/cms/revisions/{rev_id}/approve` | staff session | `cms_content_routes` |
| POST | `/v1/cms/revisions/{rev_id}/comments` | staff session | `cms_content_routes` |
| POST | `/v1/cms/revisions/{rev_id}/review` | staff session | `cms_content_routes` |
| POST | `/v1/cms/revisions/{rev_id}/submit` | staff session | `cms_content_routes` |
| POST | `/v1/cms/revisions/{rev_id}/withdraw` | staff session | `cms_content_routes` |
| GET | `/v1/cms/serving` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/serving/pull` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/serving/restore` | staff session | `cms_allocation_routes` |
| GET | `/v1/cms/staff` | staff session | `cms_auth_routes` |
| POST | `/v1/cms/staff` | staff session | `cms_auth_routes` |
| PUT | `/v1/cms/staff/{staff_id}` | staff session | `cms_auth_routes` |
| POST | `/v1/cms/staff/{staff_id}/reset` | staff session | `cms_auth_routes` |
| GET | `/v1/cms/team` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/validate` | staff session | `cms_content_routes` |
| GET | `/v1/cms/work` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/work/{task_id}/claim` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/work/{task_id}/reassign` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/work/{task_id}/release` | staff session | `cms_allocation_routes` |
| POST | `/v1/cms/work/{task_id}/skip` | staff session | `cms_allocation_routes` |


## Round 3 additions (17 Nov 2026)
- **Sign-up** (`POST /v1/auth/signup`) needs `accept_terms: true` (422 `terms_required` otherwise; switch off only
  for tests with `PREPZY_REQUIRE_TERMS=0`) and takes an optional `research_consent`. Each acceptance is a row in
  `legal_acceptance` (migration 0022) with the document version.
- **Answering twice:** the same answer to an answered practice item returns the first result with `200` and
  `"replayed": true`, records nothing and costs no allowance; a different answer is `409 already_answered` (also
  refunded). Fix-loop replays carry `replayed: true` as well.
- **Time per answer** is sanitised on the server (`practice.clean_seconds`): negative becomes 0; non-numbers and
  values above 30 minutes are stored as unknown and never enter pace figures.
