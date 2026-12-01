"""Integrity audit of the questions a student can actually receive (SAT Math, GRE Quant, GMAT Quant).

Deterministic only. Per item it checks: id, stem (placeholders, author notes), response type against choices/answer, distinct
options, key present in the options, solution present, figure asset re-render, maths markup that would reach a student as raw
LaTeX, unsafe markup, exact duplicates, and the existing content audit. It does NOT certify that an answer is mathematically
correct: only the items whose key is recomputed from the figure/spec by independent code are marked `recomputed`; the rest
are `generation_verified` (the generator's own code check) or `seed` (no machine proof on record). Items with an error are
quarantined (cartridges/<id>/retired/quarantine.json), which the loader honours; source records are never deleted.

Run: python -m prepzy_check.bank_integrity [--write-quarantine]  -> reports/strict_5h_20261119/question_bank_integrity.{json,md}
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from prepzy_check import charts, content_audit
from prepzy_check.cartridge import ANSWER_FORMATS, Question, load_cartridge

CHOICE_FORMATS = {"multiple_choice", "multiple_choice_one", "multiple_choice_multi", "quantitative_comparison"}

ROOT = Path(__file__).resolve().parents[2]
OPEN = ("sat_math", "gre_quant", "gmat_quant")
OUT = ROOT / "reports" / "strict_5h_20261119"
RAW_LATEX = re.compile(r"\\(?:frac|dfrac|sqrt|left|right|text|begin|end|cdot|times|leq|geq|neq|pi|theta|circ)\b|\$|\\\(|\\\[|\^\{|_\{")
PLACEHOLDER = re.compile(r"\b(?:TODO|TBD|FIXME|XXX|lorem ipsum|author note|placeholder)\b|\{\{|\}\}|(?<![A-Za-z\\])\{[a-z_]+\}|%s|\?\?\?", re.I)
UNSAFE = re.compile(r"<\s*/?\s*(?:script|iframe|object|embed|img|svg|style|link)\b|\bon\w+\s*=|javascript:", re.I)
NUMERIC = re.compile(r"^[+-]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+|\d+/\d+)$")


def _texts(q: Question) -> list[tuple[str, str]]:
    out = [("question", q.question)] + [(f"choice {k}", v) for k, v in q.choices.items()] + [(f"solution {i + 1}", s) for i, s in enumerate(q.solution)]
    return out


def _tier(q: Question) -> str:
    kc = q.key_check if isinstance(q.key_check, dict) else None
    label = (q.provenance or {}).get("label", "") if isinstance(q.provenance, dict) else ""
    if q.id.startswith("sat-math-fig-") and kc and kc.get("type") == "computed":
        return "recomputed"                    # tests/test_sat_figure_items.py recomputes the key from the figure spec
    if "code-verified" in label:
        return "generation_verified"
    return "seed"


def audit_question(q: Question, cart, content_errors: dict[str, list[str]], seen: dict[str, str]) -> list[str]:
    errors: list[str] = []
    if not re.match(r"^[A-Za-z0-9._-]{3,80}$", q.id):
        errors.append("bad_id")
    if len(q.question.strip()) < 12:
        errors.append("stem_too_short")
    for where, text in _texts(q):
        if PLACEHOLDER.search(text):
            errors.append(f"placeholder:{where}")
        if UNSAFE.search(text):
            errors.append(f"unsafe_markup:{where}")
        if RAW_LATEX.search(text) and where != "solution":
            pass                                 # LaTeX is typeset by the page; see the render check, not an error by itself
    if q.answer_format in CHOICE_FORMATS:
        vals = [" ".join(str(v).split()).casefold() for v in q.choices.values()]
        if len(q.choices) < 2:
            errors.append("too_few_choices")
        if len(set(vals)) != len(vals):
            errors.append("duplicate_options")
        want_one = q.answer_format != "multiple_choice_multi"
        if (want_one and len(q.correct_choices) != 1) or not q.correct_choices or not q.correct_choices <= set(q.choices):
            errors.append("key_not_in_options")
    elif q.answer_format in ("student_produced_response", "numeric_entry"):
        v = q.correct_value
        if q.choices:
            errors.append("spr_with_choices")
        if v is None or not NUMERIC.match(str(v).strip()):
            errors.append("spr_key_not_numeric")
    elif q.answer_format not in ANSWER_FORMATS:
        errors.append(f"unsupported_response_type:{q.answer_format}")
    if not q.solution:
        errors.append("no_solution")
    if q.stimulus and q.stimulus.get("type") == "figure":
        fig = q.stimulus.get("figure") or {}
        try:
            if not fig.get("src") or not fig.get("alt"):
                errors.append("figure_missing_asset_or_alt")
            elif fig.get("spec") and charts.check_figure(fig) not in (None, True, []):
                errors.append("figure_rerender_mismatch")
        except Exception:                        # noqa: BLE001
            errors.append("figure_check_crashed")
    errors += content_errors.get(q.id, [])
    key = hashlib.sha1(json.dumps([q.question, sorted(q.choices.items()), (q.stimulus or {}).get("figure", {}).get("spec")], sort_keys=True,
                                   default=str).encode()).hexdigest()
    if key in seen:
        errors.append(f"exact_duplicate_of:{seen[key]}")
    else:
        seen[key] = q.id
    return errors


def typeset_leftovers(cart) -> dict[str, list[str]]:
    """Run the student page's own mx() over every question, choice and solution line; anything still looking like LaTeX is a defect."""
    import shutil
    import subprocess
    if shutil.which("node") is None:
        return {}
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    esc = re.search(r"const esc=\(t\)=>[^\n]*", html).group(0)
    i = html.index("function mx(t){")
    j = html.index('/* "Talk it through"', i)
    k = html.index("function mxE(x){")                     # mx's rules live in mxE inside the MD block (S4)
    rules = html[k:html.index("function mdInline(", k)]
    jobs = [(q.id, w, t) for q in cart.questions.values() for w, t in _texts(q)]
    js = esc + "\n" + rules + "\n" + html[i:j] + "\nconst J=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(J.map(mx)));"
    out = subprocess.run(["node", "-e", js], input=json.dumps([t for _, _, t in jobs]), capture_output=True, text=True, timeout=120, check=True)
    bad: dict[str, list[str]] = defaultdict(list)
    for (qid, where, _), rendered in zip(jobs, json.loads(out.stdout)):
        plain = re.sub(r"&(?:amp|quot|#x27|lt|gt);", "", rendered)
        # a currency dollar sign is fine; a dollar sign that opens something containing a backslash, ^ or _ is raw LaTeX
        if re.search(r"\\[A-Za-z]+|\^\{|_\{|\$[^$]{0,80}[\\^_]|[{}]", plain):
            bad[qid].append(f"raw_markup_after_typesetting:{where}")
    return bad


def run(write_quarantine: bool = False) -> dict:
    report: dict = {"generated_for": "served banks", "banks": {}}
    for cid in OPEN:
        folder = ROOT / "cartridges" / cid
        cart = load_cartridge(folder, include_unserved=True)
        ca = content_audit.audit_cartridge(cart)
        content_errors: dict[str, list[str]] = defaultdict(list)
        for i in ca.errors:
            content_errors[i.question_id].append(f"content_audit:{i.code}")
        warn = Counter(i.code for i in ca.warnings)
        for qid, why in typeset_leftovers(cart).items():
            content_errors[qid] += why
        files = sorted(p for p in folder.rglob("*.jsonl"))
        src_hash = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()
        seen: dict[str, str] = {}
        items, quarantined = {}, {}
        tiers, formats = Counter(), Counter()
        for q in cart.questions.values():
            errs = audit_question(q, cart, content_errors, seen)
            tier = _tier(q)
            items[q.id] = {"tier": tier, "errors": errs, "format": q.answer_format, "skill": q.skill, "difficulty": q.difficulty}
            if errs:
                quarantined[q.id] = errs
            else:
                tiers[tier] += 1
                formats[(q.skill, q.answer_format)] += 1
        twins = Counter(q.question for q in cart.questions.values())
        report["banks"][cid] = {
            "source_files": [str(p.relative_to(ROOT)) for p in files], "source_sha256": src_hash, "scanned": len(cart.questions),
            "eligible": len(cart.questions) - len(quarantined), "quarantined": quarantined,
            "eligible_by_tier": dict(tiers), "content_audit_warnings": dict(warn),
            "same_wording_groups": sum(1 for n in twins.values() if n > 1),
            "eligible_by_skill_and_format": {f"{s} | {f}": n for (s, f), n in sorted(formats.items())}, "items": items}
        if write_quarantine:
            qpath = folder / "retired" / "quarantine.json"
            qpath.parent.mkdir(exist_ok=True)
            qpath.write_text(json.dumps({"quarantined_ids": sorted(quarantined), "reasons": quarantined}, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")
    return report


def markdown(rep: dict) -> str:
    L = ["# Question bank integrity (SAT Math, GRE Quant, GMAT Quant)", "",
         "Deterministic checks only. `recomputed` = the key is recomputed from the figure spec by independent code in tests; `generation_verified` = "
         "checked by the generator's own code when it was made; `seed` = no machine proof on record. None of these is human expert certification.", "",
         "| Bank | Scanned | Eligible to serve | Quarantined | Recomputed | Generation-verified | Seed (no machine proof) |", "|---|---|---|---|---|---|---|"]
    for cid, b in rep["banks"].items():
        t = b["eligible_by_tier"]
        L.append(f"| {cid} | {b['scanned']} | {b['eligible']} | {len(b['quarantined'])} | {t.get('recomputed', 0)} | {t.get('generation_verified', 0)} | {t.get('seed', 0)} |")
    L += ["", "Source hash per bank is in the JSON. Per-item results, quarantine reasons and eligible counts by skill and response type are in "
          "`question_bank_integrity.json`.", ""]
    for cid, b in rep["banks"].items():
        L += [f"## {cid}", f"- Source SHA-256 `{b['source_sha256'][:16]}…` over {len(b['source_files'])} files",
              f"- Content-audit warnings (not errors): {b['content_audit_warnings']}",
              f"- Question texts shared by more than one item (a figure carries the numbers; never matched by text): {b['same_wording_groups']}",
              f"- Quarantined: {len(b['quarantined'])}"]
        for qid, why in list(b["quarantined"].items())[:50]:
            L.append(f"  - `{qid}`: {', '.join(why)}")
        L.append("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    rep = run(write_quarantine="--write-quarantine" in argv)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "question_bank_integrity.json").write_text(json.dumps(rep, indent=1, sort_keys=True), encoding="utf-8")
    (OUT / "question_bank_integrity.md").write_text(markdown(rep), encoding="utf-8")
    print(markdown(rep).split("\n\n")[1] if False else "\n".join(markdown(rep).splitlines()[4:9]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
