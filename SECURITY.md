# Security

Prepzy Global fails closed on uncertainty. Answer keys, solutions, student records, provider secrets and
internal decision traces are never exposed to an unauthorised client.

## Reporting a security issue

Report privately, never in a public issue or pull request, and do not publish exploit details.

- Write to the repository owner. The only contact address the project publishes is `contact@prepzy.ai`
  (`CONTACT_EMAIL` in `src/prepzy_check/site_content.py`); it is also the privacy and grievance contact.
  Whether that mailbox is monitored is still to be confirmed by the owner
  (`docs/compliance/OPEN_ITEMS.md`, item A3). There is no separate security mailbox and no bug-bounty
  programme.
- Say what you found, where, and how to reproduce it. Do not access, change or keep other people's data.
- A personal-data incident is handled under `docs/compliance/BREACH_RUNBOOK.md` (a draft; its roles have not
  been named).

## What protects the system

| Area | Control | Where |
|---|---|---|
| Verdicts and keys | Code decides keys, verdicts and scores. A model can read, explain and converse, never create a proof or change an answer comparison. The key, traps and solution are never sent before a check and never placed in a model prompt | `checker.py`, `tests/test_red_team.py` |
| Student accounts | scrypt password hashes with a per-user salt; short-lived access tokens with rotating refresh tokens (reuse of a spent token ends the session); e-mail verification before an account exists in production; rate limits per e-mail and per IP; identical answers for known and unknown addresses | `accounts.py`, `verification.py`, `tests/test_auth_lifecycle.py` |
| Minors | Age gate; under 13 never reach an outside AI service; 13 to 17 need a guardian's approval. Every route is classified and every model route is consent-gated | `consent.py`, `guardian.py`, `tests/test_guardian_gates.py` |
| Staff (CMS) | Separate staff accounts; passwords of 12 or more characters, changed at first sign-in; **mandatory TOTP second factor** (secret encrypted at rest); lockout after 5 failures per e-mail and per IP in 15 minutes; opaque session tokens stored as hashes, 12 hours absolute and 60 minutes idle; cookie `HttpOnly`, `Secure`, `SameSite=Strict`, with header `X-CMS: 1` required on changes; four roles with per-exam scope; nobody reviews or approves their own edit; every action in an audit log | `cms_auth.py`, `cms_roles.py`, docs/48 |
| Operator routes | `/v1/admin/*` need `X-Admin-Token`; `/metrics` needs a bearer token; both answer 404 when their token is not configured | `PREPZY_ADMIN_TOKEN`, `PREPZY_METRICS_TOKEN` |
| Browser | Content-Security-Policy per page: the student app allows only its own origin, the hashes of its own inline scripts and styles, and Razorpay checkout; no `unsafe-inline` or `unsafe-eval` for scripts; fonts are self-hosted. `/cms` and `/admin` use `default-src 'none'` with hashes only. JSON answers use `default-src 'none'`. Also `frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, Referrer-Policy, Permissions-Policy, and HSTS in production | `security.py`, `web_routes.py`, `scripts/check_csp_browser.py`, `tests/test_security.py` |
| Network edge | TLS ends at the load balancer; the client address for rate limits comes only from proxies listed in `PREPZY_TRUSTED_PROXIES` | `security.py`, docs/42 |
| Payments | Webhook signatures are verified; amounts are checked; grants are idempotent. No card data is stored | `billing.py` |
| AI | Pinned, priced model ids only; every call metered; per-student budgets and global spend caps reserved before the call; over a limit the feature answers from code. Provider keys stay in the environment and are never stored in the database or shown in the CMS | `ai_cost.py`, `ai_routing.py` |
| Data | Photos are not stored; text read from a photo is deleted within 20 minutes; retention periods are enforced by a purge in every app process; erasure and export cover every student-keyed table | `retention.py`, `erasure.py` |
| Logs | JSON logs scrub e-mail addresses, tokens and link tokens; exceptions log type and stack, not message text; no working text | `observability.py`, `tests/test_log_privacy.py` |
| Input | No route answers 500 on hostile input; photo uploads are validated, size-limited, re-encoded and stripped of metadata; student text in a prompt is fenced and cannot close its block | `tests/test_robustness.py`, `checker.defuse` |

## Secrets

- Every secret is an environment variable, listed and marked in the registry (`src/prepzy_check/config.py`;
  docs/42 section 10). `.env.example` holds placeholders only and is generated from the registry. A real
  `.env` is never committed (`.gitignore`, `.dockerignore`) and never copied into the image.
- In production, keep secrets in AWS Secrets Manager or SSM Parameter Store and inject them at task start.
- With `PREPZY_ENV=production` the application refuses to start when `PREPZY_AUTH_SECRET` or `PROFILE_SECRET`
  is missing, shorter than 32 characters, a placeholder, or equal to the other; when the database is not
  PostgreSQL over TLS; when the public URL is not https; or when mail or the trusted-proxy setting is missing.
  `python -m prepzy_check.config check` prints every problem.
- Rotating `PREPZY_AUTH_SECRET` signs every student out and invalidates stored staff TOTP secrets
  (`python -m prepzy_check.cms_admin reset-totp --email <address>` for each staff member afterwards).
- The pipeline holds no long-lived cloud credential: AWS access is by OIDC role assumption, images are signed
  keyless with cosign and carry an SBOM (docs/51 section 5).

## Supply chain and CI

The image installs only from `requirements.lock` with `--require-hashes`, runs as a non-root user, and is
linted with hadolint. CI runs gitleaks over the full history, `pip-audit` on the lock file, ruff with the
`eval` and `exec` rules, and a ban on builtin `eval(` and `exec(` in `src` (`.github/workflows/ci.yml`,
docs/51 section 3). The workflows have never run on GitHub (docs/51 section 10).
