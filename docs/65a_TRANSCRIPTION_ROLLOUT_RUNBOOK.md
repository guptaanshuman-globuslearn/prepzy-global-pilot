# 65a · Transcription V2 rollout runbook

**Status for the pilot (1 Dec 2026): `transcription_v2` is on at 100% for the pilot, set by `scripts/pilot_enable.py`
(handover section 4), with Mathpix on and the automatic pause kept.** Outside the pilot the original status stands: NOT ready to run as a
general rollout. This runbook is
what the owner and the on-call person follow once every row of the approval criteria in
[docs/65 section 11](65_TRANSCRIPTION_PILOT.md) is met and the owner has signed (R8). It was written, and its
mechanisms checked against the code, on 18 Nov 2026; it has not been rehearsed (criterion R7).

Product rule for every step: Prepzy transcribes what the student wrote; it never improves or silently corrects it;
when the two readers (an OpenAI vision model and Mathpix) disagree, **no reading is chosen for the student**.

## 1. Preconditions (all must be true; write the date and the evidence next to each)

| # | Precondition | Evidence |
|---|---|---|
| 1 | Criteria C1 to C5 and S1 to S6 hold on the release being deployed (CI green) | `docs/65` section 12 |
| 2 | R1 to R5: real, consented handwriting, human labels, silent-correction bound, student comparison study | not met on 18 Nov 2026 |
| 3 | R6: counsel has signed the privacy text, the 30-day retention of originals and the Mathpix and OpenAI data terms | not done |
| 4 | Keys rotated since they were last shared; kept in the host's secret store, never in the repo | owner |
| 5 | Sign-up AI-processing consent (D19) is versioned and the guardian gate is on; a minor without a recorded guardian approval cannot upload | `tests/test_guardian_gates.py` |
| 6 | Erasure, export and retention include all seven `tx_*` tables; the retention job runs | `tests/test_erasure.py`, `scripts/daily_jobs.py` |
| 7 | OpenAI spend cap and Mathpix cap set for the stage (section 3), ledger lines written under `reports/generation/` | |
| 8 | The pause and rollback below rehearsed once on staging (R7) | |
| 9 | Owner sign-off recorded in `docs/OWNER_DECISIONS.md` (R8) | |

## 2. How the switches work (read before touching anything)

Two things must both allow a student in: the **deployment switch** `PREPZY_TRANSCRIPTION_V2=1` (routes exist) and the
**flag** `transcription_v2` in the CMS (who gets it). `Flags.allows` treats a flag nobody has configured as
"unrestricted", so **never set the environment variable first**: configure the flag (on, percent 5, one exam) and
then set the variable. Steps are one at a time: 0 to 5 to 25 to 100; the code refuses to skip a stage
(`flags.py`, `STAGES`). The staff API is `PUT /v1/cms/ai/flags` (owner only, audited); changes apply within 5 seconds.

Mathpix keys (`PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY`) are set only when the flag is on. If Mathpix is down every line
is asked (single reader, never accepted).

## 3. Stages

Supported exams are `sat_math`, `act_math`, `gre_quant`, `gmat_quant`. Start with one exam (`exams: ["sat_math"]`).
Nothing is advertised at any stage: the site says photo and handwriting input is limited and unmeasured, the upgrade
screens never offer it (`upgrade.NEVER_ADVERTISED`), and this stays true until the owner changes it with evidence.

| Stage | Who | Enough evidence to move on | Spend cap per week (OpenAI, Mathpix) |
|---|---|---|---|
| 0. Staging rehearsal | staff only, synthetic and staff-written pages | pause, resume and rollback each worked; erasure removed a rehearsal upload | US$5, US$2 |
| 1. 5% | 5% of one exam | at least 400 lines read, the daily monitor has not paused, the weekly audit (section 4) found 0 silent corrections in at least 200 sampled lines, no open incident | set by the owner |
| 2. 25% | | at least 2,000 lines, audit 0 silent corrections in 400 lines, question rate and disagreement counts within section 4 bands | set by the owner |
| 3. 100% | | at least 8,000 lines, audit 0 in 800 lines | set by the owner |

## 4. What is watched

| Signal | Where | Rule |
|---|---|---|
| Line-correction rate (lines the student changed after the machine read them), 95% upper bound | `python -m prepzy_check.flags --check-transcription`, daily job `transcription-v2-auto-pause` | pauses the flag automatically when the upper bound exceeds 0.15 on at least 200 lines (D8). Lines on which the readers disagreed are not counted here: nothing was chosen for the student |
| Disagreement lines and how many the student typed themselves | `flags.disagreement_counts` | report weekly; a rising "typed" share means both readers are wrong on the same handwriting: investigate |
| Question rate (lines the student is asked about) | `tx_versions` | expected 20 to 40%; above 50% for a week: stop and review the prompts and the page-quality rule |
| **Silent correction audit** | weekly human sample | **the automatic monitor cannot see silent correction**, because a student who is shown a corrected line rarely changes it. Two staff transcribe a random sample of at least 200 accepted lines (stage 1) from the stored originals, blind to the machine reading, and compare. Allowed only for submissions whose consent covers staff review (counsel to confirm, R6) |
| Spend | `reports/generation/*.jsonl` | each call is metered against the cap; a refused call is reported, not worked around |
| Reader failures | provider errors on upload | the check unit is returned and no transcript is invented |

## 5. Pause, resume, rollback

* **Pause now** (any suspected silent correction, a provider incident, a privacy incident): `PUT /v1/cms/ai/flags`
  `{"transcription_v2": {"paused": true}}`. A paused flag serves nobody within 5 seconds; students see the normal
  typed-working flow; uploads in progress finish review or are discarded by the student.
* **Roll back a stage**: `{"transcription_v2": {"percent": 5}}` (or 0). Setting `percent` to a lower approved stage is
  allowed at any time; raising needs one stage at a time.
* **Off at the deployment**: unset `PREPZY_TRANSCRIPTION_V2` and redeploy: the routes answer 404.
* **Resume** only after the incident is closed (section 6) and the owner records it in `docs/OWNER_DECISIONS.md`.
* Student data from a paused or rolled-back stage stays under the 30-day retention; a student may discard an upload
  at any time (`DELETE /v1/transcriptions/{id}`), and erasure removes all `tx_*` rows.

## 6. Incident: a silent correction is found

1. Pause (section 5). Do not wait for the daily job.
2. Keep the original, both readings (`tx_candidates`, `tx_runs`) and the confirmed version; do not edit them.
3. Classify: shared misread of both readers; correction by the OpenAI reader accepted because Mathpix agreed;
   student chose the corrected reading from two offered; student confirmed the only reading offered.
4. If a line was accepted without the student and equalled the corrected counterpart, that is a failure of criterion
   S1/R3: the rollout goes back to stage 0 until the cause is fixed and R1 to R5 are re-run on the fixed code.
5. Tell the owner the same day; if the checker told a student their working was right on a corrected line, tell the
   student (counsel to confirm wording).

## 7. What this runbook does not do

It does not claim accuracy on real handwriting (none has been measured), does not allow advertising, and does not
replace the owner's decision at each stage. The numbers it refers to are in docs/65; if a number here disagrees with
docs/65, docs/65 wins.
