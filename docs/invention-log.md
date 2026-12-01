# Invention log

Technical mechanisms and implementation experiments recorded as they are built, for later review with a
patent attorney. **These are engineering notes, not patent claims.** Nothing here asserts novelty: prior art
has not been searched. Each entry says what was built, where, and how it is tested.

## 2026-11-13 · v0.22.0-dev maths transcription (docs/54)

**IL-1. Correctness-blind candidate handling.** Candidate readings of a handwritten line are taken only from
the reader(s); none is generated, filtered or ranked using the answer key, the expected answer, symbolic
equivalence, a solver or a tutor model. The literal reading stays first and is the default. Verified by a test
that patches the answer-aware components to raise during reading and confirmation.
Code: `transcribe/pipeline.py`. Test: `test_no_silent_correction_of_a_students_mistakes`.

**IL-2. Verification gate keyed on transcription state.** A transcription version carries a per-line state
(`accepted`, `needs_confirmation`, `unreadable`, `confirmed`, `removed`) and reasons; the downstream verifier
can only be invoked on a version whose every live line is accepted or student-confirmed.
Code: `pipeline.version_status`, `routes.check`. Test: flow test.

**IL-3. Signed, stale-aware handoff.** The exact handed-off lines and the verifier release are hashed into a
signature stored with the result; any newer transcription version marks earlier results stale, and an
identical signature returns the stored result without re-running or re-billing.
Code: `store.signature`, `store.add_version`, `routes.check`.

**IL-4. Reversible anchor chain.** Each line's box on a derived page view is stored together with its
polygon in the original frame (raw pixels through the inverse EXIF orientation, or PDF points), with the
anchor's provenance (`measured` from OCR contours, `model_estimated`, or `unavailable`).
Code: `ingest.view_to_original`, `pipeline.anchor`, `plugins._contour_box`. Test: all eight orientations.

**IL-5. Silent-alteration metric.** Benchmark metric counting lines a pipeline would accept without asking
whose text differs from what was written, scored separately from plain recognition accuracy, with
misaligned pages excluded rather than scored. Code: `transcribe/benchmark.py`.

## 2026-11-14 · v0.22.1-dev reading and checking accuracy (docs/55 section 7)

**IL-6. Measured-reader agreement gate for model readings.** Each page is read in parallel by a vision-language
model and by an OCR engine that measures each row's position. The model's reading is shown first, but a line
is accepted without the student only when the independent reader produced the same reading after a strict,
non-evaluating textual normalisation. Otherwise both readings are offered for a localised confirmation.
Positions always come from the measuring reader. Measured on synthetic handwriting-style pages under heavy
degradation: wrong lines accepted without asking were 2.6–4.4% (model alone) and 7.4% (OCR alone), against 0%
(gate) on 455 lines over two runs. Code: `transcribe/consensus.py`. Tests: `test_consensus_*`.

**IL-7. Answer-consistency hold on verifier proofs.** A "proof" that a line is wrong is not released when the
same line states a final answer that matches the key. This combination exposes a notation-reading conflict
(for example, a degree sign read as radians), not a student error. Measured: false proofs on correct work with
a unit after the answer went from 4 to 0 in a 19-unit sweep, with no change in any column of the synthetic
benchmark. Code: `checker.py` (v0.22.1 R1 block). Tests: `test_v22_checker_accuracy.py`.

**Contributors.** The human contributors who conceived each mechanism must be recorded here, with dates, before
any filing discussion: [TO BE COMPLETED BY THE FOUNDERS]. An AI assistant is not recorded as an inventor.

Open experiments (not built): confirmation burden reduced without losing the zero-silent-alteration property;
calibration of reader scores against the pilot corpus; ink-stroke anchors for digital input.
