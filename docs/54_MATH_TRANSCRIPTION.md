# 54 · Mathematics handwriting transcription (v0.22.0-dev, P0)

Built against the *Mathematics Handwriting Transcription MVP Build Specification v1.0*. The audit and plan
that were approved before any code changed are in `docs/54a_MATH_TRANSCRIPTION_AUDIT.md`.

**State: implemented behind `PREPZY_TRANSCRIPTION_V2` (off by default). Not yet benchmarked on real
handwriting. The accept threshold is a placeholder until it is set from the pilot corpus (section 6).**

## 1. What it does

A student uploads photos or a PDF of handwritten maths. Prepzy keeps the original files, reads each page
line by line, shows every line beside the place it came from on the page, and asks the student about every
line the reader was unsure of. Only when every line is accepted or confirmed does the existing checker see
the working, exactly as typed working would be checked. The checker is unchanged.

```
upload ──► ingest ──► L0 originals (bytes + SHA-256)          tx_assets
              │       page views + transform to original      tx_pages
              ▼
           reader (Mathpix / vision model / scripted)          unchanged PhotoReader protocol
              │
              ▼
           L1 runs + candidates (append-only)                  tx_runs, tx_candidates
              │
              ▼
           L2 version 1: lines with state, anchor, reasons      tx_versions (never updated)
           L3 per-version expression trees (interpretation)      tx_versions.structures_json
              │   student: confirm / choose / edit / remove / insert ──► version n+1
              ▼
           status == accepted ?  no ──► 409, checker never called
              │ yes
              ▼
           existing checker (api.run, CheckRequest(working_text=…))
              │
              ▼
           L4 handoff: version, signature, result               tx_handoffs (stale when a newer version exists)
```

## 2. Rules and where each is enforced

| Rule (spec / prompt) | Where | Test |
|---|---|---|
| Never silently change what the student wrote | a reader's literal reading is candidate 1; when the two readers disagree no reading is chosen for the student (18 Nov 2026, docs/65 section 6); reconcile already makes the literal LaTeX win; no shape-lookalike or "corrected" candidates are generated | `test_no_silent_correction_of_a_students_mistakes` |
| Answer key / SymPy / solver / tutor never select a reading (8.5) | `pipeline.py` takes candidates only from the reader; `disambiguate.plausible_misreading` and the checker are not called while reading or confirming | same test (both are patched to raise) |
| Uncertain recognition is not verified input | a version is `accepted` only when no line is `needs_confirmation`/`unreadable`; `/check` answers 409 otherwise | `test_uncertain_line_blocks_the_check_until_the_student_resolves_it` |
| Hypotheses separate from confirmed transcription | candidates live in `tx_candidates` (per run); versions store only the chosen line and its source (`reader`, `student_selected`, `student_entered`) | same |
| Preserve originals | original bytes kept unchanged with SHA-256; views are derived; no enhancement that cannot be inverted | `test_photo_formats_keep_the_original_bytes_and_hash` |
| Source anchors | Mathpix line contours → `measured`; a vision model's box → `model_estimated`; none → `unavailable` (never guessed). Every box is also given in the original frame | `test_every_exif_orientation_maps_view_points_back_to_the_original`, `test_measured_anchor_maps_to_the_original_frame` |
| Question context can bias a reader | not sent unless `PREPZY_TRANSCRIPTION_QUESTION_CONTEXT=1` | `test_question_text_is_not_sent_to_the_reader_unless_turned_on` |
| Versioning and stale results | `UNIQUE(submission_id, version_no)`; confirm needs the current version (409 otherwise); a new version marks older handoffs stale | flow test |
| Same text is not checked or billed twice | handoff signature = SHA-256 of handed-off lines + verifier release | flow test |
| Consent, budget, billing | `require_external_check_consent` on upload and check; `ai_scope` meters model calls; one check unit taken at upload and returned if reading fails | `test_guardian_gates.py`, `test_a_failed_read_returns_the_unit_and_keeps_no_transcript` |
| Student data in erasure, export, retention | all seven `tx_*` tables in `erasure.COVERAGE`; export finds them by their `student` column; retention deletes whole submissions after `PREPZY_TRANSCRIPTION_RETENTION_DAYS` (30) | `test_erasure.py`, `test_export_and_erasure_include_transcriptions_and_retention_deletes_whole_submissions` |
| No student data in fixtures | all test images are drawn by Pillow | — |
| Isolation between students | every query filters on `student`; another student's id answers 404 | `test_another_student_cannot_see_or_change_a_transcription` |

Protected and **not modified**: `engine/pipeline/verifier.py`, `orchestrator.py`, `transitions.py`,
`disambiguate.py`, `latex.py` (`transcription.py` was changed in v0.22.1 with approval, §9); `prepzy_check/checker.py`, `answers.py`, `key_check.py`,
`misconceptions.py`. The one change to an existing reader is additive: `MathpixReader` now passes the line
contour Mathpix already returns as a `bbox` (`plugins._contour_box`).

## 3. Inputs

JPEG, PNG, WebP, HEIC/HEIF photos and PDFs. At most 10 files, 10 pages, 15 MB per file, 40 MB together,
40 MP per image. Pillow's decompression-bomb guard is an error. PDFs are rasterised with `pypdfium2`
(Apache-2.0/BSD-3; PyMuPDF was avoided because it is AGPL). HEIC needs `pillow-heif`, now pinned in
`requirements.lock` (it was missing, so HEIC failed in production). A page that is small, dark or possibly
blurred is **flagged**, never "improved".

Coordinates: `view (x, y) → ÷ scale → oriented original → inverse EXIF orientation → original pixels`; for a
PDF the original frame is PDF points. Verified for all eight EXIF orientations.

## 3a. Written on screen (v0.22.1)

"Write on screen" on the check page is a pad for finger, stylus or mouse, with pages, undo and clear. It sends
each written page as a PNG (what the readers see) plus one digital-ink record (`prepzy-ink-1`: a 1000 x 1400
page frame, and for every stroke its points as `[x, y, ms since the stroke began, pressure]`, the tool and the
device). The record is validated (shape, numbers, at most 5,000 strokes and 400,000 points, no more pages
than were rendered) and stored unchanged as an original with its SHA-256 (`application/vnd.prepzy.ink+json`).
Nothing is smoothed or corrected. The submission's modality is `ink`.

## 4. API (flag-gated; 404 when off)

| Route | Class | Notes |
|---|---|---|
| `POST /v1/transcriptions` (multipart: `cartridge`, `question_id?`, `question_text?`, `files[]`) | model-gated | creates the submission and version 1 |
| `GET /v1/transcriptions/{id}` | account | latest version, candidates per line, pages, originals (hash only), runs, history, result |
| `GET /v1/transcriptions/{id}/pages/{n}` | account | page view JPEG, `Cache-Control: private, no-store` |
| `POST /v1/transcriptions/{id}/confirm` `{version, actions:[{key, action, rank?, text?}]}` | account | actions: `confirm`, `choose`, `edit`, `remove`, `insert_after`; 409 on a stale version |
| `POST /v1/transcriptions/{id}/check` `{version}` | model-gated | 409 `lines_need_you` unless the version is `accepted`; returns the normal check result plus `transcription` |
| `DELETE /v1/transcriptions/{id}` | account | the student discards an upload: originals, readings and versions are deleted now (the check unit used for reading is not returned) |

Error codes: `upload_rejected` (422; the reason is written for students and shown as is), `version_changed`
and `lines_need_you` (409). The app reloads the transcription on either 409 and says why.

`/v1/me` reports `features.transcription_v2`; the student app then uses this flow for photo working and
accepts PDFs. With the flag off the existing photo preview/confirm flow is unchanged.

## 5. Student review screen (`web/app.html`, `renderTranscription`)

Each page is shown with a box on every line that has a position; each line has a crop of its own region.
For a line that needs the student: the reader's reading(s), with **nothing preselected** (18 Nov 2026; on a disagreement between the two readers both readings are offered in a vendor-neutral order and the line has no text until the student chooses or types it, and `confirm` is refused), the reader's other readings,
"None of these: I wrote …" and "This is not part of my working". Labels are neutral: no "probably", no
ranking by what the answer should be. The reason for stopping is given in plain words. Reloading the page
restores the review from the server.

## 6. Benchmark (`transcribe/benchmark.py`)

```
PYTHONPATH=src python -m prepzy_check.transcribe.benchmark corpus/manifest.json --reader mathpix
```
Reports line exact match, auto-accept rate, confirmation rate, **silent alteration rate** (lines accepted
without asking whose text differs from what was written), unnecessary confirmations, latency. Ground truth
must be what the student wrote, mistakes included. **No results on real handwriting exist yet: there is no licensed
handwriting corpus in the repository.** A pilot on synthetic handwriting (silent correction, two readers, Mathpix and OpenAI
models) is in [docs/65_TRANSCRIPTION_PILOT.md](65_TRANSCRIPTION_PILOT.md). Before turning the flag on for students:

1. Collect a consented pilot corpus (separate opt-in, see the privacy text) and type ground truth.
2. Run Mathpix and the configured vision model through the benchmark.
3. Set `PREPZY_TRANSCRIPTION_ACCEPT` so the silent alteration rate is as close to zero as the confirmation
   burden allows; record the numbers and the date here.

## 7. Configuration

| Variable | Default | Meaning |
|---|---|---|
| `PREPZY_TRANSCRIPTION_V2` | `0` | turns the routes and the app flow on |
| `PREPZY_TRANSCRIPTION_ACCEPT` | `0.85` | lower of the two readers' scores needed before an agreed line can be accepted without asking (uncalibrated). Since v0.22.1 a single reader never auto-accepts, whatever its score |
| `PREPZY_TRANSCRIPTION_QUESTION_CONTEXT` | `0` | send the question text to the reader |
| `PREPZY_TRANSCRIPTION_RETENTION_DAYS` | `30` | days before a whole submission is deleted |

## 8. Known limits and next steps (P1)

* Line keys follow the reader's order; a reader that splits or merges lines differently on a re-read
  produces new keys, not a diff. (Between the two readers of one run, lines are aligned spatially, §9.)
* Originals are stored base64 in the database (portable on SQLite and PostgreSQL, no new infrastructure).
  Move them to object storage before volume makes the database the wrong place.
* Processing is synchronous (≤ 10 pages). A queue is only worth adding when pilot latency says so.
* Written-on-screen pages keep their raw strokes (§3a); line anchors still come from the readers, not yet from the strokes themselves.
* The privacy text carries `[COUNSEL TO VERIFY]` for the 30-day retention of originals.
* `pyproject.toml` and `release.py` still say `0.19.2rc1` (unchanged since 0.19.2; bump at release).

## 9. v0.22.1 reliability fixes

| Fix | Behaviour now | Test (`tests/test_v22_transcription_reliability.py`) |
|---|---|---|
| Consensus key | `reading_key` normalises `×`, `\times`, `\cdot` to one multiplication token and never deletes it; spaces between digits are kept as a separator. `2*3` ≠ `23`, `a*b` ≠ `ab`, `2 3` ≠ `23`. Agreement is textual only; nothing is evaluated | `test_reading_key_*`, `test_consensus_reader_*` |
| Line-count mismatch | lines from both readers are kept; a line only one reader saw is `consensus_unmatched` (primary) or `consensus_verifier_only` (Mathpix) and needs the student (`only_one_reader_saw_this_line`) | primary shorter / primary longer tests |
| Alignment | a monotonic DP pairs lines by vertical overlap of their boxes plus text similarity, not by index; lines with boxes that do not overlap are only paired on identical text | `test_alignment_uses_position_*` |
| Continuation lines | the checker receives `latex_to_checkable(literal)` only. A model's own machine form (e.g. `y = 2x + 6` for a written `= 2x + 6`) is stored as `model_interpretation` and never handed off. `read_working.md` no longer asks the model to add a left-hand side | continuation tests |
| Single reader | one reader (Mathpix, vision model, transcript, or consensus with a failed reader) never auto-accepts, whatever its score: `single_reader`. Stays until real handwriting calibration exists | single-reader tests |
| Image quality | any page flag (`low_resolution`, `may_be_blurry`, `too_dark`, `red_marks` — a teacher's red marks, docs/58) makes every line on that page need the student (`page_quality`). The blur test is a sharpness ratio (edge variance ÷ edge variance after a 2 px blur, threshold 1.08), measured only on synthetic pages: **heuristics, not calibrated** | one test per flag |
| Supported exams | `POST /v1/transcriptions` accepts only `sat_math`, `act_math`, `gre_quant`, `gmat_quant`; anything else is 422 `exam_not_supported` and nothing is stored | API tests |
| Failed vs unreadable uploads | **Refused upload** (validation): nothing stored, no unit taken. **Reader/provider failure**: unit returned, pages/originals/runs deleted at once, only the submission row (status `failed`, `refunded`) kept until retention. **Read but unreadable**: unit used, originals kept so the student can review or discard them (`DELETE`) | `test_a_failed_read_*` |
| Mathpix fixture | `tests/fixtures/mathpix/word_data_mixed.json`: synthetic, realistically shaped `v3/text` `word_data` with mixed prose and maths and a diagram item | fixture test |

Legacy direct photo path (`/v1/check/photo`, approved change to `engine/pipeline/transcription.py`): `reconcile`
now always hands the engine the converted literal reading. A different model plain form is recorded in the
report (`model_interpretations`, step numbers only in logs) and dropped; if it is proven to say something
different, confidence drops to 0.5 so the engine asks the student. When the LaTeX cannot be converted, the
model's form is the only machine-readable version: it is kept at confidence ≤ 0.5 (below the engine's 0.70
confirm threshold), never passed on silently. Tests: `test_reconcile_*`,
`test_photo_path_checker_receives_the_literal_continuation_not_the_model_completion`.

### Review round 2 (v0.22.1)

| Issue | Fix | Tests |
|---|---|---|
| `(-3)^2` and `-3^2` shared a key | brackets are dropped only around one atom (a number or a single letter); a signed or multi-symbol group keeps them. `((-3))` is reduced to `(-3)` | `test_reading_key_keeps_the_scope_of_a_sign`, `test_minus_three_squared_read_two_ways_goes_to_the_student` |
| Exam-notation sweep (81 different-meaning pairs, 21 same-meaning pairs) found more collapses: `x^{2y}`/`x^2y`, `e^{2x}`/`e^2x`, `a/(bc)`/`a/bc`, `5! = 120`/`5 \neq 120` | a remaining brace is a group and becomes a bracket, not deleted; `≠`, `\ne`, `\neq` are one token that can never read as factorial `!=`; `≤`/`≥` match `\le`/`\ge` | `test_exam_notation_*`, `test_scope_and_relation_disagreements_go_to_the_student` |
| `reconcile`: an unsettled difference (the engine returns UNKNOWN) kept full confidence | anything not proven the same lowers confidence to 0.5 (recorded as `unresolved`), so the engine asks | `test_reconcile_asks_when_the_difference_cannot_be_settled`, `test_photo_path_asks_about_an_unsettled_difference` |
| `_pair_score` used vertical overlap only | two lines are never paired when their boxes overlap horizontally by less than 30% of the narrower box: another column's line is a different line, even on the same row with the same text | `test_lines_in_different_columns_are_never_paired`, `test_two_column_page_never_accepts_a_line_on_the_other_columns_reading` |

Known and accepted: a dollar sign is treated as a label (`\$5` and `5` share a key, as the checker treats units);
a mixed number written two ways (`2\frac{1}{2}`, `2+\frac{1}{2}`) does not share a key, which only asks the
student once more. In the V2 flow a model's differing plain form does not by itself stop a line: both readers
agreed on the literal reading, and only the literal reading is checked.

Not changed: the verifier and the checker (`verifier.py`, `orchestrator.py`, `checker.py`, `answers.py`). **No accuracy claim is made: these fixes change what is
asked, not how well handwriting is read, and nothing has been measured on real handwriting.**
