"""Level audit (brief A2): is every maths item at the level of the exam it is served for?

Code measures, per item, from the item's own verified solution and stem:
  * steps     lines of the solution that do work (not the "Answer:" line, not a restatement of the stem). Reported, but
              NOT used for the flag or the band: padding a solution with extra lines inflated it (rules 2026-11-17.1)
  * operations  DISTINCT operations the work lines use (a fixed tag list below). Repeating an operation on more lines,
              or splitting one calculation over several lines, adds nothing
  * concepts  distinct mathematical concepts the stem and solution use (a fixed tag list below)
  * context   whether the stem is set in a real-world or applied context
  * band      a provisional target band 1-3 (docs/content/BLUEPRINTS.md section 5.1)
  * below_exam_level   one distinct operation (unless it models a context using two or more concepts), or at most two
                       operations with one concept and no context (the bare drill)
and per option of a multiple-choice item whether the wrong option maps to a named misconception (a trap with a
misconception, or a verified diagnosis-overlay rule). Options that map to nothing are "filler distractors".

These are measured proxies, not a judgement of quality: the rules are versioned (RULES_VERSION) and documented in
docs/content/LEVEL_AUDIT.md. A sampled model judgement may later add evidence; the flag is always decided by code.
The audit never changes an item.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

RULES_VERSION = "level-2026-11-17.1"
MATHS = ("sat_math", "gre_quant", "gmat_quant")             # GMAT Data Insights was removed (maths-only cut)
THRESHOLD_BELOW = 0.10            # brief A2: a bank fails above 10% below exam level

CONCEPTS: dict[str, str] = {
    "linear": r"\bsolve\b|\blinear\b|\bslope\b|\bintercept\b|\d\s*[a-z]\s*[+-]\s*\d+(?:\.\d+)?\s*=",
    "system": r"\bsystem\b|\bsimultaneous|\bboth equations\b",
    "quadratic": r"\^ ?2\b|²|\bsquared?\b|\bquadratic\b|\bparabola\b|\bvertex\b|\bdiscriminant\b",
    "exponent": r"\^ ?(?:[3-9]|\d{2,}|\(|[a-z])|\bexponent|\bpower\b|\bgrowth\b|\bdecay\b",
    "root": r"√|\bsqrt\b|\broot\b",
    "percent": r"%|\bpercent",
    "ratio_rate": r"\bratio\b|\brate\b|\bper (?:hour|minute|second|day|week|unit|item)\b|\bproportion",
    "probability": r"\bprobability\b|\bchance\b|\bat random\b|\blikely\b",
    "statistics": r"\bmean\b|\baverage\b|\bmedian\b|\bmode\b|\bstandard deviation\b|\brange\b|\bquartile|\bpercentile",
    "geometry": r"\btriangle|\bcircle|\bangle|\barea\b|\bperimeter\b|\bvolume\b|\bradius\b|\bdiameter\b|\bpolygon|"
                r"\brectangle|\bsquare\b|\bcylinder|\bcube\b|\bsphere|\bhypotenuse",
    "trigonometry": r"\bsin\b|\bcos\b|\btan\b|\bsine\b|\bcosine\b|\btangent\b|\bradians?\b",
    "function": r"\b[fgh]\(|\bfunction\b",
    "inequality": r"[<>≤≥]|\binequalit|\bat least\b|\bat most\b|\bgreater than\b|\bless than\b",
    "absolute_value": r"\|[^|]+\||\babsolute value\b",
    "counting": r"\bhow many ways\b|\barrangements?\b|\bcombinations?\b|\bpermutations?\b|\bchoose\b|\bselect(?:ed)? \d",
    "number_properties": r"\bdivisible\b|\bremainder\b|\bprime\b|\bfactors?\b|\bmultiples?\b|\bodd\b|\beven\b|"
                         r"\bintegers?\b|\bdigits?\b|\bgcd\b|\blcm\b",
    "sets": r"\bneither\b|\bboth\b.*\band\b|\boverlap|\bvenn\b",
    "data_display": r"\btable\b|\bgraph\b|\bchart\b|\bscatterplot\b|\bhistogram\b|\bbox ?plot\b",
}
# Operations a solution line can perform. A solution's work is the SET of these across its work lines (blueprint 5.1:
# "reasoning steps"; a step is a new operation applied, not another line). Symbols and verbs, deliberately plain.
OPERATIONS: dict[str, str] = {
    "add": r"\+|\badd(?:s|ed|ing)?\b|\bsum\b|\bplus\b",
    "subtract": r"\s[-−]\s|\bsubtract|\bminus\b|\bdifference\b",
    "multiply": r"[*×·]|\bmultipl|\btimes\b|\d\(|\)\d",         # "5(35)" is 5 times 35
    "divide": r"/|÷|\bdivid|\bper\b",
    "power": r"\^|\bsquar(?:e|ed|ing)\b|\bcube",
    "root": r"√|\bsqrt\b|\broot\b",
    "factor_expand": r"\)\s*\(|\bfactor|\bexpand|\bdistribut|\bfoil\b|\bcomplete the square",
    "substitute": r"\bsubstitut|\bplug",
    "eliminate": r"\beliminat",
    "compare": r"[<>≤≥]|\bcompare|\bgreater\b|\bless than\b",
    "percent": r"%|\bpercent",
    "absolute_value": r"\||\babsolute",
    "counting": r"!|\bC\(|\bP\(|\bchoose\b|\barrange|\bcombination|\bpermutation|\bways\b",
    "order": r"\bincreasing order|\bsort|\bordered?\b",
    "mean": r"\bmean\b|\baverage\b",
    "median": r"\bmedian\b",
    "mode": r"\bmode\b",
    "range": r"\brange\b",
    "remainder": r"\bremainder\b|\bmod\b|\bdivisible\b|\bgcd\b|\blcm\b|\bprime\b",
    "trigonometry": r"\bsin\b|\bcos\b|\btan\b",
}
_OP_RE = {k: re.compile(v, re.I) for k, v in OPERATIONS.items()}
_CONCEPT_RE = {k: re.compile(v, re.I) for k, v in CONCEPTS.items()}
CONTEXT_WORDS = re.compile(
    r"\$|\bcost|\bprice|\bpays?\b|\bpaid\b|\bsold\b|\bbuys?\b|\bstore\b|\bcompany\b|\bworkers?\b|\bstudents?\b|"
    r"\bteachers?\b|\bclass\b|\bschool\b|\bmiles?\b|\bkilomet|\bhours?\b|\bminutes?\b|\bdays?\b|\bweeks?\b|\byears?\b|"
    r"\bpopulation\b|\bsurvey|\bsample\b|\bexperiment|\bscientist|\bcity\b|\btown\b|\bfarm|\bcar\b|\btrain\b|"
    r"\bmachines?\b|\btank\b|\bpipes?\b|\bsalary|\bprofit|\binvest|\binterest\b|\bloan\b|\brecipe|\bgallons?\b|"
    r"\bliters?\b|\blitres?\b|\bkilograms?\b|\bpounds?\b|\bmarbles?\b|\bcards?\b|\bteam\b|\bgame\b|\bshop\b|"
    r"\bcustomers?\b|\bemployees?\b|\bsales\b|\brevenue\b|\bbudget\b|\btickets?\b", re.I)
_BARE_VALUE = re.compile(r"^\s*([A-Za-z]\w*)\s*=\s*[-−]?\d[\d.,/]*\s*\.?\s*$")
_ANSWER_LINE = re.compile(r"^\s*answer\s*:", re.I)
_SPACE = re.compile(r"\s+")


def _norm(s: str) -> str:
    return _SPACE.sub("", s).lower().replace("×", "*").replace("−", "-")


def work_lines(q) -> list[str]:
    """Solution lines that do work: not the "Answer:" line, not a restatement of a given."""
    stem = _norm(q.question or "")
    out = []
    for line in q.solution or ():
        if not line or _ANSWER_LINE.match(line):
            continue
        core = line.split("(")[0] if line.rstrip().endswith(")") else line      # "7x = 63 (subtract 8)" counts once
        if _norm(core) and _norm(core) in stem:                                   # restates a given
            continue
        out.append(line)
    return out


def steps(q) -> int:
    """Work lines. Reported only: a padded solution has more lines without more reasoning."""
    return len(work_lines(q))


def operations(q) -> list[str]:
    """Distinct operations the work lines use. A solution that does work but uses none of the tagged operations
    (a bare lookup or rewrite) counts as one."""
    lines = work_lines(q)
    ops = {k for k, rx in _OP_RE.items() if any(rx.search(line) for line in lines)}
    for prev, line in zip(lines, lines[1:]):       # "1.2P = 144" then "P = 120": isolating a coefficient is a division
        m = _BARE_VALUE.match(line)
        if m and re.search(rf"\d\s*\*?\s*{re.escape(m.group(1))}\b", prev):
            ops.add("divide")
    ops = sorted(ops)
    return ops or (["other"] if lines else [])


def concepts(q) -> list[str]:
    text = " ".join([q.question or "", *(q.solution or ())])
    return sorted(k for k, rx in _CONCEPT_RE.items() if rx.search(text))


def has_context(q) -> bool:
    stem = q.question or ""
    if getattr(q, "set_id", None) or getattr(q, "stimulus", None):              # a data set or shared stimulus
        return True
    return len(stem.split()) >= 18 and bool(CONTEXT_WORDS.search(stem))


def band(n_steps: int, n_concepts: int, context: bool) -> int:
    score = n_steps + max(0, n_concepts - 1) + (1 if context else 0)
    return 1 if score <= 3 else 2 if score <= 5 else 3


def option_map(q, overlay) -> tuple[int, int]:
    """(wrong options, wrong options mapped to a named misconception) for a choice item; (0, 0) otherwise."""
    if not q.choices:
        return 0, 0
    correct = set(getattr(q, "correct_choices", ()) or ())
    wrong = [k for k in q.choices if k not in correct]
    named = {t.answer for t in (q.traps or ()) if t.misconception}
    mapped = sum(1 for k in wrong if k in named or overlay(q.id, k))
    return len(wrong), mapped


def source(q) -> str:
    p = q.provenance or {}
    if p.get("dataset"):
        return str(p["dataset"])
    if "-gen-" in q.id:
        return "generated"
    return str(p.get("source") or "hand")


def family(q) -> str:
    m = re.search(r"-gen-([a-z0-9_]+?)(?:-\d+)?-\d{4}$", q.id)
    return m.group(1) if m else source(q)


def audit_item(q, overlay=lambda i, r: None) -> dict[str, Any]:
    lines, ops, cs, ctx = steps(q), operations(q), concepts(q), has_context(q)
    s = len(ops)
    # one operation is below level unless it models a context with two or more concepts (SAT "which function models...")
    below = (s <= 1 and not (ctx and len(cs) >= 2)) or (s <= 2 and len(cs) <= 1 and not ctx)
    wrong, mapped = option_map(q, overlay)
    return {"item_id": q.id, "skill": q.skill, "format": q.answer_format, "difficulty": q.difficulty,
            "source": source(q), "family": family(q), "steps": lines, "operations": ops, "n_ops": s, "concepts": cs, "context": ctx,
            "band": band(s, len(cs), ctx), "below_exam_level": below,
            "hard_single_step": (q.difficulty == "hard" and s <= 1),
            "wrong_options": wrong, "mapped_options": mapped,
            "provenance": {"by": "code", "rules_version": RULES_VERSION}}


def _stem_key(q) -> str:
    return re.sub(r"[^a-z0-9]", "", (q.question or "").lower())


def run(carts: dict, cartridges: tuple[str, ...] = MATHS) -> dict[str, Any]:
    try:
        from prepzy_check.diagnosis import lookup as overlay
    except Exception:                                                              # pragma: no cover
        def overlay(i, r):
            return None
    rows: dict[str, list[dict]] = {}
    for cid in cartridges:
        if cid in carts:
            rows[cid] = [audit_item(q, overlay) for q in carts[cid].questions.values()]
    exams: dict[str, Any] = {}
    for cid, rs in rows.items():
        n = len(rs) or 1
        wrong = sum(r["wrong_options"] for r in rs)
        mapped = sum(r["mapped_options"] for r in rs)
        by_skill: dict[str, Counter] = defaultdict(Counter)
        by_family: dict[str, Counter] = defaultdict(Counter)
        label_vs_band: Counter = Counter()
        for r in rs:
            by_skill[r["skill"]]["items"] += 1
            by_skill[r["skill"]]["below"] += r["below_exam_level"]
            by_skill[r["skill"]][f"band{r['band']}"] += 1
            by_family[r["family"]]["items"] += 1
            by_family[r["family"]]["below"] += r["below_exam_level"]
            label_vs_band[(r["difficulty"], r["band"])] += 1
        exp = {"easy": 1, "medium": 2, "hard": 3}
        mismatch = sum(v for (d, b), v in label_vs_band.items() if d in exp and exp[d] != b)
        below = sum(r["below_exam_level"] for r in rs)
        exams[cid] = {
            "items": len(rs), "below_exam_level": below, "below_share": round(below / n, 4),
            "passes_threshold": below / n <= THRESHOLD_BELOW,
            "hard_single_step": sum(r["hard_single_step"] for r in rs),
            "bands": {f"band{b}": sum(r["band"] == b for r in rs) for b in (1, 2, 3)},
            "context_share": round(sum(r["context"] for r in rs) / n, 4),
            "median_steps": sorted(r["steps"] for r in rs)[len(rs) // 2] if rs else 0,
            "median_ops": sorted(r["n_ops"] for r in rs)[len(rs) // 2] if rs else 0,
            "wrong_options": wrong, "wrong_options_mapped": mapped,
            "mapped_share": round(mapped / wrong, 4) if wrong else None,
            "filler_share": round(1 - mapped / wrong, 4) if wrong else None,
            "difficulty_label_disagrees_with_band": mismatch,
            "by_source": {s: {"items": c, "below": sum(r["below_exam_level"] for r in rs if r["source"] == s)}
                          for s, c in Counter(r["source"] for r in rs).most_common()},
            "by_skill": {k: dict(v) for k, v in sorted(by_skill.items())},
            "families_all_below": sorted(f for f, v in by_family.items() if v["items"] >= 5 and v["below"] == v["items"]),
            "examples_below": [{"item_id": r["item_id"], "difficulty": r["difficulty"], "steps": r["n_ops"],
                                "stem": carts[cid].questions[r["item_id"]].question[:140]}
                               for r in rs if r["below_exam_level"]][:8],
        }
    # brief A3/A7: a stem in two exams must carry the same difficulty; no stem shared between SAT and GRE/GMAT
    seen: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for cid in rows:
        for q in carts[cid].questions.values():
            k = _stem_key(q)
            if len(k) >= 30:
                seen[k].append((cid, q.id, q.difficulty))
    shared = [v for v in seen.values() if len({c for c, _, _ in v}) > 1]
    cross = {"stems_in_two_exams": len(shared),
             "sat_shared_with_gre_or_gmat": sum(1 for v in shared if any(c == "sat_math" for c, _, _ in v)),
             "different_difficulty_labels": sum(1 for v in shared if len({d for _, _, d in v}) > 1),
             "examples": shared[:5]}
    return {"rules_version": RULES_VERSION, "threshold_below": THRESHOLD_BELOW, "exams": exams,
            "cross_exam": cross, "rows": rows}


def write(report: dict[str, Any], out_dir: str | Path) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for cid, rs in report["rows"].items():
        (out / f"{cid}.ndjson").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rs))
    summary = {k: v for k, v in report.items() if k != "rows"}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    (out / "REPORT.md").write_text(markdown(summary))


def markdown(s: dict[str, Any]) -> str:
    lines = [f"# Level audit ({s['rules_version']})", "",
             "Measured by code from each item's verified solution and stem; no item was changed. "
             f"A bank passes when at most {int(s['threshold_below'] * 100)}% of its items are below exam level and no "
             "\"hard\" item is single-step. Rules: `docs/content/LEVEL_AUDIT.md`.", "",
             "This audit is the project's own heuristic (a fixed list of operations and concepts read from each "
             "solution), not an expert certification of exam level. Counts are those of the banks served when it was "
             "last regenerated (`python -m prepzy_check.tools level-audit`).", "",
             "| Exam bank | Items | Below exam level | Pass | Hard but single-step | Band 1 / 2 / 3 | In context | "
             "Median ops | Wrong options mapped to a misconception | Label disagrees with band |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for cid, e in s["exams"].items():
        b = e["bands"]
        mapped = "n/a" if e["mapped_share"] is None else f"{e['mapped_share']:.0%} of {e['wrong_options']}"
        lines.append(f"| {cid} | {e['items']} | {e['below_exam_level']} ({e['below_share']:.0%}) | "
                     f"{'yes' if e['passes_threshold'] and not e['hard_single_step'] else '**no**'} | "
                     f"{e['hard_single_step']} | {b['band1']} / {b['band2']} / {b['band3']} | {e['context_share']:.0%} | "
                     f"{e['median_ops']} | {mapped} | {e['difficulty_label_disagrees_with_band']} |")
    c = s["cross_exam"]
    lines += ["", f"Cross-exam: {c['stems_in_two_exams']} stems appear in two exams "
                  f"({c['sat_shared_with_gre_or_gmat']} shared between SAT and GRE/GMAT); "
                  f"{c['different_difficulty_labels']} of them carry different difficulty labels.", ""]
    for cid, e in s["exams"].items():
        lines += [f"## {cid}", "", "| Source | Items | Below level |", "|---|---|---|"]
        lines += [f"| {k} | {v['items']} | {v['below']} |" for k, v in e["by_source"].items()]
        lines += ["", "| Skill | Items | Below level | Band 1 / 2 / 3 |", "|---|---|---|---|"]
        for k, v in e["by_skill"].items():
            lines.append(f"| {k} | {v['items']} | {v.get('below', 0)} | "
                         f"{v.get('band1', 0)} / {v.get('band2', 0)} / {v.get('band3', 0)} |")
        if e["families_all_below"]:
            lines += ["", "Generator families whose every item is below level: "
                      + ", ".join(f"`{f}`" for f in e["families_all_below"])]
        lines += ["", "Examples below level:", ""]
        lines += [f"- `{x['item_id']}` ({x['difficulty']}, {x['steps']} operation{'s' if x['steps'] != 1 else ''}): "
                  f"{x['stem']}" for x in e["examples_below"]]
        lines.append("")
    return "\n".join(lines)
