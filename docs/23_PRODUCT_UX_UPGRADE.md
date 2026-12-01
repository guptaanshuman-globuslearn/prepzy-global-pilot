# Product UX and Feature Integration Upgrade — Unreleased Candidate

> Historical record (v0.9.2 candidate, Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Status: development candidate; not tagged or approved for production.

## Product decisions applied

### 1. Exam availability and truthful claims
- The mock landing page now presents a start action only when `/v1/mocks/formats` returns a configured format for the selected cartridge.
- Unsupported exams receive an explicit explanation and a route to adaptive practice/custom tests.
- Mock exams are described as timed practice simulations, not as full official exam reproductions or official score reports.

### 2. Quantitative checker scope
- Check My Working is exposed only for SAT Math, ACT Math, GRE Quant and GMAT Quant.
- Verbal exam screens use question explanations/review rather than implying that the mathematical step checker supports verbal reasoning.
- Server-side checker rules remain fail-closed; no verdict threshold or benchmark gate was relaxed.

### 3. Photo workflow
- Student can submit up to four working images through the existing photo review route.
- Client-side image preparation handles large phone photos up to a 25 MB source size, scales the long edge to at most 2,000 px and compresses for transport.
- Unsupported HEIC/HEIF files are explained as needing conversion.
- OCR transcription is displayed for student correction with source thumbnails in the current session.
- Corrected transcription is saved in tab-local session storage for short-lived ticket recovery. Source photo bytes are not persisted by this client recovery mechanism.
- Server photo-preview tickets remain account-bound and short-lived; confirmation is idempotent and does not charge a second check unit.

### 4. Targeted remediation and mastery
- Mistake notebook, practice feedback and mock review can start a fresh question linked to the recorded misconception rather than a generic mistake set.
- Generated twin questions can themselves be resolved for subsequent targeted drills.
- A misconception is not marked mastered after one lucky answer: it requires two correct fresh twins separated by the scheduled review interval.
- A later wrong answer reopens the misconception and resets the successful-twin count.
- The UI distinguishes not practised, needs practice, review scheduled and mastered states.

### 5. Age and deployment feature gates
- External typed-check model calls are blocked for unknown-age accounts, under-13s and minors without recorded guardian consent.
- Photo checking is subject to the same conservative age gate.
- The `/v1/me` feature response now tells the UI whether photo reading is actually configured in this deployment; photo checking is not advertised when no reader exists.
- Unavailable modes are disabled in the UI before submission, and the server repeats the checks before model calls/billing.

Important limitation: this release still does not implement a verifiable guardian-consent flow, full date-of-birth verification, or consent revocation. The new controls therefore fail closed; minors cannot self-enable these AI features through the UI. Legal review remains required before public use with minors.

## Files changed in this pass

- `src/prepzy_check/api.py` — passes configured-reader capability into the student feature router and enforces the external typed-check consent gate.
- `src/prepzy_check/app_routes.py` — returns accurate photo/typed feature flags and deployment availability.
- `src/prepzy_check/practice.py` — exact targeted twin sessions, generated-twin resolution and spaced misconception progress.
- `web/app.html` — honest mock availability, quant-only checker gates, photo review UX, mobile exam layout, targeted remediation entry points, age/deployment disabled states.
- `tests/test_targeted_remediation.py` — exact misconception targeting, twin chaining and reopening mastery after relapse.
- `tests/test_check_feature_gates.py` — unknown age/minor blocks, no model call/no usage charge, configured vs unconfigured photo reader.
- `tests/test_photo_review_upgrade.py` — photo review/confirmation, ticket ownership and expiry, legacy route, age gate.
- `tests/test_product_frontend_contracts.py` — student-app feature gates and UI contract regressions.
- `CHANGELOG.md` — candidate change record.

## Validation

Commands run from the repository root:

```bash
PYTHONPATH=src python -m pytest -q
# 195 passed in 23.89s

PYTHONPATH=src python -m compileall -q src
# exit 0

# Inline script extracted from web/app.html:
node --check /tmp/prepzy-v093-app-inline.js
# exit 0

PYTHONPATH=src python -m prepzy_check.tools content-audit
# exit 0; 0 content errors; 2,407 warnings

PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 6
# exit 1; release benchmark remains red
```

Benchmark is not an accuracy pass. With `--per-template 6`, multiple slices fail confidence-bound requirements because there are too few clean examples; GMAT Quant off-bank Algebra attribution remains 63.8% against the 90% gate, and other slices show excessive abstention/localisation failures. No thresholds were weakened.

## Not verified / remaining work

- No full end-to-end browser session on the running app: the local browser environment blocked loopback navigation, and a fresh Playwright Chromium executable was unavailable in this session. UI regression tests and JavaScript syntax checks are not substitutes for device testing.
- The mobile mock CSS was previously rendered at 360 px; the current test suite includes mobile wrapping contracts, but a fresh real-device/browser run is still required at 360/390/768 px and on iOS Safari/Android Chrome.
- No labelled real-photo dataset was run. Handwriting read accuracy, false-wrong rate and first-error localisation remain unknown.
- No provider-backed p50/p95 latency or cost experiment was performed. The code has timing instrumentation from the prior candidate, but no measured performance improvement is claimed.
- The content audit reports 2,407 existing warnings, primarily missing machine-verifiable keys and unmapped traps in quantitative content.
- Guardian-consent verification, account erasure/export/retention job, auth lifecycle improvements, payment edge cases and remaining P1 security items are not completed.
- Content review/approval metadata and calibrated exam score estimates remain separate roadmap items.

## Release recommendation

Keep this as an unreleased product-integration candidate. Do not tag or advertise a verified accuracy improvement until the benchmark gates pass and a labelled real-photo evaluation has been completed. Before external minor access, complete the guardian-consent verification and legal review. Before a wider pilot, run full browser/device E2E, accessibility checks and provider-backed latency/cost measurements.
