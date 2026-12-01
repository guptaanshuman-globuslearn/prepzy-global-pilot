# 72. Human gold set (Phase 1) and the permanent First-Wrong-Step Benchmark: plan

A plan for owner approval, written 18 Nov 2026. Nothing here has been built, labelled or paid for. It implements
`docs/70_NEXT_BUILD_BRIEF.md`, "Human gold set and the permanent benchmark", and uses its metric dictionary and four-level
error taxonomy unchanged. Files: `eval/gold_set/ANNOTATION_RUBRIC.md` (draft rubric), `eval/gold_set/annotation_template.csv`
and `eval/gold_set/annotation_lines_template.csv` (blank).

Why it is needed. All current evidence is synthetic, model-written working that the checker was tuned on
(`docs/59`, `reports/checker_eval/v2_15.md`). Checker V2 finds the first wrong line in about 27% of wrong working it judges and
names the line correctly with about 98% precision; whether either figure holds on real students is unknown. No independent human
has labelled anything. The 90-row calibration set in `eval/checker/calibration/` was solved and read by a model.

## 1. Phase 1 design

### 1.1 Size and composition: 300 cases

300 cases (within the brief's 200 to 300; 200 is the floor if budget forces it, with the same proportions). Three exams, 100
each. Cases are the unit; one case is one question plus one student's written working on it.

| Case type | Per exam | Total | Why it is in |
|---|---|---|---|
| Correct working, standard method | 15 | 45 | false-accusation behaviour (the checker must not call right work wrong) |
| Correct working, unconventional method or skipped steps | 10 | 30 | the "unfamiliar style" risk and the unread-lines question (D27a) |
| One slip (sign, arithmetic, copying, formula, dropped condition, misread) | 25 | 75 | the core first-wrong-line task |
| One conceptual error (a named misconception) | 15 | 45 | misconception accuracy |
| Several simultaneous errors | 10 | 30 | the first of several, masked errors |
| Right final answer by flawed reasoning | 7 | 21 | "correct by luck" must not pass as verified |
| Incomplete working (stops early, large leaps) | 8 | 24 | abstention behaviour |
| Ambiguous working (notation or meaning genuinely unclear) | 5 | 15 | the expected answer is "cannot judge" |
| Outside the supported scope (figure needed, non-numeric, proof) | 5 | 15 | the expected answer is "cannot judge" |
| **Total** | **100** | **300** | |

Correct working is 25% of the set, so false-accusation behaviour is measured, not assumed. Within each exam, spread across
the open skills and across easy, medium and hard (the D14 shape), recorded per case. The case mix is a design choice for
testing, not the mix real students produce; real-session cases (below) are tagged so the natural mix can also be reported.

### 1.2 Typed and handwritten

Reported separately, never pooled. 240 typed (80 per exam) and 60 handwritten (20 per exam), inside the per-exam totals above.
60 handwritten cases cannot support per-exam rates; they give an exploratory estimate of the transcription step's effect only,
with intervals. Handwriting claims need their own later round. Handwritten cases are labelled from the image; the line
transcription is a separate field so a transcription error is distinguishable from a checker error (level 1 of the taxonomy).

### 1.3 Where the working comes from

Priority order, each case tagged with its source:

1. Real working from consented adult pilot sessions (`docs/68`), only where the student agreed to research use in Settings.
   Under-18 students are not used for the gold set unless the guardian also consents in writing to research use; the
   conservative default is to exclude them. This is the only source that shows the real mix of students.
2. Tutor-written realistic working: tutors solve and deliberately err in ways students do, from a written brief. Authors are not
   labellers of the same case.
3. Existing corpus rows (model-written), only as a minority and tagged, because the checker was tuned on that corpus. The
   90 calibration rows are relabelled by humans here (brief requirement); they are marked `source = calibration_v1`.

Target for the held-out split: at least half from sources 1 and 2. If real sessions are too few by the time labelling starts,
the plan says so and the shortfall is filled from source 2, never from model-written working.

### 1.4 Written rubric

`eval/gold_set/ANNOTATION_RUBRIC.md`. In outline: the labeller solves first; every line gets a status (valid, false, gap, not
maths, unclear, after-error); the case gets a verdict (correct, incorrect, correct by flawed reasoning, cannot judge), a first wrong
line, an error type and an optional misconception; a confidence and a note. Lines are pre-split so segmentation cannot cause
disagreement. A gap (an unshown but plausible step) is not a wrong line. A 20-case pilot, not in the 300, is used to test and
revise the rubric before the main labelling; worked examples are added from it.

### 1.5 Two independent tutors and adjudication

- Two tutors label every case independently, blind to each other, to the source of the case (model-written or real) and to any
  software output. Order is randomised per tutor.
- Tutor qualification: at least two years teaching the exam's maths and a screening set of 10 pilot-style cases with at least 9
  agreeing with the lead's key. They are not the authors of the cases they label.
- A third, senior adjudicator resolves every case where the two differ on verdict, first wrong line or error type, seeing both
  labels and notes. The adjudicator writes the reason. Both original labels are kept; the gold label is the adjudicated one.
  A case the adjudicator cannot resolve is labelled `contested`: it is counted and reported, kept out of the point estimates, and
  its effect is shown by a sensitivity analysis both ways. Contested and `cannot_judge` cases are never silently dropped.
- Keys for the question come from the bank's verified solution (SymPy-verified where it exists) or are checked by the adjudicator.

### 1.6 Inter-rater agreement (reported before adjudication)

| Label | Statistic | Target to proceed |
|---|---|---|
| Case verdict (4 values) | Cohen's kappa, plus raw agreement | kappa at least 0.80 |
| Error type (primary) | Cohen's kappa on cases both call wrong | at least 0.70 |
| First wrong line | exact-match rate among cases both call wrong; and, per line, kappa on the line status codes | exact match at least 85%; line-status kappa at least 0.75 |
| Misconception text | agreement after adjudicator maps to the library; reported, no target | none |

Confidence intervals by bootstrap over questions (cases from one question are not independent). Approximate precision: with 300
cases and kappa near 0.8 the 95% interval is about plus or minus 0.07; on the 180 held-out cases about plus or minus 0.09
(calculated from the standard kappa variance, an approximation). Kappa also reported per exam and per input type. If a target is
missed on the 20-case pilot or the first 60 cases, stop, revise the rubric (new version), re-label those cases, and say so in the
report. The targets are proposals, not industry standards.

### 1.7 Split: training, calibration, held-out

Split by question, never by row (one question's working never appears in two splits), stratified by exam, case type and input
type, fixed by a seeded script before any labelling starts and stored in the manifest.

| Split | Cases | Use |
|---|---|---|
| Training / development | 60 (20%) | may be read and used to improve the checker and its prompts; used to train and check labellers |
| Calibration | 60 (20%) | thresholds, abstention policy and the definition checks; may be scored many times |
| Held-out | 180 (60%) | scored once per checker version; never used to tune anything; becomes Benchmark v1.0 (section 3) |

Per exam the held-out has 60 cases, of which 15 are correct working; per case type the cells are small (3 to 8), so Phase 1
reports counts and intervals by exam and by the major groups only.

### 1.8 "Supported, readable" is defined before scoring

As the brief requires, the definition of "supported" is frozen and written into the manifest before any checker is scored on the
held-out set, by someone who has not seen checker results on it. Proposed definition (owner to confirm): typed or transcribed
working; a question with a single exact numeric or closed-form answer; at least two lines of mathematics; no figure needed. The
share of all wrong working in scope is reported next to every supported-subset figure, and the end-to-end view (all wrong
working, abstentions count as misses) is always printed first.

## 2. What Phase 1 can and cannot prove (the rule of three)

If zero errors are seen in n independent cases, the one-sided 95% upper bound on the true error rate is about 3/n (exactly
1 - 0.05^(1/n)). To show an error rate of 0.5% or lower, n must be about 600 zero-error cases (597.6). Even zero errors in 300
independent cases only bound the rate at about 1.0%.

| Independent cases with zero errors | Upper 95% bound on the error rate |
|---|---|
| 45 | 6.4% |
| 100 | 2.95% |
| 150 | 1.98% |
| 180 | 1.65% |
| 300 | 0.99% |
| 600 | 0.50% |
| 1,000 | 0.30% |

What the denominators really are matters more than 300.

- **False accusations** (right working called wrong): the denominator is correct working. Phase 1 has 75 correct cases, 45 in the
  held-out set. Zero errors in 45 bounds the rate only at 6.4%. A 0.5% bound needs about 600 correct workings alone.
- **Wrong verdicts** (wrong working called right): the denominator is wrong working the checker judged, about 135 held-out cases
  at best, so about 2.2% at zero errors. A 0.5% bound needs about 600 of these as well.
- **First-line precision of 98%.** The denominator is the lines the checker names. At the current recall of about 27% the 135
  held-out wrong cases give roughly 36 named lines; if all 36 are right the 95% lower bound on precision is about 92%. To show 98%
  needs about 148 named lines all correct, so the claim cannot be confirmed from Phase 1.
- **Recall gate of 80%.** On 100 supported wrong cases the 95% interval is about plus or minus 8 points, so Phase 1 can show a
  large shortfall (27% against 80%) with confidence, but cannot show a pass at 80% with a narrow margin.

Consequences. Phase 1 is not certification and no public accuracy bound should be quoted from it. It estimates recall and
agreement, exposes failure types, relabels the model-written calibration rows, and shows the checker where it is blind. A
larger held-out round is planned after it (Phase 2): at least 600 independent correct-working cases and 600 wrong-working cases,
about 1,200 cases (section 4), with the stopping rule that a single observed error is reported and the bound recomputed.

## 3. The permanent versioned locked benchmark: Prepzy First-Wrong-Step Benchmark

Name: Prepzy First-Wrong-Step Benchmark, short name PFWS. First version `pfws-1.0`, built from the Phase 1 held-out split.

### 3.1 Structure (proposed; to be created only after approval)

```
benchmark/pfws/
  v1.0/
    cases.jsonl          opaque case id, exam, skill, input type, question text, key, numbered lines (image id for handwritten)
    labels.jsonl         adjudicated gold: verdict, first wrong line, error type, misconception, line statuses, both raw labels, adjudication note
    manifest.json        file sha256 hashes, counts by exam / case type / input type, split rule and seed, rubric version,
                         the frozen definition of "supported", labeller ids (opaque), dates, source tags, known limits
    RUBRIC.md            the exact rubric version used
    SCORING.md           the metric dictionary (docs/70) and the scoring script version
  results/               append-only: one file per (checker version, date, benchmark version); never edited
  errata/                label corrections, each a new file with reasons; the locked files are never edited
  CHANGELOG.md
```

### 3.2 Rules

1. **Locked.** `cases.jsonl` and `labels.jsonl` are hash-pinned in the manifest. A test fails if either changes. A mistaken
   label is corrected by an erratum and a new version (`v1.1`), never by editing a file; old results stay valid against the
   version they were scored on.
2. **Never used for tuning.** No prompt, few-shot example, rule, threshold or training row may be drawn from the benchmark.
   A test checks that no benchmark question id or stem appears in the bank, the corpus, the calibration or training splits,
   or any prompt file (identifier and n-gram overlap). Developers score a checker version on it once per release candidate and
   record the result; repeated scoring to tune is a breach to be reported.
3. **Every checker version is scored on the same locked benchmark**, with the full metric set (both views, the four-level taxonomy,
   numerators, denominators, intervals, by exam, case type and input type), including the version currently live (v1 typed),
   so versions can be compared.
4. **A fresh holdout every cycle.** Each cycle collects a new, never-seen holdout (new questions, ideally new real sessions),
   labelled the same way. A version is scored on the locked benchmark and on the fresh holdout; a large drop on the fresh holdout is
   the overfitting alarm. After use, a fresh holdout is folded into the next locked version (`v2.0`) and a newer fresh set is
   collected.
5. **Versions are additive and dated.** Questions are added, never swapped out silently; each version states which cases are new.
6. **Privacy.** Real student working is de-identified (no names, emails or account ids; opaque case ids; the link to a consented
   session is held by the owner outside the repository), used only where the student agreed to research use, and removable
   on request until the version is locked (after locking, a withdrawal removes the case in the next version and the case is
   marked withdrawn; owner to confirm this policy and make sure the consent wording says so).
7. **Claims.** Any public statement about first-line performance cites the benchmark version, the metric dictionary definition
   and its limits, and is not made from Phase 1 alone (`docs/70` release gates: precision 98%, supported recall 80%, 75% per
   exam, 70% per major error category, no observed incorrect accusations with bounds).

Size: Phase 1 produces a held-out locked set of 180. It is small; the benchmark is expected to reach the 1,200-case scale of
Phase 2 over two or three cycles. Until then results are labelled "Benchmark v1.0 (180 cases)".

## 4. Labellers and budget: options and rough costs (all assumptions)

No quotes were obtained. Hourly rates and times below are planning assumptions to be replaced with real quotes before approval.
All amounts in US dollars and no model-call cost is included (no model labels the gold set; model pre-annotation is avoided
because it would contaminate the labels).

Time assumptions: 8 minutes per case per tutor on average (more for handwritten and multi-error cases); adjudication 12 minutes
per disputed case, with 30% of cases disputed at first (to be measured in the pilot); rubric pilot of 20 cases for each
tutor plus a 4-hour training and qualification; building the cases (tutor-written source) 10 minutes per case; 15% overhead for
coordination and tooling.

| Phase 1 item | Hours (assumed) |
|---|---|
| Two tutors, 300 cases each, 8 min | 80 |
| Adjudication, about 90 cases, 12 min | 18 |
| Pilot, training and qualification, two tutors | 14 |
| Case building (about 150 tutor-written cases at 10 min) | 25 |
| Overhead 15% | about 20 |
| **Total** | **about 155 hours** |

| Option | Who | Rate assumed (US$/hour) | Phase 1 cost range | Notes |
|---|---|---|---|---|
| A. Freelance exam tutors, India or similar | tutors from the owner's network or a tutoring platform | 8 to 20 | about 1,200 to 3,100 | cheapest; screening matters; time zone fits the owner |
| B. Freelance tutors, US or UK | experienced GRE/GMAT/SAT tutors | 25 to 60 | about 3,900 to 9,300 | strongest on exam nuance; adjudicator at the top of the range |
| C. Graduate students or teaching assistants | maths or engineering graduate students | 12 to 30 | about 1,900 to 4,700 | good maths, less exam-specific |
| D. Annotation vendor | managed annotation company | 30 to 80 (managed rate) | about 4,700 to 12,400 | fast, process included; weakest control of independence and tutor quality |
| Mix (recommended to price first) | two tutors from A, one senior adjudicator from B | blended 12 to 30 | about 1,900 to 4,700 | the independent adjudicator should differ from both labellers |

Add, outside the labour above: voucher thank-yous for consented pilot students (owner sets), secure storage and a labelling
tool (a spreadsheet using the two CSV templates is enough for Phase 1), and the owner's time.

Phase 2 (about 1,200 independent cases, double labelled), same assumptions: two tutors 320 hours, adjudication about 72 hours,
case building up to 200 hours (less where real sessions supply the working), overhead about 15%, so about 680 hours. That is
about US$8,200 to US$20,400 on the mix (US$12 to 30 an hour) and about US$17,000 to US$40,800 at option B rates. A cheaper design labels
everything once and double-labels a random 25%; it cuts labelling hours from 320 to about 200 and the total by roughly 18%, but
weakens the agreement estimate and is not recommended for the locked benchmark.

Budget options for the owner: lean (200 cases, option A, about US$1,000 to 2,300); standard (300 cases, the mix, about
US$1,900 to 4,700); strong (300 cases, option B, about US$3,900 to 9,300). The D26 and D12 spend pools do not cover this; it is a
new budget line.

## 5. Sequence and dependencies

1. Owner approves design, labellers and budget; names the adjudicator and the "supported" definition owner.
2. Pilot the rubric on 20 cases; revise; freeze rubric v1.0.
3. Build the 300 cases from consented sessions (after the pilot, `docs/68`) and tutor-written work; fix the split by script.
4. Label, measure agreement, adjudicate, lock the held-out set as `pfws-1.0`.
5. Score the live typed checker and Checker V2 (flag off) on calibration, then once on the held-out set; report with the metric
   dictionary.
6. Plan Phase 2; collect the first fresh holdout.

Steps 3 to 5 need real or tutor-written working: the pilot's consented sessions are the main source, so they run in parallel with
the pilot, not after it (`docs/70`, "Pilot launch"). Nothing in this plan changes the checker or its safeguards.

## 6. Owner decisions needed

1. Approve Phase 1 (300 cases, or 200), the case mix and the typed/handwritten split.
2. Choose labeller option and a budget ceiling; name the independent adjudicator.
3. Confirm the targets for agreement (kappa 0.80 verdict, 0.70 error type) and the proposed definition of "supported".
4. Confirm consent wording that covers research use and withdrawal for the gold set, and the policy for under-18 working
   (default: excluded).
5. Approve the benchmark name, the lock rules and where it lives (`benchmark/pfws/`).
