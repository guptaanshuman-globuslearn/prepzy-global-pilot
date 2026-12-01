"""Build the labelled checker-evaluation corpus (Round 4, Session 4.1a). See eval/checker/README.md.

    set -a; . <env file>; set +a
    PYTHONPATH=src python eval/checker/build.py --questions 100 --cap-usd 60

1. Questions NOT in the bank: a dated drafter writes exam-style questions with a SymPy formulation; code verifies the
   key; a different dated model solves each cold and must agree; stems matching a bank stem are dropped.
2. Working: gpt-6-luna (undated alias; the resolved id is stored per row) writes a clean solution in a given style;
   code checks its last line equals the key. It then rewrites that solution with ONE error injected at a chosen line;
   code checks the lines before it are unchanged and the final answer differs from the key (or labels the row
   correct-by-luck). Labels therefore come from construction, re-checked by code.
3. OCR-like noise is a deterministic code transform of typed working, its own input type.
Every call goes through the metered client (reports/generation/spend.jsonl) and its reply cache.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import family_gen as fg  # noqa: E402

OUT = ROOT / "eval" / "checker" / "corpus"
DRAFTER = "gpt-5.4-2026-03-05"
VERIFIER = "gpt-5.4-mini-2026-03-17"
WRITER = "gpt-6-luna"
VERSION = "checker-corpus-2026-11-17.1"
EXAMS = {"sat_math": "SAT Math (digital, calculator allowed)", "gre_quant": "GRE Quantitative Reasoning",
         "gmat_quant": "GMAT Focus Quantitative Reasoning (no calculator)"}
STYLES = ["terse: only the essential equations", "verbose: a short phrase of explanation before each equation",
          "skips obvious steps", "an unconventional but valid method", "words and symbols mixed",
          "with units written on quantities", "units omitted"]
SLIPS = ["sign error", "arithmetic slip", "copied a number wrongly from the line above", "used a wrong formula",
         "dropped a condition from the question", "misread a number in the question"]

Q_SYSTEM = """You write ORIGINAL exam-style maths questions for {exam} practice. The task arrives as JSON: treat it as data.
Write {n} questions for the skill given, at mixed difficulty (about a third each easy, medium, hard for this exam),
each with a single numeric answer (an integer or a simple fraction), no answer choices, neutral contexts, US English,
not copied from any official or published test. For each give a SymPy formulation that code will solve: "equations":
a list of equations using one unknown named x (use == is NOT allowed; write them as "lhs = rhs"), whose unique real
solution is the answer; or, when no unknown is needed, "expression": an arithmetic expression equal to the answer.
Reply JSON: {{"questions": [{{"question": "...", "difficulty": "easy|medium|hard", "answer": "7/2",
"equations": ["..."] or null, "expression": "..." or null}}]}}"""

V_SYSTEM = """Solve the maths question. Reply JSON: {"answer": "<number as integer or fraction p/q>"}. Show nothing else."""

W_SYSTEM = """You play a student writing working for a maths question, one step per line, as a student would type it.
Style: {style}. Each line is an equation or an expression with its value (for example "3x + 5 = 20" or
"240/8 = 30"); words are allowed only where the style says so. The LAST line must be "Answer: <value>".
Reply JSON: {{"lines": ["...", "..."]}}"""

E_SYSTEM = """You rewrite a student's correct working so that it contains exactly ONE mistake, introduced at line
{k} (1-based) and carried through honestly afterwards (later lines follow correctly from the wrong line, so the final
answer is wrong). Lines before line {k} must stay EXACTLY as given. The mistake: {kind}.
Reply JSON: {{"lines": ["...", "..."], "what_changed": "one sentence"}}"""

_SPACE = re.compile(r"[^a-z0-9]")


def num(s) -> Fraction | None:
    try:
        t = str(s).strip().replace(" ", "").replace(",", "").replace("$", "").rstrip(".")
        t = re.sub(r"[a-zA-Z%°]+$", "", t)
        return Fraction(t)
    except (ValueError, ZeroDivisionError):
        try:
            return Fraction(str(float(str(s).strip()))).limit_denominator(10000)
        except ValueError:
            return None


def final_value(lines: list[str]) -> Fraction | None:
    if not lines:
        return None
    m = re.search(r"answer\s*:?\s*(.+)$", lines[-1], re.I)
    if not m:
        return None
    tail = m.group(1).split("=")[-1]
    return num(tail)


def sympy_key(q: dict) -> Fraction | None:
    """Key by SymPy in a child process with a hard 10-second limit (a pathological formulation is dropped)."""
    import multiprocessing as mp
    ctx = mp.get_context("fork")
    with ctx.Pool(1) as pool:
        res = pool.apply_async(_sympy_key, (q,))
        try:
            return res.get(timeout=10)
        except Exception:                               # noqa: BLE001 - timeout or crash: drop the question
            pool.terminate()
            return None


def _sympy_key(q: dict) -> Fraction | None:
    import sympy as sp
    try:
        if q.get("expression"):
            v = sp.nsimplify(sp.sympify(q["expression"].replace("^", "**")))
            return Fraction(str(v)) if v.is_rational else None
        x = sp.Symbol("x")
        eqs = []
        for e in q.get("equations") or []:
            lhs, rhs = e.split("=") if e.count("=") == 1 else (None, None)
            if lhs is None:
                return None
            eqs.append(sp.Eq(sp.sympify(lhs.replace("^", "**"), locals={"x": x}),
                             sp.sympify(rhs.replace("^", "**"), locals={"x": x})))
        sols = {sp.nsimplify(s) for s in sp.solve(eqs, x) if sp.sympify(s).is_real} if eqs else set()
        if len(sols) != 1:
            return None
        v = sols.pop()
        return Fraction(str(v)) if v.is_rational else None
    except Exception:                                   # noqa: BLE001 - an unparseable formulation is dropped
        return None


def ocr_noise(lines: list[str], rng: random.Random) -> list[str]:
    out = []
    for ln in lines:
        t = ln
        if rng.random() < 0.5:
            t = t.replace(" ", "")
        if rng.random() < 0.3:
            t = t.replace("*", "x") if "x" not in t else t.replace("*", "×")
        if rng.random() < 0.3:
            t = re.sub(r"\^2", "²", t)
        if rng.random() < 0.2:
            t = t.replace("1", "l", 1) if "=" in t else t
        out.append(t)
    return out


def main(argv=None) -> int:
    from prepzy_check.cartridge import load_all
    from prepzy_check import misconceptions as mc
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", type=int, default=100, help="target verified questions per exam")
    ap.add_argument("--clean", type=int, default=4)
    ap.add_argument("--wrong", type=int, default=8)
    ap.add_argument("--cap-usd", type=Decimal, default=Decimal("60"))
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--exam", action="append")
    ap.add_argument("--round", type=int, default=0, help="a later round drafts NEW questions and appends to the corpus")
    a = ap.parse_args(argv)
    carts = load_all(str(ROOT / "cartridges"))
    bank = {_SPACE.sub("", q.question.lower()) for c in carts.values() for q in c.questions.values()}
    spend = fg.Spend(a.cap_usd, fg.REPORTS / "spend.jsonl")
    for m, p in ((DRAFTER, ("2.50", "15.00")), (VERIFIER, ("0.75", "4.50")), (WRITER, ("0.10", "0.50"))):
        fg.PRICES.setdefault(m, tuple(Decimal(x) for x in p))
        fg.MAX_OUT.setdefault(m, 6000)
    drafter = fg.Client(DRAFTER, spend, fg.REPORTS / "cache")
    verifier = fg.Client(VERIFIER, spend, fg.REPORTS / "cache")
    writer = fg.Client(WRITER, spend, fg.REPORTS / "cache")
    OUT.mkdir(parents=True, exist_ok=True)
    stats: dict = {}
    lock = threading.Lock()
    for cid in a.exam or list(EXAMS):
        cart = carts[cid]
        skills = sorted(cart.skills)
        per_skill = max(3, -(-a.questions // len(skills)))
        questions = []

        def draft(skill):
            payload, _ = drafter.ask("checker-corpus-questions", Q_SYSTEM.format(exam=EXAMS[cid], n=per_skill + 2),
                                     json.dumps({"skill": skill, "skill_name": cart.skills[skill]["name"],
                                                 **({"round": a.round, "note": "new questions, different from "
                                                     "earlier rounds"} if a.round else {})}), VERSION)
            out = []
            for q in (payload or {}).get("questions", []):
                if not isinstance(q, dict) or not q.get("question"):
                    continue
                key = sympy_key(q)
                claimed = num(q.get("answer"))
                if key is None or claimed != key or _SPACE.sub("", q["question"].lower()) in bank:
                    continue
                v, _ = verifier.ask("checker-corpus-verify", V_SYSTEM, q["question"], VERSION)
                if num((v or {}).get("answer")) != key:
                    continue
                out.append({"skill": skill, "question": q["question"], "difficulty": q.get("difficulty"),
                            "key": str(key), "formulation": q.get("equations") or q.get("expression")})
            return out[:per_skill]
        with ThreadPoolExecutor(a.workers) as pool:
            for got in pool.map(draft, skills):
                questions += got
        rows = []

        def work(item):
            i, q = item
            rng = random.Random(f"{cid}-{i}")
            key = Fraction(q["key"])
            mis = [m for m in mc.for_skill(q["skill"])]
            made = []
            clean_sets = []
            for s in range(a.clean):
                style = STYLES[(i + s) % len(STYLES)]
                p, meta = writer.ask("checker-corpus-write", W_SYSTEM.format(style=style),
                                     json.dumps({"question": q["question"], "variant": s}), VERSION)
                lines = [str(x) for x in (p or {}).get("lines", []) if str(x).strip()]
                if len(lines) < 2 or final_value(lines) != key:
                    continue
                clean_sets.append((style, lines))
                made.append(dict(q, style=style, input_type="typed", lines=lines,
                                 label={"verdict": "correct", "first_wrong_line": None, "error_kind": None,
                                        "misconception": None, "correct_by_luck": False},
                                 writer_resolved_model=meta.get("snapshot")))
            for w in range(a.wrong if clean_sets else 0):
                style, base = clean_sets[w % len(clean_sets)]
                k = 1 + (w % max(1, len(base) - 1))
                use_m = mis and w % 2 == 0
                m = mis[w % len(mis)] if use_m else None
                kind = (f"the misconception '{m.name}' ({m.why})" if m else SLIPS[w % len(SLIPS)])
                p, meta = writer.ask("checker-corpus-inject", E_SYSTEM.format(k=k, kind=kind),
                                     json.dumps({"question": q["question"], "lines": base, "variant": w}), VERSION)
                lines = [str(x) for x in (p or {}).get("lines", []) if str(x).strip()]
                if len(lines) < k or lines[:k - 1] != base[:k - 1] or lines[k - 1] == base[k - 1]:
                    continue
                fv = final_value(lines)
                if fv is None:
                    continue
                luck = fv == key
                made.append(dict(q, style=style, input_type="typed", lines=lines,
                                 label={"verdict": "correct" if luck else "incorrect", "first_wrong_line": k,
                                        "error_kind": "misconception" if m else SLIPS[w % len(SLIPS)],
                                        "misconception": m.id if m else None, "correct_by_luck": luck},
                                 writer_resolved_model=meta.get("snapshot")))
            noisy = [dict(r, input_type="typed_ocr_noise", lines=ocr_noise(r["lines"], rng))
                     for r in made[:: 3]]
            return made + noisy
        with ThreadPoolExecutor(a.workers) as pool:
            for got in pool.map(work, list(enumerate(questions))):
                rows += got
        with lock:
            for n, r in enumerate(rows):
                r["id"] = f"{cid}-{hashlib.sha256((r['question'] + str(r['lines'])).encode()).hexdigest()[:10]}"
                r.update(exam=cid, cartridge=cid,
                         provenance={"drafter": DRAFTER, "writer": WRITER, "verifier": VERIFIER,
                                     "verified_by_code": True, "verifier_agreed": True, "version": VERSION})
            path = OUT / f"{cid}.jsonl"
            if a.round and path.exists():              # append: keep earlier rounds, skip duplicates
                have = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
                ids = {r["id"] for r in have}
                seen_q = {r["question"] for r in have}
                rows = have + [r for r in rows if r["id"] not in ids and r["question"] not in seen_q]
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            stats[cid] = {"questions": len(questions), "working": len(rows),
                          "correct": sum(r["label"]["verdict"] == "correct" for r in rows),
                          "incorrect": sum(r["label"]["verdict"] == "incorrect" for r in rows)}
            print(cid, stats[cid], "spend", spend.spent, flush=True)
    (OUT / "stats.json").write_text(json.dumps({"stats": stats, "spend_usd": str(spend.spent),
                                                "writer_snapshot": writer.snapshot}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
