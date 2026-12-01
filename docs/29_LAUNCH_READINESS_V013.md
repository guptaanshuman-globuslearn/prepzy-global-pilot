# 29 · Launch-readiness blockers, v0.13 (track `track-launch`)

> Historical record (v0.13, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Scope: the six P1 launch blockers listed in NEXT_UPGRADE_REPORT.md. One commit per blocker.
Nothing here is a legal opinion; the items marked LAWYER or PROVIDER need confirmation before launch.

## 1. Changed

| # | Blocker | Commit | What it now does |
|---|---|---|---|
| 1 | Retention | `5f0011b` | `src/prepzy_check/retention.py` holds every retention period (constants + `POLICY` map). `purge_expired(store)` hard-deletes; a lifespan background task runs it at start and every `PURGE_INTERVAL_SECONDS` (600). One failing rule never stops the others. |
| 2 | Export and erasure | `088f5c8` | `GET /v1/me/export` (all rows keyed on the student, no `pw_hash`, plus skill profile). `POST /v1/me/erase` (password + the literal `ERASE MY DATA`) deletes across every student-keyed table in one transaction and the profile file. Paid checkouts are kept, pseudonymised (`erased_<keyed hash>`). Schema test fails if a student-keyed table is not in `erasure.COVERAGE`; unknown tables are still deleted from. |
| 3 | Auth lifecycle | `ba86f5a` | See section 1.3. |
| 4 | Refunds / disputes | `a3d5fb3` | See section 1.4. |
| 5 | Legacy `/v1/notebook` | `11052c6` | web/app.html does not call it (Fix my mistakes uses `/v1/learning`), so it was removed. The route answers `410 Gone` naming `/v1/learning/mistakes`. |
| 6 | Guardian / minors | (last commit) | See section 1.6. |

### 1.1 Retention periods (the only place they are defined: `retention.py`)

| Data | Period |
|---|---|
| `photo_check_previews` (OCR text of photos) | 20 minutes after creation (readable for 15) |
| `request_latency` | 30 days |
| `notifications` | 7 days after their own expiry; 90 days after creation if they never expire |
| unpaid `checkouts` | 30 days (paid ones are kept, see erasure) |
| `auth_sessions`, `refresh_tokens` | 1 day after expiry or revocation |
| `auth_throttle` (failed-login log, hashed keys) | 1 hour |

Deliberately not purged: attempts, learning events, mistakes, profile (kept while the account lives, erased on request); payment records (tax law); `tutor_threads` and `llm_usage` (see open items).

### 1.2 Erasure coverage (`erasure.COVERAGE`)
Deleted: accounts, ability, attempts, sessions, targeted_mistake_sessions, mistake_progress, subscriptions, usage, tutor_threads, llm_usage, photo_check_previews, learning_events, mistakes, notifications, notification_prefs, mocks, auth_sessions, refresh_tokens, plus the skill-profile file. Kept pseudonymised: paid `checkouts` rows (ref, plan, provider, currency, amount, status, dates, provider payment id). `payment_events` holds provider event ids only. Wrong-password and wrong-confirmation attempts are rate-limited.

### 1.3 Auth lifecycle
* Access token: `student.exp.token_version.sid.hmac`, 1 hour. Every request also checks the database (session exists, unexpired, unrevoked, token version equals the account's), so logout and password change act at once.
* Refresh token: opaque, stored as SHA-256 only, 30 days, rotated on every use. Presenting an already-used refresh token revokes the whole session (copied-token detection). Absolute session cap 90 days.
* `POST /v1/auth/refresh | logout | logout-all | password`. Password change needs the current password, ends every session on every device, and returns a fresh session for the calling device.
* Rate limits (database-backed, so they survive restarts and are shared by workers): 5 failed sign-ins per email and 30 per IP per 15 minutes; refresh 30 failures per IP; 20 sign-ups per IP per hour; password-change and erase attempts 5 per account. Keys are hashed. The IP is the socket peer; `X-Forwarded-For` is never trusted.
* Constant time: HMAC and scrypt comparisons use `compare_digest` on bytes (a non-ASCII token used to be able to raise a 500); an unknown email now burns the same scrypt work as a real check.
* Old 3-part tokens are rejected: every signed-in user signs in again once after deploy.
* web/app.html: stores the refresh token, refreshes silently once per 401 (one shared in-flight refresh so a rotating token is never spent twice), logs out server-side, and Settings gains change password, download my data and erase account.

### 1.4 Payments
Stripe `charge.refunded`, `charge.dispute.created`; Razorpay `refund.processed`, `payment.dispute.created`, `payment.dispute.lost`. Signature (and Stripe timestamp tolerance) checks run first, unchanged. Idempotent by event id and by checkout status; a refund or dispute removes only the unused days of that purchase (stacked later passes survive; an already-finished pass changes nothing); a refund that arrives before its payment event leaves a tombstone so the late payment grants nothing; refunded or disputed checkouts can never be re-fulfilled. The student gets a transactional notification (never for an erased account). `checkouts` gained `provider_payment`, `period_start`, `period_end` (additive migration; checkouts paid before this change have no payment id, so a later refund event for them cannot be matched and is ignored).

### 1.6 Guardian consent and minors
Audit result: the gates covered the checker and photo routes and the tutor, but (a) `POST /v1/english/score` sent essays to an external model with no age or guardian gate, and (b) the three gate copies disagreed (the tutor let an under-13 account through once consent was recorded). Fixed with one rule in `consent.py` used by every gate: unknown age blocked; possibly under 13 blocked even with consent; possibly under 18 needs `guardian_consent_at`. `tests/test_guardian_gates.py` classifies every route (a new unclassified route fails the suite) and proves every model-calling route returns 403 before any model call or paid unit for unknown-age, under-13 and un-consented accounts.

## 2. Verified (commands run in /home/claude/wt-launch)

```
$ PYTHONPATH=src python -m pytest -q          # baseline at the start of this track
217 passed in 41.50s
$ PYTHONPATH=src python -m pytest -q          # final
259 passed in 65.85s (0:01:05)
$ PYTHONPATH=src python -m pytest -q tests/test_retention.py tests/test_erasure.py tests/test_auth_lifecycle.py tests/test_billing_refunds.py tests/test_guardian_gates.py
42 passed in 14.79s
$ node --check  <script block extracted from web/app.html>
syntax ok
```
New tests: 42 (retention 5, erasure 5, auth lifecycle 13, refunds 11, guardian gates 8). Existing tests were never deleted or skipped; four were edited for an intended behaviour change (commit `11052c6`): `test_targeted_remediation`, `test_v09_student_app` (notebook calls moved to `/v1/learning/mistakes` and `/v1/twin`, plus an assertion that the old path is 410) and `test_v08_security` (unauthenticated-route list swaps `/v1/notebook` for `/v1/learning/mistakes`).

Not verified: web/app.html was only syntax-checked, never run in a browser (no browser QA of refresh, logout, change-password, export download or erase). No test ran against a real Stripe or Razorpay account or against PostgreSQL.

## 3. Assumed or open

LAWYER
1. **No guardian consent flow exists.** `accounts.guardian_consent_at` is written by nothing, so every account that is not a self-declared adult is permanently refused all model features. That fails closed but means minors cannot use photo check, typed AI check or the tutor at all. Building a verifiable guardian flow, and choosing its method, is a separate task.
2. **Minors can still use non-model features without consent** (practice, mocks, learning events, notifications are stored for an under-18 with only a guardian email on file). DPDP Act s.9 and COPPA may require verifiable parental consent before processing a child's data at all. I did not block this because it would lock minors out of the whole app; counsel must decide.
3. **Age is a self-declared birth year**; it can be lied about. Accounts with no birth year are treated as unknown and blocked from model features.
4. **Retention periods are my proposals**, not legal advice. Open: whether `tutor_threads` (chat with a model, may include a minor's words) and `llm_usage` need an expiry; whether inactive accounts need auto-erasure; how long payment rows must be kept (tax/accounting periods differ by country; none are purged now).
5. **What payment law requires kept** is assumed to be the paid checkout row, pseudonymised, plus `payment_events`. Confirm which fields and for how long. Pseudonymisation uses a keyed hash with `PREPZY_AUTH_SECRET`; rotating that secret does not re-link erased rows, but make sure the secret is not lost if you need to prove a pseudonym.
6. Erasure does not reach backups, logs, or third parties that already received data (the configured LLM/OCR vendor, Stripe, Razorpay). Vendor retention and deletion terms need confirming.

PROVIDER
7. Event names and payload shapes (`charge.refunded` with `payment_intent`, `charge.dispute.created`; Razorpay `refund.processed`, `payment.dispute.created|lost` with `payment_id`) come from memory of the providers' documentation, not from a live sandbox. Confirm them and subscribe the webhook endpoints to those events, or refunds will not reach the server.
8. Policy choices to confirm: a partial refund does not revoke access; a dispute opened revokes at once (fail closed); a dispute later won does NOT restore access automatically (support must re-grant). Razorpay `payment.dispute.lost` is handled, `won`/`closed` are ignored.
9. Razorpay refund and dispute events carry no event id in the body, so dedupe uses `<event>:<entity id>`; confirm the entity ids are stable across redeliveries.

ENGINEERING
10. Rate-limit counters use the database; behind a reverse proxy the socket IP is the proxy's, so per-IP limits will lump all users together unless uvicorn is started with `--proxy-headers --forwarded-allow-ips=<proxy>`. Not configured here.
11. Sign-up still says "an account with this email exists", which reveals which emails are registered. Sign-in does not. There is no password-reset or email-verification flow.
12. Existing SQLite databases migrate additively on start (`token_version`, checkouts columns, new auth tables). The auth tables hold epoch seconds; checkouts and previews use SQLite text time. Test on a copy of production data first.
13. `GET /v1/me/export` reads the profile file through the account's own token; the file-based profile store is still single-host. Tables created by other modules appear only after the app is built (the schema test builds the full app).
14. The `/v1/notebook` 410 stub can be deleted once no client caches the old URL.
15. No other agent's files were edited: CHANGELOG.md, README.md, release_record.json, cartridges/, offbank.py, benchmark.py, english_content.py, templates*.py and logic.py are untouched. README and CHANGELOG still need a line for these changes (owned by others).
