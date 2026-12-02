# Developer handover: host the pilot (30 Nov 2026, updated 1 Dec)

> **Start with `docs/PILOT_PACK_2026-12-01.md`** (the one pilot document: purpose, build, go-live, how the pilot runs, success rules).
>
> **Completed build (1 Dec 2026): tag `pilot-release-2026-12-02` on `main`.** Use the single final
> `prepzy-global-PILOT-RELEASE-20261202-<sha>` zip or bundle from Arun. Every freeze-brief item is in it (D43). From here only
> owner-approved changes go in. Still open: `docs/PILOT_PROGRESS.md` ("Known issues at freeze"). The pilot is run
> in-house (D40) with an open site and no password (D41); sections 1 and 5 say what that changes.

You are hosting Prepzy Global for the **pilot**, on the web first: open sign-up with a confirmed email, no site password (D41). This page is the order to
follow. The detailed runbook is `docs/HOSTING_DIGITALOCEAN.md` (path A: one Droplet plus managed PostgreSQL in BLR1,
about US$44 a month). Where this page and older documents disagree, this page wins.

## 1. What you received
- The code as a git repository: `main` branch, history starts at the 20 Nov build (df826042) and adds the pilot fixes
  listed in `docs/PILOT_PROGRESS.md`. Clone the bundle with `git clone prepzy-global-<date>.bundle prepzy-global`,
  or unzip the zip export.
- No secrets. Keys live only in the server's `.env` (chmod 600) and never in git.
- **Keys (owner decision D42, 1 Dec 2026): the OpenAI and Mathpix keys will not be rotated.** Use the existing keys
  as they are. Be aware: they were pasted into chat sessions on 13 and 30 Nov, so treat them as exposed. That is the
  owner's accepted risk. Your job is to limit the damage if they are misused: set a monthly spend limit and usage
  alerts in the OpenAI and Mathpix dashboards (keep them close to the app's own caps), keep the keys only in the
  server's `.env` (chmod 600), and tell Arun at once if provider usage does not match the app's AI cost page. Ask
  Arun for the keys through a password manager, never chat or email.

## 2. Run it locally first (10 minutes)
```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.lock && .venv/bin/pip install -e ".[ci,postgres,e2e]"
PYTHONPATH=src .venv/bin/uvicorn prepzy_check.api:app --port 8000      # keyless, SQLite under .data/
PYTHON=.venv/bin/python bash scripts/regression.sh fast                 # expect about 2,120 passed
PYTHONPATH=src .venv/bin/python -m pytest -q -m e2e -n 6 tests/e2e/      # browser tests: about 193 passed, 2 skipped
```
Browser tests need `.venv/bin/python -m playwright install chromium`; the markdown tests need Node (`brew install node`
or the distro package). Expected at the freeze (all explained in `docs/PILOT_PROGRESS.md`, "Known issues at freeze"):
lint findings that predate this work. On the frozen code the fast tier otherwise passes; under heavy parallel load a
few browser and mail tests can time out and pass when run alone. They do not affect students. Anything else failing is new: tell Arun before hosting.

**Gate you run on the server (not possible on Arun's Mac):** `scripts/regression.sh full` with
`PREPZY_TEST_POSTGRES_URL` set (Linux plus PostgreSQL), and `python -m prepzy_check.config check` clean with the real
`.env` (clean means it prints "ready for production" and exits 0; while any problem remains it lists it and exits 1).
Database migrations up to `0039` run with the usual `migrate` step below; nothing manual.
`.env` (clean means it prints "ready for production" and exits 0; while any problem remains it lists it and exits 1). Database migrations up to `0035` run with the usual `migrate` step below; nothing manual.

## 3. Host it (DigitalOcean path A)
Follow `docs/HOSTING_DIGITALOCEAN.md` steps 1 to 11, with these corrections:

| Setting | Value |
|---|---|
| Domain | `app.global.prepzy.ai` (the doc uses `app.prepzy.example`) |
| `DATABASE_URL` | the managed database's **app user** URL with `?sslmode=require` (port 25060) |
| `PREPZY_TRUSTED_PROXIES` | `172.16.0.0/12` (Caddy on the host reaches the app container through the Docker bridge). Test from two networks that rate limits see two addresses. |
| Mail | DigitalOcean blocks outbound 25, 465 and 587. Use the provider's alternate port (SES: 2587). Without working mail nobody can sign up (email verification is on in production). |
| Mathpix | `PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY` (not `MATHPIX_*`; the app ignores those). |
| OpenAI | `OPENAI_API_KEY`, `PREPZY_LLM=openai`, `PREPZY_LLM_MODEL` as in `.env.example`. |
| Handwriting | `PREPZY_TRANSCRIPTION_V2=0` for the very first deploy; then section 4 turns it on. |
| Website chat | `PREPZY_SITE_CHAT_ENABLED=0` |
| Alerts | `PREPZY_ALERT_EMAIL=suneesh.co@globuslearn.com` (owner decision D32) |
| Spend caps | `PREPZY_AI_DAILY_CAP_USD` and `PREPZY_AI_MONTHLY_CAP_USD` (ask Arun; defaults 25 and 500) |

Start the `.env` from `.env.example`, then run `python -m prepzy_check.config check` until it is clean (it prints
"ready for production" and exits 0; while any problem remains it lists it and exits 1). Then
`docker compose run --rm --no-deps migrate`, then `docker compose up -d --no-deps app scheduler` (never the `db` or
`mail` containers on the host). Smoke: `/healthz`, `/readyz`, `scripts/regression.sh smoke`, and
`python scripts/verify_providers.py` (must print PASS for OpenAI and Mathpix).

**Open access, no site password (owner decision D41, 1 Dec 2026).** The pilot has no password for anyone: do not
add Caddy `basic_auth`. Plain Caddy block:
```
app.global.prepzy.ai {
    encode zstd gzip
    reverse_proxy 127.0.0.1:8000
}
```
There is no invite system, so anyone with the address can sign up. What protects the pilot: sign-up needs a confirmed
email (`PREPZY_SIGNUP_MODE` stays `verify`, the production default; never `instant`), sign-up limits per network,
the per-student AI budgets and the daily and monthly AI caps (`PREPZY_AI_DAILY_CAP_USD`,
`PREPZY_AI_MONTHLY_CAP_USD`; spending stops at the cap), AI features off for minors without guardian consent, and
staff accounts with a second factor. Watch sign-ups and AI cost in the CMS daily (section 4b).

**Staff.** Create the first CMS admin on the server (`python -m prepzy_check.cms_admin create-admin ...`), sign in at
`/cms`, enrol the authenticator app, then create a **second** staff account (Content lead). The CMS needs two people
for any approval. Never set `PREPZY_CMS_DEV_LOGIN` on the server (start-up refuses it in production).

**Backups.** Nightly `pg_dump` to Spaces as in step 10, and do **one restore drill** before inviting students.

## 4. Pilot features ON (owner instruction, 30 Nov 2026)
Arun wants handwriting (photo and writing pad, finger or stylus), voice, the tutor try and cost monitoring on for
the pilot, all on OpenAI `gpt-6-luna`. Do this after the first deploy works:
1. In `.env`: `PREPZY_LLM=openai`, `PREPZY_LLM_MODEL=gpt-6-luna`, `PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna`,
   `OPENAI_API_KEY`, `PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY` (the existing keys; not rotated, D42).
2. Run `docker compose run --rm --no-deps app python scripts/pilot_enable.py` (dry run), then add `--apply`. It raises
   the `transcription_v2` flag 5% -> 25% -> 100% (automatic pause still active) and switches on the tutor try
   (`tutor_trial.enabled`), audited as `pilot-setup`.
3. Set `PREPZY_TRANSCRIPTION_V2=1` in `.env` and restart `app`. Run `scripts/verify_providers.py`: both PASS.
4. Check as a test student: Check my working shows **Write on screen, Photo, Type**; the pad accepts finger and
   stylus; "Speak a line" adds a spoken step to typed working; the tutor try appears after a wrong answer.
To stop handwriting at once: CMS > Feature flags > row `transcription_v2` > tick "Paused" > Save. Costs: CMS > Pilot monitor (per
student) and Control room (totals); daily and monthly caps are `PREPZY_AI_DAILY_CAP_USD` / `_MONTHLY_CAP_USD`.
Every AI feature needs the student to be cleared (adults, or minors with guardian consent, section 4a).

**Reviews-due email (B4).** Nothing to switch on: the `scheduler` service runs `review-reminder-email`
(`python -m prepzy_check.review_reminders`) with the other daily jobs (from 02:00 UTC, `--hour` to change). It needs
working SMTP (`PREPZY_SMTP_HOST`), `PREPZY_AUTH_SECRET` and `PREPZY_PUBLIC_URL`. Each verified student with a review,
transfer or retention check due gets at most one short email per UTC day, with a stop link; default on for adults,
off for possible minors and unknown ages (`GET/PUT /v1/me/review-reminders`). To try it now:
`docker compose run --rm --no-deps app python -m prepzy_check.review_reminders` (a second run the same day sends
nothing). To stop it for everyone: `PREPZY_REVIEW_REMINDER_EMAIL=0` in `.env`, restart `scheduler`.

## 4a. Students aged 13 to 17 in the pilot
Parents sign the pilot consent form when the student is invited. The Owner then opens `/cms` > **Pilot consent** and
records it (student email, guardian name and email, where the signed form is kept). This turns on the same AI
features as the email approval, is written to the audit log, and only the Owner role can do it. It never applies to
under-13s. Keep the signed forms somewhere safe (they are the legal record). Without a recorded consent, a minor can
still check typed working on bank questions: that path uses code only, no outside AI.

## 4c. Keeping handwritten pages (D45, 2 Dec 2026)
Adults may tick "Keep my handwritten pages for 12 months…" on Check my working (handwriting) or in Settings; it is never pre-ticked and never shown to possible minors. Their uploads made while it is on are kept 12 months instead of 30 days (migration 0039); withdrawing deletes those past 30 days at the next retention run. The Owner downloads them from `/cms` > **Handwriting images** (a ZIP with a pseudonymous manifest, no name or email; every export is in the audit log). Keep exported ZIPs off personal devices and delete them when done.

## 4b. Watching the pilot
`/cms` > **Pilot monitor** lists every student who signed up in the chosen window with their activity. Owner and
Support roles can open it; each view is audited. Check verdicts are kept for one day only, so look at it daily.

## 5. Before inviting students
- [ ] `verify_providers.py` PASS with the existing keys (no rotation, D42); provider spend limits and alerts set
- [ ] Mail delivers end to end (sign up a test account and open the link; also try "Send the link again"). Without
      mail nobody can sign up.
- [ ] Two staff accounts with second factor
- [ ] One backup restored successfully
- [ ] Uptime check on `/healthz`
- [ ] No site password (D41): Caddy has no `basic_auth`; `PREPZY_SIGNUP_MODE` is `verify`; AI caps set
- [ ] Real-device test, about 30 minutes: iPad with Pencil, an Android phone with a stylus, an iPhone camera. On each:
      write on screen, scroll the pad with a finger (pad set to "Finger: scroll"), erase, submit, get a diagnosis, then
      beat the mistake on a twin question. Note anything that fails for Arun.
- [ ] Legal: Arun's one-line written and dated risk acceptance (replaces counsel sign-off for the in-house pilot).
      Adults only if possible; a tester aged 13 to 17 needs the recorded guardian consent (section 4a) before AI
      features work.

## 6. Plain-language explanations
Approved rewrites live in `cartridges/<exam>/review/explanations_plain.jsonl` and are display only. To show the
original verified solutions instead, set `PREPZY_PLAIN_EXPLANATIONS=0` and restart `app`.

## 7. Known open items
"Known issues at freeze" in `docs/PILOT_PROGRESS.md` lists everything not finished at the freeze, including the
decisions assumed on Aitemir's questions 3 and 4 (D40). Daily during the first week, in `/cms`: Pilot monitor
("Says wrong" reports = false-wrong signal, target zero), Pilot metrics (handwriting friction, outcomes by input mode,
the mistake-fixing loop) and AI cost per student against the caps.

## 8. Monitoring (backlog section 9, 1 Dec 2026)
Internal checks, no model calls. Each exits non-zero (or answers non-200) when it finds a problem; point the
scheduler or uptime monitor's alert at that.

- **Checker golden set, every deploy.** `PYTHONPATH=src python scripts/golden_check.py` (also `tests/test_golden_set.py`,
  standard CI stage). Fixture `tests/golden/checker_golden.jsonl` (set version 1): the bank's own solutions as right
  working, trap answers and trap values as wrong working, on verified SAT, GRE and GMAT items. Must show 0 wrong
  verdicts, 0 false alarms, 0 abstained, 0 stale. A confirmed "this verdict looks wrong" report becomes a permanent
  case: put only the maths lines in a file, then `scripts/golden_check.py add --cartridge ... --question ...
  --expect correct|incorrect [--first-wrong-line N] --working-file f.txt --note "..."` and commit it with the fix.
  After a bank change, `scripts/golden_check.py build` regenerates the generated part (reported cases are kept);
  review the diff. Caveat: this shows consistency on generated working on the verified bank, not accuracy on real
  students.
- **Canary, hourly.** `GET /canary` with `Authorization: Bearer $PREPZY_METRICS_TOKEN` (404 when the token is unset,
  401 without it) checks one fixed bank question per open exam as typed working, code only: the bank solution must
  be "correct" and a trap answer "incorrect". 200 when all pass, 503 otherwise. Point the uptime monitor at it with
  the header, or cron `python3 scripts/canary.py --url https://app.global.prepzy.ai` hourly (exit 1 = wrong verdict,
  2 = server not reachable). Questions are in `src/prepzy_check/canary.py` (`CANARY`).
- **Content health, weekly (Monday).** `PYTHONPATH=src python scripts/content_health.py --out reports/content_health.md`
  (read-only; `--url`, `--days`, `--json`). Lists open-exam items with an odd correct rate (under 20% or over 98%),
  a median time over 2.5x the exam's pace, or 5+ distinct students reporting "this verdict looks wrong" / an answer
  problem. Adults only, groups under 5 hidden (`analytics.MIN_CELL`), no student ids, notes or working. Staff open
  each flagged item in the CMS.
- **Backup restore check, weekly (Sunday, after the nightly dump).** Create once a scratch database whose name
  contains `scratch` or `restore` (e.g. `prepzy_restore_scratch` on the managed cluster, its own user, password in
  `~/.pgpass`). Then, with the dump fetched from Spaces into `/srv/backups`:
  `docker run --rm -v /srv/backups:/b -v /srv/prepzy:/app -w /app <app image> python scripts/restore_check.py
  --dump-dir /b --scratch-url postgresql://restore_user@<db-host>:25060/prepzy_restore_scratch?sslmode=require`
  (the image needs `pg_restore`; otherwise run it from `postgres:16` with the repo mounted). It restores the newest
  `*.dump` with `pg_restore --clean`, then checks the schema is current, the core tables answer and accounts exist
  (`--max-age-hours 30` also checks freshness). Exit 0 pass, 1 smoke failure, 2 restore failure. It refuses
  `DATABASE_URL` itself and any database name without `scratch`/`restore`/`test`. No credentials are in the repo.
- **Dependency and secret scan, weekly.** `python scripts/dependency_secret_scan.py` (offline): key-shaped strings in
  every tracked file (masked output; clear a false positive with `secret-scan: allow` on the line or its fingerprint
  in `.secret-scan-allow`), plus every pin in `requirements.lock` checked against `security/advisories.json` when that
  file exists. Exit 1 on any finding. On the server, which has network, also run weekly:
  `python -m pip_audit --requirement requirements.lock --require-hashes --disable-pip --strict` (CI already runs
  gitleaks over the full history and pip-audit on every push).
