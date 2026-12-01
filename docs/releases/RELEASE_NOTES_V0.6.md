# Prepzy Global MVP v0.6 — English + Quant Release Candidate Foundation

> Historical record (v0.6, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

This release makes English a first-class product surface instead of a calibration-only stub.

## English now covered

### IELTS
- Academic Reading and Listening objective scoring contracts.
- Academic Writing Task 1 and Task 2.
- General Training Writing Task 1 and Task 2.
- Speaking audio evidence contract.
- Exact four-criterion analytic rubric validation.
- IELTS Writing Task 2 weighting is encoded in application logic.
- IELTS overall band calculation is encoded in application logic.

### TOEFL iBT — post-21-Jan-2026 format
- Reading objective section contract.
- Listening objective section contract.
- Build a Sentence task taxonomy.
- Write an Email.
- Academic Discussion.
- Listen and Repeat speaking task.
- Take an Interview speaking task.
- 1–6 score-scale validation.
- Adaptive practice session primitive (Prepzy-owned; not a claim to reproduce ETS's proprietary adaptive algorithm).

## Safety / scoring policy

- No client-supplied calibration flag can release a score through the HTTP endpoint.
- Productive-task model output must contain exactly the expected criteria.
- Every criterion requires evidence; evidence quality is checked against the submitted response.
- Speaking cannot be scored from text alone.
- Objective sections use deterministic item scoring.
- Uncalibrated or insufficiently evidenced scoring abstains.

## Still deliberately blocked

This release does not claim official IELTS/TOEFL score equivalence or 99.995% accuracy. A commercial score release requires representative, licensed benchmark evidence for each task, model version and rubric version. The release gate remains fail-closed until those conditions are met.
