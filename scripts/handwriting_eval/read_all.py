"""Read every corpus page with each reader once and cache the raw output (so scoring never re-bills).
Readers: mathpix_line (the app's current request: line_data), mathpix_word (word_data, grouped into rows),
luna_low (gpt-6-luna, reasoning_effort=low, through the app's VisionLLMReader, no question text)."""
import base64
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx

REPO = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(REPO / "src"))
from engine.providers.base import ImageInput
from engine.providers.http import OpenAIProvider
from prepzy_check.plugins import VisionLLMReader

CORPUS = Path(sys.argv[1]); CACHE = CORPUS / "cache"; CACHE.mkdir(exist_ok=True)
which = sys.argv[2:] or ["mathpix_line", "mathpix_word", "luna_low"]
MP_HEAD = {"app_id": os.environ["PREPZY_MATHPIX_APP_ID"], "app_key": os.environ["PREPZY_MATHPIX_APP_KEY"]}


def mathpix(img: bytes, mode: str) -> dict:
    body = {"src": "data:image/jpeg;base64," + base64.b64encode(img).decode(), "formats": ["text"],
            "math_inline_delimiters": ["", ""], "rm_spaces": True, "metadata": {"improve_mathpix": False},
            ("include_line_data" if mode == "line" else "include_word_data"): True}
    t = time.monotonic()
    r = httpx.post("https://api.mathpix.com/v3/text", json=body, headers=MP_HEAD, timeout=90)
    out = r.json(); out["_latency_ms"] = int(1000 * (time.monotonic() - t)); return out


def luna(img: bytes) -> dict:
    p = OpenAIProvider("gpt-6-luna", os.environ["OPENAI_API_KEY"], reasoning_effort="low", timeout=120)
    t = time.monotonic()
    w, u = VisionLLMReader(p).read([ImageInput(data=img, media_type="image/jpeg")])
    return {"steps": [s.model_dump() for s in w.steps], "_latency_ms": int(1000 * (time.monotonic() - t)),
            "usage": [c.model_dump() if hasattr(c, "model_dump") else vars(c) for c in u.calls]}


def job(entry, reader):
    f = CACHE / f"{entry['image']}.{reader}.json"
    if f.exists():
        return
    img = (CORPUS / entry["image"]).read_bytes()
    for attempt in range(3):
        try:
            out = mathpix(img, "line") if reader == "mathpix_line" else mathpix(img, "word") \
                if reader == "mathpix_word" else luna(img)
            f.write_text(json.dumps(out, default=str)); return
        except Exception as exc:          # noqa: BLE001 - recorded, retried
            err = f"{type(exc).__name__}: {str(exc)[:200]}"; time.sleep(2 + attempt * 3)
    f.write_text(json.dumps({"_error": err}))


manifest = json.loads((CORPUS / "manifest.json").read_text())
with ThreadPoolExecutor(6) as pool:
    list(pool.map(lambda a: job(*a), [(e, r) for r in which for e in manifest]))
errs = [p.name for p in CACHE.glob("*.json") if "_error" in json.loads(p.read_text())]
print("cached", len(list(CACHE.glob("*.json"))), "errors", len(errs), errs[:5])
