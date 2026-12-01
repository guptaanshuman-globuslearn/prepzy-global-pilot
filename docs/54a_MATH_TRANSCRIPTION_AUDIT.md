# 54a · Mathematics Handwriting Transcription MVP: repository audit and implementation plan

Status: approved 13 Nov 2026 (GitHub option a; keep photos 30 days; vendor terms for minors confirmed). Implemented as described in docs/54. This is the audit as presented, kept for the record. Prepared against the Mathematics Handwriting
Transcription MVP Build Specification v1.0 (13 November 2026).

## 0. What was audited, and a blocker found first

| Item | Finding | Evidence |
|---|---|---|
| Git repository on the Desktop | One commit on `main`: `f0c8971` "Initial release: Prepzy Global Exams v0.21", remote `git@github.com:arunreddy1989/Prepzy-Global-Exams.git` | `.git/logs/HEAD`, `.git/config` |
| What that commit contains | **Not v0.21.** The index holds 409 files: 86 files in `src/prepzy_check/` (v0.21 has 132), no `migrations/` folder, no CMS, AI cost, memory, reports, platform or limits modules, no `Dockerfile`, `requirements.lock` or `docker-compose.yml`, 64 test files (v0.21 has 112), `web/app.html` of 209 KB (v0.21: 324 KB), and a committed `.DS_Store`. The README and CHANGELOG at the root are from 0.19.2. It is a v0.15-era code tree with newer documents on top. | `git ls-files` on the staged `.git/index`; listing of `Desktop/prepzy-global/src/prepzy_check` (file dates from 9–10 Nov, v0.15) |
| Code actually audited | `prepzy-global-v0.21.0-dev.zip` from the same folder: the newest complete tree (CHANGELOG 0.21.0-dev; `pyproject` still says 0.19.2rc1) | unpacked and committed locally as a snapshot |
| Working tree status, other branches | Could not be read: no shell access to your computer in this session, only file listing and copying. GitHub could not be reached (private repository, no credentials here). | — |
| Baseline tests on v0.21.0-dev (SQLite, Python 3.13, SymPy 1.14, Pillow 12.3, FastAPI 0.162, Pydantic 2.13) | **1,585 passed, 1 failed, 14 skipped** (42 browser tests deselected). The failure: `tests/test_guardian_gates.py::test_every_route_is_classified…` — the v0.21 route `/v1/platform` was never classified. | full run, 13 minutes |

**Decision 0 (blocks everything else):** the GitHub `main` branch must be replaced with the real code
before a feature branch is cut from it. Options: (a) push the v0.21.0-dev tree as a new commit on `main`
(simple; history before it stays only in the bundles); (b) restore full history from
`prepzy-history-v0.19.2.bundle` and add the v0.20/v0.21 changes on top as commits (keeps history; more work,
and the v0.20/v0.21 changes exist only as a zip, so they become one commit). I recommend (b) if history
matters to you, otherwise (a). Either way, also fix the `/v1/platform` test and remove `.DS_Store`.

## A. Repository audit

Classification: **Working** = exists and a test exercises it; **Partial** = exists but misses a spec
requirement; **Broken** = exists and fails in a supported configuration; **Missing**; **Not verified** = could
not be confirmed here.

| Capability | Status | Where (file · function) | Evidence and notes |
|---|---|---|---|
| Photo upload, single and several photos | Working | `api.py` · `check_photo`, `check_photo_preview`; `web/app.html` `<input id="photos" … multiple>` | Up to `MAX_PHOTOS = 4`, 8 MB each. Tests: `test_photo_review_upgrade.py` (5 tests). |
| Page order | Partial | same | Order is the browser's file order; no reorder or replace-a-page step. |
| Image validation, EXIF rotation, metadata stripping, resize | Working | `engine/pipeline/reader.py` · `prepare_image` | Rejects decompression bombs and unknown formats; re-encodes to JPEG. |
| HEIC / HEIF | **Broken in production** | `reader.py` registers `pillow_heif` only if installed; `requirements.lock` (the Docker image) does not contain it | iPhone photos fail with "invalid or unsafe image upload". The browser picker also offers AVIF, BMP and GIF, which the server always rejects. |
| Page detection, perspective flattening, shadow removal | Partial (off) | `engine/pipeline/scan.py` · `enhance`, `find_page`, `_flatten` | Needs OpenCV, which is not in the production lock; `enhance=False` by default. Returns no transform record. |
| PDF and multi-page PDF | **Missing** | — | No PDF handling anywhere in `src/`. |
| Original evidence kept | **Missing (by design)** | `api.py` · `check_photo_preview` stores only OCR text in `photo_check_previews` | Photos are never stored; OCR text is deleted after 20 minutes (`retention.PHOTO_PREVIEW_MINUTES`). The privacy notice promises this: "We do not store the photo itself" (`site_legal.py` line 75). |
| Content hash of the upload | Missing | — | |
| Digital ink in Prepzy Global | **Missing** | `web/app.html` has no canvas or pointer handling | The handwriting pad built for Prepzy.ai (`Prepzy_Ink_v2`, a separate Next.js codebase) exports a PNG; strokes are kept only in the browser and have no timestamps. |
| Reader adapters | Working | `plugins.py` · `PhotoReader` protocol, `MathpixReader`, `VisionLLMReader`, `TranscriptReader` | Mathpix asks for `improve_mathpix: false`. Tests: `test_v15_hardening.py` (Mathpix line data, fail-closed). Reader is chosen in `api.py` `_app_from_env` (Mathpix if its keys are set, else the vision model) and the CMS route `photo_reading`. |
| Vision-model transcription prompt | Working, with a risk | `engine/prompts/read_working.md` | Says "transcribe exactly, including mistakes". But it also asks the model to *complete* continuation lines ("= 2x + 6" → full statement) in the `sympy` field, and the question text is sent "for context only" (`VisionReader.read`). Both are interpretation inside transcription. |
| Literal LaTeX wins over the model's "corrected" form | Working | `engine/pipeline/transcription.py` · `reconcile` | If the model's `sympy` disagrees with what its own LaTeX says, the LaTeX is kept and confidence drops to 0.5. This is an existing silent-correction guard. |
| Faithful LaTeX → checkable conversion | Working | `engine/pipeline/latex.py` · `latex_to_checkable` | Refuses prose, two equations on a line, ± and table rows instead of guessing. |
| Line confidence and "confirm before checking" | Working | `engine/config.py` `read_confirm_threshold = 0.70`; `orchestrator.py` ~l. 569–680 → `NEEDS_READING_CONFIRMATION`; `checker.py` `_decide` → `confirm_reading` | Thresholds are hand-set, not calibrated; the preview screen uses a different cut-off (0.8, `api.py`). |
| Multiple candidate readings | Partial | `Step.alternatives`, `Step.readers`, `reading_method` (`engine/domain/models.py`); `disambiguate.py` · `lookalike_readings`, `plausible_misreading` | No reader fills `alternatives` (Mathpix gives one reading; there is no multi-reader ensemble — `ParallelPageReader` is referenced in a comment but does not exist). `checker.read_working` then **drops** `alternatives`, `readers` and `bbox`. The look-alike prompt only offers the reading that makes the step *correct* (it uses SymPy to find it): the student is asked, never overridden, but the choice offered is biased toward the right answer (spec 8.3, 8.5). |
| Source anchors (line → page region) | Partial | `Step.bbox` (fractions of the *prepared* image) | The vision model invents the box; Mathpix's line contours are ignored; there is no transform back to original pixels; `checker.read_working` drops the box. Nothing is shown to the student. |
| Student review and correction | Working, not versioned | `check_photo_preview` → `GET …/preview/{id}` → `check_photo_confirm`; `app.html` review screen | The student edits all lines as free text; the edited text is checked as typed working. The original reading and the edits are not kept side by side; no version history; one ticket per check, reused safely on retry. |
| Structured maths representation | Partial | `sympy` strings per line; `engine/pipeline/mathparse.py`, `notation.py` | Parsed only inside the verifier, at check time. No stored, typed expression tree; parse failures are not recorded as a state. |
| Multi-line working | Working (typed and read lines) | `checker.run_engine`, `orchestrator` transitions | Line order = reader order. No layout model. |
| Verification (SymPy-first, answer key, traps, first wrong step) | Working — **protected** | `engine/pipeline/verifier.py`, `orchestrator.py`, `transitions.py`; `prepzy_check/checker.py` · `check`, `_decide`, `_independent_transition_mistakes`; `answers.py`, `key_check.py` | Large test coverage; release gate 36/36 (`reports/v019.md`). |
| Benchmark harness for real photos | Partial | `photo_benchmark.py` · `run_photo_benchmark` | Measures character error, exact line, exact solution, false "proven wrong", first-wrong-line localisation, abstentions. No symbol error, structure, silent-alteration, calibration, latency or cost. No data: it holds no photos by design. Tests: `test_photo_benchmark.py` (2). |
| Fail-closed on consent and AI budget | Working | `require_external_check_consent`; `ai_cost.py`; `ai_paused_error` | Minors without consent never reach a reader; refunds on failure. |
| Logs free of student content | Partial, not verified end to end | `reader.py` logs only line numbers; access log in `observability.py` | Not audited across all modules in this pass. |
| CI | Exists, never run on GitHub | `.github/workflows/ci.yml`, `nightly.yml`, `deploy.yml` (in v0.21 zip only) | The GitHub commit contains one workflow file from v0.15. |

## B. Current architecture and data flow

```
 Browser (web/app.html)                    API (api.py)                              Engine (src/engine)
 ───────────────────────                   ─────────────                              ────────────────────
 photos (≤4, JPEG/PNG/WEBP; HEIC fails)
   │ POST /v1/check/photo/preview ───────► consent · billing.consume
   │                                       checker.read_working ─► PhotoReader.read ─► prepare_image (rotate, strip, resize)
   │                                                             (Mathpix | vision model)  └─► reader ─► reconcile (literal wins)
   │                                       ◄─ lines, confidence   (alternatives, bbox, readers DROPPED here)
   │                                       photo_check_previews: OCR text only, 20 min; photo itself never stored
   │ ◄── editable lines
   │ student edits all lines as text
   │ POST /v1/check/photo/confirm ───────► run(CheckRequest(working_text=edited lines))
   │                                         = the TYPED path ──────────────────────► orchestrator: SymPy proofs, judge,
   │                                                                                   confirm-reading gate, first wrong step
   │ ◄── CheckResult (verdict, first_wrong_step, mistakes, remediation)
```

There is also `POST /v1/check/photo`, which reads and checks in one call (no review step); the
confirm-reading gate inside the engine still applies.

## C. File-by-file gap analysis (mathematics MVP)

| Spec requirement (P0) | Gap | Where it would go |
|---|---|---|
| Preserve original photo, PDF or ink, with hash (L0) | Missing; conflicts with the current privacy notice | new `transcribe/store.py`, migration 0014, `site_legal.py` (after decision) |
| Multi-page PDF | Missing | new `transcribe/ingest.py` (PDF rasterisation) |
| HEIC in production | Broken | `requirements-prod.in`, `requirements.lock` |
| Derived views with a recorded transform back to original pixels | Missing | new `transcribe/ingest.py`; additive helper next to `prepare_image` |
| Recognition runs and candidates kept, append-only (L1) | Missing (only 20-minute text) | new `transcribe/store.py` |
| Source anchors per line | Partial (model-invented box, then dropped) | `plugins.py` `MathpixReader` (keep line contours, additive); new `transcribe/anchors.py` |
| Several candidates per ambiguous line | Partial | new `transcribe/pipeline.py` (look-alike candidates generated **without** SymPy; reader disagreement) |
| Line states accepted / needs_confirmation / partial / unreadable / failed | Partial (one status per check) | new `transcribe/pipeline.py` |
| Versioned resolved transcription (L2), confirmations as events | Missing | new `transcribe/store.py`, `transcribe/routes.py` |
| Typed maths structure per version (L3), parse failures kept | Partial | new `transcribe/structure.py` (SymPy `parse_expr(evaluate=False)` via the engine's own notation rules, stored as a tree; no simplification) |
| Handoff to the checker with input signature; stale results invalidated | Missing | new `transcribe/routes.py` calling the existing `run(CheckRequest(working_text=…))` |
| Tests preventing silent correction | Partial (`reconcile` tests) | new `tests/test_v22_transcription_*.py` |
| Digital ink | Missing in this app | P1 (see E) |

## D. Proposed implementation architecture

One new package beside the existing code, upstream of the checker. Nothing in the trusted path changes.

```
web/app.html (photo review screen, P0: crops + choices)
      │
      ▼
src/prepzy_check/transcribe/            NEW
  routes.py     POST /v1/transcriptions (photos | PDF | ink JSON)        → submission + run + version 1
                GET  /v1/transcriptions/{id}                             → lines, candidates, anchors, states
                GET  /v1/transcriptions/{id}/pages/{n}                   → page image for the overlay (owner only)
                POST /v1/transcriptions/{id}/confirm                     → new version (choice | "neither" + typed edit)
                POST /v1/transcriptions/{id}/check                       → handoff, only when every line is accepted/confirmed
  ingest.py     validate, hash, PDF → pages, HEIC, prepare + transform record (orientation, scale)
  pipeline.py   reader adapter → candidates per line → line states → version 1 (automatic policy)
  anchors.py    reader boxes/contours → original-pixel polygons; type: "measured" (Mathpix contour) or "model_estimated"
  structure.py  per-version expression tree, parse status; no simplification
  store.py      tables below; append-only runs; versions with parent links
      │ handoff = existing run(CheckRequest(working_text=<version lines>))   ← trusted path unchanged
      ▼
checker.py / engine (PROTECTED, untouched)
```

Data (migration `0014_transcription.sql`, existing `Store`, SQLite and PostgreSQL):
`tx_submissions`, `tx_assets` (original bytes + SHA-256 + retention deadline), `tx_pages` (derived view,
transform JSON, quality), `tx_runs` (reader, model, version, config, timings, cost), `tx_candidates`
(line, rank, literal LaTeX, checkable form, score + score type, anchor), `tx_versions` (parent, method:
auto / student_selected / student_entered, actor, time), `tx_structures`, `tx_handoffs` (version signature,
verifier version, result id, stale flag). Every student-keyed table goes into `erasure.py`, `retention.py`,
the export and `tests/test_guardian_gates.py`, per the project rules.

Choices that keep it small:

- **No new service, database or queue.** Processing stays synchronous as today, pages prepared in parallel
  on the existing bounded pool (`reader.prepare_images`), with a per-request page cap (proposed 10) and timeout.
- **Original bytes stored in the existing database** with a short retention, not object storage — acceptable
  at today's volume; revisit before scale.
- **Feature flag** `PREPZY_TRANSCRIPTION_V2` (off by default). The current preview/confirm routes keep working.
- **Line-level, not symbol-level, anchors in the MVP.** Mathpix returns line contours; symbol-level positions
  need a different recogniser and are P1.

## E. Minimal development plan

**P0 — vertical slice (photo and PDF)**

1. Fix the repository baseline (Decision 0), fix the `/v1/platform` test, cut `feature/math-transcription`.
2. Ingest: validation, SHA-256, PDF rasterisation, HEIC in the image, transform record. Tests with synthetic images and PDFs.
3. Store + migration 0014 + erasure/retention/export/guardian gates. Tests.
4. Pipeline: reader → candidates (look-alike alternatives generated by shape only, never by SymPy), line states, version 1. Mathpix contours kept as measured anchors.
5. Confirmation → new versions; "neither" → student-typed line marked `student_entered`.
6. Handoff through the existing typed path, with input signature and stale-result invalidation.
7. Review screen in `app.html`: page with line overlays, crop per uncertain line, neutral choice order (literal reading first, then alternatives; never "the correct one" first), "neither".
8. Adversarial no-silent-correction suite (see G) and the existing full suite after each step.

**P1**

- Digital ink in Prepzy Global: port the pad as plain JavaScript into `app.html`; send strokes with timestamps and pointer type; render server-side; anchors are stroke ranges. Optionally Mathpix's stroke endpoint as a reader.
- Second reader for genuine candidates (Mathpix + vision model; disagreement → needs_confirmation).
- Symbol-level anchors; calibrated thresholds from the pilot corpus; more notation; consented adaptation.

## F. Dependencies

| Dependency | Why | Licence (verify before adding) |
|---|---|---|
| `pypdfium2` (pinned, hashed) | PDF → page images, bounded pages and DPI, no system libraries | Apache-2.0 / BSD-3 (PDFium). Avoid PyMuPDF: AGPL. |
| `pillow-heif` (into the production lock) | iPhone HEIC photos; code already expects it | BSD-3; bundled libheif is LGPL |
| Nothing else for P0 | OpenCV page flattening stays off: its transform is not reliably invertible for anchors | — |

Mathpix and the vision model are already integrated; no new vendor.

## G. Test and benchmark plan

Tests (CI, synthetic or consented de-identified fixtures only; no network):

- Ingest: each format, oversize, bombs, PDF page cap, page order kept, hash stable, original bytes never modified.
- Anchors: transform round-trip (rotation, scale) within 1 px; model boxes typed `model_estimated`.
- Versions: confirmation creates a child version; original run untouched; erasure removes everything.
- Handoff: blocked while any deciding line is unresolved; a new version marks the earlier check result stale.
- **No silent correction** (adversarial): a scripted reader returns wrong working (wrong sign, dropped term, `3x = 14`, wrong exponent); assert the stored literal, every candidate list and the handed-off text equal what was "written", that the answer key, SymPy and the solver are never consulted to choose a candidate, and that the literal reading is always offered first.
- Protected-path regression: the full existing suite, unchanged, plus the release gate.

Benchmark (extend `photo_benchmark.py`; report by error type and image quality):

symbol error rate, expression exact match, structure match (tree), line order, anchor overlap (IoU),
silent-alteration rate on deliberately wrong working, first-wrong-step accuracy, false "wrong" rate,
calibration (ECE, Brier) and risk–coverage, latency and cost per page. Baselines on identical inputs: the
current configured reader, Mathpix, one specialist handwritten-maths model with a verified licence, one
vision-language model. Data: a consented pilot corpus (spec 10.1: 200–300 pages, 1,000+ labelled lines,
split by writer); public sets only within their licences (FERMAT, which the code already cites in
comments, for internal diagnostics only after its licence is confirmed).

## H. Risks, unknowns and decisions needing your approval

| # | Decision | Recommendation |
|---|---|---|
| 0 | GitHub `main` holds the wrong code | Replace it first (option a or b above). |
| 1 | Keeping original photos contradicts the privacy notice ("We do not store the photo itself") | Keep originals for a short, stated period (proposal: 30 days, or until the check is deleted), only for the overlay, corrections and re-reading; separate opt-in consent for use in benchmarks; update the privacy text; guardian consent rules unchanged. Needs your and counsel's sign-off. |
| 2 | Vendor terms for minors' work (Mathpix, vision model) | Confirm retention and no-training settings in writing before real student work is sent (already a `[CONFIRM]` item in the legal draft). |
| 3 | Question text sent to the reader "for context" | Turn off for the transcription path by default; measure the effect in the benchmark before deciding. |
| 4 | The look-alike prompt offers only the reading that makes the step correct (uses SymPy) | It lives in the protected orchestrator. Leave it as is for P0; the new pipeline generates its own candidates by shape alone. Revisit after measurement. |
| 5 | The vision prompt completes continuation lines in the checkable form | Keep the literal LaTeX as the stored transcription; record the completed form as interpretation. No prompt change without a benchmark. |
| 6 | Digital ink is absent in Prepzy Global | P1, as above. |
| 7 | Synchronous processing of multi-page PDFs | Cap pages per request; move to a job only if measured latency requires it. |
| 8 | Pilot corpus collection and annotation | Owner to arrange consented samples; I can provide the annotation template and scoring. |
| 9 | Patent-relevant experiments | Logged separately in `docs/invention-log.md` (dates, what was tried, results), with no claims language. |

## I. Files proposed to change

New:
`src/prepzy_check/transcribe/__init__.py`, `routes.py`, `ingest.py`, `pipeline.py`, `anchors.py`,
`structure.py`, `store.py`; `src/prepzy_check/migrations/0014_transcription.sql`;
`tests/test_v22_transcription_ingest.py`, `…_pipeline.py`, `…_versions.py`, `…_handoff.py`,
`…_no_silent_correction.py`; `docs/54_MATH_TRANSCRIPTION.md`; `docs/invention-log.md`.

Modified (small, additive):

| File | Change |
|---|---|
| `src/prepzy_check/api.py` | mount the router behind `PREPZY_TRANSCRIPTION_V2` |
| `src/prepzy_check/plugins.py` | `MathpixReader`: keep each line's contour as a measured box (additive field) |
| `src/engine/pipeline/reader.py` | new `prepare_image_with_transform` beside `prepare_image` (old function unchanged) |
| `src/prepzy_check/erasure.py`, `retention.py` | new tables |
| `src/prepzy_check/config.py` | flag, page cap, retention period |
| `tests/test_guardian_gates.py` | classify new routes (and fix `/v1/platform`) |
| `requirements-prod.in`, `requirements.lock`, `pyproject.toml` | `pypdfium2`, `pillow-heif` |
| `web/app.html` | review screen overlay and choices (P0 step 7); photo picker formats aligned with the server |
| `src/prepzy_check/site_legal.py` | privacy text, only after Decision 1 |

Not touched (protected): `engine/pipeline/verifier.py`, `orchestrator.py`, `transitions.py`,
`disambiguate.py`, `transcription.py`, `latex.py`; `prepzy_check/checker.py`, `answers.py`, `key_check.py`,
`misconceptions.py`.
