# Question bank: serve gate result

Rule: servable = deterministic checks pass AND (key proved by code OR a person's approval on record). Model agreement is never proof; a reviewer string naming a tool or model is not a person.

| Bank | Scanned | Served (eligible) | key_proved | approved_on_record | check_failed | human_review_required | Skills under the 20-item floor |
|---|---|---|---|---|---|---|---|
| sat_math | 2794 | 2094 | 2094 | 0 | 0 | 700 | none |
| gre_quant | 2227 | 1208 | 1208 | 0 | 0 | 1019 | algebraic_comparison, data_interpretation |
| gmat_quant | 1196 | 669 | 669 | 0 | 0 | 527 | none |

No person's approval is on record for any item in these banks, so `approved_on_record` is 0; every served item is served because code proved its key.
`human_review_required` items are kept in the source files and listed in `review_queue.csv` (id, exam, skill, stem, key, explanation, reason).
A skill with fewer than 20 served items shows "not enough verified questions yet" and is never backfilled.

Limit of the proof: for model-translated items the given equations are the model's translation of the stem; code proves the key against those equations, not that the translation matches the stem. A person reviewing the queue is the remedy for that class, and none has done so.
Proof used: SAT figure items are recomputed from the figure spec by independent code; other items qualify when every given equation holds at the answer's values (sympy, exact) and the keyed option or value equals one of those values.
