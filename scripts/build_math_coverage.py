"""Deterministic builder of cartridges/<exam>/generated/coverage2026.jsonl for SAT Math, GRE Quant and GMAT Quant.

Every maths skill with fewer than TARGET served items is topped up to TARGET with template items (keys and
traps computed by code, the same families the learning loop uses for twins), so adaptive practice, section
practice and mocks can draw on every skill of the syllabus. Items are spread across the skill's families,
never repeat a question already in the bank, and get easy/medium/hard levels within the new set.

    PYTHONPATH=src python scripts/build_math_coverage.py           # write the files
    PYTHONPATH=src python scripts/build_math_coverage.py --check   # exit 1 if a committed file differs
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check.cartridge import _normalise, load_all  # noqa: E402
from prepzy_check.difficulty import assign_levels  # noqa: E402
from prepzy_check.templates import TEMPLATES, _dedupe_traps  # noqa: E402
from prepzy_check.templates_v22_transfer import TRANSFER_ONLY  # noqa: E402  (kept for transfer checks)

MATH = ("sat_math", "gre_quant", "gmat_quant")
TARGET = 40
SEED = 2026
FILE = "coverage2026.jsonl"


def build() -> dict[str, str]:
    # Round 3: this 2026 top-up is computed against the bank as it was before the exam-level bank (exam2026.jsonl)
    # and the retirement overlay, so its items and ids stay stable; the overlay then retires the below-level ones.
    carts = load_all(str(ROOT / "cartridges"), apply_level=False)
    out: dict[str, str] = {}
    for cid in MATH:
        cart = carts[cid]
        path = ROOT / "cartridges" / cid / "generated" / FILE
        own = {json.loads(x)["id"] for x in path.read_text(encoding="utf-8").splitlines() if x.strip()} \
            if path.exists() else set()
        exam = ROOT / "cartridges" / cid / "generated" / "exam2026.jsonl"
        own |= {json.loads(x)["id"] for x in exam.read_text(encoding="utf-8").splitlines() if x.strip()} \
            if exam.exists() else set()
        served = {k: q for k, q in cart.questions.items() if k not in own}      # the bank without this file
        taken = {_normalise(q.question) for q in served.values()}
        items: list[dict] = []
        for skill in sorted(cart.skills):
            have = sum(1 for q in served.values() if q.skill == skill)
            fams = sorted((t for t in TEMPLATES if t.cartridge == cid and t.skill == skill
                           and t.name not in TRANSFER_ONLY and not t.name.startswith("g_")),
                          key=lambda t: t.name)
            need = TARGET - have
            if need <= 0 or not fams:
                continue
            rngs = {t.name: random.Random(f"{SEED}-{t.name}-{cid}") for t in fams}
            count = {t.name: 0 for t in fams}
            tries = 0
            while need > 0 and tries < 4000:
                t = fams[tries % len(fams)]
                tries += 1
                item, _ = t.build(rngs[t.name])
                _dedupe_traps(item)
                norm = _normalise(item["question"])
                if norm in taken:
                    continue
                taken.add(norm)
                count[t.name] += 1
                item.update(id=f"{cid.replace('_', '-')}-gen-{t.name}-{SEED}-{count[t.name]:04d}",
                            content_area=t.content_area, skill=t.skill, answer_format=t.answer_format,
                            template=f"{t.cartridge}:{t.name}",
                            provenance={"source": "original_template", "template": t.name, "seed": SEED})
                cart.item_to_question(item)                      # fail closed on any schema problem
                items.append(item)
                need -= 1
        assign_levels(items)
        out[f"cartridges/{cid}/generated/{FILE}"] = "".join(json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n"
                                                             for i in items)
    return out


def main() -> int:
    files = build()
    if "--check" in sys.argv:
        bad = [p for p, text in files.items() if (ROOT / p).read_text(encoding="utf-8") != text]
        print("differs: " + ", ".join(bad) if bad else "coverage files match the builder")
        return 1 if bad else 0
    for p, text in files.items():
        (ROOT / p).write_text(text, encoding="utf-8")
        print(p, text.count("\n"), "items")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
