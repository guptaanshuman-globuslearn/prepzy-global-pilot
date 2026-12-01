# Prepzy Global v0.9.2 — next-upgrade candidate report

> Historical record (v0.9.2 candidate, Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Status: **unreleased development candidate**. This work builds on the P0-priority ZIP and focuses on the student photo-check journey, learning-flow handoffs, and measurement. It does not change the fail-closed verdict policy or weaken the benchmark gate.

## What changed

### Student product and UX
- Added a two-step photo flow: upload/read, then student review and correction, then verification of the confirmed text.
- Added up to four photo inputs (the app downsizes browser-readable images to a 2,000 px long edge; unsupported HEIC/HEIF receives a clear conversion instruction).
- Added editable OCR text and a review warning for lines whose reader confidence is below the configured attention threshold. The UI says confidence is an estimate, not a calibrated accuracy score.
- Added a short-lived, account-bound, single-use preview ticket. A photo check unit is consumed before the paid reader call; confirmation reuses that unit rather than charging twice. The original photo bytes are not persisted in the ticket table.
- Preserved the student's edited OCR text across a page refresh in tab-local session storage. Opening a different question clears the old draft to prevent cross-question reuse.
- Added checker handoffs from incorrect practice feedback, mock review, and mistake-notebook entries where the existing question/attempt context is available.
- Redirected the legacy `/check` URL to the authenticated student app at `/#check`.
- Increased the typed-work request limit to align with the student app's 12,000-character input limit.

### Measurement and accuracy evidence
- Added privacy-minimised route latency logging for typed check, legacy photo check, photo preview/read, and photo confirmation. Responses expose `X-Prepzy-Latency-Ms`; the UI separates photo read/upload time from verification time.
- Added `src/prepzy_check/photo_benchmark.py`, a harness for consented, human-labelled real-photo datasets. It reports character error rate, line and full-solution exact match, proof-backed false-wrong rate with a 95% Wilson interval, first-wrong-line localisation, and abstention.
- Added documentation for the benchmark manifest and operator latency aggregation.

### Data-retention limitation
- OCR transcription and question reference are stored in SQLite temporarily so a page refresh can restore the preview. Access expires after 15 minutes, but physical deletion is currently lazy (on a later photo preview/confirmation request), not guaranteed by a scheduled retention worker. Add scheduled purging and align this with the broader P1 data-lifecycle work before public launch.

## Files changed relative to the P0 baseline

Changed: `CHANGELOG.md`, `README.md`, `docs/18_V09_STUDENT_APP.md`, `src/prepzy_check/api.py`, `src/prepzy_check/app_routes.py`, `src/prepzy_check/billing.py`, `src/prepzy_check/db.py`, `src/prepzy_check/mocks.py`, `src/prepzy_check/result.py`, `tests/test_api_and_handoff.py`, `tests/test_v09_student_app.py`, `web/app.html`.

Added: `docs/22_PHOTO_REVIEW_AND_ACCURACY.md`, `src/prepzy_check/photo_benchmark.py`, `tests/test_photo_benchmark.py`, `tests/test_photo_review_upgrade.py`.

## Validation performed

Commands run from the project root:

```text
PYTHONPATH=src python -m pytest tests/test_photo_benchmark.py tests/test_photo_review_upgrade.py tests/test_api_and_handoff.py -q
13 passed in 2.75s

PYTHONPATH=src python -m compileall -q src tests
exit 0

node --check /tmp/prepzy_app.js
exit 0

PYTHONPATH=src python -m pytest -q
183 passed in 22.39s

PYTHONPATH=src python -m prepzy_check.tools content-audit
exit 0; 2,767 items checked; zero content errors; 2,407 warnings

PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 6
exit 1; release benchmark gate remains red
```

The content-audit warnings are concentrated in maths trap/machine-key coverage: ACT Math 153, GMAT Data Insights 153, GMAT Quant 599, GRE Quant 844, and SAT Math 658. Other audited pools in this run had zero warnings. Warnings are not content errors, but they still represent diagnostic coverage gaps.

The benchmark remains red. The GMAT Quant off-bank Algebra slice continues to show 63.8% attribution (30/47), below the 90% gate, with 27.7% abstention (18/65), above the 15% limit. The small `--per-template 6` sample also cannot establish the required 1% false-wrong bound: for example, 24 clean cases with zero observed false alarms still have an upper 95% Wilson bound of 11.7%; roughly 381 clean cases with zero alarms are needed to put the upper end of this two-sided 95% Wilson interval below 1%.

## What this does not prove / remaining work

- No real-photo corpus was supplied. Real-world OCR accuracy, first-wrong-step accuracy on handwriting, and false-wrong rate remain **unmeasured**. The new benchmark harness is ready to run once labelled, consented cases are supplied.
- No model-side latency optimisation was made. The candidate adds instrumentation only. There are no deployment p50/p95 latency results because no production-like provider/deployment benchmark was available.
- Browser end-to-end testing on real devices was not run. FastAPI tests and JavaScript syntax checks are not substitutes for a phone/browser QA pass.
- The known P1 launch blockers remain: guardian consent/minor restrictions, complete account erasure/export and retention controls, authentication lifecycle hardening, content/key exposure protection, payment refund/dispute handling, and production hardening.
- The release fingerprint file is refreshed for this source snapshot, but it is not a release approval. The benchmark fingerprint remains null and no release tag should be created while the benchmark gate is red.

## Suggested manual QA before pilot

1. Sign in as a test student and check a simple typed correct and incorrect solution.
2. Upload one readable page, correct an intentionally misread symbol, refresh the page, and confirm the edit is still present.
3. Confirm the check, then try replaying the same preview ticket; the second submission should be rejected.
4. Test four pages, a large image, an unsupported HEIC file, a slow/failed vision provider, and an account without remaining daily check units.
5. Open the checker from wrong practice feedback, a mock review item, and a notebook entry; verify the correct question context is carried into each route.
6. Capture route latency on the target hosting environment and run the photo benchmark on a consented, labelled phone-photo corpus before making accuracy or speed claims.
