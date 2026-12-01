# Prepzy Global MVP v0.2

> Historical record (v0.2, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Verification
- 95 automated tests pass.
- Python source and tests compile successfully with `python -m compileall`.
- The test suite includes API, red-team, maths, English scoring, dataset provenance, and upload-boundary tests.

## Hardening changes
- English scoring now rejects non-finite/out-of-scale model scores.
- English criterion scores are withheld when the autonomous release gate is not satisfied.
- English speaking tasks cannot be scored from text alone.
- The HTTP English request is typed and capped at 12,000 characters.
- The API does not call an English model when no eligible server-side calibration evidence exists.
- Calibration release now uses a one-sided Clopper-Pearson upper bound for the exact-error rate.
- Calibration evidence is tied to task and model version through a read-only registry; clients cannot supply calibration flags.
- Question photos are validated, normalized and sanitized before model use.
- Oversized question photos are rejected instead of truncated.

## Important launch status
This is a hardened engineering MVP, not evidence of a 99.995% real-world accuracy guarantee. Production release of any scoring task requires representative benchmark evidence satisfying the calibration gate.
