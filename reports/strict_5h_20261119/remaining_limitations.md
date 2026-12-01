# Remaining limitations
1. Integrated Write/Type/Both Thinking Space with private thought and scratch separated from submitted working: not built. Needs a UI change in `web/app.html` practice and check flows plus tests for what reaches the checker request.
2. Six-width viewport screenshots, keyboard-only and screen-reader checks, 44px target audit: not run.
3. Per-line ink crop beside each proposed transcription line: not built.
4. Real-student handwriting accuracy: not measured. Provider calls need consent; Mathpix and transcription_v2 stay off.
5. Bank answer keys: 424 SAT figure items are recomputed by independent code; ~1.4k SAT, ~1.2k GRE and ~650 GMAT items were checked by their generator's code; ~980 SAT, ~1,040 GRE and ~546 GMAT seed items have no machine proof on record. No human expert certification exists for any item. Serving only the first two groups would remove those seed items: an owner decision, not made here.
6. Flutter screens never compiled with Flutter.
7. Fast-tier xdist workers get OOM-killed on this 2-worker run (one test file peaks near 1.9 GB, `test_v19_ai_config.py`); per-file serial runs were used instead.


## Added 20 Nov 2026
- The CMS can open and edit only served items. The 2,246 held-back items are reviewed through the command line and `review_queue.csv`; a CMS view of held-back items is not built.
- 56 of the 300 items in the frozen level-review sample were later retired, so that sample no longer matches the live bank.
- Median taps-to-submit was not measured; keyboard and screen-reader checks beyond Tab focus were not done.
- Flutter has never been compiled.
