# 49. Student journeys and integrations

Status: current for v0.19.1.

This document describes what a student meets in the app from sign-up to the first paid choice, and how Prepzy
Check, the "Talk it through" handoff and the doubt solver are connected. It states what runs inside this
application, what is a separate service, how production reaches each part, and what is not wired.

## 1. First-run journey

A new account lands on `#welcome`, not on Today. Each step has one primary action, a Back link and a way out
("Set up later"); Today shows a "Finish setting up" card until a goal exists.

| Step | Screen | What is saved | Route |
|---|---|---|---|
| Sign up | name, e-mail, password, birth year, country (guardian e-mail when under 18) | account; country sets the currency | `POST /v1/auth/signup` |
| Exam | SAT, ACT, GRE, GMAT, LSAT, IELTS (Academic or General Training), TOEFL iBT | nothing yet | |
| Goal | target score on the exam's own scale, test date, hours a week | goal and account exam | `PUT /v1/goals`, `PATCH /v1/me` |
| Plan | week 1 minutes, today's actions | | `GET /v1/study-plan` |
| Diagnostic | five adaptive questions in the exam's first section | attempts, mistakes | `/v1/practice/sessions*` |
| First mistake | the named misconception and the corrected step | | answer response `why`, `learning` |
| Fix drill | a fresh question for that mistake | learning events | `/v1/learning/mistakes/{id}/next`, `/answer` |
| Free or a pass | prices in INR (India) or USD, provider named | | `GET /v1/plans`, `POST /v1/billing/checkout` |

### Score scales

The app refuses a target the exam cannot report, in words, before the server is asked. The server checks the
range again (`intelligence.Goals.set`).

| Exam | Target | Rule |
|---|---|---|
| SAT | 400 to 1600 | steps of 10 |
| ACT | 1 to 36 | whole numbers (composite) |
| GRE | 260 to 340 | whole numbers |
| GMAT (Focus Edition) | 205 to 805 | ends in 5 |
| LSAT | 120 to 180 | whole numbers |
| IELTS, TOEFL iBT | none | practice is not converted to a band or score, so no target is stored; skills are tracked instead |

The account's `exam` field holds `sat`, `act`, `gre`, `gmat`, `lsat`, `ielts_academic`, `ielts_general` or
`toefl` (older accounts hold a section id such as `sat_math`; the app maps both). The goal's `exam` holds the
family (`ielts` for both IELTS tests).

### Changing the exam later

Settings → Your exam (and the goal form in My plan) call one function, `saveExam`, which writes the goal, the
account exam and the section practised on this device. Today, My plan, Practice, Mock exams and Ask Prepzy
follow it; a target that is not valid on the new exam's scale is dropped and the student is told to set one.
Another device follows the account exam the next time Today loads. The mistakes memory keeps every exam.

### Fix drill availability

Fresh "twin" questions exist only for templated skills (the quantitative sections). The practice answer
carries `learning.drill_available`; the app shows "Fix this mistake now" only when the loop can serve a question,
falls back to "Try a fresh question for this mistake" when a twin id exists, and otherwise relies on the set
summary. The mistake page itself never ends in an empty screen: when nothing can be served it offers "Practise
this skill instead" (and "Continue setup" during first run). Drill questions show their passage or recording.

### Checkout

`POST /v1/billing/checkout` creates a Stripe Checkout Session (every country except India) or a Razorpay order
(India). Without payment keys the route answers `503 payments_unavailable` and the app says that nothing was
charged.

## 2. Ask Prepzy (live chat)

* `POST /v1/assistant/chat` and `POST /v1/assistant/ask-question` answer as server-sent events: `meta`
  (`thread`, `source`, `reply_id`, `ai_reason`, `allowance_left`), `delta` pieces, `done`. The reply is complete
  on the server before the first event; the app types it out progressively and can be stopped at any point.
* Stopping reports `shown_chars` and the `reply_id` to `/v1/assistant/threads/{thread}/interrupt`, so only that
  reply is cut. Stopping while the model is still thinking reports nothing, so the previous answer in the
  thread is never truncated.
* A timed section: the server refuses with `409 exam_running`; the status route carries `exam_running`, and the
  panel says so before the student types.
* Offline, time-outs and server errors keep the question on screen with "Try again". A provider failure is not
  an error for the student: the reply comes from Prepzy's own material and the panel says why.

### AI allowance and the paused state

`GET /v1/assistant/status` returns `budget` (`ai_cost.AICost.budget_status`): `daily_tokens`, `daily_used`,
`daily_remaining`, `monthly_tokens`, `monthly_used`, `monthly_remaining`, `daily_resets_at`,
`monthly_resets_at`, `paused`. It also returns `allowance_left` (AI replies left today) and `ai_reason`.

| `ai_reason` | Meaning | What the panel shows |
|---|---|---|
| none | the model answers | "AI study coach · N AI replies left today" and the allowance left today and this month |
| `not_configured` | no model in this deployment | study guide only |
| `consent` | adult age or guardian approval missing | link to ask a parent or guardian |
| `allowance` | today's AI replies are used | resets at midnight UTC, link to passes |
| `budget` | this student's token budget is used | resets, link to passes |
| `paused` | a global spend cap is reached | "AI is paused. This is the checked answer from Prepzy" |
| `error` | the model call failed | answer from checked material, try again |
| `checked` | an AI reply contradicted the key and was discarded | the checked solution |

The same allowance (today and this month, with the reset times) is shown in Settings in the student app, from
the same `budget` object, so a student can see it without opening the chat panel.

## 3. Check my working when AI is unavailable

Photo and typed checks stay fail-closed: a refused model call is never replaced by a guess.

| Request | Budget or spend cap refuses the model | Result |
|---|---|---|
| `POST /v1/check` (typed), question from the bank | not needed | 200, proofs and the answer key decide; `ai_paused` is null unless a call was refused |
| `POST /v1/check` (typed), question not in the bank | question cannot be read by the model | 200 on the code-only path, `ai_paused` set (`budget_daily`, `budget_monthly` or `paused`); the app explains and suggests choosing the question from the bank |
| `POST /v1/check/photo/preview`, `POST /v1/check/photo` | the photo cannot be read | `503 ai_paused` with `reason`, `resets_at`, `check_refunded: true`; the check unit is returned |
| the same routes, provider outage | | `503 model_unavailable`, unit returned |
| any typed or photo check that names or matches a bank question that has been pulled (withdrawn from serving) | not relevant | refused: the app says the question has been withdrawn; a pulled question is never graded |

The app shows "AI reading is paused" with the reason and reset time and one-tap actions: "Type my working"
(the linked bank question is kept) and "Find the question in the bank".

## 4. Prepzy Check, the handoff and the doubt solver

### What runs where

| Part | Where it runs | Code |
|---|---|---|
| Prepzy Check (question match, proofs, answer key, verdict) | this application | `src/prepzy_check/checker.py`, routes `/v1/check*` in `api.py` |
| Handoff payload, contract `prepzy.doubt_solver.handoff/1` | built in this application | `src/prepzy_check/handoff.py` (checked working), `app_routes.verified_handoff` (wrong practice or mock answer) |
| "Talk it through" tutor | this application, in process | `doubt_solver_app/exam_tutor.py` (`ExamTutor`), routes `/v1/tutor/start`, `/v1/tutor/{thread}/message`, `/v1/tutor/{thread}` |
| Reply guard (a reply must agree with the verified key) | this application, in process | `doubt_solver_app/solution_guard.py` |
| Legacy doubt solver (CBSE/NEET graph, retrieval, `POST /doubt-solver/v3/from-check`) | a separate service; not started by this image | `doubt_solver_app/main.py`, `workflow/`, `agents/` |

### How the pieces connect

1. A check with verdict `incorrect` carries `doubt_solver: {"url": DOUBT_SOLVER_URL or null, "payload": {...}}`.
2. In the student app, "Talk it through" does not post that payload anywhere. It calls `POST /v1/tutor/start`
   with the stored `attempt_id`; the server re-grades the attempt, builds the handoff itself
   (`verified_handoff`), and `ExamTutor.respond` turns it into the tutor's context with
   `handoff_adapter.to_state`. The browser never supplies the key, the solution or the misconception.
3. The tutor's model call goes through the metered provider (budget, spend caps, consent). Over budget or
   paused, the tutor returns its verified fallback text and the paid unit is returned.
4. Gates: a model must be configured (`503 tutor_not_configured`), adult age or guardian consent (`403`), a
   prep pass (`402 paid_feature`), and the exam must be SAT, ACT, GRE or GMAT (`EXAM_CLASSES`). The app shows
   "Talk it through" only for those four; LSAT, IELTS and TOEFL questions offer "Ask Prepzy about this question".

### Packaging and production

* `CONTRACT` and `EXAM_CLASSES` are owned by `prepzy_check.handoff` (inside the installed package).
  `doubt_solver_app/handoff_adapter.py` holds the same values; `tests/test_v19_handoff_integration.py` fails if
  they differ.
* `doubt_solver_app/` is a top-level folder, not part of the wheel (`pyproject.toml` packages `src/` only). The
  image copies it to `/app` and sets `PYTHONPATH=/app/src:/app`, so production imports it directly.
* `app_routes.py` does not import `doubt_solver_app` at import time, so the application starts when the
  repository root is not on the path (an installed package, or a process started from another directory). The
  constants come from the package, and `api._exam_tutor` imports the tutor lazily: it adds the repository root when the folder sits beside `src/`, and where the folder is truly absent the
  application starts and Talk it through answers "not available".
* Production reaches the tutor in process: there is no network hop, no second container and no extra secret.
  The model is the one the CMS routes to the `talk_it_through` feature (docs/48 section 9), or, with no CMS
  row, the one chosen by `PREPZY_LLM` and `PREPZY_LLM_MODEL`.

### Verified

* The checked-working payload and the wrong-answer payload (SAT Math, ACT Math, GRE Quant, GMAT Quant) are both
  accepted by `handoff_adapter.to_state` (`tests/test_v19_handoff_integration.py`).
* The application imports and builds the tutor with only `src/` on `PYTHONPATH`, from another directory.

### Not wired

* `DOUBT_SOLVER_URL` and the external `POST /doubt-solver/v3/from-check`: the check result carries the URL and
  the payload, but neither `web/app.html` nor `web/index.html` posts it. The legacy service is not deployed by
  this repository's image or `docker-compose.yml`, and its vendors (Groq, Pinecone, Typesafe) are not covered by
  the consent and metering that apply to the in-process tutor. docs/07 describes the payload contract; the
  external walkthrough is not a running integration.
* Talk it through for LSAT, IELTS and TOEFL.
* An installed wheel without the repository folder has no tutor (the application still runs). Packaging
  `exam_tutor.py`, `handoff_adapter.py` and `solution_guard.py` inside `prepzy_check` would remove that
  dependency on the checkout layout.
* The chat reply is produced in one model call and then streamed; tokens are not streamed from the provider.

## 5. Tests

| Area | File |
|---|---|
| Chat in a browser: streaming, stop, history, offline, provider failure, paused and budget states, timed section, ask about a question | `tests/e2e/test_e2e_chat.py` |
| First run for SAT, GRE and IELTS General Training, checkout start (Stripe and Razorpay faked), free choice, exam change in Settings | `tests/e2e/test_e2e_onboarding.py` |
| Withdrawn and shortened rendering | `tests/e2e/test_e2e_withdrawn.py` |
| Checks when AI is paused | `tests/test_v19_ai_paused_checks.py` |
| Handoff contract, packaging | `tests/test_v19_handoff_integration.py` |

Run the browser tests with `PYTHONPATH=src python -m pytest -q -p no:cacheprovider -m e2e tests/e2e`. The harness
(`tests/e2e/conftest.py`) starts one server with a fake model (`fake_llm`) and, per test, a fake payment
provider (`payments`); nothing leaves the machine.
