#!/usr/bin/env bash
# Regression tiers for Prepzy Global (docs/51_TESTING_AND_CICD.md).
#
#   scripts/regression.sh smoke      # <= 2 min: compile, migrations replay, ~10 critical tests, app boot + smoke.sh
#   scripts/regression.sh fast       # test stage 1: lint + pytest -m fast (every push in CI)
#   scripts/regression.sh standard   # test stage 2: lint + pytest -m "fast or standard" (pull requests to main in CI)
#   scripts/regression.sh core       # default; test stage 3 ("nightly"): lint + the whole default suite (SQLite) with
#                                    # coverage = pytest -m "fast or standard or nightly". `nightly` is an alias.
#   scripts/regression.sh full       # core + Postgres suite and schema checks + e2e + content-audit + release-audit small
#   scripts/regression.sh release    # full + benchmark gate (--per-template 150) + docker compose smoke
#
# Every tier prints a summary table and writes reports/regression/<UTC timestamp>-<tier>/ with
#   report.md       the table, timings and the tail of each failing step's log
#   junit.xml       one <testcase> per step (CI test-report viewers read it)
#   <step>.log      full output of each step; pytest steps also write <step>.junit.xml
#
# Environment:
#   PREPZY_TEST_POSTGRES_URL  postgresql://... (full/release run the suite and schema checks on it; SKIP without it)
#   REGRESSION_STRICT=1       a SKIP (missing Postgres, Playwright or Docker) fails the tier instead
#   REGRESSION_WORKERS=N      pytest-xdist workers for the suite steps (default 2 when xdist is installed; the bank,
#                             generation and browser tests have crashed workers on memory at higher counts)
#   REGRESSION_COV_FAIL_UNDER coverage floor for core (default: from .github/coverage-floor.txt when present)
#   PYTHON                    interpreter (default python3)
set -uo pipefail

TIER="${1:-core}"
[[ "$TIER" == nightly ]] && TIER=core
case "$TIER" in smoke|fast|standard|core|full|release) ;; -h|--help) sed -n '2,24p' "$0"; exit 0 ;;
  *) echo "usage: scripts/regression.sh [smoke|fast|standard|core|nightly|full|release]" >&2; exit 2 ;; esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 2
PY="${PYTHON:-python3}"
export PYTHONPATH="$ROOT/src:$ROOT${PYTHONPATH:+:$PYTHONPATH}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$ROOT/reports/regression/$STAMP-$TIER"
mkdir -p "$OUT"
STEPS="$OUT/steps.tsv"
: > "$STEPS"
STRICT="${REGRESSION_STRICT:-0}"
T0=$(date +%s)

XDIST=()
if "$PY" -c "import xdist" 2>/dev/null; then
  XDIST=(-n "${REGRESSION_WORKERS:-2}" --dist loadfile)
fi
HAVE_COV=0; "$PY" -c "import pytest_cov" 2>/dev/null && HAVE_COV=1

# step NAME CMD... : run, time, record PASS/FAIL; output to $OUT/NAME.log
step() {
  local name="$1"; shift
  local start end rc
  printf '>> %-28s ' "$name"
  start=$(date +%s.%N)
  ( "$@" ) > "$OUT/$name.log" 2>&1
  rc=$?
  end=$(date +%s.%N)
  local secs; secs=$(awk -v a="$start" -v b="$end" 'BEGIN{printf "%.1f", b-a}')
  local status=PASS; (( rc != 0 )) && status=FAIL
  printf '%s %6ss\n' "$status" "$secs"
  printf '%s\t%s\t%s\t%s\n' "$name" "$status" "$secs" "$(summary_of "$name")" >> "$STEPS"
  return 0
}
skip() {   # skip NAME REASON
  local status=SKIP; [[ "$STRICT" == 1 ]] && status=FAIL
  printf '>> %-28s %s (%s)\n' "$1" "$status" "$2"
  printf '%s\t%s\t0\t%s\n' "$1" "$status" "$2" >> "$STEPS"
}
summary_of() {    # the pytest result line, or the last non-empty line of the log
  local f="$OUT/$1.log"
  local line; line=$(grep -E '^(=+ )?[0-9]+ (passed|failed)|^[0-9]+ (passed|failed|error)|(passed|failed).* in [0-9.]+s' "$f" | tail -1)
  [[ -z "$line" ]] && line=$(grep -v '^\s*$' "$f" | tail -1)
  [[ -z "$line" ]] && line="ok"
  echo "$line" | sed 's/=//g; s/^ *//; s/\t/ /g' | cut -c1-140
}
pytest_step() {   # pytest_step NAME [pytest args...]  (always on SQLite unless the args say otherwise)
  local name="$1"; shift
  step "$name" env -u PREPZY_TEST_POSTGRES_URL -u DATABASE_URL "$PY" -m pytest -q -p no:cacheprovider --junitxml="$OUT/$name.junit.xml" "$@"
}

# ------------------------------------------------------------------------------------------- tiers
SMOKE_TESTS=(
  "tests/test_migrations.py::test_fresh_store_records_every_migration_once"
  "tests/test_checker.py::test_the_briefs_jacket_example_end_to_end"
  "tests/test_learning_api.py::test_journey_from_checker_mistake_to_review_due"
  "tests/test_erasure.py::test_every_student_keyed_table_is_covered_by_erasure"
  "tests/test_observability.py::test_readyz_fails_while_a_migration_is_pending"
  "tests/test_security.py::test_baseline_headers_everywhere"
  "tests/test_v18_billing_async.py::test_completed_paid_grants_once"
  "tests/test_v19_cms_content.py::test_a_published_edit_is_graded_with_its_new_key"
  "tests/test_v19_cms_auth.py::test_password_lockout_per_email_returns_429_with_retry_after"
  "tests/regression/test_reg_cms_marking.py::test_published_rekey_is_used_by_practice_mocks_checker_and_browser"
  "tests/regression/test_reg_pulled_items.py::test_pulled_items_never_appear_on_any_serving_path"
)

app_boot() {     # start the app on a free port with a throw-away SQLite file, then scripts/smoke.sh
  local port db pid rc
  port=$("$PY" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
  db="$(mktemp -d)/boot.db"
  PREPZY_DB="$db" PREPZY_AUTH_SECRET="regression-boot-secret-$(date +%s)-0123456789abcdef" \
    PROFILE_SECRET="regression-profile-secret-0123456789abcdef" PREPZY_SIGNUP_MODE=instant \
    "$PY" -m uvicorn prepzy_check.api:app --host 127.0.0.1 --port "$port" --log-level warning &
  pid=$!
  SMOKE_TIMEOUT=60 bash "$ROOT/scripts/smoke.sh" "http://127.0.0.1:$port"
  rc=$?
  kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
  return $rc
}

eval_exec_ban() {   # builtin eval()/exec() only: `poly.eval(x)` and `def exec(` are not calls of the builtins
  if grep -RnE '(^|[^.[:alnum:]_])(eval|exec)[[:space:]]*\(' src --include='*.py' | grep -vE '^[^:]+:[0-9]+:[[:space:]]*(#|def )'; then
    echo "eval()/exec() found in src (see above)"; return 1
  fi
  echo "no eval()/exec() in src"
}

tier_smoke() {
  step compile "$PY" -m compileall -q src tests scripts
  step eval-exec-ban eval_exec_ban
  step migrations-sqlite env -u DATABASE_URL -u PREPZY_TEST_POSTGRES_URL "$PY" scripts/migration_check.py replay
  pytest_step critical-tests -m "not e2e" "${SMOKE_TESTS[@]}"
  step app-boot app_boot
}

lint() {
  if "$PY" -m ruff --version >/dev/null 2>&1; then "$PY" -m ruff check src tests scripts
  elif command -v ruff >/dev/null; then ruff check src tests scripts
  else echo "ruff not installed: pip install -e '.[ci]'"; return 1; fi
}

stage_suite() {   # stage_suite NAME "marker expression": one stage of the suite on SQLite, lint and compile first
  step compile "$PY" -m compileall -q src tests scripts
  step lint lint
  step eval-exec-ban eval_exec_ban
  step stages-check "$PY" scripts/test_stages.py --check
  step "suite-$1" env -u PREPZY_TEST_POSTGRES_URL -u DATABASE_URL "$PY" -m pytest -q -p no:cacheprovider \
    --junitxml="$OUT/suite-$1.junit.xml" -m "$2" "${XDIST[@]}" --durations=25
}
tier_fast() { stage_suite fast "fast"; }
tier_standard() { stage_suite standard "fast or standard"; }

tier_core() {
  step compile "$PY" -m compileall -q src tests scripts
  step lint lint
  step eval-exec-ban eval_exec_ban
  step stages-check "$PY" scripts/test_stages.py --check
  local cov=()
  if (( HAVE_COV )); then
    local floor="${REGRESSION_COV_FAIL_UNDER:-}"
    [[ -z "$floor" && -f .github/coverage-floor.txt ]] && floor="$(tr -d '[:space:]' < .github/coverage-floor.txt)"
    cov=(--cov --cov-report=term:skip-covered --cov-report="xml:$OUT/coverage.xml")
    [[ -n "$floor" ]] && cov+=(--cov-fail-under="$floor")
  fi
  # the suite runs on SQLite here even when PREPZY_TEST_POSTGRES_URL is exported (full runs Postgres separately)
  step suite-sqlite env -u PREPZY_TEST_POSTGRES_URL -u DATABASE_URL "$PY" -m pytest -q -p no:cacheprovider \
    --junitxml="$OUT/suite-sqlite.junit.xml" "${XDIST[@]}" "${cov[@]}" --durations=0
}

pg_suite() { PREPZY_TEST_POSTGRES_URL="$PG" "$PY" -m pytest -q -p no:cacheprovider "${XDIST[@]}" \
  --junitxml="$OUT/suite-postgres.junit.xml"; }

tier_full() {
  tier_core
  PG="${PREPZY_TEST_POSTGRES_URL:-}"
  if [[ -n "$PG" ]]; then
    step suite-postgres pg_suite
    step migrations-postgres "$PY" scripts/migration_check.py replay --url "$PG"
    step schema-parity "$PY" scripts/migration_check.py parity --url "$PG"
  else
    skip suite-postgres "PREPZY_TEST_POSTGRES_URL not set"
  fi
  if "$PY" -c "from playwright.sync_api import sync_playwright as sp
with sp() as p: p.chromium.launch().close()" >/dev/null 2>&1; then
    pytest_step e2e -m e2e tests/e2e
  else
    skip e2e "playwright + chromium not installed (pip install -e '.[e2e]' && playwright install chromium)"
  fi
  step content-audit "$PY" -m prepzy_check.tools content-audit
  step release-audit-small "$PY" -m prepzy_check.tools release-audit --per-template 2 --seed 7 --out "$OUT/release-audit"
}

docker_smoke() {  # build the image, start db + mail + migrate + app with compose, run smoke.sh (verify-mode sign-up via Mailpit)
  local project="prepzyreg$$" rc compose
  "$PY" scripts/make_local_env.py --out .env.ci --force >/dev/null || return 1
  compose=(docker compose -p "$project" --env-file .env.ci -f docker-compose.yml -f docker-compose.ci.yml)
  "${compose[@]}" up -d --build db mail app
  rc=$?
  if (( rc == 0 )); then
    SMOKE_TIMEOUT=180 MAILPIT_URL=http://127.0.0.1:8025 bash scripts/smoke.sh http://127.0.0.1:8000; rc=$?
  fi
  "${compose[@]}" ps -a
  (( rc != 0 )) && "${compose[@]}" logs --no-color migrate app | tail -80
  "${compose[@]}" down -v --remove-orphans >/dev/null 2>&1
  rm -f .env.ci
  return $rc
}

tier_release() {
  tier_full
  step benchmark-150 "$PY" -m prepzy_check.tools benchmark --per-template 150 --out "$OUT/benchmark"
  if command -v docker >/dev/null && docker info >/dev/null 2>&1; then
    step docker-smoke docker_smoke
  else
    skip docker-smoke "docker daemon not available"
  fi
}

echo "regression tier: $TIER -> ${OUT#$ROOT/}"
"tier_$TIER"
TOTAL=$(( $(date +%s) - T0 ))

# ------------------------------------------------------------------------------------------- reports
"$PY" - "$STEPS" "$OUT" "$TIER" "$TOTAL" <<'PYEOF'
import sys, html
from pathlib import Path
steps_file, out, tier, total = sys.argv[1], Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
rows = [l.rstrip("\n").split("\t") for l in Path(steps_file).read_text().splitlines() if l.strip()]
fails = [r for r in rows if r[1] == "FAIL"]
w = max([len(r[0]) for r in rows] + [4])
table = [f"| {'step':<{w}} | result | seconds | summary |", f"|{'-' * (w + 2)}|--------|---------|---------|"]
table += [f"| {r[0]:<{w}} | {r[1]:<6} | {float(r[2]):>7.1f} | {r[3].replace('|', '/')} |" for r in rows]
verdict = "FAILED" if fails else "PASSED"
md = [f"# Regression {tier}: {verdict}", "", f"Total {total} s, {len(rows)} steps, {len(fails)} failed.", "", *table, ""]
for r in fails:
    log = out / f"{r[0]}.log"
    tail = log.read_text(errors="replace").splitlines()[-40:] if log.exists() else []
    md += [f"## {r[0]} (last 40 lines of {log.name})", "", "```", *tail, "```", ""]
(out / "report.md").write_text("\n".join(md))
cases = []
for r in rows:
    body = ""
    if r[1] == "FAIL":
        body = f'<failure message="{html.escape(r[3], quote=True)}"/>'
    elif r[1] == "SKIP":
        body = f'<skipped message="{html.escape(r[3], quote=True)}"/>'
    cases.append(f'  <testcase classname="regression.{tier}" name="{html.escape(r[0])}" time="{r[2]}">{body}</testcase>')
skips = sum(r[1] == "SKIP" for r in rows)
(out / "junit.xml").write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    f'<testsuite name="regression-{tier}" tests="{len(rows)}" failures="{len(fails)}" skipped="{skips}" time="{total}">\n'
    + "\n".join(cases) + "\n</testsuite>\n")
print()
print("\n".join(table))
print(f"\nregression {tier}: {verdict} in {total} s  (report: {out}/report.md)")
sys.exit(1 if fails else 0)
PYEOF
