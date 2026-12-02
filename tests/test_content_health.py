"""Backlog section 9: weekly content health report (src/prepzy_check/content_health.py, scripts/content_health.py)."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

from prepzy_check import content_health as ch
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
AT = "2026-12-05 10:00:00"


def _student(db, sid, birth_year):
    with db.tx() as c:
        c.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES (?,?,?,?)",
                  (sid, f"{sid}@example.test", "x", birth_year))


def _attempt(db, sid, item, correct, seconds, cart="sat_math", at=AT):
    with db.tx() as c:
        c.execute("INSERT INTO attempts(student, cartridge, item_id, correct, seconds, at) VALUES (?,?,?,?,?,?)",
                  (sid, cart, item, correct, seconds, at))


def _verdict_report(db, sid, item, n):
    with db.tx() as c:
        c.execute("INSERT INTO check_verdict_reports(id, student, check_id, cartridge, question_id, verdict, working, "
                  "note, created) VALUES (?,?,?,?,?,?,?,?,?)",
                  (f"r{sid}{n}", sid, f"c{sid}{n}", "sat_math", item, "incorrect", "x = 5", "secret note", AT))


def _db():
    db = Store(":memory:")
    for i in range(6):
        _student(db, f"adult{i}", 1990)
    for i in range(6):
        _student(db, f"minor{i}", 2012)
    _student(db, "unknown", None)
    return db


def test_odd_rate_long_time_and_many_reports_are_flagged_for_adults_only():
    db = _db()
    for i in range(6):
        _attempt(db, f"adult{i}", "sat-hard", 0, 400)          # all wrong and slow
        _attempt(db, f"adult{i}", "sat-fine", i % 2, 60)       # 50%: not odd
        _verdict_report(db, f"adult{i}", "sat-fine", i)
        _attempt(db, f"minor{i}", "sat-fine", 1, 60)           # minors never count
    _attempt(db, "unknown", "sat-hard", 1, 10)
    _attempt(db, "adult0", "sat-old", 0, 10, at="2026-11-01 00:00:00")   # outside the window
    rep = ch.build(db, now=NOW)
    rows = {r["item_id"]: r for r in rep["flagged"]}
    assert set(rows) == {"sat-hard", "sat-fine"}
    assert rows["sat-hard"]["flags"] == ["odd_correct_rate", "long_time"]
    assert rows["sat-hard"]["students"] == 6 and rows["sat-hard"]["attempts"] == 6
    assert rows["sat-fine"]["flags"] == ["many_reports"] and rows["sat-fine"]["reporters"] == 6
    assert rows["sat-fine"]["students"] == 6 and rows["sat-fine"]["correct_rate"] == 0.5
    assert rep["adults_only"] is True


def test_small_groups_are_hidden_and_only_counted():
    db = _db()
    for i in range(4):                                          # 4 < MIN_CELL
        _attempt(db, f"adult{i}", "sat-small", 0, 999)
        _verdict_report(db, f"adult{i}", "sat-small", i)
    for i in range(6):
        _attempt(db, f"minor{i}", "sat-minors", 0, 999)
    rep = ch.build(db, now=NOW)
    assert rep["flagged"] == [] and rep["items_hidden_small_group"] == 1 and rep["items_shown"] == 0
    assert "sat-small" not in json.dumps(rep) and "sat-minors" not in json.dumps(rep)


def test_nothing_personal_ever_reaches_the_report():
    db = _db()
    for i in range(6):
        _attempt(db, f"adult{i}", "sat-hard", 0, 400)
        _verdict_report(db, f"adult{i}", "sat-hard", i)
    rep = ch.build(db, now=NOW)
    blob = json.dumps(rep) + ch.text(rep)
    for leak in ("adult0", "example.test", "secret note", "x = 5"):
        assert leak not in blob
    assert "| sat_math | sat-hard |" in ch.text(rep)


def test_the_script_runs_on_a_database_url(tmp_path, monkeypatch):
    path = tmp_path / "h.db"
    Store(str(path))                                           # migrated empty database
    spec = importlib.util.spec_from_file_location("content_health_script", ROOT / "scripts" / "content_health.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = tmp_path / "r.json"
    assert mod.main(["--url", f"sqlite:///{path}", "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["flagged"] == []
    assert mod.main(["--url", "mysql://nope"]) == 2
