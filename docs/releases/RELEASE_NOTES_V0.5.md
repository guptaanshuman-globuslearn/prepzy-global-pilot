# Prepzy Global MVP v0.5 — Global Reliability Leap

> Historical record (v0.5, 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## What changed

v0.5 is not a UI-only increment. It strengthens the assessment engine's reproducibility and the
student learning loop.

### Release identity
Every release can now be fingerprinted across source code, question cartridges and tests. A stale
release record cannot be silently treated as evidence for a different build.

### Adaptive learning 2.0
Recommendations now distinguish:
- repair — recurring misconception correction;
- practice — targeted weak-skill work;
- retention — spaced recheck after a meaningful interval;
- transfer — harder application after mastery.

### CI
The repository now has a multi-Python CI matrix, deterministic compilation, regression testing,
content audit and security-oriented checks.

## Important limitation
The 99.995% target remains a release gate, not a marketing claim. The current synthetic benchmark
is far below the evidence required for such a claim, and real handwritten student work remains the
critical validation path.
