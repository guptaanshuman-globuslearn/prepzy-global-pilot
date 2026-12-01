"""Recompute the first-wrong-step baseline (docs/70, docs/59 section 4k) from stored rows. No model call.

    PYTHONPATH=src python scripts/first_wrong_step_baseline.py            # writes the report and the JSON
    PYTHONPATH=src python scripts/first_wrong_step_baseline.py --check    # exit 1 if the committed report is stale

Inputs: eval/checker/corpus/*.jsonl (lines, labels), and one rows file per checker path under reports/checker_eval/:
  v1_code_rows.jsonl   Checker V1, live typed path, code only (eval/checker/run_v1_rows.py --mode code)
  v1_model_rows.jsonl  Checker V1, live typed path with a model extractor and step judge (--mode model; typed rows only)
  v2_15_rows.jsonl     Checker V2 .15, final code, gpt-5.4 + gpt-5.5, parse mini (all 6,650 rows)
  v2_15_strong_rows.jsonl  the earlier typed-only V2 .15 snapshot, kept for reconciliation
All figures are synthetic, model-written working: a regression measure, not real-world reliability.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from fractions import Fraction
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from prepzy_check import first_wrong_step as fws  # noqa: E402

CORPUS = ROOT / "eval" / "checker" / "corpus"
EVAL = ROOT / "reports" / "checker_eval"
OUT_MD = EVAL / "first_wrong_step_baseline.md"
OUT_JSON = EVAL / "first_wrong_step_baseline.json"

SYSTEMS = [("v1_code", "Checker V1 (live path, code only)", "v1_code_rows.jsonl"),
           ("v1_model", "Checker V1 (live path, with a model extractor and step judge)", "v1_model_rows.jsonl"),
           ("v2", "Checker V2 .15 (final code, rows v2_15_rows.jsonl)", "v2_15_rows.jsonl"),
           ("v2_strong", "Checker V2 .15 earlier strong snapshot (rows v2_15_strong_rows.jsonl)", "v2_15_strong_rows.jsonl")]

ROWS = [("first_line_recall", "First-line recall"), ("first_line_precision", "First-line precision"),
        ("misconception_accuracy", "Misconception accuracy"), ("abstention_rate", "Abstention rate"),
        ("verdict_accuracy_end_to_end", "Verdict accuracy, end to end (abstention = not correct)"),
        ("verdict_accuracy_of_judged", "Verdict accuracy, of judged submissions"),
        ("wrong_verdicts", "Wrong verdicts (said right on wrong working), of judged wrong"),
        ("false_alarms", "False alarms (said wrong on right working), of judged right"),
        ("wrong_line_identified", "A line named that is not the labelled first wrong line, of lines named"),
        ("misconception_recall", "Misconception named correctly, of wrong working with a labelled misconception")]


def load_all() -> dict:
    corpus = [r for p in sorted(CORPUS.glob("*.jsonl")) for r in fws.load_jsonl(p)]
    out = {}
    for key, title, fname in SYSTEMS:
        path = EVAL / fname
        if path.exists():
            out[key] = (title, fws.join(corpus, fws.load_jsonl(path)))
    return out


def by_input(items, name):
    return [i for i in items if i["corpus"]["input_type"] == name]


def md_views(v: dict) -> list[str]:
    out = ["| Metric | (a) End to end: ALL wrong working, unreadable and unsupported included | (b) Supported and readable subset |",
           "|---|---|---|"]
    for k, label in ROWS:
        out.append(f"| {label} | {fws.fmt(v['all'][k])} | {fws.fmt(v['supported'][k])} |")
    a, b = v["all"]["submissions"], v["supported"]["submissions"]
    out.append(f"| Eligible set | {a['n']} submissions ({a['wrong']} wrong, {a['correct']} right) | "
               f"{b['n']} submissions ({b['wrong']} wrong, {b['correct']} right) |")
    return out


def by_exam_table(items) -> list[str]:
    out = ["| Exam | Wrong working | Recall (a) | Recall (b) supported | Precision (a) | Precision (b) | Abstention (a) |", "|---|---|---|---|---|---|---|"]
    for exam in sorted({i["corpus"]["exam"] for i in items}):
        v = fws.two_views([i for i in items if i["corpus"]["exam"] == exam])
        out.append(f"| {exam} | {v['all']['submissions']['wrong']} | {fws.fmt(v['all']['first_line_recall'])} | "
                   f"{fws.fmt(v['supported']['first_line_recall'])} | {fws.fmt(v['all']['first_line_precision'])} | "
                   f"{fws.fmt(v['supported']['first_line_precision'])} | {fws.fmt(v['all']['abstention_rate'])} |")
    return out


def by_error_table(items) -> list[str]:
    out = ["| Error category (level 2) | Wrong working | Supported | Recall (a) | Recall (b) supported |", "|---|---|---|---|---|"]
    for cat in sorted({fws.l2_math(i) for i in items if fws.is_wrong(i)}):
        sub = [i for i in items if fws.is_wrong(i) and fws.l2_math(i) == cat]
        sup = [i for i in sub if i["supported"]]
        out.append(f"| {cat} | {len(sub)} | {len(sup)} | {fws.fmt(fws.rate(sum(fws.line_found(i) for i in sub), len(sub)))} | "
                   f"{fws.fmt(fws.rate(sum(fws.line_found(i) for i in sup), len(sup)))} |")
    return out


def tax_table(split: dict, header: str) -> list[str]:
    cols = fws.L3_ORDER
    out = [f"| {header} | Wrong working | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
    for k, d in split.items():
        n = sum(d.values())
        out.append(f"| {k} | {n} | " + " | ".join(f"{d.get(c, 0)} ({d.get(c, 0) / n:.0%})" for c in cols) + " |")
    return out


def cross(split: dict, header: str, keys: list[str]) -> list[str]:
    out = [f"| {header} | Failed total | " + " | ".join(keys) + " |", "|---|---|" + "---|" * len(keys)]
    for k, d in split.items():
        out.append(f"| {k} | {sum(d.values())} | " + " | ".join(str(d.get(c, 0)) for c in keys) + " |")
    return out


_EXTRACTED = re.compile(r"extracted by (\w+); verified by code \(skill [^,]+, key ([^)]+)\)")


def key_audit(items) -> dict:
    """For V1: when an off-bank question was resolved to a key, was the key the corpus key (which comes from a SymPy
    formulation, not a model)? Counted per distinct question and per row, by extractor, and what the wrong keys did."""
    per_q: dict = {}
    rows = Counter()
    wrong_key_false_alarms = wrong_key_wrong_verdicts = 0
    for i in items:
        for t in i["res"].get("decision_trace") or []:
            m = _EXTRACTED.search(t)
            if not m:
                continue
            try:
                ok = Fraction(m.group(2)) == Fraction(i["corpus"]["key"])
            except (ValueError, ZeroDivisionError):
                ok = None
            per_q.setdefault(i["corpus"]["question"], set()).add((m.group(1), ok))
            rows[(m.group(1), ok)] += 1
            if ok is False and fws.kind(i["res"]) == "incorrect" and i["corpus"]["label"]["verdict"] == "correct":
                wrong_key_false_alarms += 1
            if ok is False and fws.kind(i["res"]) == "correct" and i["corpus"]["label"]["verdict"] == "incorrect":
                wrong_key_wrong_verdicts += 1
    qs = Counter(x for v in per_q.values() for x in v)
    return {"questions_resolved": len(per_q), "questions": {f"{a}:{'right' if b else 'WRONG'} key": n for (a, b), n in sorted(qs.items(), key=str)},
            "rows": {f"{a}:{'right' if b else 'WRONG'} key": n for (a, b), n in sorted(rows.items(), key=str)},
            "false_alarms_on_wrong_key": wrong_key_false_alarms, "wrong_verdicts_on_wrong_key": wrong_key_wrong_verdicts,
            "rows_with_no_key": sum(1 for i in items if not any(_EXTRACTED.search(t) for t in (i["res"].get("decision_trace") or [])))}


def any_line_shown(items) -> dict:
    """Beyond the dictionary: V1 shows a "take another look" line even on a held (needs-review) result. Counting any line
    the student is shown, verdict or hint, as a prediction (V2 never shows a line except in a released verdict)."""
    shown = [i for i in items if i["res"].get("first_wrong_line") is not None and fws.kind(i["res"]) != "correct"]
    wrong = [i for i in items if fws.is_wrong(i)]
    hit = [i for i in shown if fws.is_wrong(i) and i["res"]["first_wrong_line"] == i["corpus"]["label"]["first_wrong_line"]]
    return {"recall_any_line_shown": fws.rate(len(hit), len(wrong)), "precision_any_line_shown": fws.rate(len(hit), len(shown))}


def v1_extras(items) -> dict:
    res = [i["res"] for i in items]
    pred = [i for i in items if fws.line_predicted(i)]
    return {"any_line_shown": any_line_shown(items), "key_audit": key_audit(items), "errors": sum(r.get("verdict") == "error" for r in res),
            "error_distinct_questions": len({i["corpus"]["question"] for i in items if i["res"].get("verdict") == "error"}),
            "line_basis": dict(Counter(i["res"].get("basis") for i in pred)),
            "line_found_by_basis": dict(Counter(i["res"].get("basis") for i in items if fws.line_found(i))),
            "held_hint_line_matches": sum(1 for i in items if fws.is_wrong(i) and fws.kind(i["res"]) == "abstain"
                                          and i["res"].get("first_wrong_line") == i["corpus"]["label"]["first_wrong_line"]),
            "held_hint_line_shown": sum(1 for i in items if fws.kind(i["res"]) == "abstain" and i["res"].get("first_wrong_line") is not None),
            "false_alarm_on_label_noise": sum(1 for i in items if fws.kind(i["res"]) == "incorrect"
                                              and i["corpus"]["label"]["verdict"] == "correct" and i["corpus"]["label"].get("correct_by_luck")),
            "false_alarm_total": sum(1 for i in items if fws.kind(i["res"]) == "incorrect" and i["corpus"]["label"]["verdict"] == "correct")}


def build() -> tuple[str, dict]:
    data = load_all()
    rep: dict = {"definition_version": fws.DEFINITION_VERSION, "systems": {}}
    md = ["# First-wrong-step baseline: the live typed checker (V1) and Checker V2 .15, side by side", "",
          "**Everything below is from synthetic, model-written student working on questions that are not in Prepzy's bank "
          "(eval/checker/README.md). It is a regression measure on a set the checkers were tuned against, not evidence of "
          "real-world reliability. No real student working, and no handwriting, is in it.** Regenerate with "
          "`PYTHONPATH=src python scripts/first_wrong_step_baseline.py`; the definitions are pinned by "
          "`tests/test_v25_first_wrong_step.py`.", ""]
    md += ["## 1. Metric dictionary (docs/70, used exactly)", "",
           "| Metric | Definition | Numerator / denominator / eligible set in this report |", "|---|---|---|",
           "| First-line recall | Correctly identified first errors / all eligible actual first errors | numerator: wrong submissions where the checker released an *incorrect* verdict naming exactly the labelled first wrong line; denominator: all wrong submissions with a labelled first wrong line (b: only the supported ones) |",
           "| First-line precision | Correctly identified first errors / all first errors predicted | denominator: every released first-wrong-line prediction on any submission in the eligible set, including a line named on working that is actually right |",
           "| Misconception accuracy | Correctly named misconceptions / adjudicated misconception predictions | adjudicated = a misconception named on a wrong submission where a verdict was released; correct = equals the labelled misconception (a slip has none, so naming one there is incorrect) |",
           "| Abstention rate | Abstentions / all eligible submissions | abstention = any result that is not a released correct or incorrect verdict (needs review, no answer, confirm reading, an error, an explicit abstain); eligible = right and wrong submissions |",
           "| Verdict accuracy | Correct verdicts / all submissions with a verifiable verdict | every submission has a construction label, so all are verifiable; reported end to end (an abstention is not a correct verdict) and, separately, of judged submissions only |",
           "", "Intervals are exact (Clopper-Pearson) 95% bounds. A line is *found* only when the verdict is *incorrect* and the "
           "line number equals the labelled first wrong line. A line shown on a held (needs-review) result is not a verdict "
           "and is not counted as found; it is reported separately for V1.", ""]
    md += ["## 2. The frozen definition of supported and readable", "",
           f"Version `{fws.DEFINITION_VERSION}`, committed in `eval/checker/SUPPORTED_DEFINITION.md` before any figure here was "
           "computed. It reads only the corpus row (lines, label, provenance); no checker output enters it, so the subset is "
           "identical for every checker and cannot be reshaped by results.", "", "```", fws.DEFINITION_TEXT.strip(), "```", ""]
    first = next(iter(data.values()))[1]
    typed_ref = by_input(first, "typed")
    share = fws.two_views(typed_ref)
    corpus_all = [r for p in sorted(CORPUS.glob("*.jsonl")) for r in fws.load_jsonl(p)]
    all_items = [{"corpus": c, "res": {}, "supported": fws.supported_readable(c)} for c in corpus_all]
    rep["supported_share"] = {}
    md += ["### Share of all wrong working the definition covers", "", "| Set | Wrong working | Supported and readable | Share |", "|---|---|---|---|"]
    for name, sel in (("typed", lambda i: i["corpus"]["input_type"] == "typed"),
                      ("typed with OCR-like noise", lambda i: i["corpus"]["input_type"] == "typed_ocr_noise"),
                      ("both", lambda i: True)):
        sub = [i for i in all_items if sel(i)]
        w = [i for i in sub if fws.is_wrong(i)]
        s = [i for i in w if i["supported"]]
        r = fws.rate(len(s), len(w))
        rep["supported_share"][name] = r
        md.append(f"| {name} | {len(w)} | {len(s)} | {fws.fmt(r)} |")
    for exam in sorted({i["corpus"]["exam"] for i in all_items}):
        w = [i for i in all_items if fws.is_wrong(i) and i["corpus"]["exam"] == exam and i["corpus"]["input_type"] == "typed"]
        s = [i for i in w if i["supported"]]
        md.append(f"| typed, {exam} | {len(w)} | {len(s)} | {fws.fmt(fws.rate(len(s), len(w)))} |")
    md += ["", "The other wrong working (prose or meaning lines, no answer line) is still in view (a). View (b) is never offered "
           "without view (a) and this share.", ""]

    md += ["## 3. Headline: typed working (4,938 submissions), two views side by side", ""]
    for key, (title, items) in data.items():
        typed = by_input(items, "typed")
        if not typed:
            continue
        v = fws.two_views(typed)
        rep["systems"][key] = {"title": title, "typed": v}
        md += [f"### {title}", ""] + md_views(v) + [""]
        md += by_exam_table(typed) + [""]
        md += by_error_table(typed) + [""]
        if key.startswith("v1"):
            ex = v1_extras(typed)
            rep["systems"][key]["extras"] = ex
            md += [f"V1 detail (typed): checker errors (an exception, no result) {ex['errors']} rows on {ex['error_distinct_questions']} distinct "
                   f"questions, counted as abstentions; lines named by basis {ex['line_basis']}; correct lines by basis {ex['line_found_by_basis']}; "
                   f"false alarms {ex['false_alarm_total']}, of which {ex['false_alarm_on_label_noise']} are rows whose label is right only by luck "
                   f"(a false line reaching the right answer); a held (needs-review) result showed a line on {ex['held_hint_line_shown']} rows, "
                   f"the labelled line on {ex['held_hint_line_matches']} of the wrong ones (not counted as found).", ""]
            al = ex["any_line_shown"]
            md += [f"Beyond the dictionary, counting any line V1 shows the student (a verdict line or a held \"take another look\" hint) as a "
                   f"prediction: recall {fws.fmt(al['recall_any_line_shown'])}; precision {fws.fmt(al['precision_any_line_shown'])}. A hint is not a verdict "
                   "and carries no proof, so it is not in the dictionary figures above.", ""]
            ka = ex["key_audit"]
            md += [f"V1 key audit (typed): {ka['rows_with_no_key']} of {len(typed)} submissions had no key (extraction abstained, so V1 checks lines "
                   f"without a key); distinct questions resolved to a key: {ka['questions_resolved']}, by extractor and correctness against the "
                   f"corpus key {ka['questions']}; rows {ka['rows']}; false alarms that came from a wrong key {ka['false_alarms_on_wrong_key']}; "
                   f"wrong verdicts that came from a wrong key {ka['wrong_verdicts_on_wrong_key']}.", ""]
    md += ["## 4. Typed with OCR-like noise (1,712 submissions; V1 with a model was not run on these)", ""]
    for key, (title, items) in data.items():
        noisy = by_input(items, "typed_ocr_noise")
        if not noisy:
            continue
        v = fws.two_views(noisy)
        rep["systems"][key]["typed_ocr_noise"] = v
        md += [f"### {title}", ""] + md_views(v) + [""]

    md += ["## 5. Four-level error taxonomy on every wrong submission", "",
           "Level 1 input problem (from the corpus row; handwriting does not occur here): transcription noise, incomplete working, "
           "prose or meaning line (fails the frozen readability test), key unverified, or readable typed working. One category per "
           "row, in that priority. Level 2 mathematical error: the construction label (arithmetic, sign, transposition, "
           "distribution, conceptual, wrong formula, logical reasoning, plus the corpus's own *misread a question number*). Level 3 "
           "checker outcome: correct line identified, **wrong line identified** (its own outcome), no line identified, abstained, "
           "incorrect verdict. Level 4 misconception: correct, incorrect, none identified. The family is the corpus *skill*. "
           "*Correct line identified* is shown in every table so each denominator is visible; the failed cases are everything else.", ""]
    for key, (title, items) in data.items():
        wrong = [i for i in items if fws.is_wrong(i)]
        if not wrong:
            continue
        for inp in ("typed", "typed_ocr_noise"):
            sel = [i for i in wrong if i["corpus"]["input_type"] == inp]
            if not sel:
                continue
            t = fws.taxonomy(sel)
            rep["systems"][key].setdefault("taxonomy", {})[inp] = {k: v for k, v in t.items() if k != "rows"}
            md += [f"### {title}: {inp}", "", f"Wrong working: {t['wrong']}. Level 3 totals: "
                   + ", ".join(f"{c} {t['l3'].get(c, 0)}" for c in fws.L3_ORDER) + ".", ""]
            md += ["**By exam**", ""] + tax_table(t["by_exam"], "Exam") + [""]
            if inp == "typed":
                md += ["**By level 1 (input problem)**", ""] + tax_table(t["by_l1"], "Input problem") + [""]
                md += ["**By level 2 (mathematical error)**", ""] + tax_table(t["by_l2"], "Error") + [""]
                md += ["**Level 1 by level 2, failed cases only**", ""] + cross(t["l1_by_l2_failed"], "Input problem",
                                                                                sorted({k for d in t["l1_by_l2_failed"].values() for k in d})) + [""]
                md += ["**Level 3 by level 4 (misconception), failed cases only**", ""] + cross(t["l3_by_l4_failed"], "Checker outcome",
                                                                                                  ["correct", "incorrect", "none identified"]) + [""]
                md += ["**By family (the corpus skill, within its exam)**", ""] + tax_table(t["by_family"], "Family") + [""]
            else:
                md += ["**By level 1 (input problem)**", ""] + tax_table(t["by_l1"], "Input problem") + [""]
    sysd = rep["systems"]
    f = fws.fmt
    summary = ["## Summary", "",
               "Typed working, 4,938 submissions (3,166 wrong, 1,772 right), end to end (view a) and the supported subset "
               f"(view b, {f(rep['supported_share']['typed'])} of all wrong working):", ""]
    for key in ("v1_code", "v1_model", "v2"):
        if key in sysd:
            t = sysd[key]["typed"]
            summary.append(f"- **{sysd[key]['title']}**: first-line recall {f(t['all']['first_line_recall'])} (a), {f(t['supported']['first_line_recall'])} (b); "
                           f"precision {f(t['all']['first_line_precision'])} (a); abstention {f(t['all']['abstention_rate'])}; wrong verdicts "
                           f"{f(t['all']['wrong_verdicts'])}; false alarms {f(t['all']['false_alarms'])}.")
    g = sysd["v2"]["typed"]
    summary += ["", "Proposed release gates (docs/70; product thresholds, not industry standards), checked against Checker V2 .15 on typed working: "
                f"precision at least 98% (a: {g['all']['first_line_precision']['value']:.1%}, b: {g['supported']['first_line_precision']['value']:.1%}); "
                f"recall on supported and readable wrong working at least 80% (b: {g['supported']['first_line_recall']['value']:.1%}); recall per exam at "
                "least 75% (see the per-exam table); incorrect accusations none observed "
                f"({g['all']['wrong_verdicts']['k']} wrong verdicts and {g['all']['false_alarms']['k']} false alarms, upper bounds "
                f"{g['all']['wrong_verdicts']['upper95']:.2%} and {g['all']['false_alarms']['upper95']:.2%}). The recall gate is not met. The live V1 path "
                "has false alarms and wrong verdicts on this corpus (tables and key audit below), so the gates are not met by either path. Figures "
                "are from synthetic, model-written working: a regression measure, not real-world reliability.", ""]
    md[4:4] = summary
    return "\n".join(md) + "\n", rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed markdown is stale")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    md, rep = build()
    if a.check:
        return 0 if OUT_MD.exists() and OUT_MD.read_text(encoding="utf-8") == md else 1
    if not a.no_write:
        OUT_MD.write_text(md, encoding="utf-8")
        OUT_JSON.write_text(json.dumps({k: v for k, v in rep.items()}, indent=1, default=str), encoding="utf-8")
    print(md[:6000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
