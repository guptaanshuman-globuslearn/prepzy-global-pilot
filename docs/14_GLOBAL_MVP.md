# Prepzy Global MVP — launch architecture

> Historical record (v0.5 to v0.7, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Product A: Prepzy Quant

SAT Math first, then GMAT Quant/Data Insights and GRE Quant. The existing proof-gated step checker is
retained as the core differentiator.

### Release contract

- Deterministic mathematical proofs decide whether a typed step is wrong.
- OCR/vision may propose a transcription but never supplies the verdict by itself.
- Ambiguous handwriting causes a confirmation state, not a false accusation.
- Off-bank extraction is accepted only after code verification.
- The production error target is 0.005% or lower (99.995% accuracy), evaluated with a 95% upper
  confidence bound on a representative holdout set.
- A development benchmark pass is not a production accuracy claim.

## Product B: Prepzy English

IELTS and current TOEFL task formats. The English engine is rubric-specific rather than a generic
essay grader.

### Release contract

- Each task has its own rubric and score scale.
- Model scores are stored with evidence and model/calibration versions.
- No client can submit its own score to the API.
- Without calibration evidence the service returns `abstain`, not a fabricated score.
- Short or invalid responses are rejected before model scoring.
- Speaking adds audio-quality and transcription gates before a score can be released.

## Dataset policy

Every imported record must carry source and licence metadata. Publicly downloadable does not mean
commercially trainable. Research-only datasets are used for research/benchmarking unless a separate
commercial licence is obtained.

Commercial question banks are generated from original templates and independently verified. Official
exam questions are not scraped into the commercial bank.

## First-month revenue experiment

Do not wait for a perfect five-exam platform. Launch a narrow paid beta with:

1. SAT Math diagnostic + targeted practice + proof-gated working checker.
2. GMAT Quant diagnostic + targeted practice as the premium second cartridge.
3. IELTS Writing/Speaking score-improvement beta only after calibration evidence supports the first
   paid release tier.

The product should sell an outcome (target-score improvement) rather than unlimited AI usage.

## Non-negotiable telemetry

- diagnostic score and target score
- practice-to-mastery conversion
- recurring misconception rate
- time per question
- question abandonment
- mock-test completion
- score improvement after 7/14/30 days
- trial-to-paid conversion
- paid retention/refund rate
- model/provider/version on every AI-assisted assessment
- abstention and confirmation rate
- independently verified false-alarm rate

## Current code verification

The current repository passes the automated test suite with 90 tests. This is an engineering regression
result, not a claim of 99.995% real-world accuracy. The strict production gate is deliberately still
closed until representative labelled validation data exists.
