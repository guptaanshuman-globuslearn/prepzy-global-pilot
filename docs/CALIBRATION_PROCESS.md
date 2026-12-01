# Difficulty calibration: the human process

Freeze brief item Q1 (1 Dec 2026). Every served item carries a difficulty label (easy, medium, hard). The
labels come from `src/prepzy_check/difficulty.py`, a structural prior (solution steps, number size, traps,
answer format), plus the level audit's relabels. Nobody has yet checked them against people who know the
exams. This process does that. Model-based calibration (owner decision D39) is a separate job and is not
repeated here. This process gives the human check that D39 makes optional.

**Optional for the pilot (D39).** Model calibration against official anchors replaces the human rating step. The
human packet below is optional extra evidence, used if raters are available; it is not pending work and does not
block the pilot.

**Spend: none.** The process makes no paid model or API calls (cost US$0). Any fee for a reviewer is agreed by
the owner (D28a) and is not a cost of the tool.

## Who rates

- **GMAT Quant:** the independent GMAT reviewer named by the owner, Pankaj Bakhshi (D28a in
  [OWNER_DECISIONS.md](OWNER_DECISIONS.md)), once the owner has agreed his engagement terms.
- **SAT Math and GRE Quant:** at least one subject-matter rater per exam who did not write the items (a
  tutor who teaches the exam, or a recent high scorer), chosen by the owner.
- Two raters per exam are better: with two or more, the comparison also reports inter-rater agreement.
  Raters work alone and do not see each other's forms.

## Run it

```bash
# 1. Sample (already done once; the packets are committed under reports/calibration_packet/)
PYTHONPATH=src .venv/bin/python scripts/calibration_packet.py sample            # 10 per band per exam, seed 2026
PYTHONPATH=src .venv/bin/python scripts/calibration_packet.py sample --per-band 20 --exam gmat_quant --blind
```

For each open exam (`sat_math`, `gre_quant`, `gmat_quant`), `reports/calibration_packet/<exam>/` holds:

| File | Who gets it | Contents |
|---|---|---|
| `packet.md` | rater | question, choices, a figure note, current label and automated measure; **no answer key**. `--blind` leaves out the label and the measure |
| `form.csv` | rater | one row per item: difficulty (easy/medium/hard), exam authenticity (1-5), reasoning complexity (1-5), distractor quality (1-5), expected time (seconds), skill alignment (yes/partly/no), comment |
| `key.md` | coordinator only | keys and solutions, to check a rater's comments |

The sample is stratified by the item's current label and seeded, so the same command gives the same items.
Each rater returns their form saved under their own name (for example `pankaj.csv`; the file name is used as
the rater's name).

```bash
# 2. Compare
PYTHONPATH=src .venv/bin/python scripts/calibration_packet.py compare --ratings pankaj.csv second_rater.csv
```

For each exam, `compare` reports agreement between the current label, the automated measure and the human
ratings: the exact share and the quadratic-weighted kappa, with n. With two or more raters it also reports
inter-rater agreement. It writes `reports/calibration_packet/<exam>/disagreements.md`, sorted with the largest
disagreement first: first by the gap between the label and any human rating, then by the spread across all
readings. Rows with no difficulty are skipped. Item ids that are not served in an open exam are listed and
ignored. **`compare` never changes a label.**

## How disagreements are resolved

Nothing is automatic. For each item in `disagreements.md`, the content lead decides whether to keep the label,
relabel it or rewrite the item. Any change goes through the existing CMS workflow ([48_CMS.md](48_CMS.md)): a
revision of the item, then review and approval under the two-person rule, where the reviewer and the approver
must differ from the author. Comments about authenticity or distractors are handled the same way. Record the
outcome against the item id in the revision note ("calibration Q1: rater X said hard").

Do not describe a label to students as "human-calibrated" until the ratings for that exam are in and the
disagreements are resolved.
