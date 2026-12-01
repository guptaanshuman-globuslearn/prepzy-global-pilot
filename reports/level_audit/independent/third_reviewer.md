# Third blind reviewer (20 Nov 2026)

Opus, given only the 300 blind items (no keys, no earlier reviews, none of the earlier numbers). Files: `reviews/r3_blind_opus/`.

| Bank | below | at | above |
|---|---|---|---|
| SAT Math | 2 | 98 | 0 |
| GRE Quant | 32 | 68 | 0 |
| GMAT Quant | 51 | 49 | 0 |

- Its own solved answer matched the code key on 300 of 300 items; 0 flagged ambiguous; 9 grammar flags (a/an, plural, "1 feet").
- Agreement on level with the first reviewer 62%, with the second (mini) 37%. The earlier two reviewers rated far more SAT items "below" (72 and above) than this one (2).
- Every "below" item was labelled easy or medium; none of the 46 hard items was "below".
- Still a model judgement, not real released papers and not a human expert. Next step: run real released items through the same blind process.

## Correction and action (20 Nov, later)
The sample was drawn before the serve gate: only 47 SAT, 49 GRE and 51 GMAT of the 100 sampled items are still served. Among served items this reviewer rated 0, 8 and 13 below level. Retired through `cartridges/<bank>/retired/blind_review.json`: GRE `averages/avg` (150 items) and GMAT families g_xgma_6b6019_b1, g_xgma_014908_b2, g_xgma_44dbb8_b1 (30 items). Remaining below-level items are spread over many small families; regenerate at real exam depth (next sprint).
