# Archived notes moved from the top of CHANGELOG.md in v0.16

> Historical record (before v0.9, archived 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Unreleased — product UX, feature handoffs and consent-gate candidate (not tagged)
- Made mock-exam availability honest: the student UI only offers a start action when the API returns a configured format, and labels these as practice simulations rather than official exam replicas or score reports.
- Reworked the exam-player header/footer to wrap at tablet and mobile widths, including compact 360–390 px layouts; added front-end regression coverage.
- Restricted Check My Working entry points to supported quantitative cartridges (SAT Math, ACT Math, GRE Quant and GMAT Quant); verbal exam flows route to question explanations instead of a mathematical step checker.
- Improved photo-check usability: high-resolution phone images are accepted up to a 25 MB source limit and downscaled to a 2,000 px long edge; OCR text is shown for confirmation alongside in-session source thumbnails; student corrections survive a refresh for the short-lived preview ticket.
- Added exact misconception-twin drills from the notebook, practice feedback and mock review. Generated-twin IDs can be resolved for subsequent drills.
- Added a spaced remediation state machine: a named misconception needs two correct fresh twins separated by the review interval before it is marked mastered; a wrong recurrence reopens it.
- Added server and UI feature gates for external typed/photo checking. Unknown age, under-13 accounts and minors without recorded guardian consent are blocked before model calls or usage consumption. The app no longer advertises photo checking when no reader is configured.
- Added automated coverage for targeted remediation, feature gates, photo review, unsupported exam modes and frontend contracts.
- Validation: 195 tests pass; Python compileall and JavaScript syntax check pass; content audit has 0 errors and 2,407 warnings. The benchmark remains gate-failing, including small-sample confidence-bound failures and GMAT Quant off-bank attribution at 63.8% vs the 90% requirement. Not tagged or release-ready.

