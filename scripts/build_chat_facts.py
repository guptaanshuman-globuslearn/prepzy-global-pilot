#!/usr/bin/env python3
"""Generate web/chat_facts.json, the facts registry the marketing chat answers from (Round 4 brief 4.4d, D16).

    PYTHONPATH=src python scripts/build_chat_facts.py          # write the file
    PYTHONPATH=src python scripts/build_chat_facts.py --check  # exit 1 if the committed file differs

Every fact is copied from the site's own sources, the ones scripts/build_site.py renders into the public pages: the FAQ
(with its tokens filled from the plans and the benchmark report), the fact sheet rows, what Prepzy does not claim and
the lead paragraph of each exam hub. Nothing is written by hand here, so the chat can never say something the pages do
not. Each fact carries the page it is published on, which the chat shows as the source.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "chat_facts.json"


def _site():
    spec = importlib.util.spec_from_file_location("build_site_for_chat", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def _subject(text: str) -> str:
    """'It does not ...' read on its own: name the subject."""
    if text.startswith("Its "):
        return "Prepzy's " + text[4:]
    if text.startswith("It "):
        return "Prepzy " + text[3:]
    return text


def build() -> dict:
    B = _site()
    C = B.C
    facts = []
    for i, (q, a) in enumerate(B.FAQ, 1):
        facts.append({"id": f"faq-{i:02d}", "kind": "faq", "page": f"{C.HOME_PATH}#faq", "title": q, "text": a})
    for title, text in B.fact_rows():
        facts.append({"id": f"fact-{_slug(title)}", "kind": "fact", "page": C.FACTS_PATH, "title": title, "text": text})
    for i, text in enumerate(C.NOT_CLAIMED, 1):
        facts.append({"id": f"claim-{i}", "kind": "not_claimed", "page": C.FACTS_PATH,
                      "title": "What Prepzy does not claim", "text": _subject(text)})
    for slug in C.EXAM_SLUGS:
        e = C.EXAMS[slug]
        lead = re.sub(r"\{n:[a-z_]+\}", "", e["lead"])
        facts.append({"id": f"exam-{slug}", "kind": "exam", "page": f"/exams/{slug}",
                      "title": f"{e['name']}: what Prepzy covers", "text": lead})
    return {"version": 1, "generated_by": "scripts/build_chat_facts.py",
            "sources": ["src/prepzy_check/site_content.py", "scripts/build_site.py"],
            "note": "Generated. Do not edit by hand: change the site content and rerun the script.",
            "facts": facts}


def main() -> int:
    text = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("ok" if ok else "stale: web/chat_facts.json")
        return 0 if ok else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(json.loads(text)['facts'])} facts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
