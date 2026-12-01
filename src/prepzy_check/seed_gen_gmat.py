"""GMAT Quant: new exam-level families transformed from abstract SEED SPECS of freely viewable practice questions.

Owner decision, 17 Nov 2026: the level audit found most served GMAT Quant items below exam level (families rem, exp,
work and the imported aqua_rat items), so new items are built from the question TYPES of free public GMAT Problem
Solving practice questions. A seed is an abstract record (skill, ordered operations, concepts, trap types, difficulty,
the source's number set and hashed word shingles) in reports/seeds/gmat_quant_seeds.jsonl. The source stem text is
never stored in the repository and the drafter never sees it: it sees only the abstract spec and is told to
TRANSFORM (new numbers, new context, changed structure, same question type and similar difficulty).

    PYTHONPATH=src python -m prepzy_check.seed_gen_gmat --dry-run
    set -a; . ~/.secrets/prepzy.env; set +a
    PYTHONPATH=src python -m prepzy_check.seed_gen_gmat --limit 3 --cap-usd 25      # 3-seed dry run
    PYTHONPATH=src python -m prepzy_check.seed_gen_gmat --cap-usd 25                # full run

Pipeline (family_gen / bank_gen are imported, not modified): the drafter (gpt-6-luna, undated: the resolved
snapshot id from every reply is pinned and written to every ledger entry and to the provenance) drafts a family spec;
code verifies it on 200 seeds (bank_gen.run_target: keys and traps re-derived, no item below exam level, median
measured band reaches the target); two further code gates run BEFORE the confirmer is paid: (1) the near-copy gate
(5-word shingle overlap with the source above 10%, or an identical number set, rejects) and (2) the level gate (at
least LEVEL_SHARE of 60 built items must rate at or above the target band under the level audit measure); then a
different dated model (gpt-5.4-2026-03-05) confirms what code cannot. Accepted families are saved by bank_gen.save()
and provenance goes to families/bank/provenance_gmat.json. Items are labelled "model-generated, code-verified":
never human-verified, never official, never a real exam question.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from prepzy_check import bank_gen
from prepzy_check.family_gen import CONFIRMER, ROOT, BudgetExceeded, Client, Spend, existing_shapes_for

from prepzy_check import family_gen as _fg

SEED_DRAFTER = "gpt-6-luna"            # owner's choice (undated): the resolved snapshot is logged on every call
_fg.MAX_OUT[SEED_DRAFTER] = 20000      # reasoning tokens count: 6000 ended with an empty reply (17 Nov 2026 dry run)
DRAFT_EFFORT = "low"
SEEDS_PATH = ROOT / "reports" / "seeds" / "gmat_quant_seeds.jsonl"
LEDGER = ROOT / "reports" / "generation" / "spend_seed_gmat.jsonl"
DECISIONS = ROOT / "reports" / "generation" / "seed_gmat_decisions.jsonl"
CACHE = ROOT / "reports" / "generation" / "cache_seed_gmat"
PROVENANCE = bank_gen.BANK_DIR / "provenance_gmat.json"
SEED_PROMPT_VERSION = "seed-gmat-2026-11-17.1"
LABEL = "model-generated, code-verified"
BAND_OF = {"easy": 1, "medium": 2, "hard": 3}
SHINGLE = 5
MAX_OVERLAP = 0.10                     # owner rule: reject above 10% shared shingles
LEVEL_SHARE = 0.80                     # share of built items that must rate at or above the target band
SKILLS = ("percents", "ratios_rates", "statistics", "number_properties", "equations_inequalities", "exponents_roots",
          "word_problems")
SEED_KEYS = {"seed_id", "source_url", "source_name", "retrieved_on", "skill", "content_area", "operations", "concepts",
             "answer_format", "difficulty", "trap_types", "shingle_hashes", "number_set", "shingle_basis"}

SEED_ADDENDUM = """

SEED TRANSFORMATION (this task). The task JSON has a "seed": an ABSTRACT description of a free public GMAT practice
question type (its skill, the ordered abstract steps, concepts, usual wrong-answer habits, difficulty). You never see
the original wording. Write a NEW question of the same question type and similar difficulty by TRANSFORMING it:
- new numbers: none of the numbers in seed.numbers_to_avoid may be the numbers the student sees; the set of numbers in
  your stem must differ from it;
- new context: a different story/domain and different objects (neutral, original, no brands or real people);
- changed structure: ask for a different quantity, run the relationship in reverse, change the constraint or the
  order of the steps (do not just re-word or re-number the seed);
- keep the seed's skill and cognitive demand: at least as many distinct operations as seed.operations, the same
  concepts, and a solution a student can do by hand without a calculator in about two minutes;
- the spec format has one unknown solved from 1-3 equations. If the seed's native format cannot be expressed (for
  example "which of statements I, II, III must hold", counting, probability, casework), keep the concept and the
  difficulty and recast it as a question with ONE numeric answer: put the answer in the unknown through "givens" such
  as "N = {a}*{b} - {c}" that state the counting/probability/casework result, and show the full reasoning in "solution"
  (one line per operation: counting cases, complements, conditional factors, mod reductions, etc.);
- every trap must be one of seed.typical_wrong_answer_habits translated to your new numbers, or a library one.
Format reminders: the unknown letter must NOT also be a param or derived name (use e.g. "u", "w"); use ONLY
misconception ids that appear in "library", or propose at most 3 NEW ones with fresh ids (gen.<skill>.<new_slug>, plain
text, no braces) and every NEW id MUST end with "_s<SEEDNO>" where SEEDNO is task.name_to_use's digits-free suffix "{seed_suffix}" (so it cannot clash with an existing id); never exceed 3 new ids in total, so map at least as many traps as needed onto "library" ids (a library id need only be the nearest genuine error); expressions are single (no tuples, no lists); constraints must hold
for most draws (prefer deriving values from params so divisibility is guaranteed).
Top rejection causes so far, avoid them: (1) "only 1-3 different questions in 200 seeds": give at least 4 independent
params with wide int ranges (e.g. [3, 30]) and keep constraints loose, so many draws pass and the numbers in the stem
change visibly; (2) "measured band below target": for a hard seed write a context stem of 25+ words, use 2+ concepts and
a solution of 6-8 lines that each apply a DIFFERENT operation (multiply, add, subtract, divide, factor, compare, count
cases, reduce mod n, percent of, ratio); (3) never name a derived value "key", "e" or "i"; trap values go in
"wrong_givens" only; every {placeholder} used in solution/why/corrected must be a declared param, derived value or word.
The answer options are generated by code; the question must be answerable without them."""


# ---------------------------------------------------------------------- seeds
def load_seeds(path: Path = SEEDS_PATH) -> list[dict]:
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    ids = [r["seed_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate seed_id")
    for r in rows:
        if set(r) != SEED_KEYS:
            raise ValueError(f"{r.get('seed_id')}: unexpected keys {sorted(set(r) ^ SEED_KEYS)}")
    return rows


def _words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", " ", (text or "").lower()).split()


def shingle_hashes(text: str, k: int = SHINGLE) -> set[str]:
    w = _words(text)
    return {hashlib.sha256(" ".join(w[i:i + k]).encode()).hexdigest() for i in range(max(0, len(w) - k + 1))}


def number_set(text: str) -> set[float]:
    """Every number in a stem (comma thousands removed, signs dropped), for the equal-number-set check."""
    return {abs(float(m)) for m in re.findall(r"\d+(?:\.\d+)?", (text or "").replace(",", ""))}


def near_copy(stem: str, seed: dict) -> dict:
    """Overlap of the stem's 5-word shingles with the seed's hashed shingles, and number-set equality."""
    mine = shingle_hashes(stem)
    theirs = set(seed["shingle_hashes"])
    overlap = len(mine & theirs) / len(mine) if mine else 0.0
    same_numbers = bool(seed["number_set"]) and number_set(stem) == {float(x) for x in seed["number_set"]}
    return {"overlap": round(overlap, 4), "same_numbers": same_numbers,
            "reject": overlap > MAX_OVERLAP or same_numbers}


def seed_view(seed: dict) -> dict:
    """What the drafter sees: abstract fields only, never the URL, the hashes or any source wording."""
    return {"skill": seed["skill"], "difficulty": seed["difficulty"], "operations": seed["operations"],
            "concepts": seed["concepts"], "typical_wrong_answer_habits": seed["trap_types"],
            "answer_format": seed["answer_format"], "numbers_to_avoid": seed["number_set"]}


# ---------------------------------------------------------------------- clients
_CTX = threading.local()
_LEDGER_LOCK = threading.Lock()


class SeedClient(Client):
    """Client that writes every paid reply to the seed ledger WITH the resolved snapshot id (undated models), and
    optionally adds the seed to the drafter's prompt."""

    def __init__(self, *a, ledger: Path = LEDGER, seed_mode: bool = False, **kw):
        super().__init__(*a, **kw)
        self.ledger, self.seed_mode = ledger, seed_mode

    def ask(self, task, system, user, version):
        if self.seed_mode:
            from prepzy_check import misconceptions as mc
            suffix = "_s" + _CTX.seed["seed_id"][-3:]
            with bank_gen._LIB_LOCK:                 # an earlier round's rejected proposal must not block a retry
                for k in [k for k in mc.LIBRARY if k.startswith("gen.") and k.endswith(suffix)]:
                    del mc.LIBRARY[k]
            data = json.loads(user)
            data["seed"] = seed_view(_CTX.seed)
            system, user, version = system + SEED_ADDENDUM.replace("{seed_suffix}", _CTX.seed["seed_id"][-3:]), json.dumps(data, ensure_ascii=False), SEED_PROMPT_VERSION
        payload, meta = super().ask(task, system, user, version)
        if not meta.get("cached") and (meta.get("input_tokens") or meta.get("output_tokens")):
            self.ledger.parent.mkdir(parents=True, exist_ok=True)
            row = {"at": meta.get("at"), "task": task, "seed_id": getattr(_CTX, "seed", {}).get("seed_id"),
                   "model": meta.get("model"), "snapshot": meta.get("snapshot"), "input_tokens": meta["input_tokens"],
                   "output_tokens": meta["output_tokens"], "usd": meta["usd"]}
            with _LEDGER_LOCK, self.ledger.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
        return payload, meta


class GatedConfirmer:
    """Runs the two code gates (near-copy, level) on the verified spec BEFORE the confirmer model is called; a spec
    that fails gets a synthetic disagreeing verdict, so bank_gen.run_target feeds the reason back to the drafter and
    no confirmer money is spent."""

    def __init__(self, inner: Client, carts: dict, stats: dict):
        self.inner, self.carts, self.stats = inner, carts, stats

    @property
    def snapshot(self):
        return self.inner.snapshot

    def ask(self, task, system, user, version):
        seed = _CTX.seed
        spec = json.loads(user)["spec"]
        problems = gate_spec(spec, seed, self.carts, self.stats)
        if problems:
            return {"agree": False, "issues": problems}, {"model": "code", "snapshot": None, "gate": "code"}
        return self.inner.ask(task, system, user, version)


def gate_spec(raw: dict, seed: dict, carts: dict, stats: dict, n: int = 60) -> list[str]:
    """Code gates on a verified spec: near-copy against the seed and the level audit measure on n built items."""
    from prepzy_check import level_audit
    from prepzy_check.family_spec import Spec
    cart = carts["gmat_quant"]
    spec = Spec(dict(raw, content_area=cart.skills[raw["skill"]]["content_area"]))
    tpl = spec.template()
    target = BAND_OF[seed["difficulty"]]
    worst, same, bands = 0.0, 0, []
    for k in range(n):
        item, _ = spec.build_item(random.Random(f"seedgate-{spec.name}-{k}"))
        item.update(id=f"gate-{spec.name}-{k}", content_area=tpl.content_area, skill=spec.skill,
                    answer_format=spec.fmt)
        q = cart.item_to_question(item)
        nc = near_copy(q.question, seed)
        worst, same = max(worst, nc["overlap"]), same + nc["same_numbers"]
        bands.append(level_audit.audit_item(q)["band"])
    share = sum(b >= target for b in bands) / len(bands)
    stats.setdefault(seed["seed_id"], {}).update(near_copy_worst_overlap=worst, same_number_set_items=same,
                                                 level_share_at_or_above_target=round(share, 3))
    problems = []
    if worst > MAX_OVERLAP or same:
        problems.append(f"near-copy of the source: worst 5-word shingle overlap {worst:.0%} (limit "
                        f"{MAX_OVERLAP:.0%}), {same} items with the source's number set: change the numbers, the "
                        "context and the structure")
        stats[seed["seed_id"]]["near_copy_rejected"] = True
    if share < LEVEL_SHARE:
        problems.append(f"level audit: only {share:.0%} of items rate at band {target} or above (need "
                        f"{LEVEL_SHARE:.0%}); add distinct operations or combine concepts")
    return problems


# ---------------------------------------------------------------------- one seed
def seed_target(seed: dict, carts: dict, index: int) -> dict:
    base = next(t for t in bank_gen.targets(carts, ["gmat_quant"])
                if t["skill"] == seed["skill"] and t["band"] == BAND_OF[seed["difficulty"]] and t["slot"] == 0)
    return dict(base, slot=1000 + index)             # a distinct slug (family name) per seed


def run_seed(seed: dict, index: int, carts: dict, drafter: SeedClient, confirmer: GatedConfirmer, shapes: set, log,
             rounds: int = 3) -> dict:
    _CTX.seed = seed
    r = bank_gen.run_target(seed_target(seed, carts, index), carts, drafter, confirmer, shapes, log, rounds=rounds)
    if r.get("ok"):
        from prepzy_check.family_spec import spec_sha
        spec = r["spec"]
        p = spec["provenance"]
        p.update(drafter=drafter.model, prompt_version=SEED_PROMPT_VERSION, source=LABEL, seed_id=seed["seed_id"])
        p["spec_sha256"] = spec_sha(spec)
    return r


def provenance_row(seed: dict, spec: dict) -> dict:
    p = spec["provenance"]
    return {"family": spec["name"], "seed_id": seed["seed_id"], "source_name": seed["source_name"],
            "source_url": seed["source_url"], "label": LABEL, "skill": spec["skill"],
            "target_band": p["band"], "seed_difficulty": seed["difficulty"],
            "transformation_note": ("Transformed from an abstract seed spec (operations: "
                                    + "; ".join(seed["operations"]) + "): new numbers, new context and changed "
                                    "structure; the source text was never given to the drafter and is not stored."),
            "drafter": p["drafter"], "drafter_snapshot": p.get("drafter_snapshot"), "confirmer": CONFIRMER,
            "confirmer_snapshot": p.get("confirmer_snapshot"), "spec_sha256": p["spec_sha256"],
            "created": p["created"]}


def save_provenance(rows: list[dict], path: Path = PROVENANCE) -> None:
    have = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"provenance": []}
    names = {f["family"] for f in have["provenance"]}
    have["provenance"] += [r for r in rows if r["family"] not in names]
    have["note"] = (f"Provenance of GMAT Quant families transformed from abstract seed specs (seed_gen_gmat). {LABEL}; "
                    "never human-verified, never official, never a real exam question. The drafter gpt-6-luna is "
                    "undated: drafter_snapshot is the id the API reported.")
    bank_gen._write_json(path, have)


def _unordered(pool, fn, items):
    from concurrent.futures import as_completed
    for fut in as_completed([pool.submit(fn, it) for it in items]):
        yield fut.result()


def main(argv=None) -> int:
    from prepzy_check.cartridge import load_all
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cap-usd", type=Decimal, default=Decimal("25"))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--only", action="append", help="seed ids")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--drafter", default=SEED_DRAFTER, help="gpt-6-luna (default) or gpt-5.5-2026-04-23 for hard seeds")
    ap.add_argument("--effort", default=DRAFT_EFFORT)
    ap.add_argument("--difficulty", action="append", help="only seeds of this difficulty (easy/medium/hard)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    seeds = load_seeds()
    carts = load_all(str(ROOT / "cartridges"), include_unserved=True)
    have = {f["name"] for f in json.loads((bank_gen.BANK_DIR / "gmat_quant.json").read_text(encoding="utf-8"))["families"]}
    # below-level families first (owner priority): rem, exp, work, aqua_rat live in number_properties, exponents_roots,
    # ratios_rates and word_problems; then hard seeds first
    pri = {"number_properties": 0, "exponents_roots": 0, "ratios_rates": 0, "word_problems": 0}
    order = sorted(range(len(seeds)), key=lambda i: (pri.get(seeds[i]["skill"], 1), -BAND_OF[seeds[i]["difficulty"]], i))
    todo = [(i, seeds[i]) for i in order if (a.only is None or seeds[i]["seed_id"] in a.only)
            and (a.difficulty is None or seeds[i]["difficulty"] in a.difficulty)
            and bank_gen._slug(seed_target(seeds[i], carts, i)) not in have][:a.limit]
    plan = {"seeds_total": len(seeds), "to_run": len(todo), "drafter": a.drafter, "confirmer": CONFIRMER,
            "cap_usd": str(a.cap_usd)}
    if a.dry_run:
        print(json.dumps(plan, indent=1))
        return 0
    spend = Spend(a.cap_usd)
    drafter = SeedClient(a.drafter, spend, CACHE, effort=a.effort, seed_mode=True)
    inner = SeedClient(CONFIRMER, spend, CACHE)
    stats: dict = {}
    confirmer = GatedConfirmer(inner, carts, stats)
    shapes = existing_shapes_for(carts)
    lock = threading.Lock()

    def log(entry):
        with lock, DECISIONS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**entry, "seed_id": _CTX.seed["seed_id"], "drafter_snapshot": drafter.snapshot,
                                 "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, default=str) + "\n")
    DECISIONS.parent.mkdir(parents=True, exist_ok=True)

    def one(item):
        i, s = item
        try:
            return s, run_seed(s, i, carts, drafter, confirmer, shapes, log, rounds=a.rounds)
        except BudgetExceeded as exc:
            return s, {"ok": False, "budget": str(exc)}
        except Exception as exc:                                                    # noqa: BLE001 - logged, not fatal
            return s, {"ok": False, "error": repr(exc)[:300]}
    prov, rejected = [], []
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for s, r in pool.imap_unordered(one, todo) if hasattr(pool, "imap_unordered") else _unordered(pool, one, todo):
            if r.get("ok"):
                bank_gen.save("gmat_quant", r["spec"], r.get("library") or [])
                prov.append(provenance_row(s, r["spec"]))
                save_provenance([prov[-1]])
            else:
                rejected.append({"seed_id": s["seed_id"], **{k: r.get(k) for k in ("budget", "error", "last_errors")}})
    if prov:
        save_provenance(prov)
    summary = {**plan, "accepted": len(prov), "rejected": rejected, "gate_stats": stats,
               "near_copy_rejected_seeds": sorted(k for k, v in stats.items() if v.get("near_copy_rejected")),
               "drafter_snapshot": drafter.snapshot, "confirmer_snapshot": inner.snapshot,
               "spend_usd": str(spend.spent.quantize(Decimal("0.0001")))}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (ROOT / "reports" / "generation" / f"seed-gmat-run-{stamp}.json").write_text(json.dumps(summary, indent=1, default=str),
                                                                                   encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("gate_stats", "rejected")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
