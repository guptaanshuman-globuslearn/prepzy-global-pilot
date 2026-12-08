"""v0.15: charts and the v0.15 content. (The full-length simulations were removed with the maths-only cut.)"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from prepzy_check import charts, content_v15
from prepzy_check.cartridge import load_all

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def test_charts_are_deterministic_escaped_and_carry_their_data():
    spec = {"kind": "bar", "title": "<script>alert(1)</script> & sales", "categories": ["A", "B"],
            "series": [{"name": "2024", "values": [3, 7]}]}
    svg = charts.render(spec)
    assert svg == charts.render(spec)
    assert "<script>" not in svg and "&lt;script&gt;" in svg
    fig = charts.figure(spec)
    assert fig["src"].startswith("data:image/svg+xml;base64,")
    assert fig["data_table"]["rows"] == [["A", "3"], ["B", "7"]]
    charts.check_figure(fig)
    fig["spec"]["series"][0]["values"][1] = 8
    with pytest.raises(charts.ChartError):
        charts.check_figure(fig)
    with pytest.raises(charts.ChartError):
        charts.render({"kind": "pie", "title": "x"})
    assert charts.nice_ticks(0, 97)[-1] >= 97


def test_every_banked_chart_matches_its_stored_data(carts):
    n = 0
    for cart in carts.values():
        for q in cart.questions.values():
            fig = (q.stimulus or {}).get("figure")
            if fig and fig.get("spec"):
                charts.check_figure(fig)
                n += 1
    assert n >= 100


def test_v15_content_is_reproducible_and_committed(carts):
    built = content_v15.build()
    for cid, rows in built.items():
        path = ROOT / "cartridges" / cid / "generated" / "v15.jsonl"
        on_disk = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        assert on_disk == json.loads(json.dumps(rows)), cid
        level = ROOT / "cartridges" / cid / "retired" / "level.json"      # items the level audit retired are not served
        retired = set(json.loads(level.read_text(encoding="utf-8")).get("retired_ids", ())) if level.exists() else set()
        for r in rows:
            assert r["id"] in carts[cid].questions or r["id"] in retired, r["id"]


def test_gre_data_interpretation_has_the_volume_a_section_needs(carts):
    assert sum(1 for q in carts["gre_quant"].questions.values() if q.skill == "data_interpretation") >= 30
