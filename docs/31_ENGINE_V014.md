# 31 - Engine v0.14: off-bank tests, root sums, maths banks, benchmark, robustness

> Historical record (v0.14, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Branch `v14-engine`, base `55286e0`.

## Changed
1. **Off-bank LSAT tests (task 1) and root sums (task 2): already done at the base commit.** `d46a38f`
   (extractor reads the eight generator kinds by truth table) and `302a4c6` (`root_sums` default on,
   look-alike tests, `test_offbank_sum_of_solutions_gets_the_code_computed_key`, an intended and
   coordinator-approved behaviour change) are in the base history. At base the three named tests
   pass, and `grep -P "\bnot not\b" cartridges/` finds nothing. No code change was needed.
2. **Maths seed banks regenerated (task 3).** `generate --per-template 50 --seed 7` rewrote
   `act_math`, `gre_quant`, `sat_math` seed7 files; English, LSAT, GMAT cartridges are unchanged
   (`git status` shows no diff there). It exposed a tool bug: the merge-by-id rewrite kept stale ids
   from an older generator, so four quadratic stems appeared twice and
   `test_exact_question_text_is_found` failed. `tools.py generate` now drops an old id whose
   normalised text the fresh run yields under a new id. `sat_math/questions.jsonl` received one
   tool-driven tertile re-level (medium to easy).
3. **Error shape (task 5).** `api.py`: a `RequestValidationError` handler returns
   `{"detail": "<sentence>", "errors": [{field, message}]}` and no longer echoes the submitted
   input (the default 422 echoed a 3 MB working back and gave `detail` as a list that
   `web/app.html` and `web/index.html` could not display). A catch-all handler returns a JSON 500 with
   a readable message. No route returned a 500 under the hostile sweep, so no other source fix was needed.
4. **`tests/test_robustness.py` (13 tests).** Walks `/openapi.json` (63 operations), each with and
   without auth, with no body, malformed JSON, list, null, `{}`, wrong types and a 3 MB body, six
   id shapes (unknown, 0, -1, NUL, 40 digits, 3000 chars) and three query-parameter sets. It also
   covers garbage, empty, wrong-type, oversized and too-many photo uploads on the two photo routes,
   unknown ids on every GET-by-id route, hostile off-bank stems on five cartridges, and the full
   student journey (sign up, practice, wrong answer, notebook, checker, learning next/hint/answer,
   mock start/submit/results, home screens, export, erase). Asserts: status below 500 (501/503
   "not configured" allowed) and a JSON body whose `detail` is a non-empty string under 5 KB.

## Verified
- `PYTHONPATH=src python -m pytest -q`: **473 passed** (base 460, plus 13 new).
- `PYTHONPATH=src python -m prepzy_check.tools content-audit`: 0 errors on every cartridge (warnings are pre-existing `no_machine_key` on GSM8K imports).
- `PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 150 --out reports/v014`
  (nohup, polled): **32/32 rows PASS**, exit gate satisfied. Full data in `reports/v014.md` and `.json`.
  Benchmark ran on the tree at commit `e529b72`; later changes touch only `api.py` error handlers and tests.

| Cartridge | Area | Slice | Wrong verdicts | False alarms | Localisation | Gate |
|---|---|---|---|---|---|---|
| act_math | Algebra | bank | 0.0% (n=750) | 0.0% (n=300) | 100.0% (n=450) | PASS |
| act_math | Algebra | offbank | 0.0% (n=750) | 0.0% (n=300) | 100.0% (n=450) | PASS |
| act_math | Functions | bank | 0.0% (n=684) | 0.0% (n=450) | 100.0% (n=234) | PASS |
| act_math | Functions | offbank | 0.0% (n=684) | 0.0% (n=450) | 100.0% (n=234) | PASS |
| act_math | Geometry | bank | 0.0% (n=600) | 0.0% (n=300) | 100.0% (n=300) | PASS |
| act_math | Geometry | offbank | 0.0% (n=600) | 0.0% (n=300) | 100.0% (n=300) | PASS |
| act_math | Integrating Essential Skills | bank | 0.0% (n=750) | 0.0% (n=300) | 100.0% (n=450) | PASS |
| act_math | Integrating Essential Skills | offbank | 0.0% (n=750) | 0.0% (n=300) | 100.0% (n=150) | PASS |
| gmat_di | Data Sufficiency | bank | 0.0% (n=1031) | 0.0% (n=300) | 100.0% (n=731) | PASS |
| gmat_di | Data Sufficiency | offbank | 0.0% (n=1031) | 0.0% (n=300) | 100.0% (n=731) | PASS |
| gmat_quant | Algebra | bank | 0.0% (n=1241) | 0.0% (n=470) | 100.0% (n=771) | PASS |
| gmat_quant | Algebra | offbank | 0.0% (n=1241) | 0.0% (n=470) | 100.0% (n=771) | PASS |
| gmat_quant | Arithmetic | bank | 0.0% (n=1197) | 0.0% (n=576) | 100.0% (n=621) | PASS |
| gmat_quant | Arithmetic | offbank | 0.0% (n=1197) | 0.0% (n=576) | 100.0% (n=621) | PASS |
| gre_quant | Algebra | bank | 0.0% (n=1058) | 0.0% (n=600) | 100.0% (n=458) | PASS |
| gre_quant | Algebra | offbank | 0.0% (n=1030) | 0.0% (n=600) | 100.0% (n=444) | PASS |
| gre_quant | Arithmetic | bank | 0.0% (n=938) | 0.0% (n=474) | 100.0% (n=464) | PASS |
| gre_quant | Arithmetic | offbank | 0.0% (n=938) | 0.0% (n=474) | 100.0% (n=464) | PASS |
| gre_quant | Data Analysis | bank | 0.0% (n=957) | 0.0% (n=450) | 100.0% (n=507) | PASS |
| gre_quant | Data Analysis | offbank | 0.0% (n=957) | 0.0% (n=450) | 100.0% (n=357) | PASS |
| gre_quant | Geometry | bank | 0.0% (n=723) | 0.0% (n=342) | 100.0% (n=381) | PASS |
| gre_quant | Geometry | offbank | 0.0% (n=723) | 0.0% (n=342) | 100.0% (n=381) | PASS |
| lsat | Logical Reasoning | bank | 0.0% (n=5330) | 0.0% (n=1200) | 100.0% (n=4130) | PASS |
| lsat | Logical Reasoning | offbank | 0.0% (n=5037) | 0.0% (n=1200) | 100.0% (n=3911) | PASS |
| sat_math | Advanced Math | bank | 0.0% (n=570) | 0.0% (n=380) | 100.0% (n=190) | PASS |
| sat_math | Advanced Math | offbank | 0.0% (n=570) | 0.0% (n=380) | 100.0% (n=190) | PASS |
| sat_math | Algebra | bank | 0.0% (n=2100) | 0.0% (n=900) | 100.0% (n=1200) | PASS |
| sat_math | Algebra | offbank | 0.0% (n=2100) | 0.0% (n=900) | 100.0% (n=1200) | PASS |
| sat_math | Geometry and Trigonometry | bank | 0.0% (n=753) | 0.0% (n=352) | 100.0% (n=401) | PASS |
| sat_math | Geometry and Trigonometry | offbank | 0.0% (n=753) | 0.0% (n=352) | 100.0% (n=401) | PASS |
| sat_math | Problem-Solving and Data Analysis | bank | 0.0% (n=2379) | 0.0% (n=1026) | 100.0% (n=1353) | PASS |
| sat_math | Problem-Solving and Data Analysis | offbank | 0.0% (n=2379) | 0.0% (n=1026) | 100.0% (n=903) | PASS |

Scope of the claim: synthetic benchmark, typed working, not real photos (docs/27, reports/v013.md).

## Assumed or open
- `web/app.html` needs no change: it already shows `detail` when it is a string, which is now always true.
- 501/503 are returned deliberately when the tutor, photo reader or billing providers are unconfigured; the sweep accepts them.
- The hostile sweep runs against a stub-free app (no LLM, no reader), so LLM-provider failure paths are covered only by existing tests.
- Signup rate limiting (20/hour/IP) was left untouched; the sweep re-signs in instead of creating users.
