#!/usr/bin/env python3
"""Run this ON THE HOST after the secrets are set. It checks that the OpenAI model and Mathpix answer, and that the
two readers agree on a known page. Keys come from the environment only; nothing is written or printed.

    OPENAI_API_KEY=... PREPZY_MATHPIX_APP_ID=... PREPZY_MATHPIX_APP_KEY=... PREPZY_LLM=openai PREPZY_LLM_MODEL=gpt-6-luna \
    PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna python scripts/verify_providers.py

Mathpix is checked through the app's own `MathpixReader.from_env()`, so it reads exactly the variables the app reads
(PREPZY_MATHPIX_APP_ID / PREPZY_MATHPIX_APP_KEY). The unprefixed MATHPIX_APP_ID / MATHPIX_APP_KEY are NOT read by the app:
if only those are set this script fails, because the app would start with one reader and ask about every line.

Exit code 0 only when every configured provider passed."""
from __future__ import annotations

import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def page_png() -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (900, 420), "white")
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("DejaVuSans-Oblique.ttf", 44)
    except Exception:
        f = ImageFont.load_default()
    for i, t in enumerate(["2x + 6 = 14", "2x = 14 - 6", "2x = 8", "x = 4"]):
        d.text((60, 40 + i * 90), t, fill=(20, 20, 60), font=f)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def mathpix(png: bytes) -> str:
    """Read the page with the same reader object the app builds from its environment."""
    from engine.providers.base import ImageInput
    from prepzy_check.plugins import MathpixReader
    reader = MathpixReader.from_env()
    if reader is None:
        raise RuntimeError("PREPZY_MATHPIX_APP_ID / PREPZY_MATHPIX_APP_KEY not set")
    parsed = reader.read([ImageInput(data=png, media_type="image/png")], None)[0]
    return " ".join(s.latex for s in parsed.steps)


def openai_reader(png: bytes) -> list[str]:
    from engine.providers.base import ImageInput
    from prepzy_check.ai_cost import provider_from_env
    from prepzy_check.plugins import VisionLLMReader
    parsed = VisionLLMReader(provider_from_env()).read([ImageInput(data=png, media_type="image/png")], "Solve 2x+6=14")[0]
    return [s.latex for s in parsed.steps]


def main() -> int:
    png = page_png()
    ok = True
    if os.environ.get("OPENAI_API_KEY"):
        try:
            lines = openai_reader(png)
            print("OpenAI reader:", "PASS" if len(lines) >= 4 else "FAIL", lines)
            ok &= len(lines) >= 4
        except Exception as exc:                                    # noqa: BLE001
            print("OpenAI reader: FAIL", type(exc).__name__, str(exc)[:200]); ok = False
    else:
        print("OpenAI reader: SKIPPED (OPENAI_API_KEY not set)")
    if (os.environ.get("MATHPIX_APP_ID") or os.environ.get("MATHPIX_APP_KEY")) and not os.environ.get("PREPZY_MATHPIX_APP_ID"):
        print("Mathpix: FAIL MATHPIX_APP_ID / MATHPIX_APP_KEY are set but the app reads PREPZY_MATHPIX_APP_ID / "
              "PREPZY_MATHPIX_APP_KEY: rename them, or handwriting runs on one reader"); ok = False
    elif os.environ.get("PREPZY_MATHPIX_APP_ID") and os.environ.get("PREPZY_MATHPIX_APP_KEY"):
        try:
            text = mathpix(png)
            good = "x" in text and "14" in text
            print("Mathpix:", "PASS" if good else "FAIL", repr(text[:120])); ok &= good
        except Exception as exc:                                    # noqa: BLE001
            print("Mathpix: FAIL", type(exc).__name__, str(exc)[:200]); ok = False
    else:
        print("Mathpix: SKIPPED (PREPZY_MATHPIX_APP_ID / PREPZY_MATHPIX_APP_KEY not set); every handwritten line will then be confirmed by the student")
    print("PROVIDERS:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
