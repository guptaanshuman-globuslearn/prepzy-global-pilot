# Prepzy Global MVP v0.4

> Historical record (v0.4, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Release focus

This release moves the project from a feature prototype toward a measurable autonomous-assessment system.

### 1. Deterministic commercial content audit

`prepzy_check.content_audit` validates every shipped question for:

- answer/key consistency
- choice cardinality
- trap answers that accidentally equal the correct answer
- missing numeric keys
- malformed difficulty values
- missing machine-checkable evidence
- weak or unmapped trap metadata

The audit found and fixed one real shipped-content defect in `gre-alg-004`: its trap incorrectly used `D`, which was one of the correct answers. The invalid trap was removed.

### 2. Quant release audit

`prepzy_check.release_audit` combines content integrity and the existing labelled benchmark into one release report.

Run:

```bash
PYTHONPATH=src python -m prepzy_check.tools content-audit
PYTHONPATH=src python -m prepzy_check.tools release-audit --per-template 2 --seed 7
```

The production gate intentionally remains closed until each measured slice has sufficient representative evidence for the 99.995% target.

### 3. English calibration is now criterion-aware

Overall score accuracy is no longer enough. Production calibration records must contain evidence for every rubric criterion used by the task.

Legacy overall-only calibration records cannot release a score.

The registry is keyed by:

- task
- model version
- calibration version
- overall benchmark evidence
- every rubric criterion

### 4. Test suite

Current local regression suite:

```text
103 passed
```

Python compilation also succeeds across the application and test code.

## Release policy

Green unit tests do not imply a 99.995% real-world accuracy claim. The production gate requires representative labelled holdout evidence, separately for each examination/task slice, and uses a one-sided 95% Clopper-Pearson upper confidence bound.

The product must abstain when the evidence is insufficient.
