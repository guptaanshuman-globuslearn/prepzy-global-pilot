#!/usr/bin/env python
"""Independent verdicts for the AQuA-RAT review queues (v0.14 content QA).

Each row of cartridges/gre_quant/review/aqua_rat.jsonl (and gmat_quant, which holds the same 500
questions) is solved by code in scripts/aqua_v014/b*.py from the QUESTION TEXT ONLY; the crowd
rationale is never read. The computed value is matched to the options; the keyed option is then
compared. Writes content/qa/aqua_verdicts_v014.jsonl.

    python scripts/aqua_verify_v014.py            # write verdicts
    python scripts/aqua_verify_v014.py --summary  # counts only
"""
from __future__ import annotations

import importlib
import json
import pkgutil
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from prepzy_check.review import option_value  # noqa: E402


def _norm(t: str) -> str:
    return " ".join(str(t).casefold().replace("$", "").replace(",", "").split()).rstrip(".")


def _num(v):
    try:
        return Fraction(v)
    except (TypeError, ValueError):
        try:
            return Fraction(str(float(v))).limit_denominator(10**9)
        except (TypeError, ValueError):
            return None


import re
_LOOSE = re.compile(r"^\s*(?:rs\.?|\$)?\s*(-?\d[\d,]*(?:\.\d+)?)\s*(?:\$|%|[A-Za-z][A-Za-z/ .]*)?\.?\s*$", re.I)


_NONE = re.compile(r"^\s*(?:[A-E]\s*\)\s*)?none(?:\s+of\s+(?:these|the above|the options))?\.?\s*$", re.I)


def _opt(text: str):
    ov = option_value(text)
    if ov is not None:
        return ov
    m = _LOOSE.match(re.sub(r"^\s*[A-E]\s*\)\s*", "", text))
    if not m:
        return None
    num = m.group(1).replace(",", "")
    return Fraction(num), (len(num.split(".")[1]) if "." in num else 0)


def match_option(value, choices: dict[str, str]):
    """Letter of the option equal to the computed value (numeric first, then text); None if no option matches."""
    hits = []
    nv = _num(value) if not isinstance(value, str) else None
    for letter, text in choices.items():
        if nv is not None:
            ov = _opt(text)
            if ov is not None:
                v, dp = ov
                if v == nv or (dp >= 1 and abs(v - nv) <= Fraction(1, 2 * 10 ** dp)):
                    hits.append(letter)
                    continue
        if isinstance(value, str) and _norm(value) == _norm(text):
            hits.append(letter)
    return hits


def show(value) -> str:
    nv = None if isinstance(value, str) else _num(value)
    if nv is None:
        return str(value)
    return str(nv.numerator) if nv.denominator == 1 else f"{float(nv):.6g}"


def nearest_option(value, choices: dict[str, str]):
    """Letter of the numerically closest option when it is within 5% and clearly closer than the next."""
    nv = _num(value)
    best = []
    for letter, text in choices.items():
        ov = _opt(text)
        if ov is not None and nv is not None:
            best.append((abs(ov[0] - nv), letter))
    best.sort()
    if not best or (nv != 0 and best[0][0] > abs(nv) * Fraction(5, 100)):
        return []
    if len(best) > 1 and best[1][0] == best[0][0]:
        return []
    return [best[0][1]]


def load_solvers():
    import aqua_v014
    from aqua_v014.core import R
    for m in sorted(pkgutil.iter_modules(aqua_v014.__path__), key=lambda m: m.name):
        if m.name.startswith("b"):
            importlib.import_module(f"aqua_v014.{m.name}").run()
    return R


def main(argv: list[str]) -> int:
    R = load_solvers()
    from aqua_v014.core import APPROX
    out = []
    for exam in ("gre_quant", "gmat_quant"):
        rows = []
        for sub, state in (("review", "in_review"), ("imported", "approved")):
            path = ROOT / "cartridges" / exam / sub / "aqua_rat.jsonl"
            if path.exists():
                rows += [(json.loads(x), state) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        # ids rise with the original queue order, so a row's rank among approved + queued rows is stable
        # even after the review CLI moves approved items out of the queue
        rows.sort(key=lambda t: t[0]["id"])
        for n, (item, state) in enumerate(rows):
            key = item["answer"]["choice"]
            row = n  # solvers are keyed by position in the review file (provenance.row skips filtered rows)
            val, working, conf = R.get(row, (None, "no independent solver written for this row", "unsure"))
            rec = {"id": item["id"], "exam": exam, "row": row, "queue_state": state, "keyed": key,
                   "keyed_text": item["choices"].get(key), "computed": None, "computed_option": None,
                   "matches_key": "unsure", "confidence": "low", "working": working}
            if val is not None:
                hits = match_option(val, item["choices"])
                if not hits and row in APPROX:
                    hits = nearest_option(val, item["choices"])
                rec["computed"] = show(val)
                rec["computed_option"] = hits[0] if len(hits) == 1 else (hits or None)
                rec["confidence"] = conf
                if len(hits) == 1:
                    rec["matches_key"] = hits[0] == key
                elif len(hits) == 0 and _NONE.match(str(item["choices"].get(key, ""))):
                    rec["matches_key"] = True  # the keyed option is "None of these" and no listed option equals the computed value
                    rec["computed_option"] = key
                    rec["note"] = "computed value matches no listed option; the key is the 'none of these' option"
                elif len(hits) == 0:
                    rec["matches_key"] = False  # computed value is not any option, so the key cannot be right
                    rec["note"] = "computed value matches no option"
                else:
                    rec["matches_key"] = "unsure"
                    rec["note"] = "computed value matches several options"
            elif conf == "unsure":
                rec["matches_key"] = "unsure"
            if rec["matches_key"] is True:
                rec["verdict_class"] = "key_correct"
            elif rec["matches_key"] is False:
                rec["verdict_class"] = ("key_wrong_other_option_is_correct" if rec["computed_option"]
                                        else "no_option_matches_computed_answer")
            else:
                rec["verdict_class"] = "unsure"
            out.append(rec)
    if "--summary" not in argv:
        dest = ROOT / "content" / "qa" / "aqua_verdicts_v014.jsonl"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in out), encoding="utf-8")
    from collections import Counter
    c = Counter((r["exam"], r["verdict_class"], r["confidence"], r["queue_state"]) for r in out)
    for k in sorted(c):
        print(k, c[k])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
