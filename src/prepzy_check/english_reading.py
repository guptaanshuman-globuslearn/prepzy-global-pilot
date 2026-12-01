"""Reading and reasoning items with a checkable entailment contract (``entailment_v2``).

Why this exists: the v1 reading items asked "According to the passage, what was X?" and the key
was a phrase copied from the passage, so a student could pass by matching words. Real exams test
central idea, inference, purpose/structure, evidence, words in context and cross-text reasoning.

The contract, enforced at cartridge load and by ``content_audit``:

* the key is tied to one or more exact passage spans (``evidence.keys[letter].spans``) and a written
  rationale a reviewer can check; the lexical overlap between key and spans is verified (this is a
  lexical sanity check, not semantic NLI);
* every distractor carries a flaw label from ``FLAWS`` and an item-specific note;
  ``contradicted`` / ``too_narrow`` / ``wrong_scope`` flaws cite the passage span that exposes them;
* no option (key or distractor) is a verbatim phrase of the passage, and none shares a run of
  ``COPY_RUN`` consecutive words with it, so copying a phrase can never answer the item;
* quantitative-evidence items store their data table; the key claim must evaluate true and every
  computable distractor claim must evaluate false (code, not the author, decides).
"""
from __future__ import annotations

import math
import random
import re
from typing import Any, Sequence

FLAWS = ("too_broad", "too_narrow", "contradicted", "unsupported", "wrong_scope")
FLAW_MISCONCEPTION = {f: f"eng.reading.{f}" for f in FLAWS}
READING_FOCUS = ("central_idea", "detail", "inference", "purpose_structure", "evidence_textual",
                 "evidence_quantitative", "words_in_context", "cross_text", "application", "tone")
CR_FOCUS = ("cr_assumption", "cr_strengthen", "cr_weaken", "cr_evaluate", "cr_flaw", "cr_method",
            "cr_paradox", "cr_inference")
CONTRACT = "entailment_v2"
COPY_RUN = 5
SPAN_REQUIRED = {"contradicted", "too_narrow", "wrong_scope"}

_STOP = frozenset("that this with from have been were than then they them their there which would could "
                  "about into only also such when while does what whom whose these those each must more "
                  "most than very will your you the and for are was but not can its has had its".split())
_TOK = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def tokens(text: str) -> list[str]:
    return _TOK.findall(text.casefold())


def _grams(toks: Sequence[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(toks[i:i + n]) for i in range(len(toks) - n + 1)}


def shared_run(text: str, passage: str, n: int = COPY_RUN) -> bool:
    """True if ``text`` shares ``n`` consecutive words with ``passage`` (verbatim copying)."""
    return bool(_grams(tokens(text), n) & _grams(tokens(passage), n))


def _stems(text: str) -> set[str]:
    return {t[:5] for t in tokens(text) if len(t) >= 4 and t not in _STOP}


# ----------------------------------------------------------------------- quantitative claims
def table_text(table: dict[str, Any]) -> str:
    lines = [str(table["title"]), " | ".join([str(table.get("row_header", "")), *map(str, table["columns"])])]
    for name, values in sorted(table["rows"].items()):
        lines.append(" | ".join([str(name), *(f"{v:g}" if isinstance(v, (int, float)) else str(v) for v in values)]))
    return "\n".join(lines)


def _cell(table: dict[str, Any], ref: Sequence[str]) -> float:
    row, col = ref
    return float(table["rows"][row][table["columns"].index(col)])


def eval_claim(table: dict[str, Any], claim: dict[str, Any]) -> bool:
    """Evaluate a data claim against the stored table. The only source of truth for key/distractors."""
    kind = claim["kind"]
    if kind == "and":
        return all(eval_claim(table, c) for c in claim["all"])
    if kind == "gt_every":
        ra, rb = table["rows"][claim["a"]], table["rows"][claim["b"]]
        return all(float(x) > float(y) for x, y in zip(ra, rb))
    if kind in {"gt", "lt"}:
        a, b = _cell(table, claim["a"]), _cell(table, claim["b"])
        return a > b if kind == "gt" else a < b
    if kind == "pct_change":
        a, b = _cell(table, claim["a"]), _cell(table, claim["b"])
        return abs((b - a) / a * 100 - claim["value"]) <= claim["tol"]
    if kind == "ratio":
        a, b = _cell(table, claim["a"]), _cell(table, claim["b"])
        return abs(a / b - claim["value"]) <= claim["tol"]
    if kind in {"max_in_col", "min_in_col"}:
        col = table["columns"].index(claim["col"])
        values = {r: float(v[col]) for r, v in table["rows"].items()}
        best = (max if kind == "max_in_col" else min)(values.values())
        return values[claim["row"]] == best and list(values.values()).count(best) == 1
    if kind in {"rises", "falls"}:
        vals = [float(v) for v in table["rows"][claim["row"]]]
        pairs = list(zip(vals, vals[1:]))
        return all(b > a for a, b in pairs) if kind == "rises" else all(b < a for a, b in pairs)
    raise ValueError(f"unknown claim kind {kind!r}")


# ----------------------------------------------------------------------- validator
def validate_entailment_item(item: dict[str, Any]) -> None:
    """Raise ValueError unless the item meets the entailment_v2 contract (see module docstring)."""
    stimulus = item.get("stimulus") or {}
    passage = stimulus.get("passage")
    if stimulus.get("type") != "passage" or not isinstance(passage, str) or not passage.strip():
        raise ValueError("entailment item needs stimulus.type='passage' with passage text")
    ev = item.get("evidence") or {}
    if ev.get("contract") != CONTRACT:
        raise ValueError("evidence.contract must be 'entailment_v2'")
    focus = ev.get("focus")
    if focus not in READING_FOCUS and focus not in CR_FOCUS:
        raise ValueError(f"unknown reading focus {focus!r}")
    choices = {str(k).upper(): str(v) for k, v in (item.get("choices") or {}).items()}
    fmt = item.get("answer_format")
    answer = item.get("answer") or {}
    if fmt == "multiple_choice_one":
        correct = {str(answer.get("choice", "")).upper()}
    elif fmt == "multiple_choice_multi":
        correct = {str(c).upper() for c in answer.get("choices", [])}
    else:
        raise ValueError("entailment items must be single- or multi-select choice items")
    exam = str(item.get("exam", "")).upper()
    need = 5 if exam in {"GRE", "GMAT", "LSAT"} else 4
    if fmt == "multiple_choice_one" and len(choices) != need:
        raise ValueError(f"{exam or 'item'} single-answer items need exactly {need} choices")
    if not correct or not correct <= set(choices):
        raise ValueError("answer is not among the choices")
    norms = [" ".join(v.casefold().split()) for v in choices.values()]
    if len(set(norms)) != len(norms):
        raise ValueError("duplicate option text")
    keys = {str(k).upper(): v for k, v in (ev.get("keys") or {}).items()}
    if set(keys) != correct:
        raise ValueError("evidence.keys must cover exactly the keyed choices")
    flaws = {str(k).upper(): v for k, v in (ev.get("flaws") or {}).items()}
    if set(flaws) != set(choices) - correct:
        raise ValueError("every distractor needs a flaw label, and only distractors may have one")
    passage_n = " ".join(passage.casefold().split())
    # --- key: cited span(s) exist and relate to the key
    texts = [t for t in re.split(r"\n\s*\n", passage) if t.strip()] if focus == "cross_text" else []
    for letter, info in keys.items():
        spans = info.get("spans") or []
        if not spans or not all(isinstance(s, str) and s.strip() and s in passage for s in spans):
            raise ValueError(f"key {letter} must cite exact passage spans")
        if len(str(info.get("rationale", "")).split()) < 8:
            raise ValueError(f"key {letter} needs a written rationale of at least 8 words")
        text_n = " ".join(choices[letter].casefold().split())
        if any(text_n in " ".join(s.casefold().split()) or " ".join(s.casefold().split()) in text_n for s in spans):
            raise ValueError(f"key {letter} is a phrase copied from its cited span")
        if focus == "cross_text":
            hit = {i for i, block in enumerate(texts) for s in spans if s in block}
            if len(hit) < 2:
                raise ValueError("cross-text key must cite spans from both texts")
        if focus not in {"words_in_context", "evidence_quantitative"}:
            key_stems = _stems(choices[letter])
            overlap = key_stems & _stems(" ".join(spans))
            if key_stems and len(overlap) < max(1, math.ceil(0.2 * len(key_stems))):
                raise ValueError(f"key {letter} shares too little wording with its cited span(s); not entailed")
    # --- distractors: labelled flaw, specific note, cited span where the flaw needs one
    notes = set()
    for letter, info in flaws.items():
        flaw = info.get("type")
        if flaw not in FLAWS:
            raise ValueError(f"distractor {letter} has no valid flaw type ({', '.join(FLAWS)})")
        note = str(info.get("note", "")).strip()
        if len(note.split()) < 6 or note.casefold() in notes:
            raise ValueError(f"distractor {letter} needs its own flaw note")
        notes.add(note.casefold())
        span = info.get("span")
        if flaw in SPAN_REQUIRED and not (isinstance(span, str) and span in passage):
            raise ValueError(f"distractor {letter} ({flaw}) must cite the passage span that exposes the flaw")
        if span is not None and span not in passage:
            raise ValueError(f"distractor {letter} cites a span that is not in the passage")
    if len(flaws) >= 3 and len({f["type"] for f in flaws.values()}) < 2:
        raise ValueError("an item's distractors must show at least two different flaw types")
    # --- traps mirror the flaw labels one-to-one
    traps = {str(t.get("answer")).upper(): t for t in item.get("traps") or []}
    for letter, info in flaws.items():
        t = traps.get(letter)
        if not t or t.get("why") != info.get("note"):
            raise ValueError(f"distractor {letter} must have a trap whose explanation is its flaw note")
        allowed = {FLAW_MISCONCEPTION[info["type"]], *(ev.get("misconception_alternatives", {}).get(letter, []))}
        if t.get("misconception") not in allowed:
            raise ValueError(f"distractor {letter}: misconception must match flaw {info['type']!r}")
    # --- anti-copy: nothing is answerable by matching a phrase of the passage
    for letter, text in choices.items():
        if re.search(r"(?<![a-z0-9])" + re.escape(" ".join(text.casefold().split())) + r"(?![a-z0-9])", passage_n):
            raise ValueError(f"option {letter} is a verbatim phrase of the passage")
        if shared_run(text, passage):
            raise ValueError(f"option {letter} copies {COPY_RUN}+ consecutive words from the passage")
    # --- quantitative evidence: code evaluates the data claims
    if focus == "evidence_quantitative":
        table = ev.get("table")
        claims = {str(k).upper(): v for k, v in (ev.get("claims") or {}).items()}
        if not table or table_text(table) not in passage:
            raise ValueError("quantitative item must embed its table text in the passage")
        for letter in correct:
            if letter not in claims or not eval_claim(table, claims[letter]):
                raise ValueError(f"key {letter} is not true of the stored table")
        computable = 0
        for letter in flaws:
            if letter in claims:
                computable += 1
                if eval_claim(table, claims[letter]):
                    raise ValueError(f"distractor {letter} is true of the stored table; two answers are defensible")
        if computable < 1:
            raise ValueError("at least one distractor must be a computable false claim")
    provenance = item.get("provenance") or {}
    if provenance.get("source") not in {"original_author", "original_template"}:
        raise ValueError("entailment item must have original provenance")


# ----------------------------------------------------------------------- builder
Wrong = tuple  # (text, flaw, span | None, note [, alt_misconception])


def reading_item(qid: str, exam: str, area: str, skill: str, task_type: str, focus: str, title: str,
                 passage: str, question: str, key: str, key_spans: Sequence[str], rationale: str,
                 wrongs: Sequence[Wrong], *, difficulty: str = "medium", letters: str | None = None,
                 table: dict[str, Any] | None = None, claims: dict[str, dict[str, Any]] | None = None,
                 template: str | None = None) -> dict[str, Any]:
    """Build one entailment_v2 item. ``claims`` maps option text (key and computable wrongs) to a claim."""
    from prepzy_check import misconceptions
    letters = letters or ("ABCDE" if exam in {"GRE", "GMAT", "LSAT"} else "ABCD")
    if len(wrongs) != len(letters) - 1:
        raise ValueError(f"{qid}: needs {len(letters) - 1} distractors")
    texts = [key, *[w[0] for w in wrongs]]
    order = list(texts)
    random.Random(qid).shuffle(order)
    choices = {letters[i]: t for i, t in enumerate(order)}
    letter_of = {t: k for k, t in choices.items()}
    tmpl = template or f"{exam.lower()}.{task_type}.entailment.v2"
    ev: dict[str, Any] = {
        "contract": CONTRACT, "focus": focus,
        "keys": {letter_of[key]: {"spans": list(key_spans), "rationale": rationale}},
        "flaws": {letter_of[w[0]]: {"type": w[1], "span": w[2], "note": w[3]} for w in wrongs},
    }
    alts = {letter_of[w[0]]: [w[4]] for w in wrongs if len(w) > 4}
    if alts:
        ev["misconception_alternatives"] = alts
    if table is not None:
        ev["table"] = table
        ev["claims"] = {letter_of[t]: c for t, c in (claims or {}).items()}
    traps = []
    for w in wrongs:
        misc = w[4] if len(w) > 4 else FLAW_MISCONCEPTION[w[1]]
        m = misconceptions.get(misc)
        if m is None:
            raise ValueError(f"{qid}: unknown misconception {misc!r}")
        traps.append({"answer": letter_of[w[0]], "error_type": m.error_type, "why": w[3],
                      "corrected_step": f"{rationale} Evidence: “{key_spans[0]}”",
                      "misconception": misc})
    item = {
        "id": qid, "exam": exam, "content_area": area, "skill": skill, "task_type": task_type,
        "answer_format": "multiple_choice_one", "question": question, "choices": choices,
        "answer": {"choice": letter_of[key]},
        "solution": [rationale, f"The cited evidence is: {key_spans[0]}"],
        "stimulus": {"type": "passage", "title": title, "passage": passage},
        "evidence": ev, "traps": traps, "difficulty": difficulty,
        "key_check": {"type": "template_answer", "correct_text": key, "template": tmpl},
        "provenance": {"source": "original_template", "template": tmpl},
    }
    validate_entailment_item(item)
    return item


def reading_multi_item(qid: str, exam: str, area: str, skill: str, task_type: str, focus: str, title: str,
                       passage: str, question: str, keys: Sequence[tuple[str, Sequence[str], str]],
                       wrongs: Sequence[Wrong], *, difficulty: str = "medium",
                       template: str | None = None) -> dict[str, Any]:
    """Select-all item: ``keys`` are (text, spans, rationale); every key and flaw is validated."""
    from prepzy_check import misconceptions
    letters = "ABCDEF"[: len(keys) + len(wrongs)]
    order = [k[0] for k in keys] + [w[0] for w in wrongs]
    random.Random(qid).shuffle(order)
    choices = {letters[i]: t for i, t in enumerate(order)}
    letter_of = {t: k for k, t in choices.items()}
    tmpl = template or f"{exam.lower()}.{task_type}.entailment.v2"
    ev: dict[str, Any] = {
        "contract": CONTRACT, "focus": focus,
        "keys": {letter_of[k[0]]: {"spans": list(k[1]), "rationale": k[2]} for k in keys},
        "flaws": {letter_of[w[0]]: {"type": w[1], "span": w[2], "note": w[3]} for w in wrongs},
    }
    traps = []
    for w in wrongs:
        m = misconceptions.get(FLAW_MISCONCEPTION[w[1]])
        traps.append({"answer": letter_of[w[0]], "error_type": m.error_type, "why": w[3],
                      "corrected_step": f"{keys[0][2]} Evidence: “{keys[0][1][0]}”",
                      "misconception": FLAW_MISCONCEPTION[w[1]]})
    item = {
        "id": qid, "exam": exam, "content_area": area, "skill": skill, "task_type": task_type,
        "answer_format": "multiple_choice_multi", "question": question, "choices": choices,
        "answer": {"choices": sorted(letter_of[k[0]] for k in keys)},
        "solution": [k[2] for k in keys],
        "stimulus": {"type": "passage", "title": title, "passage": passage},
        "evidence": ev, "traps": traps, "difficulty": difficulty,
        "key_check": {"type": "choice_text_set", "correct_texts": [k[0] for k in keys], "template": tmpl},
        "provenance": {"source": "original_template", "template": tmpl},
    }
    validate_entailment_item(item)
    return item


# ----------------------------------------------------------------------- blanks_v2 (GRE Text Completion)
BLANKS_CONTRACT = "blanks_v2"


def validate_blank_item(item: dict[str, Any]) -> None:
    """Multi-blank completion where the key is *not* in the passage: the clue span forces the meaning.

    ``evidence = {contract, clues{blank:{span, rationale}}, flaws{blank:{letter:{type, note, span?}}}}``.
    The passage marks each blank as ``(n) ____``; no option may occur in the passage.
    """
    stim = item.get("stimulus") or {}
    passage = str(stim.get("passage") or "")
    options = stim.get("options") or {}
    blanks = (item.get("answer") or {}).get("blanks") or {}
    ev = item.get("evidence") or {}
    if ev.get("contract") != BLANKS_CONTRACT:
        raise ValueError("evidence.contract must be 'blanks_v2'")
    if item.get("answer_format") != "multi_blank_choice" or not blanks or set(blanks) != set(options):
        raise ValueError("blank item needs matching answer blanks and options")
    clues, flaws = ev.get("clues") or {}, ev.get("flaws") or {}
    if set(clues) != set(blanks) or set(flaws) != set(blanks):
        raise ValueError("every blank needs a clue and flaw labels")
    passage_n = " ".join(passage.casefold().split())
    kinds = set()
    notes: set[str] = set()
    for b, key_letter in blanks.items():
        if f"({b})" not in passage:
            raise ValueError(f"blank {b} is not marked in the passage")
        opts = {str(k).upper(): str(v) for k, v in options[b].items()}
        if str(key_letter).upper() not in opts or len(opts) < 3:
            raise ValueError(f"blank {b} needs a key among at least three options")
        clue = clues[b]
        if not isinstance(clue.get("span"), str) or clue["span"] not in passage:
            raise ValueError(f"blank {b} must cite a clue span from the passage")
        if len(str(clue.get("rationale", "")).split()) < 8:
            raise ValueError(f"blank {b} needs a written rationale of at least 8 words")
        for letter, text in opts.items():
            if re.search(r"(?<![a-z0-9])" + re.escape(text.casefold()) + r"(?![a-z0-9])", passage_n):
                raise ValueError(f"blank {b} option {letter} occurs in the passage; the item would be a lookup")
        bad = {k.upper(): v for k, v in flaws[b].items()}
        if set(bad) != set(opts) - {str(key_letter).upper()}:
            raise ValueError(f"blank {b}: every distractor needs a flaw label")
        for letter, info in bad.items():
            if info.get("type") not in FLAWS:
                raise ValueError(f"blank {b} option {letter} has no valid flaw type")
            note = str(info.get("note", "")).strip()
            if len(note.split()) < 6 or note.casefold() in notes:
                raise ValueError(f"blank {b} option {letter} needs its own flaw note")
            notes.add(note.casefold())
            kinds.add(info["type"])
    if len(kinds) < 2:
        raise ValueError("an item's distractors must show at least two different flaw types")
    traps = {str(t.get("answer")): t for t in item.get("traps") or []}
    for b, key_letter in blanks.items():
        for letter, info in flaws[b].items():
            resp = ",".join(f"{k}:{(letter.upper() if k == b else str(blanks[k]).upper())}" for k in sorted(blanks))
            if (traps.get(resp) or {}).get("why") != info.get("note"):
                raise ValueError(f"blank {b} option {letter} must have a trap whose explanation is its flaw note")
    if (item.get("provenance") or {}).get("source") not in {"original_author", "original_template"}:
        raise ValueError("entailment item must have original provenance")


def blank_item(qid: str, exam: str, area: str, skill: str, task_type: str, question: str, title: str,
               passage: str, blanks: Sequence[tuple[str, Sequence[tuple[str, str | None, str | None]], str, str]],
               *, difficulty: str = "medium") -> dict[str, Any]:
    """``blanks`` = [(clue span, [(option, flaw|None, note|None)...key first], rationale, key_text)]; code shuffles."""
    from prepzy_check import misconceptions
    options: dict[str, dict[str, str]] = {}
    answers: dict[str, str] = {}
    clues: dict[str, Any] = {}
    flaws: dict[str, Any] = {}
    for n, (clue, opts, rationale, _k) in enumerate(blanks, 1):
        b = str(n)
        order = list(opts)
        random.Random(f"{qid}:{b}").shuffle(order)
        options[b] = {"ABC"[i]: o[0] for i, o in enumerate(order)}
        answers[b] = next("ABC"[i] for i, o in enumerate(order) if o[1] is None)
        clues[b] = {"span": clue, "rationale": rationale}
        flaws[b] = {"ABC"[i]: {"type": o[1], "note": o[2]} for i, o in enumerate(order) if o[1] is not None}
    traps = []
    for b in options:
        for letter, info in flaws[b].items():
            resp = ",".join(f"{k}:{letter if k == b else answers[k]}" for k in sorted(options))
            m = misconceptions.get(FLAW_MISCONCEPTION[info["type"]])
            traps.append({"answer": resp, "error_type": m.error_type, "why": info["note"],
                          "corrected_step": f"Blank {b}: {options[b][answers[b]]}. {clues[b]['rationale']}",
                          "misconception": FLAW_MISCONCEPTION[info["type"]]})
    tmpl = f"{exam.lower()}.{task_type}.blanks.v2"
    item = {
        "id": qid, "exam": exam, "content_area": area, "skill": skill, "task_type": task_type,
        "answer_format": "multi_blank_choice", "question": question, "answer": {"blanks": answers},
        "key_check": {"type": "multi_blank_key", "support_spans": {b: clues[b]["span"] for b in clues}},
        "evidence": {"contract": BLANKS_CONTRACT, "clues": clues, "flaws": flaws},
        "stimulus": {"type": "reading_text", "title": title, "passage": passage, "options": options},
        "solution": [f"Blank {b}: {options[b][answers[b]]}. {clues[b]['rationale']}" for b in options],
        "traps": traps, "difficulty": difficulty,
        "provenance": {"source": "original_template", "template": tmpl},
    }
    validate_blank_item(item)
    return item


def uniquify_questions(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Make repeated stems (for example 'Which choice best states the main idea?') unique by naming the passage."""
    counts: dict[str, int] = {}
    for it in items:
        counts[it["question"]] = counts.get(it["question"], 0) + 1
    for it in items:
        if counts[it["question"]] > 1:
            title = (it.get("stimulus") or {}).get("title", "")
            it["question"] = f"{it['question']} (Passage: {title})"
    return items
