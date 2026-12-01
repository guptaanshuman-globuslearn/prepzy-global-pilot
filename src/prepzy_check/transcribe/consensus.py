"""Two independent readers of the same page; a line is accepted without asking only when they agree.

Measured on 14 Nov 2026 (docs/55 section 7) on synthetic handwriting-style SAT pages (font-drawn, not real
handwriting): gpt-6-luna alone accepted 2.6-4.4% of wrong lines on hard pages and Mathpix alone 7.4%;
requiring agreement accepted none of them. That is evidence about this test set only, not a recognition
accuracy claim for real students.

Rules:
  * The primary reader's reading is shown first; the verifier's different reading is offered as an
    alternative. Neither is chosen by the answer key, the question, a solver or SymPy equivalence.
  * Agreement is textual (reading_key): the two readings must be the same after removing spacing between
    symbols, braces and brackets around a single operand, and after writing every multiplication sign
    (`*`, `×`, `\\times`, `\\cdot`, `·`) as `*`. An explicit multiplication sign is never dropped, so `2*3` and
    `23`, or `a*b` and `ab`, never agree; a space between two digits is kept, so `2 3` and `23` never agree.
    A false disagreement costs a question; a false agreement would let a misreading through.
  * Lines are paired by position on the page when both readers give one (vertical overlap), otherwise by
    their text; a line only one reader saw is kept, in its place, and always asked about (v0.22.1).
  * Positions shown to the student come from the verifier (Mathpix measures each row); a model's own
    boxes are used only to pair lines, never displayed.
  * If either reader fails, every line is a single-reader line and is asked about.
"""

from __future__ import annotations

import contextvars
import re
from concurrent.futures import ThreadPoolExecutor

from engine.domain.models import ParsedWorking, Step
from engine.pipeline.latex import latex_to_checkable
from engine.providers.base import ProviderError, UnreadableInputError, UsageLog

AGREE = "consensus_agree"
DISAGREE = "consensus_disagree"
UNMATCHED = "consensus_unmatched"                # only the primary reader saw this line
VERIFIER_ONLY = "consensus_verifier_only"        # only the verifier saw this line
SINGLE = "consensus_single_reader"
CONSENSUS_METHODS = {AGREE, DISAGREE, UNMATCHED, VERIFIER_ONLY, SINGLE}

# brackets around ONE operand, standing alone: "(25)/(3)" -> "25/3", but never "2(3)" -> "23" or "(3)x"
# Brackets around ONE atom (a number or a single letter) add nothing: "(x)" is "x", "x^(2)" is "x^2". Anything
# else keeps its brackets, because their scope is meaning (v0.22.1): "(-3)^2" is 9 and "-3^2" is -9;
# "x^(2y)" is not "x^2y"; "a/(bc)" is not "a/bc".
_SINGLE_TOKEN_PARENS = re.compile(r"(?<![A-Za-z0-9)])\(([0-9]+(?:\.[0-9]+)?|[A-Za-z])\)(?![A-Za-z0-9(])")
_NEQ = re.compile(r"\\neq(?![A-Za-z])|\\ne(?![A-Za-z])|≠")     # never "!=": "5!=120" is a factorial
_DOUBLE_PARENS = re.compile(r"\(\((-?[A-Za-z0-9.]+)\)\)")      # "((-3))" is "(-3)": always redundant
_TIMES = re.compile(r"\\times(?![A-Za-z])|\\cdot(?![A-Za-z])|[×·∙⋅]")
_DIV = re.compile(r"\\div(?![A-Za-z])|÷")                     # one division sign: "÷" is "\\div" is "/"


def reading_key(latex: str) -> str:
    """Spacing- and markup-insensitive form of one reading that keeps every symbol that carries meaning.
    Never evaluates anything."""
    text = (latex or "").strip()
    text = _TIMES.sub(" * ", text)                       # every written multiplication sign is one token
    text = _DIV.sub(" / ", text)
    text = _NEQ.sub("≠", text).replace("≤", "\\le ").replace("≥", "\\ge ")   # one spelling per relation
    text = latex_to_checkable(text) or text
    # a brace that is left is a group: it becomes a bracket (dropped below only if it holds one atom), so
    # "x^{2y}" never reads as "x^2y"
    text = (text.replace("\\left", "").replace("\\right", "").replace("{", "(").replace("}", ")")
            .replace("−", "-").replace("\\pi", "pi").replace("π", "pi"))
    text = _TIMES.sub("*", text)
    text = re.sub(r"(?<=\d)\s+(?=\d)", "␣", text)       # "2 3" is not "23"
    text = re.sub(r"\s+", "", text)
    previous = None
    while previous != text:
        previous, text = text, _DOUBLE_PARENS.sub(r"(\1)", _SINGLE_TOKEN_PARENS.sub(r"\1", text))
    # brackets around a whole side of a relation add nothing: "((25)/(3))" from \frac is "25/3"
    parts = re.split(r"(<=|>=|≠|=|<|>)", text)
    return "".join(_strip_outer(x) if k % 2 == 0 else x for k, x in enumerate(parts))


def _strip_outer(side: str) -> str:
    """Brackets around a whole side of a relation (nothing outside them on that side) carry no meaning."""
    while len(side) >= 2 and side[0] == "(" and side[-1] == ")":
        depth = 0
        for k, ch in enumerate(side):
            depth += ch == "("
            depth -= ch == ")"
            if depth == 0 and k < len(side) - 1:
                return side                       # "(x+1)(x-2)": the first bracket closes early
        side = side[1:-1]
    return side


def _y_overlap(a, b) -> float:
    """Vertical intersection over union of two boxes (fractions of the page), 0 when either is missing."""
    if a is None or b is None or a.h <= 0 or b.h <= 0:
        return 0.0
    top, bottom = max(a.y, b.y), min(a.y + a.h, b.y + b.h)
    inter = max(0.0, bottom - top)
    union = max(a.y + a.h, b.y + b.h) - min(a.y, b.y)
    return inter / union if union > 0 else 0.0


def _x_overlap(a, b) -> float:
    """Horizontal intersection over the narrower box: 1 when one line's box sits inside the other's columns."""
    if a is None or b is None or a.w <= 0 or b.w <= 0:
        return 0.0
    inter = max(0.0, min(a.x + a.w, b.x + b.w) - max(a.x, b.x))
    return inter / min(a.w, b.w)


MIN_X_OVERLAP = 0.3


def _pair_score(p, v) -> float:
    """How strongly a primary line and a verifier line are the same written line. 0 = never pair them.
    Position (both axes) is the main evidence when both readers give one; text is the fallback."""
    from difflib import SequenceMatcher
    spatial = _y_overlap(p.bbox, v.bbox)
    kp, kv = reading_key(p.latex), reading_key(v.latex)
    if kp == kv:
        text = 2.0
    else:
        ratio = SequenceMatcher(None, kp, kv).ratio()
        text = ratio if ratio >= 0.6 else 0.0
    if p.bbox is not None and v.bbox is not None:
        # v0.22.1: two lines in different columns are different lines, even on the same row and even with the
        # same text; never pair them (each is then asked about as a line only one reader saw)
        if _x_overlap(p.bbox, v.bbox) < MIN_X_OVERLAP:
            return 0.0
        if spatial >= 0.3:
            return 1.0 + spatial + text
        return 0.0 if spatial == 0 and text < 2.0 else text    # boxes that do not overlap: only an exact text match
    return text


def align(p_steps: list, v_steps: list) -> list[tuple]:
    """Order-preserving pairing of the two readers' lines that maximises the total pairing score (both lists
    are short). Returns (primary or None, verifier or None) in page order; every line of both appears once."""
    n, m = len(p_steps), len(v_steps)
    score = [[_pair_score(p, v) for v in v_steps] for p in p_steps]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            options = [best[i + 1][j], best[i][j + 1]]
            if score[i][j] > 0:
                options.append(score[i][j] + best[i + 1][j + 1])
            best[i][j] = max(options)
    out, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and score[i][j] > 0 and best[i][j] == score[i][j] + best[i + 1][j + 1]:
            out.append((p_steps[i], v_steps[j])); i += 1; j += 1
        elif i < n and (j >= m or best[i][j] == best[i + 1][j]):
            # a primary-only line goes before a verifier-only line only when it sits higher on the page
            if j < m and best[i][j] == best[i][j + 1] and _above(v_steps[j], p_steps[i]):
                out.append((None, v_steps[j])); j += 1
            else:
                out.append((p_steps[i], None)); i += 1
        else:
            out.append((None, v_steps[j])); j += 1
    return out


def _above(a, b) -> bool:
    return a.bbox is not None and b.bbox is not None and a.bbox.y < b.bbox.y


class ConsensusReader:
    """PhotoReader: `primary` (a vision model) and `verifier` (Mathpix) read every page in parallel."""

    name = "consensus"

    def __init__(self, primary, verifier) -> None:
        self.primary, self.verifier = primary, verifier

    def read(self, images, question_text=None):
        with ThreadPoolExecutor(2) as pool:
            # each thread runs in a copy of the caller's context, so the AI cost attribution (ai_cost._CURRENT: which
            # student, which feature) reaches the model call: per-student budgets and cost now cover handwriting
            # (pilot smoke test, finding 6)
            fp = pool.submit(contextvars.copy_context().run, self.primary.read, images, question_text)
            fv = pool.submit(contextvars.copy_context().run, self.verifier.read, images, question_text)
            primary, p_err = _outcome(fp)
            verifier, v_err = _outcome(fv)
        if primary is None and verifier is None:
            raise p_err if isinstance(p_err, ProviderError) else (v_err or p_err)
        calls = []
        for out in (primary, verifier):
            if out is not None:
                calls += list(getattr(out[1], "calls", []) or [])
        usage = UsageLog(calls=calls)
        if primary is None or verifier is None:
            only = (primary or verifier)[0]
            return ParsedWorking(question_text=question_text, steps=[
                s.model_copy(update={"index": i, "reading_method": SINGLE,
                                     "bbox": s.bbox if verifier is not None else None})
                for i, s in enumerate(sorted(only.steps, key=lambda s: s.index))]), usage
        p_steps = sorted(primary[0].steps, key=lambda s: s.index)
        v_steps = sorted(verifier[0].steps, key=lambda s: s.index)
        steps = []
        for i, (p, v) in enumerate(align(p_steps, v_steps)):
            if v is None:          # only the primary reader saw it: kept, asked about, no measured position
                steps.append(Step(index=i, latex=p.latex, sympy=p.sympy, bbox=None,
                                  read_confidence=p.read_confidence, alternatives=list(p.alternatives),
                                  reading_method=UNMATCHED, readers={"primary": p.latex}))
                continue
            if p is None:          # only the verifier saw it: kept in its place, asked about
                steps.append(Step(index=i, latex=v.latex, sympy=None, bbox=v.bbox,
                                  read_confidence=v.read_confidence, alternatives=list(v.alternatives),
                                  reading_method=VERIFIER_ONLY, readers={"verifier": v.latex}))
                continue
            conf = min(p.read_confidence, v.read_confidence)
            if reading_key(p.latex) == reading_key(v.latex):
                method, alts = AGREE, list(p.alternatives)
            else:
                method, alts = DISAGREE, list(p.alternatives) + [v.latex]
            steps.append(Step(index=i, latex=p.latex, sympy=p.sympy, bbox=v.bbox, read_confidence=conf,
                              alternatives=alts, reading_method=method,
                              readers={"primary": p.latex, "verifier": v.latex}))
        return ParsedWorking(question_text=question_text, steps=steps), usage


def _outcome(future):
    try:
        return future.result(), None
    except (ProviderError, UnreadableInputError) as exc:
        return None, exc
