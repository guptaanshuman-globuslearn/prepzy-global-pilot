#!/usr/bin/env bash
# Post-deploy smoke test for a running Prepzy instance (docs/51).
#
#   scripts/smoke.sh http://localhost:8000
#   MAILPIT_URL=http://localhost:8025 scripts/smoke.sh http://localhost:8000      # verify-mode sign-up via the mail catcher
#   SMOKE_EMAIL=... SMOKE_PASSWORD=... scripts/smoke.sh https://staging.example    # verify mode, no mail access
#
# Checks: /healthz, /readyz (database, schema, retention), security headers, a student session (sign-in with
# a pre-provisioned smoke account when one is given; otherwise sign-up in instant mode, or in verify mode
# finished through Mailpit), one practice answer, the
# admin page and the CMS sign-in endpoint. Exits non-zero when any check fails and prints a summary table.
# Never prints passwords or tokens. Needs bash, curl and python3.
#
# Environment:
#   SMOKE_TIMEOUT    seconds to wait for /healthz to answer 200 first (default 90)
#   SMOKE_EXAM       cartridge used for the practice answer (default sat_math)
#   MAILPIT_URL      base URL of a Mailpit API; finishes a verify-mode sign-up from the e-mailed link
#   SMOKE_EMAIL / SMOKE_PASSWORD   existing account to sign in with instead of signing up (staging, production)
#   SMOKE_REQUIRE_PRACTICE=0       allow a verify-mode deployment without the two above (practice is skipped)
set -euo pipefail

BASE="${1:-${BASE_URL:-}}"
if [[ -z "$BASE" ]]; then
  echo "usage: scripts/smoke.sh BASE_URL" >&2
  exit 2
fi
BASE="${BASE%/}"
TIMEOUT="${SMOKE_TIMEOUT:-90}"
EXAM="${SMOKE_EXAM:-sat_math}"
REQUIRE_PRACTICE="${SMOKE_REQUIRE_PRACTICE:-1}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

declare -a NAMES=() RESULTS=() DETAILS=()
FAILED=0
record() {             # record NAME PASS|FAIL|SKIP DETAIL
  NAMES+=("$1"); RESULTS+=("$2"); DETAILS+=("$3")
  [[ "$2" == FAIL ]] && FAILED=1
  printf '%-22s %-5s %s\n' "$1" "$2" "$3"
}

# http METHOD PATH [JSON_BODY] [extra curl args...] -> status code on stdout, body in $TMP/body, headers in $TMP/headers
http() {
  local method="$1" path="$2" body="${3:-}"
  shift 3 || shift $#
  local args=(-sS -o "$TMP/body" -D "$TMP/headers" -w '%{http_code}' --max-time 20 -X "$method")
  if [[ -n "$body" ]]; then
    args+=(-H 'Content-Type: application/json' --data-binary "$body")
  fi
  curl "${args[@]}" "$@" "$BASE$path" 2>/dev/null || echo "000"
}
json() {               # json EXPR  -> evaluates EXPR on the parsed body `d` (python), prints the result
  python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print($1)" "$TMP/body" 2>/dev/null || true
}

echo "smoke: $BASE"
# ------------------------------------------------------------------------------ liveness (with wait)
deadline=$(( $(date +%s) + TIMEOUT ))
code=000
while (( $(date +%s) < deadline )); do
  code=$(http GET /healthz)
  [[ "$code" == 200 ]] && break
  sleep 2
done
if [[ "$code" == 200 && "$(json 'd["status"]')" == ok ]]; then
  record healthz PASS "release=$(json 'd.get("release","?")')"
else
  record healthz FAIL "status $code after ${TIMEOUT}s"
  echo "the app never became healthy; skipping the rest" >&2
  exit 1
fi

# ------------------------------------------------------------------------------ readiness
code=$(http GET /readyz)
if [[ "$code" == 200 ]]; then
  record readyz PASS "$(json '",".join(sorted(d["checks"]))')"
else
  record readyz FAIL "status $code: $(json 'json.dumps(d.get("checks"))' | cut -c1-200)"
fi

# ------------------------------------------------------------------------------ security headers on the app shell
code=$(http GET /)
hdrs="$(tr 'A-Z' 'a-z' < "$TMP/headers")"
missing=""
for h in "x-content-type-options: nosniff" "content-security-policy:"; do
  grep -q "^$h" <<<"$hdrs" || missing+="${h%%:*} "
done
if [[ "$code" == 200 && -z "$missing" ]]; then
  record app-shell PASS "200 with nosniff and CSP"
else
  record app-shell FAIL "status $code missing: ${missing:-none}"
fi

# ------------------------------------------------------------------------------ sign-up -> token
TOKEN=""
VERIFY_ONLY=0
email="smoke-$(date +%s)-$RANDOM@example.com"
password="Smoke-$(python3 -c 'import secrets; print(secrets.token_hex(12))')"
body=$(python3 -c 'import json,sys; print(json.dumps({"email": sys.argv[1], "password": sys.argv[2], "name": "Smoke",
  "country": "US", "exam": sys.argv[3], "birth_year": 1995, "accept_terms": True}))' "$email" "$password" "$EXAM")
if [[ -n "${SMOKE_EMAIL:-}" && -n "${SMOKE_PASSWORD:-}" ]]; then
  # a pre-provisioned smoke account: no new account (and no verification e-mail) on every deployment
  body=$(python3 -c 'import json,sys; print(json.dumps({"email": sys.argv[1], "password": sys.argv[2]}))' \
    "$SMOKE_EMAIL" "$SMOKE_PASSWORD")
  code=$(http POST /v1/auth/signin "$body")
  TOKEN="$(json 'd.get("token","")')"
  [[ "$code" == 200 && -n "$TOKEN" ]] && record signin PASS "smoke account" || record signin FAIL "status $code"
  code=skip
else
  code=$(http POST /v1/auth/signup "$body")
fi
if [[ "$code" == skip ]]; then
  :
elif [[ "$code" == 200 ]]; then
  TOKEN="$(json 'd["token"]')"
  [[ -n "$TOKEN" ]] && record signup PASS "instant mode" || record signup FAIL "200 without a token"
elif [[ "$code" == 202 ]]; then
  if [[ -n "${MAILPIT_URL:-}" ]]; then
    vtoken=""
    for _ in $(seq 1 15); do
      vtoken=$(curl -sS --max-time 10 "${MAILPIT_URL%/}/api/v1/search?query=to:%22$email%22" 2>/dev/null |
        python3 -c 'import json,sys,urllib.request
d=json.load(sys.stdin); ms=d.get("messages") or []
if ms:
    m=json.load(urllib.request.urlopen(sys.argv[1]+"/api/v1/message/"+ms[0]["ID"], timeout=10))
    import re; t=re.search(r"#verify/([A-Za-z0-9_\-]+)", m.get("Text","")); print(t.group(1) if t else "")' \
        "${MAILPIT_URL%/}" 2>/dev/null || true)
      [[ -n "$vtoken" ]] && break
      sleep 1
    done
    if [[ -n "$vtoken" ]]; then
      code=$(http POST /v1/auth/verify-email "{\"token\": \"$vtoken\"}")
      TOKEN="$(json 'd.get("token","")')"
      [[ "$code" == 200 && -n "$TOKEN" ]] && record signup PASS "verify mode, link from Mailpit" \
        || record signup FAIL "verify-email answered $code"
    else
      record signup FAIL "202 but no verification mail reached Mailpit"
    fi
  else
    record signup PASS "verify mode (202); no Mailpit or smoke account"
    VERIFY_ONLY=1
  fi
else
  record signup FAIL "status $code: $(json 'd.get("detail")' | cut -c1-160)"
fi

# ------------------------------------------------------------------------------ one practice answer
if [[ -n "$TOKEN" ]]; then
  auth=(-H "Authorization: Bearer $TOKEN")
  code=$(http POST /v1/practice/sessions "{\"cartridge\": \"$EXAM\", \"mode\": \"adaptive\", \"length\": 3}" "${auth[@]}")
  sid="$(json 'd["session_id"]')"
  if [[ "$code" == 200 && -n "$sid" ]]; then
    code=$(http GET "/v1/practice/sessions/$sid/next" "" "${auth[@]}")
    item="$(json 'd["item"]["id"]')"
    resp="$(json '(sorted((d["item"].get("choices") or {}).keys()) or ["1"])[0]')"
    if [[ "$code" == 200 && -n "$item" ]]; then
      body=$(python3 -c 'import json,sys; print(json.dumps({"item_id": sys.argv[1], "response": sys.argv[2], "seconds": 12}))' "$item" "$resp")
      code=$(http POST "/v1/practice/sessions/$sid/answer" "$body" "${auth[@]}")
      if [[ "$code" == 200 && "$(json '"correct" in d')" == True ]]; then
        record practice-answer PASS "$EXAM item marked (correct=$(json 'd["correct"]'))"
      else
        record practice-answer FAIL "answer status $code"
      fi
    else
      record practice-answer FAIL "next item status $code"
    fi
  else
    record practice-answer FAIL "start session status $code"
  fi
elif (( VERIFY_ONLY )) && [[ "$REQUIRE_PRACTICE" == 1 ]]; then
  record practice-answer FAIL "no session token: set MAILPIT_URL or SMOKE_EMAIL/SMOKE_PASSWORD (or SMOKE_REQUIRE_PRACTICE=0)"
else
  record practice-answer SKIP "no session token (sign-up step failed or was not finished)"
fi

# ------------------------------------------------------------------------------ admin page and CMS sign-in
code=$(http GET /admin)
[[ "$code" == 200 ]] && record admin-page PASS "200" || record admin-page FAIL "status $code"
code=$(http GET /cms)
if [[ "$code" == 200 ]]; then
  record cms-page PASS "/cms 200"
else
  record cms-page SKIP "/cms answered $code (CMS UI not served at /cms in this build)"
fi
code=$(http POST /v1/cms/auth/sign-in '{"email": "nobody@example.com", "password": "not-a-real-password-1"}')
# a wrong password must be refused (401) or throttled (429); 404 means the CMS is not mounted, 5xx is broken
if [[ "$code" == 401 || "$code" == 429 ]]; then
  record cms-sign-in PASS "wrong password refused ($code)"
else
  record cms-sign-in FAIL "status $code"
fi

echo
printf '| %-20s | %-6s | %s\n' check result detail
printf '|%s|%s|%s\n' "----------------------" "--------" "------"
for i in "${!NAMES[@]}"; do
  printf '| %-20s | %-6s | %s\n' "${NAMES[$i]}" "${RESULTS[$i]}" "${DETAILS[$i]}"
done
if (( FAILED )); then
  echo "smoke: FAILED" >&2
  exit 1
fi
echo "smoke: OK"
