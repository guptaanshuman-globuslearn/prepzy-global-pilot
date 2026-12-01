# Prepzy: go-live pack for Checker V2, Transcription V2 and the tutor trial (19 Nov 2026)

Owner instruction (19 Nov, 13:05 IST): "checker, transcription, tutorial should all be live." This pack turns that into an ordered,
checkable plan for the build dated 19 Nov 04:34 (v0.22.1-dev, SHA-256 `35400bca...c0a7`). Nothing below has been switched on: the
flags live in the deployment's CMS configuration, and the reviewer has no access to your deployment or to the API keys.
Give this file to Claude Code on your Mac (it has the keys) and to the release lead.

## 1. What "live" means here (recommended, and what the code enforces)

"Live" = **enabled for real adult students on a staged rollout** (0, 5, 25, 100 percent; the code refuses to skip a stage), one exam first,
with the automatic pause and the spend caps on. It does not mean 100% of everyone on day one. Nothing is advertised until the evidence says so
(`NEVER_ADVERTISED` stays). This is the owner's own rollout design in `docs/65a`; I recommend keeping it.

## 2. Owner decisions to record now (add as the next D-numbers in `docs/OWNER_DECISIONS.md`)

| # | Decision | Why it is needed | Recommended answer |
|---|---|---|---|
| A | **Checker V2 may be switched on below D13's 95% typed-coverage floor.** Measured: 91.9% with the cascade (0 wrong verdicts in 3,071, 0 false alarms in 1,465, synthetic rows the checker was tuned on). | `docs/71` says no option reaches 95%. | Approve, lower the floor to the measured value for the pilot, keep the zero-error rule (the code already pauses on any unresolved wrong verdict or false alarm). Choose option B, the cascade, which the build already contains. |
| B | **Tutor trial: approve with K3 open (D31)** and keep `chat.pasted_question_policy = withhold` (D30). | `docs/64` section 8: "NOT approved", K3 measures the website chat, a separate switch. | Approve the tutor trial; keep the website chat OFF until K3 is met. Re-run the K4 and K5 suites for whichever model the tutor is routed to (about US$1 to 2). |
| C | **Transcription V2: waive R1 to R5 (real consented handwriting, human labels, comparison study) for the 5% stage only**, and use that stage as the real-data evidence. | `docs/65a` says they are "not met". Simulated handwriting (owner decision of 19 Nov) cannot replace them for 25% and 100%. | Approve the 5% stage on adults for one exam; the weekly human sample (200 lines) is the evidence for the next stage. |
| D | **Admin, not guardian.** The owner named `suneesh.co@globuslearn.com` as the product admin and the checking adult for minors for now. | See section 3. | Record it as the **admin** contact (CMS owner and alert recipient: pauses, digests, guardian-consent escalations). It does not replace a minor's own guardian approval. Set `PREPZY_ALERT_EMAIL` to this address (it carries spend alerts only today; extending it to pause, rollback and promotion alerts is a build item) and give the admin an owner-role CMS account. Never in code. |
| E | **Spend caps per stage** (OpenAI and Mathpix) and the first-week cap. | Runbook section 3 leaves them "set by the owner". | Owner states one figure per week; Claude Code writes it to the CMS and the ledger. |
| F | **Counsel sign-off (R6).** The legal pages are still drafts. | A real student's work goes to OpenAI and Mathpix. | Do not skip. If the owner accepts the risk for a closed adult pilot, record that explicitly, with the date. |

## 3. Minors (the admin note)

A single company mailbox acting as "the adult for all minors" is not a guardian's consent. Under India's data protection law and the build's own
guardian gate, a minor needs verifiable consent from their own parent or lawful guardian before their work goes to an AI provider. I am not a lawyer,
so have counsel confirm. Until each minor's guardian has approved through the existing flow (`tests/test_guardian_gates.py` pins this), keep a minor's
account on the typed route with no AI processing. The admin address is useful for moderation and escalation, and Claude Code should build it that way.

## 4. Go-live sequence (do these in order; stop at the first failure)

**Step 0: package and secrets (release lead, half a day).**
1. Cut a clean release zip from the repository: the 323 MB archive includes git history, 8 helper worktrees and large report folders. No `.env` file was found; run the secret scan anyway.
2. Rotate any API key that was ever pasted into a chat or document; keep keys only in the host's secret store (`OPENAI_API_KEY`, `PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY`).
3. Apply the reviewer's patch `prepzy-fixes-2026-11-19.patch` (smoke script, stale test thresholds, safe lint fixes). Then re-draw the level-audit sample (`tests/test_v24_level_sample.py` fails because the bank changed after the sample was drawn); do this before anyone relies on that sample.
4. Deploy to staging with the production database image. Run `scripts/regression.sh smoke` and `fast`; expect green.

**Step 1: Checker V2 (lowest risk, no student upload).**
1. Record decision A. Choose option B (cascade). Confirm `checker_v2_audit` has no unresolved wrong verdict or false alarm (the flag refuses to turn on otherwise).
2. Set the `checker_v2` flag: on, 5 percent, exams `sat_math`, via `PUT /v1/cms/ai/flags` (owner only, audited). Watch the daily `check_checker_v2` result; any unresolved error pauses it automatically.
3. Move 5, 25, 100 percent only after the evidence rows in `docs/59` for that stage hold. Report the live abstention rate by exam with check-level and line-level counts separated (the 19 Nov reporting fix).

**Step 2: Transcription V2 (needs keys, consent and guardian gate).**
1. Preconditions 4 to 9 in `docs/65a` section 1, with decisions C, E, F recorded and the staging rehearsal done once (pause, resume, rollback, erasure of a rehearsal upload).
2. Configure the CMS flag first (on, 5 percent, `sat_math`), then set `PREPZY_TRANSCRIPTION_V2=1` and the Mathpix keys. Never the other order.
3. Adults only. Confirm that a minor without guardian approval gets 403 before any upload.
4. Weekly silent-correction audit: two staff, random 200 lines. Move up a stage only on the runbook's evidence.

**Step 3: Tutor trial.**
1. Record decisions B and D. Run the switch-on runbook in `docs/64` section 9: the two-hour re-evaluation (US$1 to 2) with the key from the host's secret store.
2. Switch on for a bounded period with the stop rules written in section 8 (guard replacing more than 15% of replies, or any answer-leak finding, stops it).
3. Do not enable the website chat.

## 5. What the reviewer verified on the 19 Nov build, and what it did not

Verified (this workspace): fast suite 1,786 passed, 3 failed, 16 skipped in 5 min 17 s (the 3 failures are stale tests, two fixed in the patch, one the level-audit sample); smoke passes after the patch; no horizontal overflow at 360 to 1440 px; sign-up with terms works; the site says GMAT Data Insights is coming soon; stale terms are blocked on the server; `checker_v2`, `transcription_v2` and the tutor trial default to off. Not verified: any real model call, Mathpix, a real device, payments, hosting, the full nightly suite.

## 6. Why not "all live, all at 100%"

- The three features are the ones that send student work to external providers or produce verdicts. Their own pause rules and stages exist because the evidence so far is synthetic.
- A wrong verdict at scale is the one failure the product cannot afford. The staged plan reaches 100 percent in weeks, not months, and it is faster than discovering a problem after launch.
