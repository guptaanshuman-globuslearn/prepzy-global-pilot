#!/usr/bin/env python3
"""Rewrite worked solutions and trap explanations in plain student language (closed-pilot plan, Phase 4).

SAMPLE MODE ONLY for now: draws N served questions per exam, asks a model to rewrite the verified solution and the
"why" of each wrong option, and then CODE checks the rewrite before it may be used:
  - every number in the new text must already appear in the question, choices, verified solution or trap notes
    (a rewrite may never introduce a value: that is how a wrong step would slip in);
  - the last solution step must name the same answer as the key;
  - every wrong option keeps an explanation.
Nothing is written to the bank. Output: reports/explanations_pilot/samples.{json,md}. Every call is logged with its
cost in reports/generation/spend_explanations_pilot.jsonl and the run stops at --cap-usd.

    OPENAI_API_KEY=... python scripts/explanations_rewrite.py --per-exam 10 --cap-usd 2
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

MODEL = "gpt-5.4-mini-2026-03-17"            # D20: cheapest dated model; prices from docs/OWNER_DECISIONS.md D28c
PRICE_IN, PRICE_OUT = 0.75 / 1e6, 4.50 / 1e6
EXAMS = ("sat_math", "gre_quant", "gmat_quant")
LEDGER = ROOT / "reports/generation/spend_explanations_pilot.jsonl"
OUT = ROOT / "reports/explanations_pilot"

SYSTEM = """You rewrite explanations for exam maths questions so a 16-to-25-year-old student understands them.
Rules:
- Keep the maths exactly: use only numbers that appear in the material you are given. Never compute a new number,
  never change a value, never add a step that uses a number not given.
- Plain, friendly, short sentences. Say WHY each step is done, not only what. No LaTeX; write maths as plain text
  such as x^2, 3/4, sqrt(5).
- solution: keep EVERY calculation step of the verified solution (you may merge two trivial ones), each with a short
  reason; never replace working with "solving gives". The last step states the answer exactly as the key gives
  it (e.g. "Answer: B").
- traps: for EACH wrong option letter given, one or two sentences in second person explaining the likely mistake
  that leads to that option and how to avoid it ("If you ... you get ...; instead ...").
Return JSON: {"solution": ["..."], "traps": {"B": "...", ...}}"""

_NUM = re.compile(r"(?<![A-Za-z_])-?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?")


def numbers(text: str) -> set[str]:
    """Normalised numbers in a text: 1,200 -> 1200; 0.50 -> 1/2; 3/6 -> 1/2; signs dropped (a sign is a word choice
    in prose: "minus 4", "-4" and "4 less" all appear in good explanations)."""
    out = set()
    for m in _NUM.findall(text or ""):
        raw = m.replace(",", "").replace(" ", "").lstrip("-")
        try:
            out.add(str(Fraction(raw)) if "/" in raw else str(Fraction(raw).limit_denominator(10 ** 6)))
        except (ValueError, ZeroDivisionError):
            continue
    return out


def material(q) -> dict:
    wrong = [t for t in q.traps if t.answer]
    stim = q.stimulus or {}
    fig = (stim.get("figure") or {}).get("alt") if isinstance(stim, dict) else None
    return {"question": q.question, "figure": fig, "choices": q.choices or {}, "answer": q.answer,
            "verified_solution": list(q.solution or []),
            "wrong_options": {t.answer: {"note": t.why, "corrected_step": t.corrected_step} for t in wrong}}


def allowed_numbers(m: dict) -> set[str]:
    return numbers(json.dumps(m, ensure_ascii=False)) | {"0", "1", "2"}      # small counting words are always fine


def check(m: dict, out: dict) -> list[str]:
    problems = []
    sol = out.get("solution") or []
    traps = out.get("traps") or {}
    if not isinstance(sol, list) or not sol:
        return ["no solution steps"]
    allowed = allowed_numbers(m)
    new = numbers(" ".join(sol) + " " + " ".join(str(v) for v in traps.values()))
    extra = sorted(new - allowed)
    if extra:
        problems.append("new numbers not in the material: " + ", ".join(extra))
    key = m["answer"].get("choice") or m["answer"].get("value") or m["answer"]
    if str(key) not in sol[-1]:
        problems.append(f"last step does not state the key ({key})")
    missing = sorted(set(m["wrong_options"]) - set(traps))
    if missing:
        problems.append("no explanation for wrong option(s) " + ", ".join(missing))
    return problems


def call(api_key: str, m: dict) -> tuple[dict, float]:
    import httpx
    body = {"model": MODEL, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": json.dumps(m, ensure_ascii=False)}]}
    r = httpx.post("https://api.openai.com/v1/chat/completions", json=body, timeout=120,
                   headers={"Authorization": f"Bearer {api_key}"})
    r.raise_for_status()
    data = r.json()
    u = data.get("usage") or {}
    cost = u.get("prompt_tokens", 0) * PRICE_IN + u.get("completion_tokens", 0) * PRICE_OUT
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "job": "explanations_pilot",
                            "model": data.get("model", MODEL), "in": u.get("prompt_tokens", 0),
                            "out": u.get("completion_tokens", 0), "usd": round(cost, 6)}) + "\n")
    return json.loads(data["choices"][0]["message"]["content"]), cost


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-exam", type=int, default=10)
    ap.add_argument("--cap-usd", type=float, default=2.0)
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--all", action="store_true", help="every served question (resumes: skips ids already done)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--publish", action="store_true",
                    help="write code-accepted rows of full.jsonl to cartridges/<exam>/review/explanations_plain.jsonl")
    a = ap.parse_args(argv)
    if a.publish:
        return publish()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        print("set OPENAI_API_KEY in the environment (never in a file)"); return 2
    from prepzy_check.cartridge import load_all
    carts = load_all(ROOT / "cartridges")
    rng = random.Random(a.seed)
    if a.all:
        return full_run(key, carts, a)
    spent, rows = 0.0, []
    for exam in EXAMS:
        pool = sorted((q for q in carts[exam].questions.values() if q.solution and q.choices), key=lambda q: q.id)
        for q in rng.sample(pool, min(a.per_exam, len(pool))):
            if spent >= a.cap_usd:
                print(f"stopped at the US${a.cap_usd} cap"); break
            m = material(q)
            try:
                out, cost = call(key, m)
            except Exception as exc:                                    # noqa: BLE001 - recorded, never invented
                rows.append({"exam": exam, "id": q.id, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}); continue
            spent += cost
            rows.append({"exam": exam, "id": q.id, "difficulty": q.difficulty, "material": m, "rewrite": out,
                         "problems": check(m, out), "usd": round(cost, 6)})
            print(f"{exam} {q.id}: {'OK' if not rows[-1]['problems'] else 'REJECTED ' + '; '.join(rows[-1]['problems'])}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "samples.json").write_text(json.dumps({"model": MODEL, "usd": round(spent, 4), "rows": rows}, indent=1,
                                                 ensure_ascii=False), encoding="utf-8")
    (OUT / "samples.md").write_text(report(rows, spent), encoding="utf-8")
    ok = sum(1 for r in rows if "problems" in r and not r["problems"])
    print(f"{ok}/{len(rows)} passed the code check; spent US${spent:.4f}")
    return 0


def publish() -> int:
    """Approved style (owner decision D37): every rewrite that passed the code check becomes the text students read
    (display only, prepzy_check.plain_explanations). Rejected or failed rows keep the verified original."""
    rows: dict[str, dict] = {}
    for line in (OUT / "full.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("problems") == [] and isinstance(r.get("rewrite"), dict):
            rows[r["id"]] = r                                      # the last accepted rewrite of an id wins
    by_exam: dict[str, list] = {}
    for r in rows.values():
        by_exam.setdefault(r["exam"], []).append({"id": r["id"], "solution": r["rewrite"]["solution"],
                                                  "traps": r["rewrite"].get("traps") or {}, "model": MODEL,
                                                  "approved": "owner D37 (30 Nov 2026), code-checked"})
    for exam, items in by_exam.items():
        path = ROOT / "cartridges" / exam / "review" / "explanations_plain.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in sorted(items, key=lambda x: x["id"])),
                        encoding="utf-8")
        print(f"{exam}: {len(items)} plain explanations published")
    return 0


def full_run(key: str, carts, a) -> int:
    """Every served question with a solution, in parallel, appended to full.jsonl as it goes (safe to re-run)."""
    from concurrent.futures import ThreadPoolExecutor
    import threading
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "full.jsonl"
    done = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["id"])
            except (ValueError, KeyError):
                pass
    todo = [(e, q) for e in EXAMS for q in sorted(carts[e].questions.values(), key=lambda q: q.id)
            if q.solution and q.id not in done]
    lock, state = threading.Lock(), {"usd": 0.0, "ok": 0, "bad": 0}

    def one(item):
        exam, q = item
        if state["usd"] >= a.cap_usd:
            return
        m = material(q)
        try:
            out, cost = call(key, m)
            row = {"exam": exam, "id": q.id, "rewrite": out, "problems": check(m, out), "usd": round(cost, 6)}
        except Exception as exc:                                        # noqa: BLE001 - recorded, never invented
            row, cost = {"exam": exam, "id": q.id, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}, 0.0
        with lock:
            state["usd"] += cost
            state["ok" if row.get("problems") == [] else "bad"] += 1
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n = state["ok"] + state["bad"]
            if n % 100 == 0:
                print(f"{n}/{len(todo)} done, {state['ok']} passed, US${state['usd']:.2f}", flush=True)

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(one, todo))
    print(f"finished: {state['ok']} passed, {state['bad']} rejected or failed, US${state['usd']:.2f}", flush=True)
    return 0


def report(rows: list[dict], spent: float) -> str:
    ok = [r for r in rows if "problems" in r and not r["problems"]]
    lines = ["# Explanation rewrite: samples (30 Nov 2026)", "",
             f"Model `{MODEL}`. {len(ok)} of {len(rows)} rewrites passed the code check; spent US${spent:.4f}.",
             "A rewrite that adds a number not in the question, choices or verified solution is rejected by code.",
             "Nothing here is in the bank yet: approving the style comes first.", ""]
    for r in rows:
        lines.append(f"## {r['exam']} · `{r['id']}` · {r.get('difficulty', '')}")
        if "error" in r:
            lines += [f"Call failed: {r['error']}", ""]; continue
        m, out = r["material"], r["rewrite"]
        lines += ["", f"**Question.** {m['question']}", ""]
        if m["choices"]:
            lines.append("Choices: " + " · ".join(f"{k}) {v}" for k, v in m["choices"].items()))
        lines += ["", "**Before (verified solution)**", ""] + [f"{i}. {s}" for i, s in enumerate(m["verified_solution"], 1)]
        lines += ["", "**After (rewrite)**", ""] + [f"{i}. {s}" for i, s in enumerate(out.get("solution") or [], 1)]
        lines += ["", "**Wrong options: before → after**", ""]
        for k, t in m["wrong_options"].items():
            lines.append(f"- **{k}**: {t['note']}  \n  → {(out.get('traps') or {}).get(k, '(missing)')}")
        lines += ["", "Code check: " + ("PASS" if not r["problems"] else "REJECTED: " + "; ".join(r["problems"])), ""]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
