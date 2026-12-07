# Prepzy Global

**Vision, goals and non-goals: [docs/VISION.md](docs/VISION.md).** It is the single source for this README and the
site's copy; where they conflict, it wins.

Maths exam preparation for three exams: **SAT Math, GRE Quant and GMAT Quant** (`catalog.LIVE`). There are no other
exams in the product.

**Photograph or type your working. Code finds the first step it can prove wrong, never calls a correct step
wrong, and then makes you beat that exact mistake on a fresh question.**

Current version: 0.22.1-dev (development build). Release history: [CHANGELOG.md](CHANGELOG.md). Every document:
[docs/00_START_HERE.md](docs/00_START_HERE.md). Hosting the pilot: [docs/PILOT_PACK_2026-12-01.md](docs/PILOT_PACK_2026-12-01.md).

## What the product is

| For | What they get | Where |
|---|---|---|
| Students | A web app: onboarding with a goal on the section's own scale, adaptive practice, timed section tests, **Check my working** (typed or photographed), guided solutions, a mistake loop with fresh "twin" questions and spaced review, a mistakes memory, a study plan, free and paid plans | `/` (`web/app.html`) |
| Content staff | A content management system: every question, key, explanation and trap can be viewed, validated, edited and approved; nothing reaches students without an author and a different approver; serving pull and restore; role dashboards; AI settings | `/cms` (`web/cms.html`) |
| The operator | Metrics, report triage and AI cost | `/admin` (`web/admin.html`) |
| The public | Marketing site with the exam hubs, guides, a fact sheet and the published benchmark | `/home`, `/exams`, `/guides`, `/facts`, `/trust` |

There is no open-ended AI chat, no AI tutor, no writing workspace and no phone verification. Models are used only
behind fixed features (reading handwriting, checking off-bank working, content jobs), each consent-gated, metered and
capped.

### Exams and question banks

3 cartridges (question banks kept as files under `cartridges/`), 3,848 items served as of 7 Dec 2026 (the serve
gate withholds the rest; `cartridge.load_all()`; the numbers move as content is added and a test keeps them equal to
the code):

| Exam | Cartridge | Scale |
|---|---|---|
| SAT | `sat_math` | 200 to 800 |
| GRE | `gre_quant` | 130 to 170 |
| GMAT | `gmat_quant` | 60 to 90 |

Handwritten working can be photographed or uploaded as a PDF; with `PREPZY_TRANSCRIPTION_V2=1` every page is kept,
read line by line by two independent readers (Mathpix and a vision model), and any line they disagree on is
confirmed by the student before checking ([docs/54](docs/54_MATH_TRANSCRIPTION.md)). All content is original;
Prepzy is not affiliated with any test maker. Format and counts: [docs/03_CARTRIDGES.md](docs/03_CARTRIDGES.md).

## The rules that do not bend

1. **Code decides keys, verdicts and scores.** Models read and explain. A step is called wrong only when it is
   proven wrong; everything else is at most "take another look".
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
development and tests, PostgreSQL 16 in production, with versioned migrations (`src/prepzy_check/migrations/`,
0001 onwards; `python -m prepzy_check.migrate` applies them in order). The maths engine in `src/engine/` proves
steps; `src/prepzy_check/checker.py` combines its results with the answer key. A model provider (Anthropic or
OpenAI) is optional, pinned, priced, metered and capped. One image runs as three services: the app, a migration
step and a daily-jobs scheduler. Details: [docs/02_ARCHITECTURE.md](docs/02_ARCHITECTURE.md).

```
cartridges/            the 3 question banks (cartridge.json, questions.jsonl, generated/, imported/)
content/               exam format specifications, QA files, ingestion specification
src/prepzy_check/      the application: checker, practice, mocks, learning, billing, CMS, AI cost and routing, site
src/engine/            the maths engine
web/                   app.html, cms.html, admin.html, generated site pages, fonts, icons
scripts/               regression tiers, smoke test, daily jobs, site builder, migration checks
tests/                 unit and API tests, tests/regression (cross-module), tests/e2e (browser)
reports/               benchmark reports (reports/v022_round3_benchmark.md is the current one) and baselines
bank_export/           database schemas for the question-bank package (scripts/bank_export.py)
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
instead of sending it. Sign-up needs an email address and a password (or a sign-in provider); never a phone.

On your own machine the daily usage limits are lifted automatically (`PREPZY_LIMITS_PROFILE=auto`); an admin
can set any limit in the CMS under Usage limits.

To turn on the model features, set `PREPZY_LLM` (`anthropic` or `openai`), `PREPZY_LLM_MODEL` (a dated model
id) and the provider's API key. Every setting is listed in `.env.example`, which is generated from the
registry in `src/prepzy_check/config.py` (`PYTHONPATH=src python -m prepzy_check.config example > .env.example`).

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
and assigns a role, scoped per exam where the role is scoped. Reference: [docs/48_CMS.md](docs/48_CMS.md).

The operator page `/admin` needs `PREPZY_ADMIN_TOKEN` to be set; its data routes answer 404 without it.

## Tests and regression tiers

```bash
pip install -e ".[ci,postgres,e2e]"          # once; for browser tests also: python -m playwright install chromium
scripts/regression.sh smoke      # compile, migration replay, critical tests, app boot and smoke test
scripts/regression.sh core       # lint and the whole default suite on SQLite with the coverage floor
scripts/regression.sh full       # core, then PostgreSQL, browser tests, content audit (set PREPZY_TEST_POSTGRES_URL)
scripts/regression.sh release    # full, then the benchmark gate and the Docker compose smoke test
```

Single commands:

```bash
PYTHONPATH=src python -m pytest -q -n 6 -m "not e2e" --ignore=tests/e2e     # default suite
PYTHONPATH=src python -m pytest -q -m e2e tests/e2e                         # browser tests (Playwright)
PYTHONPATH=src python -m prepzy_check.tools content-audit                   # must report zero errors
PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 150 --out reports/run    # the release gate
```

The release gate is a synthetic benchmark of the checker on generated working. In the current run
(`reports/v022_round3_benchmark.md`, 17 Nov 2026), **11 of 20 in-scope slices pass; 9 fail on abstention** (the
three maths sections; the full table, which also covers sections since removed, is 27 of 36), with 0 wrong verdicts
and 0 false alarms in every slice. The gate is not met, which blocks a release. It does not measure real
handwriting. The test pyramid, CI jobs and the scenario matrix:
[docs/51_TESTING_AND_CICD.md](docs/51_TESTING_AND_CICD.md), [tests/regression/SCENARIOS.md](tests/regression/SCENARIOS.md).

## Deploy

[docs/42_DEPLOY_V016.md](docs/42_DEPLOY_V016.md) is the deploy reference (the file keeps its original name): the
runbook, migrations, the scheduler, the first CMS admin, AI cost and routing settings, payments, backups and the
launch checklist. Every environment variable: [docs/ENVIRONMENT_VARIABLES.md](docs/ENVIRONMENT_VARIABLES.md). A
version tag `v*` runs the release pipeline in `.github/workflows/deploy.yml`.

## Where each document lives

| Topic | Document |
|---|---|
| Index of all documentation | [docs/00_START_HERE.md](docs/00_START_HERE.md) |
| Vision | [docs/VISION.md](docs/VISION.md) |
| Architecture | [docs/02_ARCHITECTURE.md](docs/02_ARCHITECTURE.md) |
| Question banks | [docs/03_CARTRIDGES.md](docs/03_CARTRIDGES.md) |
| How a verdict is decided | [docs/04_CHECKING_RULES.md](docs/04_CHECKING_RULES.md) |
| The maths engine | [docs/05_ENGINE_INTERNALS.md](docs/05_ENGINE_INTERNALS.md) |
| API, pages and the route table | [docs/08_API_AND_WEB.md](docs/08_API_AND_WEB.md) |
| Deployment and operations | [docs/42_DEPLOY_V016.md](docs/42_DEPLOY_V016.md) |
| Content management system and AI settings | [docs/48_CMS.md](docs/48_CMS.md) |
| Testing, regression tiers, CI/CD | [docs/51_TESTING_AND_CICD.md](docs/51_TESTING_AND_CICD.md) |
| Environment variables | [docs/ENVIRONMENT_VARIABLES.md](docs/ENVIRONMENT_VARIABLES.md) |
| Security | [SECURITY.md](SECURITY.md) |
| Writing content that loads and passes the audit | [content/INGESTION_SPEC.md](content/INGESTION_SPEC.md) |
| Release history | [CHANGELOG.md](CHANGELOG.md) |
