"""Reader output -> lines with candidates, source anchors and a state per line (layers L1 and L2 v1).

Rules this module enforces (spec sections 3.2, 8.5):

  * A reader's literal reading is candidate 1. Other candidates come only from the readers themselves (their
    alternatives, or the other reader's reading). Nothing is generated or ranked using the answer key, the
    question's expected answer, SymPy equivalence, a solver or the tutor.
  * NO DEFAULT ON DISAGREEMENT (docs/65 section 6): when the two readers read a line differently, neither
    reading is chosen. The line carries no text (`latex` is empty, `chosen_rank` is None, `no_default` is
    True), both readings are offered in an order that does not depend on which reader produced them, and
    the line leaves `needs_confirmation` only through `choose` or `edit` (or `remove`); `confirm` is refused.
  * The question text is NOT sent to the reader unless PREPZY_TRANSCRIPTION_QUESTION_CONTEXT=1, because
    context can pull a reading toward the expected answer.
  * A line is only `accepted` automatically when two independent readers read it the same way
    (ConsensusReader), the score clears the threshold, the page has no quality flag, and a line that looks
    like maths has a machine-readable form derived from the literal reading. A single reader is never
    enough (v0.22.1): reader scores are uncalibrated on real handwriting. Everything else is
    `needs_confirmation` (or `unreadable`), and the checker does not see the submission until the student
    has resolved it.
  * What the checker receives is derived from the literal reading only; a model's completed or "fixed"
    machine form is stored as `model_interpretation` and never handed off.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field

from engine.pipeline.latex import latex_to_checkable
from engine.providers.base import ImageInput, UnreadableInputError
from prepzy_check.transcribe.ingest import Page, polygon_to_original

DEFAULT_ACCEPT = 0.85
_MATHY = re.compile(r"[0-9=<>+\-*/^√≤≥]")
SCORE_TYPES = {"mathpix": "mathpix_line_confidence_uncalibrated",
               "consensus": "lower_of_two_readers_uncalibrated",
               "vision_llm": "model_self_reported_uncalibrated",
               "transcript": "fixture"}


def accept_threshold(env=None) -> float:
    env = os.environ if env is None else env
    try:
        return min(1.0, max(0.0, float(env.get("PREPZY_TRANSCRIPTION_ACCEPT", DEFAULT_ACCEPT))))
    except ValueError:
        return DEFAULT_ACCEPT


def question_context_enabled(env=None) -> bool:
    env = os.environ if env is None else env
    return env.get("PREPZY_TRANSCRIPTION_QUESTION_CONTEXT", "").strip().lower() in {"1", "true", "yes"}


def reader_identity(reader) -> tuple[str, str | None]:
    name = str(getattr(reader, "name", type(reader).__name__))
    if name == "mathpix":
        return name, "mathpix-v3-text"
    if name == "consensus":
        primary = reader_identity(reader.primary)
        return name, f"{primary[1] or primary[0]}+mathpix-v3-text"
    inner = getattr(getattr(reader, "_reader", None), "_provider", None)
    model = getattr(inner, "model", None)
    return name, (str(model) if model else None)


@dataclass
class PageReading:
    page_index: int
    reader: str
    model: str | None
    status: str                    # read | unreadable
    latency_ms: int
    error: str | None = None
    lines: list[dict] = field(default_factory=list)


def read_pages(reader, pages: list[Page], question_text: str | None, *, accept: float | None = None,
               env=None) -> list[PageReading]:
    """Read every page (one reader call per page, so each line knows its page). A provider error is not
    caught here: the caller fails the submission and returns the unit; no transcript is invented."""
    accept = accept_threshold(env) if accept is None else accept
    context = question_text if question_context_enabled(env) else None
    name, model = reader_identity(reader)
    out: list[PageReading] = []
    for page in pages:
        started = time.monotonic()
        try:
            working, _usage = reader.read([ImageInput(data=page.view, media_type="image/jpeg")], context)
        except UnreadableInputError as exc:
            out.append(PageReading(page.index, name, model, "unreadable",
                                   int(1000 * (time.monotonic() - started)), error=str(exc)[:200]))
            continue
        reading = PageReading(page.index, name, model, "read", int(1000 * (time.monotonic() - started)))
        steps = sorted(working.steps, key=lambda s: s.index)
        for n, step in enumerate(steps):
            reading.lines.append(_line(page, n, step, name, accept))
        out.append(reading)
    return out


def _line(page: Page, n: int, step, reader_name: str, accept: float) -> dict:
    literal = (step.latex or "").strip()
    # v0.22.1: the checkable form is derived ONLY from the literal reading, by the deterministic converter. A
    # reader's own machine form (a vision model's "sympy" field) is the model's interpretation: for a
    # continuation such as "= 2x + 6" the model is asked to complete the statement ("y = 2x + 6"), which adds a
    # left-hand side the student never wrote. It is kept as evidence and never handed to the checker; the
    # checker reads "= 2x + 6" itself, as a continuation of the line before.
    checkable = latex_to_checkable(literal) if literal else None
    model_form = (step.sympy or "").strip() or None
    model_interpretation = model_form if model_form and _compact(model_form) != _compact(checkable) else None
    score_type = SCORE_TYPES.get(reader_name, f"{reader_name}_uncalibrated")
    candidates = [{"rank": 1, "latex": literal, "checkable": checkable,
                   "score": round(float(step.read_confidence), 4), "score_type": score_type}]
    from prepzy_check.transcribe.consensus import AGREE, CONSENSUS_METHODS, DISAGREE, reading_key
    if getattr(step, "reading_method", None) == DISAGREE and literal:
        return _disagreement_line(page, n, step, reader_name, accept, literal, score_type)
    seen = {reading_key(literal)}
    for alt in list(step.alternatives) + [v for v in (step.readers or {}).values()]:
        alt = str(alt).strip()
        if alt and reading_key(alt) not in seen:      # the same reading in other markup is not a second reading
            seen.add(reading_key(alt))
            candidates.append({"rank": len(candidates) + 1, "latex": alt, "checkable": latex_to_checkable(alt),
                               "score": None, "score_type": "reader_alternative"})
    flags = list(page.quality.get("flags", []))
    method = getattr(step, "reading_method", None)
    reasons = []
    if not literal:
        state = "unreadable"
        reasons.append("empty_reading")
    else:
        if step.read_confidence < accept:
            reasons.append("low_confidence")
        if len(candidates) > 1:
            reasons.append("several_readings")
        # v0.22.1: one reader is never enough. Reader confidences are uncalibrated on real handwriting, so a
        # line is accepted without the student only when two independent readers produced the same reading.
        if reader_name != "consensus" or method not in CONSENSUS_METHODS or method == "consensus_single_reader":
            reasons.append("single_reader")
        elif method == "consensus_disagree":
            reasons.append("readers_disagree")
        elif method in ("consensus_unmatched", "consensus_verifier_only"):
            reasons.append("only_one_reader_saw_this_line")
        if checkable is None and _MATHY.search(literal):
            reasons.append("not_machine_readable")
        if flags:                       # small, possibly blurred or dark: heuristics, but never ignored
            reasons.append("page_quality")
        state = "needs_confirmation" if reasons else "accepted"
        assert state != "accepted" or method == AGREE
    line = {"key": f"p{page.index}-l{n}", "page": page.index, "line": n, "latex": literal,
            "checkable": checkable, "confidence": candidates[0]["score"], "score_type": score_type,
            "anchor": anchor(page, step, reader_name), "state": state, "reasons": reasons,
            "quality_flags": flags, "model_interpretation": model_interpretation,
            "source": "reader", "chosen_rank": 1, "candidates": candidates}
    # review fix: when one reader failed, every line is a one-reader line (method consensus_single_reader); the same
    # rule applies. The vision model is the primary reader and Mathpix the verifier; a Mathpix-only reading keeps its
    # measured position (bbox), a vision-only one has none.
    single = method == "consensus_single_reader"
    vision_only = method == "consensus_unmatched" or (single and getattr(step, "bbox", None) is None)
    if literal and reader_name == "consensus" and (single or method in ("consensus_unmatched", "consensus_verifier_only")):
        # Only one of the two readers saw this line (pilot smoke test, fermat_41_62): it is never filled in for the
        # student. A line only the vision model saw is not even offered, because a language model can turn a
        # wrong step into the right one; the student types it from the crop or removes it. A line only Mathpix saw
        # is offered as a choice, never preselected. `confirm` is refused for both (apply_confirmations).
        offered = [] if vision_only else candidates
        line.update(latex="", checkable=None, chosen_rank=None, no_default=True, candidates=offered,
                    reasons=reasons + ["no_default"])
    return line


def _disagreement_line(page: Page, n: int, step, reader_name: str, accept: float, literal: str,
                       score_type: str) -> dict:
    """Two readers read this line differently: nothing is chosen for the student. Both readings are offered, in
    the order of their agreement keys (so the order says nothing about which vendor read it or which reading
    looks more plausible). The text of the line stays empty until the student chooses or types it."""
    from prepzy_check.transcribe.consensus import reading_key
    readings: dict[str, tuple[str, str]] = {}         # reading_key -> (text, which reader)
    for who, text in sorted((step.readers or {}).items()):
        text = str(text).strip()
        if text:
            readings.setdefault(reading_key(text), (text, who))
    if literal and reading_key(literal) not in readings:
        readings[reading_key(literal)] = (literal, "primary")
    # owner decision D40 (Aitemir's question 4): the vision model's competing reading is never shown, since it may be
    # the corrected line; the student chooses Mathpix's reading or types what they wrote
    readings = {k: v for k, v in readings.items() if v[1] != "primary"}
    ordered = [readings[k] for k in sorted(readings)]
    candidates = [{"rank": i + 1, "latex": text, "checkable": latex_to_checkable(text), "score": None,
                   "score_type": "reader_reading", "reader": who} for i, (text, who) in enumerate(ordered)]
    reasons = ["readers_disagree", "no_default"]
    if step.read_confidence < accept:
        reasons.insert(0, "low_confidence")
    if page.quality.get("flags"):
        reasons.append("page_quality")
    return {"key": f"p{page.index}-l{n}", "page": page.index, "line": n, "latex": "", "checkable": None,
            "confidence": round(float(step.read_confidence), 4), "score_type": score_type,
            "anchor": anchor(page, step, reader_name), "state": "needs_confirmation", "reasons": reasons,
            "quality_flags": list(page.quality.get("flags", [])), "model_interpretation": None,
            "source": "reader", "chosen_rank": None, "no_default": True, "candidates": candidates}


def _compact(text: str | None) -> str:
    return re.sub(r"\s+", "", (text or "").replace("**", "^"))


def anchor(page: Page, step, reader_name: str) -> dict:
    """Where the line is: a box on the view and the same polygon in the original frame. Mathpix measures
    the line's contour on the image; a vision model's box is its own estimate and is labelled as such."""
    box = getattr(step, "bbox", None)
    if box is None or box.w <= 0 or box.h <= 0:
        return {"kind": "unavailable", "reason": "the reader returned no position for this line"}
    x, y = box.x * page.view_width, box.y * page.view_height
    w, h = box.w * page.view_width, box.h * page.view_height
    corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    # a consensus reading's position always comes from Mathpix (consensus.py), never from the model
    return {"kind": "measured" if reader_name in {"mathpix", "consensus"} else "model_estimated",
            "view_box": [round(x, 1), round(y, 1), round(w, 1), round(h, 1)],
            "frame": page.transform.get("frame"),
            "original_polygon": polygon_to_original(page.transform, corners)}


# ------------------------------------------------------------------ versions
def version_status(lines: list[dict], unreadable_pages: int = 0) -> str:
    live = [ln for ln in lines if ln["state"] != "removed"]
    if not live:
        return "unreadable"
    if unreadable_pages or any(ln["state"] in {"needs_confirmation", "unreadable"} for ln in live):
        return "needs_confirmation"
    return "accepted"


def version_lines(lines: list[dict]) -> list[dict]:
    """What a version stores per line: the chosen reading, its state and where it came from. Candidate
    lists stay in tx_candidates (the run), so a version never copies or reorders them."""
    keep = ("key", "page", "line", "latex", "checkable", "confidence", "score_type", "anchor", "state",
            "no_default", "reasons", "quality_flags", "model_interpretation", "source", "chosen_rank")
    return [{k: ln.get(k) for k in keep} for ln in lines]


class ConfirmationError(ValueError):
    pass


def apply_confirmations(previous: list[dict], candidates: dict[str, list[dict]],
                        actions: list[dict]) -> list[dict]:
    """A new list of lines from the previous version and the student's actions. The previous list is not
    modified. Actions: confirm | choose (rank) | edit (text) | remove | insert_after (text)."""
    page_text = [a for a in actions if a.get("action") == "replace_text"]
    if page_text:
        return _replace_text(previous, page_text[-1].get("text"))
    lines = [dict(ln) for ln in previous]
    by_key = {ln["key"]: ln for ln in lines}
    inserted = 0
    for act in actions:
        key, kind = act.get("key"), act.get("action")
        line = by_key.get(key)
        if line is None:
            raise ConfirmationError(f"unknown line {key!r}")
        if kind == "confirm":
            if line["state"] == "unreadable":
                raise ConfirmationError(f"line {key} has no reading to confirm: edit or remove it")
            if line.get("no_default") or "readers_disagree" in (line.get("reasons") or []) or not line.get("latex"):
                raise ConfirmationError(f"line {key}: the two readers disagree, so no reading is chosen for you: "
                                        "choose one of them or type the line as you wrote it")
            line.update(state="confirmed", reasons=[])
        elif kind == "choose":
            rank = act.get("rank")
            pick = next((c for c in candidates.get(key, []) if c["rank"] == rank), None)
            if pick is None:
                raise ConfirmationError(f"line {key} has no reading {rank!r}")
            line.update(latex=pick["latex"], checkable=pick["checkable"], chosen_rank=rank,
                        state="confirmed", reasons=[], no_default=False, source="student_selected")
        elif kind == "edit":
            text = str(act.get("text") or "").strip()
            if not text or len(text) > 500:
                raise ConfirmationError(f"line {key}: type the line as you wrote it (1 to 500 characters)")
            line.update(latex=text, checkable=text, chosen_rank=None, state="confirmed", reasons=[],
                        no_default=False, source="student_entered")
        elif kind == "remove":
            line.update(state="removed", reasons=[], no_default=False)
        elif kind == "insert_after":
            text = str(act.get("text") or "").strip()
            if not text or len(text) > 500:
                raise ConfirmationError("type the missing line (1 to 500 characters)")
            inserted += 1
            new = {"key": f"{key}+{inserted}", "page": line["page"], "line": line["line"], "latex": text,
                   "checkable": text, "confidence": None, "score_type": None,
                   "anchor": {"kind": "unavailable", "reason": "added by the student"},
                   "state": "confirmed", "reasons": [], "source": "student_entered", "chosen_rank": None}
            lines.insert(lines.index(line) + 1, new)
            by_key[new["key"]] = new
        else:
            raise ConfirmationError(f"unknown action {kind!r}")
    return lines


def _replace_text(previous: list[dict], text) -> list[dict]:
    """Whole-page review (owner decision D40, Aitemir's question 3): the student corrects the page's text in one box
    and confirms it. Each non-empty line becomes a confirmed line. A line equal to what was read in that place (same
    agreement key) keeps source "reader"; anything else is the student's own text ("student_entered"). Nothing
    the student did not see is kept: lines not in the text are dropped."""
    from prepzy_check.transcribe.consensus import reading_key
    rows = [r.strip() for r in str(text or "").replace("\r", "").split("\n")]
    rows = [r for r in rows if r]
    if not rows:
        raise ConfirmationError("type your working, one step per line, or discard the upload")
    if len(rows) > 200 or any(len(r) > 500 for r in rows):
        raise ConfirmationError("at most 200 lines of up to 500 characters each")
    base = [ln for ln in previous if ln.get("state") != "removed"]
    # review fix: a line only the vision model saw is shown blank; a blank row would silently drop it from the working
    blank_vision = [ln for ln in base if ln.get("no_default") and not ln.get("candidates") and not ln.get("latex")]
    if blank_vision and len(rows) < len(base):
        raise ConfirmationError("one or more lines could not be read reliably and are still blank: type them from "
                                "the picture, or remove them in line-by-line review")
    out = []
    for i, row in enumerate(rows):
        ref = base[i] if i < len(base) else (base[-1] if base else {"page": 0, "line": i, "anchor": {"kind": "unavailable"}})
        same = bool(ref.get("latex")) and reading_key(ref["latex"]) == reading_key(row)
        out.append({"key": f"w{i}", "page": ref.get("page", 0), "line": i, "latex": row,
                    "checkable": (ref.get("checkable") if same else None) or row, "confidence": None,
                    "score_type": None, "anchor": ref.get("anchor") or {"kind": "unavailable"}, "state": "confirmed",
                    "reasons": [], "source": "reader" if same else "student_entered", "chosen_rank": None,
                    "no_default": False})
    return out


def handoff_text(lines: list[dict]) -> list[str]:
    """The lines the checker receives, in order: the machine-readable form of a reader line when there is
    one (it was derived from the literal reading), otherwise the text as read or typed."""
    out = []
    for ln in lines:
        if ln["state"] == "removed":
            continue
        out.append((ln.get("checkable") or ln["latex"]).strip())
    out = [t for t in out if t]
    # A multi-line block (Mathpix returns an equation stack as one item) whose lines the student ALSO confirmed one by
    # one would reach the checker twice (pilot smoke test, finding 16): such a block is dropped. Lines written twice
    # on purpose are kept, because only a block that repeats a whole run of other lines is removed.
    from prepzy_check.transcribe.consensus import reading_key
    singles = [reading_key(t) for t in out if "\n" not in t]

    def repeated(block: str) -> bool:
        parts = [reading_key(x) for x in block.split("\n") if x.strip()]
        return len(parts) >= 2 and any(singles[i:i + len(parts)] == parts for i in range(len(singles)))
    return [t for t in out if not ("\n" in t and repeated(t))]
