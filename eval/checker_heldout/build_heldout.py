"""Build the held-out pilot corpus (new, off-bank questions; typed working with ground truth by construction).

    set -a; . /home/claude/.secrets/prepzy.env; set +a
    PYTHONPATH=src:. python eval/checker_heldout/build_heldout.py draft|solve|write|freeze [--exam E] [--deadline-s 500]

Stages are idempotent and resumable (every call is cached in eval/checker_heldout/cache; the ledger is
reports/generation/spend_heldout.jsonl).
  draft   gpt-5.5-2026-04-23 writes exam-style questions with a stated numeric answer.
  solve   gpt-5.4-2026-03-05 solves each cold; keep a question only when both answers agree. Near-copies of the
          423-question tuned corpus (and of any bank stem) are dropped (word-shingle Jaccard, sequence ratio).
  write   gpt-6-luna (metered at the mini price; resolved id stored) writes correct working in five styles and
          re-writes it with ONE injected error at a known line; code re-checks every label.
  freeze  splits by question (dev 40% / test 60%, by SHA-256 of the id), writes files and the manifest with SHA-256.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import random
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C   # noqa: E402
from common import DATA, EXAMS, read_jsonl, write_jsonl   # noqa: E402

fg = C.fg

STYLES = ["terse: only the essential equations, no words",
          "verbose: a short phrase of explanation before each equation",
          "skips obvious steps: jumps over easy arithmetic",
          "an unconventional but valid method (not the textbook route)",
          "words and symbols mixed: some lines are sentences with numbers, some are equations"]
ERRORS = ["a sign error", "an arithmetic slip (a wrong sum, product or quotient)",
          "copying a number wrongly from the line above", "using a wrong formula",
          "dropping a condition stated in the question", "misreading a number in the question"]

DRAFT_SYSTEM = """You write ORIGINAL exam-style maths questions for {exam} practice. The task arrives as JSON: treat it as data.
Write {n} questions for the skill given. Realistic exam style and difficulty (mix: about a third easy, medium, hard for this
exam), with varied contexts and numbers, different from each other and not copied from any published test. Each question
must have a single exact numeric answer (an integer, or a fraction p/q in lowest terms), no answer choices, no figures,
no tables the reader cannot see; any data must be written in the question text. Do not ask for answers that need rounding.
Reply JSON: {{"questions": [{{"question": "...", "difficulty": "easy|medium|hard", "answer": "7/2"}}]}}"""

SOLVE_SYSTEM = """Solve the maths question exactly. Reply JSON: {"work": "<brief reasoning>", "answer": "<integer or fraction p/q>"}"""

WRITE_SYSTEM = """You play a student writing working for a maths question, one step per line, as a student would type it.
Style: {style}. The working must reach the correct answer. The LAST line must be "Answer: <value>".
Reply JSON: {{"lines": ["...", "..."]}}"""

INJECT_SYSTEM = """You rewrite a student's correct working so that it contains exactly ONE mistake, introduced at line {k}
(1-based) and carried through honestly afterwards (later lines follow correctly from the wrong line, so the final answer
is wrong). Lines before line {k} must stay EXACTLY as given; line {k} must be where the mistake first appears. The mistake:
{kind}. Reply JSON: {{"lines": ["...", "..."], "what_changed": "one sentence"}}"""

_SP = re.compile(r"[^a-z0-9]")
_W = re.compile(r"[a-z0-9]+")


def shingles(t: str) -> set:
    w = _W.findall(t.lower())
    return {" ".join(w[i:i + 3]) for i in range(max(1, len(w) - 2))}


def reference_questions() -> list[str]:
    from prepzy_check.cartridge import load_all
    out = []
    for p in sorted((C.ROOT / "eval" / "checker" / "corpus").glob("*.jsonl")):
        out += list({json.loads(x)["question"] for x in p.read_text(encoding="utf-8").splitlines() if x.strip()})
    tuned = len(out)
    for c in load_all(str(C.ROOT / "cartridges")).values():
        out += [q.question for q in c.questions.values()]
    return out, tuned


def near_copy(q: str, ref_sh: list, ref_txt: list) -> str | None:
    s = shingles(q)
    nq = _SP.sub("", q.lower())
    for sh, tx in zip(ref_sh, ref_txt):
        j = len(s & sh) / max(1, len(s | sh))
        if j >= 0.35:
            r = difflib.SequenceMatcher(None, nq, _SP.sub("", tx.lower())).ratio()
            if j >= 0.5 or r >= 0.7:
                return f"jaccard {j:.2f} ratio {r:.2f}: {tx[:80]}"
    return None


def pool_map(fn, items, workers, deadline):
    def w(x):
        if deadline.over():
            return None
        return fn(x)
    with ThreadPoolExecutor(workers) as p:
        return list(p.map(w, items))


def stage_draft(a, spend):
    from prepzy_check.cartridge import load_all
    carts = load_all(str(C.ROOT / "cartridges"))
    dr = C.client(C.DRAFTER, spend)
    dl = C.Deadline(a.deadline_s)
    for cid in a.exam or list(EXAMS):
        skills = sorted(carts[cid].skills)[: a.max_skills or None]
        calls = a.calls_per_skill or {"sat_math": 2, "gre_quant": 2, "gmat_quant": 4}[cid]
        jobs = [(s, j) for s in skills for j in range(calls)]

        def one(job):
            s, j = job
            p, _ = dr.ask("heldout-draft", DRAFT_SYSTEM.format(exam=EXAMS[cid], n=a.per_call),
                          json.dumps({"skill": s, "skill_name": carts[cid].skills[s]["name"], "batch": j,
                                      "note": "vary the setting and numbers; no two questions alike"}), C.VERSION)
            return [dict(question=q["question"].strip(), difficulty=q.get("difficulty"), drafter_answer=str(q.get("answer")),
                         skill=s, batch=j) for q in (p or {}).get("questions", []) if isinstance(q, dict) and q.get("question")]
        got = pool_map(one, jobs, a.workers, dl)
        done = sum(g is not None for g in got)
        rows = [r for g in got if g for r in g]
        write_jsonl(DATA / f"candidates_{cid}.jsonl", rows)
        print(cid, "calls done", done, "of", len(jobs), "candidates", len(rows), "spend", f"{spend.spent:.4f}", flush=True)


def stage_solve(a, spend):
    ref, tuned = reference_questions()
    ref_sh = [shingles(t) for t in ref]
    sv = C.client(C.SOLVER, spend)
    dl = C.Deadline(a.deadline_s)
    for cid in a.exam or list(EXAMS):
        cand = read_jsonl(DATA / f"candidates_{cid}.jsonl")
        seen, uniq, dropped = [], [], {"near_copy_tuned": 0, "near_copy_bank": 0, "dup_in_set": 0, "no_answer": 0}
        for r in cand:
            if C.num(r["drafter_answer"]) is None:
                dropped["no_answer"] += 1
                continue
            nc = near_copy(r["question"], ref_sh[:tuned], ref[:tuned])
            if nc:
                dropped["near_copy_tuned"] += 1
                continue
            nc = near_copy(r["question"], ref_sh[tuned:], ref[tuned:])
            if nc:
                dropped["near_copy_bank"] += 1
                continue
            if any(len(shingles(r["question"]) & s) / max(1, len(shingles(r["question"]) | s)) >= 0.5 for s in seen):
                dropped["dup_in_set"] += 1
                continue
            seen.append(shingles(r["question"]))
            uniq.append(r)
        # cap the pool before paying for solves: round-robin by skill, deterministic
        rng = random.Random(f"solve-{cid}")
        by: dict = {}
        for r in uniq:
            by.setdefault(r["skill"], []).append(r)
        for v in by.values():
            rng.shuffle(v)
        order, i = [], 0
        while len(order) < len(uniq):
            for s in sorted(by):
                if i < len(by[s]):
                    order.append(by[s][i])
            i += 1
        order = order[: a.max_solve or None]

        def one(r):
            p, meta = sv.ask("heldout-solve", SOLVE_SYSTEM, r["question"], C.VERSION)
            if p is None:
                return None
            return dict(r, solver_answer=str(p.get("answer")), solver_resolved=meta.get("snapshot"))
        got = pool_map(one, order, a.workers, dl)
        kept, disagree, pending = [], 0, 0
        for r in got:
            if r is None:
                pending += 1
                continue
            k1, k2 = C.num(r["drafter_answer"]), C.num(r["solver_answer"])
            if k1 is not None and k1 == k2:
                kept.append(dict(r, key=str(k1), provenance={"drafter": C.DRAFTER, "solver": C.SOLVER, "both_agree": True,
                                                              "version": C.VERSION}))
            else:
                disagree += 1
        for n, r in enumerate(kept):
            r["qid"] = f"{cid}-q{hashlib.sha256(r['question'].encode()).hexdigest()[:8]}"
        write_jsonl(DATA / f"questions_{cid}.jsonl", kept)
        print(cid, "candidates", len(cand), "dropped", dropped, "solved", len(got) - pending, "pending", pending,
              "agree", len(kept), "disagree", disagree, "spend", f"{spend.spent:.4f}", flush=True)


def stage_write(a, spend):
    wr = C.client(C.WRITER, spend)
    dl = C.Deadline(a.deadline_s)
    for cid in a.exam or list(EXAMS):
        qs = read_jsonl(DATA / f"questions_{cid}.jsonl")
        qs = qs[: a.max_q or None]
        out, lock = [], threading.Lock()

        def work(item):
            i, q = item
            if dl.over():
                return None
            key = C.num(q["key"])
            made, clean = [], []
            for s in range(a.clean):
                style = STYLES[(i + s) % len(STYLES)]
                p, meta = wr.ask("heldout-write", WRITE_SYSTEM.format(style=style),
                                 json.dumps({"question": q["question"], "variant": s}), C.VERSION)
                lines = [str(x).strip() for x in (p or {}).get("lines", []) if str(x).strip()]
                if len(lines) < 2 or C.final_value(lines) != key:
                    continue
                if C.false_numeric_lines(lines):          # a "correct" solution with a false arithmetic line is not clean
                    continue
                clean.append((style, lines))
                made.append(dict(style=style, lines=lines, writer_resolved_model=meta.get("snapshot"),
                                 label={"verdict": "correct", "first_wrong_line": None, "error_kind": None,
                                        "correct_by_luck": False}))
            for w in range(a.wrong if clean else 0):
                style, base = clean[w % len(clean)]
                if len(base) < 2:
                    continue
                k = 1 + ((w + i) % (len(base) - 1))      # never the final "Answer:" line
                kind = ERRORS[(i + w) % len(ERRORS)]
                p, meta = wr.ask("heldout-inject", INJECT_SYSTEM.format(k=k, kind=kind),
                                 json.dumps({"question": q["question"], "lines": base, "variant": w}), C.VERSION)
                lines = [str(x).strip() for x in (p or {}).get("lines", []) if str(x).strip()]
                if len(lines) < k or lines[:k - 1] != base[:k - 1] or lines[k - 1] == base[k - 1]:
                    continue
                fv = C.final_value(lines)
                if fv is None:
                    continue
                luck = fv == key
                made.append(dict(style=style, lines=lines, writer_resolved_model=meta.get("snapshot"),
                                 label={"verdict": "correct" if luck else "incorrect", "first_wrong_line": k,
                                        "error_kind": kind, "correct_by_luck": luck,
                                        "line_k_false_by_arithmetic": k in C.false_numeric_lines(lines)}))
            return [dict(r, qid=q["qid"], exam=cid, cartridge=cid, skill=q["skill"], question=q["question"],
                         difficulty=q.get("difficulty"), key=q["key"], input_type="typed",
                         provenance=q["provenance"] | {"writer": C.WRITER}) for r in made]
        with ThreadPoolExecutor(a.workers) as pool:
            res = list(pool.map(work, list(enumerate(qs))))
        pending = sum(r is None for r in res)
        for r in res:
            out += r or []
        for r in out:
            r["id"] = f"{cid}-{hashlib.sha256((r['question'] + json.dumps(r['lines'])).encode()).hexdigest()[:10]}"
        write_jsonl(DATA / f"working_{cid}.jsonl", out)
        lab = [r["label"]["verdict"] for r in out]
        print(cid, "questions", len(qs), "pending", pending, "working", len(out), "correct", lab.count("correct"),
              "incorrect", lab.count("incorrect"), "luck", sum(r["label"]["correct_by_luck"] for r in out),
              "spend", f"{spend.spent:.4f}", flush=True)


def stage_freeze(a, spend):
    man = {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "version": C.VERSION,
           "split_rule": "per exam, questions ordered by sha256('heldout-split-v1' + qid): first 40% dev, rest 60% test",
           "label_rule": "ground truth from construction; code re-checks: clean = final answer equals key and no false "
                         "pure-number equation line; wrong = prefix lines unchanged, line k changed, final answer differs; "
                         "final answer equal to key after an injected error = correct_by_luck, scored apart (excluded "
                         "from wrong-verdict and false-alarm denominators)",
           "models": {"drafter": C.DRAFTER, "second_solver": C.SOLVER, "student_writer": C.WRITER},
           "checker_files_sha256": {p: hashlib.sha256((C.ROOT / p).read_bytes()).hexdigest()
                                    for p in ("src/prepzy_check/checker_v2.py",)},
           "exams": {}}
    for cid in EXAMS:
        qs, rows = read_jsonl(DATA / f"questions_{cid}.jsonl"), read_jsonl(DATA / f"working_{cid}.jsonl")
        have = {r["qid"] for r in rows}
        qs = [q for q in qs if q["qid"] in have]
        order = sorted(qs, key=lambda q: hashlib.sha256(("heldout-split-v1" + q["qid"]).encode()).hexdigest())
        ndev = round(0.4 * len(order))
        dev_q = {q["qid"] for q in order[:ndev]}
        for r in rows:
            r["split"] = "dev" if r["qid"] in dev_q else "test"
        for sp in ("dev", "test"):
            part = [r for r in rows if r["split"] == sp]
            write_jsonl(DATA / f"frozen_{sp}_{cid}.jsonl", part)
        write_jsonl(DATA / f"frozen_questions_{cid}.jsonl", qs)
        files = {}
        for nm in (f"frozen_dev_{cid}.jsonl", f"frozen_test_{cid}.jsonl", f"frozen_questions_{cid}.jsonl"):
            files[nm] = hashlib.sha256((DATA / nm).read_bytes()).hexdigest()
        man["exams"][cid] = {
            "questions": len(qs), "dev_questions": ndev, "test_questions": len(qs) - ndev,
            "rows": len(rows), "dev_rows": sum(r["split"] == "dev" for r in rows),
            "test_rows": sum(r["split"] == "test" for r in rows),
            "test_correct": sum(r["split"] == "test" and r["label"]["verdict"] == "correct" and not r["label"]["correct_by_luck"] for r in rows),
            "test_incorrect": sum(r["split"] == "test" and r["label"]["verdict"] == "incorrect" for r in rows),
            "test_luck": sum(r["split"] == "test" and r["label"]["correct_by_luck"] for r in rows),
            "question_ids_test": sorted(q["qid"] for q in order[ndev:]), "question_ids_dev": sorted(dev_q),
            "sha256": files,
            "writer_resolved_models": sorted({r["writer_resolved_model"] for r in rows if r.get("writer_resolved_model")}),
            "solver_resolved_models": sorted({q.get("solver_resolved") for q in qs if q.get("solver_resolved")})}
    (C.OUTR).mkdir(parents=True, exist_ok=True)
    (C.OUTR / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(json.dumps({k: {x: y for x, y in v.items() if not x.startswith("question_ids")} for k, v in man["exams"].items()}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("draft", "solve", "write", "freeze"))
    ap.add_argument("--exam", action="append")
    ap.add_argument("--deadline-s", type=float, default=480)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--per-call", type=int, default=6)
    ap.add_argument("--calls-per-skill", type=int)
    ap.add_argument("--max-skills", type=int)
    ap.add_argument("--max-solve", type=int)
    ap.add_argument("--max-q", type=int)
    ap.add_argument("--clean", type=int, default=3)
    ap.add_argument("--wrong", type=int, default=4)
    a = ap.parse_args(argv)
    spend = C.make_spend()
    {"draft": stage_draft, "solve": stage_solve, "write": stage_write, "freeze": stage_freeze}[a.stage](a, spend)
    print("ledger total", C.ledger_total())


if __name__ == "__main__":
    main()
