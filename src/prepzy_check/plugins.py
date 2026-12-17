"""The two places you plug in your own models: an LLM and a handwriting reader (OCR).

Neither is required. With nothing plugged in, the reference runs fully offline:

  * typed working is checked by the maths engine and the cartridge's answer key;
  * a photo needs a reader, so photo checks say so and ask for typed working instead.

When you plug in an LLM it is only ever asked to EXTRACT or SUGGEST, never to decide:

  * as the step judge, its view of a line the engine could not prove becomes at most
    "take another look at this step", never "this step is wrong";
  * as the reader, it transcribes photos (each line with a confidence) and nothing else.

The rule from the brief, "the model extracts, code decides", is enforced in checker.py, not by
trusting the model. See docs/06_PLUGGING_IN_YOUR_LLM_AND_OCR.md for worked examples.
"""

from __future__ import annotations

import re
from typing import Any, Protocol

from engine.domain.models import ParsedWorking
from engine.providers.base import ImageInput, ModelProvider, ModelResponse, ModelUsage, UsageLog

__all__ = [
    "ImageInput",
    "LLM",
    "ModelProvider",
    "NoLLM",
    "PhotoReader",
    "ScriptedLLM",
    "TranscriptReader",
    "VisionLLMReader",
]

# The engine's provider interface, re-exported under a plainer name. One method:
#
#     complete_json(*, system: str, prompt: str, images: list[ImageInput] | None = None,
#                   max_tokens: int = 2000) -> ModelResponse      # ModelResponse.payload is a dict
#
# Wrap your vendor's SDK in a class with this method (about 20 lines; see docs/06).
LLM = ModelProvider


class NoLLM:
    """The default: no model. The step judge answers "uncertain" for every line, which the
    engine treats as no evidence either way, so only proofs decide the result."""

    name = "none"

    def complete_json(self, *, system: str, prompt: str, images: list[ImageInput] | None = None,
                      max_tokens: int = 2000) -> ModelResponse:
        indices = [int(m) for m in re.findall(r"^line (-?\d+):", prompt, flags=re.MULTILINE)]
        return ModelResponse(
            payload={"steps": [{"index": i, "correct": True, "uncertain": True,
                                "reason": "No AI judge configured."} for i in indices],
                     "concept_tags": []},
            usage=ModelUsage(provider="none", model="none"))


class ScriptedLLM:
    """A stand-in model for tests and demos: returns what you give it.

    `responder(system, prompt) -> dict` or a fixed dict. Use it to see exactly how the checker
    treats a model's answer (for example, a judge that wrongly says a correct line is wrong)."""

    name = "scripted"

    def __init__(self, responder: Any) -> None:
        self._responder = responder
        self.calls: list[dict[str, Any]] = []

    def complete_json(self, *, system: str, prompt: str, images: list[ImageInput] | None = None,
                      max_tokens: int = 2000) -> ModelResponse:
        self.calls.append({"system": system, "prompt": prompt, "images": len(images or [])})
        payload = self._responder(system, prompt) if callable(self._responder) \
            else self._responder
        return ModelResponse(payload=payload, usage=ModelUsage(provider="scripted",
                                                               model="scripted"))


class PhotoReader(Protocol):
    """Turns photos of working into lines, each with a reading confidence (0..1).

    Return a ParsedWorking: steps[i].latex is what was written (for display), steps[i].sympy
    the same line as maths (or None for words), steps[i].read_confidence how sure the reader
    is. Lines below the confirm threshold are shown back to the student before checking.

    Two ready implementations:
      * VisionLLMReader(your_llm) below: a vision LLM transcribes the page using the prompt
        in engine/prompts/read_working.md;
      * TranscriptReader below: returns transcriptions registered in advance (for demos and
        tests, and as the shape to follow when your OCR runs elsewhere).
    """

    def read(self, images: list[ImageInput], question_text: str | None = None
             ) -> tuple[ParsedWorking, UsageLog]: ...


class VisionLLMReader:
    """A PhotoReader built on your vision-capable LLM, using the engine's transcription prompt
    (engine/prompts/read_working.md). Each photo is validated, EXIF-rotated, stripped of
    metadata and resized before it is sent (engine/pipeline/reader.py:prepare_image); set
    `enhance=True` to also find and flatten the page with OpenCV."""

    name = "vision_llm"

    def __init__(self, llm: ModelProvider, *, max_side_px: int = 2000,
                 enhance: bool = False) -> None:
        from engine.pipeline.reader import VisionReader

        self._reader = VisionReader(llm)
        self._max_side_px = max_side_px
        self._enhance = enhance

    def read(self, images: list[ImageInput], question_text: str | None = None
             ) -> tuple[ParsedWorking, UsageLog]:
        from engine.pipeline.reader import prepare_image

        prepared = [prepare_image(i.data, self._max_side_px, enhance=self._enhance)
                    for i in images]
        return self._reader.read(prepared, question_text)


class TranscriptReader:
    """A reader that returns a transcription you already have, keyed by image bytes.

    Register `image bytes -> list of (line, confidence)`; reading an unregistered image raises,
    exactly as a real reader that cannot read a page would."""

    name = "transcript"

    def __init__(self) -> None:
        self._known: dict[bytes, list[tuple[str, float]]] = {}

    def register(self, image: bytes, lines: list[tuple[str, float]]) -> None:
        self._known[image] = lines

    def read(self, images: list[ImageInput], question_text: str | None = None
             ) -> tuple[ParsedWorking, UsageLog]:
        from engine.domain.models import Step
        from engine.providers.base import UnreadableInputError

        steps = []
        for image in images:
            lines = self._known.get(image.data)
            if lines is None:
                raise UnreadableInputError("no transcription registered for this image")
            for text, confidence in lines:
                steps.append(Step(index=len(steps), latex=text, sympy=text,
                                  read_confidence=confidence))
        return (ParsedWorking(question_text=question_text, steps=steps),
                UsageLog(calls=[ModelUsage(provider="transcript", role="reader")]))


_ARRAY = re.compile(r"\\begin\{(array|aligned|gathered|align\*?|gather\*?|cases)\}(\{[lcr|]*\})?(.*?)\\end\{\1\}", re.S)
_DISPLAY = re.compile(r"^(?:\\\[(.*)\\\]|\\\((.*)\\\)|\$\$(.*)\$\$|\$(.*)\$)$", re.S)


def _unwrap(text: str) -> str:
    """Drop the display delimiters a reader puts round a line (\\[ \\], \\( \\), $$ $$, $ $)."""
    t = text.strip()
    while True:
        m = _DISPLAY.match(t)
        if not m:
            return t
        t = next(g for g in m.groups() if g is not None).strip()


def _split_arrays(lines: list[dict]) -> list[dict]:
    """A line Mathpix returns as an equation stack (\\begin{array} ... \\\\ ... \\end{array}, bare or inside
    \\[ \\]) becomes one line per row; text before or after the stack on the same line is a row of its own. The
    rows keep the stack's confidence; the stack's box is not divided (a row's own position is unknown, so it
    gets none rather than a guessed one)."""
    out = []
    for ln in lines:
        text = _unwrap(str(ln.get("text", "")))
        if not _ARRAY.search(text):
            out.append({**ln, "text": text} if text != str(ln.get("text", "")) else ln)
            continue
        rows, pos = [], 0
        for m in _ARRAY.finditer(text):
            rows.append(text[pos:m.start()])
            rows.extend(re.split(r"\\\\(?:\[[^\]]*\])?", m.group(3)))
            pos = m.end()
        rows.append(text[pos:])
        for row in rows:
            row = _unwrap(row.replace("&", "").strip())
            if row:
                out.append({**ln, "text": row, "cnt": None})
    return out


_RELATION = re.compile(r"=|<|>|\\le|\\ge|\\ne|≤|≥|≠")


def _mathpix_rows(words: list) -> list[dict]:
    """Mathpix word_data -> one entry per written row: items whose boxes overlap vertically by more than half
    the smaller height are one row, joined left to right. The row's contour is the union of its items';
    its confidence is the lowest of its items'."""
    items = []
    for w in words:
        if not isinstance(w, dict) or not str(w.get("text", "")).strip():
            continue
        if w.get("type") in {"diagram", "chart", "table", "figure"} or not w.get("included", True):
            continue
        try:
            pts = [(float(p[0]), float(p[1])) for p in w.get("cnt") or []]
        except (TypeError, ValueError, IndexError):
            pts = []
        if not pts:
            continue
        ys, xs = [p[1] for p in pts], [p[0] for p in pts]
        conf = w.get("confidence", w.get("confidence_rate", 0.5))
        items.append({"text": str(w["text"]).strip(), "conf": 0.5 if conf is None else float(conf),
                      "y0": min(ys), "y1": max(ys), "x0": min(xs), "x1": max(xs)})
    items.sort(key=lambda i: (i["y0"] + i["y1"]) / 2)
    rows: list[dict] = []
    for it in items:
        for row in rows:
            overlap = min(row["y1"], it["y1"]) - max(row["y0"], it["y0"])
            if overlap > 0.5 * max(1.0, min(row["y1"] - row["y0"], it["y1"] - it["y0"])):
                row["items"].append(it)
                row["y0"], row["y1"] = min(row["y0"], it["y0"]), max(row["y1"], it["y1"])
                break
        else:
            rows.append({"items": [it], "y0": it["y0"], "y1": it["y1"]})
    out = []
    for row in rows:
        # two items that each state a relation are two steps, even when they sit close enough to share a row
        # (pilot technical notes, Dec 14: "3x + 5 = 20" and "3x = 15" came back as one line): one row each,
        # left to right when side by side, top to bottom otherwise
        steps = [i for i in row["items"] if _RELATION.search(i["text"])]
        if len(steps) > 1 and len(steps) == len(row["items"]):
            h = max(1.0, row["y1"] - row["y0"])
            side = all(abs((a["y0"] + a["y1"]) - (b["y0"] + b["y1"])) / 2 < 0.25 * h for a in steps for b in steps)
            for it in sorted(steps, key=(lambda i: i["x0"]) if side else (lambda i: (i["y0"] + i["y1"]) / 2)):
                out.append({"text": it["text"], "confidence": it["conf"],
                            "cnt": [[it["x0"], it["y0"]], [it["x1"], it["y0"]], [it["x1"], it["y1"]], [it["x0"], it["y1"]]]})
            continue
        row["items"].sort(key=lambda i: i["x0"])
        x0, x1 = min(i["x0"] for i in row["items"]), max(i["x1"] for i in row["items"])
        out.append({"text": " ".join(i["text"] for i in row["items"]),
                    "confidence": min(i["conf"] for i in row["items"]),
                    "cnt": [[x0, row["y0"]], [x1, row["y0"]], [x1, row["y1"]], [x0, row["y1"]]]})
    return out


def _contour_box(contour, image: bytes, page: int):
    """The line's position as Mathpix measured it: the bounding box of its contour (pixel points on the
    image that was sent), as fractions of that image. None when Mathpix gave no usable contour; a line
    without a position is shown without a highlight, never with a guessed one (v0.22, docs/54)."""
    try:
        points = [(float(p[0]), float(p[1])) for p in contour or []]
        if len(points) < 2:
            return None
        import io
        from PIL import Image
        from engine.domain.models import BoundingBox
        with Image.open(io.BytesIO(image)) as im:
            width, height = im.size
        xs = [min(max(x, 0.0), width) for x, _ in points]
        ys = [min(max(y, 0.0), height) for _, y in points]
        x0, y0 = min(xs) / width, min(ys) / height
        w, h = (max(xs) - min(xs)) / width, (max(ys) - min(ys)) / height
        if w <= 0 or h <= 0:
            return None
        return BoundingBox(page=page, x=x0, y=y0, w=min(w, 1 - x0), h=min(h, 1 - y0))
    except (TypeError, ValueError, IndexError, OSError):
        return None


class MathpixReader:
    """A PhotoReader backed by Mathpix OCR (handwritten maths to LaTeX, line by line, with a
    confidence per line): the primary handwriting reader in docs/37's responsibility map.

    Mathpix only transcribes. Each line's LaTeX is converted to a checkable form by the engine's
    own converter (engine/pipeline/latex.py); a line it cannot convert is kept as prose for the
    student to confirm, never guessed. Photos go through the same validation boundary as every
    reader (prepare_image: format check, EXIF rotation, metadata stripped, resized).

    Configure with PREPZY_MATHPIX_APP_ID and PREPZY_MATHPIX_APP_KEY (see `from_env`). Before any
    student photo is sent, confirm the account's data-retention settings with Mathpix (docs/38):
    the request asks Mathpix not to keep the image (`metadata.improve_mathpix = false`).
    `transport` is injectable so tests run without a network.
    """

    name = "mathpix"
    URL = "https://api.mathpix.com/v3/text"

    def __init__(self, app_id: str, app_key: str, *, max_side_px: int = 2000, timeout: float = 30.0,
                 transport=None) -> None:
        if not app_id or not app_key:
            raise ValueError("Mathpix needs an app id and an app key")
        self._id, self._key = app_id, app_key
        self._max_side_px, self._timeout, self._transport = max_side_px, timeout, transport

    @classmethod
    def from_env(cls, env: dict | None = None) -> "MathpixReader | None":
        import os
        env = env if env is not None else os.environ
        app_id, key = env.get("PREPZY_MATHPIX_APP_ID", ""), env.get("PREPZY_MATHPIX_APP_KEY", "")
        return cls(app_id, key) if app_id and key else None

    def _post(self, body: dict) -> dict:
        import httpx
        from engine.providers.base import ProviderError
        kw = {"timeout": self._timeout}
        if self._transport is not None:
            kw["transport"] = self._transport
        try:
            with httpx.Client(**kw) as client:
                r = client.post(self.URL, json=body, headers={"app_id": self._id, "app_key": self._key})
        except httpx.HTTPError as exc:
            raise ProviderError(f"Mathpix request failed: {type(exc).__name__}") from exc
        if r.status_code != 200:
            raise ProviderError(f"Mathpix returned HTTP {r.status_code}")
        try:
            return r.json()
        except ValueError as exc:
            raise ProviderError("Mathpix returned invalid JSON") from exc

    def read(self, images: list[ImageInput], question_text: str | None = None
             ) -> tuple[ParsedWorking, UsageLog]:
        import base64
        import time
        from engine.domain.models import Step
        from engine.pipeline.latex import latex_to_checkable
        from engine.pipeline.reader import prepare_image
        from engine.providers.base import ModelUsage, ProviderError, UnreadableInputError

        steps, calls = [], []
        for page, image in enumerate(images):
            prepared = prepare_image(image.data, self._max_side_px)
            t0 = time.monotonic()
            data = self._post({
                "src": "data:image/jpeg;base64," + base64.b64encode(prepared.data).decode("ascii"),
                # word_data, not line_data: line_data returns a stack of equations as ONE \begin{array} line
                # (measured on 14 Nov 2026: 3-5 line pages came back as a single line), word_data returns each
                # row with its own contour and confidence (docs/55)
                "formats": ["text"], "include_word_data": True,
                "math_inline_delimiters": ["", ""], "rm_spaces": True,
                "metadata": {"improve_mathpix": False}})
            try:
                if not isinstance(data, dict):
                    raise TypeError("response is not an object")
                if data.get("error"):
                    info = data.get("error_info")
                    raise ProviderError(f"Mathpix could not read page {page + 1}: "
                                        f"{info.get('id', 'error') if isinstance(info, dict) else 'error'}")
                calls.append(ModelUsage(provider="mathpix", role="reader",
                                        latency_ms=int(1000 * (time.monotonic() - t0)), page=page))
                lines = (_split_arrays(_mathpix_rows(data["word_data"])) if data.get("word_data") else
                         _split_arrays([ln for ln in data.get("line_data") or [] if isinstance(ln, dict)
                                        and ln.get("included", True)
                                        and ln.get("type") not in {"diagram", "chart", "table", "figure"}
                                        and str(ln.get("text", "")).strip()]))
                if not lines and str(data.get("text", "")).strip():
                    lines = [{"text": t, "confidence": data.get("confidence", 0.5)}
                             for t in str(data["text"]).splitlines() if t.strip()]
                for ln in lines:
                    latex = str(ln["text"]).strip()
                    # The faithful, guarded converter (the one transcription.reconcile uses), not the bare
                    # LaTeX-to-text step: it refuses what it cannot read exactly (words that change a value,
                    # +-, two statements on a line, table rows, prose) and returns None, which leaves the
                    # line for the student to confirm. latex_to_text alone turned "x = 5 \\text{ thousand}"
                    # into "x = 5" and "x = \\pm 5" into "x = +- 5", wrong checkable forms with no warning.
                    sym = latex_to_checkable(latex)
                    conf = ln.get("confidence", ln.get("confidence_rate", 0.5))
                    conf = min(1.0, max(0.0, float(conf if conf is not None else 0.5)))
                    if conf != conf:                       # NaN is not a confidence
                        conf = 0.0
                    steps.append(Step(index=len(steps), latex=latex, sympy=sym, read_confidence=conf,
                                      reading_method="single", readers={"mathpix": latex},
                                      bbox=_contour_box(ln.get("cnt"), prepared.data, page)))
            except (TypeError, ValueError, AttributeError, KeyError) as exc:
                raise ProviderError(f"Mathpix returned an unexpected response ({type(exc).__name__})") from exc
        if not steps:
            raise UnreadableInputError("no working found on the page")
        return ParsedWorking(question_text=question_text, steps=steps), UsageLog(calls=calls)
