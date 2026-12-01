# Developers: start here (20 Nov 2026)

> **Superseded for the pilot:** follow `docs/PILOT_PACK_2026-12-01.md` first, then
> `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md`; where they disagree with this page, they win. Progress and known
> issues: `docs/PILOT_PROGRESS.md`. The owner decided the API keys are not rotated (D42) and there is no site
> password (D41); the steps below that say "rotate" no longer apply.
> Working rules for the pilot, on one page: `docs/PILOT_DEVELOPER_GUIDELINES.md`.

Goal: put the app in front of real students on DigitalOcean, with as little setup as possible, and collect real answers.

## Read in this order
1. This page (10 minutes).
2. `HOSTING_DIGITALOCEAN.md` — follow it step by step, path A (one Droplet + managed PostgreSQL). Section 9 is the go-live checklist.
3. `DEVELOPER_RULES_AND_HOSTING.md` — rules the code must never break (answer checking, chat, handwriting, consent) and the "Updates" and "Known gaps" sections at the end.
4. `DATA_MAP.md` — where every kind of student data is stored, for how long, who receives it.
5. `ARCHITECTURE_AND_DEVELOPER_NOTES.md` — diagram and how the product works.
6. `WHATSAPP_VERIFICATION.md` — AiSensy phone verification (optional at launch).
7. `QUESTION_BANK_DATABASE.md` — keeping the question bank in PostgreSQL/MySQL later; files stay the source of truth until the switch is flipped.

## What you will run
One container image + PostgreSQL 16 + one daily scheduler (`python scripts/daily_jobs.py --hour 2`). Run the database migration once per release. `scripts/smoke.sh` and `python scripts/verify_providers.py` check the deployment.

## Addresses (for now)
Site `https://global.prepzy.ai` (`PREPZY_SITE_URL`), app `https://app.global.prepzy.ai` (`PREPZY_PUBLIC_URL`). Set `PREPZY_TRUSTED_PROXIES` correctly or all students share one address.

## Secrets (host secret store only, never in files or chat)
`OPENAI_API_KEY` (`PREPZY_LLM=openai`, `PREPZY_LLM_MODEL=gpt-6-luna`, `PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna`), `PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY`, `DATABASE_URL`, `PREPZY_AUTH_SECRET`, SMTP settings, optionally `AISENSY_API_KEY` and `AISENSY_CAMPAIGN_NAME` (not needed for the pilot). The keys are not rotated (owner decision D42): set provider spend limits and alerts. Pilot features use `gpt-6-luna` by the owner's instruction of 30 Nov; content-generation jobs keep dated models (D5/D20).

## Do not skip
- Email must work (sign-up sends a verification link). SMTP ports are blocked on Droplets: use a mail service over an allowed port.
- Back up the database daily and test one restore.
- Site chat stays off for the pilot (`PREPZY_SITE_CHAT_ENABLED=0`). Handwriting and the tutor try are turned on with `scripts/pilot_enable.py`; `verify_providers.py` must pass on the host (pilot pack section 6).

## Not done yet (be honest with students)
Mobile app never compiled; handwriting and the in-app assistant never tried with real students; AiSensy never called; legal pages still show the draft banner until the final text is loaded in `site_legal.py`; GRE and GMAT Quant questions are too easy (see below).

## Question level: what was done on 20 Nov and what is left
Important correction: the blind sample was drawn before the serve gate, so only about half of the sampled items are actually served. Among the items students will really see, the third (blind Opus) reviewer rated 0 of 47 SAT, 8 of 49 GRE and 13 of 51 GMAT sampled items below exam level. Done now: the families it rated below level in every sampled item were taken out of serving (150 GRE `averages/avg` items; 30 GMAT items in three generated families) through `cartridges/<bank>/retired/blind_review.json`, which `cartridge.py` reads; every skill still has at least 40 items. The files are small and reversible. Still true: this is model judgement, not real exam papers.

## 20 Nov (afternoon) status of the harder-question work
- New generator mode: `python -m prepzy_check.family_gen --harder --cartridge gre_quant|gmat_quant --per-skill N --drafter-model gpt-6-luna --confirmer-model gpt-5.4-2026-03-05 --cap-usd 8 --session-cap-usd 200` (key only in the environment; `PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna`). `--twins` fills missing SAT misconception twins (7 are missing and make `test_v22_math_coverage.py` fail). The spend ledger (`reports/generation/spend.jsonl`) is cumulative: about US$190 of the owner's US$235 total cap was already used before this run; check it before running again.
- GRE run was started and stopped early: some harder families were drafted by gpt-6-luna, verified by code and confirmed by a second model and saved in `src/prepzy_check/families/bank/gre_quant.json`. They are NOT yet turned into served items. Next: `python -m prepzy_check.bank_gen --materialise`, then update served counts in README.md, NEXT_SESSION_PROMPT.md, docs/HOSTING_PILOT_PACKAGE.md, docs/03_CARTRIDGES.md, docs/DEVELOPER_RULES_AND_HOSTING.md, rebuild the site (`scripts/build_site.py`, `scripts/build_chat_facts.py`), run the tests and the blind level review again. GMAT was not run.
- Photo upload and scratchpad: now on every working screen via the shared workTools() component (practice, baseline, mistake fix, twin, repair, guided, Check my working, timed sections and mocks where photos stay pending until submit, and the Ask Prepzy chat box; disabled with a reason when consent or the feature flag blocks it). See tests/e2e/test_e2e_work_tools.py.

## Task for the next sprint: raise GRE and GMAT question level
Evidence: `reports/level_audit/independent/` (third blind reviewer: 32 of 100 GRE and 51 of 100 GMAT items below exam level; SAT 2 of 100). Plan: (1) list the below-level template families from `reports/level_audit/independent/reviews/r3_blind_opus/` notes; (2) regenerate those families at real exam depth with `gpt-6-luna`, small batches, within the spend cap; (3) every new item must pass the answer-key proof and two independent AI reviewers before serving; (4) re-run the blind review on a fresh sample, and on real released items if the owner supplies them; (5) retire what stays below level. Target: under 10% below level in each bank.

## Known failing tests
This 20 Nov section is out of date. The current test results are the final gate in `docs/PILOT_PROGRESS.md` (fast tier 2,128 passed; browser tests 193 passed) and its "Known issues at freeze".

## Owner actions (not developers)
Set provider spend limits and alerts (keys not rotated, D42); the one-line risk acceptance (D40); optionally, after the pilot, the AiSensy template and campaign (`WHATSAPP_VERIFICATION.md`); supply final legal text; decide the Apple/Google store route for the mobile app.
