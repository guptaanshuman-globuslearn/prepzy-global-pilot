"""v0.15: full-length simulations, the server-side pause, question sets, charts and new content."""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

import pytest

from prepzy_check import charts, content_v15
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.mocks import FULL_EXAMS, Mocks, exam_shaped
from prepzy_check.practice import Practice, grade

ROOT = Path(__file__).resolve().parents[1]
SPECS = {e["id"]: e for e in json.loads((ROOT / "content/exam_specs.json").read_text())["entries"]}


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _mocks(carts):
    db = Store(":memory:")
    return Mocks(db, carts, Practice(db, carts))


def _right(q):
    a = q.answer
    if q.answer_format == "multi_blank_choice":
        return [f"{k}:{v}" for k, v in a["blanks"].items()]
    if "span_id" in a:
        return a["span_id"]
    if "parts" in a:
        return list(a["parts"])
    if "order" in a:
        return list(a["order"])
    if "pairs" in a:
        return [f"{k}:{v}" for k, v in a["pairs"].items()]
    if "text" in a:
        return a["text"]
    if "choices" in q.answer:
        return ",".join(q.answer["choices"])
    return q.answer.get("choice") or q.answer.get("value")


def _run(m, student, mid):
    v = m.view(student, mid)
    while not v.get("finished"):
        if v.get("on_break"):
            v = m.start_next(student, mid)
            continue
        while True:
            sec = v["section"]
            todo = [i for i in sec["items"] if i["id"] not in sec["answers"]]
            if not todo:
                break
            _, q = m.item(m._load(student, mid), todo[0]["id"])
            v = m.answer(student, mid, q.id, _right(q))
        m.submit_section(student, mid)
        v = m.view(student, mid)
    return m.results(student, mid)


@pytest.mark.parametrize("exam", sorted(FULL_EXAMS))
def test_every_full_simulation_is_available_and_matches_the_real_sections(carts, exam):
    m = _mocks(carts)
    assert m.full_availability(exam)["available"], m.full_availability(exam)
    st = m._load("u", m.create_full("u", exam, rng=random.Random(5))["id"])
    for sec, spec in zip(st["sections"], FULL_EXAMS[exam]["sections"]):
        name, cid, areas, stream, n, secs, nav, routed, edits, tools, brk = spec
        assert sec["time_limit"] == secs and sec["nav"] == nav and sec["cartridge"] == cid
        if not routed and nav == "free":
            assert len(sec["items"]) == n, (exam, name, len(sec["items"]))
            cart = carts[cid]
            for qid in sec["items"]:
                q = cart.questions[qid]
                assert exam_shaped(cid, q) and (not areas or q.content_area in areas)


def test_section_counts_and_times_come_from_the_verified_specs():
    for exam, spec in FULL_EXAMS.items():
        for name, cid, areas, stream, n, secs, *_ in spec["sections"]:
            sid = {"sat_rw": "sat.rw", "sat_math": "sat.math", "act_math": "act.math", "act_science": "act.science",
                   "gre_verbal": "gre.verbal", "gre_quant": "gre.quant", "gmat_quant": "gmat.quant",
                   "gmat_verbal": "gmat.verbal", "gmat_di": "gmat.di"}.get(cid)
            if cid == "act_english":
                sid = "act.reading" if areas[0].startswith("Reading") else "act.english"
            if cid == "lsat":
                sid = "lsat.rc" if areas == ["Reading Comprehension"] else "lsat.lr"
            if cid == "ielts_english":      # v0.16: IELTS full tests map by content area
                sid = "ielts.listening" if areas == ["Listening"] else "ielts.reading.academic"
            stages = SPECS[sid]["stages"]
            assert any(st["questions"] == n and st["minutes"] * 60 == secs for st in stages), (exam, name)


@pytest.mark.parametrize("exam", ["sat_full", "act_full", "lsat_full", "gmat_full", "gre_full"])
def test_a_perfect_full_simulation_scores_near_the_top_with_a_band(carts, exam):
    m = _mocks(carts)
    mid = m.create_full("ace", exam, rng=random.Random(2))["id"]
    res = _run(m, "ace", mid)
    total = res["score"]["total"]
    lo, hi = total["scale"]
    assert lo <= total["range"][0] <= total["estimate"] <= total["range"][1] <= hi
    assert total["estimate"] >= lo + 0.7 * (hi - lo), total
    assert all(e["correct"] for e in res["review"])
    assert {e["cartridge"] for e in res["review"]} == {s[1] for s in FULL_EXAMS[exam]["sections"]}


def test_act_composite_ignores_science_and_science_can_be_skipped(carts):
    m = _mocks(carts)
    mid = m.create_full("s", "act_full", rng=random.Random(1))["id"]
    v = m.view("s", mid)
    for _ in range(3):                                   # English, Math, Reading
        m.submit_section("s", mid)
        v = m.view("s", mid)
        assert v["on_break"] is True
        if v["break"]["optional"]:
            break
        m.start_next("s", mid)
    assert v["break"]["next"] == "Science (optional)"
    done = m.start_next("s", mid, skip=True)
    assert done["finished"] is True
    res = m.results("s", mid)
    assert res["sections"][-1]["skipped"] is True


def test_reloading_the_break_screen_never_starts_the_next_clock(carts):
    m = _mocks(carts)
    mid = m.create_full("b", "sat_full", rng=random.Random(3))["id"]
    m.submit_section("b", mid)
    for _ in range(5):                                   # reloads
        v = m.view("b", mid)
        assert v["on_break"] is True and v["section"] is None
    st = m._load("b", mid)
    assert st["sections"][1]["started"] is None
    with pytest.raises(Exception):
        m.answer("b", mid, "x", "A")
    with pytest.raises(Exception):
        m.submit_section("b", mid)
    with pytest.raises(Exception):
        m.start_next("b", mid, skip=True)                # a required section cannot be skipped
    v = m.start_next("b", mid)
    assert v["section"]["index"] == 1 and m._load("b", mid)["sections"][1]["started"]


def test_scheduled_break_is_reported_after_the_right_section(carts):
    m = _mocks(carts)
    mid = m.create_full("k", "sat_full", rng=random.Random(4))["id"]
    m.submit_section("k", mid)
    assert m.view("k", mid)["break"]["scheduled_seconds"] == 0       # between R&W modules
    m.start_next("k", mid)
    m.submit_section("k", mid)
    assert m.view("k", mid)["break"]["scheduled_seconds"] == 600     # the SAT's 10-minute break


def test_question_sets_are_served_whole_and_in_order(carts):
    m = _mocks(carts)
    for exam in ("lsat_full", "act_full"):
        st = m._load("q", m.create_full("q", exam, rng=random.Random(9))["id"])
        for sec in st["sections"]:
            if not sec["items"]:
                continue
            cart = carts[sec["cartridge"]]
            qs = [cart.questions[i] for i in sec["items"]]
            seen: dict[str, list[int]] = {}
            for pos, q in enumerate(qs):
                if q.set_id:
                    seen.setdefault(q.set_id, []).append(pos)
            for sid, positions in seen.items():
                size = sum(1 for q in cart.questions.values() if q.set_id == sid)
                assert len(positions) == size, (sid, positions)
                assert positions == list(range(positions[0], positions[0] + size))
                assert [qs[p].set_pos for p in positions] == list(range(1, size + 1))


def test_gmat_one_at_a_time_section_serves_a_whole_msr_set(carts):
    m = _mocks(carts)
    found = False
    for seed in range(12):
        mid = m.create_full(f"g{seed}", "gmat_full", rng=random.Random(seed))["id"]
        st = m._load(f"g{seed}", mid)
        st["current"] = 2                                 # jump to Data Insights for the test
        st["sections"][2]["items"] = []
        m._save(mid, st)
        v = m.view(f"g{seed}", mid)
        cart = carts["gmat_di"]
        while v["section"]["phase"] == "answer":
            q = cart.questions[v["section"]["items"][-1]["id"]]
            v = m.answer(f"g{seed}", mid, q.id, _right(q))
        ids = v["section"]["all_ids"]
        assert len(ids) == 20
        sets = Counter(cart.questions[i].set_id for i in ids if cart.questions[i].set_id)
        for sid, k in sets.items():
            found = True
            assert k == 3
            pos = [ids.index(i) for i in ids if cart.questions[i].set_id == sid]
            assert pos == list(range(pos[0], pos[0] + 3))
    assert found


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


def test_new_sections_have_the_volume_a_full_test_needs(carts):
    di = Counter(q.content_area for q in carts["gmat_di"].questions.values())
    assert set(di) == {"Data Sufficiency", "Table Analysis", "Graphics Interpretation", "Two-Part Analysis",
                       "Multi-Source Reasoning"}
    lsat = Counter(q.content_area for q in carts["lsat"].questions.values())
    assert lsat["Reading Comprehension"] >= 27
    assert sum(1 for q in carts["lsat"].questions.values() if q.skill.startswith("lsat.lr.")) >= 10
    assert len(carts["act_science"].questions) >= 80
    reading = [q for q in carts["act_english"].questions.values() if q.content_area.startswith("Reading")]
    assert len(reading) >= 36
    assert sum(1 for q in carts["gre_quant"].questions.values() if q.skill == "data_interpretation") >= 30


def test_data_insights_keys_are_recomputable(carts):
    """Two-Part keys solve the stated system; Table Analysis 'greatest' statements are not ties."""
    import re
    for q in carts["gmat_di"].questions.values():
        if q.content_area == "Two-Part Analysis":
            nums = list(map(int, re.findall(r"\d+", q.question.split(" Select")[0])))
            a1, b1, t1, a2, b2, t2 = nums[-6:]
            opts = q.stimulus["options"]["1"]
            x = int(opts[q.answer["blanks"]["1"]])
            y = int(opts[q.answer["blanks"]["2"]])
            assert a1 * x + b1 * y == t1 and a2 * x + b2 * y == t2, q.id
            pairs = [(int(u), int(v)) for u in opts.values() for v in opts.values()
                     if a1 * int(u) + b1 * int(v) == t1 and a2 * int(u) + b2 * int(v) == t2]
            assert pairs == [(x, y)], q.id
        if q.answer_format == "multi_blank_choice":
            g = grade(q, [f"{k}:{v}" for k, v in q.answer["blanks"].items()])
            assert g.correct
            wrong = dict(q.answer["blanks"])
            k0 = next(iter(wrong))
            wrong[k0] = next(o for o in q.stimulus["options"][k0] if o != wrong[k0])
            assert not grade(q, [f"{k}:{v}" for k, v in wrong.items()]).correct   # all-or-nothing
