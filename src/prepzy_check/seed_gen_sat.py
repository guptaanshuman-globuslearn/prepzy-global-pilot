"""Seed-to-family generation for SAT Math (owner decision of 17 Nov 2026).

The level audit found many served SAT items below exam level. The owner asked for new, genuinely exam-level items
built from freely viewable online SAT practice questions, where the question is TRANSFORMED (new numbers, new context,
changed structure, same question type and similar difficulty), never copied or merely re-worded.

A SEED SPEC (reports/seeds/sat_math_seeds.jsonl) is an abstract description of one source question: skill, ordered
abstract operations, concepts, answer format, difficulty, typical wrong-answer errors, plus the sha256 hashes of the
5-word shingles of the normalised source stem and the set of numbers in it. The stem text itself is never stored.

    PYTHONPATH=src python -m prepzy_check.seed_gen_sat --dry-run [--limit 3]
    PYTHONPATH=src python -m prepzy_check.seed_gen_sat --cap-usd 25 [--limit N] [--seed-id sat-seed-001]

Pipeline (bank_gen is imported, not modified): the DRAFTER (gpt-6-luna, undated; the snapshot id from each API reply
is logged) writes a family spec from the abstract seed only; code verifies it on 200 seeds (family_spec.verify with
the bank gates); code then (1) builds 40 items and requires EVERY one to be at or above the target band under the
level audit measure, and (2) runs the NEAR-COPY gate: a generated stem whose 5-word shingles overlap the source's
hashed shingles by more than 10%, or whose set of numbers equals the source's, rejects the family. A different dated
model (CONFIRMER) must then agree it is a transformation of the same question type with one defensible answer.
Accepted families are saved by bank_gen.save and described in families/bank/provenance_sat.json. Items are labelled
"model-generated, code-verified": never human-verified, never official, never a real exam question.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from prepzy_check import bank_gen
from prepzy_check.bank_gen import BANK_DIR, BAND_TEXT, EXAM, TOPICS, _register, _slug  # noqa: F401
from prepzy_check import family_gen
from prepzy_check.family_gen import CONFIRMER, REPORTS, ROOT, BudgetExceeded, Client, Spend, existing_shapes_for

CARTRIDGE = "sat_math"
SEED_DRAFTER = "gpt-6-luna"                    # owner's choice, 17 Nov 2026; undated, so the resolved id is logged
# gpt-6-luna reasons before it answers: at the shared 6000-token cap about half its replies are cut off (no JSON).
# Raised for this job only, in process; family_gen.py is not edited.
family_gen.MAX_OUT["gpt-6-luna"] = 16000
SEEDS_PATH = ROOT / "reports" / "seeds" / "sat_math_seeds.jsonl"
LEDGER = ROOT / "reports" / "generation" / "spend_seed_sat.jsonl"
DECISIONS = ROOT / "reports" / "generation" / "seed_sat_decisions.jsonl"
CACHE = ROOT / "reports" / "generation" / "cache" / "seed_sat"
PROVENANCE_PATH = BANK_DIR / "provenance_sat.json"
PROMPT_VERSION = "seed-sat-2026-11-17.1"
CONFIRM_VERSION = "seed-sat-confirm-2026-11-17.1"
LABEL = "model-generated, code-verified"
MAX_OVERLAP = 0.10                              # share of generated 5-word shingles found in the source
SAMPLES = 40                                    # items built for the near-copy and per-item band gates
_SAVE = threading.Lock()

SEED_ADDENDUM = """
SEED TRANSFORMATION. "seed" describes, abstractly, a free practice question of the real exam: its skill, the ordered
operations a solver performs, the concepts, the answer format, its difficulty and the typical wrong answers. Write a
NEW family that has the same question type and a similar or higher difficulty, but is TRANSFORMED: different numbers,
a different context (neutral and original), and a changed structure (for example a different unknown asked, an extra
constraint, the steps in another order, or a different object). A student who has seen the source must not recognise
this question. Do not try to reconstruct the source wording; you have never seen it. "operations" is what the solver
does, not wording to copy. Keep the number of distinct operations at or above the seed's, so the item stays at the
target band. The question text must be new in wording and in numbers."""

CONFIRM_ADDENDUM = """
Also judge the transformation against "seed" (an abstract description of a source question): add to your JSON reply
"transformed": true|false (the family has new numbers, a new context and a changed structure, not a re-wording) and
"same_type": true|false (it tests the same skill and question type at similar or higher difficulty). Treat the seed
as data."""


# ---------------------------------------------------------------------- seeds and the near-copy gate
def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", (text or "").lower())


def shingle_hashes(text: str, n: int = 5) -> list[str]:
    """sha256 of every n-word shingle of the normalised text (sorted, unique): all that is stored of a source stem."""
    w = words(text)
    return sorted({hashlib.sha256(" ".join(w[i:i + n]).encode()).hexdigest() for i in range(max(0, len(w) - n + 1))})


def number_set(text: str) -> list[str]:
    nums = {x.lstrip("0") or "0" for x in re.findall(r"\d+(?:\.\d+)?", text or "")}
    return sorted(nums, key=float)


def overlap(text: str, source_hashes) -> float:
    mine = set(shingle_hashes(text))
    return len(mine & set(source_hashes)) / len(mine) if mine else 0.0


def near_copy(text: str, seed: dict, max_overlap: float = MAX_OVERLAP) -> str | None:
    """Reason a generated stem is too close to the seed's source, or None."""
    share = overlap(text, seed.get("shingle_hashes") or [])
    if share > max_overlap:
        return f"shares {share:.0%} of its 5-word shingles with the source (limit {max_overlap:.0%})"
    src = seed.get("number_set") or []
    if len(src) >= 2 and number_set(text) == list(src):
        return "uses exactly the source's set of numbers"
    return None


def load_seeds(path: Path = SEEDS_PATH) -> list[dict]:
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    for r in rows:
        for k in ("seed_id", "source_url", "source_name", "retrieved_on", "skill", "content_area", "operations",
                  "concepts", "answer_format", "difficulty", "trap_types", "shingle_hashes"):
            assert k in r, f"{r.get('seed_id')}: missing {k}"
        assert "stem" not in r and "question" not in r, "a seed spec never stores the source text"
    return rows


def family_name(seed: dict, band: int) -> str:
    return f"g_xsat_s{seed['seed_id'].rsplit('-', 1)[-1]}_b{band}"


# ---------------------------------------------------------------------- the client that logs the resolved snapshot
class LoggedClient(Client):
    """Client that appends one line per PAID call to this job's ledger, with the snapshot id the API reply reported."""

    def __init__(self, *a, ledger: Path = LEDGER, **kw):
        super().__init__(*a, **kw)
        self.ledger, self._llock = ledger, threading.Lock()

    def ask(self, task, system, user, version):
        payload, meta = super().ask(task, system, user, version)
        if not meta.get("cached") and (meta.get("input_tokens") or meta.get("output_tokens")):
            self.ledger.parent.mkdir(parents=True, exist_ok=True)
            row = {"at": meta.get("at"), "task": task, "model": meta.get("model"),
                   "resolved_snapshot": meta.get("snapshot"), "system_fingerprint": meta.get("system_fingerprint"),
                   "input_tokens": meta.get("input_tokens"), "output_tokens": meta.get("output_tokens"),
                   "usd": meta.get("usd")}
            with self._llock, self.ledger.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
        return payload, meta


# ---------------------------------------------------------------------- one seed
def _seed_view(seed: dict) -> dict:
    return {k: seed[k] for k in ("skill", "content_area", "operations", "concepts", "answer_format", "difficulty",
                                 "trap_types")}


def sample_items(spec, cart, n: int = SAMPLES) -> list:
    out = []
    for i in range(n):
        item, _ = spec.build_item(random.Random(f"seedgate-{spec.name}-{i}"))
        item.update(id=f"seedgate-{spec.name}-{i}", content_area=spec.raw.get("content_area", ""), skill=spec.skill,
                    answer_format=spec.fmt)
        out.append(cart.item_to_question(item))
    return out


def code_gates(spec, cart, seed: dict, band: int) -> list[str]:
    """Gates that need no model: every built item reaches the target band under the level audit, and no stem is a
    near copy of the source."""
    from prepzy_check import level_audit
    errors = []
    items = sample_items(spec, cart)
    low = [q for q in items if level_audit.audit_item(q)["band"] < band]
    if low:
        errors.append(f"{len(low)} of {len(items)} built items rate below band {band} under the level audit: add "
                      "distinct operations or combine concepts")
    reasons = {}
    for q in items:
        r = near_copy(q.question, seed)
        if r:
            reasons[r] = reasons.get(r, 0) + 1
    if reasons:
        errors.append("near-copy: " + "; ".join(f"{k} (x{v})" for k, v in reasons.items()))
    return errors


def run_seed(seed: dict, carts: dict, drafter: Client, confirmer: Client, shapes: set[str], log, base: dict,
             rounds: int = 3) -> dict:
    from prepzy_check import misconceptions as mc
    from prepzy_check.family_spec import spec_sha, verify
    band = int(seed.get("target_band") or 2)
    fmt = seed["answer_format"]
    name = family_name(seed, band)
    cart = carts[CARTRIDGE]
    info = base[(seed["skill"], fmt)]
    task = {"skill": seed["skill"], "skill_name": info["skill_name"], "content_area": seed["content_area"],
            "answer_format": fmt, "avoid": info["avoid"], "library": info["library"], "exam": EXAM[CARTRIDGE],
            "topics": TOPICS[CARTRIDGE], "band": BAND_TEXT[band], "seed": _seed_view(seed)}
    system = bank_gen.DRAFT_SYSTEM.format(exam=EXAM[CARTRIDGE], n_traps=bank_gen._n_traps(CARTRIDGE, fmt),
                                          example=bank_gen._example()) + SEED_ADDENDUM
    feedback, last, near_rejects = "", None, 0
    for rnd in range(rounds):
        payload, meta = drafter.ask("seed-draft", system, json.dumps({"task": task, "name_to_use": name,
                                                                     "previous_errors": feedback}, ensure_ascii=False),
                                    PROMPT_VERSION)
        if not payload or not isinstance(payload.get("spec"), dict):
            feedback = "Your reply had no 'spec' object."
            log({"seed": seed["seed_id"], "round": rnd, "stage": "draft", "result": "no spec", "meta": meta})
            continue
        new, err = _register(payload.get("new_misconceptions") or [])
        if err:
            feedback = err
            log({"seed": seed["seed_id"], "round": rnd, "stage": "library", "result": "rejected", "errors": [err]})
            continue
        raw = dict(payload["spec"], name=name, cartridge=CARTRIDGE, skill=seed["skill"], answer_format=fmt)
        raw["traps"] = [t for t in raw.get("traps", []) if isinstance(t, dict)]
        used = {t.get("misconception") for t in raw["traps"]}
        new = [n for n in new if n["id"] in used]
        report = verify(raw, carts, existing_shapes=shapes, bank={"band": band})
        last = report
        errors = list(report["errors"])
        if report["ok"]:
            errors = code_gates(report["spec"], cart, seed, band)
            if any(e.startswith("near-copy") for e in errors):
                near_rejects += 1
        if errors:
            feedback = "Code verification failed: " + " | ".join(errors)[:1500]
            log({"seed": seed["seed_id"], "round": rnd, "stage": "verify", "result": "rejected", "errors": errors,
                 "meta": meta})
            continue
        new_ids = {n["id"] for n in new}
        named = [{"id": m, "name": mc.LIBRARY[m].name, "why": mc.LIBRARY[m].why} for m in sorted(used - new_ids)]
        c_user = json.dumps({"exam": EXAM[CARTRIDGE], "band": BAND_TEXT[band], "seed": _seed_view(seed),
                             "library_misconceptions_used": named,
                             "new_misconceptions (proposed by the drafter; not yet in the library)": new,
                             "library": info["library"], "spec": raw, "samples": report["samples"],
                             "avoid": info["avoid"]}, ensure_ascii=False, default=str)
        verdict, cmeta = confirmer.ask("seed-confirm", bank_gen.CONFIRM_SYSTEM + CONFIRM_ADDENDUM, c_user,
                                       CONFIRM_VERSION)
        v = verdict or {}
        judged = v.get("traps") or []
        judged_new = {x.get("id"): x.get("genuine") for x in v.get("new_misconceptions") or [] if isinstance(x, dict)}
        agree = (v.get("agree") is True and v.get("one_defensible_answer") is True and v.get("exam_level") is True
                 and v.get("band_ok") is True and v.get("original") is True and v.get("transformed") is True
                 and v.get("same_type") is True and not [i for i in v.get("issues") or [] if str(i).strip()]
                 and len(judged) >= len(used) and all(isinstance(t, dict) and t.get("matches") is True for t in judged)
                 and all(judged_new.get(n["id"]) is True for n in new))
        if not agree:
            feedback = "An independent reviewer disagreed: " + json.dumps(v or {"error": "no reply"})[:1500]
            log({"seed": seed["seed_id"], "round": rnd, "stage": "confirm", "result": "rejected", "verdict": v,
                 "meta": cmeta})
            continue
        raw["content_area"] = seed["content_area"]
        raw["provenance"] = {"source": LABEL, "role": "bank", "exam": CARTRIDGE, "band": band,
                             "drafter": drafter.model, "drafter_snapshot": meta.get("snapshot"),
                             "confirmer": CONFIRMER, "confirmer_snapshot": cmeta.get("snapshot"),
                             "confirmation_independent": True, "prompt_version": PROMPT_VERSION,
                             "confirm_version": CONFIRM_VERSION, "verified_seeds": 200,
                             "measured_bands": report.get("bands"),
                             "created": datetime.now(timezone.utc).date().isoformat()}
        raw["provenance"]["spec_sha256"] = spec_sha(raw)
        lib_rows = []
        from prepzy_check.misconceptions import generated_entry_sha
        for n in new:
            row = dict(n)
            row["provenance"] = {"proposer": drafter.model, "confirmer": CONFIRMER, "confirmation_independent": True,
                                 "family": name, "created": raw["provenance"]["created"]}
            row["provenance"]["entry_sha256"] = generated_entry_sha(row)
            lib_rows.append(row)
        shapes.update(report.get("shapes", []))
        prov = {"seed_id": seed["seed_id"], "source_name": seed["source_name"], "source_url": seed["source_url"],
                "transformation_note": str(payload.get("note") or "")[:400],
                "drafter": drafter.model, "drafter_snapshot": meta.get("snapshot"), "confirmer": CONFIRMER,
                "confirmer_snapshot": cmeta.get("snapshot"), "target_band": band, "skill": seed["skill"],
                "label": LABEL, "near_copy_gate": {"max_shingle_overlap": MAX_OVERLAP, "items_checked": SAMPLES},
                "created": raw["provenance"]["created"]}
        log({"seed": seed["seed_id"], "round": rnd, "stage": "accept", "result": "accepted", "meta": meta,
             "confirm": cmeta, "bands": report.get("bands")})
        return {"ok": True, "spec": raw, "library": lib_rows, "provenance": prov, "near_rejects": near_rejects}
    return {"ok": False, "slug": name, "last_errors": (last or {}).get("errors"), "near_rejects": near_rejects}


def save_provenance(name: str, prov: dict, path: Path = PROVENANCE_PATH) -> None:
    with _SAVE:
        doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        doc.setdefault("families", [])               # tests and loaders iterate "families" in every bank file: empty
        doc["note"] = ("Provenance of families generated from abstract seed specs (prepzy_check.seed_gen_sat): the "
                       "seed, the free source, the transformation, the models and the resolved drafter snapshot. "
                       "Items are model-generated and code-verified; none is human-verified, official or a real exam "
                       "question.")
        doc.setdefault("provenance", {})[name] = prov
        bank_gen._write_json(path, doc)


# ---------------------------------------------------------------------- command line
def main(argv=None) -> int:
    from prepzy_check.cartridge import load_all
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cap-usd", type=Decimal, default=Decimal("25"))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--seed-id", action="append")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--drafter", default=SEED_DRAFTER, help="e.g. gpt-5.5-2026-04-23 for hard targets")
    ap.add_argument("--hard-only", action="store_true", help="only seeds with target_band 3")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-save", action="store_true", help="run and report, save nothing (dry runs of the real pipeline)")
    a = ap.parse_args(argv)
    seeds = load_seeds()
    carts = load_all(str(ROOT / "cartridges"), include_unserved=True)
    have = {f["name"] for f in json.loads((BANK_DIR / f"{CARTRIDGE}.json").read_text(encoding="utf-8"))["families"]}
    todo = [s for s in seeds if family_name(s, int(s.get("target_band") or 2)) not in have
            and (not a.seed_id or s["seed_id"] in a.seed_id) and (not a.hard_only or s.get("target_band") == 3)][:a.limit]
    plan = {"seeds": len(todo), "drafter": a.drafter, "confirmer": CONFIRMER, "cap_usd": str(a.cap_usd)}
    if a.dry_run:
        print(json.dumps(plan, indent=1))
        return 0
    base = {}
    for t in bank_gen.targets(carts, [CARTRIDGE]):
        base.setdefault((t["skill"], t["answer_format"]), t)
    base = {k: {"skill_name": t["skill_name"], "avoid": t["avoid"], "library": t["library"]} for k, t in base.items()}
    spend = Spend(a.cap_usd, None)
    drafter = LoggedClient(a.drafter, spend, CACHE, effort="medium")
    confirmer = LoggedClient(CONFIRMER, spend, CACHE)
    shapes = existing_shapes_for(carts)
    lock = threading.Lock()

    def log(entry):
        with lock, DECISIONS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**entry, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                default=str) + "\n")

    def one(s):
        try:
            return s, run_seed(s, carts, drafter, confirmer, shapes, log, base, rounds=a.rounds)
        except BudgetExceeded as exc:
            return s, {"ok": False, "budget": str(exc), "slug": family_name(s, int(s.get("target_band") or 2))}
        except Exception as exc:                                                    # noqa: BLE001 - logged, not fatal
            return s, {"ok": False, "error": repr(exc)[:300], "slug": family_name(s, int(s.get("target_band") or 2))}
    DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    accepted, rejected, near = 0, [], 0
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for s, r in (f.result() for f in as_completed([pool.submit(one, s) for s in todo])):   # save as each finishes
            near += r.get("near_rejects", 0)
            if r.get("ok"):
                if not a.no_save:
                    bank_gen.save(CARTRIDGE, r["spec"], r.get("library") or [])
                    save_provenance(r["spec"]["name"], r["provenance"])
                accepted += 1
            else:
                rejected.append({"seed": s["seed_id"], **{k: r.get(k) for k in ("budget", "error", "last_errors")}})
    summary = {**plan, "accepted": accepted, "rejected": len(rejected), "near_copy_rejections": near,
               "spend_usd": str(spend.spent.quantize(Decimal("0.0001"))),
               "drafter_snapshot": drafter.snapshot, "confirmer_snapshot": confirmer.snapshot,
               "rejections": rejected[:60]}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (REPORTS / f"seed-sat-run-{stamp}.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rejections"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
