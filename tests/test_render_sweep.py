"""The rendering sweep can see the defects it claims to see (so zero defects on the served banks means something)."""
import importlib.util
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("render_sweep", ROOT / "scripts" / "render_sweep.py")
RS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RS)


def _run(items, width):
    with pw.sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": width, "height": 900})
        pg.set_content(RS.page_html())
        out = dict(pg.evaluate(RS.JS, items))
        b.close()
    return out


def test_sweep_flags_raw_latex_overflow_and_broken_figures_and_passes_clean_items():
    items = [
        {"id": "ok", "q": "What is x^2 + 3x - 5 when x = 2?", "c": {"A": "5", "B": "7", "C": "9", "D": "11"}, "fig": None},
        {"id": "raw", "q": r"Find \unsupportedcommand{x} given $a^{b}$ here", "c": {"A": "1", "B": "2"}, "fig": None},
        {"id": "wide", "q": "A" * 400, "c": {"A": "B" * 300, "B": "2"}, "fig": None},
        {"id": "fig", "q": "See the figure and compute the value of x in this problem.", "c": {"A": "1", "B": "2"},
         "fig": {"src": "data:image/svg+xml;base64,AAAA", "alt": "x"}},
    ]
    got = _run(items, 360)
    assert got["ok"] == []
    assert "raw_latex" in got["raw"]
    assert {"horizontal_overflow", "clipped", "beyond_viewport"} & set(got["wide"])
    assert "figure_not_loaded" in got["fig"]
