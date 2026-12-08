# 02 · Architecture

Status: current for v0.22.1-dev. Prepzy is a maths exam-prep web product for SAT Math, GRE Quant and GMAT Quant
only. One Python application (FastAPI, Python 3.11 or later) serves the student app, the staff CMS, the operator
page, the public site and the HTTP API. It keeps its data in one SQL database: SQLite for development and tests,
PostgreSQL 16 in production.

Earlier releases also carried non-maths exams (ACT, LSAT, IELTS, TOEFL and the verbal and English sections), a
mobile app, a white-label API, the "Talk it through" tutor, open-ended AI chat (Ask Prepzy and the marketing chat),
the writing workspace, revision notes and WhatsApp phone verification. All of them were removed from the code. Their
database tables stay (migrations are forward-only and never destructive); section 5 marks them.

## 1. The system in one picture

```
browser ── https ──► load balancer (TLS) ──► app container(s): uvicorn prepzy_check.api:app, 1 worker each
                                                │   student app  /            (web/app.html)
                                                │   staff CMS    /cms         (web/cms.html, /v1/cms/*)
                                                │   operator     /admin       (web/admin.html, /v1/admin/*)
                                                │   public site  /home /exams /guides /facts /trust /legal
                                                │   API          /v1/*        (docs/08)
                                                ├─► database (PostgreSQL 16; SQLite in development)
                                                ├─► SMTP (verification, password reset, guardian consent, weekly report)
                                                ├─► model provider (Anthropic or OpenAI; optional, metered, capped)
                                                └─► Stripe / Razorpay (checkout and signed webhooks)
migrate container (same image): python -m prepzy_check.migrate up          release step
scheduler container (same image): python scripts/daily_jobs.py             daily jobs
```

The three containers share one image (`Dockerfile`). The local stack with PostgreSQL and a mail catcher is
`docker-compose.yml`; production deployment is docs/42.

## 2. Code layout

| Path | What it is |
|---|---|
| `src/prepzy_check/api.py` | `create_app()`: builds the checker, the AI routing and cost ledger, and mounts every router. `app` is the production entry point; it calls `config.enforce_production()` first |
| `src/prepzy_check/checker.py`, `answers.py`, `key_check.py`, `offbank*.py`, `ds.py` | Prepzy Check: finds the question, proves steps, compares the answer with the key, decides the verdict (docs/04) |
| `src/engine/` | The maths engine (reads maths, proves steps, explains a proven error). Used as a library; knows nothing about exams |
| `src/prepzy_check/cartridge.py`, `cartridges/` | The 3 question banks as files: `sat_math`, `gre_quant`, `gmat_quant` (docs/03) |
| `catalog.py`, `platform.py` | Which sections are open (`catalog.LIVE`) and the exam families the site and app know (`sat`, `gre`, `gmat`) |
| `src/prepzy_check/app_routes.py`, `accounts.py`, `guardian.py`, `consent.py`, `sso.py`, `verification.py` | Accounts, sessions, age gate and guardian consent, sign-in with Google or Apple |
| `practice.py`, `adaptive.py`, `mocks.py`, `guided.py` | Practice sessions, timed section mocks (full-length mocks are not offered), guided solutions |
| `learning.py`, `memory.py`, `intelligence.py`, `skill_profile.py`, `twins.py`, `impact.py` | The mistake loop, mistakes memory, goals and study plan, skill profiles, twin questions |
| `memory_routes.py`, `personal.py` | The mistakes memory, weekly report and patterns |
| `templates*.py`, `seed_gen_*.py`, `family_gen.py`, `data_insights.py`, `content_v15.py` | Code-verified question generators and content jobs for the maths banks |
| `ai_cost.py`, `ai_routing.py` | Every model call: pinned and priced models, budgets, spend caps, metering, per-feature routing (docs/48 section 9) |
| `billing.py` | Plans, Stripe and Razorpay checkout, webhooks, refunds and disputes |
| `reports.py`, `trust_routes.py` | "Report a problem", automatic and staff pulls (`item_status`), the audit trail |
| `cms_*.py` | The content management system (docs/48) |
| `analytics.py`, `analytics_routes.py` | Privacy-safe product analytics and the operator metrics |
| `site_routes.py`, `site_content.py`, `site_legal.py`, `scripts/build_site.py` | The generated public site (docs/50) |
| `erasure.py`, `retention.py` | Account erasure and export; the retention purge that runs inside every app process |
| `config.py`, `security.py`, `observability.py`, `errors.py` | Environment registry and production start-up check; headers, CSP, proxy handling; logs, probes, metrics; error codes |
| `db.py`, `sqlcompat.py`, `migrate.py`, `migrations/` | One store for both engines; SQL written once in the SQLite dialect and translated for PostgreSQL; versioned migrations from 0001 onwards (section 5 lists them) |
| `web/` | `app.html` (student app), `cms.html`, `admin.html`, generated site pages, self-hosted font |

## 3. Data flow of one check

```
                       CheckRequest(cartridge, question_id | question_text | question_image,
                                    working_text | images)
                                              │
      ┌───────────────────────────────────────▼───────────────────────────────────────┐
      │ checker.Checker.check()                                                       │
      │                                                                               │
      │ 1 find_question ── cartridge.best_match(text) ──► Question (or none)           │
      │                     (question photo → your LLM transcribes → same search)      │
      │                                                                               │
      │ 2 read_working ──── typed: split lines (confidence 1.0)                        │
      │                     photo: your PhotoReader ──► lines + read confidence        │
      │                     prompt delimiters in student text are defused              │
      │                                                                               │
      │ 3 run_engine ────── engine.pipeline.orchestrator.CheckPipeline.run()           │
      │                     input: maths lines + the question's givens                 │
      │                     output: proven/suspected first error, proven lines, trace  │
      │                     (asks the step judge only for lines it cannot prove;       │
      │                      default judge = NoLLM = "uncertain")                      │
      │                                                                               │
      │ 4 key checks ────── answers.find_answer / check_answer  (final answer vs key)  │
      │                     key_check.check_key_values  (lines true at the answer?)    │
      │                     key_check.check_identities  (equivalent-expression Qs)     │
      │                     key_check.check_numeric     (pure arithmetic lines)        │
      │                     key_check.trap_location     (which known trap, where)      │
      │                                                                               │
      │ 5 _decide ───────── one decision table ──► verdict + first_wrong_step          │
      │ 6 _explain ──────── reason, evidence, corrected step, solution, faster method  │
      │                     (`doubt_solver` in the result is always null)              │
      └───────────────────────────────────────┬───────────────────────────────────────┘
                                              ▼
                                      CheckResult (JSON)
```

`Checker.check()` itself stores nothing: it is a function of the request, the cartridges and the plug-ins.
The application around it stores what a signed-in student does: a checked bank question becomes an attempt, a
proven mistake enters the learning loop and the mistakes memory, and photo text is kept only for the review
step (20 minutes, `retention.py`). A bank question that has been pulled from serving is refused by typed and
photo checks before any of this.

## 4. Two layers

| Layer | Path | Owns | Knows about exams? |
|---|---|---|---|
| Product layer | `src/prepzy_check/` | Cartridges, answers, key proofs, the decision, the result, API, everything in section 2 | Only through cartridges |
| Maths engine | `src/engine/` | Reading maths, proving steps, explaining a proven error | No: general school maths |

The engine is reused **as a library** (version `1.0.32-satgre-ref`). The product layer never edits engine
results; it only combines them with the key. The release benchmark covers the engine and the maths cartridges
(`python -m prepzy_check.tools benchmark`).

### Provenance of the engine (from Prepzy Check v1.0.32)

| Kept (in `src/engine/`) | Original path | Changes made here |
|---|---|---|
| `pipeline/orchestrator.py`: the check pipeline and release gate | `backend/app/pipeline/orchestrator.py` | Chemistry, physics, units and examiner-marking branches removed; `run()` takes no marking scheme |
| `pipeline/verifier.py`: line-to-line equivalence, safe parsing, chain audit | same | none |
| `pipeline/goal.py`, `isolation.py`: follows the unknown through the working, in a killable child process | same | none |
| `pipeline/arithmetic.py`, `transitions.py`, `evidence.py`, `explain.py`, `display.py`, `notation.py`, `latex.py`, `mathparse.py`, `quantities.py`, `topics.py`, `calculus*.py`, `disambiguate.py`, `transcription.py` | same | none |
| `pipeline/judge.py`: the optional AI step judge | same | `MarkingAssessor` removed |
| `pipeline/reader.py`, `scan.py`: photo validation, page flattening, the vision reader | same | none |
| `domain/models.py`, `domain/taxonomy.py`: data models, error types, explanations | same | Hindi guide lookup removed (its module is gone) |
| `providers/base.py`: the model interface | same | Vendor clients, retry wrappers, the factory and test doubles removed |
| `prompts/judge_steps.md`, `read_working.md` | same | none |
| `config.py` | `backend/app/config.py` (300 lines) | Replaced by the 3 settings the engine reads |

Imports were renamed from `app.` to `engine.`. Nothing else in the kept files changed.

## 5. Data

| Migration | Tables |
|---|---|
| 0001 baseline | `accounts`, `auth_sessions`, `refresh_tokens`, `auth_throttle`, `password_resets`, `guardian_requests`, `guardian_consents`, `sso_states`, `sso_identities`, `sso_exchanges`, `attempts`, `sessions`, `item_stats`, `ability`, `targeted_mistake_sessions`, `mistake_progress`, `subscriptions`, `payment_events`, `usage`, `checkouts`, `tutor_threads` (removed feature), `llm_usage`, `photo_check_previews`, `request_latency` |
| 0002 feature tables | `mocks`, `essays` (removed feature), `goals`, `learning_events`, `mistakes`, `notifications`, `notification_prefs`, `assistant_messages` (removed feature), `email_verifications` |
| 0003 | `skill_profiles` |
| 0004 | `consent_log` |
| 0005 | `item_reports`, `item_status`, `item_audit` |
| 0006 | `report_prefs` |
| 0007 AI cost | `ai_spend`, `ai_cost_alerts`; new columns on `llm_usage` |
| 0008 | `analytics_events` |
| 0009 CMS | `staff_users`, `staff_sessions`, `staff_login_failures`, `cms_audit`, `content_revisions`, `content_published`, `revision_comments`, `item_reviews`, `cms_meta`, `review_batches`, `review_assignments` |
| 0010 AI configuration | `ai_feature_config`, `ai_feature_history`, `ai_generation_routes`, `ai_generation_jobs` |
| 0011 | `mock_locks` |
| 0012 | `job_runs` |
| 0013 | `ai_holds` |
| 0014 transcription | `tx_submissions`, `tx_assets`, `tx_pages`, `tx_runs`, `tx_candidates`, `tx_versions`, `tx_handoffs` (student data: original pages, readings, versions; 30-day retention, docs/54) |
| 0015 learning ledger | `learning_ledger_meta`; `context_mistake`, `idem` on `learning_events` |
| 0016 | `item_version`, `template_family`, `rule_version` on `learning_events` |
| 0017 | `remediation_episodes`; `episode_id` on `learning_events` |
| 0018 | `check_attempts` |
| 0019 | `concept_mapping_reviews` |
| 0020 | `state`, `lease_until`, `billed`, `steps` on `check_attempts` |
| 0021 | `guided_sessions` |
| 0022 | `legal_acceptance` |
| 0023 | `resolved_model` on `llm_usage`, `resolved_models` on `ai_spend` (the model id the provider returned) |
| 0024 | CMS control tables (settings, two-person change requests; docs/48) |
| 0025 | `site_chat_usage`, `site_contacts` (removed feature: marketing chat counters and the optional contact email; no student column) |
| 0026 | `offbank_evidence` (docs/59) |
| 0027 | `funnel_events`, `funnel_outcomes` (pseudonymous), `demo_attempts`, `upgrade_prompts` (docs/66) |
| 0028 | `onboarding_state` (server-held first-use stage; erasure, export, retention) |
| 0029 | `checker_v2_audit` (reviewed Checker v2 outcomes for the kill switch, no student column; docs/59 section 9) |
| 0030 | `whatsapp_verify` (removed feature: `phone_otps` table, keyed hash and masked number of one-time codes, 2-day retention; three phone columns on `accounts`) |
| 0031 | `check_outcomes` (daily verdict counts per student for the Pilot monitor; erasure, export, 180-day retention) |
| 0032 | `check_verdict_reports` ("this verdict looks wrong" reports from the check result; erasure, export, 90-day retention) |
| 0033 | `content_person_approvals` (a person's CMS override approval of an item whose key code could not prove; staff data) |
| 0034 | `check_outcomes_exam` (the daily verdict counts per exam section, for abstention by exam and input mode; erasure, 180-day retention) |
| 0035 | `mistake_spacing` (where a fixed pattern's 1/3/7/21-day retention ladder restarts, behind the off-by-default `mistake_spacing` flag) and `memory_resets` (the student's own "reset what Prepzy remembers": when, and row counts only); both erased and exported (personal.py) |
| 0036 | `review_reminders` (the daily "reviews due" email: the student's on/off choice and the last day one was sent; erasure, export, kept while the account lives) |
| 0037 | `feedback_ratings` (in-app "How helpful was this?" 1-5 ratings with an optional comment, the screen, exam and input mode, once per student per day; Owner site-approval fields; erasure, export, 365-day retention) and `feedback_publish_consent` (the student's own consent to be quoted on the website, first name and exam only; adults only; erasure, export, kept while the account lives) |
| 0038 | `demo_requests` (removed feature: "Request a demo" on the home page: name, email, exam, role, optional message, consent version, a keyed hash of the network address for the rate limit, contacted status; no student column; 180 days in retention.py, erased by email and with an erased account's email; CMS > Demo requests, Owner and Support, audited) |
| 0039 | `handwriting_image_optin` (D45: the adult student's opt-in to keep handwritten pages 12 months, each choice with time, text version and where; erasure, export, kept while the account lives) and `tx_submissions.keep_images` (set at upload when opted in; retention.py keeps those uploads `HANDWRITING_OPTIN_DAYS` = 365 instead of 30; cleared on withdrawal) |
| 0040 | `exam_goals` (one goal per exam: test date, target and weekly hours for each exam the student prepares for, so switching exam never carries another exam's date; `goals` stays the active goal; existing goals copied across once; erasure, export, kept while the account lives) |

Migrations are forward-only, checksummed and recorded in `schema_migrations` (`migrate.py`). Tables from 0009
to 0013 hold no student data; 0014 and the learning, check, guided-session and legal tables after it hold student data. Every student-keyed table is covered by `erasure.py`, the export and
`retention.py`; `tests/test_erasure.py` fails when a new one is not. Tables of removed features stay covered by
erasure, export and retention, so rows written before the removal are still erased and purged.

## 6. Decisions worth knowing

- **Code decides, models read and explain.** Keys, verdicts and scores come from code and the answer key. A
  model can transcribe a photo and suggest where to look; it can never create a proof or change a
  final-answer comparison ([04](04_CHECKING_RULES.md), `tests/test_red_team.py`).
- **Fail closed.** With no model, over budget, at a spend cap or without consent, a feature gives its
  code-built answer or says it is paused; it never guesses.
- **Cartridges are data, not code.** Exams differ only in their cartridge ([03](03_CARTRIDGES.md)). A
  published CMS revision is an overlay on the cartridge file and reaches every app process within about five
  seconds, without a restart (docs/48 section 4).
- **The engine is not shown the question's prose** when the question is matched. It gets the cartridge's
  `givens` (machine-readable maths) instead: its heuristics for reading worded questions caused false alarms
  on exam prose, and the answer key does that job better.
- **The answer key settles a question's conventions.** "d² = 169 → d = 13" drops a root, and the general
  engine flags that. The key says d = 13, so for this question it is right. A line that holds at the key
  values is never called wrong.
- **One uvicorn worker per container.** Rate limits and metrics are per process; scale by adding containers.
  State that must hold across processes lives in the database: write transactions are serialised on
  PostgreSQL (`PREPZY_PG_SERIALIZE_TX`), a mock exam's read-modify-write takes a claim row (`mock_locks`), and
  each daily job takes a database claim per UTC day, so a second scheduler copy does not repeat it.
- **Two people for content.** Nothing reaches students without an author and a different approver (docs/48).

## 7. Two content publishing paths (v0.22.1)

Content reaches students in two ways that must not be confused. (1) The CMS (database): author → reviewer →
different approver, published as an overlay (docs/48). (2) Files: licensed datasets are imported as drafts into
`cartridges/<exam>/review/`, and `tools auto-review` (`auto_review.py`) approves an item into
`cartridges/<exam>/imported/` only when code computes its key (exact solvers, or SymPy on a model translation that a
confirmation pass reproduces, after the semantic gates). Approval provenance says which path and gate approved an
item; `GET /v1/cms/auto-review` shows path (2) in the CMS. The automated review decides whether a question and its
key may enter the bank; it is not the student answer checker, which has its own tests and invariants.
