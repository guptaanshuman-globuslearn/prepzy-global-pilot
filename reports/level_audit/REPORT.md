# Level audit (level-2026-11-17.1)

Measured by code from each item's verified solution and stem; no item was changed. A bank passes when at most 10% of its items are below exam level and no "hard" item is single-step. Rules: `docs/content/LEVEL_AUDIT.md`.

This audit is the project's own heuristic (a fixed list of operations and concepts read from each solution), not an expert certification of exam level. Counts are those of the banks served when it was last regenerated (`python -m prepzy_check.tools level-audit`).

| Exam bank | Items | Below exam level | Pass | Hard but single-step | Band 1 / 2 / 3 | In context | Median ops | Wrong options mapped to a misconception | Label disagrees with band |
|---|---|---|---|---|---|---|---|---|---|
| sat_math | 2363 | 2 (0%) | yes | 0 | 825 / 775 / 763 | 40% | 3 | 80% of 3798 | 487 |
| gre_quant | 2223 | 0 (0%) | yes | 0 | 676 / 1018 / 529 | 26% | 4 | 68% of 4690 | 553 |
| gmat_quant | 1195 | 0 (0%) | yes | 0 | 402 / 509 / 284 | 37% | 4 | 66% of 4780 | 240 |
| gmat_di | 338 | 252 (75%) | **no** | 81 | 260 / 39 / 39 | 40% | 1 | 58% of 932 | 213 |

Cross-exam: 248 stems appear in two exams (0 shared between SAT and GRE/GMAT); 0 of them carry different difficulty labels.

## sat_math

| Source | Items | Below level |
|---|---|---|
| generated | 2270 | 0 |
| crmq | 83 | 0 |
| original_author | 10 | 2 |

| Skill | Items | Below level | Band 1 / 2 / 3 |
|---|---|---|---|
| center_spread | 242 | 0 | 152 / 37 / 53 |
| circles | 129 | 0 | 41 / 57 / 31 |
| equivalent_expressions | 215 | 0 | 96 / 69 / 50 |
| exponential_equations | 121 | 0 | 41 / 0 / 80 |
| linear_equations_one_variable | 97 | 1 | 13 / 64 / 20 |
| linear_functions | 105 | 0 | 1 / 34 / 70 |
| linear_inequalities | 63 | 0 | 0 / 33 / 30 |
| linear_systems | 102 | 1 | 7 / 75 / 20 |
| lines_angles | 51 | 0 | 20 / 31 / 0 |
| nonlinear_functions | 229 | 0 | 57 / 96 / 76 |
| percentages | 191 | 0 | 96 / 55 / 40 |
| probability | 247 | 0 | 165 / 21 / 61 |
| quadratics | 219 | 0 | 9 / 110 / 100 |
| ratios_rates | 131 | 0 | 77 / 23 / 31 |
| right_triangles | 101 | 0 | 11 / 60 / 30 |
| trigonometry | 120 | 0 | 39 / 10 / 71 |

Examples below level:

- `sat-alg-001` (easy, 2 operations): If 3x + 5 = 20, what is the value of x?
- `sat-alg-002` (easy, 2 operations): x + y = 10 and x - y = 4. What is the value of x?

## gre_quant

| Source | Items | Below level |
|---|---|---|
| generated | 2042 | 0 |
| aqua_rat | 115 | 0 |
| original_template | 54 | 0 |
| original_author | 12 | 0 |

| Skill | Items | Below level | Band 1 / 2 / 3 |
|---|---|---|---|
| algebraic_comparison | 132 | 0 | 0 / 22 / 110 |
| averages | 260 | 0 | 173 / 56 / 31 |
| circles | 41 | 0 | 1 / 30 / 10 |
| data_interpretation | 54 | 0 | 6 / 48 / 0 |
| fractions_percents | 95 | 0 | 45 / 30 / 20 |
| integers_divisibility | 221 | 0 | 180 / 19 / 22 |
| linear_equations | 75 | 0 | 9 / 45 / 21 |
| median_mode_range | 221 | 0 | 1 / 150 / 70 |
| percent_change | 239 | 0 | 6 / 193 / 40 |
| primes_factors | 70 | 0 | 0 / 10 / 60 |
| probability | 76 | 0 | 34 / 40 / 2 |
| quadratic_equations | 213 | 0 | 67 / 116 / 30 |
| quadrilaterals | 98 | 0 | 19 / 49 / 30 |
| ratios_algebra | 87 | 0 | 43 / 34 / 10 |
| solids | 69 | 0 | 18 / 21 / 30 |
| statistics_sets | 71 | 0 | 0 / 50 / 21 |
| triangles | 92 | 0 | 32 / 40 / 20 |
| word_problems_arithmetic | 109 | 0 | 42 / 65 / 2 |

Examples below level:


## gmat_quant

| Source | Items | Below level |
|---|---|---|
| generated | 1083 | 0 |
| aqua_rat | 110 | 0 |
| original_author | 2 | 0 |

| Skill | Items | Below level | Band 1 / 2 / 3 |
|---|---|---|---|
| equations_inequalities | 118 | 0 | 5 / 73 / 40 |
| exponents_roots | 167 | 0 | 87 / 4 / 76 |
| number_properties | 221 | 0 | 160 / 41 / 20 |
| percents | 291 | 0 | 40 / 226 / 25 |
| ratios_rates | 103 | 0 | 42 / 31 / 30 |
| statistics | 168 | 0 | 30 / 76 / 62 |
| word_problems | 127 | 0 | 38 / 58 / 31 |

Examples below level:


## gmat_di

| Source | Items | Below level |
|---|---|---|
| generated | 200 | 200 |
| original_template | 135 | 49 |
| original_author | 3 | 3 |

| Skill | Items | Below level | Band 1 / 2 / 3 |
|---|---|---|---|
| di_graphics | 30 | 10 | 10 / 20 / 0 |
| di_msr | 45 | 35 | 35 / 10 / 0 |
| di_table_analysis | 30 | 4 | 12 / 9 / 9 |
| di_two_part | 30 | 0 | 0 / 0 / 30 |
| ds_algebra | 203 | 203 | 203 / 0 / 0 |

Generator families whose every item is below level: `ds`, `dsy`

Examples below level:

- `gmat-ds-001` (medium, 1 operation): What is the value of x? (1) 3x + 2 = 17 (2) x + y = 12
- `gmat-ds-002` (hard, 1 operation): What is the value of n? (1) n + m = 10 (2) n - m = 4
- `gmat-ds-003` (medium, 1 operation): What is the value of k, if k > 0? (1) k^2 = 49 (2) 2k + 2j = 20
- `gmat-di-gen-ds-7-0001` (medium, 1 operation): What is the value of x? (1) 4x + 5 = 33 (2) x + y = 9
- `gmat-di-gen-ds-7-0002` (easy, 1 operation): What is the value of x? (1) 4x + 2 = 14 (2) x - 2 = 1
- `gmat-di-gen-ds-7-0003` (medium, 1 operation): What is the value of x? (1) x + y = 5 (2) 6x + 6y = 30
- `gmat-di-gen-ds-7-0004` (medium, 1 operation): What is the value of x? (1) x + y = 14 (2) 4x + 2 = 38
- `gmat-di-gen-ds-7-0005` (hard, 1 operation): What is the value of x? (1) x + y = 19 (2) x - y = -3
