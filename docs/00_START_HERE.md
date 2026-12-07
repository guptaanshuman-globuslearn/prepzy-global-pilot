# 00 · Start here: documentation index

Prepzy Global, version 0.22.1-dev. Prepzy is a maths exam-prep web product for three exams only: **SAT Math, GRE
Quant and GMAT Quant**. This page classifies every file under `docs/` as one of two kinds:

- **CURRENT**: authoritative today. Kept correct for the current release; when the code changes, these change.
- **HISTORICAL**: release notes of past versions, kept for the record. Each starts with a "Historical record"
  banner and is not updated.

The front page of the repository is [../README.md](../README.md). Release history is
[../CHANGELOG.md](../CHANGELOG.md).

Earlier releases also carried English and other non-maths exams (ACT, LSAT, IELTS, TOEFL, SAT Reading and
Writing, GRE and GMAT Verbal, GMAT Data Insights), a mobile app, a white-label API, an AI tutor and open-ended AI
chat. Those were removed; documents that described only them were deleted. Some documents below still mention
them in passing; the code is the authority.

## CURRENT

Read in this order when new to the code: [VISION.md](VISION.md), then [02_ARCHITECTURE.md](02_ARCHITECTURE.md),
[01_PRODUCT_FLOW.md](01_PRODUCT_FLOW.md), [04_CHECKING_RULES.md](04_CHECKING_RULES.md),
[03_CARTRIDGES.md](03_CARTRIDGES.md), [08_API_AND_WEB.md](08_API_AND_WEB.md); then the document for the area you
will change.

### Product and code

| Document | What it is |
|---|---|
| [VISION.md](VISION.md) | The vision, goals and non-goals, with today's measured value for each goal |
| [02_ARCHITECTURE.md](02_ARCHITECTURE.md) | The system in one picture, the code layout, the data flow of one check, the tables by migration |
| [01_PRODUCT_FLOW.md](01_PRODUCT_FLOW.md) | Check my working: what the student does and every verdict they can get |
| [03_CARTRIDGES.md](03_CARTRIDGES.md) | The question banks: file layout, every item field, search, live edits from the CMS |
| [04_CHECKING_RULES.md](04_CHECKING_RULES.md) | How a verdict is decided: the sources of evidence, the decision table, answer formats |
| [05_ENGINE_INTERNALS.md](05_ENGINE_INTERNALS.md) | Inside the maths engine (`src/engine/`): the pipeline, the decision trace, its settings |
| [06_PLUGGING_IN_YOUR_LLM_AND_OCR.md](06_PLUGGING_IN_YOUR_LLM_AND_OCR.md) | Models and handwriting readers: settings, the rules on every model call, the plug points |
| [08_API_AND_WEB.md](08_API_AND_WEB.md) | Pages, how requests are authorised, errors, the check routes and the route table |
| [09_LIMITATIONS.md](09_LIMITATIONS.md) | What the product does not do or has not proven, and the student-data rules |
| [48_CMS.md](48_CMS.md) | The content management system: roles, staff sign-in with 2FA, content workflow, AI configuration |
| [57_ROUND3_EXAM_LEVEL.md](57_ROUND3_EXAM_LEVEL.md) | Exam-level banks (blueprints, level audit, generated families, retirement), consent, roles, limits and flags |
| [OWNER_DECISIONS.md](OWNER_DECISIONS.md) | The owner's decisions, open questions and per-job spend caps |
| [content/BLUEPRINTS.md](content/BLUEPRINTS.md) | SAT Math, GRE Quant and GMAT Quant blueprints from the official publishers' pages |
| [content/LEVEL_AUDIT.md](content/LEVEL_AUDIT.md) | How every maths item is levelled by code and the current per-exam report |
| [CALIBRATION_PROCESS.md](CALIBRATION_PROCESS.md) | Difficulty calibration |
| [QUESTION_BANK_DATABASE.md](QUESTION_BANK_DATABASE.md) | The question bank as a database package (`scripts/bank_export.py`, `scripts/bank_import.py`) |
| [learning-engine/01_CURRENT_ARCHITECTURE.md](learning-engine/01_CURRENT_ARCHITECTURE.md) | Learning state and evidence audit: every attempt path, state store and skill estimate |
| [54_MATH_TRANSCRIPTION.md](54_MATH_TRANSCRIPTION.md) | Handwriting transcription: original pages kept, line-by-line readings, student confirmation |
| [65_TRANSCRIPTION_PILOT.md](65_TRANSCRIPTION_PILOT.md) | Transcription V2 pilot (flagged, automatic pause kept) |
| [65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md](65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md) | Transcription V2 rollout runbook |
| [59_CHECKER_V2.md](59_CHECKER_V2.md) | Checker V2 (off by default): design, pilots, coverage |
| [66_FUNNEL_AND_CONVERSION.md](66_FUNNEL_AND_CONVERSION.md) | Funnel events and conversion |
| [DATA_MAP.md](DATA_MAP.md) | Where student data lives and for how long |

### Operations and quality

| Document | What it is |
|---|---|
| [42_DEPLOY_V016.md](42_DEPLOY_V016.md) | Deploy guide (current; the file keeps its original name): migrations (0001 onwards), scheduler, first CMS admin, AI cost and routing settings, observability, backups, payments |
| [ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md) | Every environment variable |
| [51_TESTING_AND_CICD.md](51_TESTING_AND_CICD.md) | Test pyramid, regression tiers, CI, nightly and release workflows, flaky-test policy |
| [HOSTING_DIGITALOCEAN.md](HOSTING_DIGITALOCEAN.md) | DigitalOcean hosting steps |
| [ROLLBACK_PLAN.md](ROLLBACK_PLAN.md) | Database and release rollback |
| [../tests/regression/SCENARIOS.md](../tests/regression/SCENARIOS.md) | The scenario-to-test matrix with open gaps |
| [../SECURITY.md](../SECURITY.md) | How to report an issue, the controls in place, secrets handling |

### Compliance drafts

Drafts for the owner and counsel; their legal positions and every `[CONFIRM]` and `[COUNSEL]` marker are
unresolved by design.

| Document | What it is |
|---|---|
| [compliance/OPEN_ITEMS.md](compliance/OPEN_ITEMS.md) | The single checklist of open legal and compliance items |
| [compliance/DATA_RIGHTS_WORKFLOW.md](compliance/DATA_RIGHTS_WORKFLOW.md) | Access, correction, erasure and consent-withdrawal requests, mapped to the code |
| [compliance/BREACH_RUNBOOK.md](compliance/BREACH_RUNBOOK.md) | Personal-data breach runbook |

### Current documentation outside `docs/`

| Document | What it is |
|---|---|
| [../content/INGESTION_SPEC.md](../content/INGESTION_SPEC.md) | How to write items that load and pass the content audit |
| `../reports/v022_round3_benchmark.md` | The current benchmark report, cited by the public site (`site_content.BENCHMARK_REPORT`) |

### Other documents still in `docs/`

Working notes and plans from the pilot period, kept as they were: `00_DEVELOPER_START_HERE.md`,
`ARCHITECTURE_AND_DEVELOPER_NOTES.md`, `CMS_QUICK_GUIDE.md`, `DEVELOPER_PLAN_2026-12-01.md`,
`DEVELOPER_RULES_AND_HOSTING.md`, `HOSTING_PILOT_PACKAGE.md`, `PILOT_*.md`, `PRODUCT_BACKLOG_2026-12-01.md`,
`RELEASE_CHECKLIST_2026-12-01.md`, `UI_UX_AUDIT_2026-12-04.md`, `invention-log.md`, documents 49 to 72 not listed
above, `content/`, `learning-engine/` and `pilot/`. They may describe removed features; check them against the code.

## HISTORICAL

### `docs/releases/`

| Document | Release |
|---|---|
| [releases/CHANGELOG_ARCHIVE_PRE_V09.md](releases/CHANGELOG_ARCHIVE_PRE_V09.md) | Unreleased notes from before v0.9, moved out of the changelog |
| [releases/RELEASE_NOTES_V0.6.md](releases/RELEASE_NOTES_V0.6.md) | v0.6 |
| [releases/RELEASE_NOTES_V0.5.md](releases/RELEASE_NOTES_V0.5.md), [releases/V0.5_HANDOFF.md](releases/V0.5_HANDOFF.md) | v0.5 |
| [releases/RELEASE_NOTES_V0.4.md](releases/RELEASE_NOTES_V0.4.md) | v0.4 |
| [releases/RELEASE_NOTES_V0.2.md](releases/RELEASE_NOTES_V0.2.md) | v0.2 |
