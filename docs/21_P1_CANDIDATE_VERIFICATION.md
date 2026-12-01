# 21 · P1/P1b candidate verification

> Historical record (v0.9.2 candidate, 8 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

**Candidate:** Prepzy Global v0.9.2 working-tree snapshot  
**Verification date:** 8 November 2026  
**Release status:** Not committed, version-bumped or tagged; the repository-wide benchmark gate remains red.

## Verified

- `python -m pytest`: 175 passed.
- `PYTHONPATH=src python -m prepzy_check.tools content-audit`: exit 0.
- English cartridges: SAT R&W 76, ACT English/Reading 24, GRE Verbal 39, GMAT Verbal 12, IELTS Reading 12, TOEFL 54; all six report zero errors and zero warnings.
- The live-inventory test compares every English cartridge item count and task-type count with `content/english_blueprint.json`.
- The exam tutor starts from authenticated, stored wrong attempts for SAT R&W, ACT English, GRE Verbal and GMAT Verbal.
- The tutor start and thread-read routes reject missing and forged Bearer tokens; ownership, paid plan, minor/guardian consent, usage accounting and guard fallback are covered by tests.
- `python -m compileall -q src doubt_solver_app`: passed.
- Node syntax check of the inline script in `web/app.html`: passed.
- `git diff --check`: passed.

## Not verified / release blockers

- The required `PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 6` exits 1, with 30 failing maths slices. Most fail the 1% wrong-verdict/false-alarm upper-confidence-bound gates because clean sample sizes are small (typically 6–36 cases, versus approximately 299 zero-alarm cases needed for a one-sided 95% upper bound below 1%). GMAT Quant off-bank Algebra attribution is 63.8%, below the 90% gate; some off-bank slices also fail localisation and abstention limits.
- The repository-wide content audit exits 0 but emits existing mathematics warnings (including unmapped legacy traps and items without machine-verifiable key contracts). English banks have no content-audit warnings.
- The six English banks are starter banks, not full exam pools. IELTS Listening/Writing/Speaking, TOEFL Listening/Email/Academic Discussion/Speaking, GRE Analytical Writing, and ACT optional Writing are not yet student-ready. SAT and GMAT subskill depth is still insufficient for reliable diagnostics/full mocks.
- Verbal scaled scores and IELTS/TOEFL writing/speaking scores remain disabled/abstain until calibrated.
- The tutor's guard is a conservative answer/numeric consistency filter with a static-solution fallback; it is not a semantic proof of every prose statement. This limitation must remain visible.

## Release decision

Do not tag or publish this candidate as a release. Fix the existing maths benchmark attribution cases, expand the benchmark's independent clean samples to meet confidence thresholds, then rerun all required gates. English open-response/audio content and calibration remain separate follow-on work within P1.
