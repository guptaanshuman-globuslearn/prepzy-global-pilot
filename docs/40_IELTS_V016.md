# 40. IELTS v0.16: Listening audio, original full tests, full-test simulations

> Historical record (v0.16, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Branch `v16-ielts`, base `e078931`. Goal: make IELTS a real product for Listening and Academic Reading.
Writing, Speaking and General Training Reading are out of scope and are still not offered as scored products.

## Changed

### 1. Listening audio without a TTS vendor (web/app.html)
- Player block `LISTEN:BEGIN..END`: reads the stored script turns with the browser Web Speech API.
- One distinct voice per speaker where the device has enough English voices; en-GB, then en-AU, then en-US are preferred; non-English voices are never used. With fewer voices a voice is shared and the authored pitch and rate still separate the speakers. With none, the device default voice is used and the panel says so.
- Each speaker has `gender`, `rate`, `pitch` in `stimulus.voices`. Scripts are split into short utterances (some browsers cut long ones).
- Pauses: a pre-read countdown (`pre_read_seconds`, 30 in the authored tests) before each part and a 30 s check pause after it in exam mode. Practice mode can skip the pre-read, pause, resume, stop and replay.
- Exam mode: each part plays once. The play is counted server-side (`POST /v1/mocks/{id}/play?part=N`, `Mocks.play`), so a reload or a second tab cannot replay it. No pause or replay controls in exam mode.
- Transcript: turns are never rendered while the test runs; the review screen shows them (`listenTranscript`).
- Unsupported browser: a clear message ("This browser cannot play the recording...") and no play is claimed.
- Vendor path: optional `stimulus.audio_url`. When set the player uses an `Audio` element instead of speech, and `practice.public()` drops the `turns` from the item sent before review (review still gets the full script via `mocks._review_stimulus`).

### 2. Original content (`src/prepzy_check/ielts_tests.py`, `src/prepzy_check/ielts_src/`)
- Listening: `ielts-lis-t01`, `ielts-lis-t02`, 40 questions each in 4 parts (P1 form or table completion, P2 monologue with plan or map labelling and sentence completion, P3 academic discussion, P4 lecture with notes or flow chart).
- Academic Reading: `ielts-rdg-t01`, `ielts-rdg-t02`, 3 passages each (723/712/739 and 713/728/719 words), 40 questions each.
- 160 new rows (80 Listening, 80 Reading) in `ielts_english` (172 rows in total with the starter bank). All text is original.
- Families covered: TFNG, YNNG, matching headings, matching information, matching features, multiple choice, sentence, summary, note, form, table and flow-chart completion, diagram or plan labelling, short answer. Matching sentence endings stays in the starter bank only.
- Keys are checked by code at build time, in `content-audit` and in tests (`validate_row`):
  - Completion answer must occur word-bounded in the script or passage; the word limit ("NO MORE THAN TWO WORDS AND/OR A NUMBER" etc.) is enforced on the key and on every accepted variant; spelling, number-format, case and article variants are listed.
  - TRUE/YES needs a `link` phrase inside the cited span, FALSE/NO needs a `flip` pair, NOT GIVEN needs a `topic` and `absent` terms that must not occur in the passage.
  - Choice and matching keys carry a span, a link and a labelled flaw per distractor, mirrored one to one by traps. Every item has traps (kind recorded in `evidence.trap_kinds`); 10 new `eng.ielts.*` misconception ids.
- Generated plan and flow-chart figures are deterministic SVG data URIs; `build_english_banks.py --check` verifies they reproduce.
- `content/ielts/tests_index.json` indexes tests, parts, word counts and question ids; the IELTS exam page and `site_facts.json` were regenerated.

### 3. Mocks (`src/prepzy_check/mocks.py`, `app_routes.py`)
- `FULL_EXAMS["ielts_listening_full"]` (40 q, 30 min) and `["ielts_reading_full"]` (40 q, 60 min), numbers from `content/exam_specs.json` (`ielts.listening`, `ielts.reading.academic`).
- Fixed forms: one authored test served whole and in order (`Mocks.forms`, `create_full(..., form=...)`); a form not seen in 30 days is preferred.
- Score: raw out of 40 with a per-part breakdown. `band` is `None` and the note says "Indicative band unavailable". No raw-to-band table is used (see Assumed).
- `notifications.mock_ready` now tolerates raw-scored results (it assumed an `estimate` key).

## Verified

Commands run in `/home/claude/wt-ielts` with `PYTHONPATH=src`:

- `python -m pytest -q` gives `832 passed in 184.52s (0:03:04)`. Base was 770 passing; 62 tests added. An earlier full run had one failure (the new play route missing from the guardian CLASSIFICATION), fixed in the same commit as this doc.
- `python -m prepzy_check.tools content-audit` gives `ielts_english: checked=172 errors=0 warnings=0`.
- `python scripts/build_english_banks.py --check` gives `ok`.
- New test files: `tests/test_ielts_validators.py` (17), `tests/test_ielts_content.py` (21: forty questions per test, four parts or three passages, 700-900 words per passage, all families, keys graded by code, word limits, figures, `audio_url` handling), `tests/test_ielts_mocks.py` (13: format against `exam_specs.json`, fixed forms, raw score and no band, play-once, review transcript), `tests/test_ielts_player.py` (9, runs the player under node with fake speech, audio and timers).
- Changed existing tests, both for intended behaviour: `tests/test_v15_exams.py` (section to spec-id mapping extended for `ielts_english`), `tests/test_guardian_gates.py` (new `/v1/mocks/{mid}/play` route classified ACCOUNT). Nothing was weakened, deleted or skipped.
- No edits to toefl, lsat, assistant/chat, deploy files, CHANGELOG.md, README.md, release_record.json or HANDOFF_V013.md.

## Assumed or open

- Band conversion: the ielts.org scoring page (checked 2026-11-09) gives only approximate benchmark marks and says cut-offs vary by test version, so no table is claimed. Revisit if IELTS publishes an official conversion.
- Listening audio is the browser's own speech, so quality and voices vary by device; it is practice audio, not studio recordings. Not yet tried on real Chrome, Safari or Firefox (the tests use fakes). The first real-browser pass should check long-script cut-offs and voice-list loading on Chrome.
- While the test runs, the script turns travel in the item payload so the browser can read them; the page hides them but a technical user could read them. Setting `audio_url` per part removes this.
- The 30 s pre-read and check pauses are Prepzy's choice, not copied from a verified timing; the real timing and the transfer time on computer-delivered tests are "to be verified" (see `exam_specs.json` note).
- Only 2 tests per module exist; a repeat user sees the same forms after 2 attempts. More authored tests are needed.
- `web/app.html` UI has not been exercised in a browser here beyond the node harnesses and a syntax check.
- General Training Reading, Writing and Speaking are not part of this work.
