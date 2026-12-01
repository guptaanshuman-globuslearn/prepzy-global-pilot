# Pilot hosting package: what to give the development team (20 Nov 2026)

> **Superseded for the pilot (30 Nov 2026):** follow `docs/PILOT_PACK_2026-12-01.md`, then
> `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md`; where they disagree, they win. Progress and pending work: `docs/PILOT_PROGRESS.md`.

Goal: a private pilot where real users sign up, log in and use SAT Math, GRE Quant and GMAT Quant practice, so we get real feedback. Nothing here has been rehearsed on a real host.

## Give the team these (send as one folder or repo access)
1. The latest `prepzy-global` zip (or the git repo, branch `feature/content-review-hardening`).
2. `docs/DEVELOPER_HANDOVER_2026-11-19.md` (what is hosted, variables, state) and `docs/42_DEPLOY_V016.md` (first deploy, backups, launch checklist).
3. `.env.example`, `Dockerfile`, `docker-compose.yml`. Real values go in their secret store, never in the repo or in chat.
4. `reports/strict_5h_20261119/handoff.md` and `remaining_limitations.md` so they know the current gaps.

## What the team must set up (checklist for them)
1. A host that runs the container image plus **PostgreSQL 16** with automatic backups. HTTPS with a real domain (`global.prepzy.ai` for the site and `app.global.prepzy.ai` for the app, for now), TLS at the load balancer.
2. One run of `python -m prepzy_check.migrate up` per release, then the app, plus the **scheduler** (`python scripts/daily_jobs.py --hour 2`). The scheduler must run.
3. Two different random secrets: `PREPZY_AUTH_SECRET` and `PROFILE_SECRET` (32+ characters). Also `PREPZY_METRICS_TOKEN`, `PREPZY_ADMIN_TOKEN`.
4. `PREPZY_ENV=production`, `PREPZY_PUBLIC_URL`, `PREPZY_SITE_URL`, `DATABASE_URL`, `PREPZY_TRUSTED_PROXIES` (the load balancer range).
5. **Email**, because production sign-up sends a verification link: SMTP host, user, password and a verified sender (`PREPZY_MAIL_FROM`). Without this nobody can create an account.
6. `PREPZY_ALERT_EMAIL=suneesh.co@globuslearn.com` and the AI spend caps (`PREPZY_AI_DAILY_CAP_USD`, `PREPZY_AI_MONTHLY_CAP_USD`; the contract caps are US$235 total).
7. Smoke test after deploy: `scripts/regression.sh smoke` against the new URL; check `/healthz` and `/readyz`; create an account from a phone and complete one practice question.

## Live features in this build (owner decision, 20 Nov 2026)
`.env.example` now ships these switched on: `PREPZY_LLM=openai`, `PREPZY_LLM_MODEL=gpt-6-luna`, `PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna`, `PREPZY_LLM_REASONING_EFFORT=low`, `PREPZY_TRANSCRIPTION_V2=1` (handwriting and photo reading) and `PREPZY_SITE_CHAT_ENABLED=1` (website chat).
- `gpt-6-luna` has no dated snapshot, so production start-up normally refuses it. `PREPZY_UNPINNED_MODEL_ALLOW` is the owner's explicit opt-in for that one id; remove it and use a dated model id to go back to the strict rule. Spend caps still apply.
- Put `OPENAI_API_KEY` (and `PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY` if Mathpix is used) in the host secret store only. **The keys that were pasted into chat on 13 Nov must be rotated before launch**; do not reuse them. Nothing in the repository contains a key.
- The OpenAI model was tested live from the build workspace (a chat session and a handwriting-style read both worked). Mathpix could not be reached from that workspace and is untested. Handwriting has not been tested on real students' writing.
- The `checker_v3` flag (judge-first checker) ships OFF.

## What you decide and tell them
- **Pilot is free, no payments.** Leave Razorpay and Stripe unset (no checkout). Turn payments on only after refunds and webhooks are tested.
- **Features:** handwriting and chat are live in this build (section above); `checker_v2`, `checker_v3` and the tutor trial stay OFF. The typed checker works without keys.
- **AI keys:** set only the keys for features you use. Rotate any key that was ever pasted in chat.
- **Who may sign up:** the code has verify-by-email sign-up; it has no invite list. For a closed pilot, share the URL only with chosen users, or ask the team to restrict it at the edge (basic auth or an IP/allow list) until you open it.
- **Legal:** Terms and Privacy are drafts for counsel. Get a lawyer's sign-off before inviting people outside your own circle. Minors need a guardian's approval before AI processing.
- **Admin:** staff sign in at `/cms` with a second factor; the admin account is `suneesh.co@globuslearn.com`.

## What users will see (be honest with them)
6,730 items are served (3,791 in the three open exams). Items whose answer key code could not prove stay hidden until a person approves them (2,246 waiting, no approvals recorded yet). The checker is not yet at the 95% coverage target; handwriting reading has no real-student evidence. There has been no penetration or load test, so keep the pilot small (tens of users) first.

## Getting the feedback
Each question has a "report a problem" action (three distinct reports pull an item automatically). Give pilot users a short form or WhatsApp group for general feedback. Review reports in `/cms` weekly.

## Timeline the team should aim for
Day 1 staging deploy and smoke test. Day 2 email delivery verified, backup and one restore tested. Day 3 closed pilot opens to 10 users. Week 2 widen to 50 after fixes.
