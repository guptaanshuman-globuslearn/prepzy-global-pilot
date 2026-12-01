"""CMS content workflow (docs/48_CMS.md section 4): items, validation, revisions, overlays, export.

Source of truth
  Cartridge files stay the baseline (reviewed in git). A *published* revision becomes a row in
  `content_published` that replaces the file version of that item, or adds a new item, in the live
  `app.state.cartridges` dict that practice, mocks, learning, memory, reports and the checker all hold
  by reference. An overlay therefore never edits a Question in place: the Cartridge object for that id
  is rebuilt (file questions + every overlay row of that cartridge, same order, new items appended) and
  swapped into the dict, and the search index of the replaced object is dropped.

Convergence across processes
  Every publish bumps `cms_meta.content_version` in the same transaction. Each process applies all
  overlays at start-up and re-applies them when it sees a new version; `maybe_refresh()` reads the
  version at most every REFRESH_SECONDS (an HTTP middleware in api.py calls it), so several app
  processes converge within about five seconds.

Validation (code, on every save, submit, review pass and approve)
  `ContentService.validate` returns {ok, errors:[{code,message,field}], warnings:[...], content_hash}.
  Errors block submit, review pass and approve; warnings need the reviewer's `warnings_ack`.
  Codes: see VALIDATION_CODES.

Item <-> dict
  `question_to_item(q)` is the faithful inverse of `cartridge._question` (round-trip tested over every
  cartridge). The editable item of a file question is its raw JSONL record when that record loads to the
  same Question (it keeps machine-proof blocks such as `logic` and `ds` that Question does not carry),
  otherwise `question_to_item(q)`.

Export
  `python -m prepzy_check.cms_content export --out FILE` writes the published overlays as JSONL for a
  developer to fold into the cartridge files. It never edits cartridge files.
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import hashlib
import json
import logging
import os
import re
import secrets
import sys
import threading
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from prepzy_check.cartridge import (
    Cartridge,
    CartridgeError,
    Question,
    _question,
    _SearchIndex,
)
from prepzy_check.cms_common import author_kind, content_hash

log = logging.getLogger("prepzy.cms.content")

STATES = ("draft", "in_review", "changes_requested", "reviewed", "published", "rejected", "withdrawn",
          "superseded")
OPEN_STATES = ("draft", "in_review", "changes_requested", "reviewed")
EDITABLE_STATES = ("draft", "changes_requested")
DECISIONS = ("pass", "request_changes", "reject")
VERDICTS = ("pass", "needs_fix", "fail")
CHECKLIST = ("key_correct", "one_defensible_answer", "explanation_correct", "traps_correct", "wording_clear",
             "original")
VERSION_KEY = "content_version"
REFRESH_SECONDS = 5.0
NOTE_MAX = 2000
COMMENT_MAX = 4000
STALE_NOTE = ("The live item changed after this revision was started. The author must rebase it "
              "(PUT with rebase: true), check the diff and resubmit.")

CHOICE_FORMATS = {"multiple_choice", "multiple_choice_one", "multiple_choice_multi", "quantitative_comparison",
                  "data_sufficiency"}
NUMERIC_FORMATS = {"numeric_entry", "student_produced_response"}

# Every code the validator can emit, with its default severity. Codes from content_audit keep that
# module's own severity (it is listed here for the UI's message table).
VALIDATION_CODES: dict[str, str] = {
    # shape
    "not_an_object": "error", "id_mismatch": "error", "schema_invalid": "error", "id_collision": "error",
    # content_audit.audit_question / audit_cartridge
    "english_item_without_traps": "error", "english_distractor_without_trap": "error",
    "english_trap_unmapped": "error", "english_trap_unknown_misconception": "error",
    "english_trap_generic_explanation": "error", "english_trap_not_specific": "error",
    "english_shared_trap_explanation": "error", "missing_choice_key": "error", "key_not_in_choices": "error",
    "choice_cardinality": "error", "multi_choice_empty": "error", "missing_numeric_key": "error",
    "trap_equals_answer": "error", "weak_trap_explanation": "warning", "unmapped_trap": "warning",
    "empty_solution": "error", "empty_question": "error", "no_machine_key": "warning",
    "missing_provenance": "error", "reading_literal_lookup": "error", "key_length_cue": "warning",
    "reading_evidence_invalid": "error", "ielts_key_invalid": "error", "bad_difficulty": "error",
    # key verification by the code students are marked with
    "key_not_accepted": "error", "trap_accepted": "error", "key_not_machine_checked": "warning",
    # machine key proofs carried by the item
    "givens_false_at_key": "error", "logic_key_unproven": "error", "ds_key_mismatch": "error",
    "listening_evidence_invalid": "error", "parallel_form_invalid": "error",
    # provenance
    "provenance_rejected": "error",
    # fixed forms (IELTS full tests, TOEFL Form A)
    "fixed_form_answer_format": "error", "fixed_form_position": "error", "fixed_form_new_item": "error",
    # serving hygiene
    "duplicate_question": "warning",
}

# content_audit codes -> the item field the UI should highlight
_AUDIT_FIELDS = {
    "english_item_without_traps": "traps", "english_distractor_without_trap": "traps",
    "english_trap_unmapped": "traps", "english_trap_unknown_misconception": "traps",
    "english_trap_generic_explanation": "traps", "english_trap_not_specific": "traps",
    "english_shared_trap_explanation": "traps", "missing_choice_key": "answer", "key_not_in_choices": "answer",
    "choice_cardinality": "answer", "multi_choice_empty": "answer", "missing_numeric_key": "answer",
    "trap_equals_answer": "traps", "weak_trap_explanation": "traps", "unmapped_trap": "traps",
    "empty_solution": "solution", "empty_question": "question", "no_machine_key": "key_check",
    "missing_provenance": "provenance", "reading_literal_lookup": "evidence", "key_length_cue": "choices",
    "reading_evidence_invalid": "evidence", "ielts_key_invalid": "evidence", "bad_difficulty": "difficulty",
}
_TRAP_INDEX = re.compile(r"\btrap (\d+)\b")


def _h8(x: Any) -> str:
    """Short hash of an item (dict or its JSON) for audit before/after ids."""
    blob = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


class ContentError(Exception):
    """A content action is not allowed. status: 404 not found, 403 forbidden, 409 conflict, 422 invalid."""

    def __init__(self, status: int, message: str, **extra: Any) -> None:
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra


# ====================================================================== item <-> dict

_GATED_BANKS = frozenset({"sat_math", "gre_quant", "gmat_quant"})


def _trap_to_dict(t: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"answer": t.answer, "error_type": t.error_type, "why": t.why,
                           "corrected_step": t.corrected_step}
    if t.trap_values:
        out["trap_values"] = list(t.trap_values)
    if t.misconception is not None:
        out["misconception"] = t.misconception
    return out


def question_to_item(q: Question) -> dict[str, Any]:
    """The cartridge JSONL item for a Question: `_question(question_to_item(q), manifest)` equals q.
    Containers are deep-copied, so editing the dict never touches the served Question."""
    item: dict[str, Any] = {"id": q.id, "exam": q.exam, "content_area": q.content_area, "skill": q.skill,
                            "answer_format": q.answer_format, "question": q.question,
                            "answer": copy.deepcopy(q.answer), "solution": list(q.solution)}
    if q.choices:
        item["choices"] = dict(q.choices)
    if q.key_values:
        item["key_values"] = dict(q.key_values)
    if q.aliases:
        item["aliases"] = {k: list(v) for k, v in q.aliases.items()}
    if q.givens:
        item["givens"] = list(q.givens)
    if q.faster_method is not None:
        item["faster_method"] = q.faster_method
    if q.traps:
        item["traps"] = [_trap_to_dict(t) for t in q.traps]
    if q.tolerance:
        item["tolerance"] = q.tolerance
    if q.difficulty is not None:
        item["difficulty"] = q.difficulty
    if q.task_type is not None:
        item["task_type"] = q.task_type
    if q.identity_lines:
        item["identity_lines"] = True
    for name in ("stimulus", "evidence", "key_check", "provenance"):
        value = getattr(q, name)
        if value is not None:
            item[name] = copy.deepcopy(value)
    if q.set_id is not None:
        item["set_id"] = q.set_id
    if q.set_id is not None or q.set_pos:
        item["set_pos"] = q.set_pos
    return item


def item_to_question(cart: Cartridge, item: dict[str, Any]) -> Question:
    return cart.item_to_question(item)


def _source_files(folder: Path) -> list[Path]:
    """The files load_cartridge reads, in its order."""
    return [folder / "questions.jsonl", *sorted((folder / "generated").glob("*.jsonl")),
            *sorted((folder / "imported").glob("*.jsonl"))]


def raw_records(cart: Cartridge) -> dict[str, tuple[dict[str, Any], str]]:
    """{item id: (raw JSONL record, file path)} for the served records of a loaded cartridge."""
    out: dict[str, tuple[dict[str, Any], str]] = {}
    if cart.path is None:
        return out
    for path in _source_files(Path(cart.path)):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or ('"review_status"' in line and '"review_status": "approved"' not in line):
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict) and isinstance(rec.get("id"), str):
                out.setdefault(rec["id"], (rec, str(path)))
    return out


def _snippet(text: str, n: int = 140) -> str:
    flat = " ".join(str(text).split())
    return flat if len(flat) <= n else flat[: n - 1].rstrip() + "…"


def field_diff(before: dict[str, Any] | None, after: dict[str, Any]) -> list[dict[str, Any]]:
    """Top-level fields that differ: [{field, before, after}] (before None for a new item)."""
    before = before or {}
    out = []
    for key in sorted(set(before) | set(after)):
        if key in ("id",):
            continue
        a, b = before.get(key), after.get(key)
        if json.dumps(a, sort_keys=True, default=str) != json.dumps(b, sort_keys=True, default=str):
            out.append({"field": key, "before": a, "after": b})
    return out


# ====================================================================== fixed forms

def fixed_form_position(cartridge_id: str, q: Question) -> dict[str, Any] | None:
    """Where an item sits in a fixed form (IELTS full tests, TOEFL Form A), or None.
    Fixed forms are assembled from these fields (mocks.forms / _form_items / toefl_module_ids)."""
    from prepzy_check.mocks import FULL_EXAMS, TOEFL_FORM, TOEFL_MOCKS
    ev = q.evidence or {}
    for exam_id, spec in FULL_EXAMS.items():
        f = spec.get("forms")
        if (f and f["cartridge"] == cartridge_id and q.content_area == f["area"] and ev.get("test")
                and ev.get("variant") == f.get("variant")):
            return {"form": exam_id, "test": ev.get("test"), "n": ev.get("n"), "content_area": q.content_area,
                    "variant": ev.get("variant")}
    prov = q.provenance or {}
    if cartridge_id == "toefl_english" and prov.get("form") == TOEFL_FORM:
        for section, spec in TOEFL_MOCKS.items():
            if q.content_area == spec["area"] and q.task_type in spec["tasks"]:
                return {"form": f"toefl_{section}", "toefl_form": TOEFL_FORM, "module": prov.get("module"),
                        "task_type": q.task_type, "content_area": q.content_area, "set_id": q.set_id,
                        "set_pos": q.set_pos}
    return None


# ====================================================================== validation

def _issue(code: str, message: str, field: str = "") -> dict[str, str]:
    return {"code": code, "message": message, "field": field}


def _key_responses(q: Question) -> list[Any] | None:
    """Responses that state the key, in the shape students send them (practice.grade); None when the
    format has no machine-gradable key."""
    a, fmt = q.answer, q.answer_format
    if fmt in CHOICE_FORMATS:
        letters = sorted(q.correct_choices)
        return [letters if fmt == "multiple_choice_multi" else letters[0]] if letters else None
    if fmt in NUMERIC_FORMATS:
        return [str(q.correct_value)] if q.correct_value is not None else None
    if fmt in ("word_completion", "text_completion"):
        return [list(a.get("parts") or [])]
    if fmt == "word_order":
        return [list(a.get("order") or [])]
    if fmt == "matching":
        return [dict(a.get("pairs") or {})]
    if fmt == "multi_blank_choice":
        return [dict(a.get("blanks") or {})]
    if fmt == "text_entry":
        return [str(a.get("text", "")), *[str(x) for x in a.get("aliases", [])]]
    if fmt == "passage_select":
        return [str(a.get("span_id", ""))]
    return None


def _checker_says(q: Question, response: Any) -> str | None:
    """The photo/typed checker's verdict (answers.check_answer) for a choice or numeric response."""
    from prepzy_check.answers import StudentAnswer, check_answer, to_number
    if q.answer_format in CHOICE_FORMATS:
        letters = response if isinstance(response, list) else [response]
        student = StudentAnswer(line=0, letters=frozenset(str(x).upper() for x in letters), raw=",".join(letters))
    elif q.answer_format in NUMERIC_FORMATS:
        value = to_number(str(response))
        if value is None:
            return None
        student = StudentAnswer(line=0, value=value, raw=str(response))
    else:
        return None
    return check_answer(q, student).status


def _verify_key(q: Question, errors: list, warnings: list) -> None:
    """The item's own key must be accepted, and every trap answer rejected, by the code students are
    marked with: practice.grade (practice, mocks, the learning loop) and, for choice and numeric
    formats, answers.check_answer (the typed and photo checker)."""
    from prepzy_check.practice import grade
    responses = _key_responses(q)
    if not responses:
        warnings.append(_issue("key_not_machine_checked",
                               f"no machine check builds a response for the {q.answer_format} key", "answer"))
        return
    for resp in responses:
        try:
            ok = grade(q, resp).correct
        except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
            errors.append(_issue("key_not_accepted", f"the marking code cannot read the item's own key: {exc}",
                                 "answer"))
            return
        if not ok:
            errors.append(_issue("key_not_accepted",
                                 f"the marking code does not accept the item's own key ({resp!r})", "answer"))
        status = _checker_says(q, resp)
        if status not in (None, "correct"):
            errors.append(_issue("key_not_accepted",
                                 f"the answer checker marks the item's own key ({resp!r}) {status}", "answer"))
    for i, t in enumerate(q.traps):
        trap_resp: Any = t.answer
        if q.answer_format == "multiple_choice_multi":
            trap_resp = [x for x in re.split(r"[\s,;]+", str(t.answer).upper()) if x]
        try:
            accepted = grade(q, trap_resp).correct
        except (ValueError, TypeError, KeyError, ArithmeticError):
            accepted = False
        if not accepted and _checker_says(q, trap_resp) == "correct":
            accepted = True
        if accepted:
            errors.append(_issue("trap_accepted",
                                 f"trap {i} answer {t.answer!r} is marked correct by the marking code",
                                 f"traps[{i}].answer"))


def _verify_machine_proofs(cart: Cartridge, q: Question, item: dict[str, Any], errors: list,
                           warnings: list) -> None:
    """Key proofs the item carries: givens at the key values (key_check), truth-table logic,
    data-sufficiency analysis, listening transcripts, parallel-reasoning forms."""
    if q.key_values and q.givens:
        from prepzy_check.key_check import check_key_values
        try:
            res = check_key_values(q, list(q.givens))
        except Exception as exc:                      # noqa: BLE001 - a parser failure is a finding, not a crash
            errors.append(_issue("givens_false_at_key", f"the givens could not be checked: {exc}", "givens"))
        else:
            for w in res.wrong:
                errors.append(_issue("givens_false_at_key",
                                     f"given {w.line + 1} is not true at the key: {w.evidence or w.reason}",
                                     f"givens[{w.line}]"))
    if isinstance(item.get("logic"), dict):
        from prepzy_check.logic import reverify
        try:
            problems = reverify(item)
        except Exception as exc:                      # noqa: BLE001
            problems = [f"could not re-prove: {exc}"]
        for p in problems:
            errors.append(_issue("logic_key_unproven", f"truth-table proof: {p}", "logic"))
    ds = item.get("ds")
    if isinstance(ds, dict) and q.answer_format == "data_sufficiency":
        from prepzy_check.ds import analyse
        try:
            res = analyse(ds["unknown"], list(ds.get("s1") or []), list(ds.get("s2") or []),
                          list(ds.get("constraints") or []))
            if res.answer not in q.correct_choices:
                errors.append(_issue("ds_key_mismatch",
                                     f"data-sufficiency analysis gives {res.answer}, the key is "
                                     f"{', '.join(sorted(q.correct_choices))}", "answer"))
        except Exception as exc:                      # noqa: BLE001
            errors.append(_issue("ds_key_mismatch", f"the statements could not be analysed: {exc}", "ds"))
    ev = item.get("evidence") or {}
    if isinstance(ev, dict) and ev.get("contract") == "listening_v1":
        from prepzy_check.toefl_ms import validate_listening_item
        try:
            validate_listening_item(item)
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(_issue("listening_evidence_invalid", str(exc), "evidence"))
    if isinstance(ev, dict) and isinstance(ev.get("form"), dict) and cart.id == "lsat":
        from prepzy_check.lsat_v17_lr import reverify_parallel
        try:
            reverify_parallel(item)
        except Exception as exc:                      # noqa: BLE001
            errors.append(_issue("parallel_form_invalid", str(exc), "evidence.form"))


def _audit(cart: Cartridge, q: Question, errors: list, warnings: list,
           shared_whys: dict[str, str] | None) -> None:
    from prepzy_check.content_audit import (
        ENGLISH_CARTRIDGES,
        ContentAudit,
        _normalised,
        audit_question,
    )
    audit = ContentAudit()
    try:
        audit_question(cart, q, audit)
    except Exception as exc:                          # noqa: BLE001 - malformed data the audit did not expect
        errors.append(_issue("schema_invalid", f"content audit could not read the item: {exc}", ""))
        return
    for issue in [*audit.errors, *audit.warnings]:
        fld = _AUDIT_FIELDS.get(issue.code, "")
        m = _TRAP_INDEX.search(issue.message)
        if m and fld == "traps":
            fld = f"traps[{m.group(1)}]"
        (errors if issue.severity == "error" else warnings).append(_issue(issue.code, issue.message, fld))
    if cart.id in ENGLISH_CARTRIDGES and shared_whys is not None:
        for i, t in enumerate(q.traps):
            owner = shared_whys.get(_normalised(t.why))
            if owner and owner != q.id:
                errors.append(_issue("english_shared_trap_explanation",
                                     f"trap {i} explanation is identical to the one in {owner}", f"traps[{i}].why"))


def _provenance(item: dict[str, Any], errors: list) -> None:
    from prepzy_check.provenance import check_item
    if not isinstance(item.get("provenance"), dict):
        errors.append(_issue("provenance_rejected", "the item needs a provenance record "
                             "(source: original_author, original_template, licensed, public_domain, model_generated)", "provenance"))
        return
    verdict = check_item(item)
    if not verdict.allowed:
        errors.append(_issue("provenance_rejected", "; ".join(verdict.reasons) or "provenance not allowed",
                             "provenance"))


def validate_item(cart: Cartridge, item: Any, *, item_id: str | None = None, base: Question | None = None,
                  is_new: bool = False, taken_ids: Callable[[str], bool] | None = None,
                  shared_whys: dict[str, str] | None = None, live: Cartridge | None = None) -> dict[str, Any]:
    """Run every code check on one item. `base` is the live version of the item being edited (fixed-form
    guard); `taken_ids(id)` says whether a new item's id is already used; `live` is the served cartridge
    (duplicate-stem warning)."""
    errors: list[dict] = []
    warnings: list[dict] = []
    if not isinstance(item, dict):
        return {"ok": False, "errors": [_issue("not_an_object", "the item must be a JSON object")],
                "warnings": [], "content_hash": None}
    if item_id is not None and item.get("id") != item_id:
        errors.append(_issue("id_mismatch", f"the item id must be {item_id}", "id"))
    if "exam" in item and str(item["exam"]) != cart.exam:
        # the reading validators read item["exam"] (choice count); it must be the cartridge's exam
        return {"ok": False, "errors": errors + [_issue("schema_invalid", f"exam must be {cart.exam}", "exam")],
                "warnings": warnings, "content_hash": None}
    try:
        q = cart.item_to_question(item)
    except CartridgeError as exc:
        msg = str(exc)
        msg = re.sub(r"^[^:]*:item(?: \([^)]*\))?: ", "", msg)
        return {"ok": False, "errors": errors + [_issue("schema_invalid", msg, _schema_field(msg))],
                "warnings": warnings, "content_hash": None}
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        return {"ok": False, "errors": errors + [_issue("schema_invalid", f"malformed item: {exc}")],
                "warnings": warnings, "content_hash": None}
    _audit(cart, q, errors, warnings, shared_whys)
    _verify_key(q, errors, warnings)
    before = len(errors)
    _verify_machine_proofs(cart, q, item, errors, warnings)
    if len(errors) == before and (isinstance(item.get("logic"), dict) or isinstance(item.get("ds"), dict)):
        # content_audit does not know these proof blocks: a proven key is a machine key
        warnings[:] = [w for w in warnings if w["code"] != "no_machine_key"]
    _provenance(item, errors)
    # fixed forms: an item keeps its answer format and its place; new items never join a form
    here = fixed_form_position(cart.id, q)
    if base is not None and not is_new:
        was = fixed_form_position(cart.id, base)
        if was is not None:
            if q.answer_format != base.answer_format:
                errors.append(_issue("fixed_form_answer_format",
                                     f"this item is in the fixed form {was['form']}: its answer format must stay "
                                     f"{base.answer_format}", "answer_format"))
            if here != was:
                errors.append(_issue("fixed_form_position",
                                     f"this item is in the fixed form {was['form']}: its position fields "
                                     f"({', '.join(k for k in was if k != 'form')}) must not change", "evidence"))
        elif here is not None:
            errors.append(_issue("fixed_form_position", f"an existing item cannot be moved into the fixed form "
                                 f"{here['form']}", "evidence"))
    elif here is not None:
        errors.append(_issue("fixed_form_new_item", f"a new item cannot join the fixed form {here['form']} "
                             "(the form's length and order are fixed)", "evidence"))
    if is_new and taken_ids is not None and taken_ids(q.id):
        errors.append(_issue("id_collision", f"the id {q.id} is already used in {cart.id}", "id"))
    if live is not None and q.question.strip():
        twin = _SearchIndex.for_cartridge(live).exact(q.question)
        if twin is not None and twin.id != q.id:
            warnings.append(_issue("duplicate_question",
                                   f"the question text is the same as {twin.id}; the checker cannot tell them "
                                   "apart when a student types it", "question"))
    return {"ok": not errors, "errors": errors, "warnings": warnings, "content_hash": content_hash(q),
            "learning": learning_summary(q)}


def learning_summary(q: Question) -> dict[str, Any]:
    """What evidence this item can give the learning engine (shown in the CMS editor, dev(6) review): whether
    code can check the student's steps, and the learning design the author wrote."""
    design = dict(q.learning or {})
    checkable = bool(q.givens and q.key_values)
    declared = design.get("step_checkability")
    return {"step_checkability": declared or ("full" if checkable else "answer_only"),
            "declared": declared is not None, "design": design}


def _schema_field(msg: str) -> str:
    m = re.search(r"missing '(\w+)'", msg)
    if m:
        return m.group(1)
    for f in ("answer_format", "content_area", "skill", "answer", "choices", "traps", "stimulus", "key_check",
              "set_id", "set_pos", "learning"):
        if f.replace("_", " ") in msg or f in msg:
            return f
    return ""


def summary_of(validation: dict[str, Any] | None) -> str:
    """'ok' | 'warnings' | 'errors' | 'not_run'."""
    if not validation or "ok" not in validation:
        return "not_run"
    if validation.get("errors"):
        return "errors"
    return "warnings" if validation.get("warnings") else "ok"


# ====================================================================== the service

def _now_sql() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())


class ContentService:
    """Content workflow over one Store and the live cartridges dict (shared by reference)."""

    def __init__(self, store, cartridges: dict[str, Cartridge], *, auth=None,
                 extras: dict[str, Any] | None = None, apply: bool = True) -> None:
        self.db, self.carts, self.auth = store, cartridges, auth
        self.extras = extras if extras is not None else {}
        self.base: dict[str, Cartridge] = dict(cartridges)        # file versions, before any overlay
        self.refresh_seconds = REFRESH_SECONDS
        self._lock = threading.RLock()
        self._raw: dict[str, dict[str, tuple[dict, str]]] = {}
        self._vcache: dict[tuple[str, str], dict] = {}            # (cartridge, content_hash) -> validation
        self._hcache: dict[tuple[str, str], tuple[Question, str]] = {}
        self._kcache: dict[tuple[str, str], tuple[Question, str]] = {}
        self._whys: dict[str, tuple[Any, dict[str, str]]] = {}
        self._overlay: dict[str, dict[str, int]] = {}            # cartridge -> {item_id: revision_id}
        self._held: dict[str, tuple[Any, dict[str, Question], dict[str, dict]]] = {}   # cartridge -> (base, unserved, tiers)
        self._version: int | None = None
        self._checked = 0.0
        if apply:
            self.apply_overlays()

    # ------------------------------------------------------------------ overlays
    def _read_version(self) -> int:
        try:
            row = self.db.one("SELECT value FROM cms_meta WHERE key=?", (VERSION_KEY,))
        except Exception:                                         # noqa: BLE001 - no table yet: nothing published
            return 0
        try:
            return int(row["value"]) if row else 0
        except (TypeError, ValueError):
            return 0

    def apply_overlays(self) -> int:
        """Rebuild every cartridge that has (or had) overlay rows from its file version plus the rows.
        Returns the content version applied."""
        with self._lock:
            version = self._read_version()
            try:
                rows = self.db.all("SELECT cartridge, item_id, revision_id, item_json FROM content_published "
                                   "ORDER BY cartridge, published_at, revision_id")
            except Exception:                                     # noqa: BLE001
                rows = []
            by: dict[str, list] = {}
            for r in rows:
                by.setdefault(r["cartridge"], []).append(r)
            for cid in set(by) | set(self._overlay):
                self._rebuild(cid, by.get(cid, []))
            self._version = version
            self._checked = time.monotonic()
            return version

    def _rebuild(self, cid: str, rows: list) -> None:
        base = self.base.get(cid)
        if base is None:
            return
        questions = dict(base.questions)
        applied: dict[str, int] = {}
        manifest = base.manifest()
        retired: set[str] = set()
        level_path = getattr(base, "path", None) and base.path / "retired" / "level.json"
        if level_path and level_path.exists():                 # round 3: a retired item stays retired after a CMS edit
            retired = set(json.loads(level_path.read_text(encoding="utf-8")).get("retired_ids", ()))
        quar_path = getattr(base, "path", None) and base.path / "retired" / "quarantine.json"
        if quar_path and quar_path.exists():                   # the integrity audit's quarantine also survives a CMS edit
            retired |= set(json.loads(quar_path.read_text(encoding="utf-8")).get("quarantined_ids", ()))
        for r in rows:
            if r["item_id"] in retired:
                continue
            try:
                q = _question(json.loads(r["item_json"]), manifest, f"cms:{cid}:{r['revision_id']}")
            except (CartridgeError, ValueError, TypeError, KeyError) as exc:
                log.error("published CMS item %s/%s (revision %s) no longer loads, file version kept: %s",
                          cid, r["item_id"], r["revision_id"], exc)
                continue
            if cid in _GATED_BANKS:
                # a CMS revision is a person's published edit (approved on record), but it still has to pass the structural checks
                from prepzy_check import serve_gate
                bad = list(serve_gate.structural_errors(q))
                # the gate's own rule: a CMS edit is served only if code proves its key. A person's click is not a proof; an item
                # that cannot be proved stays out of circulation until a human approval is on record in review/decisions.jsonl.
                proved, why = serve_gate.key_is_proved(q)
                if not proved and q.id not in self.person_approvals(cid, base.path):
                    bad.append(f"key not proved by code and no person's approval on record ({why})")
                if bad:
                    log.error("published CMS item %s/%s is not served: %s", cid, r["item_id"], ", ".join(bad))
                    continue
            questions[q.id] = q
            applied[q.id] = int(r["revision_id"])
        new = dataclasses.replace(base, questions=questions) if applied else base
        old = self.carts.get(cid)
        self.carts[cid] = new
        if old is not new:
            _SearchIndex.invalidate(old)
        if applied:
            self._overlay[cid] = applied
        else:
            self._overlay.pop(cid, None)

    def maybe_refresh(self, *, force: bool = False) -> bool:
        """Re-apply overlays when another process published (content_version changed). Reads the version
        at most every `refresh_seconds`. True when overlays were re-applied."""
        now = time.monotonic()
        if not force and now - self._checked < self.refresh_seconds:
            return False
        with self._lock:
            self._checked = now
            if self._read_version() == self._version:
                return False
            self.apply_overlays()
            return True

    def source_of(self, cid: str, item_id: str) -> str:
        return "cms" if item_id in self._overlay.get(cid, {}) else "file"

    def overlay_revision(self, cid: str, item_id: str) -> int | None:
        return self._overlay.get(cid, {}).get(item_id)

    # ------------------------------------------------------------------ items
    def cartridge(self, cid: str) -> Cartridge:
        cart = self.carts.get(cid)
        if cart is None:
            raise ContentError(404, "no such item")
        return cart

    def question(self, cid: str, item_id: str) -> Question:
        q = self.cartridge(cid).questions.get(item_id)
        if q is None:
            raise ContentError(404, "no such item")
        return q

    def held_back(self, cid: str, item_id: str) -> tuple[Question, dict[str, str]] | None:
        """(question, {"tier", "reason"}) for an item of an open bank that the serve gate withholds from students, else
        None. Read-only: the CMS shows it so staff can see why it is held back; nothing here serves or publishes it."""
        cart = self.cartridge(cid)
        if cid not in _GATED_BANKS or item_id in cart.questions:
            return None
        base = self.base.get(cid)
        path = getattr(base, "path", None)
        if base is None or not path:
            return None
        hit = self._held.get(cid)
        if hit is None or hit[0] is not base:
            from prepzy_check import serve_gate
            from prepzy_check.cartridge import load_cartridge
            try:
                full = load_cartridge(path, include_unserved=True)
                if os.environ.get("PREPZY_BANK_SOURCE", "files").strip().lower() == "db":
                    tiers = serve_gate.decide_with(self.person_approvals(cid, path), full.questions)[1]
                else:
                    tiers = serve_gate.decide(Path(path), full.questions)[1]     # cached by the load that served the bank
            except Exception:                                    # noqa: BLE001 - cannot judge: show nothing extra
                log.exception("held-back items of %s could not be loaded", cid)
                return None
            unserved = {i: q for i, q in full.questions.items() if i not in base.questions}
            hit = (base, unserved, tiers)
            with self._lock:
                self._held[cid] = hit
        q = hit[1].get(item_id)
        if q is None:
            return None
        t = hit[2].get(item_id) or {}
        tier, reason = str(t.get("tier") or ""), str(t.get("reason") or "")
        if tier in ("key_proved", "approved_on_record") or not tier:
            tier, reason = "not_served", "not in the served bank (replaced by a CMS revision or no longer loaded)"
        return q, {"tier": tier, "reason": reason}

    def question_or_held(self, cid: str, item_id: str) -> tuple[Question, dict[str, str] | None]:
        """The served question, or a held-back one with why it is held back (404 when neither)."""
        try:
            return self.question(cid, item_id), None
        except ContentError:
            got = self.held_back(cid, item_id)
            if got is None:
                raise
            return got

    def hash_of(self, cid: str, q: Question) -> str:
        hit = self._hcache.get((cid, q.id))
        if hit is None or hit[0] is not q:
            hit = (q, content_hash(q))
            self._hcache[(cid, q.id)] = hit
        return hit[1]

    def kind_of(self, cid: str, q: Question) -> str:
        hit = self._kcache.get((cid, q.id))
        if hit is None or hit[0] is not q:
            hit = (q, author_kind(q))
            self._kcache[(cid, q.id)] = hit
        return hit[1]

    def _raw_for(self, cid: str) -> dict[str, tuple[dict, str]]:
        if cid not in self._raw:
            base = self.base.get(cid)
            self._raw[cid] = raw_records(base) if base is not None else {}
        return self._raw[cid]

    def item_dict(self, cid: str, item_id: str) -> dict[str, Any]:
        """The editable item for what is live now: the published overlay record, else the raw file record
        when it loads to the live Question, else question_to_item."""
        q = self.question(cid, item_id)
        rev = self.overlay_revision(cid, item_id)
        if rev is not None:
            row = self.db.one("SELECT item_json FROM content_published WHERE cartridge=? AND item_id=?",
                              (cid, item_id))
            if row:
                return json.loads(row["item_json"])
        raw = self._raw_for(cid).get(item_id)
        if raw is not None:
            try:
                if _question(raw[0], self.base[cid].manifest(), "raw") == q:
                    item = copy.deepcopy(raw[0])
                    item.setdefault("exam", q.exam)        # every saved item names its exam (reading checks)
                    return item
            except (CartridgeError, ValueError, TypeError, KeyError):
                pass
        return question_to_item(q)

    def _shared_whys(self, cid: str) -> dict[str, str]:
        from prepzy_check.content_audit import ENGLISH_CARTRIDGES, _normalised
        cart = self.cartridge(cid)
        if cid not in ENGLISH_CARTRIDGES:
            return {}
        hit = self._whys.get(cid)
        if hit is None or hit[0] is not cart:
            owner: dict[str, str] = {}
            for q in cart.questions.values():
                for t in q.traps:
                    owner.setdefault(_normalised(t.why), q.id)
            hit = (cart, owner)
            self._whys[cid] = hit
        return hit[1]

    def _id_taken(self, cid: str, exclude_revision: int | None = None) -> Callable[[str], bool]:
        def taken(item_id: str) -> bool:
            if item_id in self.cartridge(cid).questions or item_id in self._raw_for(cid):
                return True
            row = self.db.one("SELECT id FROM content_revisions WHERE cartridge=? AND item_id=? AND is_new=1 "
                              "AND id<>? AND state IN ('draft','in_review','changes_requested','reviewed',"
                              "'published')", (cid, item_id, exclude_revision or -1))
            return row is not None
        return taken

    def validate(self, cid: str, item: Any, *, item_id: str | None = None, is_new: bool | None = None,
                 exclude_revision: int | None = None) -> dict[str, Any]:
        """Validate a proposed item against the live cartridge. `is_new` defaults to "its id is not live"."""
        cart = self.cartridge(cid)
        iid = item_id if item_id is not None else (item.get("id") if isinstance(item, dict) else None)
        live_q = cart.questions.get(iid) if isinstance(iid, str) else None
        if is_new is None:
            is_new = live_q is None
        result = validate_item(cart, item, item_id=item_id, base=None if is_new else live_q, is_new=is_new,
                               taken_ids=self._id_taken(cid, exclude_revision),
                               shared_whys=self._shared_whys(cid), live=cart)
        if not is_new and live_q is not None and result.get("content_hash") == self.hash_of(cid, live_q):
            self._vcache[(cid, result["content_hash"])] = result
        return result

    def validate_live(self, cid: str, item_id: str) -> dict[str, Any]:
        """Validation of the live item, cached by content hash."""
        q = self.question(cid, item_id)
        h = self.hash_of(cid, q)
        hit = self._vcache.get((cid, h))
        if hit is None:
            hit = self.validate(cid, self.item_dict(cid, item_id), item_id=item_id, is_new=False)
            self._vcache[(cid, h)] = hit
        return hit

    def cached_validation(self, cid: str, q: Question) -> str:
        return summary_of(self._vcache.get((cid, self.hash_of(cid, q))))

    def validation_counts(self, cid: str, *, run: bool = False) -> dict[str, int]:
        """{ok, warnings, errors, not_run} over the live items of a cartridge (dashboards). With run=True
        every item is validated first (about 0.3 ms per item; cached by content hash)."""
        out = {"ok": 0, "warnings": 0, "errors": 0, "not_run": 0}
        for q in list(self.cartridge(cid).questions.values()):
            if run:
                self.validate_live(cid, q.id)
            out[self.cached_validation(cid, q)] += 1
        return out

    # ------------------------------------------------------------------ revisions
    def revision(self, rev_id: int):
        row = self.db.one("SELECT * FROM content_revisions WHERE id=?", (rev_id,))
        if row is None:
            raise ContentError(404, "no such revision")
        return row

    def create_revision(self, staff, cid: str, item: Any, *, item_id: str | None = None, note: str = "") -> int:
        cart = self.cartridge(cid)
        if not isinstance(item, dict):
            raise ContentError(422, "item must be a JSON object")
        item = copy.deepcopy(item)
        if item_id:
            live = cart.questions.get(item_id)
            if live is None:
                raise ContentError(404, "no such item")
            is_new, base_hash = 0, self.hash_of(cid, live)
            base_json = json.dumps(self.item_dict(cid, item_id), ensure_ascii=False, sort_keys=True)
        else:
            taken = self._id_taken(cid)
            item_id = f"cms-{cid}-{secrets.token_hex(4)}"
            while taken(item_id):
                item_id = f"cms-{cid}-{secrets.token_hex(4)}"
            is_new, base_hash, base_json = 1, "", ""
            prov = item.get("provenance")
            if isinstance(prov, dict):
                prov.setdefault("author_kind", "human")
        item["id"] = item_id
        item.setdefault("exam", cart.exam)
        validation = self.validate(cid, item, item_id=item_id, is_new=bool(is_new))
        with self.db.tx() as c:
            cur = c.execute(
                "INSERT INTO content_revisions(cartridge, item_id, is_new, base_hash, base_json, item_json, state, "
                "author, note, validation_json) VALUES (?,?,?,?,?,?,'draft',?,?,?)",
                (cid, item_id, is_new, base_hash, base_json, json.dumps(item, ensure_ascii=False, sort_keys=True),
                 staff.id, str(note or "")[:NOTE_MAX], json.dumps(validation)))
            rev_id = int(cur.lastrowid)
        self._audit(staff, "content.revision.create", cid, item_id, f"revision {rev_id}"
                    + (" (new item)" if is_new else "") + f"; author {staff.id}; state none->draft"
                    + f"; hash none->{_h8(item)}")
        return rev_id

    def _require_author(self, staff, rev) -> None:
        if rev["author"] != staff.id:
            raise ContentError(403, "only the author can change this revision")

    def update_revision(self, staff, rev_id: int, *, item: Any = None, note: str | None = None,
                        rebase: bool = False) -> None:
        rev = self.revision(rev_id)
        self._require_author(staff, rev)
        if rev["state"] not in EDITABLE_STATES:
            raise ContentError(409, f"a revision in state {rev['state']} cannot be edited")
        cid, item_id = rev["cartridge"], rev["item_id"]
        new_item = json.loads(rev["item_json"]) if item is None else item
        if not isinstance(new_item, dict):
            raise ContentError(422, "item must be a JSON object")
        new_item = copy.deepcopy(new_item)
        new_item["id"] = item_id
        new_item.setdefault("exam", self.cartridge(cid).exam)
        base_hash, base_json = rev["base_hash"], rev["base_json"]
        if rebase and not rev["is_new"]:
            live = self.question(cid, item_id)
            base_hash = self.hash_of(cid, live)
            base_json = json.dumps(self.item_dict(cid, item_id), ensure_ascii=False, sort_keys=True)
        validation = self.validate(cid, new_item, item_id=item_id, is_new=bool(rev["is_new"]),
                                   exclude_revision=rev_id)
        with self.db.tx() as c:
            c.execute("UPDATE content_revisions SET item_json=?, note=?, validation_json=?, base_hash=?, base_json=?, "
                      "updated=? WHERE id=?",
                      (json.dumps(new_item, ensure_ascii=False, sort_keys=True),
                       rev["note"] if note is None else str(note)[:NOTE_MAX], json.dumps(validation),
                       base_hash, base_json, _now_sql(), rev_id))
        self._audit(staff, "content.revision.update", cid, item_id, f"revision {rev_id}" + (" rebased" if rebase else "")
                    + f"; author {rev['author']}; hash {_h8(rev['item_json'])}->{_h8(new_item)}")

    def revalidate(self, rev) -> dict[str, Any]:
        v = self.validate(rev["cartridge"], json.loads(rev["item_json"]), item_id=rev["item_id"],
                          is_new=bool(rev["is_new"]), exclude_revision=rev["id"])
        with self.db.tx() as c:
            c.execute("UPDATE content_revisions SET validation_json=? WHERE id=?", (json.dumps(v), rev["id"]))
        return v

    def submit(self, staff, rev_id: int) -> None:
        rev = self.revision(rev_id)
        self._require_author(staff, rev)
        if rev["state"] not in EDITABLE_STATES:
            raise ContentError(409, f"a revision in state {rev['state']} cannot be submitted")
        v = self.revalidate(rev)
        if v["errors"]:
            raise ContentError(422, "fix the validation errors before submitting", validation=v)
        with self.db.tx() as c:
            c.execute("UPDATE content_revisions SET state='in_review', submitted_at=?, updated=?, reviewer=NULL, "
                      "reviewed_at=NULL, warnings_ack=0 WHERE id=? AND state IN ('draft','changes_requested')",
                      (_now_sql(), _now_sql(), rev_id))
        self._audit(staff, "content.revision.submit", rev["cartridge"], rev["item_id"],
                    f"revision {rev_id}; author {rev['author']}; state {rev['state']}->in_review")

    def review(self, staff, rev_id: int, decision: str, comment: str = "", warnings_ack: bool = False) -> None:
        from prepzy_check.cms_roles import two_person_ok
        rev = self.revision(rev_id)
        if decision not in DECISIONS:
            raise ContentError(422, "decision must be pass, request_changes or reject")
        if not two_person_ok(staff.id, rev["author"]):
            raise ContentError(403, "two-person rule: you cannot review a revision you wrote")
        # reviewers act on in_review; an approver may also send back or reject at the approval stage
        allowed = rev["state"] == "in_review" or (
            rev["state"] == "reviewed" and decision != "pass" and staff.can("content.approve", rev["cartridge"]))
        if not allowed:
            raise ContentError(409, f"a revision in state {rev['state']} cannot be reviewed")
        comment = str(comment or "").strip()[:COMMENT_MAX]
        if decision in ("request_changes", "reject") and not comment:
            raise ContentError(422, "say what needs to change (comment)")
        if decision == "pass":
            v = self.revalidate(rev)
            if v["errors"]:
                raise ContentError(422, "validation errors block this revision", validation=v)
            if v["warnings"] and not warnings_ack:
                raise ContentError(422, "acknowledge the validation warnings (warnings_ack) to pass this revision",
                                   validation=v)
            state = "reviewed"
        else:
            state = "changes_requested" if decision == "request_changes" else "rejected"
        with self.db.tx() as c:
            c.execute("UPDATE content_revisions SET state=?, reviewer=?, reviewed_at=?, warnings_ack=?, updated=? "
                      "WHERE id=?", (state, staff.id, _now_sql(), int(bool(warnings_ack) and decision == "pass"),
                                     _now_sql(), rev_id))
            if comment:
                c.execute("INSERT INTO revision_comments(revision_id, staff_id, body) VALUES (?,?,?)",
                          (rev_id, staff.id, f"[{decision}] {comment}"))
        self._audit(staff, f"content.revision.review.{decision}", rev["cartridge"], rev["item_id"],
                    f"revision {rev_id}; author {rev['author']}; reviewer {staff.id}; state {rev['state']}->{state}"
                    + (" warnings acknowledged" if warnings_ack and decision == "pass" else ""))

    def _record_person_approval(self, staff, cid: str, item_id: str) -> None:
        """Record a person's approval in the database (table content_person_approvals, migration 0033; freeze brief T1),
        where the CMS serve check reads it. Append-only. Older approvals in review/decisions.jsonl still count."""
        who = str(getattr(staff, "email", None) or getattr(staff, "name", None) or staff.id)
        with self.db.tx() as c:
            c.execute("INSERT INTO content_person_approvals(cartridge, item_id, reviewer, staff_id, method) "
                      "VALUES (?,?,?,?,?)", (cid, item_id, who, str(staff.id), "cms_admin_override"))

    def person_approvals(self, cid: str, folder) -> set[str]:
        """Ids a person approved: the database record plus, for older approvals, the bank's decision file."""
        from prepzy_check import serve_gate
        try:
            rows = self.db.all("SELECT item_id, reviewer FROM content_person_approvals WHERE cartridge=?", (cid,))
        except Exception:                                    # noqa: BLE001 - before migration 0033 runs
            rows = []
        # rows here are written only by a signed-in staff member's override (a person by construction), so the
        # tool-name filter is not applied: it dropped e.g. any reviewer at prepzy.ai ("ai") or named "Abbott" ("bot")
        ids = {r["item_id"] for r in rows if r["reviewer"]}
        return ids | (serve_gate.human_approvals(Path(folder)) if folder else set())

    def approve(self, staff, rev_id: int, comment: str = "", *, override: bool = False,
                self_approve: bool = False) -> dict[str, Any]:
        """Re-validate, check the base, publish, supersede, bump the version, apply the overlay, audit, hooks.

        v0.21 `override` (admins only; the route checks the role and the platform setting): publish from
        draft, in_review, changes_requested or reviewed, and publish although the validator reports errors
        or unacknowledged warnings. The two-person rule is never waived. What was
        overridden is written to the audit log (`content.override`). An item that cannot be loaded as a
        question at all is still refused: students could not be served it.
        """
        from prepzy_check.cms_roles import two_person_ok
        rev = self.revision(rev_id)
        # Two-person rule with no bypass: nobody publishes a revision they authored, admins and overrides included.
        # (`self_approve` is kept in the signature for old callers and is ignored.)
        if not two_person_ok(staff.id, rev["author"]):
            raise ContentError(403, "two-person rule: you cannot approve a revision you wrote")
        if not override and rev["reviewer"] and rev["reviewer"] == staff.id:
            raise ContentError(403, "two-person rule: the person who reviewed a revision cannot also approve it")
        record_approval = False
        if rev["cartridge"] in _GATED_BANKS:
            # the serve gate applies to CMS edits too: an item is served only if code proves its key or a person's approval is on
            # record. An admin override IS that person's approval (owner decision 20 Nov 2026): it is written to the same record.
            try:
                from prepzy_check import serve_gate
                q = self.cartridge(rev["cartridge"]).item_to_question(json.loads(rev["item_json"]))
                proved, why = serve_gate.key_is_proved(q)
            except Exception as exc:                        # noqa: BLE001
                raise ContentError(422, f"this item cannot be loaded as a question: {str(exc)[:200]}") from exc
            if not proved:
                if not override:
                    raise ContentError(422, "the answer key is not proved by code (give the question's givens and key values so "
                                            f"every given holds at the answer, or have an admin approve it with the override): {why}")
                record_approval = True                       # written only once the publish has succeeded
        open_states = ("draft", "in_review", "changes_requested", "reviewed")
        if rev["state"] != "reviewed" and not (override and rev["state"] in open_states):
            raise ContentError(409, f"only a reviewed revision can be approved (this one is {rev['state']})")
        cid, item_id = rev["cartridge"], rev["item_id"]
        v = self.revalidate(rev)
        skipped: list[str] = []
        if v["errors"]:
            if not override:
                raise ContentError(422, "validation errors block this revision", validation=v)
            skipped.append("errors: " + ", ".join(sorted({str(e.get("code")) for e in v["errors"]})))
        if v["warnings"] and not rev["warnings_ack"]:
            if not override:
                raise ContentError(422, "the reviewer has not acknowledged the validation warnings", validation=v)
            skipped.append("warnings: " + ", ".join(sorted({str(w.get("code")) for w in v["warnings"]})))
        if override:
            if rev["state"] != "reviewed":
                skipped.append(f"review step (state was {rev['state']})")
            try:
                self.cartridge(cid).item_to_question(json.loads(rev["item_json"]))
            except Exception as exc:                        # noqa: BLE001 - any load failure is a hard stop
                raise ContentError(422, f"this item cannot be loaded as a question, so it cannot be published "
                                        f"even with an override: {str(exc)[:200]}", validation=v) from exc
            if skipped:
                self._audit(staff, "content.override", cid, item_id,
                            f"revision {rev_id} (author {rev['author']}, approver {staff.id}): " + "; ".join(skipped))
        self.maybe_refresh(force=True)                       # judge the base against the newest live content
        live = self.cartridge(cid).questions.get(item_id)
        stale = (live is not None) if rev["is_new"] else (live is None or self.hash_of(cid, live) != rev["base_hash"])
        if stale:
            with self.db.tx() as c:
                c.execute("UPDATE content_revisions SET state='changes_requested', updated=? WHERE id=?",
                          (_now_sql(), rev_id))
                c.execute("INSERT INTO revision_comments(revision_id, staff_id, body) VALUES (?,?,?)",
                          (rev_id, "system", STALE_NOTE))
            self._audit(staff, "content.revision.stale", cid, item_id,
                        f"revision {rev_id}; state {rev['state']}->changes_requested")
            raise ContentError(409, "the live item changed since this revision was started: the author must rebase",
                               live_hash=None if live is None else self.hash_of(cid, live), base_hash=rev["base_hash"])
        item = json.loads(rev["item_json"])
        prov = item.get("provenance")
        if isinstance(prov, dict):
            prov["cms_revision"] = rev_id                    # bookkeeping: not part of the content hash
        q = self.cartridge(cid).item_to_question(item)
        h = content_hash(q)
        now = _now_sql()
        with self.db.tx() as c:
            c.execute("DELETE FROM content_published WHERE cartridge=? AND item_id=?", (cid, item_id))
            c.execute("INSERT INTO content_published(cartridge, item_id, revision_id, item_json, content_hash, "
                      "published_at) VALUES (?,?,?,?,?,?)",
                      (cid, item_id, rev_id, json.dumps(item, ensure_ascii=False, sort_keys=True), h, now))
            c.execute("UPDATE content_revisions SET state='published', approver=?, approved_at=?, published_at=?, "
                      "item_json=?, updated=? WHERE id=?",
                      (staff.id, now, now, json.dumps(item, ensure_ascii=False, sort_keys=True), now, rev_id))
            superseded = [r["id"] for r in c.execute(
                "SELECT id FROM content_revisions WHERE cartridge=? AND item_id=? AND id<>? AND state IN "
                "('draft','in_review','changes_requested','reviewed')", (cid, item_id, rev_id)).fetchall()]
            if superseded:
                c.execute("UPDATE content_revisions SET state='superseded', updated=? WHERE cartridge=? AND item_id=? "
                          "AND id<>? AND state IN ('draft','in_review','changes_requested','reviewed')",
                          (now, cid, item_id, rev_id))
            if comment:
                c.execute("INSERT INTO revision_comments(revision_id, staff_id, body) VALUES (?,?,?)",
                          (rev_id, staff.id, f"[approve] {str(comment)[:COMMENT_MAX]}"))
            c.execute("INSERT INTO cms_meta(key, value) VALUES (?, '1') ON CONFLICT(key) DO UPDATE SET "
                      "value=CAST(CAST(cms_meta.value AS INTEGER) + 1 AS TEXT)", (VERSION_KEY,))
            if rev["is_new"]:
                # a newly published item starts live (docs/48 section 5); reports.py owns the state table
                c.execute("INSERT INTO item_status(cartridge, item_id, state, reason) VALUES (?,?,'live',?) "
                          "ON CONFLICT(cartridge, item_id) DO NOTHING", (cid, item_id, f"cms revision {rev_id}"))
                c.execute("INSERT INTO item_audit(cartridge, item_id, action, actor, detail) VALUES (?,?,?,?,?)",
                          (cid, item_id, "cms_published_new", staff.id, f"revision {rev_id}"))
        if record_approval:
            self._record_person_approval(staff, cid, item_id)
        self.apply_overlays()
        self._vcache[(cid, h)] = v
        self._audit(staff, "content.revision.publish", cid, item_id,
                    f"revision {rev_id} hash {h[:12]}; author {rev['author']}; reviewer {rev['reviewer'] or 'none'}; "
                    f"approver {staff.id}; state {rev['state']}->published"
                    + (f"; superseded {superseded}" if superseded else ""))
        for cb in list(self.extras.get("on_published", []) or []):
            try:
                cb(cid, item_id, rev_id, staff)
            except Exception:
                log.exception("on_published hook failed for %s/%s", cid, item_id)
        return {"revision_id": rev_id, "content_hash": h, "superseded": superseded, "version": self._version}

    def withdraw(self, staff, rev_id: int) -> None:
        rev = self.revision(rev_id)
        self._require_author(staff, rev)
        if rev["state"] not in OPEN_STATES:
            raise ContentError(409, f"a revision in state {rev['state']} cannot be withdrawn")
        with self.db.tx() as c:
            c.execute("UPDATE content_revisions SET state='withdrawn', updated=? WHERE id=?", (_now_sql(), rev_id))
        self._audit(staff, "content.revision.withdraw", rev["cartridge"], rev["item_id"],
                    f"revision {rev_id}; author {rev['author']}; state {rev['state']}->withdrawn")

    def comment(self, staff, rev_id: int, body: str) -> int:
        rev = self.revision(rev_id)
        body = str(body or "").strip()
        if not body:
            raise ContentError(422, "the comment is empty")
        with self.db.tx() as c:
            cur = c.execute("INSERT INTO revision_comments(revision_id, staff_id, body) VALUES (?,?,?)",
                            (rev_id, staff.id, body[:COMMENT_MAX]))
            cid = int(cur.lastrowid)
        self._audit(staff, "content.revision.comment", rev["cartridge"], rev["item_id"], f"revision {rev_id}")
        return cid

    # ------------------------------------------------------------------ human verdicts
    def verify(self, staff, cid: str, item_id: str, verdict: str, checklist: Any, notes: str = "") -> dict:
        q = self.question(cid, item_id)
        if verdict not in VERDICTS:
            raise ContentError(422, "verdict must be pass, needs_fix or fail")
        checklist = checklist or {}
        if not isinstance(checklist, dict):
            raise ContentError(422, "checklist must be an object")
        unknown = sorted(set(checklist) - set(CHECKLIST))
        if unknown:
            raise ContentError(422, f"unknown checklist entries: {', '.join(unknown)}")
        if any(v is not None and not isinstance(v, bool) for v in checklist.values()):
            raise ContentError(422, "checklist values must be true, false or null")
        clean = {k: checklist.get(k) for k in CHECKLIST}
        if verdict == "pass" and any(v is False for v in clean.values()):
            raise ContentError(422, "a pass cannot have a failed checklist entry")
        h = self.hash_of(cid, q)
        with self.db.tx() as c:
            cur = c.execute("INSERT INTO item_reviews(cartridge, item_id, content_hash, reviewer, verdict, checklist, "
                            "notes) VALUES (?,?,?,?,?,?,?)",
                            (cid, item_id, h, staff.id, verdict, json.dumps(clean), str(notes or "")[:COMMENT_MAX]))
            rid = int(cur.lastrowid)
        self._audit(staff, f"content.verify.{verdict}", cid, item_id,
                    f"review {rid} hash {h[:12]}; reviewer {staff.id}; verdict {verdict}")
        for cb in list(self.extras.get("on_verdict", []) or []):
            try:
                cb(cid, item_id, verdict, staff)
            except Exception:
                log.exception("on_verdict hook failed for %s/%s", cid, item_id)
        return {"id": rid, "verdict": verdict, "checklist": clean, "content_hash": h}

    # ------------------------------------------------------------------ helpers
    def _audit(self, staff, action: str, cid: str, item_id: str, detail: str) -> None:
        if self.auth is not None:
            self.auth.audit(staff.id, action, cid, item_id, detail)

    def published_rows(self) -> list:
        return self.db.all("SELECT cartridge, item_id, revision_id, item_json, content_hash, published_at "
                           "FROM content_published ORDER BY cartridge, item_id")


# ====================================================================== export CLI

EXPORT_HEADER = """\
# Prepzy CMS published overlays (docs/48_CMS.md section 4), exported {when} UTC, content_version {version}.
# One JSON object per line after these comment lines:
#   {{"cartridge", "item_id", "revision_id", "content_hash", "published_at", "file", "is_new", "item"}}
# To fold an overlay back into the cartridge files (by hand, reviewed in git; this tool never edits them):
#   * "file" is set: replace the line with the same "id" in that file by "item" (one line, same position).
#   * "file" is null (a CMS-new item): append "item" to cartridges/<cartridge>/questions.jsonl.
#   * then run `PYTHONPATH=src python -m prepzy_check.tools content-audit` and the test suite.
# After the deploy the overlay row and the file agree (same content_hash); it can stay in content_published.
"""


def export(store, cartridges: dict[str, Cartridge], out: Path) -> int:
    svc = ContentService(store, cartridges, apply=False)
    rows = svc.published_rows()
    lines = [EXPORT_HEADER.format(when=_now_sql(), version=svc._read_version())]
    for r in rows:
        cart = cartridges.get(r["cartridge"])
        raw = svc._raw_for(r["cartridge"]).get(r["item_id"]) if cart is not None else None
        file = raw[1] if raw else None
        lines.append(json.dumps({"cartridge": r["cartridge"], "item_id": r["item_id"],
                                 "revision_id": int(r["revision_id"]), "content_hash": r["content_hash"],
                                 "published_at": str(r["published_at"]), "file": file, "is_new": file is None,
                                 "item": json.loads(r["item_json"])}, ensure_ascii=False, sort_keys=True) + "\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines), encoding="utf-8")
    return len(rows)


def read_export(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines()
            if x.strip() and not x.startswith("#")]


def main(argv: Iterable[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m prepzy_check.cms_content",
                                 description="CMS content tools (docs/48_CMS.md section 4)")
    sub = ap.add_subparsers(dest="command", required=True)
    ex = sub.add_parser("export", help="write published overlays as JSONL for folding into cartridge files")
    ex.add_argument("--out", required=True, type=Path)
    ex.add_argument("--db", default=None, help="SQLite path (default: PREPZY_DB / DATABASE_URL)")
    ex.add_argument("--cartridges", default=None, type=Path, help="cartridges folder (default: the app's)")
    a = ap.parse_args(list(argv) if argv is not None else None)
    import os

    from prepzy_check.cartridge import load_all
    from prepzy_check.db import Store
    root = a.cartridges or Path(os.environ.get("CARTRIDGES_DIR", Path(__file__).resolve().parents[2] / "cartridges"))
    store = Store(a.db) if a.db else Store()
    n = export(store, load_all(root), a.out)
    print(f"exported {n} published overlay(s) to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
