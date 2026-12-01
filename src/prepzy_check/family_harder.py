"""`family_gen --harder` and `--twins`: drafting NEW exam-depth GRE / GMAT families (and missing-twin families).

    python -m prepzy_check.family_gen --harder --cartridge gre_quant --per-skill 4 --drafter-model gpt-6-luna \\
        --confirmer-model gpt-5.4-2026-03-05 --cap-usd 20 --dry-run
    python -m prepzy_check.family_gen --twins --cartridge sat_math --cap-usd 5 --dry-run

Why: an independent blind review rated whole template families (GRE averages, quantitative comparison, triangles,
quadratics; GMAT remainders, exponents, work rates) below the real exam. Same division of labour as bank_gen:

  1. the DRAFTER writes a family as a JSON spec (data, never code), told that one-step drills are rejected;
  2. CODE decides: family_spec.verify on 200 seeds with the bank gates (key and every trap re-derived by solving,
     each wrong option tied to a named misconception, level rule `level_audit`), then here: at least 3 distinct
     operations or 2 concepts in EVERY sampled item, the key proved by the serve gate (serve_gate.key_is_proved),
     no near-duplicate of an existing stem of the skill;
  3. a DIFFERENT model confirms what code cannot (each wrong rule is the named misconception, one defensible answer);
  4. only then is the family saved with provenance: harder families to families/bank/<cartridge>.json (then
     `python -m prepzy_check.bank_gen --materialise` writes the items), twin families to families/<cartridge>.json.

Model names come from flags or PREPZY_DRAFTER_MODEL / PREPZY_CONFIRMER_MODEL. A model that is not a dated snapshot
is refused unless named in PREPZY_UNPINNED_MODEL_ALLOW (for example gpt-6-luna). The key is read from OPENAI_API_KEY
by family_gen.Client at call time and is never written anywhere. Nothing here edits a retirement file.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal

from prepzy_check import bank_gen, family_gen, serve_gate
from prepzy_check.family_gen import REPORTS, ROOT, BudgetExceeded, Client, Spend, session_spend

HARDER_VERSION = "harder-spec-2026-11-20.1"
HARDER_CONFIRM_VERSION = "harder-confirm-2026-11-20.1"
family_gen.MAX_OUT["gpt-6-luna"] = max(family_gen.MAX_OUT.get("gpt-6-luna", 0), 16000)   # reasoning tokens count
EXAMS = ("gre_quant", "gmat_quant")
SKIP = {"gre_quant": {"data_interpretation", "algebraic_comparison"}, "gmat_quant": set()}   # need a table / a QC layout
MIN_OPS = 3                      # the project's level rule: below level = one operation, or two with one concept and no context
DUP_OVERLAP = 0.7                # share of a sample's masked 4-word shingles already in an existing stem of the skill
BAND_CYCLE = (3, 2, 3)           # hard share stays at or above 30% (decision D14)

DEPTH = {
    "gre_quant": (
        "GRE Quantitative Reasoning at real depth: multi-step weighted averages where one member is changed, removed or "
        "added; mean, median and range with constraints (greatest or least possible value); quantitative comparison "
        "that needs case analysis or algebraic manipulation (state the comparison in the question as 'Which is greater, "
        "A or B?' only when the format allows); triangles and quadratics that need two or more concepts (Pythagorean "
        "theorem plus area, Vieta plus a difference of roots, discriminant plus a coefficient); data interpretation with "
        "a twist (a percent of a percent, a changed base)."),
    "gmat_quant": (
        "GMAT Focus Quantitative Reasoning at real depth, solvable without a calculator: multi-condition number "
        "properties (two remainder conditions, units digits of products and sums of powers, factor counts with a "
        "restriction); exponent equations where bases must be unified, with a constraint; combined work or rate with a "
        "joiner or a pause; mixtures and ratios with a twist (replace, then dilute to a target); data-sufficiency style "
        "reasoning (decide what must be known) written as a single problem with one answer."),
    "sat_math": "SAT Math at band 2: two ideas in one question, set in a short context.",
}
SKILL_HINTS = {
    "averages": "weighted mean with a changed, removed or added member; mean/median/range constraints.",
    "median_mode_range": "greatest or least possible value given a mean, a median and a range.",
    "triangles": "Pythagorean theorem plus area, similar triangles with area ratios, exterior angles with ratios.",
    "quadratic_equations": "sum and product of roots, difference of roots, discriminant with a parameter.",
    "number_properties": "two remainder conditions, units digits, restricted factor counts.",
    "exponents_roots": "unify bases, equation with a constraint, squares of radical sums.",
    "word_problems": "work with a joiner or a pause, fill and drain, three workers from pair rates.",
    "ratios_rates": "mixture with replacement then dilution, ratio before and after a change.",
}

HARDER_ADDENDUM = """

DEPTH (this overrides any wish for an easy question): {depth}
Skill hint: {hint}
Real exam depth means at least THREE distinct operations or TWO concepts in the worked solution, 4 to 7 solution lines,
and a structural insight (work backwards, a hidden constraint, an unknown asked indirectly). Easy one-step drills (one
operation, a bare 'solve ax + b = c', a single formula) are REJECTED by code and by the independent reviewer, and so is
any question that restates an "avoid" example with new numbers. Every wrong option is the answer of ONE named
misconception (a different one each) written as the wrong equation that student would solve. Keep the worked solution
short and checkable. Keep givens such that solving them gives exactly one value equal to the key: the serve gate proves
the key from them."""

TWIN_ADDENDUM = """

TWIN FAMILY: the question MUST set EVERY misconception listed in "must_include" as one of its traps (one trap each),
in a short context at the stated band, and may add other traps from the library until every wrong option is covered.
It must not repeat an "avoid" question with new numbers. {depth}"""


# ---------------------------------------------------------------------- targets
def _stems(cart, skill: str) -> list[str]:
    return [q.question for q in cart.questions.values() if q.skill == skill]


def _slug(t: dict) -> str:
    digest = hashlib.sha256(json.dumps({k: t[k] for k in ("cartridge", "skill", "band", "answer_format", "slot", "mode",
                                                          "must_include")}, sort_keys=True).encode()).hexdigest()[:6]
    return f"g_xh{t['cartridge'][:2]}_{digest}_b{t['band']}"


def harder_targets(carts: dict, cartridges: list[str], per_skill: int) -> list[dict]:
    from prepzy_check import misconceptions as mc
    from prepzy_check.templates import TEMPLATES
    out = []
    for cid in cartridges:
        cart = carts[cid]
        for skill, meta in sorted(cart.skills.items()):
            if skill in SKIP.get(cid, ()):
                continue
            lib = {m.id: m for m in mc.for_skill(skill)}
            for t in TEMPLATES:
                if t.cartridge == cid and t.skill == skill:
                    lib.update({m: mc.LIBRARY[m] for m in t.misconceptions if m in mc.LIBRARY})
            stems = _stems(cart, skill)
            avoid = random.Random(f"harder-{cid}-{skill}").sample(stems, min(6, len(stems)))
            fmts = [f for f in bank_gen.FORMATS[cid] if f in cart.answer_formats]
            for k in range(per_skill):
                t = {"mode": "harder", "cartridge": cid, "skill": skill, "skill_name": meta["name"],
                     "content_area": meta["content_area"], "band": BAND_CYCLE[k % len(BAND_CYCLE)],
                     "answer_format": fmts[k % len(fmts)], "slot": 100 + k, "avoid": avoid, "must_include": [],
                     "library": [{"id": m.id, "name": m.name} for m in lib.values()]}
                t["name"] = _slug(t)
                out.append(t)
    return out


def missing_twin_pairs(carts: dict, cid: str) -> list[tuple[str, str]]:
    """(skill, misconception) pairs the served bank diagnoses that no template or saved family sets (the test in
    tests/test_v22_math_coverage.py::test_every_misconception_the_bank_diagnoses_has_a_twin_family)."""
    from prepzy_check.templates import TEMPLATES
    pairs = {(q.skill, t.misconception) for q in carts[cid].questions.values() for t in q.traps if t.misconception}
    return sorted((s, m) for s, m in pairs
                  if not any(t.cartridge == cid and t.skill == s and m in t.misconceptions for t in TEMPLATES))


def twin_targets(carts: dict, cartridges: list[str]) -> list[dict]:
    from prepzy_check import misconceptions as mc
    from prepzy_check.templates import TEMPLATES
    out = []
    for cid in cartridges:
        cart = carts[cid]
        fmts = [f for f in bank_gen.FORMATS[cid] if f in cart.answer_formats]
        for skill, m in missing_twin_pairs(carts, cid):
            lib = {x.id: x for x in mc.for_skill(skill)}
            avoid = [q.question for q in cart.questions.values()
                     if q.skill == skill and any(t.misconception == m for t in q.traps)][:4]
            base = next((t.name for t in TEMPLATES if t.cartridge == cid and t.skill == skill and not t.name.startswith("g_")), None)
            t = {"mode": "twin", "cartridge": cid, "skill": skill, "skill_name": cart.skills[skill]["name"],
                 "content_area": cart.skills[skill]["content_area"], "band": 2, "answer_format": fmts[0], "slot": 200,
                 "avoid": avoid, "must_include": [m], "differs_from": base,
                 "library": [{"id": x.id, "name": x.name} for x in lib.values()]}
            t["name"] = _slug(t)
            out.append(t)
    return out


# ---------------------------------------------------------------------- code gates beyond family_spec.verify
def _shingles(text: str, k: int = 4) -> set:
    words = re.findall(r"[a-z#]+", re.sub(r"\d+(?:[.,]\d+)?", "#", text.lower()))
    return {tuple(words[i:i + k]) for i in range(max(0, len(words) - k + 1))}


def stem_overlap(a: str, b: str) -> float:
    sa, sb = _shingles(a), _shingles(b)
    return len(sa & sb) / max(1, min(len(sa), len(sb)))


def extra_gates(raw: dict, carts: dict, existing_stems: list[str], n: int = 24) -> list[str]:
    """Gates family_spec.verify does not run: the serve gate proves each key, every sample is at the level rule, no
    near-duplicate of an existing stem."""
    from prepzy_check import level_audit
    from prepzy_check.family_spec import Spec
    spec = Spec(dict(raw, content_area=carts[raw["cartridge"]].skills[raw["skill"]]["content_area"]))
    cart = carts[raw["cartridge"]]
    errors: list[str] = []
    stems = [_shingles(s) for s in existing_stems]
    seen: list[str] = []
    for seed in range(n):
        item, _ = spec.build_item(random.Random(f"harder-{spec.name}-{seed}"))
        item.update(id=f"twin-{spec.name}-{seed}", content_area=spec.raw["content_area"], skill=spec.skill,
                    answer_format=spec.fmt)
        q = cart.item_to_question(item)
        ok, why = serve_gate.key_is_proved(q)
        if not ok:
            errors.append(f"key not proved by code on seed {seed}: {why}")
            break
        la = level_audit.audit_item(q)
        if la["n_ops"] < MIN_OPS and len(la["concepts"]) < 2:
            errors.append(f"seed {seed} is a drill: {la['n_ops']} distinct operations and {len(la['concepts'])} concept(s); "
                          f"need {MIN_OPS} operations or 2 concepts")
            break
        sh = _shingles(q.question)
        if sh and any(len(sh & s) / max(1, min(len(sh), len(s))) >= DUP_OVERLAP for s in stems):
            errors.append(f"seed {seed}: the stem is a near-duplicate of an existing question of this skill")
            break
        seen.append(q.question)
    if not errors and len(set(seen)) < max(10, n // 2):
        errors.append("too few different stems across seeds")
    return errors


# ---------------------------------------------------------------------- one target
def system_prompt(target: dict) -> str:
    cid = target["cartridge"]
    base = bank_gen.DRAFT_SYSTEM.format(exam=bank_gen.EXAM[cid], n_traps=bank_gen._n_traps(cid, target["answer_format"]),
                                        example=bank_gen._example())
    if target["mode"] == "twin":
        return base + TWIN_ADDENDUM.format(depth=DEPTH[cid])
    return base + HARDER_ADDENDUM.format(depth=DEPTH[cid], hint=SKILL_HINTS.get(target["skill"], "two concepts in one question"))


def run_harder_target(target: dict, carts: dict, drafter, confirmer, shapes: set, log, *, rounds: int = 3, seeds: int = 200,
                      stems: list[str] | None = None) -> dict:
    from prepzy_check import misconceptions as mc
    from prepzy_check.family_spec import spec_sha, verify
    cid, slug = target["cartridge"], target["name"]
    existing = _stems(carts[cid], target["skill"]) if stems is None else stems
    task = {k: target[k] for k in ("skill", "skill_name", "content_area", "answer_format", "avoid", "library", "must_include")}
    task.update(exam=bank_gen.EXAM[cid], topics=bank_gen.TOPICS[cid], band=bank_gen.BAND_TEXT[target["band"]])
    system = system_prompt(target)
    version = HARDER_VERSION if target["mode"] == "harder" else HARDER_VERSION + "-twin"
    feedback, last = "", None
    for rnd in range(rounds):
        payload, meta = drafter.ask("harder-draft", system, json.dumps({"task": task, "name_to_use": slug,
                                                                       "previous_errors": feedback}, ensure_ascii=False), version)
        if not payload or not isinstance(payload.get("spec"), dict):
            feedback = "Your reply had no 'spec' object."
            log({"target": slug, "round": rnd, "stage": "draft", "result": "no spec", "meta": meta})
            continue
        new, err = bank_gen._register(payload.get("new_misconceptions") or [])
        if err:
            feedback = err
            log({"target": slug, "round": rnd, "stage": "library", "result": "rejected", "errors": [err]})
            continue
        raw = dict(payload["spec"], name=slug, cartridge=cid, skill=target["skill"], answer_format=target["answer_format"])
        raw["traps"] = [t for t in raw.get("traps", []) if isinstance(t, dict)]
        used = {t.get("misconception") for t in raw["traps"]}
        new = [n for n in new if n["id"] in used]
        missing = set(target["must_include"]) - used
        if missing:
            feedback = f"Traps must include every must_include misconception: missing {sorted(missing)}."
            log({"target": slug, "round": rnd, "stage": "draft", "result": "missing traps", "meta": meta})
            continue
        report = verify(raw, carts, seeds=seeds, existing_shapes=shapes, bank={"band": target["band"]})
        last = report
        errs = list(report["errors"])
        if report["ok"]:
            errs += extra_gates(raw, carts, existing)
        if errs:
            feedback = "Code verification failed: " + " | ".join(errs)[:1500]
            log({"target": slug, "round": rnd, "stage": "verify", "result": "rejected", "errors": errs, "meta": meta})
            last = {"errors": errs}
            continue
        new_ids = {n["id"] for n in new}
        named = [{"id": m, "name": mc.LIBRARY[m].name, "why": mc.LIBRARY[m].why} for m in sorted(used - new_ids)]
        c_user = json.dumps({"exam": bank_gen.EXAM[cid], "band": bank_gen.BAND_TEXT[target["band"]],
                             "library_misconceptions_used": named, "new_misconceptions (proposed; not yet in the library)": new,
                             "library": target["library"], "spec": raw, "samples": report["samples"], "avoid": target["avoid"]},
                            ensure_ascii=False, default=str)
        verdict, cmeta = confirmer.ask("harder-confirm", bank_gen.CONFIRM_SYSTEM, c_user, HARDER_CONFIRM_VERSION)
        v = verdict or {}
        judged = v.get("traps") or []
        judged_new = {x.get("id"): x.get("genuine") for x in v.get("new_misconceptions") or [] if isinstance(x, dict)}
        agree = (v.get("agree") is True and v.get("one_defensible_answer") is True and v.get("exam_level") is True
                 and v.get("band_ok") is True and v.get("original") is True
                 and not [i for i in v.get("issues") or [] if str(i).strip()]
                 and len(judged) >= len(used) and all(isinstance(t, dict) and t.get("matches") is True for t in judged)
                 and all(judged_new.get(n["id"]) is True for n in new))
        if not agree:
            feedback = "An independent reviewer disagreed: " + json.dumps(v or {"error": "no reply"})[:1500]
            log({"target": slug, "round": rnd, "stage": "confirm", "result": "rejected", "verdict": v, "meta": cmeta})
            continue
        raw["content_area"] = target["content_area"]
        raw["provenance"] = {"source": "model-generated, code-verified", "role": "bank" if target["mode"] == "harder" else "transfer",
                             "mode": target["mode"], "exam": cid, "band": target["band"], "drafter": drafter.model,
                             "drafter_snapshot": meta.get("snapshot"), "confirmer": confirmer.model,
                             "confirmer_snapshot": cmeta.get("snapshot"), "confirmation_independent": True,
                             "prompt_version": version, "confirm_version": HARDER_CONFIRM_VERSION, "verified_seeds": seeds,
                             "measured_bands": report.get("bands"), "key_proved_by": "serve_gate.key_is_proved",
                             "created": datetime.now(timezone.utc).date().isoformat()}
        if target["mode"] == "twin":
            raw["provenance"].update(transfer_for=sorted(target["must_include"]), differs_from=target.get("differs_from"))
        raw["provenance"]["spec_sha256"] = spec_sha(raw)
        lib_rows = []
        for n in new:
            row = dict(n)
            from prepzy_check.misconceptions import generated_entry_sha
            row["provenance"] = {"proposer": drafter.model, "confirmer": confirmer.model, "confirmation_independent": True,
                                 "family": slug, "created": raw["provenance"]["created"]}
            row["provenance"]["entry_sha256"] = generated_entry_sha(row)
            lib_rows.append(row)
        shapes.update(report.get("shapes", []))
        log({"target": slug, "round": rnd, "stage": "accept", "result": "accepted", "meta": meta, "confirm": cmeta})
        return {"ok": True, "spec": raw, "library": lib_rows, "mode": target["mode"]}
    return {"ok": False, "slug": slug, "last_errors": (last or {}).get("errors")}


def save_result(r: dict, cartridge: str) -> None:
    if r["mode"] == "twin":
        family_gen.save(cartridge, [r["spec"]])
        if r["library"]:
            _save_library(r["library"])
    else:
        bank_gen.save(cartridge, r["spec"], r["library"])


def _save_library(rows: list[dict]) -> None:
    path = bank_gen.LIBRARY_PATH
    lib = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"misconceptions": []}
    ids = {m["id"] for m in lib["misconceptions"]}
    lib["misconceptions"] += [m for m in rows if m["id"] not in ids]
    bank_gen._write_json(path, lib)


# ---------------------------------------------------------------------- planning and the CLI
def estimate(targets: list[dict], drafter_model: str, confirmer_model: str, rounds: int) -> dict:
    """Expected and worst-case USD at the list prices (an unlisted model is priced at the dearest list price)."""
    dp, cp = family_gen.price_of(drafter_model), family_gen.price_of(confirmer_model)
    M = Decimal(1_000_000)
    exp_d = (Decimal(5000) * dp[0] + Decimal(5000) * dp[1]) / M          # one draft: ~5k in, ~5k out (reasoning included)
    exp_c = (Decimal(4000) * cp[0] + Decimal(900) * cp[1]) / M
    worst_d = (Decimal(7000) * dp[0] + Decimal(family_gen.max_out_of(drafter_model)) * dp[1]) / M
    worst_c = (Decimal(6000) * cp[0] + Decimal(family_gen.max_out_of(confirmer_model)) * cp[1]) / M
    n = len(targets)
    return {"expected_usd": str((n * Decimal("1.8") * (exp_d + exp_c)).quantize(Decimal("0.01"))),
            "worst_case_usd": str((n * rounds * (worst_d + worst_c)).quantize(Decimal("0.01")))}


def model_problems(*models: str) -> list[str]:
    from prepzy_check.ai_cost import pinned_problem
    return [f"{m}: {p}" for m in models if (p := pinned_problem(m))]


def main(a) -> int:
    from prepzy_check.cartridge import load_all
    cids = a.cartridge or list(EXAMS)
    if a.twins and not a.harder and not a.cartridge:
        cids = ["sat_math"]
    bad = [c for c in cids if c not in (EXAMS + ("sat_math",))]
    if bad or (a.harder and any(c not in EXAMS for c in cids)):
        print(json.dumps({"refused": f"--harder works on {list(EXAMS)}; got {cids}"}))
        return 2
    if a.drafter_model == a.confirmer_model:
        print(json.dumps({"refused": "the drafter and the confirmer must be different models"}))
        return 2
    carts = load_all(str(ROOT / "cartridges"), include_unserved=True)
    targets: list[dict] = []
    if a.harder:
        targets += harder_targets(carts, cids, a.per_skill)
    if a.twins:
        targets += twin_targets(carts, cids)
    done = set()
    for cid in cids:
        for p in (bank_gen.BANK_DIR / f"{cid}.json", family_gen_dir() / f"{cid}.json"):
            if p.exists():
                done |= {f["name"] for f in json.loads(p.read_text(encoding="utf-8"))["families"]}
    targets = [t for t in targets if t["name"] not in done][:a.limit]
    problems = model_problems(a.drafter_model, a.confirmer_model)
    plan = {"mode": [m for m, on in (("harder", a.harder), ("twins", a.twins)) if on], "targets": len(targets),
            "by_cartridge": {c: sum(1 for t in targets if t["cartridge"] == c) for c in cids},
            "drafter": a.drafter_model, "confirmer": a.confirmer_model, "rounds": a.rounds, "cap_usd": str(a.cap_usd),
            "model_problems": problems, **estimate(targets, a.drafter_model, a.confirmer_model, a.rounds)}
    if a.dry_run:
        print(json.dumps(plan, indent=1))
        return 0
    if problems:
        print(json.dumps({"refused": problems, "hint": "set PREPZY_UNPINNED_MODEL_ALLOW=<model> to accept an undated id"}))
        return 2
    if not os.environ.get("OPENAI_API_KEY"):
        print(json.dumps({"refused": "OPENAI_API_KEY is not set in the environment"}))
        return 2
    REPORTS.mkdir(parents=True, exist_ok=True)
    before = session_spend()
    if a.session_cap_usd is not None and before >= a.session_cap_usd:
        print(json.dumps({"refused": f"session cap {a.session_cap_usd} USD reached ({before})"}))
        return 2
    cap = a.cap_usd if a.session_cap_usd is None else min(a.cap_usd, a.session_cap_usd - before)
    spend = Spend(cap, REPORTS / "spend.jsonl")
    effort = None if a.effort == "none" else a.effort
    drafter = Client(a.drafter_model, spend, REPORTS / "cache", effort=effort)
    confirmer = Client(a.confirmer_model, spend, REPORTS / "cache")
    shapes = family_gen.existing_shapes_for(carts)
    lock = threading.Lock()

    def log(entry):
        with lock, (REPORTS / "decisions.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**entry, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, default=str) + "\n")

    def one(t):
        try:
            return t, run_harder_target(t, carts, drafter, confirmer, shapes, log, rounds=a.rounds)
        except BudgetExceeded as exc:
            return t, {"ok": False, "budget": str(exc)}
    results = []
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for t, r in pool.map(one, targets):
            results.append((t, r))
            if r.get("ok"):
                save_result(r, t["cartridge"])
    summary = {**plan, "accepted": sum(1 for _, r in results if r.get("ok")),
               "rejected": [r.get("slug") or t["name"] for t, r in results if not r.get("ok")],
               "stopped_by_cap": sum(1 for _, r in results if r.get("budget")),
               "spend_usd": str(spend.spent.quantize(Decimal("0.0001"))),
               "next": "python -m prepzy_check.bank_gen --materialise   (harder families); tests per file afterwards"}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (REPORTS / f"harder-{stamp}.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=1, default=str))
    return 0


def family_gen_dir():
    from prepzy_check.family_spec import FAMILIES_DIR
    return FAMILIES_DIR
