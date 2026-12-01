"""Cartridges: an exam's question bank, answer keys and skills, packaged as plain files.

A cartridge is a folder:

    cartridges/sat_math/
        cartridge.json     manifest: exam, content areas, skills, answer formats
        questions.jsonl    one question per line (see docs/03_CARTRIDGES.md for every field)

The checker never hard-codes anything about SAT or GRE. Everything exam-specific (what the
content areas are, which skill a question tests, the answer key, the known traps behind each
wrong choice) comes from the cartridge passed with the check. To support another exam, write
another cartridge; no code changes.

This module loads and validates cartridges and finds a question in one (`search`).
"""

from __future__ import annotations

import json
import math
import os
import re
import weakref
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ANSWER_FORMATS = {
    # SAT Math
    "multiple_choice",            # one of A-D
    "student_produced_response",  # the student writes a number (SAT "grid-in")
    # GRE Quantitative
    "quantitative_comparison",    # A: Quantity A greater, B: B greater, C: equal, D: cannot tell
    "multiple_choice_one",        # one of A-E
    "multiple_choice_multi",      # one or more of A-…
    "numeric_entry",              # a number or a fraction
    # GMAT Data Insights
    "data_sufficiency",           # the five standard DS choices A-E (ds.py decides the key)
    "word_completion",            # ordered list of missing suffixes, checked against source words
    "word_order",                  # ordered list of tile ids, checked against the canonical sentence
    "matching",                     # every prompt id is matched to one option id
    "text_entry",                   # short exact answer with an explicit alias list
    "text_completion",              # ordered short-answer gaps with exact aliases
    "multi_blank_choice",           # independently selected option for each blank
    "passage_select",               # select a stable sentence/span id in a passage
}

ERROR_TYPES = {"concept", "slip", "misread", "strategy"}


class CartridgeError(ValueError):
    """A cartridge file is missing, malformed or inconsistent."""


@dataclass(frozen=True)
class Trap:
    """A known wrong path: the answer it leads to and the step where it goes wrong.

    SAT and GRE distractors are written to catch specific mistakes, so a wrong final answer
    that equals a trap's answer tells us which mistake was made. `trap_values` are the
    intermediate numbers that only appear on that wrong path (8 in "20% of 40 = 8"): the first
    line containing one is where the student left the right path.
    """

    answer: str                          # the choice letter or the value the trap leads to
    error_type: str                      # concept | slip | misread | strategy
    why: str                             # what went wrong, in student language
    corrected_step: str                  # what that step should have been
    trap_values: tuple[float, ...] = ()
    misconception: str | None = None     # id in misconceptions.LIBRARY


@dataclass(frozen=True)
class Question:
    id: str
    exam: str
    content_area: str
    skill: str
    answer_format: str
    question: str
    answer: dict[str, Any]               # {"choice": "C"} / {"value": "50"} / {"choices": [...]}
    solution: tuple[str, ...]
    choices: dict[str, str] = field(default_factory=dict)
    key_values: dict[str, float] = field(default_factory=dict)  # unknowns at the answer
    aliases: dict[str, tuple[str, ...]] = field(default_factory=dict)
    givens: tuple[str, ...] = ()         # the question as maths, e.g. "0.8*P = 40"
    faster_method: str | None = None
    traps: tuple[Trap, ...] = ()
    tolerance: float = 0.0               # absolute tolerance for numeric answers (0 = exact)
    difficulty: str | None = None
    task_type: str | None = None          # specific exam task, distinct from broad skill/domain
    # Every "A = B" line in the working claims A and B are the same expression (an identity),
    # as in "which expression is equivalent to ...?". Such lines are checked for all x, not
    # solved as equations.
    identity_lines: bool = False
    stimulus: dict[str, Any] | None = None
    evidence: dict[str, Any] | None = None
    key_check: dict[str, Any] | list[dict[str, Any]] | None = None
    provenance: dict[str, Any] | None = None
    set_id: str | None = None             # questions sharing a stimulus that are served together
    set_pos: int = 0                      # 1-based position inside its set
    learning: dict[str, Any] | None = None  # learning design (v0.22.1, Round 2); see parse_learning

    @property
    def correct_choices(self) -> set[str]:
        if "choices" in self.answer:
            return {c.upper() for c in self.answer["choices"]}
        if "choice" in self.answer:
            return {str(self.answer["choice"]).upper()}
        return set()

    @property
    def correct_value(self) -> str | None:
        value = self.answer.get("value")
        if value is None and "choice" in self.answer:
            value = self.choices.get(str(self.answer["choice"]).upper())
        return None if value is None else str(value)

    def display_answer(self) -> str:
        if self.answer_format == "word_completion":
            return "; ".join(str(x) for x in self.answer.get("parts", []))
        if self.answer_format == "word_order":
            return " ".join(self.choices[x] for x in self.answer.get("order", []))
        if self.answer_format == "matching":
            pairs = self.answer.get("pairs", {})
            return "; ".join(f"{k}: {self.choices.get(str(v).upper(), str(v))}" for k, v in pairs.items())
        if self.answer_format == "text_entry":
            return str(self.answer.get("text", "?"))
        if self.answer_format == "text_completion":
            return "; ".join(str(x) for x in self.answer.get("parts", []))
        if self.answer_format == "multi_blank_choice":
            options = (self.stimulus or {}).get("options", {})
            return "; ".join(f"{k}: {options.get(k, {}).get(str(v).upper(), str(v))}"
                             for k, v in self.answer.get("blanks", {}).items())
        if self.answer_format == "passage_select":
            span_id = str(self.answer.get("span_id", "?"))
            segments = (self.stimulus or {}).get("segments", [])
            text = next((x.get("text") for x in segments if x.get("id") == span_id), span_id)
            return f"{span_id}: {text}"
        if self.correct_choices:
            letters = ", ".join(sorted(self.correct_choices))
            if len(self.correct_choices) == 1 and self.correct_value:
                return f"{letters} ({self.correct_value})"
            return letters
        return self.correct_value or "?"


@dataclass(frozen=True)
class Cartridge:
    id: str
    name: str
    exam: str
    version: str
    content_areas: tuple[str, ...]
    skills: dict[str, dict[str, str]]    # skill id -> {"name": ..., "content_area": ...}
    answer_formats: tuple[str, ...]
    questions: dict[str, Question]
    source_note: str = ""
    path: Path | None = None

    def manifest(self) -> dict[str, Any]:
        return {"exam": self.exam, "content_areas": list(self.content_areas),
                "skills": self.skills, "answer_formats": list(self.answer_formats)}

    def item_to_question(self, item: dict[str, Any]) -> Question:
        """Validate a cartridge item (from templates.py or offbank.py) against this cartridge."""
        return _question(item, self.manifest(), f"{self.id}:item")

    def with_questions(self, items: list[dict[str, Any]]) -> "Cartridge":
        """A copy of this cartridge with extra items added (generated or extracted)."""
        extra = {q.id: q for q in (self.item_to_question(i) for i in items)}
        return Cartridge(id=self.id, name=self.name, exam=self.exam, version=self.version,
                         content_areas=self.content_areas, skills=self.skills,
                         answer_formats=self.answer_formats,
                         questions={**self.questions, **extra}, source_note=self.source_note,
                         path=self.path)

    # ------------------------------------------------------------------ search

    def search(self, text: str, *, limit: int = 5) -> list[tuple[Question, float]]:
        """Questions ranked by how closely their text matches `text` (0..1 cosine score).

        TF-IDF over words and numbers. Numbers carry extra weight: "a jacket costs $40 after a
        20% discount" and "a coat costs $60 after a 25% discount" share every word but are
        different questions. Pure Python, no index to build, fast for a few thousand questions;
        replace with a vector index if your bank is much larger (docs/03_CARTRIDGES.md).
        """
        return _SearchIndex.for_cartridge(self).search(text, limit=limit)

    def best_match(self, text: str, *, threshold: float = 0.6) -> tuple[Question, float] | None:
        """The matching question, or None when nothing is close enough to be the same question.

        A wrong match would check the student against the wrong answer key, which is worse than
        no match, so the threshold is deliberately high and the runner-up must be clearly
        behind (an ambiguous match is no match)."""
        exact = _SearchIndex.for_cartridge(self).exact(text)
        if exact is not None:
            return exact, 1.0
        ranked = self.search(text, limit=2)
        if not ranked or ranked[0][1] < threshold:
            return None
        if len(ranked) > 1 and ranked[0][1] - ranked[1][1] < 0.1:
            return None
        return ranked[0]


# ---------------------------------------------------------------------- loading


def _require(item: dict[str, Any], key: str, where: str) -> Any:
    if key not in item or item[key] in (None, ""):
        raise CartridgeError(f"{where}: missing '{key}'")
    return item[key]



def _norm_choice(value: Any) -> str:
    return " ".join(str(value).strip().casefold().split())

def _question(item: dict[str, Any], manifest: dict[str, Any], where: str) -> Question:
    qid = _require(item, "id", where)
    where = f"{where} ({qid})"
    fmt = _require(item, "answer_format", where)
    if fmt not in ANSWER_FORMATS:
        raise CartridgeError(f"{where}: unknown answer_format '{fmt}'")
    if fmt not in manifest["answer_formats"]:
        raise CartridgeError(f"{where}: answer_format '{fmt}' not declared by the cartridge")
    area = _require(item, "content_area", where)
    if area not in manifest["content_areas"]:
        raise CartridgeError(f"{where}: content_area '{area}' not declared by the cartridge")
    skill = _require(item, "skill", where)
    if skill not in manifest["skills"]:
        raise CartridgeError(f"{where}: skill '{skill}' not declared by the cartridge")
    if manifest["skills"][skill]["content_area"] != area:
        raise CartridgeError(f"{where}: skill '{skill}' belongs to another content area")
    answer = _require(item, "answer", where)
    choices = {k.upper(): str(v) for k, v in (item.get("choices") or {}).items()}
    chosen = set()
    if "choice" in answer:
        chosen = {str(answer["choice"]).upper()}
    elif "choices" in answer:
        chosen = {str(c).upper() for c in answer["choices"]}
    elif fmt in {"word_completion", "text_completion"} and isinstance(answer.get("parts"), list):
        chosen = set()
    elif fmt == "word_order" and isinstance(answer.get("order"), list):
        chosen = set()
    elif fmt == "matching" and isinstance(answer.get("pairs"), dict):
        chosen = set()
    elif fmt == "multi_blank_choice" and isinstance(answer.get("blanks"), dict):
        chosen = set()
    elif fmt == "passage_select" and isinstance(answer.get("span_id"), str):
        chosen = set()
    elif fmt == "text_entry" and isinstance(answer.get("text"), str):
        chosen = set()
    elif "value" not in answer:
        raise CartridgeError(f"{where}: answer does not match the required response shape")
    if chosen and not chosen <= set(choices):
        raise CartridgeError(f"{where}: answer {sorted(chosen)} is not among the choices")
    if fmt == "word_completion":
        parts = answer.get("parts")
        checks = item.get("key_check")
        if not isinstance(parts, list) or not parts or not all(isinstance(x, str) and x for x in parts):
            raise CartridgeError(f"{where}: word_completion needs non-empty answer.parts")
        if not isinstance(checks, list) or len(checks) != len(parts):
            raise CartridgeError(f"{where}: every completion part needs a source-word key_check")
        for i, check in enumerate(checks):
            if not isinstance(check, dict) or check.get("prefix", "") + check.get("suffix", "") != check.get("word"):
                raise CartridgeError(f"{where}: completion gap {i + 1} does not reconstruct its source word")
            if str(parts[i]).casefold() != str(check["suffix"]).casefold():
                raise CartridgeError(f"{where}: completion answer {i + 1} differs from its checked suffix")
        stim = item.get("stimulus") or {}
        if stim.get("type") != "cloze_passage" or not isinstance(stim.get("passage"), str):
            raise CartridgeError(f"{where}: word_completion needs a cloze_passage stimulus")
        for i, check in enumerate(checks, 1):
            # legacy items print four underscores; authored items print one per missing letter
            run = re.search(re.escape(f"[{i}] {check['prefix']}") + r"(_+)", stim["passage"])
            if run is None or len(run.group(1)) not in {4, len(check["suffix"])}:
                raise CartridgeError(f"{where}: numbered gap {i} is not present in the stimulus")
    if fmt == "word_order":
        order = answer.get("order")
        key_check = item.get("key_check") or {}
        if not isinstance(order, list) or not order or len(order) != len(set(order)) or set(order) != set(choices):
            raise CartridgeError(f"{where}: word_order answer must use every tile id exactly once")
        expected = " ".join(choices[x] for x in order)
        if expected != key_check.get("expected_text"):
            raise CartridgeError(f"{where}: word_order key does not reconstruct expected_text")
        if (item.get("stimulus") or {}).get("type") != "word_tiles":
            raise CartridgeError(f"{where}: word_order needs a word_tiles stimulus")
    if fmt == "matching":
        pairs = answer.get("pairs")
        prompts = (item.get("stimulus") or {}).get("prompts")
        if not isinstance(pairs, dict) or not pairs or not isinstance(prompts, dict):
            raise CartridgeError(f"{where}: matching needs answer.pairs and stimulus.prompts")
        if set(pairs) != set(prompts) or any(str(v).upper() not in choices for v in pairs.values()):
            raise CartridgeError(f"{where}: matching key must map every prompt to a displayed option")
    if fmt == "text_entry":
        accepted = answer.get("aliases", [])
        if not isinstance(answer.get("text"), str) or not answer["text"].strip():
            raise CartridgeError(f"{where}: text_entry needs answer.text")
        if not isinstance(accepted, list) or any(not isinstance(x, str) or not x.strip() for x in accepted):
            raise CartridgeError(f"{where}: text_entry aliases must be non-empty strings")
        if item.get("key_check", {}).get("type") != "text_entry" or _norm_choice(answer["text"]) not in {
                _norm_choice(x) for x in item["key_check"].get("accepted", [])}:
            raise CartridgeError(f"{where}: text_entry key is not present in its deterministic accepted set")
    if fmt == "text_completion":
        parts = answer.get("parts")
        aliases = answer.get("aliases", [[] for _ in (parts or [])])
        accepted = item.get("key_check", {}).get("accepted", [])
        if not isinstance(parts, list) or not parts or len(aliases) != len(parts):
            raise CartridgeError(f"{where}: text_completion needs parts and one alias list per gap")
        if not isinstance(accepted, list) or len(accepted) != len(parts):
            raise CartridgeError(f"{where}: text_completion needs a deterministic accepted set for each gap")
        for i, part in enumerate(parts):
            allowed = {_norm_choice(x) for x in [part, *aliases[i]]}
            checked = {_norm_choice(x) for x in accepted[i]}
            if not part or not allowed <= checked:
                raise CartridgeError(f"{where}: gap {i + 1} is not covered by its deterministic accepted set")
        if (item.get("stimulus") or {}).get("type") not in {"passage", "reading_text", "completion_form", "listening_script"}:
            raise CartridgeError(f"{where}: text_completion needs a text stimulus")
    if fmt == "multi_blank_choice":
        blanks = answer.get("blanks")
        options = (item.get("stimulus") or {}).get("options")
        if not isinstance(blanks, dict) or not blanks or not isinstance(options, dict) or set(blanks) != set(options):
            raise CartridgeError(f"{where}: multi_blank_choice needs matching answer blanks and stimulus options")
        for blank, correct in blanks.items():
            if not isinstance(options[blank], dict) or str(correct).upper() not in {str(x).upper() for x in options[blank]}:
                raise CartridgeError(f"{where}: blank {blank} key is not among its options")
    if fmt == "passage_select":
        span_id = answer.get("span_id")
        segments = (item.get("stimulus") or {}).get("segments")
        if not isinstance(segments, list) or span_id not in {x.get("id") for x in segments}:
            raise CartridgeError(f"{where}: passage_select key must identify a displayed passage segment")
    key_check = item.get("key_check") or {}
    if isinstance(key_check, dict) and key_check.get("type") == "template_answer":
        if len(chosen) != 1 or _norm_choice(choices.get(next(iter(chosen)), "")) != _norm_choice(key_check.get("correct_text", "")):
            raise CartridgeError(f"{where}: template answer does not match the keyed choice text")
    elif isinstance(key_check, dict) and key_check.get("type") == "synonym_pair":
        pair = {_norm_choice(x) for x in key_check.get("pair", [])}
        keyed = {_norm_choice(choices.get(x, "")) for x in chosen}
        if len(pair) != 2 or keyed != pair:
            raise CartridgeError(f"{where}: sentence-equivalence key does not match its curated pair")
    if fmt in {"multiple_choice", "multiple_choice_one", "multiple_choice_multi",
               "quantitative_comparison", "data_sufficiency"} and not chosen:
        raise CartridgeError(f"{where}: a {fmt} question needs a choice answer")
    if (item.get("stimulus") or {}).get("type") in {"passage", "reading_text", "segmented_passage"}:
        try:
            from prepzy_check.english_content import validate_reading_item
            validate_reading_item(item)
        except (ValueError, KeyError, TypeError) as exc:
            raise CartridgeError(f"{where}: reading evidence rejected: {exc}") from exc
    traps = []
    for t in item.get("traps") or []:
        error_type = _require(t, "error_type", where)
        if error_type not in ERROR_TYPES:
            raise CartridgeError(f"{where}: unknown trap error_type '{error_type}'")
        traps.append(Trap(answer=str(_require(t, "answer", where)).upper()
                          if str(t["answer"]).isalpha() else str(t["answer"]),
                          error_type=error_type, why=_require(t, "why", where),
                          corrected_step=t.get("corrected_step", ""),
                          trap_values=tuple(float(v) for v in t.get("trap_values") or []),
                          misconception=t.get("misconception")))
    return Question(
        id=qid, exam=manifest["exam"], content_area=area, skill=skill, answer_format=fmt,
        question=_require(item, "question", where), answer=answer,
        solution=tuple(_require(item, "solution", where)), choices=choices,
        key_values={k: float(v) for k, v in (item.get("key_values") or {}).items()},
        aliases={k: tuple(v) for k, v in (item.get("aliases") or {}).items()},
        givens=tuple(item.get("givens") or ()), faster_method=item.get("faster_method"),
        traps=tuple(traps), tolerance=float(item.get("tolerance", 0.0)),
        difficulty=item.get("difficulty"), task_type=item.get("task_type"), identity_lines=bool(item.get("identity_lines")),
        stimulus=item.get("stimulus"), evidence=item.get("evidence"),
        key_check=item.get("key_check"), provenance=item.get("provenance"),
        set_id=_set_id(item, where), set_pos=int(item.get("set_pos") or 0),
        learning=parse_learning(item.get("learning"), manifest["skills"], where,
                                step_checkable=bool(item.get("givens") and item.get("key_values"))))


STEP_CHECKABILITY = ("full", "answer_only")
COGNITIVE_DEMAND = ("recall", "procedure", "reasoning", "modelling")
_LEARNING_KEYS = {"prerequisites", "step_checkability", "remediation_objective", "hints", "transfer_eligible",
                  "cognitive_demand", "template_family"}


def parse_learning(raw: Any, skills: dict[str, Any], where: str, *, step_checkable: bool) -> dict[str, Any] | None:
    """Optional learning-design block on an item (v0.22.1, Round 2). Every field is checked here and every
    field is used: prerequisites and remediation_objective are shown with a mistake, hints form the item's hint
    ladder, transfer_eligible gates the transfer pool, step_checkability decides whether worked steps are asked
    for, cognitive_demand is reported. Evidence thresholds are NOT per item: they are versioned engine rules
    (learning.RULES_VERSION), so outcomes stay comparable across items."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise CartridgeError(f"{where}: learning must be an object")
    extra = set(raw) - _LEARNING_KEYS
    if extra:
        raise CartridgeError(f"{where}: learning has unknown fields: {', '.join(sorted(extra))}")
    out: dict[str, Any] = {}
    pre = raw.get("prerequisites")
    if pre is not None:
        if not isinstance(pre, list) or not all(isinstance(x, str) for x in pre) or len(pre) > 6:
            raise CartridgeError(f"{where}: learning.prerequisites must be a list of at most 6 skill ids")
        unknown = [x for x in pre if x not in skills]
        if unknown:
            raise CartridgeError(f"{where}: learning.prerequisites names unknown skills: {', '.join(unknown)}")
        out["prerequisites"] = list(dict.fromkeys(pre))
    sc = raw.get("step_checkability")
    if sc is not None:
        if sc not in STEP_CHECKABILITY:
            raise CartridgeError(f"{where}: learning.step_checkability must be one of {', '.join(STEP_CHECKABILITY)}")
        if sc == "full" and not step_checkable:
            raise CartridgeError(f"{where}: learning.step_checkability is full but the item has no givens and "
                                 "key_values, so code cannot check its steps")
        out["step_checkability"] = sc
    obj = raw.get("remediation_objective")
    if obj is not None:
        if not isinstance(obj, str) or not obj.strip() or len(obj) > 200:
            raise CartridgeError(f"{where}: learning.remediation_objective must be 1-200 characters")
        out["remediation_objective"] = obj.strip()
    hints = raw.get("hints")
    if hints is not None:
        if (not isinstance(hints, list) or not 1 <= len(hints) <= 4
                or not all(isinstance(h, str) and h.strip() and len(h) <= 300 for h in hints)):
            raise CartridgeError(f"{where}: learning.hints must be 1-4 hints of at most 300 characters")
        out["hints"] = [h.strip() for h in hints]
    te = raw.get("transfer_eligible")
    if te is not None:
        if not isinstance(te, bool):
            raise CartridgeError(f"{where}: learning.transfer_eligible must be true or false")
        out["transfer_eligible"] = te
    fam = raw.get("template_family")
    if fam is not None:
        if not isinstance(fam, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{1,39}", fam):
            raise CartridgeError(f"{where}: learning.template_family must be a short lowercase id (a-z, 0-9, _ . -)")
        out["template_family"] = fam
    cd = raw.get("cognitive_demand")
    if cd is not None:
        if cd not in COGNITIVE_DEMAND:
            raise CartridgeError(f"{where}: learning.cognitive_demand must be one of {', '.join(COGNITIVE_DEMAND)}")
        out["cognitive_demand"] = cd
    return out or None


def _set_id(item: dict[str, Any], where: str) -> str | None:
    sid = item.get("set_id")
    if sid is None:
        return None
    if not isinstance(sid, str) or not sid.strip():
        raise CartridgeError(f"{where}: set_id must be a non-empty string")
    if not isinstance(item.get("set_pos"), int) or item["set_pos"] < 1:
        raise CartridgeError(f"{where}: a set member needs set_pos >= 1")
    return sid


_GATED = frozenset({"sat_math", "gre_quant", "gmat_quant"})


def load_cartridge(folder: str | Path, *, include_generated: bool = True, apply_level: bool = True,
                   include_unserved: bool = False) -> Cartridge:
    folder = Path(folder)
    if os.environ.get("PREPZY_BANK_SOURCE", "files").strip().lower() == "db":
        # read-through from the bank database (docs/QUESTION_BANK_DATABASE.md): same objects, same serve gate
        from prepzy_check import bank_source
        return bank_source.load_from_db(folder, include_generated=include_generated, apply_level=apply_level,
                                        include_unserved=include_unserved)
    manifest_path = folder / "cartridge.json"
    if not manifest_path.exists():
        raise CartridgeError(f"{folder}: no cartridge.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for key in ("id", "name", "exam", "version", "content_areas", "skills", "answer_formats"):
        _require(manifest, key, str(manifest_path))
    for skill, info in manifest["skills"].items():
        if info.get("content_area") not in manifest["content_areas"]:
            raise CartridgeError(f"{manifest_path}: skill '{skill}' has an unknown content_area")
    questions: dict[str, Question] = {}
    # questions.jsonl is the hand-written bank; generated/*.jsonl holds template output
    files = [folder / "questions.jsonl",
             *(sorted((folder / "generated").glob("*.jsonl")) if include_generated else []),
             *(sorted((folder / "imported").glob("*.jsonl")) if include_generated else [])]
    # brief A3: items retired by the level audit never load; the audit's difficulty relabels apply to the rest
    level_path = folder / "retired" / "level.json"
    level = json.loads(level_path.read_text(encoding="utf-8")) \
        if include_generated and apply_level and level_path.exists() else {}
    retired_ids = set(level.get("retired_ids", ()))
    # items the integrity audit quarantined (src/prepzy_check/bank_integrity.py): source kept, never served
    qpath = folder / "retired" / "quarantine.json"
    if include_generated and qpath.exists():
        retired_ids |= set(json.loads(qpath.read_text(encoding="utf-8")).get("quarantined_ids", ()))
    # items an independent blind review rated clearly below exam level (reports/level_audit/independent/third_reviewer.md)
    bpath = folder / "retired" / "blind_review.json"
    if include_generated and bpath.exists():
        retired_ids |= set(json.loads(bpath.read_text(encoding="utf-8")).get("retired_ids", ()))
    relabel = level.get("difficulty", {})
    numbered = [(path, n, line) for path in files if path.exists()
                for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)]
    for questions_path, number, line in numbered:
        if '"review_status"' in line and '"review_status": "approved"' not in line:
            continue        # only approved content is served (draft/reviewed items never load)
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise CartridgeError(f"{questions_path}:{number}: invalid JSON: {exc}") from exc
        if item.get("id") in retired_ids:
            continue
        if item.get("id") in relabel:
            item = {**item, "difficulty": relabel[item["id"]]}
        question = _question(item, manifest, f"{questions_path}:{number}")
        if question.id in questions:
            raise CartridgeError(f"{questions_path}:{number}: duplicate id {question.id}")
        questions[question.id] = question
    if manifest["id"] in _GATED and not include_unserved:
        # the serve gate (serve_gate.py): only items whose key is proved by code, or approved by a person on record, are served
        from prepzy_check import serve_gate
        servable, _ = serve_gate.decide(folder, questions)
        questions = {i: q for i, q in questions.items() if i in servable}
    return Cartridge(id=manifest["id"], name=manifest["name"], exam=manifest["exam"],
                     version=manifest["version"],
                     content_areas=tuple(manifest["content_areas"]),
                     skills=manifest["skills"], answer_formats=tuple(manifest["answer_formats"]),
                     questions=questions, source_note=manifest.get("source_note", ""),
                     path=folder)


def load_all(root: str | Path, *, include_generated: bool = True, apply_level: bool = True,
             include_unserved: bool = False) -> dict[str, Cartridge]:
    """Every cartridge under `root` (each sub-folder with a cartridge.json)."""
    found = {}
    for manifest in sorted(Path(root).glob("*/cartridge.json")):
        cartridge = load_cartridge(manifest.parent, include_generated=include_generated, apply_level=apply_level,
                                   include_unserved=include_unserved)
        found[cartridge.id] = cartridge
    return found


# ---------------------------------------------------------------------- search

_TOKEN = re.compile(r"\d+(?:\.\d+)?|[a-z]+")
_STOP = {"a", "an", "the", "of", "is", "what", "which", "if", "and", "in", "to", "for", "it",
         "its", "be", "that", "by", "on", "at", "after", "following", "value", "then"}


def _normalise(text: str) -> str:
    stem = re.split(r"\s\([A-E]\)\s", text, maxsplit=1)[0]      # drop typed answer choices
    return " ".join(stem.lower().replace(",", "").split())


def _tokens(text: str) -> list[str]:
    tokens = []
    for token in _TOKEN.findall(text.lower().replace(",", "")):
        if token in _STOP:
            continue
        tokens.append(token)
        if token[0].isdigit():
            tokens.append(token)          # numbers count twice: they identify the question
    return tokens


class _SearchIndex:
    # id(cartridge) -> (weak reference to that cartridge, its index). The weak reference guards
    # against a recycled id: the CMS replaces Cartridge objects when it publishes an overlay
    # (cms_content.py), and a new object may reuse a freed object's id.
    _cache: dict[int, tuple[Any, _SearchIndex]] = {}

    def __init__(self, cartridge: Cartridge) -> None:
        self._questions = list(cartridge.questions.values())
        # The question text only: a student types or photographs the question, rarely the
        # choices, and indexing the choices would pull an exact match below the threshold.
        docs = [Counter(_tokens(q.question)) for q in self._questions]
        df: Counter[str] = Counter()
        for doc in docs:
            df.update(doc.keys())
        n = len(docs)
        self._idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self._vectors = [self._vector(doc) for doc in docs]
        self._by_text: dict[str, Question] = {}
        self._ambiguous: set[str] = set()
        for q in self._questions:
            key = _normalise(q.question)
            if key in self._by_text:
                self._ambiguous.add(key)        # the same words on two questions (figure items: the figure differs)
            else:
                self._by_text[key] = q

    def _vector(self, counts: Counter[str]) -> dict[str, float]:
        vec = {t: c * self._idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def exact(self, text: str) -> Question | None:
        """Exact match on the normalised stem: with hundreds of template siblings that differ
        only in their numbers, fuzzy ranking alone is (safely) ambiguous."""
        key = _normalise(text)
        # Two questions with identical wording (a figure carries the numbers) cannot be told apart by text: no match
        # is safer than the first one, whose answer key would be wrong for the other.
        return None if key in self._ambiguous else self._by_text.get(key)

    @classmethod
    def for_cartridge(cls, cartridge: Cartridge) -> _SearchIndex:
        key = id(cartridge)
        hit = cls._cache.get(key)
        if hit is None or hit[0]() is not cartridge:
            hit = (weakref.ref(cartridge), cls(cartridge))
            cls._cache[key] = hit
        return hit[1]

    @classmethod
    def invalidate(cls, cartridge: Cartridge | None) -> None:
        """Forget the index of a cartridge object that was replaced (CMS overlays)."""
        if cartridge is not None:
            hit = cls._cache.get(id(cartridge))
            if hit is not None and hit[0]() in (cartridge, None):
                cls._cache.pop(id(cartridge), None)

    def search(self, text: str, *, limit: int) -> list[tuple[Question, float]]:
        query = self._vector(Counter(_tokens(text)))
        scored = [(q, sum(w * vec.get(t, 0.0) for t, w in query.items()))
                  for q, vec in zip(self._questions, self._vectors, strict=True)]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return [(q, round(s, 3)) for q, s in scored[:limit] if s > 0]
