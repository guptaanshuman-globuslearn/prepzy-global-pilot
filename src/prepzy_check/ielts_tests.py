"""IELTS full-length tests: authoring helpers, compiler and code-checked key validators.

A test (``ielts_src/*.py``) is plain data: parts, each with a script (Listening) or lettered
paragraphs (Reading), and question groups. ``compile_test`` turns it into one cartridge row per
question (the unit the mocks, practice and review already serve) and ``validate_row`` re-checks
every key from the row alone, so the same rules run at build time, in the content audit and in
the tests. Nothing here trusts the author's key:

* completion answers must be exact word-bounded spans of the script or passage, inside a cited
  span, and every accepted form must obey the instruction's word limit; accepted spelling and
  number variants are listed and checked;
* True/False/Yes/No keys are tied to cited spans (a contradiction pair for FALSE/NO, absent terms
  for NOT GIVEN);
* choice and matching keys cite a span plus a verbatim link phrase; every distractor carries a
  labelled flaw, mirrored one to one by a trap;
* a matching-information or headings key must cite text that lies inside the paragraph it names.

Original content only. Facts about the real exam used here (counts, task families) come from
content/exam_specs.json; the pauses and the word-limit wording are practice settings.
"""
from __future__ import annotations

import base64
import difflib
import re
import textwrap
from typing import Any
from xml.sax.saxutils import escape as xml_escape

CONTRACT = "ielts_v1"

# ---------------------------------------------------------------------------- text helpers


def norm(text: Any) -> str:
    t = str(text).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(t.casefold().split())


def has_span(blocks: list[str], span: str) -> bool:
    """True when `span` occurs verbatim (case and spacing ignored) inside a single block."""
    s = norm(span)
    return bool(s) and any(s in norm(b) for b in blocks)


def has_term(blocks: list[str], term: str) -> bool:
    """Word-bounded occurrence (so 'art' is not found inside 'party')."""
    t = norm(term)
    if not t:
        return False
    pat = re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)")
    return any(pat.search(norm(b)) for b in blocks)


_NUM = re.compile(r"^[£$€]?\d[\d.,:/-]*(%|st|nd|rd|th)?$", re.I)
_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
         "eighty": 80, "ninety": 90}


def words_to_int(text: str) -> int | None:
    total, cur, seen = 0, 0, False
    for tok in re.split(r"[\s-]+", norm(text)):
        if tok in ("and", ""):
            continue
        if tok in _WORDS:
            cur += _WORDS[tok]
        elif tok in _TENS:
            cur += _TENS[tok]
        elif tok == "hundred":
            cur = max(cur, 1) * 100
        elif tok == "thousand":
            total += max(cur, 1) * 1000
            cur = 0
        else:
            return None
        seen = True
    return total + cur if seen else None


def count_answer(answer: str) -> tuple[int, int]:
    """(words, numbers) of a typed answer; a hyphenated word is one word, a digit group is a number."""
    words = numbers = 0
    for tok in str(answer).split():
        if _NUM.match(tok):
            numbers += 1
        else:
            words += 1
    return words, numbers


def limit_text(words: int, number_ok: bool) -> str:
    if words == 1 and not number_ok:
        return "ONE WORD ONLY"
    name = {1: "ONE WORD", 2: "TWO WORDS", 3: "THREE WORDS"}[words]
    return f"NO MORE THAN {name}" + (" AND/OR A NUMBER" if number_ok else "")


def within_limit(answer: str, words: int, number_ok: bool) -> bool:
    w, n = count_answer(answer)
    return 0 < w + n and w <= words and n <= (1 if number_ok else 0)


# ---------------------------------------------------------------------------- figures (SVG)


def _svg_uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def render_plan(spec: dict) -> str:
    """A labelled plan or map from structured data. `places` with a `letter` are drawn as a box
    holding that letter (the answer options name them); a place with a `name` prints it."""
    w, h = spec.get("width", 560), spec.get("height", 340)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
         f'font-family="Arial, sans-serif"><rect width="{w}" height="{h}" fill="#ffffff"/>'
         f'<rect x="4" y="4" width="{w - 8}" height="{h - 8}" fill="none" stroke="#333" stroke-width="2"/>']
    for r in spec.get("roads", []):
        pts = " ".join(f"{x},{y}" for x, y in r["points"])
        o.append(f'<polyline points="{pts}" fill="none" stroke="#c9c9c9" stroke-width="{r.get("width", 16)}" '
                 f'stroke-linecap="round" stroke-linejoin="round"/>')
    for p in spec["places"]:
        x, y, bw, bh = p["x"], p["y"], p["w"], p["h"]
        fill = "#eef3fb" if p.get("letter") else "#f1f1f1"
        o.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" fill="{fill}" stroke="#333" stroke-width="1.5"/>')
        if p.get("letter"):
            o.append(f'<text x="{x + bw / 2}" y="{y + bh / 2 + 7}" font-size="20" font-weight="bold" '
                     f'text-anchor="middle" fill="#111">{xml_escape(p["letter"])}</text>')
        if p.get("name"):
            lines = textwrap.wrap(p["name"], max(6, int(bw / 7)))[:3]
            top = y + bh / 2 - (len(lines) - 1) * 7 + 4
            for i, ln in enumerate(lines):
                o.append(f'<text x="{x + bw / 2}" y="{top + i * 14}" font-size="12" text-anchor="middle" '
                         f'fill="#111">{xml_escape(ln)}</text>')
    for m in spec.get("marks", []):
        o.append(f'<text x="{m["x"]}" y="{m["y"]}" font-size="13" font-style="italic" fill="#222" '
                 f'text-anchor="{m.get("anchor", "middle")}">{xml_escape(m["text"])}</text>')
    o.append('<g transform="translate(%d,36)"><text x="0" y="-6" font-size="12" text-anchor="middle" '
             'fill="#111">N</text><path d="M0,0 L0,-4 M-5,-10 L0,-26 L5,-10 Z" fill="#111" stroke="#111"/></g>'
             % (w - 32))
    o.append("</svg>")
    return _svg_uri("".join(o))


def render_flow(title: str, boxes: list[str]) -> str:
    """A vertical flow chart; each box is text that may hold a '(n) ____' gap."""
    width, y, parts = 520, 44, []
    for i, b in enumerate(boxes):
        lines = textwrap.wrap(b, 52) or [""]
        bh = 16 + 18 * len(lines)
        parts.append(f'<rect x="30" y="{y}" width="{width - 60}" height="{bh}" rx="6" fill="#f4f7fb" '
                     f'stroke="#333" stroke-width="1.5"/>')
        for j, ln in enumerate(lines):
            parts.append(f'<text x="{width / 2}" y="{y + 22 + 18 * j}" font-size="14" text-anchor="middle" '
                         f'fill="#111">{xml_escape(ln)}</text>')
        y += bh
        if i < len(boxes) - 1:
            parts.append(f'<path d="M{width / 2},{y} L{width / 2},{y + 22} M{width / 2 - 6},{y + 15} '
                         f'L{width / 2},{y + 23} L{width / 2 + 6},{y + 15}" fill="none" stroke="#333" '
                         f'stroke-width="2"/>')
            y += 24
    total = y + 14
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {total}" width="{width}" '
           f'height="{total}" font-family="Arial, sans-serif"><rect width="{width}" height="{total}" '
           f'fill="#ffffff"/><text x="{width / 2}" y="26" font-size="16" font-weight="bold" '
           f'text-anchor="middle" fill="#111">{xml_escape(title)}</text>{"".join(parts)}</svg>')
    return _svg_uri(svg)


# ---------------------------------------------------------------------------- author helpers
# Items are small dicts; these constructors keep the content files short.

def I(n, answer, span, *, traps=(), aliases=(), variants=(), difficulty=None) -> dict:    # noqa: E741
    return {"n": n, "answer": answer, "span": span, "traps": list(traps), "aliases": list(aliases),
            "variants": list(variants), "difficulty": difficulty}


def T(answer, kind, why) -> dict:
    return {"answer": answer, "kind": kind, "why": why}


def M(n, stem, options, key, key_span, link, rationale, flaws, difficulty=None) -> dict:
    """Multiple choice. flaws: {letter: (type, note) or (type, note, span)}."""
    return {"n": n, "stem": stem, "options": options, "key": key, "span": key_span, "link": list(link),
            "rationale": rationale, "flaws": flaws, "difficulty": difficulty}


def X(n, stem, key, span, link, *, region=None, anchor=None, difficulty=None) -> dict:
    """One prompt of a matching group (options are shared by the group)."""
    return {"n": n, "stem": stem, "key": key, "span": span, "link": list(link), "region": region,
            "anchor": anchor, "difficulty": difficulty}


def TF(n, statement, relation, span, *, link=None, flip=None, topic=None, absent=None, difficulty=None) -> dict:
    """True/False/Not given (relation true|false|not_given; yes/no for Yes/No/Not given)."""
    return {"n": n, "statement": statement, "relation": relation, "span": span, "link": link,
            "flip": flip, "topic": topic, "absent": absent, "difficulty": difficulty}


def completion(family, layout, items, *, words, number_ok, instruction=None, title=None, figure=None,
               source="script", difficulty="auto") -> dict:
    return {"kind": "completion", "family": family, "layout": layout, "items": items, "words": words,
            "number_ok": number_ok, "title": title, "figure": figure, "source": source,
            "instruction": instruction, "difficulty": difficulty}


def choice_group(family, items, *, instruction, difficulty="auto") -> dict:
    return {"kind": "mc", "family": family, "items": items, "instruction": instruction,
            "difficulty": difficulty}


def matching_group(family, options, items, *, instruction, distractors=None, topics=None, figure=None,
                   difficulty="auto", title=None) -> dict:
    return {"kind": "matching", "family": family, "options": options, "items": items,
            "instruction": instruction, "distractors": distractors or {}, "topics": topics or {},
            "figure": figure, "difficulty": difficulty, "title": title}


def tf_group(family, items, *, instruction=None, difficulty="auto") -> dict:
    return {"kind": "tfng", "family": family, "items": items, "instruction": instruction,
            "difficulty": difficulty}


# ---------------------------------------------------------------------------- families

# family -> (skill id, task_type)
SKILLS = {
    "form_completion": ("ielts.listening.completion", "ielts_listening_form_completion"),
    "note_completion": ("ielts.listening.completion", "ielts_listening_note_completion"),
    "table_completion": ("ielts.listening.completion", "ielts_listening_table_completion"),
    "flowchart_completion": ("ielts.listening.completion", "ielts_listening_flowchart_completion"),
    "listening_sentence_completion": ("ielts.listening.sentence_completion", "ielts_listening_sentence_completion"),
    "listening_short_answer": ("ielts.listening.short_answer", "ielts_listening_short_answer"),
    "listening_multiple_choice": ("ielts.listening.multiple_choice", "ielts_listening_multiple_choice"),
    "listening_matching": ("ielts.listening.matching", "ielts_listening_matching"),
    "map_labelling": ("ielts.listening.map_labelling", "ielts_listening_map_labelling"),
    "tfng": ("ielts.reading.true_false_not_given", "ielts_true_false_not_given"),
    "ynng": ("ielts.reading.yes_no_not_given", "ielts_yes_no_not_given"),
    "headings": ("ielts.reading.matching_headings", "ielts_matching_headings"),
    "info": ("ielts.reading.matching_information", "ielts_matching_information"),
    "features": ("ielts.reading.matching_features", "ielts_matching_features"),
    "reading_multiple_choice": ("ielts.reading.multiple_choice", "ielts_multiple_choice"),
    "sentence_completion": ("ielts.reading.sentence_completion", "ielts_sentence_completion"),
    "summary_completion": ("ielts.reading.summary_completion", "ielts_summary_completion"),
    "diagram_labels": ("ielts.reading.diagram_labels", "ielts_diagram_label_completion"),
    "short_answer": ("ielts.reading.short_answer", "ielts_short_answer"),
}
LISTENING_SKILLS = {
    "ielts.listening.completion": "Listening: form, note, table and flow-chart completion",
    "ielts.listening.sentence_completion": "Listening: sentence completion",
    "ielts.listening.short_answer": "Listening: short-answer questions",
    "ielts.listening.multiple_choice": "Listening: multiple choice",
    "ielts.listening.matching": "Listening: matching",
    "ielts.listening.map_labelling": "Listening: plan, map and diagram labelling",
}
COMPLETION_FAMILIES = {"form_completion", "note_completion", "table_completion", "flowchart_completion",
                       "listening_sentence_completion", "listening_short_answer", "sentence_completion",
                       "summary_completion", "diagram_labels", "short_answer"}
# flaw / trap kind -> (error_type, misconception id)
KIND = {
    "mentioned_then_changed": ("strategy", "eng.ielts.listening.distractor_mentioned"),
    "paraphrase": ("concept", "eng.ielts.listening.paraphrase_missed"),
    "wrong_detail": ("misread", "eng.ielts.completion.wrong_detail"),
    "too_long": ("slip", "eng.ielts.completion.word_limit"),
    "spelling": ("slip", "eng.ielts.completion.spelling"),
    "direction_swap": ("misread", "eng.ielts.map.direction_confusion"),
    "detail_not_main": ("concept", "eng.ielts.headings.detail_not_main"),
    "attribution_swap": ("misread", "eng.ielts.features.attribution_swap"),
    "partial_match": ("strategy", "eng.ielts.mc.partial_match"),
    "belongs_elsewhere": ("strategy", "eng.ielts.matching.keyword_match"),
    "keyword_match": ("strategy", "eng.ielts.matching.keyword_match"),
    "contradicted": ("concept", "eng.reading.contradicted"),
    "unsupported": ("concept", "eng.reading.unsupported"),
    "too_broad": ("concept", "eng.reading.too_broad"),
    "too_narrow": ("concept", "eng.reading.too_narrow"),
    "wrong_scope": ("concept", "eng.reading.wrong_scope"),
    "not_given_confusion": ("concept", "eng.ielts.tfng.not_given_confusion"),
    "view_vs_fact": ("concept", "eng.ielts.ynng.view_vs_fact"),
}
NEEDS_SPAN = {"contradicted", "mentioned_then_changed", "belongs_elsewhere", "too_narrow", "wrong_scope",
              "direction_swap", "attribution_swap"}
CHOICE_FLAWS = {
    "listening_multiple_choice": {"mentioned_then_changed", "paraphrase", "partial_match", "unsupported",
                                  "contradicted", "wrong_scope", "too_broad", "too_narrow"},
    "reading_multiple_choice": {"partial_match", "unsupported", "contradicted", "wrong_scope", "too_broad",
                                "too_narrow"},
    "listening_matching": {"belongs_elsewhere", "unsupported", "keyword_match", "attribution_swap",
                           "mentioned_then_changed", "wrong_scope", "contradicted"},
    "map_labelling": {"direction_swap", "belongs_elsewhere", "mentioned_then_changed", "unsupported",
                      "wrong_scope"},
    "headings": {"detail_not_main", "belongs_elsewhere", "unsupported", "too_broad", "too_narrow",
                 "wrong_scope"},
    "info": {"keyword_match", "wrong_scope", "belongs_elsewhere", "unsupported"},
    "features": {"attribution_swap", "belongs_elsewhere", "unsupported", "keyword_match"},
}
EXAM = "IELTS"
GT_MODULE = "reading_gt"            # General Training Reading: content area "Reading", evidence.variant set
GT_SECTIONS = {1: (14, 550, 1000), 2: (13, 550, 1000), 3: (13, 650, 1000)}   # questions, min and max words
GT_TOTAL_WORDS = (2150, 2750)       # content/exam_specs.json ielts.reading.general
PROVENANCE = {"source": "original_author", "provider": "anthropic", "model": "claude",
              "method": "authored_for_this_bank_keys_checked_by_ielts_tests_validators"}


def paragraph_blocks(part: dict) -> list[tuple[str | None, str]]:
    return list(part["paragraphs"])


def passage_text(part: dict) -> str:
    return "\n\n".join(f"{lab}\n{txt}" if lab else txt for lab, txt in part["paragraphs"])


def script_turns(part: dict) -> list[dict]:
    return [{"speaker": s, "text": t} for s, t in part["turns"]]


# ---------------------------------------------------------------------------- compiler


def _blank(line: str, n: int) -> str:
    """The layout line with this question's gap shown and the other gaps shown as plain gaps."""
    def sub(m):
        return f"({m.group(1)}) ____"
    return re.sub(r"\{(\d+)\}", sub, line)


def _layout_text(layout: str) -> str:
    return _blank(layout, 0)


def _stem_for(layout: str, n: int) -> str:
    for line in layout.split("\n"):
        if "{%d}" % n in line:
            line = _blank(line, n).strip()
            return line if len(line) <= 170 else f"Complete gap ({n}) in the text shown. Gap ({n}) ____"
    raise ValueError(f"gap {{{n}}} is not in the layout")


def _row_base(test: dict, part: dict, pos: int, n: int, family: str, fmt: str, stem: str, *,
              difficulty: str) -> dict:
    skill, task = SKILLS[family]
    listening = test["module"] == "listening"
    return {
        "id": f"{test['id']}-q{n:02d}", "exam": EXAM, "content_area": "Listening" if listening else "Reading",
        "skill": skill, "task_type": task, "answer_format": fmt, "question": stem,
        "difficulty": difficulty, "set_id": f"{test['id']}-p{part['part']}", "set_pos": pos,
        "provenance": dict(PROVENANCE),
    }


def _stimulus(test: dict, part: dict, group: dict, n: int, instruction: str, task_text: str | None,
              figure: dict | None) -> dict:
    s: dict[str, Any] = {"title": part["title"], "instruction": instruction, "qn": n,
                         "test": test["id"], "part": part["part"]}
    if test["module"] == "listening":
        s.update(type="ielts_listening", turns=script_turns(part), voices=part.get("voices", {}),
                 audio_url=part.get("audio_url"), context=part.get("context", ""),
                 pre_read_seconds=part.get("pre_read_seconds", 30))
    else:
        s.update(type="ielts_reading", passage=passage_text(part))
    if task_text:
        s["task_text"] = task_text
    if figure:
        s["figure"] = figure
    return s


def _level(group: dict, it: dict, kinds: list[str] | None = None) -> str:
    """Difficulty: the item's own, else the group's, else a rule from what makes the item hard."""
    if it.get("difficulty"):
        return it["difficulty"]
    if group["difficulty"] != "auto":
        return group["difficulty"]
    k = group["kind"]
    if k == "completion":
        score = 2 if "mentioned_then_changed" in (kinds or []) else 0
        score += 1 if count_answer(it["answer"])[0] >= 2 else 0
        return "hard" if score >= 2 else "medium" if score == 1 else "easy"
    if k == "mc":
        ks = set(kinds or [])
        return "hard" if "mentioned_then_changed" in ks else \
            "medium" if ks & {"partial_match", "too_broad", "too_narrow", "wrong_scope"} else "easy"
    if k == "tfng":
        return {"not_given": "hard", "false": "medium", "no": "medium"}.get(it["relation"], "easy")
    return "medium"


def _flaws_to_traps(flaws: dict[str, dict]) -> list[dict]:
    out = []
    for letter, f in flaws.items():
        err, mid = KIND[f["type"]]
        out.append({"answer": letter, "error_type": err, "why": f["note"],
                    "corrected_step": f.get("fix") or "Re-read the cited span and compare it with this option.",
                    "misconception": mid})
    return out


def compile_test(test: dict, used_stems: set[str] | None = None) -> list[dict]:
    """The cartridge rows of one test (questions in order)."""
    used = used_stems if used_stems is not None else set()
    rows: list[dict] = []
    listening = test["module"] == "listening"
    for part in test["parts"]:
        pos = 0
        for g in part["groups"]:
            kind = g["kind"]
            fig = None
            if g.get("figure"):
                f = g["figure"]
                if f["type"] == "plan":
                    fig = {"src": render_plan(f["spec"]), "alt": f["alt"], "caption": f.get("caption", "")}
                else:
                    fig = {"src": render_flow(f["title"], f["boxes"]), "alt": f["alt"],
                           "caption": f.get("caption", "")}
            if kind == "completion":
                rows += _completion_rows(test, part, g, pos, fig, used)
            elif kind == "mc":
                rows += _mc_rows(test, part, g, pos, used)
            elif kind == "matching":
                rows += _matching_rows(test, part, g, pos, fig, used)
            elif kind == "tfng":
                rows += _tf_rows(test, part, g, pos, used)
            else:
                raise ValueError(f"unknown group kind {kind}")
            pos = sum(1 for r in rows if r["set_id"] == f"{test['id']}-p{part['part']}")
    for r in rows:
        r["evidence"]["test"] = test["id"]
        r["evidence"]["n"] = int(r["id"].rsplit("-q", 1)[1])
        if test["module"] == GT_MODULE:
            r["evidence"]["variant"] = "general_training"
    return rows


def _unique(stem: str, test: dict, n: int, used: set[str]) -> str:
    if stem in used:
        stem = f"{stem} [{test['id']}, question {n}]"
    used.add(stem)
    return stem


def _completion_rows(test, part, g, pos0, fig, used):
    words, num_ok, family = g["words"], g["number_ok"], g["family"]
    lim = limit_text(words, num_ok)
    default = {"sentence_completion": "Complete the sentences below.", "listening_sentence_completion":
               "Complete the sentences below.", "listening_short_answer": "Answer the questions below.",
               "short_answer": "Answer the questions below."}.get(family, "Complete the notes below.")
    instruction = g.get("instruction") or default
    instruction = f"{instruction} Write {lim} for each answer."
    task_text = _layout_text(g["layout"]) if not fig else None
    if g.get("title") and task_text:
        task_text = g["title"] + "\n" + task_text
    rows = []
    for k, it in enumerate(g["items"], 1):
        n = it["n"]
        stem = _unique(_stem_for(g["layout"], n), test, n, used)
        canon = it["answer"]
        accepted = [canon, *it["aliases"], *[v["text"] for v in it["variants"]]]
        r = _row_base(test, part, pos0 + k, n, family, "text_entry", stem,
                      difficulty=_level(g, it, [t["kind"] for t in it["traps"]]))
        r["answer"] = {"text": canon, "aliases": [a for a in accepted[1:]]}
        r["key_check"] = {"type": "text_entry", "accepted": accepted}
        r["stimulus"] = _stimulus(test, part, g, n, instruction, task_text, fig)
        r["evidence"] = {"contract": CONTRACT, "family": family, "source": "script" if test["module"] == "listening"
                         else "passage", "span": it["span"],
                         "limit": {"words": words, "number": num_ok, "text": lim},
                         "variants": [dict(v) for v in it["variants"]],
                         "trap_kinds": {t["answer"]: t["kind"] for t in it["traps"]}}
        r["solution"] = [f'The {"recording" if test["module"] == "listening" else "passage"} says: "{it["span"]}"',
                         f"The answer is {canon} ({lim} allowed)."] + [t["why"] for t in it["traps"]]
        r["traps"] = [{"answer": t["answer"], "error_type": KIND[t["kind"]][0], "why": t["why"],
                       "corrected_step": f"The answer that fits is {canon}, taken from: \"{it['span']}\"",
                       "misconception": KIND[t["kind"]][1], "kind": t["kind"]} for t in it["traps"]]
        rows.append(r)
    return rows


def _mc_rows(test, part, g, pos0, used):
    rows = []
    family = g["family"]
    for k, it in enumerate(g["items"], 1):
        n = it["n"]
        stem = _unique(it["stem"], test, n, used)
        r = _row_base(test, part, pos0 + k, n, family, "multiple_choice_one", stem,
                      difficulty=_level(g, it, [f[0] for f in it["flaws"].values()]))
        r["choices"] = dict(it["options"])
        r["answer"] = {"choice": it["key"]}
        flaws = {}
        for letter, f in it["flaws"].items():
            flaws[letter] = {"type": f[0], "note": f[1], "span": f[2] if len(f) > 2 else None}
        r["evidence"] = {"contract": CONTRACT, "family": family, "source": "script" if test["module"] == "listening"
                         else "passage", "span": it["span"], "link": it["link"],
                         "rationale": it["rationale"], "flaws": flaws}
        r["key_check"] = {"type": "template_answer", "correct_text": it["options"][it["key"]],
                          "template": f"ielts.{family}.v1"}
        r["stimulus"] = _stimulus(test, part, g, n, g["instruction"], None, None)
        r["solution"] = [f'Key {it["key"]}: the text says "{it["span"]}"', it["rationale"]]
        r["traps"] = _flaws_to_traps(flaws)
        rows.append(r)
    return rows


def _matching_rows(test, part, g, pos0, fig, used):
    family, options = g["family"], g["options"]
    keys = {it["n"]: it["key"] for it in g["items"]}
    key_of_letter: dict[str, dict] = {}
    for it in g["items"]:
        key_of_letter.setdefault(it["key"], it)
    task_text = "\n".join(f"{L}  {t}" for L, t in options.items()) if family != "map_labelling" else None
    if task_text and g.get("title"):
        task_text = g["title"] + "\n" + task_text
    rows = []
    for k, it in enumerate(g["items"], 1):
        n = it["n"]
        stem = it["stem"]
        stem = _unique(stem, test, n, used)
        r = _row_base(test, part, pos0 + k, n, family, "multiple_choice_one", stem,
                      difficulty=_level(g, it))
        r["choices"] = dict(options)
        r["answer"] = {"choice": it["key"]}
        flaws = {}
        for letter, text in options.items():
            if letter == it["key"]:
                continue
            other = key_of_letter.get(letter)
            if other is not None and other["n"] != n:
                flaws[letter] = {"type": "belongs_elsewhere", "span": other["span"],
                                 "note": f"Question {n}: option {letter} ({text}) is the answer to question "
                                         f"{other['n']}, where the text says \"{other['link'][0]}\", so it "
                                         f"does not fit \"{it['link'][0]}\" here."}
            elif family == "info":
                topic = g["topics"].get(letter, "a different subject")
                flaws[letter] = {"type": "unsupported", "span": None,
                                 "note": f"Question {n}: paragraph {letter} is about {topic}, so it never "
                                         f"gives the information about {it['link'][1]}."}
            else:
                kind, note, *sp = g["distractors"][letter]
                flaws[letter] = {"type": kind, "span": sp[0] if sp else None,
                                 "note": f"Question {n}: option {letter} ({text}): {note}"}
        ev = {"contract": CONTRACT, "family": family, "source": "script" if test["module"] == "listening" else "passage",
              "span": it["span"], "link": it["link"], "flaws": flaws,
              "rationale": f"The cited text matches {it['link'][1]}, which belongs to option {it['key']} ({options[it['key']]})."}
        if it.get("region"):
            ev["region"] = it["region"]
        if it.get("anchor"):
            ev["anchor"] = it["anchor"]
        r["evidence"] = ev
        r["key_check"] = {"type": "template_answer", "correct_text": options[it["key"]],
                          "template": f"ielts.{family}.v1"}
        r["stimulus"] = _stimulus(test, part, g, n, g["instruction"], task_text, fig)
        r["solution"] = [f'Key {it["key"]}: the text says "{it["span"]}"', ev["rationale"]]
        r["traps"] = _flaws_to_traps(flaws)
        rows.append(r)
    return rows


def _tf_rows(test, part, g, pos0, used):
    family = g["family"]
    labels = ("TRUE", "FALSE", "NOT GIVEN") if family == "tfng" else ("YES", "NO", "NOT GIVEN")
    letters = dict(zip("ABC", labels))
    rel_label = {"true": labels[0], "yes": labels[0], "false": labels[1], "no": labels[1],
                 "not_given": labels[2]}
    default = ("Do the following statements agree with the information given in the passage? Choose "
               "TRUE if the statement agrees with the information, FALSE if it contradicts the information, "
               "or NOT GIVEN if there is no information on this."
               if family == "tfng" else
               "Do the following statements agree with the views of the writer? Choose YES if the statement "
               "agrees with the views of the writer, NO if it contradicts the views of the writer, or NOT "
               "GIVEN if it is impossible to say what the writer thinks about this.")
    rows = []
    for k, it in enumerate(g["items"], 1):
        n = it["n"]
        stem = _unique(it["statement"], test, n, used)
        r = _row_base(test, part, pos0 + k, n, family, "multiple_choice_one", stem,
                      difficulty=_level(g, it))
        r["choices"] = dict(letters)
        key = next(L for L, lab in letters.items() if lab == rel_label[it["relation"]])
        r["answer"] = {"choice": key}
        flaws = {}
        for L, lab in letters.items():
            if L == key:
                continue
            if it["relation"] in ("true", "yes"):
                note = (f"Question {n}: the passage says \"{it['link'][0]}\", which agrees with the statement, "
                        f"so {lab} overlooks that support.")
                typ = "contradicted" if lab == labels[1] else "unsupported"
                span = it["span"] if typ == "contradicted" else None
                if typ == "contradicted":
                    note = (f"Question {n}: {lab} would need the passage to contradict \"{it['link'][1]}\", but "
                            f"it says \"{it['link'][0]}\", which agrees.")
                else:
                    note = (f"Question {n}: {lab} says the passage is silent, but it states \"{it['link'][0]}\" "
                            f"about {it['link'][1]}.")
            elif it["relation"] in ("false", "no"):
                a, b = it["flip"]
                if lab == labels[0]:
                    typ, span = "contradicted", it["span"]
                    note = (f"Question {n}: the statement says \"{a}\" but the passage says \"{b}\", so {lab} "
                            f"ignores the contradiction.")
                else:
                    typ, span = "unsupported", None
                    note = (f"Question {n}: {lab} claims the passage says nothing, yet it addresses this point "
                            f"directly with \"{b}\".")
            else:
                absent = it["absent"][0]
                typ = "unsupported"
                span = None
                if lab == labels[0]:
                    note = (f"Question {n}: nothing in the passage supports \"{absent}\"; it discusses "
                            f"{it['topic'][0]} only, so {lab} adds a claim the text never makes.")
                else:
                    note = (f"Question {n}: the passage does not mention \"{absent}\" at all, so it cannot "
                            f"contradict the statement and {lab} goes too far.")
            flaws[L] = {"type": typ, "span": span, "note": note}
        ev = {"contract": CONTRACT, "family": family, "source": "passage", "relation": it["relation"],
              "span": it["span"], "link": it["link"], "flip": it["flip"], "topic": it["topic"],
              "absent": it["absent"], "flaws": flaws, "statement": it["statement"],
              "rationale": f"The statement is {rel_label[it['relation']]} because of the cited sentence."}
        r["evidence"] = ev
        r["key_check"] = {"type": "template_answer", "correct_text": letters[key], "template": f"ielts.{family}.v1"}
        r["stimulus"] = _stimulus(test, part, g, n, g["instruction"] or default, None, None)
        r["solution"] = [f'{letters[key]}: "{it["span"]}"', ev["rationale"]]
        r["traps"] = _flaws_to_traps(flaws)
        rows.append(r)
    return rows


# ---------------------------------------------------------------------------- validators

_STOP = frozenset("that this with from have been were than then they them their there which would could "
                  "about into only also such when while does what whom whose these those each must more most".split())


def _blocks(row: dict) -> list[str]:
    s = row.get("stimulus") or {}
    if s.get("type") == "ielts_listening":
        return [t["text"] for t in s.get("turns", [])]
    return [s.get("passage", "")]


def _paragraph(passage: str, letter: str) -> str | None:
    for blk in re.split(r"\n{2,}", passage):
        head, _, rest = blk.partition("\n")
        if head.strip() in (letter, f"Text {letter}"):     # General Training texts are labelled "Text A"
            return rest
    return None


def validate_row(row: dict) -> list[str]:
    """Every reason the row's key cannot be proved from its own script/passage. [] means valid."""
    p: list[str] = []
    ev = row.get("evidence") or {}
    if ev.get("contract") != CONTRACT:
        return ["not an ielts_v1 row"]
    stim = row.get("stimulus") or {}
    blocks = _blocks(row)
    fam = ev.get("family")
    fmt = row.get("answer_format")
    traps = row.get("traps") or []
    if not has_span(blocks, ev.get("span", "")):
        p.append("cited span is not verbatim in the " + ("script" if stim.get("type") == "ielts_listening" else "passage"))
    if fam in COMPLETION_FAMILIES:
        p += _validate_completion(row, ev, blocks, traps)
    elif fam in ("tfng", "ynng"):
        p += _validate_tf(row, ev, blocks, stim)
    else:
        p += _validate_choice(row, ev, blocks, traps, stim)
    if not (row.get("stimulus") or {}).get("instruction"):
        p.append("missing instruction")
    return p


def _validate_completion(row, ev, blocks, traps):
    p = []
    ans = row["answer"]["text"]
    lim = ev.get("limit") or {}
    words, num_ok = lim.get("words"), lim.get("number")
    if not words:
        return ["completion has no word limit"]
    if lim.get("text") != limit_text(words, bool(num_ok)):
        p.append("limit text does not match the word limit")
    if lim.get("text") not in (row["stimulus"].get("instruction") or ""):
        p.append("the instruction does not state the word limit")
    if not has_term([ev["span"]], ans):
        p.append("the answer is not a word-bounded part of its cited span")
    if not has_term(blocks, ans):
        p.append("the answer is not found verbatim in the source")
    accepted = [ans, *row["answer"].get("aliases", [])]
    checked = [norm(x) for x in (row.get("key_check") or {}).get("accepted", [])]
    for a in accepted:
        if norm(a) not in checked:
            p.append(f"accepted form {a!r} is missing from key_check")
        if not within_limit(a, words, bool(num_ok)):
            p.append(f"accepted form {a!r} breaks the word limit ({lim.get('text')})")
    variants = {norm(v["text"]): v for v in ev.get("variants", [])}
    for a in row["answer"].get("aliases", []):
        if has_term(blocks, a):
            continue
        v = variants.get(norm(a))
        if v is None:
            p.append(f"alias {a!r} is neither in the source nor a listed variant")
            continue
        kind = v.get("kind")
        if kind == "spelling":
            if difflib.SequenceMatcher(None, norm(a), norm(ans)).ratio() < 0.7 or norm(a) == norm(ans):
                p.append(f"spelling variant {a!r} is not a near spelling of {ans!r}")
        elif kind == "number_format":
            x, y = words_to_int(a), words_to_int(ans)
            xv = int(re.sub(r"\D", "", a)) if re.search(r"\d", a) and not re.search(r"[a-z]", norm(a)) else x
            yv = int(re.sub(r"\D", "", ans)) if re.search(r"\d", ans) and not re.search(r"[a-z]", norm(ans)) else y
            if xv is None or yv is None or xv != yv:
                p.append(f"number variant {a!r} does not equal {ans!r}")
        elif kind not in ("case", "article", "hyphenation"):
            p.append(f"unknown variant kind {kind!r}")
        elif kind == "article" and norm(a).split(" ", 1)[-1] != norm(ans) and norm(ans).split(" ", 1)[-1] != norm(a):
            p.append(f"article variant {a!r} differs from {ans!r} by more than an article")
    if not traps:
        p.append("completion item has no traps")
    acc = {norm(x) for x in accepted}
    for t in traps:
        if norm(t["answer"]) in acc:
            p.append(f"trap {t['answer']!r} is an accepted answer")
        kinds = {norm(a): v for a, v in (ev.get("trap_kinds") or {}).items()}
        k = t.get("kind") or kinds.get(norm(t["answer"]))
        if k not in KIND:
            p.append(f"unknown trap kind {k!r}")
        elif k in ("mentioned_then_changed", "wrong_detail") and not has_term(blocks, t["answer"]):
            p.append(f"trap {t['answer']!r} ({k}) is not something the source says")
        elif k == "too_long":
            if norm(ans) not in norm(t["answer"]) or within_limit(t["answer"], words, bool(num_ok)):
                p.append(f"too_long trap {t['answer']!r} must contain the answer and exceed the limit")
        elif k == "spelling" and difflib.SequenceMatcher(None, norm(t["answer"]), norm(ans)).ratio() < 0.7:
            p.append(f"spelling trap {t['answer']!r} is not close to {ans!r}")
        if len(t.get("why", "").split()) < 6:
            p.append(f"trap {t['answer']!r} explanation is too short")
    whys = [norm(t["why"]) for t in traps]
    if len(set(whys)) != len(whys):
        p.append("two traps share an explanation")
    return p


def _validate_tf(row, ev, blocks, stim):
    p = []
    fam = ev["family"]
    passage = stim.get("passage", "")
    rel = ev.get("relation")
    valid = ("true", "false", "not_given") if fam == "tfng" else ("yes", "no", "not_given")
    if rel not in valid:
        return [f"relation {rel!r} is not valid for {fam}"]
    statement = ev.get("statement", "")
    if norm(statement) != norm(row["question"].split(" [ielts-")[0]):
        p.append("statement differs from the question")
    labels = ("TRUE", "FALSE", "NOT GIVEN") if fam == "tfng" else ("YES", "NO", "NOT GIVEN")
    want = labels[valid.index(rel)]
    if row["choices"].get(row["answer"]["choice"]) != want:
        p.append(f"the key does not match relation {rel}")
    if rel in ("true", "yes"):
        link = ev.get("link")
        if not link or len(link) != 2 or not has_span([ev["span"]], link[0]) or norm(link[1]) not in norm(statement):
            p.append("a TRUE/YES key needs link=[phrase in span, phrase in statement]")
    elif rel in ("false", "no"):
        flip = ev.get("flip")
        if not flip or len(flip) != 2 or norm(flip[0]) not in norm(statement) or not has_span([ev["span"]], flip[1]) \
                or norm(flip[0]) == norm(flip[1]):
            p.append("a FALSE/NO key needs flip=[statement term, different passage term in the span]")
    else:
        topic, absent = ev.get("topic"), ev.get("absent")
        if not topic or not has_span(blocks, topic[0]):
            p.append("a NOT GIVEN key needs topic=[verbatim sentence the statement is nearest to]")
        if not absent:
            p.append("a NOT GIVEN key needs absent terms")
        else:
            for term in absent:
                if norm(term) not in norm(statement):
                    p.append(f"absent term {term!r} is not in the statement")
                if has_term([passage], term) or norm(term)[:6] in norm(passage):
                    p.append(f"absent term {term!r} appears in the passage")
    p += _validate_flaws(row, ev, blocks, set(row["choices"]) - {row["answer"]["choice"]}, row.get("traps") or [], None)
    return p


def _validate_choice(row, ev, blocks, traps, stim):
    p = []
    fam = ev["family"]
    key = row["answer"]["choice"]
    link = ev.get("link")
    if not link or len(link) != 2 or not has_span([ev["span"]], link[0]):
        p.append("key needs link=[phrase verbatim in the cited span, phrase in the option]")
    elif norm(link[1]) not in norm(row["choices"][key]) and norm(link[1]) not in norm(row["question"]):
        p.append("link phrase for the option is not in the keyed option or the question")
    if len(str(ev.get("rationale", "")).split()) < 8:
        p.append("rationale is shorter than eight words")
    if fam in ("headings", "info"):
        region = ev.get("region") or (key if fam == "info" else None)
        body = _paragraph(stim.get("passage", ""), region or "") if region else None
        if body is None or not has_span([body], ev["span"]):
            p.append(f"the cited span is not inside paragraph {region}")
        else:
            for other in re.findall(r"^(?:Text )?([A-Z])$", stim.get("passage", ""), re.M):
                if other != region:
                    ob = _paragraph(stim["passage"], other) or ""
                    if has_span([ob], ev["span"]):
                        p.append(f"the cited span also occurs in paragraph {other}")
    if fam == "features":
        if not ev.get("anchor") or not has_term([ev["span"]], ev["anchor"]) and not has_span([ev["span"]], ev["anchor"]):
            p.append("a features key needs an anchor (the name) inside the cited span")
    allowed = CHOICE_FLAWS.get(fam)
    p += _validate_flaws(row, ev, blocks, set(row["choices"]) - {key}, traps, allowed)
    if fam in ("listening_multiple_choice", "reading_multiple_choice"):
        for L, t in row["choices"].items():
            words = norm(t).split()
            for i in range(len(words) - 4):
                if " ".join(words[i:i + 5]) in " ".join(norm(b) for b in blocks):
                    p.append(f"option {L} copies five or more words of the source")
                    break
    return p


def _validate_flaws(row, ev, blocks, wrong, traps, allowed):
    p = []
    flaws = ev.get("flaws") or {}
    if set(flaws) != set(wrong):
        p.append(f"flaws cover {sorted(flaws)} but the wrong options are {sorted(wrong)}")
        return p
    notes = []
    for L, f in flaws.items():
        t = f.get("type")
        if t not in KIND:
            p.append(f"option {L}: unknown flaw type {t!r}")
            continue
        if allowed is not None and t not in allowed:
            p.append(f"option {L}: flaw type {t!r} is not allowed for {ev['family']}")
        if t in NEEDS_SPAN and not f.get("span"):
            p.append(f"option {L}: flaw {t} needs a span")
        if f.get("span") and not has_span(blocks, f["span"]):
            p.append(f"option {L}: flaw span is not verbatim in the source")
        if len(f.get("note", "").split()) < 6:
            p.append(f"option {L}: flaw note is too short")
        notes.append(norm(f.get("note", "")))
    if len(set(notes)) != len(notes):
        p.append("two flaws share a note")
    mirror = {str(t["answer"]).upper(): t for t in traps}
    if set(mirror) != set(flaws):
        p.append("traps do not mirror the flaws one to one")
    else:
        for L, f in flaws.items():
            t = mirror[L]
            if t["why"] != f["note"] or t.get("misconception") != KIND[f["type"]][1]:
                p.append(f"trap {L} does not mirror its flaw")
    return p


# ---------------------------------------------------------------------------- test-level checks


def validate_test(test: dict, rows: list[dict] | None = None) -> list[str]:
    """Structure of a whole test: numbering, 40 questions, parts, passage lengths, plus every row."""
    p: list[str] = []
    rows = rows if rows is not None else compile_test(test, set())
    ns = [int(r["id"].rsplit("-q", 1)[1]) for r in rows]
    if ns != list(range(1, 41)):
        p.append(f"questions must be numbered 1..40 in order, got {ns[:3]}...{ns[-3:]} ({len(ns)})")
    listening = test["module"] == "listening"
    if listening:
        if [pt["part"] for pt in test["parts"]] != [1, 2, 3, 4]:
            p.append("a listening test has four parts")
        for pt in test["parts"]:
            cnt = sum(1 for r in rows if r["set_id"].endswith(f"-p{pt['part']}"))
            if cnt != 10:
                p.append(f"part {pt['part']} has {cnt} questions, expected 10")
            wc = sum(len(t.split()) for _, t in pt["turns"])
            if wc < (300 if pt["part"] == 1 else 450):
                p.append(f"part {pt['part']} script is only {wc} words")
    elif test["module"] == GT_MODULE:
        if [pt["part"] for pt in test["parts"]] != [1, 2, 3]:
            p.append("a General Training reading test has three sections")
        total = 0
        for pt in test["parts"]:
            want, lo, hi = GT_SECTIONS.get(pt["part"], (0, 0, 0))
            cnt = sum(1 for r in rows if r["set_id"].endswith(f"-p{pt['part']}"))
            if cnt != want:
                p.append(f"section {pt['part']} has {cnt} questions, expected {want}")
            wc = sum(len(t.split()) for _, t in pt["paragraphs"])
            total += wc
            if not lo <= wc <= hi:
                p.append(f"section {pt['part']} has {wc} words (need {lo}-{hi})")
        if not GT_TOTAL_WORDS[0] <= total <= GT_TOTAL_WORDS[1]:
            p.append(f"the three sections have {total} words (need {GT_TOTAL_WORDS[0]}-{GT_TOTAL_WORDS[1]})")
    else:
        if len(test["parts"]) != 3:
            p.append("a reading test has three passages")
        for pt in test["parts"]:
            wc = sum(len(t.split()) for _, t in pt["paragraphs"])
            if not 700 <= wc <= 900:
                p.append(f"passage {pt['part']} has {wc} words (need 700-900)")
    stems = [r["question"] for r in rows]
    if len(set(stems)) != len(stems):
        p.append("duplicate question stems in the test")
    for r in rows:
        for msg in validate_row(r):
            p.append(f"{r['id']}: {msg}")
    return p


def part_word_count(part: dict) -> int:
    key = "turns" if "turns" in part else "paragraphs"
    return sum(len(t.split()) for _, t in part[key])


# ---------------------------------------------------------------------------- builder

LISTENING_AREA = "Listening"


def all_tests() -> list[dict]:
    from prepzy_check.ielts_src import ALL_TESTS
    return list(ALL_TESTS)


def build_ielts_files() -> dict[str, str]:
    """{repo path: text}: the two row files and the tests index (pure, no reads of outputs)."""
    import json
    used: set[str] = set()
    listening_rows: list[dict] = []
    reading_rows: list[dict] = []
    gt_rows: list[dict] = []
    index = []
    for t in all_tests():
        rows = compile_test(t, used)
        problems = validate_test(t, rows)
        if problems:
            raise ValueError(f"{t['id']} rejected:\n  " + "\n  ".join(problems[:20]))
        (listening_rows if t["module"] == "listening" else gt_rows if t["module"] == GT_MODULE
         else reading_rows).extend(rows)
        index.append({
            "id": t["id"], "module": t["module"], "title": t["title"], "variant": t.get("variant", ""),
            "questions": [r["id"] for r in rows],
            "parts": [{"part": pt["part"], "title": pt["title"], "words": part_word_count(pt),
                       "questions": [r["id"] for r in rows if r["set_id"].endswith(f"-p{pt['part']}")],
                       **({"speakers": sorted({s for s, _ in pt["turns"]}), "audio_url": pt.get("audio_url")}
                          if t["module"] == "listening" else {})} for pt in t["parts"]],
        })
    dump = lambda rows: "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows)  # noqa: E731
    return {
        "cartridges/ielts_english/generated/ielts_listening2026.jsonl": dump(listening_rows),
        "cartridges/ielts_english/generated/ielts_reading2026.jsonl": dump(reading_rows),
        "cartridges/ielts_english/generated/ielts_reading_gt2026.jsonl": dump(gt_rows),
        "content/ielts/tests_index.json": json.dumps({"schema_version": 1, "tests": index}, indent=2,
                                                     ensure_ascii=False) + "\n",
    }
