"""First-wrong-step benchmark: the frozen scope definition and the metric dictionary (docs/70, docs/59 section 4k).

Part 1 (this block, frozen before any result was computed): what counts as a "supported and readable" submission.
The definition uses ONLY the corpus row (its lines, its label, its provenance). It never reads a checker's output,
so no checker can change which rows are in the subset, and the subset cannot be reshaped after seeing results.
A change to anything between the FROZEN markers needs a new DEFINITION_VERSION, a new hash in
eval/checker/SUPPORTED_DEFINITION.md, and a statement in the report that the subset changed.

All figures built on this are from synthetic, model-written working: a regression measure, not real-world reliability.
"""
from __future__ import annotations

import re

# ----------------------------------------------------------------------------------------- FROZEN: begin
DEFINITION_VERSION = "fws-supported-2026-11-18.1"

DEFINITION_TEXT = """\
A submission is SUPPORTED AND READABLE when all of these hold (inputs and labels only, never a checker result):
 S1. The question's key was verified by code and agreed by the cold verifier (provenance.verified_by_code and
     provenance.verifier_agreed are both true).
 S2. The working has an answer line: some line starts (after non-word characters) with "Answer" or "Final answer".
 S3. Every line before the answer line is a FORMAL line, and for a wrong submission every line up to and
     including the labelled first wrong line is a FORMAL line.
A FORMAL line contains at least one equation run. An equation run is a maximal stretch of numbers (with $ , . % and a
degree sign), single-letter variables (with an optional digit tail, e.g. h1), the words sqrt sin cos tan log ln abs pi,
the operators + - * x / ^ and brackets, and a relation (= < > <= >= != or the approximation, order and not-equal
signs), with an operand on each side of the relation. A run that starts the line with a relation (a chain line such
as "= 30/4") needs an operand only on its right. Words outside the run are allowed (a lead-in such as "Then divide:")
and never make a line unreadable; a relation whose left side is a word ("Favorable outcomes = 5") is not an equation
run. A line with no equation run is prose or a meaning line and is not formal.
The supported subset of ALL wrong submissions is reported next to the all-wrong view and never replaces it.
"""
# ----------------------------------------------------------------------------------------- FROZEN: end

_TOKEN = re.compile(r"""
  (?P<num>\$?\d[\d,]*(?:\.\d+)?[%°]?|\$?\.\d+[%°]?)
 |(?P<func>(?:sqrt|sin|cos|tan|log|ln|abs|pi)(?![A-Za-z]))
 |(?P<var>(?<![A-Za-z])[A-Za-z](?:_?\d+)?(?![A-Za-z]))
 |(?P<rel>≈|≤|≥|<=|>=|!=|≠|=|<|>)
 |(?P<op>[+\-−*×÷·/^√²³()\[\]{}!|°%$])
 |(?P<space>\s+)
 |(?P<other>.)
""", re.X | re.S)

_OPERAND_LEFT_OPS = set(")]}²³%°!$|")
_OPERAND_RIGHT_OPS = set("([{-−+√$|")


def _runs(line: str) -> list[list[tuple[str, str]]]:
    runs: list[list[tuple[str, str]]] = []
    cur: list[tuple[str, str]] = []
    for m in _TOKEN.finditer(line):
        kind = m.lastgroup or "other"
        if kind == "other":
            if cur:
                runs.append(cur)
            cur = []
        elif kind == "space":
            if cur:
                cur.append((kind, m.group()))
        else:
            cur.append((kind, m.group()))
    if cur:
        runs.append(cur)
    return runs


def _operand_left(tok: tuple[str, str]) -> bool:
    return tok[0] in ("num", "var", "func") or (tok[0] == "op" and tok[1] in _OPERAND_LEFT_OPS)


def _operand_right(tok: tuple[str, str]) -> bool:
    return tok[0] in ("num", "var", "func") or (tok[0] == "op" and tok[1] in _OPERAND_RIGHT_OPS)


def is_formal_line(line: str) -> bool:
    stripped = line.strip()
    lead = len(line) - len(line.lstrip())
    for run in _runs(line):
        toks = [t for t in run if t[0] != "space"]
        for i, t in enumerate(toks):
            if t[0] != "rel":
                continue
            right = i + 1 < len(toks) and _operand_right(toks[i + 1])
            left = i > 0 and _operand_left(toks[i - 1])
            if left and right:
                return True
            # a chain line starts with the relation itself ("= 30/4"): the run is the whole start of the line
            if i == 0 and right and stripped.startswith(t[1]) and line.index(stripped[0]) == lead:
                return True
    return False


_ANSWER = re.compile(r"^\W*(final\s+)?answer\b", re.I)


def answer_line_index(lines: list[str]) -> int | None:
    for i, line in enumerate(lines):
        if _ANSWER.match(line):
            return i
    return None


def supported_readable(row: dict) -> bool:
    """The frozen S1-S3 test on one corpus row (a dict as in eval/checker/corpus/*.jsonl)."""
    prov = row.get("provenance") or {}
    if not (prov.get("verified_by_code") and prov.get("verifier_agreed")):
        return False
    lines = [str(x) for x in row["lines"]]
    ans = answer_line_index(lines)
    if ans is None:
        return False
    label = row["label"]
    upto = ans
    if label.get("verdict") == "incorrect" and label.get("first_wrong_line") is not None:
        upto = max(ans, int(label["first_wrong_line"]))        # lines 1..first_wrong_line (1-based) must be formal
    return all(is_formal_line(lines[i]) for i in range(upto) if i != ans)


# ======================================================================================================================
# Part 2: the metric dictionary (docs/70) and the four-level taxonomy, recomputed from rows. Pure code, no model call.
# ======================================================================================================================
import json
from collections import Counter, defaultdict
from pathlib import Path

JUDGED_INCORRECT = {"incorrect", "error_found"}


def cp_bounds(k: int, n: int) -> tuple[float, float]:
    """Exact (Clopper-Pearson) 95% interval."""
    from scipy.stats import beta
    if n == 0:
        return 0.0, 1.0
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def rate(k: int, n: int) -> dict:
    lo, hi = cp_bounds(k, n)
    return {"k": k, "n": n, "value": (k / n) if n else None, "lower95": lo, "upper95": hi}


def fmt(x: dict) -> str:
    if not x["n"]:
        return "n/a (0)"
    return f"{x['value']:.1%} ({x['k']}/{x['n']}; {x['lower95']:.1%}-{x['upper95']:.1%})"


def load_jsonl(path: str | Path) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def join(corpus: list[dict], results: list[dict]) -> list[dict]:
    """Pair each result row with its corpus row. Results keep the corpus order (ids repeat, so the join is by position
    within the result's input types, and every id and label is asserted equal)."""
    types = {r["input"] for r in results}
    pool = [c for c in corpus if c["input_type"] in types]
    assert len(pool) == len(results), f"{len(pool)} corpus rows for {len(results)} results"
    out = []
    for c, r in zip(pool, results):
        assert c["id"] == r["id"] and c["label"] == r["label"], f"row mismatch at {c['id']}"
        out.append({"corpus": c, "res": r, "supported": supported_readable(c)})
    return out


def kind(res: dict) -> str:
    """The checker's verdict class: incorrect (a verdict that names the working wrong), correct, or abstain (everything
    else: needs_review, no_answer, confirm_reading, an error, an explicit abstention)."""
    v = res.get("verdict")
    if v in JUDGED_INCORRECT:
        return "incorrect"
    if v == "correct":
        return "correct"
    return "abstain"


def is_wrong(item: dict) -> bool:
    lab = item["corpus"]["label"]
    return lab["verdict"] == "incorrect" and lab.get("first_wrong_line") is not None


def line_found(item: dict) -> bool:
    res = item["res"]
    return is_wrong(item) and kind(res) == "incorrect" and res.get("first_wrong_line") == item["corpus"]["label"]["first_wrong_line"]


def line_predicted(item: dict) -> bool:
    res = item["res"]
    return kind(res) == "incorrect" and res.get("first_wrong_line") is not None


def metrics(items: list[dict]) -> dict:
    """The five dictionary metrics on one set of items (the eligible set is the items passed in). Numerator,
    denominator and the 95% interval are kept for each."""
    wrong = [i for i in items if is_wrong(i)]
    correct = [i for i in items if i["corpus"]["label"]["verdict"] == "correct"]
    named_adj = [i for i in wrong if kind(i["res"]) == "incorrect" and i["res"].get("misconception")]
    gold_mis = [i for i in wrong if i["corpus"]["label"].get("misconception")]
    judged = [i for i in items if kind(i["res"]) != "abstain"]
    verdict_ok = [i for i in items if (kind(i["res"]) == "correct") == (i["corpus"]["label"]["verdict"] == "correct")
                  and kind(i["res"]) != "abstain"]
    return {
        "submissions": rate(len(items), len(items)) | {"wrong": len(wrong), "correct": len(correct)},
        "first_line_recall": rate(sum(line_found(i) for i in wrong), len(wrong)),
        "first_line_precision": rate(sum(line_found(i) for i in items), sum(line_predicted(i) for i in items)),
        "misconception_accuracy": rate(sum(i["res"]["misconception"] == i["corpus"]["label"].get("misconception") for i in named_adj),
                                       len(named_adj)),
        "misconception_recall": rate(sum(kind(i["res"]) == "incorrect" and i["res"].get("misconception") == i["corpus"]["label"]["misconception"]
                                         for i in gold_mis), len(gold_mis)),
        "abstention_rate": rate(sum(kind(i["res"]) == "abstain" for i in items), len(items)),
        "verdict_accuracy_end_to_end": rate(len(verdict_ok), len(items)),
        "verdict_accuracy_of_judged": rate(len(verdict_ok), len(judged)),
        "wrong_verdicts": rate(sum(kind(i["res"]) == "correct" for i in wrong), sum(kind(i["res"]) != "abstain" for i in wrong)),
        "false_alarms": rate(sum(kind(i["res"]) == "incorrect" for i in correct), sum(kind(i["res"]) != "abstain" for i in correct)),
        "wrong_line_identified": rate(sum(line_predicted(i) and not line_found(i) for i in items), sum(line_predicted(i) for i in items)),
    }


def two_views(items: list[dict]) -> dict:
    """(a) end-to-end across ALL submissions, wrong ones included whether supported or not, abstentions as misses;
    (b) the frozen supported-and-readable subset. The share of all wrong working the subset covers is returned too."""
    sub = [i for i in items if i["supported"]]
    wrong_all = [i for i in items if is_wrong(i)]
    wrong_sub = [i for i in sub if is_wrong(i)]
    return {"all": metrics(items), "supported": metrics(sub),
            "supported_share_of_wrong": rate(len(wrong_sub), len(wrong_all)),
            "supported_share_of_all": rate(len(sub), len(items))}


# ----------------------------------------------------------------------------------------- the four-level taxonomy
L2_MAP = {"arithmetic slip": "arithmetic", "sign error": "sign",
          "copied a number wrongly from the line above": "transposition (copying)",
          "used a wrong formula": "wrong formula", "misread a number in the question": "misread a question number",
          "dropped a condition from the question": "logical reasoning (dropped condition)", "misconception": "conceptual"}


def l1_input(item: dict) -> str:
    """Level 1, from the corpus row alone (the frozen readability test). Handwriting does not occur in this corpus."""
    c = item["corpus"]
    lines = [str(x) for x in c["lines"]]
    prov = c.get("provenance") or {}
    if c["input_type"] == "typed_ocr_noise":
        return "transcription noise (OCR-like)"
    if answer_line_index(lines) is None:
        return "incomplete working (no answer line)"
    if not (prov.get("verified_by_code") and prov.get("verifier_agreed")):
        return "question key unverified"
    if not item["supported"]:
        return "prose or meaning line (no equation to check)"
    return "readable typed working"


def l2_math(item: dict) -> str:
    kind_ = item["corpus"]["label"].get("error_kind")
    if kind_ == "misconception" and "distribut" in (item["corpus"]["label"].get("misconception") or ""):
        return "distribution"
    return L2_MAP.get(kind_, kind_ or "unlabelled")


def l3_outcome(item: dict) -> str:
    """Level 3 on a wrong submission. 'wrong line identified' is its own outcome, separate from 'no line identified'."""
    res = item["res"]
    k = kind(res)
    if k == "correct":
        return "incorrect verdict (said the working is right)"
    if k == "abstain":
        return "abstained"
    if res.get("first_wrong_line") is None:
        return "no line identified"
    if res["first_wrong_line"] == item["corpus"]["label"]["first_wrong_line"]:
        return "correct line identified"
    return "wrong line identified"


L3_ORDER = ["correct line identified", "wrong line identified", "no line identified", "abstained",
            "incorrect verdict (said the working is right)"]


def l4_misconception(item: dict) -> str:
    res, lab = item["res"], item["corpus"]["label"]
    if kind(res) != "incorrect" or not res.get("misconception"):
        return "none identified"
    return "correct" if res["misconception"] == lab.get("misconception") else "incorrect"


def taxonomy(items: list[dict]) -> dict:
    """Cross-tabs of levels 1-4 over every wrong submission (the successes are their own L3 outcome, so every
    denominator is visible). Splits: exam, family (the corpus skill), input type."""
    wrong = [i for i in items if is_wrong(i)]
    out: dict = {"wrong": len(wrong)}
    rows = [{"exam": i["corpus"]["exam"], "family": f'{i["corpus"]["exam"]}: {i["corpus"]["skill"]}', "input": i["corpus"]["input_type"],
             "l1": l1_input(i), "l2": l2_math(i), "l3": l3_outcome(i), "l4": l4_misconception(i),
             "gold_misconception": bool(i["corpus"]["label"].get("misconception")), "supported": i["supported"]} for i in wrong]
    out["rows"] = rows
    out["l3"] = dict(Counter(r["l3"] for r in rows))
    for split in ("exam", "family", "input", "l1", "l2", "l4"):
        tab: dict = defaultdict(Counter)
        for r in rows:
            tab[r[split]][r["l3"]] += 1
        out["by_" + split] = {k: dict(v) for k, v in sorted(tab.items())}
    out["l1_by_l2_failed"] = {}
    tab = defaultdict(Counter)
    for r in rows:
        if r["l3"] != "correct line identified":
            tab[r["l1"]][r["l2"]] += 1
    out["l1_by_l2_failed"] = {k: dict(v) for k, v in sorted(tab.items())}
    tab = defaultdict(Counter)
    for r in rows:
        if r["l3"] != "correct line identified":
            tab[r["l3"]][r["l4"]] += 1
    out["l3_by_l4_failed"] = {k: dict(v) for k, v in sorted(tab.items())}
    return out
