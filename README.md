# Prepzy Global

> **Developers hosting the in-house pilot (from 1 Dec 2026; open sign-up with email confirmation, D41): start with
> [docs/PILOT_PACK_2026-12-01.md](docs/PILOT_PACK_2026-12-01.md)**, then
> [docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md](docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md).

**Vision, goals and non-goals: [docs/VISION.md](docs/VISION.md)** (owner-approved wording from the Round 4 brief,
17 Nov 2026). It is the single source for this README and the site's copy; where they conflict, it wins.

Exam preparation, open today for **SAT Math, GRE Quant and GMAT Quant** (`catalog.LIVE`; GMAT Data Insights is coming soon until it passes its level gate, owner decision D15). ACT,
LSAT, IELTS, TOEFL and the English sections of the SAT, GRE and GMAT are in the bank but **coming soon**: the server
refuses them until each meets the same standard.

**Photograph or type your working. Code finds the first step it can prove wrong, never calls a correct step
wrong, and then makes you beat that exact mistake on a fresh question.**

Current version: 0.22.1-dev (development build; the last release candidate was 0.19.2). Release history: [CHANGELOG.md](CHANGELOG.md). Every document:
[docs/00_START_HERE.md](docs/00_START_HERE.md).

## What the product is

| For | What they get | Where |
|---|---|---|
| Students | A web app (installable PWA): onboarding with a goal on the exam's own scale, adaptive practice, timed section tests (full-length tests are coming soon), **Check my working** (typed or photographed), a mistake loop with fresh "twin" questions and spaced review, a mistakes memory across exams, a study plan, Ask Prepzy chat, a writing workspace, free and paid plans | `/` (`web/app.html`) |
| Content staff | A content management system: every question, key, explanation and trap can be viewed, validated, edited and approved; nothing reaches students without an author and a different approver; serving pull and restore; work batches; role dashboards; AI settings | `/cms` (`web/cms.html`) |
| The operator | Metrics, report triage and AI cost | `/admin` (`web/admin.html`) |
| The public | Marketing site with seven exam hubs, guides, a fact sheet and the published benchmark | `/home`, `/exams`, `/guides`, `/facts`, `/trust` |
| Other businesses | A white-label step-check API and an institute pilot kit | `whitelabel/` |

### Exams and question banks

Thirteen cartridges (question banks kept as files under `cartridges/`), 6,893 items served as of 30 Nov 2026 (the serve gate withholds the rest), of which
3,954 are in the three open sections (`cartridge.load_all()`; the numbers move as content is added; a test keeps them
equal to the code):

| Exam | Cartridges |
|---|---|
| SAT | `sat_math`, `sat_rw` (Reading and Writing) |
| ACT | `act_math`, `act_english` (English and Reading), `act_science` |
| GRE | `gre_quant`, `gre_verbal` |
| GMAT | `gmat_quant`, `gmat_verbal`, `gmat_di` (Data Insights) |
| LSAT | `lsat` (Logical Reasoning and Reading Comprehension) |
| IELTS | `ielts_english` (Listening and Reading, Academic and General Training) |
| TOEFL | `toefl_english` (Reading, Listening, Build a Sentence) |

Step-by-step checking of working covers the quantitative sections SAT Math, GRE Quant and GMAT Quant (and ACT
Math, which is coming soon). Handwritten working can be photographed or uploaded as a PDF; with
`PREPZY_TRANSCRIPTION_V2=1` every page is kept, read line by line by two independent readers (Mathpix and a
vision model), and any line they disagree on is confirmed by the student before checking
([docs/54](docs/54_MATH_TRANSCRIPTION.md), [docs/55](docs/55_CHECKER_REVIEW.md)). What each exam covers today
and what it could cover next: [docs/56](docs/56_SHIP_READINESS.md). The other sections are on-screen practice marked against stored keys, with a named trap behind each
wrong option. All content is original; Prepzy is not affiliated with any test maker. Format and counts:
[docs/03_CARTRIDGES.md](docs/03_CARTRIDGES.md).

## The rules that do not bend

1. **Code decides keys, verdicts and scores.** Models read, explain and converse. A step is called wrong only
   when it is proven wrong; everything else is at most "take another look".
2. **Fail closed.** Without a model, over budget, at a spend cap or without consent, a feature answers from
   code or says it is paused. It never guesses.
3. **Every estimate has a range and every rate its bound.** No official-score claim, no affiliation claim.
4. **Original content with one defensible answer.** Validators and the content audit stay at zero errors.
5. **Consent gate and AI budget on every model call.** Under 13 never reach an outside AI service; 13 to 17
   need a guardian's approval.
6. **Two people for content.** Nothing reaches students without an author and a different approver.
7. **Every new student table** goes into `erasure.py`, `retention.py`, the export, a migration and
   `tests/test_guardian_gates.py`.

## Architecture in brief

One Python application (FastAPI, Python 3.11 or later) serves the student app, the CMS, the operator page,
the public site and the API (`src/prepzy_check/api.py`). Data lives in one SQL database: SQLite for
development and tests, PostgreSQL 16 in production, with versioned migrations (`src/prepzy_check/migrations/`, 0001 onwards; `python -m prepzy_check.migrate` applies them in order). The maths engine
in `src/engine/` proves steps; `src/prepzy_check/checker.py` combines its results with the answer key. A model
provider (Anthropic or OpenAI) is optional, pinned, priced, metered and capped. One image runs as three
services: the app, a migration step and a daily-jobs scheduler. Details:
[docs/02_ARCHITECTURE.md](docs/02_ARCHITECTURE.md).

```
cartridges/            13 question banks (cartridge.json, questions.jsonl, generated/, imported/)
content/               exam format specifications, English coverage ledger, ingestion specification
src/prepzy_check/      the application: checker, practice, mocks, learning, billing, CMS, AI cost and routing, site
src/engine/            the maths engine
src/prepzy_english/    English scoring contract (abstains until calibrated)
web/                   app.html, cms.html, admin.html, generated site pages, fonts, icons
whitelabel/            white-label step-check API and institute pilot kit
doubt_solver_app/      the in-process "Talk it through" tutor and its reply guard
scripts/               regression tiers, smoke test, daily jobs, site builder, migration checks
tests/                 unit and API tests, tests/regression (cross-module), tests/e2e (browser)
reports/               benchmark reports (reports/v022_round3_benchmark.md is the current one)
.github/workflows/     CI, nightly run, release and deployment
```

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=src uvicorn prepzy_check.api:app --port 8000
```

Open `http://localhost:8000` for the student app, `/home` for the public site, `/cms` for the CMS and `/admin`
for the operator page. On Windows PowerShell set `$env:PYTHONPATH="src"` first. No keys, network or GPU are
needed: the app runs keyless on a SQLite file under `.data/`, applies its migrations at start, and logs mail
instead of sending it.

On your own machine the daily usage limits are lifted automatically (`PREPZY_LIMITS_PROFILE=auto`); an admin
can set any limit in the CMS under Usage limits. Details: [docs/53_V020_UPGRADE.md](docs/53_V020_UPGRADE.md).

To turn on the model features, set `PREPZY_LLM` (`anthropic` or `openai`), `PREPZY_LLM_MODEL` (a dated model
id) and the provider's API key. Every setting is listed in `.env.example`, which is generated from the
registry in `src/prepzy_check/config.py`.

The production-like stack (app, PostgreSQL 16, a mail catcher, the migration step and the scheduler):

```bash
python scripts/make_local_env.py      # writes .env with fresh random secrets
docker compose up --build             # app http://localhost:8000, mail inbox http://localhost:8025
```

Check some working from the command line:

```bash
PYTHONPATH=src python -m prepzy_check.cli --cartridge gmat_quant --question gmat-alg-001 \
    --working "4x - 2x = 9 - 7" "2x = 2" "x = 1" "Answer: A"
```

## Staff CMS and the first admin

Staff accounts are separate from student accounts and have no sign-up page. Create the first admin from the
command line, against the same database as the app:

```bash
PYTHONPATH=src python -m prepzy_check.cms_admin create-admin --email you@example.com --name "Your Name"
```

It prompts for a password of 12 or more characters. Then open `/cms`, sign in, enrol an authenticator app (a
second factor is mandatory) and change the password. That admin creates every other staff member in the CMS
and assigns one of the decision D6 roles (Owner, Content lead, Reviewer, Writer, Marketing editor, Support,
Analyst; the two automation identities are not for people), scoped per exam where the role is scoped. Reference:
[docs/48_CMS.md](docs/48_CMS.md).

The operator page `/admin` needs `PREPZY_ADMIN_TOKEN` to be set; its data routes answer 404 without it.

## Tests and regression tiers

```bash
pip install -e ".[ci,postgres,e2e]"          # once; for browser tests also: python -m playwright install chromium
scripts/regression.sh smoke      # about 20 seconds: compile, migration replay, critical tests, app boot and smoke test
scripts/regression.sh core       # lint and the whole default suite on SQLite with the coverage floor
scripts/regression.sh full       # core, then PostgreSQL, browser tests, content audit (set PREPZY_TEST_POSTGRES_URL)
scripts/regression.sh release    # full, then the benchmark gate and the Docker compose smoke test
```

Single commands:

```bash
PYTHONPATH=src python -m pytest -q                                   # default suite (excludes browser tests)
PYTHONPATH=src python -m pytest -q -m e2e tests/e2e                  # browser tests (Playwright)
PYTHONPATH=src python -m prepzy_check.tools content-audit            # must report zero errors
PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 150 --out reports/run    # the release gate
```

The release gate is a synthetic benchmark of the checker on generated working. In the current run
(`reports/v022_round3_benchmark.md`, 17 Nov 2026), **11 of 20 in-scope slices pass; 9 fail on abstention** (the open
exams only; the full table, with ACT and LSAT, is 27 of 36), with 0 wrong verdicts and 0 false alarms in every slice.
The gate is not met, which blocks a release. It does not measure real handwriting. The test pyramid, CI jobs and the scenario matrix:
[docs/51_TESTING_AND_CICD.md](docs/51_TESTING_AND_CICD.md),
[tests/regression/SCENARIOS.md](tests/regression/SCENARIOS.md).

## Deploy

**For the pilot**, deploy with [docs/PILOT_PACK_2026-12-01.md](docs/PILOT_PACK_2026-12-01.md) (section 6),
[docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md](docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md) and
[docs/HOSTING_DIGITALOCEAN.md](docs/HOSTING_DIGITALOCEAN.md); where they disagree, the pilot pack wins.

[docs/42_DEPLOY_V016.md](docs/42_DEPLOY_V016.md) is the general deploy reference (the file keeps its original
name): the AWS runbook, migrations, the scheduler, the first CMS admin, AI cost and routing settings, payments,
backups, the launch checklist and the reference for every environment variable. A version tag `v*` runs the
release pipeline in `.github/workflows/deploy.yml` (signed image, staging, approved production).

## Where each document lives

| Topic | Document |
|---|---|
| Index of all documentation, current and historical | [docs/00_START_HERE.md](docs/00_START_HERE.md) |
| Current release: what shipped, evidence, open findings | [docs/52_V019_RELEASE.md](docs/52_V019_RELEASE.md) |
| Check my working: flow and every verdict | [docs/01_PRODUCT_FLOW.md](docs/01_PRODUCT_FLOW.md) |
| Architecture | [docs/02_ARCHITECTURE.md](docs/02_ARCHITECTURE.md) |
| Question banks | [docs/03_CARTRIDGES.md](docs/03_CARTRIDGES.md) |
| How a verdict is decided | [docs/04_CHECKING_RULES.md](docs/04_CHECKING_RULES.md) |
| The maths engine | [docs/05_ENGINE_INTERNALS.md](docs/05_ENGINE_INTERNALS.md) |
| Models and handwriting readers | [docs/06_PLUGGING_IN_YOUR_LLM_AND_OCR.md](docs/06_PLUGGING_IN_YOUR_LLM_AND_OCR.md) |
| The "Talk it through" handoff contract | [docs/07_DOUBT_SOLVER_HANDOFF.md](docs/07_DOUBT_SOLVER_HANDOFF.md) |
| API, pages and the route table | [docs/08_API_AND_WEB.md](docs/08_API_AND_WEB.md) |
| Limitations and student-data rules | [docs/09_LIMITATIONS.md](docs/09_LIMITATIONS.md) |
| White-label API and pilot kit | [docs/12_WHITE_LABEL.md](docs/12_WHITE_LABEL.md), [docs/pilot/](docs/pilot/) |
| Deployment and operations | Pilot: [docs/PILOT_PACK_2026-12-01.md](docs/PILOT_PACK_2026-12-01.md), [docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md](docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md), [docs/HOSTING_DIGITALOCEAN.md](docs/HOSTING_DIGITALOCEAN.md); general reference: [docs/42_DEPLOY_V016.md](docs/42_DEPLOY_V016.md) |
| Content management system and AI settings | [docs/48_CMS.md](docs/48_CMS.md) |
| Student journeys, chat, tutor integration | [docs/49_JOURNEYS_AND_INTEGRATIONS.md](docs/49_JOURNEYS_AND_INTEGRATIONS.md) |
| Public site, SEO and GEO | [docs/50_SEO_GEO_V019.md](docs/50_SEO_GEO_V019.md) |
| Testing, regression tiers, CI/CD | [docs/51_TESTING_AND_CICD.md](docs/51_TESTING_AND_CICD.md) |
| Compliance drafts and open items | [docs/compliance/](docs/compliance/) |
| Security | [SECURITY.md](SECURITY.md) |
| Writing content that loads and passes the audit | [content/INGESTION_SPEC.md](content/INGESTION_SPEC.md) |
| Release history | [CHANGELOG.md](CHANGELOG.md) |
