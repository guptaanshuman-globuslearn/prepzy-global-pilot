"""Human difficulty calibration: review packets and the comparison of ratings (freeze brief Q1).

Two commands, no paid model calls (cost US$0):

  sample   a stratified, seeded sample of SERVED questions per exam and difficulty band, written to
           reports/calibration_packet/<exam>/: packet.md (the rater's copy, no answer key),
           key.md (the coordinator's copy, with keys and solutions) and form.csv (the rating form).

  compare  reads filled rating forms (one CSV per rater) and compares three readings of each item:
           the item's current difficulty label, the automated measure (prepzy_check.difficulty,
           a structural prior) and the human rating(s). Writes agreement (exact share and
           quadratic-weighted kappa, with n), inter-rater agreement when there are 2+ raters, and a
           disagreements list sorted by size to reports/calibration_packet/<exam>/disagreements.md.

Nothing here changes a label: a disagreement is resolved through a CMS revision and the
two-person approval (docs/CALIBRATION_PROCESS.md). Model-based calibration (owner decision D39)
lives elsewhere and is not duplicated here.

    PYTHONPATH=src python scripts/calibration_packet.py sample [--per-band 10] [--seed 2026]
    PYTHONPATH=src python scripts/calibration_packet.py compare --ratings a.csv b.csv
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import difficulty  # noqa: E402
from prepzy_check.cartridge import Question, load_all  # noqa: E402

OPEN_EXAMS = ("sat_math", "gre_quant", "gmat_quant")
LEVELS = difficulty.LEVELS                      # ("easy", "medium", "hard")
OUT = ROOT / "reports" / "calibration_packet"
FORM_COLUMNS = ("item_id", "difficulty", "exam_authenticity", "reasoning_complexity",
                "distractor_quality", "expected_time_seconds", "skill_alignment", "comment")
DEFAULT_SEED = 2026
DEFAULT_PER_BAND = 10


# ------------------------------------------------------------------ readings of one item

def automated(q: Question) -> tuple[str, float]:
    """The structural prior from difficulty.py: (level, score)."""
    item = {"solution": list(q.solution), "answer": q.answer, "answer_format": q.answer_format,
            "traps": list(q.traps)}
    score = difficulty.prior_score(item)
    return difficulty.level(score), score


def figure_note(q: Question) -> str:
    fig = (q.stimulus or {}).get("figure") if q.stimulus else None
    if not fig:
        return ""
    return str(fig.get("alt") or (fig.get("spec") or {}).get("description") or "a figure is shown")


# ------------------------------------------------------------------ sample

def sample(questions: Iterable[Question], *, per_band: int, seed: int, exam: str) -> list[Question]:
    """Up to `per_band` items from each difficulty band; same inputs, same sample.
    Items are ordered by id before drawing, and each band has its own seeded generator, so a
    change in one band does not move the others. The packet order is shuffled (seeded) so
    raters do not see the items grouped by band."""
    bands: dict[str, list[Question]] = defaultdict(list)
    for q in questions:
        if q.difficulty in LEVELS:
            bands[q.difficulty].append(q)
    chosen: list[Question] = []
    for band in LEVELS:
        pool = sorted(bands[band], key=lambda q: q.id)
        rng = random.Random(f"{seed}:{exam}:{band}")
        chosen += rng.sample(pool, min(per_band, len(pool)))
    random.Random(f"{seed}:{exam}:order").shuffle(chosen)
    return chosen


def _choices_md(q: Question) -> list[str]:
    return [f"- **{k}.** {v}" for k, v in sorted(q.choices.items())]


def _format_note(q: Question) -> str:
    return {"student_produced_response": "student writes a number (no choices)",
            "numeric_entry": "numeric entry (no choices)",
            "quantitative_comparison": "quantitative comparison",
            "multiple_choice_one": "choose one", "multiple_choice_multi": "choose all that apply",
            "multiple_choice": "choose one"}.get(q.answer_format, q.answer_format)


def packet_md(exam: str, items: list[Question], *, seed: int, per_band: int, blind: bool) -> str:
    out = [f"# Difficulty calibration packet: {exam}", "",
           f"Rater's copy. {len(items)} served questions, up to {per_band} per difficulty band, seed {seed}.",
           "There is no answer key in this copy. Rate each question in `form.csv` (one row per item id):",
           "difficulty (easy/medium/hard, as on the real exam), exam authenticity, reasoning complexity and",
           "distractor quality (1 = poor/low, 5 = excellent/high), the time a prepared student needs (seconds),",
           "whether it tests the skill named (yes/partly/no), and any comment. Work each question yourself;",
           "do not look up the key until your form is complete.", ""]
    if blind:
        out += ["Blind packet: the current label and the automated measure are not shown.", ""]
    else:
        out += ["The current label and the automated measure are shown for reference; form your own rating",
                "first, from the question itself.", ""]
    for n, q in enumerate(items, 1):
        out += [f"## {n}. `{q.id}`", "",
                f"Skill: {q.skill} ({q.content_area}). Format: {_format_note(q)}.", ""]
        if not blind:
            level, score = automated(q)
            out += [f"Current label: **{q.difficulty}**. Automated measure: {level} (score {score}).", ""]
        out += [q.question, ""]
        note = figure_note(q)
        if note:
            out += [f"*Figure:* {note}", ""]
        if q.choices:
            out += _choices_md(q) + [""]
    return "\n".join(out)


def key_md(exam: str, items: list[Question], *, seed: int) -> str:
    out = [f"# Difficulty calibration key: {exam}", "",
           "Coordinator's copy: do not send to raters. Same items and order as packet.md.", "",
           "| # | Item | Current label | Automated (score) | Key |", "|---|---|---|---|---|"]
    for n, q in enumerate(items, 1):
        level, score = automated(q)
        out.append(f"| {n} | `{q.id}` | {q.difficulty} | {level} ({score}) | {q.display_answer()} |")
    out += ["", "## Solutions", ""]
    for n, q in enumerate(items, 1):
        out += [f"### {n}. `{q.id}`", ""] + [f"- {s}" for s in q.solution] + [""]
    out.append(f"Seed {seed}.")
    return "\n".join(out)


def write_packet(exam: str, items: list[Question], out_dir: Path, *, seed: int, per_band: int,
                 blind: bool = False) -> Path:
    d = out_dir / exam
    d.mkdir(parents=True, exist_ok=True)
    (d / "packet.md").write_text(packet_md(exam, items, seed=seed, per_band=per_band, blind=blind) + "\n",
                                 encoding="utf-8")
    (d / "key.md").write_text(key_md(exam, items, seed=seed) + "\n", encoding="utf-8")
    with (d / "form.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(FORM_COLUMNS)
        for q in items:
            w.writerow([q.id] + [""] * (len(FORM_COLUMNS) - 1))
    return d


# ------------------------------------------------------------------ agreement statistics

def exact_share(a: list[str], b: list[str]) -> float | None:
    return sum(x == y for x, y in zip(a, b)) / len(a) if a else None


def weighted_kappa(a: list[str], b: list[str], levels: tuple[str, ...] = LEVELS) -> float | None:
    """Quadratic-weighted Cohen's kappa for two paired ordinal ratings.
    None when undefined (no pairs, or both raters used a single, identical category)."""
    if not a or len(a) != len(b):
        return None
    k = len(levels)
    idx = {lv: i for i, lv in enumerate(levels)}
    n = len(a)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1
    row = [sum(r) for r in obs]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = [[(i - j) ** 2 / (k - 1) ** 2 for j in range(k)] for i in range(k)]
    num = sum(w[i][j] * obs[i][j] for i in range(k) for j in range(k))
    den = sum(w[i][j] * row[i] * col[j] / n for i in range(k) for j in range(k))
    if den == 0:
        return None
    return 1 - num / den


@dataclass
class Agreement:
    n: int
    exact: float | None
    kappa: float | None

    def row(self, name: str) -> str:
        ex = "n/a" if self.exact is None else f"{self.exact:.0%}"
        ka = "n/a" if self.kappa is None else f"{self.kappa:.2f}"
        return f"| {name} | {self.n} | {ex} | {ka} |"


def agreement(pairs: list[tuple[str, str]]) -> Agreement:
    a, b = [p[0] for p in pairs], [p[1] for p in pairs]
    return Agreement(len(pairs), exact_share(a, b), weighted_kappa(a, b))


# ------------------------------------------------------------------ compare

def read_ratings(paths: list[Path]) -> dict[str, dict[str, dict[str, str]]]:
    """{rater: {item_id: row}}; the rater is the file name without extension. Rows with no
    difficulty are skipped (a form not yet filled in)."""
    out: dict[str, dict[str, dict[str, str]]] = {}
    for p in paths:
        rater = p.stem
        if rater in out:
            raise SystemExit(f"two rating files are named {rater}: rename one")
        rows: dict[str, dict[str, str]] = {}
        with p.open(newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                item_id = (row.get("item_id") or "").strip()
                level = (row.get("difficulty") or "").strip().lower()
                if not item_id or not level:
                    continue
                if level not in LEVELS:
                    raise SystemExit(f"{p}: item {item_id}: difficulty {level!r} is not easy/medium/hard")
                rows[item_id] = {**row, "difficulty": level}
        out[rater] = rows
    return out


def compare(ratings: dict[str, dict[str, dict[str, str]]], questions: dict[str, tuple[str, Question]]
            ) -> dict[str, dict[str, Any]]:
    """Per exam: agreement tables and the disagreements list. `questions` maps item id to
    (exam, question). Read-only: returns data, changes nothing."""
    order = {lv: i for i, lv in enumerate(LEVELS)}
    raters = sorted(ratings)
    per_exam: dict[str, dict[str, Any]] = {}
    unknown = sorted({i for r in ratings.values() for i in r if i not in questions})
    rated_ids = sorted({i for r in ratings.values() for i in r if i in questions})
    by_exam: dict[str, list[str]] = defaultdict(list)
    for item_id in rated_ids:
        by_exam[questions[item_id][0]].append(item_id)
    for exam, ids in sorted(by_exam.items()):
        label_auto: list[tuple[str, str]] = []
        label_human: dict[str, list[tuple[str, str]]] = defaultdict(list)
        auto_human: dict[str, list[tuple[str, str]]] = defaultdict(list)
        rows = []
        for item_id in ids:
            q = questions[item_id][1]
            label = q.difficulty or "medium"
            auto, score = automated(q)
            label_auto.append((label, auto))
            human = {r: ratings[r][item_id]["difficulty"] for r in raters if item_id in ratings[r]}
            for r, h in human.items():
                label_human[r].append((label, h))
                auto_human[r].append((auto, h))
            readings = [label, auto, *human.values()]
            size = max(order[x] for x in readings) - min(order[x] for x in readings)
            label_gap = max((abs(order[label] - order[h]) for h in human.values()), default=0)
            comments = "; ".join(f"{r}: {ratings[r][item_id].get('comment', '').strip()}"
                                 for r in human if ratings[r][item_id].get("comment", "").strip())
            rows.append({"item_id": item_id, "label": label, "automated": auto, "score": score,
                         "human": human, "size": size, "label_gap": label_gap, "comments": comments})
        tables = {"label vs automated": agreement(label_auto)}
        pooled_lh = [p for r in raters for p in label_human[r]]
        pooled_ah = [p for r in raters for p in auto_human[r]]
        tables["label vs human (all raters)"] = agreement(pooled_lh)
        tables["automated vs human (all raters)"] = agreement(pooled_ah)
        if len(raters) > 1:
            for r in raters:
                tables[f"label vs {r}"] = agreement(label_human[r])
        inter = {}
        for i, r1 in enumerate(raters):
            for r2 in raters[i + 1:]:
                shared = [x for x in ids if x in ratings[r1] and x in ratings[r2]]
                if shared:
                    inter[f"{r1} vs {r2}"] = agreement(
                        [(ratings[r1][x]["difficulty"], ratings[r2][x]["difficulty"]) for x in shared])
        disagreements = sorted((r for r in rows if r["size"] > 0),
                               key=lambda r: (-r["label_gap"], -r["size"], r["item_id"]))
        per_exam[exam] = {"raters": raters, "tables": tables, "inter": inter,
                          "disagreements": disagreements, "n_items": len(ids)}
    if unknown:
        per_exam.setdefault("_unknown", {"ids": unknown})
    return per_exam


def disagreements_md(exam: str, res: dict[str, Any]) -> str:
    out = [f"# Difficulty calibration: comparison for {exam}", "",
           f"Raters: {', '.join(res['raters'])}. Items rated: {res['n_items']}. Generated by "
           "`scripts/calibration_packet.py compare`; no label was changed.", "",
           "## Agreement", "", "Exact = share of items on the same level; kappa = quadratic-weighted "
           "Cohen's kappa (n/a when undefined).", "",
           "| Pair | n | Exact | Kappa |", "|---|---|---|---|"]
    out += [a.row(name) for name, a in res["tables"].items()]
    if res["inter"]:
        out += ["", "## Inter-rater agreement", "", "| Pair | n | Exact | Kappa |", "|---|---|---|---|"]
        out += [a.row(name) for name, a in res["inter"].items()]
    out += ["", "## Disagreements", "",
            "Sorted by the largest gap between the current label and any human rating, then by the "
            "spread across all readings (0 = all agree, 2 = easy against hard). Resolve each through a "
            "CMS revision and the two-person approval (docs/CALIBRATION_PROCESS.md).", ""]
    if not res["disagreements"]:
        out.append("None: every reading agrees.")
    else:
        out += ["| Item | Label | Automated (score) | Human | Label gap | Spread | Comments |",
                "|---|---|---|---|---|---|---|"]
        for r in res["disagreements"]:
            human = ", ".join(f"{k}: {v}" for k, v in r["human"].items()) or "none"
            out.append(f"| `{r['item_id']}` | {r['label']} | {r['automated']} ({r['score']}) | {human} | "
                       f"{r['label_gap']} | {r['size']} | {r['comments'].replace('|', '/')} |")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ CLI

def open_questions(root: Path = ROOT / "cartridges", exams: Iterable[str] = OPEN_EXAMS
                   ) -> dict[str, list[Question]]:
    carts = load_all(root)
    return {e: list(carts[e].questions.values()) for e in exams if e in carts}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample", help="write review packets, keys and rating forms")
    s.add_argument("--exam", action="append", choices=OPEN_EXAMS, help="default: all open exams")
    s.add_argument("--per-band", type=int, default=DEFAULT_PER_BAND)
    s.add_argument("--seed", type=int, default=DEFAULT_SEED)
    s.add_argument("--blind", action="store_true", help="omit the current label and automated measure")
    s.add_argument("--out", type=Path, default=OUT)
    c = sub.add_parser("compare", help="compare filled rating forms with the label and the automated measure")
    c.add_argument("--ratings", type=Path, nargs="+", required=True, help="one filled form.csv per rater")
    c.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)

    if args.cmd == "sample":
        exams = tuple(args.exam or OPEN_EXAMS)
        for exam, qs in open_questions(exams=exams).items():
            items = sample(qs, per_band=args.per_band, seed=args.seed, exam=exam)
            d = write_packet(exam, items, args.out, seed=args.seed, per_band=args.per_band, blind=args.blind)
            print(f"{exam}: {len(items)} items -> {d}")
        return 0

    ratings = read_ratings(args.ratings)
    questions = {q.id: (e, q) for e, qs in open_questions().items() for q in qs}
    result = compare(ratings, questions)
    for exam, res in result.items():
        if exam == "_unknown":
            print(f"not served in an open exam (skipped): {', '.join(res['ids'])}")
            continue
        d = args.out / exam
        d.mkdir(parents=True, exist_ok=True)
        (d / "disagreements.md").write_text(disagreements_md(exam, res), encoding="utf-8")
        print(f"{exam}: {res['n_items']} items, {len(res['disagreements'])} disagreements -> {d / 'disagreements.md'}")
        for name, a in {**res["tables"], **res["inter"]}.items():
            print("  " + a.row(name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
