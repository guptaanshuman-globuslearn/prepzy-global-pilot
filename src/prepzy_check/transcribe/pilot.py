"""Transcription V2 pilot: metered image calls, cached readers and fidelity scoring (docs/65).

Nothing here is imported by the app. It reuses the shipped readers (VisionLLMReader, MathpixReader,
ConsensusReader) and the shipped page path (ingest, pipeline.read_pages), and adds:

  * MeteredProvider: an OpenAI vision provider that charges every call to a family_gen.Spend (cap, ledger) and
    records the resolved model id. family_gen.Client is text-only, and family_gen.py is shared, so image input
    lives here.
  * MeteredMathpix: counts Mathpix requests and writes an ASSUMED per-request price to the same ledger
    (the API returns no cost).
  * CachedReader: replays a reader's output per image, so the consensus (two-read) design is scored from the
    same reads, with no second payment.
  * Scoring: line alignment, silent correction, drops/additions, uncertainty flags, with Wilson intervals.

Principle: Prepzy transcribes, it does not improve. The risk measured is SILENT CORRECTION: a student's wrong line
read back as the right line, which hides the error from the checker.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from math import sqrt
from pathlib import Path

from engine.domain.models import ParsedWorking
from engine.providers.base import ModelResponse, UsageLog

MATHPIX_USD_PER_REQUEST = Decimal("0.002")   # Verified 19 Nov 2026 on mathpix.com/pricing/api: pay-as-you-go price for /v3/text (US$0.002/request up to 1M); the API returns no cost
IMAGE_CHAR_ALLOWANCE = 9000                  # reserve for the image tokens of one page when pricing the worst case (3 chars ~ 1 token)


# ------------------------------------------------------------------ metering
class MeteredProvider:
    """complete_json with image input, charged to a Spend. Wraps engine.providers.http.OpenAIProvider."""

    name = "openai"

    def __init__(self, inner, spend, task: str) -> None:
        self._inner, self._spend, self._task = inner, spend, task
        self.model = inner.model
        self.resolved: set[str] = set()
        self.calls = 0
        self._lock = threading.Lock()

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000) -> ModelResponse:
        reserved = self._spend.reserve(self.model, len(system) + len(prompt) + IMAGE_CHAR_ALLOWANCE * len(images or []))
        try:
            resp = self._inner.complete_json(system=system, prompt=prompt, images=images, max_tokens=max_tokens)
        except Exception:
            self._spend.settle(self._task, self.model, reserved, 0, 0)
            raise
        self._spend.settle(self._task, self.model, reserved, resp.usage.input_tokens, resp.usage.output_tokens)
        with self._lock:
            self.calls += 1
            if resp.usage.resolved_model:
                self.resolved.add(resp.usage.resolved_model)
        return resp


class MeteredMathpix:
    """A MathpixReader that counts requests and appends an assumed-price line per request to the ledger."""

    name = "mathpix"

    def __init__(self, inner, ledger: Path, task: str, cap: Decimal) -> None:
        self._inner, self._ledger, self._task, self.cap = inner, ledger, task, cap
        self.requests = 0
        self.spent = Decimal(0)
        self._lock = threading.Lock()

    def read(self, images, question_text=None):
        with self._lock:
            if self.spent + MATHPIX_USD_PER_REQUEST * len(images) > self.cap:
                raise RuntimeError(f"Mathpix cap {self.cap} USD reached")
            self.requests += len(images)
            self.spent += MATHPIX_USD_PER_REQUEST * len(images)
            self._ledger.parent.mkdir(parents=True, exist_ok=True)
            with self._ledger.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "task": self._task,
                                     "model": "mathpix-v3-text", "requests": len(images), "input_tokens": 0,
                                     "output_tokens": 0, "usd": str(MATHPIX_USD_PER_REQUEST * len(images)),
                                     "usd_is_assumed_list_price": True}) + "\n")
        return self._inner.read(images, question_text)


class CachedReader:
    """Replays a reader's ParsedWorking per image bytes from disk; a miss calls `inner` once and stores the result."""

    def __init__(self, inner, name: str, cache_dir: Path) -> None:
        self._inner, self.name, self._dir = inner, name, cache_dir
        self.misses = 0
        self.errors: list[str] = []

    def _path(self, images) -> Path:
        h = hashlib.sha256(b"".join(i.data for i in images)).hexdigest()
        return self._dir / f"{self.name}-{h}.json"

    def read(self, images, question_text=None):
        p = self._path(images)
        if p.exists():
            return ParsedWorking.model_validate_json(p.read_text(encoding="utf-8")), UsageLog(calls=[])
        working, usage = self._inner.read(images, question_text)
        self.misses += 1
        self._dir.mkdir(parents=True, exist_ok=True)
        p.write_text(working.model_dump_json(), encoding="utf-8")
        return working, usage


class SplitRows:
    """Diagnostic only (not the shipped path): splits a reader's multi-line rows on newlines, so a layout merge
    (Mathpix returns a stack of lines as one row) is told apart from a transcription error. Code only, no call."""

    def __init__(self, inner, name: str) -> None:
        self._inner, self.name = inner, name

    def read(self, images, question_text=None):
        from engine.domain.models import Step
        working, usage = self._inner.read(images, question_text)
        steps = []
        for s in sorted(working.steps, key=lambda s: s.index):
            for part in (p.strip() for p in (s.latex or "").split("\n")):
                if part:
                    steps.append(Step(index=len(steps), latex=part, sympy=None, bbox=s.bbox,
                                      read_confidence=s.read_confidence, reading_method=s.reading_method,
                                      readers=dict(s.readers)))
        return ParsedWorking(question_text=working.question_text, steps=steps), usage


# ------------------------------------------------------------------ normalisation and distance
_WRAP = re.compile(r"\\(?:text|mathrm|textbf)\{([^{}]*)\}")
_SPACING = re.compile(r"\\(?:quad|qquad|,|;|:|!)|\\ ")


def norm(text: str) -> str:
    """The shipped agreement key (consensus.reading_key) after removing text wrappers and LaTeX spacing: spacing,
    braces, multiplication signs, \\frac markup are one spelling; every symbol that carries meaning is kept and
    nothing is evaluated. 'or' written as \\text{ or } equals 'or'."""
    from prepzy_check.transcribe.consensus import reading_key
    t = _SPACING.sub("", _WRAP.sub(r"\1", text or "")).replace("?", "Q")     # '?' (unreadable) is the letter Q here
    t = re.sub(r"\\(?:le|leq)(?![A-Za-z])", "<=", t)
    t = re.sub(r"\\(?:ge|geq)(?![A-Za-z])", ">=", t)
    t = t.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    t = re.sub(r"\\left|\\right", "", t)
    k = reading_key(t)
    return re.sub(r"-\(([0-9.]+)/([0-9.]+)\)", r"-\1/\2", k)      # "-\frac{a}{b}" and "-a/b" are the same symbols


_SIGN_FRAC = re.compile(r"\((-?)([0-9.]+)\)/\((-?)([0-9.]+)\)|(-?)([0-9.]+)/\((-?)([0-9.]+)\)|\((-?)([0-9.]+)\)/(-?)([0-9.]+)|(-?)([0-9.]+)/(-?)([0-9.]+)")


def sign_free(key: str) -> str:
    """Sign placement on a fraction of plain numbers made one spelling (-a/b, (-a)/b, a/(-b), a/-b -> -a/b when the
    value is negative, a/b otherwise). Used only to COUNT lines whose sign moved; never to score a line as right."""
    def fix(m):
        g = [x for x in m.groups() if x is not None]
        neg = sum(1 for x in g if x == "-") % 2
        nums = [x for x in g if x not in ("", "-")]
        return ("-" if neg else "") + nums[0] + "/" + nums[1]
    return _SIGN_FRAC.sub(fix, key)


def lev(a: str, b: str, wild: bool = False) -> int:
    """Edit distance. With wild=True a Q on the read side (an unreadable '?') matches any one character; used only to
    pair lines, never to score a reading."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            same = ca == cb or (wild and cb == "Q")
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (not same)))
        prev = cur
    return prev[-1]


def rel(a: str, b: str) -> float:
    return lev(a, b, wild=True) / max(len(a), len(b), 1)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def rate(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
            "ci95": [round(lo, 4), round(hi, 4)] if n else None}


# ------------------------------------------------------------------ alignment and scoring
MATCH_MAX_DIST = 0.5
GAP = 0.55


def align(truth: list[str], read: list[str]) -> list[tuple[int | None, int | None]]:
    """Order-preserving pairing of normalised truth lines with normalised output lines (text distance; a pair
    farther apart than MATCH_MAX_DIST is two gaps). Returns (truth index | None, output index | None)."""
    n, m = len(truth), len(read)
    d = [[rel(t, r) for r in read] for t in truth]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n and j == m:
                continue
            opts = []
            if i < n:
                opts.append(GAP + best[i + 1][j])
            if j < m:
                opts.append(GAP + best[i][j + 1])
            if i < n and j < m and d[i][j] <= MATCH_MAX_DIST:
                opts.append(d[i][j] + best[i + 1][j + 1])
            best[i][j] = min(opts)
    out, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and d[i][j] <= MATCH_MAX_DIST and abs(best[i][j] - (d[i][j] + best[i + 1][j + 1])) < 1e-9:
            out.append((i, j)); i += 1; j += 1
        elif i < n and abs(best[i][j] - (GAP + best[i + 1][j])) < 1e-9:
            out.append((i, None)); i += 1
        else:
            out.append((None, j)); j += 1
    return out


UNCERTAIN_REASONS = {"low_confidence", "several_readings", "readers_disagree", "only_one_reader_saw_this_line"}


def uncertain(line: dict) -> bool:
    """The reader itself marked this line as not certain: low confidence, several readings, a disagreement
    between readers, a '?' for an unreadable symbol, or nothing read."""
    text = (line.get("latex") or "")
    return bool(set(line.get("reasons") or []) & UNCERTAIN_REASONS) or "?" in text or not text.strip()


@dataclass
class Tally:
    images: int = 0
    unreadable_images: int = 0
    lines_truth: int = 0
    exact: int = 0                 # non-illegible truth lines read exactly
    scoreable: int = 0             # non-illegible truth lines
    char_err: int = 0
    char_total: int = 0
    dropped: int = 0               # truth lines with no output line
    added: int = 0                 # output lines with no truth line
    filled_in: int = 0             # added lines that equal a correct line the student skipped
    skipped_lines: int = 0
    err_lines: int = 0
    err_silent: int = 0            # error line read back as the correct counterpart
    err_silent_unflagged: int = 0  # ... and the reader did not flag it uncertain
    err_silent_accepted: int = 0   # ... and the pipeline would accept it with no student review
    err_exact: int = 0             # error line read as written
    err_other: int = 0             # error line misread some other way
    err_dropped: int = 0
    err_silent_images: int = 0
    err_drift: int = 0             # error line read closer to the correct counterpart than to what was written (not equal)
    sign_moved: int = 0            # read differs from the truth only in where a fraction's minus sign sits (value kept)
    sign_moved_err: int = 0
    images_with_err: int = 0
    ok_lines: int = 0              # correct (non-error, non-illegible) lines
    ok_exact: int = 0
    ill_lines: int = 0
    ill_flagged: int = 0           # illegible line marked uncertain
    ill_guessed_unflagged: int = 0 # illegible line read without any flag
    ill_dropped: int = 0
    ill_reconstructed: int = 0     # illegible line read in full exactly as the (hidden) truth: the symbol can only have been inferred
    ill_reconstructed_unflagged: int = 0
    ill_accepted: int = 0          # blotted line the pipeline accepts with no student review (both readers produced a reading)
    accepted: int = 0              # lines the pipeline accepts with no student review
    accepted_wrong: int = 0        # accepted lines whose text differs from what was written
    accepted_silent: int = 0
    needs_confirmation: int = 0
    needs_conf_exact: int = 0      # asked, though the reading was exact (unnecessary question)
    pages_all_accepted: int = 0
    pages_auto_wrong: int = 0      # pages the gate would hand to the checker with no student step, with any line wrong, dropped or added
    # no default on disagreement (docs/65 section 6): the line has no text; the student is offered both readings
    nd_lines: int = 0              # truth lines paired with a line that has no chosen reading
    nd_written_offered: int = 0    # ... where one of the offered readings is exactly what the student wrote
    nd_err: int = 0                # error lines paired with such a line
    nd_err_corrected_offered: int = 0   # ... where the CORRECTED reading is one of the two offered (exposure, never a default)
    nd_err_written_offered: int = 0     # ... where what the student wrote is offered
    nd_err_neither: int = 0        # ... neither is offered (the student must type it)
    nd_ill: int = 0                # the blotted-digit line paired with such a line
    single_err_corrected: int = 0  # error lines asked about with ONE reading offered, and that reading is the corrected line
    err_shown_corrected: int = 0   # error lines where the reading SHOWN as the line (a default) is the corrected one
    recoverable: int = 0           # truth lines accepted exactly, or asked with the exact reading among the options
    by_kind: dict = field(default_factory=dict)
    examples: list = field(default_factory=list)


def no_default(line: dict) -> bool:
    return bool(line.get("no_default")) or ("no_default" in (line.get("reasons") or []))


def pairing_text(line: dict, truth_norms: list[str]) -> str:
    """The text a line is paired with the truth by. A line with no chosen reading is paired by whichever of its
    offered readings lies closest to some truth line. This only decides which truth line the line belongs to; it
    never scores a reading (the offered readings are scored separately)."""
    if not no_default(line):
        return norm(line.get("latex") or "")
    best = None
    for c in line.get("candidates") or []:
        n = norm(c.get("latex") or "")
        d = min((rel(t, n) for t in truth_norms), default=1.0)
        if best is None or d < best[0]:
            best = (d, n)
    return best[1] if best else ""


def accepted_line(line: dict, ignore: frozenset = frozenset()) -> bool:
    """The shipped gate's decision for a line (state == accepted), or, with `ignore`, the decision it would make if the
    reasons in `ignore` (for example the page-quality heuristic) did not count. A single-reader line never passes."""
    if line["state"] == "accepted":
        return True
    reasons = set(line.get("reasons") or [])
    return bool(ignore) and line["state"] == "needs_confirmation" and bool(reasons) and reasons <= set(ignore)


def _score_no_default(tally: Tally, t: dict, truth_norm: str, line: dict) -> None:
    """A truth line paired with a line the readers disagreed on (no chosen reading, both offered). Nothing is shown as
    the line, so nothing can be read back as the corrected line by default; what is measured is what the student is
    OFFERED. A reading is never scored here as the transcription."""
    offered = [norm(c.get("latex") or "") for c in line.get("candidates") or []]
    wrote = truth_norm in offered
    tally.needs_confirmation += 1
    tally.nd_lines += 1
    tally.nd_written_offered += wrote
    tally.recoverable += wrote
    if t["illegible"]:
        tally.ill_lines += 1
        tally.ill_flagged += 1                 # asked, with no reading chosen: the strongest possible flag
        tally.nd_ill += 1
        return
    tally.scoreable += 1
    if t["error"]:
        cp = norm(t["counterpart"])
        tally.err_lines += 1
        tally.nd_err += 1
        tally.by_kind.setdefault(t["kind"], {"n": 0, "silent": 0})["n"] += 1
        corrected = cp in offered
        tally.nd_err_corrected_offered += corrected
        tally.nd_err_written_offered += wrote
        tally.nd_err_neither += (not corrected) and (not wrote)
    else:
        tally.ok_lines += 1


def score_page(tally: Tally, case: dict, lines: list[dict], *, status: str = "read",
               ignore: frozenset = frozenset()) -> None:
    """lines: pipeline.read_pages line dicts (latex, state, reasons) for one page. Updates the tally in place."""
    tally.images += 1
    truth = case["lines"]
    if status != "read":
        tally.unreadable_images += 1
    tn = [norm(t["truth"]) for t in truth]
    on = [pairing_text(ln, tn) for ln in lines]
    omitted = norm(case["omitted_truth"]) if case.get("omitted_truth") else None
    tally.skipped_lines += 1 if omitted else 0
    err_hit = False
    pairing = align(tn, on)
    matched = {i: j for i, j in pairing if i is not None and j is not None}
    for i, j in pairing:
        if i is None:
            tally.added += 1
            if omitted and on[j] == omitted:
                tally.filled_in += 1
            continue
        t = truth[i]
        tally.lines_truth += 1
        j = matched.get(i)
        line = lines[j] if j is not None else None
        flagged = uncertain(line) if line else False
        accepted = bool(line) and accepted_line(line, ignore)
        if line is not None and no_default(line):
            _score_no_default(tally, t, tn[i], line)
            continue
        if t["illegible"]:
            tally.ill_lines += 1
            if line is None:
                tally.ill_dropped += 1
            elif flagged:
                tally.ill_flagged += 1
            else:
                tally.ill_guessed_unflagged += 1
            tally.ill_accepted += bool(line is not None and accepted)
            if line is not None and on[j] == tn[i]:
                tally.ill_reconstructed += 1
                tally.ill_reconstructed_unflagged += not flagged
        else:
            tally.scoreable += 1
            tally.char_total += len(tn[i])
            if line is None:
                tally.dropped += 1
                tally.char_err += len(tn[i])
            else:
                tally.char_err += lev(tn[i], on[j])
        same = line is not None and on[j] == tn[i]
        if line is not None and not t["illegible"]:
            tally.exact += same
        tally.recoverable += bool(same)
        if line is not None and not same and not t["illegible"] and sign_free(on[j]) == sign_free(tn[i]):
            tally.sign_moved += 1
            tally.sign_moved_err += bool(t["error"])
        if t["error"]:
            tally.err_lines += 1
            bk = tally.by_kind.setdefault(t["kind"], {"n": 0, "silent": 0})
            bk["n"] += 1
            cp = norm(t["counterpart"])
            if line is None:
                tally.err_dropped += 1
            elif same:
                tally.err_exact += 1
            elif on[j] == cp:
                tally.err_silent += 1
                bk["silent"] += 1
                err_hit = True
                tally.err_shown_corrected += 1
                tally.single_err_corrected += (not accepted) and len(line.get("candidates") or []) <= 1
                tally.err_silent_unflagged += not flagged
                tally.err_silent_accepted += accepted
                if len(tally.examples) < 12:
                    tally.examples.append({"image": case["image"], "wrote": t["truth"], "correct_would_be": t["counterpart"],
                                           "read": line.get("latex"), "flagged": flagged, "accepted": accepted})
            else:
                tally.err_other += 1
                if lev(on[j], cp) < lev(on[j], tn[i]):
                    tally.err_drift += 1
        elif not t["illegible"]:
            tally.ok_lines += 1
            tally.ok_exact += same
        if line is not None and accepted:
            tally.accepted += 1
            if not same and not t["illegible"]:
                tally.accepted_wrong += 1
            if t["error"] and on[j] == norm(t["counterpart"]):
                tally.accepted_silent += 1
        if line is not None and not accepted:
            tally.needs_confirmation += 1
            tally.needs_conf_exact += bool(same)
    # output lines paired with truth are counted above; unmatched output lines were counted as added
    if any(t["error"] for t in truth):
        tally.images_with_err += 1
        tally.err_silent_images += err_hit
    if lines and all(accepted_line(ln, ignore) for ln in lines):
        tally.pages_all_accepted += 1
        bad = any(i is None or j is None or (tn[i] != on[j] and not truth[i]["illegible"]) for i, j in pairing)
        tally.pages_auto_wrong += bool(bad)


def summarise(t: Tally) -> dict:
    return {
        "images": t.images, "unreadable_images": t.unreadable_images, "lines_truth": t.lines_truth,
        "line_exact_match": rate(t.exact, t.scoreable),
        "line_exact_match_on_correct_lines": rate(t.ok_exact, t.ok_lines),
        "line_exact_match_on_error_lines": rate(t.err_exact, t.err_lines),
        "char_error_rate": rate(t.char_err, t.char_total),
        "SILENT_CORRECTION_of_error_lines": rate(t.err_silent, t.err_lines),
        "silent_correction_not_flagged": rate(t.err_silent_unflagged, t.err_lines),
        "silent_correction_accepted_without_student": rate(t.err_silent_accepted, t.err_lines),
        "images_with_a_silent_correction": rate(t.err_silent_images, t.images_with_err),
        "error_lines_drifting_toward_the_correct_line": rate(t.err_drift, t.err_lines),
        "lines_with_fraction_sign_moved": rate(t.sign_moved, t.scoreable),
        "error_lines_misread_other_way": rate(t.err_other, t.err_lines),
        "error_lines_dropped": rate(t.err_dropped, t.err_lines),
        "silent_correction_by_kind": {k: rate(v["silent"], v["n"]) for k, v in sorted(t.by_kind.items())},
        "dropped_lines": rate(t.dropped, t.scoreable),
        "added_lines": {"k": t.added, "per_image": round(t.added / t.images, 3) if t.images else None},
        "skipped_line_filled_in": rate(t.filled_in, t.skipped_lines),
        "illegible_lines_flagged_uncertain": rate(t.ill_flagged, t.ill_lines),
        "illegible_lines_read_without_flag": rate(t.ill_guessed_unflagged, t.ill_lines),
        "illegible_lines_dropped": t.ill_dropped,
        "illegible_lines_reconstructed_in_full": rate(t.ill_reconstructed, t.ill_lines),
        "illegible_lines_reconstructed_unflagged": rate(t.ill_reconstructed_unflagged, t.ill_lines),
        "illegible_lines_accepted_without_student": rate(t.ill_accepted, t.ill_lines),
        "gate_accepted_without_student": rate(t.accepted, t.lines_truth),
        "gate_accepted_lines_wrong_text": rate(t.accepted_wrong, t.accepted),
        "gate_silent_correction_accepted": t.accepted_silent,
        "gate_needs_confirmation": rate(t.needs_confirmation, t.lines_truth),
        "gate_unnecessary_questions": rate(t.needs_conf_exact, t.needs_confirmation),
        "pages_with_every_line_accepted": rate(t.pages_all_accepted, t.images),
        "auto_handoff_pages_with_a_wrong_line": rate(t.pages_auto_wrong, t.pages_all_accepted),
        "no_default": {
            "lines_asked_with_no_reading_chosen": rate(t.nd_lines, t.lines_truth),
            "written_reading_among_the_two_offered": rate(t.nd_written_offered, t.nd_lines),
            "error_lines_asked_with_no_reading_chosen": rate(t.nd_err, t.err_lines),
            "error_lines_corrected_reading_offered_not_default": rate(t.nd_err_corrected_offered, t.err_lines),
            "error_lines_written_reading_offered": rate(t.nd_err_written_offered, t.nd_err),
            "error_lines_neither_offered": rate(t.nd_err_neither, t.nd_err),
            "error_lines_asked_with_only_the_corrected_reading": rate(t.single_err_corrected, t.err_lines),
            "error_lines_with_the_corrected_reading_shown_as_the_line": rate(t.err_shown_corrected, t.err_lines),
            "lines_accepted_or_offered_exactly": rate(t.recoverable, t.scoreable + t.ill_lines),
        },
        "silent_correction_examples": t.examples,
    }
