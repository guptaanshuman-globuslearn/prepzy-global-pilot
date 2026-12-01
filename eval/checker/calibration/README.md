# Hand-checked calibration set (Checker v2 .15)

90 typed rows from the existing corpus (not real student data): 10 per exam for each of three kinds, all of which the
checker JUDGED (it did not abstain): working it called correct (30), working it called incorrect with a located first
wrong line (30), working it called incorrect from the final answer alone (30). Questions are distinct. Sampled with
seed 20261118 from `reports/checker_eval/v2_15_rows.jsonl`.

Each row was read by hand by the Checker v2 helper (a model, not a human examiner): the question was solved
independently, every line was read, and the checker's verdict and (where given) its first wrong line were compared
with that reading. Result: 90 / 90 verdicts agree; 30 / 30 named first wrong lines are the first false line.

Limits, plainly: the working is model-written, the rows come from the corpus the checker was tuned on, and the
reviewer is not a human expert, so this is a sanity bound, not an independent estimate. Error bounds in docs/59 section
4j. Real, consented student working labelled by a human remains the missing precondition (docs/59 section 9, step 0).
