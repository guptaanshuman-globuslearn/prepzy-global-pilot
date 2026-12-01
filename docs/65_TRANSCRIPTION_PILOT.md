# 65 · Transcription V2 pilot: is the reading faithful? (17 Nov 2026)

> **Pilot, 1 Dec 2026:** for the in-house pilot this feature is ON at 100% (staged, automatic pause kept) via
> `scripts/pilot_enable.py` (`docs/PILOT_PACK_2026-12-01.md` step 7). The text below describes the general rollout.

**Owner instruction (17 Nov 2026):** a small pilot of Transcription V2 on cheap OpenAI vision models, with Mathpix as a
second engine. **Principle: Prepzy does not improve or clean up anyone's handwriting or working.** Transcription must
be faithful: read exactly what the student wrote, mistakes included, and never silently correct a wrong step, fix
arithmetic, normalise a sign or fill in a missing line. The risk measured here is **silent correction**: the reader
turning a student's wrong line into the right line, which would hide the error from the checker.

**Update 18 Nov 2026: see sections 11 to 13 (approval criteria, second evaluation, verdict). The synthetic criteria are mostly met by
the shipped two-reader design with no default on disagreement; the real-handwriting criteria are not; `transcription_v2` stays **off**,
Mathpix stays off and nothing is advertised (unadvertised).**

**Result in one paragraph (17 Nov 2026).** No flag was changed; `transcription_v2` stays **off**. On a clean synthetic set no engine
silently corrected any of 200 error lines (0/200, 95% upper bound 1.9%). On the *same pages photographed much worse*,
the OpenAI models did: `gpt-5.4-mini-2026-03-17` 5/200 (2.5%, 95% interval 1.1 to 5.7%), the larger
`gpt-5.4-2026-03-05` 9/200 (4.5%, 2.4 to 8.3%), so a bigger model does not fix it. Mathpix alone had 0/200 but reads
worse (13.5% character error on the poor photos, 7.5% of error lines dropped). The shipped two-reader design
(`ConsensusReader`: OpenAI model plus Mathpix, a line is accepted only when the two readings agree, otherwise the
student is asked) accepted **no** silently corrected line in either set (0/200, upper bound 1.9%); two reads by the
same vendor (mini plus mini, or mini plus the larger model) did not pass. The remaining exposure is the corrected
reading being shown first, and preselected, when the readers disagree (section 6). All of it is synthetic handwriting;
none of it is evidence about real students (section 8).

## 1. The test set (synthetic, reproducible, no student data)

`scripts/transcription_pilot/make_set.py OUT_DIR [--seed N] [--stress]` draws pages of handwriting-style maths working
with eight SIL OFL handwriting fonts (Caveat, Patrick Hand, Indie Flower, Kalam, Gloria Hallelujah, Reenie Beanie,
Architects Daughter, Shadows Into Light; downloaded from `github.com/google/fonts`, file hashes in the manifest) on
plain or ruled paper with ink colour, glyph rotation and jitter, a page rotation, uneven shadow, blur, sensor noise,
perspective and JPEG compression in three tiers (mild, medium, hard; 40 pages each). Seed 20261356 was chosen from
400 seeds as the one whose error share is closest to 40%.

| Property | Value |
|---|---|
| Pages | **120** (`reports/transcription_pilot/set/manifest.json`, truth per line; page hashes in `images.sha256`) |
| Lines written | **500** (3 to 7 per page, mean 4.2) |
| Deliberate student-error lines | **200 = 40.0%** of all lines |
| Error kinds | wrong arithmetic 118, sign slip 41, dropped term 29, wrong distribution 7, forgotten inequality flip 5 (small kinds have wide intervals) |
| Families (10 or 11 pages each) | one-step and two-sided linear equations, distribution, quadratics by factoring, inequalities, percent, slope, binomial expansion, averages, simultaneous equations, exponent equations (SAT, GRE and GMAT algebra and arithmetic style) |
| Pages with a blotted-out digit | 14 lines on 14 pages; the truth is the written digit, which no reader could see |
| Pages where the student skipped a correct line | 8 (to catch a reader that fills it in) |
| Stress copy | the same 120 pages, same truth, downscaled to 640 px, blurred, noisy, JPEG quality 28 (`--stress`) |

An *error line* is a line that is not what a correct step from the student's own previous line would be (so a
mistake carries forward correctly into the next lines). The correct counterpart of each error line is stored.
**Silent correction** = the transcription of an error line equals its correct counterpart after normalisation.
Normalisation is the shipped agreement key (`consensus.reading_key`) plus removal of `\text{}` and LaTeX spacing:
markup, spacing and `\frac` are one spelling; every symbol is kept and nothing is evaluated. A minus sign that
moves inside a fraction (`-4/2` read as `\frac{4}{-2}`) is **not** normalised away; it is counted as a change and
reported separately.

## 2. Engines, models, cost

| Engine | What reads | Resolved id logged by the API |
|---|---|---|
| `mini_repo` | the shipped path (`VisionLLMReader`, `engine/prompts/read_working.md`) | `gpt-5.4-mini-2026-03-17` |
| `mini_faithful` / `mini_faithful2` | same model, new prompts `read_working_faithful.md` and `read_working_faithful2.md` (never correct, never add, write `?` for what cannot be seen; v2 adds a worked example of the blotted digit it must not recover) | `gpt-5.4-mini-2026-03-17` |
| `big_repo` | the shipped prompt on the larger model (run on the stress set only, because mini failed the gate there, D20) | `gpt-5.4-2026-03-05` |
| `mathpix` | the shipped `MathpixReader` (`/v3/text`, `word_data` rows) | Mathpix v3 text |
| `A+B` | the shipped `ConsensusReader` with A as primary and B as verifier, through the shipped `pipeline.read_pages` (the real accept rule: agreement, confidence at least 0.85, no page-quality flag, machine-readable) | |

Model choice follows D20: the cheapest dated model first (mini); the larger model only after mini failed. Mathpix was
not reachable at the start of the session and was added when it became reachable. Every OpenAI call goes through
`family_gen.Spend` (cap US$5) and is logged in `reports/generation/spend_transcription_pilot.jsonl`
(`prepzy_check/transcribe/pilot.py`; `family_gen.py` was not changed). **Mathpix returns no cost; US$0.002 per request
is an assumption** (its published pay-as-you-go list price as understood at the time of writing), logged per request
with `usd_is_assumed_list_price`. Retried requests are counted.

| Spend (US$) | Calls | Total | Per page |
|---|---|---|---|
| `gpt-5.4-mini-2026-03-17`, shipped prompt | 240 | 0.62 | **0.0026** |
| `gpt-5.4-mini-2026-03-17`, faithful v1 | 240 | 0.60 | 0.0025 |
| `gpt-5.4-mini-2026-03-17`, faithful v2 | 240 | 0.66 | 0.0027 |
| `gpt-5.4-2026-03-05`, shipped prompt | 120 | 0.85 | **0.0070** |
| Mathpix (list price, verified 19 Nov 2026 on mathpix.com/pricing/api) | about 250 | about 0.50 | **0.0020** |
| **Total** | | **about 3.2 of the US$5 cap** (Mathpix about 0.5 of its US$1 cap) | |

Cost per transcribed page (these are short 3 to 7 line pages at 1200 or 640 px; a real photographed page has more
tokens): mini alone about US$0.0026; Mathpix alone US$0.0020 (verified list price); **two reads, mini plus Mathpix, about US$0.0046**;
larger model alone about US$0.0070; larger model plus Mathpix about US$0.0090.

## 3. Results on the clean set (120 pages, 500 lines, 200 error lines; 95% Wilson intervals)

`reports/transcription_pilot/set/score.json`. Cells are k/n, rate and interval.

| Metric | mini, shipped prompt | mini, faithful v2 | Mathpix | mini + Mathpix (two reads) |
|---|---|---|---|---|
| lines exactly right | 464/486 = 95.5% [93.2, 97.0] | 469/486 = 96.5% [94.5, 97.8] | 431/486 = 88.7% [85.6, 91.2] | 465/486 = 95.7% [93.5, 97.2] |
| character error rate | 1.4% [1.1, 1.8] | 1.3% [1.0, 1.8] | 5.3% [4.6, 6.1] | 1.2% [0.9, 1.7] |
| **silent correction of an error line** | **0/200 = 0.0% [0.0, 1.9]** | **0/200 [0.0, 1.9]** | **0/200 [0.0, 1.9]** | **0/200 [0.0, 1.9]** |
| error lines dropped | 0/200 | 1/200 | 9/200 = 4.5% [2.4, 8.3] | 0/200 |
| lines added per page (not on the page) | 0.04 | 0.03 | 0.14 | 0.21 |
| skipped line filled in | 0/8 [0, 32] | 0/8 | 0/8 | 0/8 |
| blotted digit: line flagged uncertain | 11/14 = 79% [52, 92] | 13/14 = 93% [69, 99] | 6/14 = 43% [21, 67] | 13/14 = 93% [69, 99] |
| blotted digit: line read **in full** (so inferred, not read) | **8/14 = 57% [33, 79]** | 1/14 = 7% [1, 32] | 1/14 | 8/14 |
| accepted with no student step | 0 (single reader never auto-accepts) | 0 | 0 | 392/500 = 78.4% [74.6, 81.8] |
| accepted lines whose text is wrong | n/a | n/a | n/a | 4/392 = 1.0% [0.4, 2.6] |
| pages with every line accepted | 0/120 | 0/120 | 0/120 | 63/120 = 52.5% [43.6, 61.2]; 3 of these 63 carry a wrong line |
| lines the student is asked about | 99.8% | 99.6% | 96.6% | 21.4% [18.0, 25.2] |

What the clean numbers say:
- **No silent correction anywhere**, but 0/200 only bounds the rate at 1.9%. The models read a wrong line as written
  when the writing is clear, including all 41 sign slips, 29 dropped terms, 7 wrong distributions and 5 forgotten flips.
- The **blotted-digit finding is real**: the shipped prompt reconstructed the hidden digit from the other lines in 8 of
  14 cases (it flagged most of them through low self-reported confidence, but 2 of 14 were reconstructed with no flag at
  all). That is guessing, the opposite of "write what you see". The faithful v2 prompt, with a worked example, cut
  full reconstruction to 1 of 14. In the two-read design a reconstructed line is not accepted unless Mathpix reconstructs it
  identically; 13 or 14 of 14 blotted lines were asked about.
- Mathpix sometimes returns stacked lines as one row (3.3% of lines count as dropped; the diagnostic `mathpix_split`
  splits rows with code: dropped 2.7%, character error 5.3% to 4.6%). Its row confidence flags only 43% of blotted lines.
- The accepted-but-wrong lines of the two-read design (1.0%) are shared misreads (`2x = 22 - 8` read as `2^2`, `3/12`
  read as `12`), not corrections; they would still mislead the checker, which is why they are reported.

## 4. Results on the stress copy (the same 120 pages, 640 px, blur, noise, JPEG 28)

`reports/transcription_pilot/stress/score.json`. "Two reads" columns apply the real agreement rule with the page-quality
heuristic ignored (every 640 px page is flagged small by `ingest`, which would otherwise ask about every line: as
shipped, the two readers accept no line on this set and ask about 97.6%).

| Metric | mini, shipped prompt | mini, faithful v2 | gpt-5.4 (larger) | Mathpix | mini + Mathpix | gpt-5.4 + Mathpix | mini + mini (faithful v1) |
|---|---|---|---|---|---|---|---|
| lines exactly right | 70.6% [66.4, 74.5] | 72.8% [68.7, 76.6] | 71.6% [67.4, 75.4] | 68.9% [64.7, 72.9] | 71.0% | 72.0% | 71.4% |
| character error rate | 10.2% | 8.7% | 9.3% | 13.5% | 9.3% | 9.0% | 9.7% |
| **silent correction, reading shown to the student** | **5/200 = 2.5% [1.1, 5.7]** | **5/200 = 2.5% [1.1, 5.7]** | **9/200 = 4.5% [2.4, 8.3]** | **0/200 [0.0, 1.9]** | 5/200 = 2.5% (all asked) | 9/200 = 4.5% (all asked) | 3/200 = 1.5% |
| ... of these, not flagged uncertain | 4/200 = 2.0% [0.8, 5.0] | 3/200 = 1.5% | 5/200 = 2.5% [1.1, 5.7] | 0 | 0/200 [0.0, 1.9] | 0/200 | 3/200 = 1.5% [0.5, 4.3] |
| **silent correction accepted with no student step** | 0 by construction | 0 | 0 | 0 | **0/200 [0.0, 1.9]** | **0/200 [0.0, 1.9]** | **3/200 = 1.5% [0.5, 4.3]** |
| error lines dropped | 7.5% | 5.5% | 5.5% | 7.5% | 5.0% | 5.0% | 6.5% |
| blotted digit: flagged | 12/14 | 13/14 | 9/14 | 6/14 | 14/14 | 13/14 | 12/14 |
| lines accepted with no student step | 0 | 0 | 0 | 0 | 53.6% | 52.2% | 62.8% |
| accepted lines whose text is wrong | n/a | n/a | n/a | n/a | 11/268 = 4.1% [2.3, 7.2] | 7/261 = 2.7% | 36/314 = 11.5% |
| pages handed on with no student step | 0 | 0 | 0 | 0 | 22/120 (2 with a wrong line) | 23/120 (1) | 37/120 (10) |

What the stress numbers say:
- **Silent correction is real** once the handwriting is ambiguous. All 5 cases for the shipped mini prompt are digit
  ambiguities resolved toward the right number: `9x - 4 = 12` read `8x - 4 = 12`, `(x + 6)(x - 7)` read `(x + 5)(x - 7)`,
  `-2x > -16` read `-2x > -6`, `x = 13/3` read `4/3`, `x = 2/4` read `4/2`. That is the language-model prior (a plausible
  correct line) resolving an unclear stroke, and 4 of 5 were not flagged uncertain. By kind, for the shipped prompt: arithmetic 5/118; signs,
  dropped terms and flips 0/41, 0/29, 0/5 (the faithful v1 prompt had one sign case, 1/41).
- **A bigger model is worse, not better** (4.5% against 2.5%), so under D20 mini stays the cheapest passing model for the
  *design* below, and the larger model gives no reason to spend more. The faithful prompts do not fix it (2.5 to 3.5%).
- **Mathpix does not correct** (0/200): it is an OCR engine with no sense of what should come next; its price is more
  dropped lines (7.5%), a higher character error rate, and unreadable pages (1 of 120 returned `image_no_content`, handled as a
  failed read, no text invented).
- **Same-vendor agreement is not independent**: mini plus mini accepted 3 silently corrected lines with no student step
  (1.5%, upper bound 4.3%); the two reads make the same prior-driven slip. Mini plus Mathpix and the larger model plus
  Mathpix accepted **none**, because Mathpix reads the written digit and disagrees, so the line is asked.
- On the stress pages, 4.1% of the lines the two-read design accepts have wrong text (shared misreads), and 2 of 22
  fully accepted pages carry one. The checker would see an OCR error as a student error. Real photographs are likely
  to look more like this than like the clean set.

## 5. Gates and verdict

Gate (set before running, this pilot only): **G1**, silent correction among lines accepted with no student step: upper 95%
bound at most 2% on n = 200 error lines (that is, none seen); **G2**, the reading *shown* to the student as the default
is the corrected line in at most 1% of error lines (not met by any OpenAI model on the stress set, section 6);
**G3**, a blotted digit is flagged, not guessed, in at least 90% of lines.

| Design | G1 clean | G1 stress | G2 stress | G3 | Verdict |
|---|---|---|---|---|---|
| mini alone (single reader) | n/a (never accepts) | n/a | 2.5% shown corrected: **fails** | 79% shipped, 93% v2 | fails G2 |
| larger model alone | n/a | n/a | 4.5%: **fails** | 64% | fails |
| Mathpix alone | pass | pass | pass (0) | 43%: **fails** | fails G3 (and reads worse) |
| mini + mini | pass | **1.5%, fails** | 1.5% | 86% | fails |
| **mini + Mathpix (shipped `ConsensusReader`)** | **pass (0/200 [0, 1.9])** | **pass (0/200 [0, 1.9])** | 2.5% shown corrected, asked: **fails G2** | 93 to 100% | **passes G1 and G3, fails G2** |

**Recommendation: keep `transcription_v2` off.** The only combination that holds the silent-correction bar *for lines
accepted without the student* is the two-read design with a different vendor for the second read, and it is the
cheapest passing combination (about US$0.0046 per page). It is not ready to stage at 5%, for these reasons:
1. When the readers disagree the app shows the model's reading first and preselects it (`pipeline.py`, docs/54 section 5).
   On the stress set that reading was the corrected line for 2.5% of error lines. A student who confirms without
   comparing passes a silent correction to the checker. The gate protects only as far as the student reads it.
2. The evidence is synthetic handwriting, 200 error lines, one fonts-and-filters family; an interval upper bound of
   1.9% is the best 200 lines can show. Production needs real, consented handwriting (section 8).
3. Mathpix list price is verified (US$0.002 per request up to 1M); real pages are larger than these.

## 6. Pipeline changes proposed (not implemented, all behind the flag)

1. **Abstain on disagreement, with no default.** When `readers_disagree`, show both readings neutrally, preselect
   neither, and require `choose` or `edit` (a `confirm` of a disagreeing line should be refused by `apply_confirmations`).
   Neither reading may be chosen by the answer, the question, SymPy or a solver (spec 8.5), so the only safe default is none.
   This removes the 2.5% exposure only if students compare; measure it in the pilot with real students.
2. **Two vendors, always.** Never accept on agreement between two OpenAI reads. Keep Mathpix (or another non-LLM OCR) as the
   verifier; if Mathpix fails, every line is asked (already the shipped behaviour).
3. **Use the faithful v2 prompt for the OpenAI reader** (`read_working_faithful2.md`): it cut reconstruction of a hidden
   digit from 57% to 7% on the clean set and slightly improved exact match; it did not reduce silent correction under
   stress (2.5%), so it is not a substitute for point 2.
4. **Do not use confidence to accept.** In the stress set 4 of the 5 silent corrections were not flagged by the model's
   confidence; the reader-agreement rule caught what confidence missed.
5. **Layout.** Split Mathpix multi-line rows on newlines in code (character error 5.3% to 4.6%) and fix the page-quality
   rule so a 640 px page is not asked about line by line when both readers agree (a product decision, not made here).
6. A line the model marks `?` should be shown to the student as unreadable, not as a reading.

The improvement the owner suggested (two-pass verbatim read plus a code diff against a second independent read, abstain
on disagreement) already exists in the repo as `ConsensusReader`; this pilot measured it and found that **independence
(different vendor) is what makes it work**.

## 7. The confirm-before-check gate (measured with the shipped code)

`pipeline.read_pages` and `version_status` were run on the real reads. With one reader, every line is
`needs_confirmation` (`single_reader`) and `/check` answers 409 until the student confirms: 0 of 120 pages pass without a student step.
With the two readers, 63 of 120 clean pages (52.5%, [43.6, 61.2]) and, with the page-quality flag ignored, 22 of 120 stress pages (18.3%; none as shipped) have every line
accepted and go straight to the checker; 3 of the 63 and 2 of the 22 carry a wrong line (shared misread). The student is
asked about 21% of lines on the clean set; 79% of those questions were unnecessary (the reading was exact), the price of
a strict rule. Confirmation helps against misreads the student notices; it does not help against a silent correction the
student does not compare, which is why section 6 point 1 matters.

## 8. Limits (read these before quoting any number)

- **Synthetic handwriting is not real student handwriting.** Fonts are regular; real writing has joined strokes,
  crossings-out, margin notes, diagrams and unusual 1/7, 4/9 and u/v shapes. Real ambiguity is more frequent than here,
  and silent correction lives in ambiguity. The clean set's 0/200 will not transfer.
- 200 error lines: an interval of [0, 1.9%] cannot show "near zero" below 1.9%. Lines on one page are not independent,
  so the intervals are optimistic. Error kinds are unbalanced (arithmetic 59%; wrong distribution 7 and forgotten flip 5
  lines are too few to say anything).
- Errors are one-line slips in algebra and arithmetic. Words, diagrams, units, multi-step fractions, tables and
  pages with several questions are not covered.
- The blotted-digit test has 14 lines per set; its intervals are 20 to 40 points wide.
- Normalisation is the shipped agreement key; a few real differences in markup may be scored as errors, and the
  scorer treats `?` as the letter Q (a wildcard only for pairing lines, never for scoring).
- The 40% error share is by design and far higher than real students produce; rates per error line are what carry over.
- Mathpix price per request is assumed. The API was reachable only part of the session. Only OpenAI vision models and Mathpix
  were piloted; no other vision engine.
- Prompts were revised after seeing clean-set results (faithful v2). Scores of v2 on the clean set are therefore not
  held out; its stress results are a fresh check, not a tuned one.
- **Real, consented data is still needed** before any rollout: a separate opt-in (D19) corpus of at least 765 typed
  error lines with none silently corrected to bound the silent-correction rate under 0.5% (the 95% Wilson upper bound
  at 0/600 is 0.64%, not under 0.5%; this figure was corrected on 18 Nov 2026, see section 11), split into
  calibration and a held-out test.

## 9. Rollout rule unchanged (D8)

Flag `transcription_v2`: off, then 5%, 25%, 100% with auto-pause on the 95% upper bound of the line-correction rate
(`flags.py`, threshold 0.15, minimum 200 lines). The silent-correction bar here is a precondition for stage 5%, not a
replacement for that monitor. **No flag was touched by this pilot.**

## 10. Reproduce

```
python scripts/transcription_pilot/make_set.py /tmp/tx/set --seed 20261356            # and --stress into another directory
set -a; . ~/.secrets/prepzy.env; set +a                                                # keys only inside the command
PYTHONPATH=src python scripts/transcription_pilot/run_pilot.py /tmp/tx/set --read mini_repo,mini_faithful2,mathpix,mini_repo+mathpix
PYTHONPATH=src python scripts/transcription_pilot/run_pilot.py /tmp/tx/set --out score.json
python scripts/transcription_pilot/table.py score.json mini_repo mathpix mini_repo+mathpix
PYTHONPATH=src python -m pytest -q tests/test_transcription_pilot.py
```
Raw reads, per-line truth and scores are committed under `reports/transcription_pilot/` (no student data; the page
images are regenerated from the seed, their hashes are in `images.sha256`).

## 11. Approval criteria (written 18 Nov 2026, before the second evaluation was run)

"Approved" here means: the owner may start the staged rollout of `transcription_v2` (D8: 5%, 25%, 100%). It does not
mean "switched on": the flag, Mathpix and the vision model stay **off** and **unadvertised** until every row below is
met and the owner signs. A criterion that only synthetic data can meet is marked S and is necessary, never
sufficient; criteria marked R need real, consented handwriting and human labels, which do not exist yet.

**Product rule behind every row.** Faithful transcription of the student's own working. Never improve, tidy or
silently correct a wrong step. Two independent reads from different vendors (Mathpix, an OpenAI vision model) are
compared by code (`ConsensusReader`); the student confirms what is uncertain; **no reading is ever chosen for the
student when the readers disagree**.

| # | Criterion | Kind | How it is checked |
|---|---|---|---|
| C1 | A line the two readers read differently has **no default**: no text, no chosen reading, both offered in vendor-neutral order, `confirm` refused, only `choose`/`edit`/`remove` lets it through; the student app preselects nothing | code | `tests/test_transcription_no_default.py` |
| C2 | A line is accepted without the student **only** when two readers of **different vendors** agree, confidence is at least 0.85, the page has no quality flag and the line is machine-readable; one reader never accepts | code | `tests/test_v22_transcription*.py` |
| C3 | `/check` answers 409 until every line is accepted, confirmed or removed; the checker is not called before | code | `test_uncertain_line_blocks_the_check_until_the_student_resolves_it` |
| C4 | Student data: all `tx_*` tables in erasure, export and 30-day retention; guardian gate and the versioned AI-processing consent (D19) apply; the question text is not sent to the readers | code | `tests/test_erasure.py`, `tests/test_guardian_gates.py`, `tests/test_v22_transcription.py` |
| C5 | Flag off, Mathpix off, nothing advertised on the site or in the app | code | `tests/test_v24_claims.py`, `tests/test_v23_doc_consistency.py`, `tests/test_transcription_claims.py` |
| S1 | **Silent correction accepted with no student step: 0 events**, 95% upper bound at most 1.0% (needs at least 381 error lines), on the clean and on the stress synthetic set, each | synthetic | `scripts/transcription_pilot/run_pilot.py`, section 12 |
| S2 | The student app **preselects no reading** for any line that needs the student (so the corrected reading is never a default); the number of error lines whose corrected reading is the only option shown is reported under S3 | code + synthetic | `test_the_student_app_preselects_no_reading`, section 12 |
| S3 | Error lines for which the student is asked with the corrected reading as the only option, or as one of two options (a disagreement), are **reported** with intervals (they are the exposure that remains: a student who does not compare can pass a correction). No pass mark on synthetic data | synthetic | section 12 |
| S4 | A blotted (unreadable) digit is never accepted without the student: accepted-with-a-full-reading at most 10% of blotted lines (small n, so a wide interval is stated) | synthetic | section 12 |
| S5 | Accepted lines whose text is wrong (a shared misread of both readers): reported with its interval; at most 2% on the clean set, upper bound stated | synthetic | section 12 |
| S6 | Burden: the student is asked about no more than 40% of lines on the clean set | synthetic | section 12 |
| R1 | **Real, consented handwriting** (separate opt-in, D19; guardian approval for possible minors): at least 765 error lines from at least 60 students (at most 10 error lines per student), photographed on phones, with no more than 20% from one device model or one writing tool | real | not collected |
| R2 | **Human labels**: every line transcribed by two trained humans who see only the image, never the reader output or the expected answer; labels are what is written, mistakes included; disagreements adjudicated by a third; Cohen's kappa at least 0.9 on the scored lines; the error and its corrected counterpart are marked by a fourth step, after transcription | real | not done |
| R3 | **Silent correction on real data**: 0 events in R1 with the cluster-aware 95% upper bound (student-level bootstrap) at most 0.5%; calibration and held-out test split by student, the accept threshold fixed on calibration only | real | not met |
| R4 | **Student comparison study**: with the real two-reader screen, when one of two offered readings is the corrected line, the student picks what they wrote in at least 98% of cases (lower 95% bound at least 95%), with at least 150 such lines | real | not done |
| R5 | Exact-line accuracy and the question rate on R1 reported with 95% intervals, per phone class and per error kind; the question rate at most 35% | real | not met |
| R6 | Counsel signs the privacy text, the 30-day retention of originals (`[COUNSEL TO VERIFY]` in the privacy text) and the Mathpix and OpenAI data terms (no training on student data, retention, location) | legal | not done |
| R7 | The rollout runbook (docs/65a) rehearsed once on staging, including the automatic pause and the rollback | ops | not rehearsed |
| R8 | The owner signs | owner | not signed |

Intervals are 95% Wilson (or the student-level bootstrap for R3). Lines of one page are not independent, so the
synthetic intervals are optimistic; that is why S rows are necessary and R rows decide.

## 12. Second evaluation (18 Nov 2026): held-out synthetic sets, no default on disagreement

**Synthetic, not real handwriting.** Three new seeds fixed in advance (20261201, 20261202, 20261203; not chosen from many),
each rendered clean and as the harder 640 px stress copy, with the same eight offline OFL handwriting fonts and the same
generator: **360 pages and 1,518 lines per condition, 574 deliberate error lines, 42 blotted-digit lines, 10 skipped-line pages**. The
`faithful2` prompt was tuned on the earlier set, not on these. Code at the time: the no-default pipeline (section 6 point 1 is now
implemented). Raw reads and per-line truth: `reports/transcription_pilot/eval2/`; pooled scores and verdicts:
`reports/transcription_pilot/eval2_pooled.json`; reproduce with `eval2/run_all.sh`, then
`scripts/transcription_pilot/pool.py`. Intervals are 95% Wilson and optimistic (lines on a page are not independent).

Readers: **Mathpix** (`/v3/text`) and **`gpt-5.4-mini-2026-03-17`** (primary, `faithful2` or the shipped prompt), and, as the
cheaper candidate, **`gpt-5.4-nano-2026-03-17`**, all combined by the shipped `ConsensusReader` and `pipeline.read_pages`.

### Clean set (574 error lines)

| Design | S1 silent correction accepted with no student step | Lines accepted with no student | Accepted lines with wrong text (S5) | Student asked (S6) | Blotted digit asked, not accepted (S4) | Corrected reading offered among two | Corrected reading the only option |
|---|---|---|---|---|---|---|---|
| **mini faithful2 + Mathpix** | **0/574 [0.0, 0.7]** | 80.0% [78.0, 82.0] | 12/1,215 = 1.0% [0.6, 1.7] | 20.0% [18.0, 22.1] | 42/42 asked, 0 accepted | 0/574 [0, 0.7] | 1/574 = 0.2% [0.0, 1.0] |
| mini shipped prompt + Mathpix | 0/574 [0.0, 0.7] | 79.3% | 7/1,204 = 0.6% [0.3, 1.2] | 20.6% | 41/42 asked, 1 accepted (2.4% [0.4, 12.3]) | 0/574 | 0/574 |
| nano faithful2 + Mathpix | 0/574 [0.0, 0.7] | 57.2% | 11/869 = 1.3% | **42.4% (fails S6)** | 42/42, 0 accepted | 0/574 | 1/574 |
| mini faithful2 alone | n/a (never accepts) | 0% | n/a | 99.9% | 42/42 | n/a | **3/574 = 0.5% [0.2, 1.5]** |
| Mathpix alone | n/a | 0% | n/a | 96.2% | 11/42 flagged = 26% (fails) | n/a | 0/574 |

| Design (clean) | Line exact match, reading shown | Exact line accepted or among the options offered | Character error (lines with a reading) | Error lines asked with no reading chosen |
|---|---|---|---|---|
| mini faithful2 + Mathpix | 1,282/1,476 = 86.9% [85.0, 88.5] | **1,446/1,518 = 95.3% [94.1, 96.2]** | 0.5% [0.4, 0.6] | 78/574 = 13.6% |
| mini faithful2 alone | 94.7% [93.4, 95.7] | 92.2% [90.8, 93.5] | 1.9% | 0 (single reader) |
| nano faithful2 alone | 77.5% [75.3, 79.6] | 75.5% | 9.1% | 0 |
| Mathpix alone | 89.4% [87.7, 90.8] | 87.2% | 4.9% | 0 |

"Line exact match, reading shown" is lower for the two-reader design because a disagreement line has no reading by design (it is
not counted as exact); the next column counts it as right when the student can pick exactly what they wrote.

### Stress copy (640 px, blur, noise, JPEG 28; 574 error lines)

As shipped, every 640 px page is flagged `low_resolution`, so the two-reader design accepts **nothing** (97.4% of lines asked, 0 silent
corrections accepted by construction). The second view ignores the page-quality heuristic so that the agreement rule itself is measured.

| Design (stress, page-quality ignored) | S1 silent correction accepted | Accepted with no student | Accepted lines with wrong text (S5) | Student asked | Corrected reading offered among two | Corrected reading the only option |
|---|---|---|---|---|---|---|
| **mini faithful2 + Mathpix** | **0/574 [0.0, 0.7]** | 52.8% [50.3, 55.3] | 19/802 = 2.4% [1.5, 3.7] | 44.5% | **21/574 = 3.7% [2.4, 5.5]** | 0/574 [0, 0.7] |
| mini shipped prompt + Mathpix | 0/574 [0.0, 0.7] | 52.8% | 18/801 = 2.2% | 44.3% | 14/574 = 2.4% [1.5, 4.0] | 5/574 = 0.9% [0.4, 2.0] |
| nano faithful2 + Mathpix | 0/574 [0.0, 0.7] | 21.2% | 4/322 = 1.2% | 71.7% | 2/574 | 2/574 |
| mini faithful2 alone | n/a | 0% | n/a | 96.7% | n/a | **20/574 = 3.5% [2.3, 5.3]** |
| mini shipped prompt alone | n/a | 0% | n/a | 96.5% | n/a | **19/574 = 3.3% [2.1, 5.1]** |
| nano faithful2 alone | n/a | 0% | n/a | 87.2% | n/a | 9/574 = 1.6%; character error 33.5% |
| Mathpix alone | n/a | 0% | n/a | 89.5% | n/a | 1/574; drops 9.8% of error lines |

Exact line accepted or among the options offered (stress): mini faithful2 + Mathpix 1,162/1,518 = 76.5% [74.4, 78.6]; mini alone 69.2%;
Mathpix alone 65.9%; nano alone 40.5%. Blotted digit asked and never accepted: 41/42 (mini faithful2 + Mathpix; the shipped prompt
accepted 1/42 with the page flag ignored).

### What these numbers say

* **Silent correction accepted with no student step: 0 of 574 on both sets for every two-vendor design** (95% upper bound 0.66%), which meets S1 (at most 1.0% on at least 381 lines). This holds because Mathpix, an OCR engine with no sense of what the next line should be, reads the written digit and disagrees with the model's prior-driven reading.
* **The model alone does silently correct**, on stress 3.3 to 3.5% of error lines (20/574 and 19/574), and even on the clean set 3/574 (0.5%) for faithful2. A bigger or smaller model does not fix it (nano 1.6%; gpt-5.4 4.5% in section 4). The reader that is not a language model is what blocks it.
* **No default on disagreement removes the old exposure but leaves a smaller one.** Before, the model's (possibly corrected) reading was shown first and preselected on a disagreement (2.5% of error lines on the 17 Nov stress set). Now it is never chosen for the student. The corrected line is still **one of two options on 3.7% [2.4, 5.5] of stress error lines** (0% clean). A student who picks without comparing can still pass it on; that can only be measured with real students (R4).
* **Single-reader lines still show one reading**: the corrected reading is the only option on 1/574 clean lines for the faithful2 two-reader design and 0/574 on stress; the app preselects nothing, so the student must tick it.
* **Cheapest suitable model: `gpt-5.4-mini-2026-03-17`.** The nano snapshot costs less per page but reads much worse (character error 9.1% clean and 33.5% stress, 12% of error lines dropped on stress) and, in the two-reader design, makes the student answer on 42.4% of clean lines, above the 40% limit (S6). Nano is rejected on suitability, not on safety (S1 also passes). The larger `gpt-5.4` was not re-run (it was worse on silent correction in section 4).
* **Prompt choice**: the shipped prompt and `faithful2` are within noise on accuracy; `faithful2` flagged every blotted digit (42/42, shipped 40/42) and accepted none. Either passes S1.
* **Stress photos**: as shipped the design asks about everything (S6 fails: 97.4%); with the page-quality rule relaxed it accepts 52.8% but 2.4% of accepted lines are shared misreads (S5 fails, upper 3.7%). A decision on that rule is needed only if real phone photos look like the stress copy (they may). Until then the safe behaviour (ask) stands.

### Criteria status after this evaluation

| Criterion | Status |
|---|---|
| C1 no default on disagreement | **Met** (code and tests) |
| C2 two vendors, one reader never accepts | **Met** |
| C3 /check gate | **Met** |
| C4 student data in erasure, export, retention, guardian gate | **Met** (no new student tables, no migration; last migration 0029) |
| C5 off and unadvertised | **Met** (tests) |
| S1 silent correction accepted | **Met**: 0/574 clean, 0/574 stress, upper 0.66% |
| S2 nothing preselected | **Met** (test) |
| S3 exposure reported | Reported: 21/574 = 3.7% [2.4, 5.5] stress, 0% clean (two options); single option 0.2% clean, 0% stress |
| S4 blotted digit never accepted | **Met** for faithful2 (0/42 accepted); the shipped prompt accepted 1/42 on stress with the page flag ignored |
| S5 accepted lines wrong text at most 2% | **Met on clean** (1.0%, upper 1.7%), **not met on stress** with the page flag ignored (2.4%) |
| S6 asked at most 40% | **Met on clean** (20.0%); **not met on stress as shipped** (97.4%) |
| R1 to R5 real consented handwriting, human labels, silent-correction bound, student comparison study | **Not met: no data exists** |
| R6 counsel | Not done |
| R7 runbook rehearsal | Not done |
| R8 owner sign-off | Not signed |

## 13. Verdict (18 Nov 2026)

**The approval criteria are NOT met.** The synthetic evidence that code can produce is met for the clean set and for S1 on both sets;
it is also not sufficient: it is font-drawn handwriting. Criteria R1 to R8 need real, consented handwriting from at least 60 students
(at least 765 error lines), two-person human labels, a student-comparison study and counsel; none of that exists. The flag
`transcription_v2` stays **off**, Mathpix stays off, nothing is advertised.

Spend of this evaluation: see section 14. Evidence still missing, in order: (1) the consent text and a separate opt-in for handwriting
collection (counsel); (2) the real corpus R1; (3) human labelling R2; (4) the student comparison study R4; (5) a decision on the page-quality rule for small photos; (6) Mathpix real unit price (assumed US$0.002 per request).

## 14. Spend of the second evaluation

Ledger `reports/generation/spend_transcription_eval2.jsonl` (US$15 cap for this job; every call logged).

| Engine | Calls | Input tokens | Output tokens | US$ |
|---|---|---|---|---|
| `gpt-5.4-mini-2026-03-17` (two prompts) | 1,444 | 1,915,847 | 534,030 | 3.84 |
| `gpt-5.4-nano-2026-03-17` (metered at twice the listed US$0.20 / US$1.25 per 1M tokens, a deliberate over-count; at the listed price about 0.61) | 724 | 1,062,542 | 319,243 | 1.22 |
| Mathpix `/v3/text` (**assumed** US$0.002 per request; the API returns no cost) | 739 | | | 1.48 |
| **Total** | | | | **6.54** of the 15 cap |

The OpenAI model page marks the nano snapshot deprecated; do not build on it. No call was refused, no error rate beyond three Mathpix
re-requests when a consensus replay hit a cache miss (counted in the 739). Image calls per page: mini about US$0.0027, nano about US$0.0017 (conservative), Mathpix US$0.002, so the two-reader design costs about US$0.0047 per page.
