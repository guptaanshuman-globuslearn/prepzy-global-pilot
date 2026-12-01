# Baseline (19 Nov 2026)
- Branch `feature/content-review-hardening`, started from `2dc20a1` plus uncommitted work (now committed; HEAD `7b63bdf` after this report).
- The supplied ZIP hash was not re-checked: the ZIP is not in this workspace; the working tree is the source of truth here.
- Open banks (`catalog.LIVE`): SAT Math, GRE Quant, GMAT Quant. GMAT Data Insights stays hidden.
- Flags: `checker_v2`, `transcription_v2`, Mathpix, tutor trial were not changed by this work and no code path here turns them on.
- Existing handwriting code reused: `prepzy-ink-1` canvas in `web/app.html` (Pointer Events with capture and cancel handling, pressure), Type / Photo / Write modes in Check, two-reader transcription with no-default tests (`tests/test_transcription_no_default.py`).
