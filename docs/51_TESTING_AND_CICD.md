# 51 · Testing, regression tiers and CI/CD

Status: current for v0.19.1. Timings in this file were measured on 10 Nov 2026 on a 2-core Linux machine with
Python 3.13 and a local PostgreSQL 16; GitHub-hosted runners have 4 cores and are expected to be faster.
The workflows pass `actionlint` (with `shellcheck` on every `run:` block). They have **never run on
GitHub**: the first pull request is their first real execution (section 10).

## 1. Test pyramid

| Level | What it proves | Where | Size | Runs in |
|---|---|---|---|---|
| Static | Lint, compile, no `eval`/`exec`, secrets, dependency advisories, Dockerfile and shell lint | `pyproject.toml` `[tool.ruff]`, `.gitleaks.toml` | — | CI `lint`; `regression.sh core` (lint, compile, eval/exec) |
| Unit | One module, no HTTP: checker proofs, validators, migrations ledger, pricing, scheduling maths | `tests/test_*.py` | 107 files in `tests/` plus 6 in `tests/regression`; 1,592 tests in the default run (v0.19.1) | CI `unit` (Python 3.11, 3.12, 3.13) |
| API | One feature through the HTTP API with an in-memory database (FastAPI `TestClient`) | `tests/test_*.py` (same files; most tests are at this level) | included above | CI `unit`, CI `postgres` |
| Cross-module regression | A journey that crosses modules, where each module's own tests pass and the product is still wrong | `tests/regression/` | 6 files, 13 tests | CI `unit` and `postgres`; `regression.sh smoke` runs two of them |
| Engine parity | The same suite and one scripted journey on SQLite and on PostgreSQL 16; schema parity; upgrade from every release | `PREPZY_TEST_POSTGRES_URL`, `scripts/migration_check.py`, `tests/regression/test_reg_engine_parity.py` | whole suite | CI `postgres` |
| Browser end-to-end | In Chromium at phone and desktop width: pages load without console errors or overflow; the first-run journey for a new student; Ask Prepzy chat; paused checks; withdrawn results; the CMS (sign-in with enrolment, draft to publish, verdicts, batches, staff, reports, pull and restore, AI settings) | `tests/e2e/` (marker `e2e`) | 8 files, 42 tests | CI `e2e` |
| Smoke | A running instance answers: probes, headers, session, one practice answer, admin page, CMS sign-in | `scripts/smoke.sh` | 9 checks | CI `docker`, every deployment, `regression.sh smoke` |
| Release gate | Checker accuracy on generated cases, 150 per template, per cartridge, area and slice | `python -m prepzy_check.tools benchmark` | 36 slices (22 in scope) | CI `audit` on main, tags, nightly |

The scenario-to-test matrix, with gaps, is `tests/regression/SCENARIOS.md`. A test checks that every test
named there exists.

Rules of the pyramid:

1. A bug found in production or in review gets a test at the lowest level that would have caught it, and a
   row in `SCENARIOS.md` when it crossed modules.
2. Cross-module tests drive the HTTP API only. A direct database write is allowed only to make a random
   choice deterministic (which item is served next), never to fake an outcome (`tests/regression/reg_helpers.py`).
3. No test needs the network, a model key or a payment key. Providers are replaced at the HTTP transport.

## 2. How to run each tier

Install once: `pip install -e ".[ci,postgres,e2e]"` and, for the browser tests, `python -m playwright install chromium`.

```
scripts/regression.sh smoke      # before every push
scripts/regression.sh core       # before opening a pull request (default tier)
scripts/regression.sh full       # before merging a large branch; set PREPZY_TEST_POSTGRES_URL
scripts/regression.sh release    # before tagging; needs Docker
```

| Tier | Steps | Measured |
|---|---|---|
| `smoke` | compile; eval/exec ban; migration replay on SQLite (fresh, re-run, upgrade from every earlier release); 11 critical tests (migrations, checker, learning journey, erasure inventory, readiness, security headers, billing grant, CMS publish and lockout, the two cross-module tests for published keys and pulled items); app boot on a free port and `scripts/smoke.sh` | 20 s (5 steps, all PASS) |
| `core` | compile; ruff; eval/exec ban; the whole default suite on SQLite, in parallel when `pytest-xdist` is installed, with coverage and the floor from `.github/coverage-floor.txt` | about 10 minutes on 2 cores (the suite step took 8 min 53 s when it held 1,325 tests; it now holds about 1,580); lint and compile add under 5 s |
| `full` | `core`, then the whole suite on PostgreSQL, migration replay and schema parity on PostgreSQL, browser e2e, content-audit, small release-audit | not measured here (about twice `core` plus under a minute) |
| `release` | `full`, then the benchmark gate (150 per template) and the Docker compose smoke | benchmark alone: 8 min 58 s wall, 7 min 14 s CPU, on 2 cores; Docker step not measured (no daemon on the build machine) |

Every tier prints a summary table and writes `reports/regression/<UTC timestamp>-<tier>/` (ignored by git):
`report.md` (table, timings, the last 40 log lines of each failed step), `junit.xml` (one test case per
step), `<step>.log`, and `<step>.junit.xml` for pytest steps. The exit status is 1 when any step failed.
A step whose tool is missing (PostgreSQL URL, Playwright, Docker) is reported as `SKIP`;
`REGRESSION_STRICT=1` turns a skip into a failure.

Individual commands:

| Purpose | Command |
|---|---|
| Default suite | `python -m pytest -q` (excludes `e2e` and `quarantine`) |
| In parallel | `python -m pytest -q -n auto --dist loadfile` (whole files stay together: fixtures are per module) |
| On PostgreSQL | `PREPZY_TEST_POSTGRES_URL=postgresql://user@host:5432/db python -m pytest -q` (every test store is a throw-away schema) |
| Regression scenarios only | `PYTHONPATH=src python -m pytest -q tests/regression` (`-m regression` selects the same tests) |
| Browser | `python -m pytest -q -m e2e tests/e2e`; add `PREPZY_E2E_TRACE_DIR=traces` to keep a Playwright trace of each failed test (`playwright show-trace traces/<file>.zip`) |
| Migrations | `python scripts/migration_check.py replay [--url postgresql://...]`, `python scripts/migration_check.py parity --url postgresql://...` |
| Smoke against any instance | `scripts/smoke.sh https://host` (`MAILPIT_URL=` for the local stack; `SMOKE_EMAIL` and `SMOKE_PASSWORD` for an instance in verify mode) |
| Lint | `python -m ruff check src tests scripts` |
| Release gate | `python -m prepzy_check.tools benchmark --per-template 150 --out reports/ci` (exit 1 on any non-PASS row) |

## 2a. Test stages: fast, standard, nightly (Session 4.7)

Stages are pytest markers (`fast`, `standard`, `nightly`, registered in `pyproject.toml`). Membership is per file in
`tests/stages.json` (seconds measured on the build machine); `tests/conftest.py` adds the marker at collection, and a
file not listed is `fast`. `tests/e2e` has its own marker and job. `python scripts/test_stages.py --check|--list`
verifies and prints the assignment. Stages are cumulative.

| Stage | Command | Runs in CI |
|---|---|---|
| fast | `python -m pytest -q -m fast -n 2 --dist loadfile` or `scripts/regression.sh fast` | every push to any branch and every pull request (job `fast`) |
| standard | `python -m pytest -q -m "fast or standard" -n 2 --dist loadfile` or `scripts/regression.sh standard` | pull request to main, push to main, nightly, tag (job `standard`, Python 3.11, 3.12, 3.13) |
| nightly | `python -m pytest -q -m nightly` is the slow tier alone; the whole suite is `-m "fast or standard or nightly"` or `scripts/regression.sh core` (alias `nightly`) | nightly schedule, manual run, tag (job `nightly-stage`, after `standard`, plus the `coverage` job that combines both and enforces the floor) |

Also on every run: `lint` (ruff, compile, eval/exec ban, shellcheck, stage check, gitleaks on the full history with
`fetch-depth: 0`, `pip-audit` of `requirements.lock`, hadolint). On pull request to main, nightly, manual run and tag:
`postgres` (the `fast or standard` selection, the full suite on full runs), `e2e` (serial, no xdist), `audit`
(content audit) and `docker`. The enforced release gate (benchmark, 150 per template) runs on push to main, nightly,
manual run and tag; pull requests get the small release-audit, reported only. The schedule is in `nightly.yml`,
which calls `ci.yml`. xdist never exceeds `-n 2`: higher counts crashed workers on memory with the bank, generation
and browser tests. A `plan` job in `ci.yml` is the single place that maps event to stages.

| Stage | Files | Serial seconds (measured) | Rule |
|---|---|---|---|
| fast | 124 | about 150 for the 62 files with a recorded duration, plus about 35 for the Round 5 files measured on 18 Nov 2026 (the other files have no recorded time; none was found above 10 s) | under 10 s per file |
| standard | 23 | 416 (sum of the listed files) | 10 s to under 30 s |
| nightly | 19 | 1418 (sum of the listed files) | 30 s or more, or a known slow group (bank, generation, robustness, off-bank, simulator) |

The stage totals are sums of per-file serial times, not measured stage runs. A stage run was not timed end to end, and
`fast or standard` has not been run as one command on GitHub. Files whose measured time moves across a threshold are
re-listed by editing `tests/stages.json`; `scripts/test_stages.py --check` fails when a listed file does not exist.

Caveats: durations are serial wall times on a shared 2-core machine while other sessions were running tests, so they
are upper bounds. Caching bank-family results by content hash, asked for in the brief, is not built. The workflow has
never run on GitHub (section 10). The mock/adaptive files measured 0.4 to 2.3 s each, so by duration they are fast.

## 3. CI workflow (`.github/workflows/ci.yml`)

Triggers: every pull request, every push to `main`, manual run, and `workflow_call` (the tag pipeline and
the nightly call it). A newer push to the same pull request cancels the run in progress; runs on `main`
and on tags are never cancelled. The workflow needs no secret and has `contents: read` only.

| Job (name of the check) | What must hold |
|---|---|
| `lint and static checks` | `ruff check` (rule set below); `compileall`; no builtin `eval(` or `exec(` in `src`; `shellcheck` on `scripts/*.sh`; `scripts/ci_split.py --check`; gitleaks over the full history with `.gitleaks.toml` (findings redacted); `pip-audit` on `requirements.lock` (hash-checked, no resolver); hadolint on the `Dockerfile` |
| `tests (SQLite, Python 3.11)`, `(… 3.12)`, `(… 3.13)` | The default suite in parallel with coverage; fails under the floor in `.github/coverage-floor.txt`; uploads `coverage.xml` and JUnit XML; coverage in the job summary |
| `tests and migrations (PostgreSQL 16)` | On a PostgreSQL 16 service: `migrate up` on the empty database, `migrate status` with nothing pending, `migration_check.py replay` and `parity`, then the whole suite on PostgreSQL (serial) |
| `browser end-to-end (Playwright)` | `pytest -m e2e tests/e2e` on Chromium; on failure the Playwright traces and JUnit XML are uploaded as the artifact `e2e-traces` |
| `content audit and release gate` | `content-audit` with zero errors, always. Then the release gate, see below |
| `image build and compose smoke` | The image builds; it runs as uid 10001; `docker-compose.yml` with `docker-compose.ci.yml` starts PostgreSQL, Mailpit, the migration container and the app in production mode with fresh random secrets; `scripts/smoke.sh` passes, including a verify-mode sign-up finished from the Mailpit inbox |

### Release gate

The gate is enforced: a failed benchmark fails the job, with no warning fallback.

| Event | Command | Effect of a failure |
|---|---|---|
| Push to `main`, tag `v*` (through `deploy.yml`), nightly, manual run | `python -m prepzy_check.tools benchmark --per-template 150 --out reports/ci` | **The job fails.** The command exits 1 when any slice is not PASS. There is no `continue-on-error`, `|| true` or warning fallback on this step. On a tag, nothing is built or deployed. |
| Pull request | `python -m prepzy_check.tools release-audit --per-template 2 --seed 7` | Reported in the job summary and as a warning annotation; the pull request is not blocked. |

Why the pull-request audit is informative only: `release-audit` asks for a zero-error 95% bound below
0.005%, which needs about 59,914 cases per slice (docs/16); at 2 cases per template it reports
`production_gate=False` for every cartridge by construction. The benchmark at 150 per template is the gate
the team can actually hold. It does not pass today: in the 17 Nov 2026 run (`reports/v022_round3_benchmark.md`)
11 of 20 in-scope slices pass; 9 fail on abstention (the full table, with ACT and LSAT, is 27 of 36), with 0 wrong
verdicts and 0 false alarms in every slice. (v0.19, 10 Nov 2026: 36 of 36 on the older bank, 8 min 58 s wall,
7 min 14 s CPU, on 2 cores.) The report is written to `reports/ci.md` and `reports/ci.json`,
copied to the job summary and uploaded as the artifact `audit-reports`.

### Lint rule set (`pyproject.toml`)

ruff 0.17.4, pinned in the `ci` extra. Selected: `F` (pyflakes), `E4`, `E7`, `E9` (imports, statements,
syntax), `B` (bugbear), `PLE` (pylint errors), `S102` and `S307` (`exec`, `eval`). Ignored on purpose: one-line
compound statements, lambda assignment, short maths names, FastAPI `Depends()` defaults, `zip()` without
`strict`. Existing findings (119 in 69 files) are listed per file under
`[tool.ruff.lint.per-file-ignores]` (the count is from 10 Nov 2026) as a ratchet: remove an entry when a file is cleaned, never add one for
new code. Formatting is not enforced.

## 4. Nightly workflow (`.github/workflows/nightly.yml`)

Runs at 20:30 UTC (02:00 IST) and on manual dispatch.

| Job | Content |
|---|---|
| `full CI, release gate enforced` | Calls `ci.yml`: lint, the 3-version matrix, PostgreSQL, e2e, Docker smoke, and the benchmark gate (the event is `schedule`, so the gate is enforced) |
| `quarantined tests` | Tests marked `quarantine`, on SQLite and on PostgreSQL |
| `open an issue on failure` | When either job failed or was cancelled: opens an issue labelled `nightly-failure` with the job results and the run link, or comments on the one already open. Needs `issues: write` only |

## 5. Release pipeline (`.github/workflows/deploy.yml`, `deploy-ecs.yml`)

Trigger: a pushed tag `v*`. One release at a time; a release in progress is never cancelled.

| Step | Job | Detail |
|---|---|---|
| 1 | `CI on the tag (release gate enforced)` | The whole CI workflow on the tagged commit. Nothing is built before it passes |
| 2 | `build, push, SBOM, sign` | Builds once and pushes `ghcr.io/<owner>/<repo>` with the tag and the commit SHA, with BuildKit provenance. `anchore/sbom-action` writes an SPDX JSON SBOM (workflow artifact). `cosign sign` signs the digest keyless (GitHub OIDC, Sigstore); `cosign attest` attaches the SBOM; `cosign verify` checks the signature against this workflow's identity |
| 3 | `staging` | Environment `staging`. Assumes the AWS role by OIDC; registers a task definition revision with the image **digest**; runs `python -m prepzy_check.migrate up` as a one-off ECS task on that revision and requires exit status 0; updates the service and waits until it is stable **on the new revision**; runs `scripts/smoke.sh` against the public URL. If the smoke test fails the service is returned to the previous revision |
| 4 | `production` | Environment `production`: GitHub holds the job until a required reviewer approves. Then the same steps as staging. Runs only after staging succeeded |

Skipping: each deploy job has an `if:` on its variables. With no variables set, steps 1 and 2 run (the
image is published and signed) and steps 3 and 4 are shown as skipped; the workflow is green. Production is
also skipped whenever staging was skipped or failed.

Secrets handling: no long-lived cloud credential exists. Task definitions are written to a private
temporary directory, never echoed, and removed at the end; AWS command output is discarded or reduced to
revision names; gitleaks output is redacted; `make_local_env.py` output is discarded; `smoke.sh` never
prints a password or token.

Migrations are forward-only. The roll-back in step 3 returns the code, not the schema, so every migration
must keep the previous release working: add columns and tables first, remove in a later release.

Verifying a released image:

```
cosign verify ghcr.io/<owner>/<repo>:<tag> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity-regexp '^https://github.com/<owner>/<repo>/\.github/workflows/deploy\.yml@refs/tags/v'
```

## 6. Secrets, variables and environments to create

CI and nightly need nothing. The release pipeline needs:

| Kind | Name | Where | Purpose |
|---|---|---|---|
| Automatic | `GITHUB_TOKEN` | provided by GitHub | Push to GHCR (`packages: write`), open the nightly issue (`issues: write`), cosign keyless (`id-token: write`) |
| Variable | `AWS_REGION` | repository | Region of both ECS clusters |
| Variable | `STAGING_AWS_ROLE_ARN`, `PRODUCTION_AWS_ROLE_ARN` | repository | IAM role assumed through GitHub OIDC |
| Variable | `STAGING_ECS_CLUSTER`, `PRODUCTION_ECS_CLUSTER` | repository | ECS cluster name |
| Variable | `STAGING_ECS_SERVICE`, `PRODUCTION_ECS_SERVICE` | repository | ECS service name |
| Variable | `STAGING_BASE_URL`, `PRODUCTION_BASE_URL` | repository | Public URL the smoke test calls, for example `https://staging.global.prepzy.ai` |
| Variable (optional) | `STAGING_ECS_CONTAINER`, `PRODUCTION_ECS_CONTAINER` | repository | Container name in the task definition; default `app` |
| Secret (optional) | `SMOKE_EMAIL`, `SMOKE_PASSWORD` | environments `staging` and `production` | An existing student account the smoke test signs in with. Without it, on an instance in verify mode, the practice check is skipped |
| Environment | `staging` | repository settings | No reviewers needed |
| Environment | `production` | repository settings | **Required reviewers** (the approval gate); restrict deployment to tags `v*` |

The variables are repository-level (prefixed by environment) so that a job can be skipped before it starts;
environment-level variables are not visible to a job's `if:`.

AWS side, once per account (not created by the workflows):

1. An IAM OIDC provider for `token.actions.githubusercontent.com`.
2. One role per environment whose trust policy allows only this repository and the matching environment
   (`repo:<owner>/<repo>:environment:staging`, `…:environment:production`), with permission for
   `ecs:DescribeServices`, `DescribeTaskDefinition`, `RegisterTaskDefinition`, `RunTask`, `DescribeTasks`,
   `UpdateService`, and `iam:PassRole` on the task and execution roles.
3. An ECS service per environment whose task definition has a container named `app` (the essential
   container), `PREPZY_AUTO_MIGRATE=0`, application secrets from Secrets Manager or Parameter Store, and
   `repositoryCredentials` for GHCR while the package is private.

## 7. Branch protection to enable

On `main` (Settings > Rules > Rulesets):

1. Require a pull request before merging, with at least 1 approval; dismiss stale approvals on new commits.
2. Require status checks to pass, and require branches to be up to date. Required checks:
   `lint and static checks`; `tests (SQLite, Python 3.11)`; `tests (SQLite, Python 3.12)`;
   `tests (SQLite, Python 3.13)`; `tests and migrations (PostgreSQL 16)`; `browser end-to-end (Playwright)`;
   `content audit and release gate`; `image build and compose smoke`.
3. Block force pushes and deletions. Require linear history (optional).
4. Do not allow bypass for administrators.

Tags: a tag ruleset for `v*` restricting creation to maintainers, since a tag starts a release.

Repository settings: Actions > General > Workflow permissions = read-only by default; allow GitHub Actions
to create issues is not needed (the nightly uses `issues: write` explicitly).

Because the release gate is enforced on the push to `main` and not on the pull request, a merge that breaks
checker accuracy turns `main` red after merging. Two ways to close that window, to be chosen by the lead:
run the benchmark on pull requests that touch `src/prepzy_check` or `cartridges` (adds about
9 minutes on 2 cores to those pull requests), or enable a merge queue and add `merge_group` to the CI triggers
with the gate enforced there.

## 8. Flaky-test policy

1. A test that fails without a code change is a defect. Re-running until green is not a fix. Automatic
   retries (`pytest-rerunfailures`) are not installed and must not be added to the blocking jobs.
2. First response, the same day: reproduce by running the test in a loop, alone and after its
   neighbours in the same file, on both engines. Typical causes in this codebase: wall-clock time, shared module state between tests
   in one file, ordering of rows without `ORDER BY` (PostgreSQL), free ports, network.
3. If it cannot be fixed the same day: mark it `@pytest.mark.quarantine`, with a comment holding the issue
   number, the date and an owner. Quarantined tests are excluded from blocking CI by `addopts` in
   `pyproject.toml` and run every night on both engines (`quarantined tests`).
4. Limits: at most 5 quarantined tests at any time; at most 14 days each. After 14 days the test is fixed,
   rewritten at a lower level, or deleted with the scenario recorded as a gap in `SCENARIOS.md`.
5. A quarantined test never covers a release-blocking scenario alone: tests behind rows marked **X** in
   `SCENARIOS.md`, erasure, billing grants and consent gates may not be quarantined; they are fixed or the
   release waits.
6. A nightly failure opens an issue labelled `nightly-failure`; it is triaged within one working day and
   closed when a nightly is green again.

Current state: 0 quarantined tests. The browser tests need no outside host (the app's font is served from
`web/fonts`). One browser test to watch: a CMS sign-in test in `tests/e2e/test_cms_ui.py` failed once in three
local runs of the release candidate and passed on rerun (docs/52 section 2); by rule 2 it is to be reproduced
in a loop when it recurs, not re-run until green.

## 9. Measured coverage

The table below was measured on 10 Nov 2026 with `python -m pytest -q -n 2 --dist loadfile --cov` (SQLite,
Python 3.13) when the suite held 1,325 tests; it has not been re-measured since the CMS screen, AI
configuration, journey and SEO tests were added. The v0.19.1 release run of the complete suite was **1,578 passed,
14 skipped** on SQLite and, on PostgreSQL 16, 1,589 passed and 2 skipped with one failing test that was
corrected and re-run (docs/52 section 2); the SQLite skips are PostgreSQL-only and optional-dependency tests. CI
prints the current total in each `tests (SQLite, …)` job summary.

| Package | Lines | Covered | Line coverage |
|---|---|---|---|
| `src/prepzy_check` (the product: API, checker, CMS, billing, learning) | 21,143 | 19,099 | 90.3% |
| `src/prepzy_global` | 106 | 102 | 96.2% |
| `src/prepzy_english` | 445 | 345 | 77.5% |
| `src/engine` (the maths engine carried over from Prepzy Check v1.0.32; several of its modules are not reached by this product) | 5,406 | 2,673 | 49.4% |
| **Total** | **27,100** | **22,219** | **82.0%** |

Floor enforced in CI: **81.0%** (`.github/coverage-floor.txt`, the measured total minus one point). Raise
it when the total rises by a point; never lower it to make a pull request pass. Line coverage only; branch
coverage is not measured.

Selected modules:

| Module | Line coverage | Note |
|---|---|---|
| `erasure.py` | 100.0% | |
| `sqlcompat.py` | 99.3% | |
| `billing.py` | 95.7% | |
| `cms_auth.py` / `cms_allocation.py` / `cms_content.py` | 94.6% / 93.8% / 86.3% | |
| `ai_cost.py` | 94.4% | |
| `checker.py`, `mocks.py` | 93.6% each | |
| `practice.py` | 89.5% | |
| `migrate.py` | 81.7% | the command-line entry is exercised by CI `postgres`, not by the unit run |
| `db.py` | 41.5% | the PostgreSQL backend is not reached on SQLite; it is exercised by CI `postgres`, whose coverage is not collected |
| `tools.py` | 31.4% | command-line tool; `benchmark`, `content-audit` and `release-audit` run in CI `audit` outside coverage |
| `engine/pipeline/topics.py`, `goal.py`, `mathparse.py`, `scan.py` | 14.5% to 27.1% | engine code paths this product does not reach; the largest block of uncovered lines (about 1,390) |

Reading the number: the product package is at 90%. The total is pulled down by the `engine`
package. Two decisions for the lead: collect coverage in the `postgres` job as well and combine (it would
lift `db.py` and the total by roughly one point), and either cover or retire the unused `engine` modules.

## 10. What has not been verified

| Item | State |
|---|---|
| Workflows on GitHub | Syntax and shell checked locally with `actionlint`; never executed. Third-party actions are referenced by major version (`@v4`, `@v5`, `@v6`, `@v3`, `@v0`); pinning to commit SHAs with Dependabot for `github-actions` is recommended once the first run is green |
| `docker` job and `regression.sh release` Docker step | The compose overlay merges correctly (`docker compose config`); no Docker daemon was available to run it. `!override` and `!reset` need Docker Compose 2.24.4 or later |
| gitleaks and hadolint | Run from pinned container images in CI; not run locally. A first run may report findings that need an allowlist entry or a Dockerfile fix |
| ECS deployment | Not exercised: needs an AWS account and the variables in section 6 |
| Full suite on PostgreSQL | On a local PostgreSQL 16: migrations from empty, replay and schema parity pass; `tests/regression` (13 tests, none skipped) and the mock concurrency test pass. The whole suite on PostgreSQL has not been run on the final merged tree (an earlier run on the CMS core alone had one failure that was not investigated, docs/52 section 2); CI runs it serially because parallel workers against one server are not verified |
| Browser tests | 41 passed, 1 skipped on the build machine (docs/52 section 2); never run on a GitHub runner |

Hooks the application does not have (each would simplify a test; none is built):

| Hook | Why |
|---|---|
| `/healthz` returning the build's git SHA or image digest | Lets the post-deploy smoke test prove the new revision is the one answering; today it prints `release` (the package version) only |
| A supported way to make the practice picker and mock generator deterministic (seed in test mode) | The regression helpers set `sessions.current` and edit `mocks.state` directly to choose the served item |
| A test-mode switch for the CMS content refresh interval | `test_reg_cms_marking` reaches into `cms.extras["content"]._checked` to simulate five seconds passing |
