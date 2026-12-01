# 41. IELTS v0.17: General Training Reading test and Speaking cue cards

> Historical record (v0.17, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Branch `h-content-ielts`. Follows docs/40_IELTS_V016.md. All content is original; Prepzy is not affiliated with the makers of the IELTS test and shows no band.

## General Training Reading (`ielts-rdg-gt-t01`)
- Source `src/prepzy_check/ielts_src/reading_gt_1.py`, module `reading_gt`; compiled by the same `ielts_tests.compile_test`, validated by the same `validate_row`, `validate_test` (new branch: three sections of 14, 13 and 13 questions, 550+ words each, 2,150-2,750 words in all, from `content/exam_specs.json` `ielts.reading.general`) and the content audit.
- Section 1: three everyday texts (pool notice, furniture-sale advert, bus-change notice): matching information (Text A-C), True/False/Not Given, short answer. Section 2: two work texts (staff guide, training leaflet): matching headings, sentence completion, multiple choice. Section 3: one longer general-interest text: multiple choice, Yes/No/Not Given, summary completion.
- Rows live in `cartridges/ielts_english/generated/ielts_reading_gt2026.jsonl`, content area `Reading`, `evidence.variant = "general_training"`. The Academic rows carry no variant.
- `FULL_EXAMS["ielts_gt_reading_full"]` (40 q, 60 min, spec `ielts.reading.general`) is a fixed form like the Academic test: `Mocks.forms` and `_form_items` filter on `evidence.variant`, so each variant serves only its own forms. Raw score /40 with a per-section breakdown; `band` is `None`. The test appears in the existing "Full-length practice tests" list of the app.
- `_paragraph` and the matching-information check accept `Text A` labels as well as bare letters.
- Adaptive practice draws on the whole `Reading` area, so GT items can also appear in Reading practice for the IELTS cartridge.

## Speaking cue cards (`src/prepzy_check/ielts_speaking.py`)
- 14 sets: Part 1 (two familiar topics, 7 short questions), Part 2 cue card (topic, 3 bullets, "and explain ..."; 60 s preparation, 120 s speaking), Part 3 (5 questions linked to the card by `theme_words`, checked by `validate_sets`).
- Public route `GET /v1/ielts/speaking` (PUBLIC in `tests/test_guardian_gates.py`): prompts, timer lengths and copy only; no student data, no model call, no audio endpoint.
- App: `#speaking` page. When the exam is IELTS, `viewSpeaking` adds an "IELTS Speaking cue cards" panel (three small hooks) and the run code sits after `interviewRun` in `web/app.html`. Uses existing classes and tokens only. Optional self-recording (MediaRecorder) is a local blob URL, released when the student leaves; nothing is sent. No score, no band; an optional self-check list that is not stored.
- CSP: inline script hashes are computed at serve time from the page, so nothing needs regenerating.

## Verified
See the commit message and the final report of the work for the commands run.
