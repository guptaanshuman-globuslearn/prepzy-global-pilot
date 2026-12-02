"""Backlog section 9: weekly backup restore check (scripts/restore_check.py), drilled on SQLite."""

from __future__ import annotations

import importlib.util
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("restore_check", ROOT / "scripts" / "restore_check.py")
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)


def _dump(tmp_path, name, *, accounts=1) -> Path:
    live = tmp_path / f"live-{name}.db"
    db = Store(str(live))
    with db.tx() as c:
        for i in range(accounts):
            c.execute("INSERT INTO accounts(id, email, pw_hash, birth_year, created) VALUES (?,?,?,?,?)",
                      (f"s{i}", f"s{i}@example.test", "x", 1990, "2026-12-07 09:00:00"))
    con = sqlite3.connect(live)
    out = tmp_path / "backups" / f"{name}.sql"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(con.iterdump()), encoding="utf-8")
    con.close()
    return out


def test_the_latest_dump_restores_and_passes_the_smoke_tests(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    old = _dump(tmp_path, "prepzy-2026-12-06", accounts=0)
    new = _dump(tmp_path, "prepzy-2026-12-07", accounts=2)
    os.utime(old, (time.time() - 3600, time.time() - 3600))
    assert rc.latest_dump(new.parent) == new
    url = f"sqlite:///{tmp_path / 'restore_scratch.db'}"
    assert rc.main(["--dump-dir", str(new.parent), "--scratch-url", url]) == 0
    out = capsys.readouterr().out
    assert "PASS  schema current" in out and "PASS  accounts present: 2" in out and "example.test" not in out
    # running it again overwrites the scratch cleanly
    assert rc.main(["--dump", str(new), "--scratch-url", url]) == 0
    now = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    fresh = dict((n, ok) for n, ok, _ in rc.smoke(url, max_age_hours=6, now=now))
    stale = dict((n, ok) for n, ok, _ in rc.smoke(url, max_age_hours=1, now=now))
    assert fresh["fresh"] is True and stale["fresh"] is False


def test_an_empty_restore_fails_and_a_broken_dump_is_a_restore_failure(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    empty = _dump(tmp_path, "empty", accounts=0)
    url = f"sqlite:///{tmp_path / 'restore_scratch.db'}"
    assert rc.main(["--dump", str(empty), "--scratch-url", url]) == 1
    broken = tmp_path / "backups" / "broken.sql"
    broken.write_text("CREATE TABLE (", encoding="utf-8")
    assert rc.main(["--dump", str(broken), "--scratch-url", url]) == 2
    (tmp_path / "nothing").mkdir()
    assert rc.main(["--dump-dir", str(tmp_path / "nothing"), "--scratch-url", url]) == 2


@pytest.mark.parametrize("url,env", [
    ("postgresql://u@h/prepzy", None),                              # name has no scratch word
    ("postgresql://u@h/prepzy_restore", "postgresql://u@h/prepzy_restore"),   # is DATABASE_URL
    ("mysql://u@h/restore_scratch", None),
])
def test_the_scratch_database_is_guarded(url, env, tmp_path, monkeypatch):
    if env:
        monkeypatch.setenv("DATABASE_URL", env)
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(rc.RestoreError):
        rc.check_scratch(url)
    assert rc.main(["--dump", str(_dump(tmp_path, "x")), "--scratch-url", url]) == 2
