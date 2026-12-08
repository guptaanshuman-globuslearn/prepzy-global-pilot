"""bank_import and the db read-through source: round trip, serve gate, retirement, idempotence, start-up check."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from bank_fixture import make_bank
from prepzy_check import bank_db, bank_export, bank_source, serve_gate
from prepzy_check.cartridge import CartridgeError, load_cartridge

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "src"
    folder = make_bank(root)
    pkg = tmp_path / "pkg"
    manifest = bank_export.export_all(root, pkg, generated_at="2026-11-20")
    url = f"sqlite:///{tmp_path / 'bank.db'}"
    db = bank_db.BankDB(url)
    bank_db.import_package(db, pkg)
    db.close()
    monkeypatch.setenv("PREPZY_BANK_DB_URL", url)
    monkeypatch.setenv("PREPZY_BANK_EXPECTED_HASH", manifest["bank_hash"])
    bank_source.reset_check()
    return {"folder": folder, "pkg": pkg, "url": url, "manifest": manifest, "monkeypatch": monkeypatch, "root": root}


def _db_load(env, **kw):
    env["monkeypatch"].setenv("PREPZY_BANK_SOURCE", "db")
    try:
        return load_cartridge(env["folder"], **kw)
    finally:
        env["monkeypatch"].delenv("PREPZY_BANK_SOURCE")


def test_default_source_is_files(env):
    assert bank_source.source() == "files"
    assert len(load_cartridge(env["folder"]).questions) == 23


def test_round_trip_files_to_sqlite_to_cartridge_is_equal(env):
    from_files = load_cartridge(env["folder"])
    from_db = _db_load(env)
    assert from_db.questions == from_files.questions              # Question dataclasses, field for field
    assert list(from_db.questions) == list(from_files.questions)  # and in the same order
    assert (from_db.id, from_db.name, from_db.exam, from_db.version, from_db.content_areas, from_db.skills,
            from_db.answer_formats) == (from_files.id, from_files.name, from_files.exam, from_files.version,
                                        from_files.content_areas, from_files.skills, from_files.answer_formats)
    assert len(from_db.questions) == env["manifest"]["cartridges"]["sat_math"]["served"] == 23
    unserved = _db_load(env, include_unserved=True)
    assert unserved.questions == load_cartridge(env["folder"], include_unserved=True).questions


def test_flags_behave_like_files(env):
    for kw in ({"include_generated": False}, {"apply_level": False}, {"include_generated": False, "include_unserved": True}):
        assert _db_load(env, **kw).questions == load_cartridge(env["folder"], **kw).questions, kw


def test_serve_gate_still_applies_in_db_mode(env):
    ids = set(_db_load(env).questions)
    assert "u-2" not in ids                      # no proof, no person: human_review_required
    assert "u-1" in ids                          # approved by a person in bank_decision
    assert not {f"t-{k}" for k in (1, 2, 3)} & ids  # thin skill is not offered
    # the stored status cannot smuggle an item through: flip u-2 to `served` in the database, the gate still withholds it
    db = bank_db.BankDB(env["url"])
    db.execute("UPDATE bank_item SET serve_status = 'served', serve_reason = NULL WHERE id = 'u-2'")
    db.commit(); db.close()
    assert "u-2" not in _db_load(env).questions


def test_approvals_come_from_bank_decision(env):
    db = bank_db.BankDB(env["url"])
    db.execute("DELETE FROM bank_decision")
    db.commit(); db.close()
    assert "u-1" not in _db_load(env).questions   # without the decision on record it is withheld
    assert serve_gate.approvals_from_decisions([{"id": "x", "decision": "approved", "reviewer": "auto-review bot"}]) == set()


def test_retired_and_unapproved_rows_stay_withheld(env):
    db = bank_db.BankDB(env["url"])
    db.execute("UPDATE bank_item SET serve_status = 'served', serve_reason = NULL WHERE id IN ('r-1', 'd-1')")  # tampered status
    db.commit(); db.close()
    for kw in ({}, {"include_unserved": True}):
        ids = set(_db_load(env, **kw).questions)
        assert "r-1" not in ids and "d-1" not in ids, kw
    assert "r-1" in _db_load(env, apply_level=False).questions     # as files mode: level retirement is switchable
    rows = bank_db.BankDB(env["url"]).execute("SELECT retired, retired_reason FROM bank_item WHERE id = 'r-1'")
    assert rows == [(1, "level")]


def test_import_is_idempotent_and_dry_run_writes_nothing(env, tmp_path):
    db = bank_db.BankDB(env["url"])
    first = db.execute("SELECT updated_at, content_hash FROM bank_item ORDER BY uid")
    rep = bank_db.import_package(db, env["pkg"])
    assert all(c["items"]["insert"] == c["items"]["update"] == 0 for c in rep["cartridges"].values())
    assert rep["cartridges"]["sat_math"]["items"]["unchanged"] == 29
    assert db.execute("SELECT updated_at, content_hash FROM bank_item ORDER BY uid") == first
    n = db.execute("SELECT count(*) FROM bank_item")[0][0]
    # change one item in the source, export, dry run, then real import
    folder = env["folder"]
    p = folder / "generated" / "g.jsonl"
    p.write_text(p.read_text(encoding="utf-8").replace("What is the value", "What is the value") + json.dumps(
        {**json.loads(p.read_text(encoding="utf-8").splitlines()[1]), "id": "u-3"}) + "\n", encoding="utf-8")
    bank_export.export_all(env["root"], tmp_path / "pkg2", generated_at="2026-11-21")
    dry = bank_db.import_package(db, tmp_path / "pkg2", dry_run=True)
    assert dry["cartridges"]["sat_math"]["items"]["insert"] == 1 and dry["hash_recorded"] is False
    assert db.execute("SELECT count(*) FROM bank_item")[0][0] == n
    real = bank_db.import_package(db, tmp_path / "pkg2")
    assert real["cartridges"]["sat_math"]["items"]["insert"] == 1 and real["hash_recorded"]
    assert db.execute("SELECT count(*) FROM bank_item")[0][0] == n + 1
    assert db.meta("bank_hash") == json.loads((tmp_path / "pkg2/manifest.json").read_text(encoding="utf-8"))["bank_hash"]
    db.close()


def test_stale_rows_need_prune_and_block_the_hash(env, tmp_path):
    p = env["folder"] / "generated" / "g.jsonl"
    p.write_text("\n".join(p.read_text(encoding="utf-8").splitlines()[:2]) + "\n", encoding="utf-8")   # drop d-1 and r-1 from the files
    bank_export.export_all(env["root"], tmp_path / "pkg2", generated_at="2026-11-21")
    db = bank_db.BankDB(env["url"])
    old = db.meta("bank_hash")
    rep = bank_db.import_package(db, tmp_path / "pkg2")
    assert rep["stale"] == 2 and not rep["hash_recorded"] and db.meta("bank_hash") == old
    rep = bank_db.import_package(db, tmp_path / "pkg2", prune=True)
    assert rep["hash_recorded"] and db.execute("SELECT count(*) FROM bank_item")[0][0] == 27
    db.close()


def test_startup_check_refuses_a_different_bank_unless_allowed(env):
    mp = env["monkeypatch"]
    assert bank_source.startup_check() == env["manifest"]["bank_hash"]
    mp.setenv("PREPZY_BANK_EXPECTED_HASH", "0" * 64)
    bank_source.reset_check()
    with pytest.raises(bank_source.BankSourceError, match="differs"):
        _db_load(env)
    mp.setenv("PREPZY_BANK_ALLOW_MISMATCH", "1")
    bank_source.reset_check()
    assert len(_db_load(env).questions) == 23


def test_db_mode_without_database_or_cartridge_fails_closed(env):
    mp = env["monkeypatch"]
    mp.delenv("PREPZY_BANK_DB_URL")
    with pytest.raises(bank_source.BankSourceError, match="PREPZY_BANK_DB_URL"):
        _db_load(env)
    mp.setenv("PREPZY_BANK_DB_URL", env["url"])
    with pytest.raises(CartridgeError, match="not in the bank database"):
        mp.setenv("PREPZY_BANK_SOURCE", "db")
        load_cartridge(env["folder"].parent / "nope")


def test_cli_import_dry_run_and_real(env, tmp_path):
    url = f"sqlite:///{tmp_path / 'cli.db'}"
    run = lambda *a: subprocess.run([sys.executable, str(ROOT / "scripts" / "bank_import.py"), "--db", url, "--from",
                                     str(env["pkg"]), *a], capture_output=True, text=True)
    r = run("--dry-run")
    assert r.returncode == 0 or "no such table" in r.stderr
    r = run()
    assert r.returncode == 0 and "insert=29" in r.stdout and "recorded" in r.stdout, r.stderr
    assert "insert=0 update=0 unchanged=29" in run().stdout


def test_config_registers_the_bank_vars():
    from prepzy_check import config
    names = {v.name for v in config.VARS}
    assert {"PREPZY_BANK_SOURCE", "PREPZY_BANK_DB_URL"} <= names
    errors, _ = config.check({"PREPZY_BANK_SOURCE": "db"})
    assert any("PREPZY_BANK_DB_URL" in e for e in errors)
    assert any("PREPZY_BANK_SOURCE" in e for e in config.check({"PREPZY_BANK_SOURCE": "x"})[0])
