# 39. v0.15 adversarial review

> Historical record (v0.15 review for v0.16, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Scope: the 13 v0.15 commits after 1b2291e (feature code, content, site). Branch v16-review. Each confirmed defect was reproduced first, fixed in its own commit, and given a regression test in `tests/test_v16_review.py`.

## Changed (12 defects fixed, one commit each)

| # | Sev | Defect | Commit |
|---|-----|--------|--------|
| 1 | High | Daily AI allowance was checked then counted later; parallel chat requests exceeded 15/150. Now claimed atomically (placeholder row) | fa0b224 |
| 2 | High | Chat answered during a timed exam when the client merely reported a different screen. Now decided from server mock state | 4e1da88 |
| 3 | Medium | Reply cleaning dropped maths comparisons; student text could forge conversation labels/tags in the prompt. Treated as untrusted | db6cea6 |
| 4 | Medium | Chat Markdown corrupted links with `_`/`*` and code spans | 2bc0047 |
| 5 | Medium | Deterministic guide replies were not labelled in their own bubble and could pass as the AI coach | 0cda3c8 |
| 6 | High | Exam state is one JSON document per exam; parallel answers were lost (read-modify-write). Requests now atomic | 2437be5 |
| 7 | High | Answer sent after the time limit was scored. Now rejected after auto-submit | 88f10a9 |
| 8 | Medium | GMAT practice totals not on the reportable grid (205..805 step 10); ACT composite half rounding. New `scoring.py` | d6b95af |
| 9 | Medium | Sign-up hashed the password only when the address was new, leaking registered emails by timing | c554232 |
| 10 | Medium | Mathpix reader used the unguarded LaTeX converter and accepted malformed replies; now fail closed | c0844e4 |
| 11 | Low | Photo check did not refund the unit on unexpected reader errors | 61048d0 |
| 12 | Low | Plan reported "1 day to go" for a past test date; now flagged with a message | 6396101 |

One existing assertion in `tests/test_v15_hardening.py` was updated (prose line now yields no sympy value) as an intended behaviour change. No test or gate was weakened, deleted or skipped.

## Verified

- `PYTHONPATH=src python -m pytest -q` -> `803 passed in 274.20s (0:04:34)`.
- `PYTHONPATH=src python -m prepzy_check.tools content-audit` -> every cartridge `errors=0` (no line with `errors=[1-9]`); warnings are the pre-existing `no_machine_key` notes.
- `PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 30` at HEAD vs at 1b2291e: `diff` of the result tables prints `IDENTICAL_TABLES` (33 rows). The per-template-30 sample is too small to satisfy the 1% bound rule (rows say "~299 needed"), identically at base, so this is no regression; the full 150 run was not requested.
- Maths: Wilson and Newcombe intervals compared with scipy and a hand Newcombe; borrowed evidence confirmed at half weight and labelled (10 GRE percent-change corrects gave GMAT "percents" evidence 5.0, borrowed 5.0, GRE own 10).
- Score maps checked across SAT, ACT, GRE, GMAT, LSAT for monotonicity and range; sets served whole; no key fields in served payloads (leak script).
- Content: independent Python recomputation of well over 40 items (GMAT DI 135, GRE DI 90, ACT Science 165, LSAT LR 25, RC 14) and all 275 chart figures against their data tables. No wrong key and no two-defensible-answer item found.
- Retention purge, erasure and export coverage test is schema-driven and passes.

## Assumed or open

- Exam facts (section counts, timings, score ranges) were taken from the repo's existing verified specs; not re-verified against official URLs in this review. Mark "to be verified" if any is re-used externally.
- The keyless guide fallback is now labelled in the UI; wording of the label is a product decision.
- Mocks locking is a 64-stripe in-process lock: correct for the single-process deployment, not across several workers.
- LLM prompt-injection resistance is defence in depth (untrusted tagging, no key in context, server gate); it cannot be proven for a live model, which was not run here.
- No open CONFIRMED defects.
