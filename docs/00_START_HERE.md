# 00 · Start here: documentation index

Prepzy Global, version 0.22.1-dev. This page classifies every file under `docs/` as one of two kinds:

- **CURRENT**: authoritative today. Kept correct for the current release; when the code changes, these change.
- **HISTORICAL**: release notes, reviews and plans of past versions, kept for the record. Each starts with a
  "Historical record" banner, describes the product as it was at that release, and is not updated. Do not rely
  on one for how the product works now.

The front page of the repository is [../README.md](../README.md). Release history is
[../CHANGELOG.md](../CHANGELOG.md).

## CURRENT

**Hosting the in-house pilot (1 Dec 2026; open sign-up, D41):** [PILOT_PACK_2026-12-01.md](PILOT_PACK_2026-12-01.md) first, then
[HANDOVER_DEVELOPER_PILOT_2026-11-30.md](HANDOVER_DEVELOPER_PILOT_2026-11-30.md) and
[PILOT_PROGRESS.md](PILOT_PROGRESS.md) (what is done, known issues at freeze). Release checklist: [RELEASE_CHECKLIST_2026-12-01.md](RELEASE_CHECKLIST_2026-12-01.md); backlog:
[PRODUCT_BACKLOG_2026-12-01.md](PRODUCT_BACKLOG_2026-12-01.md); [ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md); [ROLLBACK_PLAN.md](ROLLBACK_PLAN.md).

| Pilot document | What it is |
|---|---|
| [PILOT_PACK_2026-12-01.md](PILOT_PACK_2026-12-01.md) | The single pilot document: build, go-live order (section 6), honest status, readouts; it wins on conflict |
| [HOSTING_DIGITALOCEAN.md](HOSTING_DIGITALOCEAN.md) | DigitalOcean hosting steps (skip WhatsApp/AiSensy, key rotation and counsel rows for the pilot, per the pilot pack section 6) |
| [00_DEVELOPER_START_HERE.md](00_DEVELOPER_START_HERE.md) | Developer orientation (superseded for the pilot by the pilot pack) |
| [PILOT_DEVELOPER_GUIDELINES.md](PILOT_DEVELOPER_GUIDELINES.md) | Short version of the pilot pack's rules for developers |
| [DEVELOPER_RULES_AND_HOSTING.md](DEVELOPER_RULES_AND_HOSTING.md) | Product rules for developers and the earlier hosting notes (the pilot pack wins) |
| [DATA_MAP.md](DATA_MAP.md) | Where student data lives and for how long |
| [CALIBRATION_PROCESS.md](CALIBRATION_PROCESS.md) | Difficulty calibration: model calibration (D39) and the optional human packet |

Read in this order when new to the code: [VISION.md](VISION.md), 56, 52, then 02, 01, 04, 03, 08; then the document for the area you will
change.

### Product and code

| Document | What it is |
|---|---|
| [VISION.md](VISION.md) | **The vision, goals and non-goals** (owner-approved wording from the Round 4 brief, 17 Nov 2026, D17), with today's measured value for each goal. When a feature, claim or priority conflicts with it, it wins |
| [57_ROUND3_EXAM_LEVEL.md](57_ROUND3_EXAM_LEVEL.md) | Round 3 (16-17 Nov 2026): exam-level banks (blueprints, level audit, 233 generated families, retirement), consent at sign-up, roles, limits and flags, retention checks; what is not done |
| [OWNER_DECISIONS.md](OWNER_DECISIONS.md) | The owner's decisions, open questions and per-job spend caps; nothing behind an [APPROVAL] gate is built until it is recorded here |
| [content/BLUEPRINTS.md](content/BLUEPRINTS.md) | SAT Math, GRE Quant, GMAT Quant and Data Insights blueprints from the official publishers' pages (approved by the owner, D10) |
| [CALIBRATION_PROCESS.md](CALIBRATION_PROCESS.md) | Difficulty calibration (freeze brief Q1): model calibration replaces the human rating step (D39); the human packet, sample and compare commands are optional extra evidence; no paid calls |
| [content/LEVEL_AUDIT.md](content/LEVEL_AUDIT.md) | How every maths item is levelled by code and the current per-exam report |
| [learning-engine/03_REMEDIATION_LOGIC.svg](learning-engine/03_REMEDIATION_LOGIC.svg) | Diagram: how a mistake becomes "mastered" (keep in sync with `learning.py`) |
| [learning-engine/02_SESSION2_CONTRACT.md](learning-engine/02_SESSION2_CONTRACT.md) | Session 2 (close the learning loop): the contract for model-drafted, code-verified transfer families and diagnosis, the results, the spend and the gaps found |
| [learning-engine/01_CURRENT_ARCHITECTURE.md](learning-engine/01_CURRENT_ARCHITECTURE.md) | Learning State and Evidence Audit: every attempt path, state store and skill estimate, the verified findings and the phased plan for the core learning engine |
| [56_SHIP_READINESS.md](56_SHIP_READINESS.md) | v0.22.1 ship-readiness review: the vision, exam coverage now and next, the consistency audit, every screen checked, what was fixed, what blocks launch, patent position against the R&D brief |
| [59_CHECKER_V2.md](59_CHECKER_V2.md) | Checker V2 (off by default): design, pilots, why the 95% typed-coverage floor is not yet met |
| [60_LEVEL_AUDIT.md](60_LEVEL_AUDIT.md) | Question level audit: rules, bands, blind audit, second judge |
| [61_ROUND5_CONTRACT.md](61_ROUND5_CONTRACT.md) | Binding Round 5 UI/UX contract and the owner's additional instructions |
| [62_ROUND5_JOURNEY_MAP.md](62_ROUND5_JOURNEY_MAP.md) | Round 5 student journey map and what shipped |
| [62_CHAT.md](62_CHAT.md) | Marketing and student chat: design and the paid evaluation |
| [63_DEMO_PRIVACY.md](63_DEMO_PRIVACY.md) | Demo pack and its privacy rules |
| [64_TUTOR_TRIAL.md](64_TUTOR_TRIAL.md) | Tutor trial (off by default; on for the pilot via `scripts/pilot_enable.py`) |
| [65_TRANSCRIPTION_PILOT.md](65_TRANSCRIPTION_PILOT.md) | Transcription V2 pilot (flagged; on at 100% for the pilot via `scripts/pilot_enable.py`, automatic pause kept) |
| [65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md](65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md) | Transcription V2 rollout runbook (for the pilot, `transcription_v2` is on at 100% via `scripts/pilot_enable.py`, automatic pause kept) |
| [66_FUNNEL_AND_CONVERSION.md](66_FUNNEL_AND_CONVERSION.md) | Funnel events and conversion |
| [68_STUDENT_TEST_KIT.md](68_STUDENT_TEST_KIT.md) | Student test kit: moderated session guide, consent, observation sheet, abstention report |
| [69_OWNER_THRESHOLDS.md](69_OWNER_THRESHOLDS.md) | Owner threshold template for the student tests (blank) |
| [70_NEXT_BUILD_BRIEF.md](70_NEXT_BUILD_BRIEF.md) | Next build brief: close Round 5, first-wrong-step benchmark, real-student pilot |
| [71_CHECKER_V2_ROUTING_DECISION.md](71_CHECKER_V2_ROUTING_DECISION.md) | Checker V2 production routing decision sheet: strong pair, cascade, cheap pair, cost per check (owner decision; flag stays off) |
| [72_GOLD_SET_AND_BENCHMARK_PLAN.md](72_GOLD_SET_AND_BENCHMARK_PLAN.md) | Human gold set (Phase 1) and the permanent First-Wrong-Step Benchmark: plan, rule of three, labeller and budget options; draft rubric and blank templates in `../eval/gold_set/` |
| [content/GMAT_HARD_REVIEW_PACKET.md](content/GMAT_HARD_REVIEW_PACKET.md) | Reviewer packet for the 90 new GMAT Quant hard questions (nine families), with the blank sheet `content/gmat_hard_review_items.csv`; not yet reviewed |
| [../reports/round5/pilot_dry_run.md](../reports/round5/pilot_dry_run.md) | Pilot dry run on fixture data (docs/68 flow, ten funnel events, abstention report) and the gaps found |
| [SESSION_STATE.md](SESSION_STATE.md) | Resume note: branches, merged, pending (working note, not a spec) |
| [55_CHECKER_REVIEW.md](55_CHECKER_REVIEW.md) | Checking-algorithm review and the measured reading and checking accuracy with Mathpix and gpt-6-luna |
| [54_MATH_TRANSCRIPTION.md](54_MATH_TRANSCRIPTION.md) | Handwriting transcription: original pages kept, line-by-line readings, student confirmation, versions, hand-off to the checker ([54a](54a_MATH_TRANSCRIPTION_AUDIT.md): the approved audit) |
| [invention-log.md](invention-log.md) | Dated technical mechanisms for patent counsel (engineering notes, not claims) |
| [53_V020_UPGRADE.md](53_V020_UPGRADE.md) | v0.20 development build: exam-aware student app, configurable usage limits, CMS Question studio; how to configure each |
| [52_V019_RELEASE.md](52_V019_RELEASE.md) | The last tagged release (v0.19, 10 Nov 2026): what shipped, the evidence, the review findings. The working build is 0.22.1-dev; see [56_SHIP_READINESS.md](56_SHIP_READINESS.md) and `CHANGELOG.md` |
| [01_PRODUCT_FLOW.md](01_PRODUCT_FLOW.md) | Check my working: what the student does and every verdict they can get |
| [02_ARCHITECTURE.md](02_ARCHITECTURE.md) | The system in one picture, the code layout, the data flow of one check, the tables by migration, the design decisions |
| [03_CARTRIDGES.md](03_CARTRIDGES.md) | The 13 question banks: file layout, every item field, search, live edits from the CMS, adding an exam |
| [04_CHECKING_RULES.md](04_CHECKING_RULES.md) | How a verdict is decided: the sources of evidence, the decision table, answer formats |
| [05_ENGINE_INTERNALS.md](05_ENGINE_INTERNALS.md) | Inside the maths engine (`src/engine/`): the pipeline, the decision trace, its settings |
| [06_PLUGGING_IN_YOUR_LLM_AND_OCR.md](06_PLUGGING_IN_YOUR_LLM_AND_OCR.md) | Models and handwriting readers: the settings in a deployment, the rules on every model call, the plug points |
| [07_DOUBT_SOLVER_HANDOFF.md](07_DOUBT_SOLVER_HANDOFF.md) | The handoff contract behind "Talk it through", and what is not wired to an external service |
| [08_API_AND_WEB.md](08_API_AND_WEB.md) | Pages, how requests are authorised, errors, the check routes and the route table generated from the application |
| [09_LIMITATIONS.md](09_LIMITATIONS.md) | What the product does not do or has not proven, and the student-data rules |
| [12_WHITE_LABEL.md](12_WHITE_LABEL.md) | The white-label step-check API for other businesses, its limits, and the institute pilot kit |
| [48_CMS.md](48_CMS.md) | The content management system: roles, staff sign-in with 2FA, content workflow, allocation, dashboards, AI configuration, with the API shapes as implemented |
| [49_JOURNEYS_AND_INTEGRATIONS.md](49_JOURNEYS_AND_INTEGRATIONS.md) | The student's first-run journey, Ask Prepzy chat, the AI allowance and paused states, how the checker, the handoff and the tutor connect |
| [50_SEO_GEO_V019.md](50_SEO_GEO_V019.md) | The public site: pages, technical SEO, structured data, `llms.txt`, measurements, the owner's checklist |

### Operations and quality

| Document | What it is |
|---|---|
| [42_DEPLOY_V016.md](42_DEPLOY_V016.md) | **Deploy guide (current)**; the file keeps its original name. AWS runbook, migrations (0001 onwards), scheduler, first CMS admin, AI cost and routing settings, observability, backups, payments checklist, CI/CD pointer, every environment variable |
| [51_TESTING_AND_CICD.md](51_TESTING_AND_CICD.md) | Test pyramid, regression tiers, CI, nightly and release workflows, secrets and branch protection to create, flaky-test policy, coverage, what has not been verified |
| [../tests/regression/SCENARIOS.md](../tests/regression/SCENARIOS.md) | The scenario-to-test matrix with open gaps; a test checks that every test it names exists |
| [../SECURITY.md](../SECURITY.md) | How to report an issue, the controls in place (staff 2FA, CSP, sessions), secrets handling |
| [screens/v019/](screens/v019/) | Screenshots taken during the v0.19 work (images only): four CMS screens, and five `before-*` images of the first-run journey as it looked before the v0.19 journey changes |

### Compliance and commercial drafts

These are drafts for the owner and counsel. Their factual references (tables, routes, retention periods) are
kept current; their legal positions and every `[CONFIRM]` and `[COUNSEL]` marker are unresolved by design.

| Document | What it is |
|---|---|
| [compliance/OPEN_ITEMS.md](compliance/OPEN_ITEMS.md) | The single checklist of open legal and compliance items, including facts the legal draft does not yet reflect (section H) |
| [compliance/DATA_RIGHTS_WORKFLOW.md](compliance/DATA_RIGHTS_WORKFLOW.md) | How access, correction, erasure and consent-withdrawal requests are handled, mapped to the code |
| [compliance/BREACH_RUNBOOK.md](compliance/BREACH_RUNBOOK.md) | Personal-data breach runbook: roles, phases, notification duties to verify, templates |
| [pilot/PILOT_ONE_PAGER.md](pilot/PILOT_ONE_PAGER.md) | The institute pilot offer in one page, limited to what the repository proves |
| [pilot/PILOT_AGREEMENT_TEMPLATE.md](pilot/PILOT_AGREEMENT_TEMPLATE.md) | Plain-language pilot agreement template for counsel to complete |

### Current documentation outside `docs/`

| Document | What it is |
|---|---|
| [../content/INGESTION_SPEC.md](../content/INGESTION_SPEC.md) | How to write items that load and pass the content audit (checked against the code by `tests/test_ingest_spec.py`) |
| [../whitelabel/README.md](../whitelabel/README.md) | How to start the white-label API and the pilot command line |
| [../src/prepzy_english/README.md](../src/prepzy_english/README.md) | The English scoring contract: a score is released only after calibration, otherwise the scorer abstains |
| [../doubt_solver_app/README.md](../doubt_solver_app/README.md) | Notes on the legacy doubt-solver service in that folder; the application uses only its in-process tutor (see 49 section 4) |
| `DEVELOPER_HANDOVER_2026-11-19.md` | **Superseded for the pilot** by [PILOT_PACK_2026-12-01.md](PILOT_PACK_2026-12-01.md). Earlier hosting note: what to run, configuration names, feature state, pre-launch checks and what is not done; the full runbook is 42 |
| `inputs/PREPZY_AUTONOMOUS_LIVE_2026-11-19.md` | **Superseded for the pilot** by [PILOT_PACK_2026-12-01.md](PILOT_PACK_2026-12-01.md). Was the start for the 19 Nov go-live: owner directives D32 to D36 (95% held-out checker coverage, transcription confirm-before-check, live without a human in the loop), the automation that replaces each human step |
| `inputs/GO_LIVE_PACK_2026-11-19.md`, `inputs/PREPZY_NEXT_5H_OVERRIDE_2026-11-19.md`, `inputs/prepzy_next_5h_claude_instruction_2026-11-19.md` | Go-live sequence and gates, the override to the 5-hour cycle, and the original 5-hour instruction (override wins on conflict) |
| `../reports/v022_round3_benchmark.md` | The current benchmark report, cited by the public site (`site_content.BENCHMARK_REPORT`); the headline counts only the open exams' slices. Earlier reports in `reports/` are historical |
| `../NEXT_SESSION_PROMPT.md` | Working brief for the next development session (priorities), maintained by the lead |

## HISTORICAL

Kept for the record; not updated. Where a topic has a current document, it is named in the last column. Where
the last column says "code", the code is the only current description: read the historical document for
background and check it against the code.

### Release notes and release reviews

| Document | Release | What it records | Current source |
|---|---|---|---|
| [47_V018_COST_CONTROL_ANALYTICS_AND_PAYMENTS.md](47_V018_COST_CONTROL_ANALYTICS_AND_PAYMENTS.md) | v0.18 | AI cost control, analytics and the admin screen, delayed payments, pulled items | 42 (settings, payments), 06, code: `ai_cost.py`, `analytics.py` |
| [46_V017_LEARNING_MEMORY_AND_TRUST.md](46_V017_LEARNING_MEMORY_AND_TRUST.md) | v0.17 | Learning memory, ask about a question, report a problem, content additions | code: `memory.py`, `reports.py` |
| [45_V016_COVERAGE_AND_PRIORITIES.md](45_V016_COVERAGE_AND_PRIORITIES.md) | v0.16 | Question-type coverage by exam and the priorities of that time | 03, 09 |
| [44_COMPLIANCE_AND_JOURNEY_V016.md](44_COMPLIANCE_AND_JOURNEY_V016.md) | v0.16 | Engineering view of compliance for counsel; defines gaps G1 to G10 that the compliance drafts cite | compliance/OPEN_ITEMS.md |
| [43_CONTENT_DEPTH_V016.md](43_CONTENT_DEPTH_V016.md) | v0.16 | LSAT and GRE content depth for repeated full tests | 03 |
| [41_TOEFL_V016.md](41_TOEFL_V016.md) | v0.16 | TOEFL iBT practice product, January 2026 format | code: `toefl_ms*.py` |
| [41_IELTS_GT_SPEAKING_V017.md](41_IELTS_GT_SPEAKING_V017.md) | v0.17 | IELTS General Training Reading test and Speaking cue cards | code: `ielts_tests.py`, `ielts_speaking.py` |
| [40_IELTS_V016.md](40_IELTS_V016.md) | v0.16 | IELTS Listening audio, original full tests, simulations | code: `ielts_tests.py` |
| [39_V015_REVIEW.md](39_V015_REVIEW.md) | v0.15 | Adversarial review: 12 defects fixed | |
| [38_V015_VISION_RELEASE_AND_ROADMAP.md](38_V015_VISION_RELEASE_AND_ROADMAP.md) | v0.15 | Vision wording, release notes and roadmap | ../README.md, 52 |
| [37_360_REVIEW_AND_ROADMAP.md](37_360_REVIEW_AND_ROADMAP.md) | v0.14 | 360-degree review, product-market fit and roadmap | 52 |
| [36_CONTENT_QA_V014.md](36_CONTENT_QA_V014.md) | v0.14 | Content QA of English items and imported rows | |
| [35_EXAM_FORMATS_V014.md](35_EXAM_FORMATS_V014.md) | v0.14 | Exam formats verified against official pages on 9 Nov 2026 | `../content/exam_specs.json` |
| [34_APP_UX_V014.md](34_APP_UX_V014.md) | v0.14 | App UX, guardian consent, password reset, sign-in providers, store readiness | 49; 42 section 5 (stores) |
| [33_MARKETING_COPY.md](33_MARKETING_COPY.md) | v0.14 | Draft pricing and marketing copy | 50; code: `site_content.py`, `billing.PLANS` |
| [32_WEB_SEO_V014.md](32_WEB_SEO_V014.md) | v0.14 | First public site, SEO and legal drafts | 50 |
| [31_ENGINE_V014.md](31_ENGINE_V014.md) | v0.14 | Engine work: off-bank tests, maths banks, benchmark, robustness | 04, 05 |
| [30_LSAT_AND_REVIEW_V013.md](30_LSAT_AND_REVIEW_V013.md) | v0.13 | LSAT logic expansion and the review command line | code: `logic.py`, `review.py` |
| [29_LAUNCH_READINESS_V013.md](29_LAUNCH_READINESS_V013.md) | v0.13 | Six launch blockers closed | 42 |
| [28_ENGLISH_V013.md](28_ENGLISH_V013.md) | v0.13 | English content report | 03 |
| [27_GATE_V013.md](27_GATE_V013.md) | v0.13 | The release benchmark gate and its thresholds | 51 section 3; `../reports/v019.md` |
| [26_PUBLIC_DATA.md](26_PUBLIC_DATA.md) | v0.12 | Public datasets and their licences | code: `datasets.py` |
| [25_LEARNING_ENGINE.md](25_LEARNING_ENGINE.md) | v0.11 | The learning loop as first built | code: `learning.py` |
| [24_V010_REVIEW.md](24_V010_REVIEW.md) | v0.10 | Review of the v0.9.2 UX upgrade and its fixes | |
| [23_PRODUCT_UX_UPGRADE.md](23_PRODUCT_UX_UPGRADE.md) | v0.9.2 candidate | Product UX and feature integration | 49 |
| [22_PHOTO_REVIEW_AND_ACCURACY.md](22_PHOTO_REVIEW_AND_ACCURACY.md) | v0.9.2 candidate | Photo review flow, handoffs, latency measurement | 01, 08 section 4 |
| [21_P1_CANDIDATE_VERIFICATION.md](21_P1_CANDIDATE_VERIFICATION.md) | v0.9.2 candidate | Verification results of that candidate | |
| [20_COMPETITIVE_ANALYSIS_AND_ENGLISH_GAPS.md](20_COMPETITIVE_ANALYSIS_AND_ENGLISH_GAPS.md) | v0.9.2 candidate | Competitor comparison and English coverage gaps, researched 8 Nov 2026 | |
| [19_P1_ENGLISH_VERBAL.md](19_P1_ENGLISH_VERBAL.md) | v0.9.2 candidate | First English and verbal banks and the first tutor | 03, 07, 49 |
| [18_V09_STUDENT_APP.md](18_V09_STUDENT_APP.md) | v0.9 | The first student app | 49, 08 |
| [17_ENGLISH.md](17_ENGLISH.md) | v0.6 | The first IELTS and TOEFL subsystem | 09 section 2 |
| [16_V08_REVIEW.md](16_V08_REVIEW.md) | v0.8 | Review of v0.7 and the v0.8 changes | |
| [15_ADAPTIVE_MASTERY.md](15_ADAPTIVE_MASTERY.md) | v0.5 | The first adaptive practice selector (its header-based access no longer exists) | 08 |
| [14_GLOBAL_MVP.md](14_GLOBAL_MVP.md) | v0.5 to v0.7 | Launch architecture and policies of the global spin-off | 02 |
| [13_NEXT_PHASE.md](13_NEXT_PHASE.md) | v2 | MVP definition and the next-phase plan of that time | |
| [11_MOAT_AND_CONTENT.md](11_MOAT_AND_CONTENT.md) | v2 | Why the product is defensible; content sourcing rules | `../content/INGESTION_SPEC.md` |
| [10_WHATS_NEW_IN_V2.md](10_WHATS_NEW_IN_V2.md) | v2 | Every v2 change and the bugs the first benchmark found | |

### `docs/releases/`

| Document | Release |
|---|---|
| [releases/CHANGELOG_ARCHIVE_PRE_V09.md](releases/CHANGELOG_ARCHIVE_PRE_V09.md) | Unreleased notes from before v0.9, moved out of the changelog |
| [releases/RELEASE_NOTES_V0.6.md](releases/RELEASE_NOTES_V0.6.md), [releases/RELEASE_MANIFEST_V0.6.txt](releases/RELEASE_MANIFEST_V0.6.txt) | v0.6 (the manifest is a text file and carries no banner) |
| [releases/RELEASE_NOTES_V0.5.md](releases/RELEASE_NOTES_V0.5.md), [releases/V0.5_HANDOFF.md](releases/V0.5_HANDOFF.md) | v0.5 |
| [releases/RELEASE_NOTES_V0.4.md](releases/RELEASE_NOTES_V0.4.md) | v0.4 |
| [releases/RELEASE_NOTES_V0.2.md](releases/RELEASE_NOTES_V0.2.md) | v0.2 |

### `docs/archive/`

Moved here from the repository root in v0.19.1.

| Document | Release | What it records |
|---|---|---|
| [archive/HANDOFF_V013.md](archive/HANDOFF_V013.md) | v0.13 to v0.16 | Session handoff notes of those releases |
| [archive/NEXT_UPGRADE_REPORT.md](archive/NEXT_UPGRADE_REPORT.md) | v0.9.2 candidate | Report of the photo-review upgrade candidate |
| [archive/INSTRUCTIONS.md](archive/INSTRUCTIONS.md) | v0.9.2 | Run, verify and continue instructions for that package |
| [archive/FINDINGS.md](archive/FINDINGS.md) | v2 | Findings of the first benchmark baseline (`../reports/benchmark_baseline.md`) |

### Other

| File | Note |
|---|---|
| `Prepzy_Check_v2_Strategy_and_MVP.docx` | Strategy document of the v2 period (Word file, no banner) |
