# 52 · v0.19 release notes (current release: v0.19.2, 10 Nov 2026)

Status: current. v0.19.0 added the CMS, AI configuration, journey fixes, SEO/GEO, CI/CD and the mock
concurrency fix; v0.19.1 closed the remaining external-review findings and cleaned the documentation; v0.19.2 is a
styling-only visual refresh of the student app and the marketing site (CHANGELOG), verified with the page,
design, CSP and browser tests, not a new full-suite run.

Built as a foundation branch (`cms-base`) plus eight helper branches (`h-cms-auth`, `h-cms-content`,
`h-cms-alloc`, `h-cms-ui`, `h-ai-config`, `h-journey`, `h-seo`, `h-ci`). Detailed documents:

| Topic | Document |
|---|---|
| CMS design, roles, API contract, AI configuration | `docs/48_CMS.md` |
| Student journeys, live chat, Prepzy Check and doubt-solver integration | `docs/49_JOURNEYS_AND_INTEGRATIONS.md` |
| SEO and GEO | `docs/50_SEO_GEO_V019.md` |
| Testing, CI/CD, regression tiers | `docs/51_TESTING_AND_CICD.md`, `tests/regression/SCENARIOS.md` |

## 1. What shipped

| Area | Change | Where |
|---|---|---|
| CMS: staff and roles | Separate staff accounts, mandatory TOTP 2FA, lockout, forced password change, four roles (writer, reviewer, approver, admin) with per-exam scope, two-person rule (nobody reviews or approves their own edit, admins included), audit log. CLI `python -m prepzy_check.cms_admin create-admin`. | `cms_roles.py`, `cms_auth.py`, `cms_admin.py` |
| CMS: content | Every question, key, explanation, trap and stimulus of all 13 cartridges can be viewed, validated, edited and approved. Edits are versioned revisions (draft → in review → reviewed → published). Code validators run on every save and block a wrong key, a trap equal to the key, schema errors, failed proofs and fixed-form changes. A published revision is an overlay on the cartridge file and reaches practice, mocks, learning and the checker without a restart. Human-review verdicts with a six-point checklist. Export CLI for folding overlays back into files. | `cms_content.py`, `cms_content_routes.py` |
| CMS: allocation | Serving: pull and restore (restore needs a published fix or a pass verdict). Student reports grouped by item, no student ids. Work: batches by filter or seeded sample, round-robin assignment, claim/release/skip/reassign, automatic fix tasks from pulls, reports and failed verdicts; preset for the 20% human-review sample. Role dashboards, coverage per exam, team throughput, audit. | `cms_allocation.py`, `cms_allocation_routes.py` |
| CMS: screen | `/cms`: sign-in with locally drawn QR enrolment, role-based navigation, dashboards, item browser, editor (form and raw JSON, live validation, diff, student preview), review queue, work, batches, serving, reports, team, staff, audit, AI settings. | `web/cms.html` |
| AI configuration | Admin chooses provider and model per feature (chat, ask a question, tutor, photo reading, extraction, English scoring, TTS, STT, question generation) and generation routes per exam, content area and skill. Only pinned, priced models with the right capability are accepted; keys stay in the environment. Changes apply without a restart, are versioned and audited, and still pass through v0.18 budgets, caps and consent. Generated questions arrive only as draft revisions that need validation, a reviewer and a different approver. | `ai_routing.py`, `cms_ai_routes.py`, migration 0010 |
| Mock concurrency (P0) | An exam's read-modify-write is now exclusive across processes and containers through a claim row in `mock_locks` (30 s lease), on top of the in-process lock. Regression test uses two database connections on SQLite and PostgreSQL; with the claim disabled it loses answers in 8 of 8 runs. | `mocks.py`, migration 0011, `tests/test_v19_mock_concurrency.py` |
| Journeys | Live chat fixes (interrupt, error and paused states, timed-section refusal), AI allowance shown in Ask Prepzy, withdrawn and shortened results rendered correctly, AI-paused checks explained instead of a bare 503, onboarding walked for all seven exams with dead ends removed, checkout errors explained, tutor import made robust, self-hosted font (no Google Fonts). | `web/app.html`, `app_routes.py`, `assistant.py`, `handoff.py` |
| SEO and GEO | 18 public pages incl. seven exam hubs, guides and `/facts`; titles, descriptions, canonicals, Open Graph, breadcrumbs, sitemap with lastmod, robots (private paths disallowed, AI crawlers allowed), honest JSON-LD (no ratings), `llms.txt` and `llms-full.txt`. Lighthouse mobile 100/100/100/100 on home and the SAT hub (lab). | `site_routes.py`, `site_content.py`, `scripts/build_site.py` |
| Testing and CI/CD | CI: lint, secret scan, dependency audit, SQLite matrix with coverage floor (81%), PostgreSQL job with migration replay and schema parity, Playwright e2e, content audit, enforced release gate on main and tags, Docker smoke. Nightly run. Deploy: signed image, SBOM, staging then approved production on ECS. `scripts/regression.sh` tiers smoke/core/full/release. Scenario matrix. | `.github/workflows/`, `scripts/`, `tests/regression/`, `tests/e2e/` |

| v0.19.1: withdrawn questions | Typed and photo checks refuse a bank question that has been pulled (409 `item_withdrawn`, by id or by matching text, before any photo is read); the check unit is returned and nothing is recorded. | `checker.py`, `api.py` |
| v0.19.1: scheduler | Each daily job takes a database claim per UTC day (`job_runs`), and the weekly email claims each student's week before sending, so several scheduler copies or a restart cannot send duplicates. | `jobs.py`, `scripts/daily_jobs.py`, `memory.py`, migration 0012 |
| v0.19.1: AI spend | Model calls with no signed-in student (question generation, extraction) reserve their cost against the global caps while in flight (`ai_holds`); the `tools draft-english` command is metered. | `ai_cost.py`, `tools.py`, migration 0013 |
| v0.19.1: app and CMS | AI allowance panel in Settings. CMS AI settings fixed against the real backend (saving generation routes, model selection, capability labels) and covered by a browser test; the jobs list links the drafts it created. | `web/app.html`, `web/cms.html`, `cms_ai_routes.py` |
| v0.19.1: documentation | Every document is classified current or historical in `docs/00_START_HERE.md`; historical ones carry a banner; current ones were checked against the code. | `README.md`, `docs/` |

No student data is stored in any table added in v0.19 (migrations 0009 to 0013).

## 2. Evidence (v0.19.1)

| Check | Result |
|---|---|
| Full suite, SQLite | **1,578 passed, 14 skipped** |
| Full suite, PostgreSQL 16 | 1,589 passed, 2 skipped, 1 failed. The failure was the test's own SQL (a date form only SQLite accepts, in `tests/test_v16_review.py`); the test was corrected and passes on both engines. The full PostgreSQL run was not repeated after that correction. |
| Browser tests (Chromium) | **41 passed, 1 skipped** (the skip is a test for a server without the AI settings backend) |
| Release gate, `tools benchmark --per-template 150` | **36/36 PASS**, re-run on the v0.19.1 code (`reports/v019.md`; fingerprint in `release_record.json`) |
| Content audit | 0 errors in all 13 cartridges |
| Mock concurrency | Two connections on SQLite and PostgreSQL lose nothing; with the claim disabled the same test lost answers in 8 of 8 runs |

Not verified here: the GitHub workflows (never run on GitHub), the Docker and ECS steps, live payment
providers, live email.

About the benchmark report: `tools benchmark` is seeded and covers the code-checked maths engines only, so
its table is identical between releases while the engine (`1.0.32-satgre-ref`) and the maths cartridges are
unchanged (which is why the v0.16 to v0.19 reports match). The release record carries `benchmark_fingerprint`
(SHA-256 of `reports/v019.json`) next to the source and content fingerprints. The benchmark is **synthetic**
(template-generated working); it is not validation on real handwritten work, and `calibration_fingerprint`
stays null until a real-script study exists.

## 3. External review of v0.18: status

| Finding | Status |
|---|---|
| Mock concurrency lost update across instances | Fixed in v0.19.0. |
| Benchmark report identical across releases, fingerprint null | Explained above; fingerprint recorded since v0.19.0. Real handwritten validation is outstanding. |
| CI lets release-audit fail as a warning | Fixed in v0.19.0: the gate is enforced on main, tags and nightly. |
| Withdrawn question still graded by typed or photo check | Fixed in v0.19.1. |
| App does not render withdrawn or shortened results | Fixed in v0.19.0. |
| AI budget not visible; 503 on paused checks | Fixed: chat panel and check screens in v0.19.0, Settings in v0.19.1. |
| Unmetered AI paths, no reservation for unattributed calls | Fixed in v0.19.1 for the application and its command line. The standalone `doubt_solver_app` service (`llm.py`, `main.py`) is not deployed by this product and is not metered. |
| Scheduler keeps run history in memory | Fixed in v0.19.1. |
| Stripe and Razorpay sandbox runs | Open: needs the owner's accounts (docs/42 section 6a). |

## 4. Gaps and known limits

- Needs the owner: GitHub repository and the first CI run (workflows have never run on GitHub; Docker and
  ECS steps were not executed), deployment, live SMTP, payment sandbox runs, confirmation of the AI price
  table, the first CMS admin, and a real reviewer for the first human-review batch.
- CMS: twins (`twin-*`) cannot be edited; editing a template item does not change its generator. Speech
  (TTS, STT) runs on the device; server speech is configuration only (docs/48 section 9). The lockout
  countdown, rebase and reassign screens are not covered by a browser test.
- A photo of a withdrawn question submitted without naming the question is refused when the question is
  matched after reading, not before, so the photo is read first.
- IELTS and TOEFL have no target band; fix drills exist only for quantitative sections.
- The benchmark is synthetic; no validation on real handwritten work yet.
- Legal pages remain drafts; `docs/compliance/OPEN_ITEMS.md` lists every open item, including where the
  draft privacy text no longer matches the code (section H).
