# Test results (20 Nov 2026, after the serve gate)

| Suite | Result | How run |
|---|---|---|
| Unit and integration, per file (186 files, fast marker) | 1,819 passed, 0 failed | `/tmp/perfile.py` (one process per file; parallel runs are OOM-killed) |
| Browser e2e (`tests/e2e`) | all pass after fixes below | `pytest tests/e2e -m e2e` |
| Six-width light/dark screenshots, overflow, 44 px targets | 12 of 12 pass, run twice | `tests/e2e/test_e2e_viewports_r8.py` |
| Render sweep of served maths | 0 defects, 3,971 items x 3 widths | `scripts/render_sweep.py` |
| Flutter | NOT RUN: cannot be installed in the cloud workspace | user runs `tool/verify.sh` on a Mac |

Defects found by this run and fixed: gradient buttons and hero text had no solid colour behind them (contrast audit read 1.06:1); the dark-mode eyebrow and segmented-control text used the light-mode colour; a laptop-width tilt on the demo card changed its measured height; two tests asked for items the gate now holds back (CMS edit, notebook seeding, retire/pull ids) and were pointed at served items; stale tests for the Both-mode contract and the `include_unserved` argument were updated; the frozen level-review sample is no longer redrawn (56 of its 300 items have since been retired).

Not run in this session: Round 5 regression and smoke against a deployed image, the penetration and load tests, secret scan beyond a pattern scan of tracked files (clean).
