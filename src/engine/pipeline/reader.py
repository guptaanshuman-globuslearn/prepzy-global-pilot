"""Turns photos (or typed lines) into a ParsedWorking."""

from __future__ import annotations

import io
import logging
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from engine.domain.models import ParsedWorking, Step
from engine.pipeline import scan
from engine.pipeline.transcription import reconcile
from engine.prompts import load_prompt
from engine.providers.base import (
    ImageInput,
    ModelProvider,
    ProviderError,
    UnreadableInputError,
    UsageLog,
)

log = logging.getLogger(__name__)


try:  # iPhone photos are HEIC by default; pillow-heif (BSD) lets Pillow decode them
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:  # pragma: no cover
    pass


def prepare_image(data: bytes, max_side_px: int, *, max_pixels: int = 25_000_000,
                  enhance: bool = False) -> ImageInput:
    """Validate, orient, strip metadata and normalize an uploaded image.

    This is a safety boundary, not a replacement for the HTTP upload byte limit. Pillow's
    decompression-bomb warnings are treated as errors here; extremely large decoded images can
    otherwise consume disproportionate memory. The original upload should never be sent to a
    model before this function succeeds.
    """
    if not data:
        raise ValueError("empty image upload")
    if max_side_px < 256:
        raise ValueError("max_side_px must be at least 256")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as raw:
                if raw.format not in {"JPEG", "PNG", "WEBP", "HEIF", "HEIC"}:
                    raise ValueError("unsupported image format")
                width, height = raw.size
                if width < 1 or height < 1 or width * height > max_pixels:
                    raise ValueError("image dimensions exceed the permitted limit")
                raw.verify()
            # Re-open after verify(): Pillow consumes the decoder state during verification.
            with Image.open(io.BytesIO(data)) as raw:
                image = ImageOps.exif_transpose(raw).convert("RGB")
                if enhance:  # find and flatten the page, remove shadows (OpenCV, optional)
                    image, _ = scan.enhance(image)
                image.thumbnail((max_side_px, max_side_px), Image.Resampling.LANCZOS)
                out = io.BytesIO()
                image.save(out, format="JPEG", quality=90, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise ValueError("invalid or unsafe image upload") from exc
    return ImageInput(data=out.getvalue(), media_type="image/jpeg")


class VisionReader:
    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider
        self._system = load_prompt("read_working")

    def read(self, images: list[ImageInput], question_text: str | None = None
             ) -> tuple[ParsedWorking, UsageLog]:
        prompt = "Transcribe the working in these photos."
        if question_text:
            prompt += f"\nThe question, for context only:\n<question>{question_text}</question>"
        response = self._provider.complete_json(system=self._system, prompt=prompt, images=images,
                                                max_tokens=4000)
        try:
            working = ParsedWorking.model_validate(response.payload)
        except (ValueError, TypeError) as exc:
            raise ProviderError(f"reader returned an invalid structure: {exc}") from exc
        if not working.steps:
            raise UnreadableInputError("no working found on the page")
        # Model output must not silently invent page coordinates or impossible confidence values.
        # Pydantic validates ranges; this check catches repeated or unstable step identifiers.
        indices = [step.index for step in working.steps]
        if len(indices) != len(set(indices)):
            raise ProviderError("reader returned duplicate step indices")
        if question_text and not working.question_text:
            working.question_text = question_text
        working, report = reconcile(working)
        if report.disagreements:
            log.info("reader transcription disagreed on lines %s", report.disagreements)
        if report.model_interpretations or report.model_form_only:   # step numbers only, never content
            log.info("reader plain form not used on lines %s; model form only on lines %s",
                     sorted(report.model_interpretations), report.model_form_only)
        usage = response.usage
        usage.role = usage.role or "reader"
        if len(images) == 1:
            usage.page = 0       # ParallelPageReader renumbers it to the page's place
        return working, UsageLog(calls=[usage])


def working_from_lines(lines: list[str], question_text: str | None = None) -> ParsedWorking:
    """Typed input and benchmark cases: each line is already in SymPy syntax."""
    return ParsedWorking(
        question_text=question_text,
        steps=[Step(index=i, latex=line, sympy=line) for i, line in enumerate(lines)],
    )


# 1.0.22: page preparation (decode, find and flatten the page, remove shadows, re-encode) is
# about 0.9 s per phone photo, and OpenCV releases the GIL while it works. The pages of a script
# are prepared in parallel on one shared, bounded pool, so a 12-page upload no longer takes
# twelve times one page, and many uploads together still use at most this many threads.
_PREPARE_POOL = None
PREPARE_THREADS = 4


def prepare_images(images: list[bytes], max_side: int, *, enhance: bool) -> list:
    """prepare_image for every page, in parallel, in the same order."""
    global _PREPARE_POOL
    if len(images) <= 1:
        return [prepare_image(data, max_side, enhance=enhance) for data in images]
    if _PREPARE_POOL is None:
        from concurrent.futures import ThreadPoolExecutor

        _PREPARE_POOL = ThreadPoolExecutor(max_workers=PREPARE_THREADS,
                                           thread_name_prefix="page-prep")
    return list(_PREPARE_POOL.map(lambda data: prepare_image(data, max_side, enhance=enhance),
                                  images))
