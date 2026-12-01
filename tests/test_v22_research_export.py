"""Round 2: the research export is de-identified, versioned and free of student text."""
import csv
import hashlib
import json
import re
from datetime import timedelta

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning
from prepzy_check.research_export import EPISODE_COLUMNS, EVENT_COLUMNS, export
from test_learning_loop import Tick
from test_v22_learning_metrics import _answer, _open, _student


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def _world(L, carts, adults=6):
    from prepzy_check import consent
    for i in range(adults):
        _student(L, f"adult{i}", 1990)
        consent.record_acceptance(L.db, f"adult{i}", "research", True, "settings")   # Session 1: opted in
        _answer(L, f"adult{i}", _open(L, carts, f"adult{i}"), 2)
    _student(L, "young", L.tick.t.year - 15)
    consent.record_acceptance(L.db, "young", "research", True, "settings")    # a minor's yes still never counts
    _answer(L, "young", _open(L, carts, "young"), 2)
    return L.tick.t + timedelta(minutes=1)


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_the_export_is_adults_only_pseudonymous_and_has_no_text(L, carts, tmp_path):
    now = _world(L, carts)
    m = export(L.db, tmp_path / "x", now=now)
    eps, evs = _rows(tmp_path / "x" / "episodes.csv"), _rows(tmp_path / "x" / "events.csv")
    assert m["learners"] == 6 and m["rows"] == {"episodes.csv": len(eps), "events.csv": len(evs)}
    assert list(eps[0]) == list(EPISODE_COLUMNS) and list(evs[0]) == list(EVENT_COLUMNS)
    blob = "".join(p.read_text() for p in (tmp_path / "x").iterdir())
    for secret in ("SECRET-RESPONSE", "adult0", "young", "@example.test"):
        assert secret not in blob                                                # no ids and no text
    csvs = (tmp_path / "x" / "episodes.csv").read_text() + (tmp_path / "x" / "events.csv").read_text()
    assert not re.search(r"\d{4}-\d{2}-\d{2}[ T]\d{2}|\d{2}:\d{2}:\d{2}", csvs)           # no dates or clock times
    assert {r["learner"] for r in eps} == {r["learner"] for r in evs} and len({r["learner"] for r in eps}) == 6
    assert all(r["day"].lstrip("-").isdigit() for r in evs)
    for name, digest in m["sha256"].items():
        assert hashlib.sha256((tmp_path / "x" / name).read_bytes()).hexdigest() == digest
    assert json.loads((tmp_path / "x" / "manifest.json").read_text())["export_version"] == m["export_version"]


def test_two_exports_cannot_be_linked(L, carts, tmp_path):
    now = _world(L, carts)
    a = {r["learner"] for r in _rows(export(L.db, tmp_path / "a", now=now) and tmp_path / "a" / "episodes.csv")}
    b = {r["learner"] for r in _rows(export(L.db, tmp_path / "b", now=now) and tmp_path / "b" / "episodes.csv")}
    assert a and b and not a & b


def test_small_cartridges_are_left_out_and_exports_never_overwrite(L, carts, tmp_path):
    now = _world(L, carts, adults=4)
    m = export(L.db, tmp_path / "s", now=now)
    assert m["cartridges"] == [] and m["rows"]["episodes.csv"] == 0
    with pytest.raises(FileExistsError):
        export(L.db, tmp_path / "s", now=now)
