"""Content and quality tools.

    python -m prepzy_check.tools generate  --per-template 50 --seed 7     # write template items
    python -m prepzy_check.tools benchmark --per-template 60               # synthetic baseline
    python -m prepzy_check.tools benchmark --cases labelled.jsonl          # your labelled cases
    python -m prepzy_check.tools provenance --items adapted.jsonl --sources sources.jsonl
    python -m prepzy_check.tools review --exam gre_quant [--list | --approve ID | --reject ID --reason ...]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from prepzy_check import benchmark
from prepzy_check.cartridge import load_all
from prepzy_check.provenance import check_item
from prepzy_check.templates import generate

ROOT = Path(__file__).resolve().parents[2]



def _relevel(folder: Path) -> int:
    """Re-assign tertile difficulty across a template cartridge's bank and generated files.
    Only lines whose level changes are rewritten (byte-for-byte otherwise), so diffs stay
    reviewable."""
    import re
    from prepzy_check.difficulty import assign_levels
    # builder-owned files (content_v15 writes v15.jsonl with its own levels; a test rebuilds and compares it)
    builder_owned = {"v15.jsonl"}
    paths = [folder / "questions.jsonl", *sorted(p for p in (folder / "generated").glob("*.jsonl")
                                                 if p.name not in builder_owned),
             *sorted((folder / "imported").glob("*.jsonl"))]
    lines = {p: p.read_text(encoding="utf-8").splitlines() for p in paths if p.exists()}
    rows = {p: [(i, json.loads(x)) for i, x in enumerate(ls) if x.strip()]
            for p, ls in lines.items()}
    before = {p: [r.get("difficulty") for _, r in rs] for p, rs in rows.items()}
    n = assign_levels([r for rs in rows.values() for _, r in rs], overwrite=True)
    pattern = re.compile(r'"difficulty":\s*(null|"[a-z]*")')
    for p, rs in rows.items():
        changed = False
        for (i, r), old in zip(rs, before[p]):
            if r["difficulty"] == old:
                continue
            line = lines[p][i]
            new = json.dumps(r["difficulty"])
            if pattern.search(line):
                line = pattern.sub(lambda m: m.group(0).split(":")[0] + ": " + new, line, count=1)
            else:
                line = line.rstrip()[:-1].rstrip() + f', "difficulty": {new}}}'
            assert json.loads(line)["difficulty"] == r["difficulty"]
            lines[p][i] = line
            changed = True
        if changed:
            p.write_text("\n".join(lines[p]) + "\n", encoding="utf-8")
    return n

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("command", choices=["generate", "repair-choices", "build-v15", "benchmark", "provenance", "content-audit", "release-audit",
                             "difficulty", "draft-english", "import-dataset", "review", "auto-review", "auto-review-challenge",
                             "auto-review-reaudit", "learning-reconcile", "level-audit", "level-sample", "level-compare"])
    ap.add_argument("--cartridges", default=str(ROOT / "cartridges"))
    ap.add_argument("--per-template", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--cases", help="labelled cases JSONL (benchmark)")
    ap.add_argument("--out", help="write the report (.md) and data (.json) here")
    ap.add_argument("--items", help="items JSONL (provenance)")
    ap.add_argument("--sources", help="sources JSONL {id, text, choices} (provenance)")
    ap.add_argument("--dataset", help="import-dataset: register id (datasets.REGISTER); gsm8k is retired and "
                                      "refused for exam banks (owner decision D2)")
    ap.add_argument("--source", help="import-dataset: local path of the downloaded file")
    ap.add_argument("--limit", type=int, help="import-dataset: max verified items; auto-review: max items")
    ap.add_argument("--workers", type=int, default=8, help="auto-review: parallel model translations")
    ap.add_argument("--cache", help="auto-review: translation cache file (default .data/auto_review/<exam>.json)")
    ap.add_argument("--dry-run", action="store_true", help="auto-review-reaudit: report only, withdraw nothing")
    ap.add_argument("--exam", choices=None, help="target English passage cartridge")
    ap.add_argument("--count", type=int, default=1, help="number of original passages to draft (1-10)")
    ap.add_argument("--list", action="store_true", help="review: list the queue with code verdicts")
    ap.add_argument("--approve", metavar="ID", help="review: approve an item (code re-verifies it)")
    ap.add_argument("--reject", metavar="ID", help="review: reject an item (needs --reason)")
    ap.add_argument("--reason", help="review: why the item is rejected")
    ap.add_argument("--human-verified", action="store_true",
                    help="review: approve an item code cannot verify, after checking its key yourself")
    ap.add_argument("--reviewer", help="review: reviewer name (default: PREPZY_REVIEWER or the OS user)")
    ap.add_argument("--skill", help="review: skill to file an approved item under")
    ap.add_argument("--judge2", help="level-compare: second judge, a reviewer folder name under reviews/ or a JSON file")
    ap.add_argument("--fill", action="store_true", help="level-compare: write key_right (by code) into the reviewer's files")
    ap.add_argument("--write-doc", action="store_true", help="level-compare: write the Independent audit section of docs/60_LEVEL_AUDIT.md")
    ap.add_argument("--force", action="store_true", help="replace an existing output file only after validation")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    # the benchmark measures against the hand-written bank only, so generated items count as
    # unseen questions in the off-bank slice
    cartridges = load_all(a.cartridges, include_generated=a.command != "benchmark", include_unserved=True)

    if a.command == "review":
        from prepzy_check import review
        return review.run(a, cartridges, relevel=_relevel)

    if a.command == "learning-reconcile":
        # replay practice/mock attempts whose learning event was lost to an interrupted request (idempotent;
        # run from the daily scheduler; docs/learning-engine/01_CURRENT_ARCHITECTURE.md finding E3)
        from prepzy_check.db import Store
        from prepzy_check.learning import Learning
        out = Learning(Store(), load_all(a.cartridges, include_unserved=True)).reconcile(limit=a.limit or 5000)
        print(json.dumps(out))
        return 0

    if a.command in ("auto-review", "auto-review-challenge", "auto-review-reaudit"):
        # the app reviews its own queue: code verifies (model translation only), no human step (auto_review.py)
        from prepzy_check import ai_cost, auto_review
        if not a.exam:
            ap.error(f"{a.command} needs --exam")
        llm = ai_cost.provider_from_env()
        # The confirmation pass. Default: the same provider and model at more reasoning effort
        # (PREPZY_REVIEW_CONFIRM_EFFORT, default high) - a diversity check, not an independent reader.
        # PREPZY_REVIEW_CONFIRM_PROVIDER / PREPZY_REVIEW_CONFIRM_MODEL select a separate model; provenance records
        # which readers ran and whether they were independent.
        confirm_env = dict(os.environ, PREPZY_LLM_REASONING_EFFORT=os.environ.get("PREPZY_REVIEW_CONFIRM_EFFORT", "high"))
        if os.environ.get("PREPZY_REVIEW_CONFIRM_PROVIDER"):
            confirm_env["PREPZY_LLM"] = os.environ["PREPZY_REVIEW_CONFIRM_PROVIDER"]
        if os.environ.get("PREPZY_REVIEW_CONFIRM_MODEL"):
            confirm_env["PREPZY_LLM_MODEL"] = os.environ["PREPZY_REVIEW_CONFIRM_MODEL"]
        llm2 = ai_cost.provider_from_env(confirm_env) if llm is not None else None
        cache = Path(a.cache) if a.cache else Path(".data") / "auto_review" / f"{a.exam}.json"
        translate = auto_review.Translator(llm, cache) if llm is not None else None
        confirm = (auto_review.Translator(llm2, cache.with_name(cache.stem + ".confirm.json"), role="confirmation")
                   if llm2 is not None else None)
        if a.command == "auto-review-challenge":
            out = auto_review.challenge(a.cartridges, a.exam, translate=translate, confirm=confirm,
                                        workers=a.workers, limit=a.limit)
            print(json.dumps(out))
            return 0
        if a.command == "auto-review-reaudit":
            out = auto_review.reaudit(a.cartridges, a.exam, translate=translate, confirm=confirm,
                                      workers=a.workers, relevel=_relevel, dry_run=a.dry_run)
            print(json.dumps({"exam": a.exam, **out}))
            return 0
        cart = load_all(a.cartridges, include_generated=False, include_unserved=True)[a.exam]
        stats = auto_review.run(a.cartridges, a.exam, cart, translate=translate, confirm=confirm, workers=a.workers,
                                relevel=_relevel, limit=a.limit)
        print(json.dumps({"exam": a.exam, "model_translation": llm is not None, **stats}))
        return 0

    if a.command == "import-dataset":
        # licence-gated import of a public dataset (datasets.py); verified items are written to
        # cartridges/<exam>/imported/, unverified ones to cartridges/<exam>/review/ (never served)
        from prepzy_check import datasets as ds
        if not a.dataset or not a.source or not a.exam:
            ap.error("import-dataset needs --dataset, --source (local file) and --exam")
        cart = load_all(a.cartridges, include_generated=False, include_unserved=True)[a.exam]
        if a.dataset == "gsm8k":
            fmt = next(f for f in ("numeric_entry", "student_produced_response")
                       if f in cart.answer_formats)
            items, stats = ds.import_gsm8k(a.source, a.exam, cart.skills, fmt, a.limit)
            for it in items:
                cart.item_to_question(it)            # validate against the cartridge
            folder = Path(a.cartridges) / a.exam / "imported"
        elif a.dataset == "crmq":
            from prepzy_check.offbank import suggest_skill
            items, stats = ds.import_crmq(a.source, a.exam, cart.skills, lambda q: suggest_skill(q, cart))
            folder = Path(a.cartridges) / a.exam / "review"
        elif a.dataset == "aqua_rat":
            items, stats = ds.import_aqua(a.source, a.exam)
            folder = Path(a.cartridges) / a.exam / "review"
        else:
            ds.gate(a.dataset)
            ap.error(f"no importer for {a.dataset} yet")
        folder.mkdir(exist_ok=True)
        path = folder / f"{a.dataset}.jsonl"
        path.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items),
                        encoding="utf-8")
        if folder.name == "imported":
            _relevel(Path(a.cartridges) / a.exam)   # served items need relative difficulty
        print(f"{a.dataset} -> {path}: {stats}")
        return 0

    if a.command == "draft-english":
        if not a.exam or not a.out:
            ap.error("draft-english requires --exam and --out; content is never written to an implicit path")
        if a.count < 1 or a.count > 10:
            ap.error("--count must be between 1 and 10")
        output_path = Path(a.out)
        if output_path.exists() and not a.force:
            ap.error(f"{output_path} already exists; choose a new path or pass --force")
        from engine.providers.http import from_env
        from prepzy_check.english_content import draft_passage_items
        try:
            provider = from_env()
            if provider is None:
                raise ValueError("configure PREPZY_LLM, PREPZY_LLM_MODEL and the matching API key")
            # v0.19.1: the command line is metered like the app (same database, global caps, ai_spend),
            # under the feature "content_drafting"
            from prepzy_check import ai_cost
            from prepzy_check.db import Store
            _ledger = ai_cost.AICost(Store())
            provider = ai_cost.metered(provider, _ledger)
            _scope = _ledger.attribute(None, "content_drafting")
            _scope.__enter__()
            existing = cartridges[a.exam]
            start_index = len([q for q in existing.questions.values()
                               if q.stimulus and q.stimulus.get("type") == "passage"])
            items = draft_passage_items(provider, exam=a.exam, count=a.count,
                                        start_index=start_index)
            seen_ids = set(existing.questions)
            seen_text = {" ".join(q.question.casefold().split()) for q in existing.questions.values()}
            for item in items:
                if item["id"] in seen_ids:
                    raise ValueError("generated item id collides with an existing bank id")
                if " ".join(item["question"].casefold().split()) in seen_text:
                    raise ValueError("generated item duplicates an existing question stem")
                cartridge_question = existing.item_to_question(item)
                verdict = check_item(item)
                if not verdict.allowed:
                    raise ValueError("provenance gate rejected an original-author item: "
                                     + "; ".join(verdict.reasons))
                # The in-memory load validator and provenance gate both pass before file IO.
                seen_ids.add(cartridge_question.id)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            temp_path = output_path.with_suffix(output_path.suffix + ".tmp")
            payload = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n"
                              for item in items)
            temp_path.write_text(payload, encoding="utf-8")
            temp_path.replace(output_path)
            print(f"validated {len(items)} original {a.exam} passage items -> {output_path} "
                  f"({provider.name}/{provider.model}); no student data was sent")
            return 0
        except Exception as exc:
            print(f"draft-english stopped; no validated output was published: {exc}", file=sys.stderr)
            return 1

    if a.command == "difficulty":
        # difficulty relative to the other items of the same skill (difficulty.assign_levels).
        # Only cartridges built from code templates: English banks carry authored difficulty,
        # which the structural prior does not model and must not overwrite.
        from prepzy_check.templates import TEMPLATES
        for cid in sorted({t.cartridge for t in TEMPLATES}):
            n = _relevel(Path(a.cartridges) / cid)
            print(f"{cid}: difficulty set on {n} items")
        return 0

    if a.command == "build-v15":
        from prepzy_check.content_v15 import write
        for cid, n in write().items():
            print(f"{cid}: {n} v15 items")
        return 0

    if a.command == "repair-choices":
        # v0.15: stored template items whose traps and fillers collapsed onto each other carry
        # fewer options than the real exam and were excluded from mocks; top them up in place.
        from prepzy_check.mocks import CHOICES
        from prepzy_check.templates import top_up_choices
        for cid, want in CHOICES.items():
            for path in sorted(Path(a.cartridges, cid, "generated").glob("*.jsonl")):
                lines = path.read_text(encoding="utf-8").splitlines()
                fixed = 0
                for i, line in enumerate(lines):
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    n = want.get(row.get("answer_format"))
                    if n and top_up_choices(row, n):
                        cartridges[cid].item_to_question(row)          # validate before writing
                        lines[i] = json.dumps(row)
                        fixed += 1
                if fixed:
                    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    print(f"{cid}: {fixed} items topped up -> {path}")
        return 0

    if a.command == "generate":
        from prepzy_check.cartridge import _normalise
        items, _ = generate(per_template=a.per_template, seed=a.seed)
        # Questions already used elsewhere: hand-written, imported, and OTHER seed files. The
        # file about to be rewritten must not count against itself (v0.10 bug: re-running a
        # seed skipped every existing item, then overwrote the file with what was left).
        hand = load_all(a.cartridges, include_generated=False, include_unserved=True)
        taken = {cid: {_normalise(q.question) for q in c.questions.values()}
                 for cid, c in hand.items()}
        for cid in taken:
            for extra in [*Path(a.cartridges, cid, "imported").glob("*.jsonl"),
                          *(p for p in Path(a.cartridges, cid, "generated").glob("*.jsonl")
                            if p.name != f"seed{a.seed}.jsonl")]:
                for line in extra.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        taken[cid].add(_normalise(json.loads(line)["question"]))
        by_cart: dict[str, list[dict]] = {}
        for item in items:
            cart = item["template"].split(":")[0]
            if _normalise(item["question"]) in taken[cart]:
                continue                      # never duplicate a hand-written bank question
            taken[cart].add(_normalise(item["question"]))
            cartridges[cart].item_to_question(item)        # validate before writing
            by_cart.setdefault(cart, []).append(item)
        for cart, rows in by_cart.items():
            folder = Path(a.cartridges) / cart / "generated"
            folder.mkdir(exist_ok=True)
            path = folder / f"seed{a.seed}.jsonl"
            # merge by id: a re-run (even with a smaller --per-template) never deletes items
            merged = {}
            if path.exists():
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        row = json.loads(line)
                        merged[row["id"]] = row
            # an older id whose question text the generator now yields under a different id
            # would otherwise be served twice (the exact-text lookup needs unique stems)
            fresh_ids = {x["id"] for x in rows}
            fresh = {_normalise(r["question"]) for r in rows}
            merged = {i: r for i, r in merged.items()
                      if i in fresh_ids or _normalise(r["question"]) not in fresh}
            for r in rows:
                merged[r["id"]] = r
            rows = list(merged.values())
            path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            # New items must be levelled against the whole skill, not left to whatever level
            # they were born with (v0.12 bug: merged items left ACT linear equations with no
            # hard items, so adaptive practice could not stretch a strong student).
            _relevel(Path(a.cartridges) / cart)
            print(f"{cart}: {len(rows)} items -> {path}")
        return 0

    if a.command == "benchmark":
        cases = (benchmark.load_cases(a.cases) if a.cases
                 else benchmark.synthetic(cartridges, a.per_template, a.seed))
        text, data = benchmark.report(benchmark.run(cartridges, cases))
        print(text)
        if a.out:
            Path(a.out).with_suffix(".md").write_text(text, encoding="utf-8")
            Path(a.out).with_suffix(".json").write_text(json.dumps(data, indent=1),
                                                        encoding="utf-8")
        # CI must observe a failed statistical/quality gate as a non-zero exit. A report
        # full of FAIL rows must never be mistaken for a successful benchmark command.
        return 1 if any(not row.get("gate", False) for row in data.values()) else 0


    if a.command == "level-sample":
        from prepzy_check import level_sample
        out = Path(a.out) if a.out else ROOT / "reports" / "level_audit" / "independent"
        result = level_sample.draw(cartridges, a.seed)
        try:
            level_sample.write(result, out, force=a.force)
        except FileExistsError as exc:
            print(exc)
            return 1
        for cid, c in level_sample.composition(result["rows"]).items():
            print(f"{cid}: {c['items']} items, QC {c['qc']}, origins {c['by_origin']}, difficulty {c['by_difficulty']}")
        return 0

    if a.command == "level-compare":
        from prepzy_check import level_compare as lc
        base = Path(a.out) if a.out else ROOT / "reports" / "level_audit" / "independent"
        key_doc = json.loads((base / "sample_key.json").read_text(encoding="utf-8"))
        key = lc.load_key(base / "sample_key.json")
        mix = lc.difficulty_mix(cartridges)

        def _where(name):
            return Path(name) if Path(name).exists() else base / "reviews" / name
        primary = a.reviewer
        if primary is None:
            found = sorted(p.name for p in (base / "reviews").glob("*") if p.is_dir()) if (base / "reviews").exists() else []
            primary = found[0] if found else None
        result = None
        if primary:
            if a.fill:
                print("key_right filled:", lc.fill_key_right(_where(primary), key))
            second = lc.load_reviews(_where(a.judge2)) if a.judge2 else None
            result = lc.compare(key, lc.load_reviews(_where(primary)), second)
            (base / "results.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        section = lc.render_section(key_doc, mix, result, primary or "", a.judge2 or "")
        if a.write_doc:
            lc.write_section(ROOT / "docs" / "60_LEVEL_AUDIT.md", section)
        print(section)
        return 0

    if a.command == "level-audit":
        from prepzy_check import level_audit
        report = level_audit.run(cartridges)
        level_audit.write(report, ROOT / "reports" / "level_audit")
        for cid, e in report["exams"].items():
            print(f"{cid}: items={e['items']} below_exam_level={e['below_exam_level']} ({e['below_share']:.0%}) "
                  f"hard_single_step={e['hard_single_step']} mapped_options={e['mapped_share']}")
        return 0 if all(e["passes_threshold"] and not e["hard_single_step"] for e in report["exams"].values()) else 1

    if a.command == "content-audit":
        from prepzy_check.content_audit import audit_all
        results = audit_all(cartridges.values())
        bad = 0
        for cid, result in results.items():
            bad += len(result.errors)
            print(f"{cid}: checked={result.checked} errors={len(result.errors)} warnings={len(result.warnings)}")
            for issue in [*result.errors, *result.warnings]:
                print(f"  {issue.severity.upper()} {issue.code}: {issue.question_id}: {issue.message}")
        return 1 if bad else 0

    if a.command == "release-audit":
        from prepzy_check.release_audit import audit_cartridge_release
        import dataclasses
        bad = 0
        report = {}
        for cid, cartridge in cartridges.items():
            result = audit_cartridge_release(cartridge, per_template=a.per_template, seed=a.seed)
            report[cid] = dataclasses.asdict(result)
            print(f"{cid}: content_errors={result.content_errors} benchmark_cases={result.benchmark_cases} production_gate={result.production_passed}")
            for reason in result.production_reasons:
                print(f"  FAIL {reason}")
            bad += not result.passed
        if a.out:
            Path(a.out).with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return 1 if bad else 0

    sources = {}
    if a.sources:
        for line in Path(a.sources).read_text(encoding="utf-8").splitlines():
            if line.strip():
                s = json.loads(line)
                sources[s["id"]] = s
    bad = 0
    for line in Path(a.items).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        src = sources.get((item.get("provenance") or {}).get("source_id"), {})
        v = check_item(item, src.get("text"), src.get("choices"))
        bad += not v.allowed
        print(f"{'OK  ' if v.allowed else 'FAIL'} {item.get('id')}: {'; '.join(v.reasons)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
