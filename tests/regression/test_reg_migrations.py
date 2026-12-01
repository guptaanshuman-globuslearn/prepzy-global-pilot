"""Regression: migrations replay idempotently, every older release upgrades to the same schema as a fresh
install, and SQLite and Postgres end with the same schema (scripts/migration_check.py, docs/51).

The SQLite checks always run; the Postgres ones need PREPZY_TEST_POSTGRES_URL (CI job `postgres`).
"""

import copy
import importlib.util
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

PG = os.environ.get("PREPZY_TEST_POSTGRES_URL", "")
needs_pg = pytest.mark.skipif(not PG, reason="set PREPZY_TEST_POSTGRES_URL for the Postgres schema checks")

_spec = importlib.util.spec_from_file_location(
    "migration_check", Path(__file__).resolve().parents[2] / "scripts" / "migration_check.py")
mc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mc)


def test_sqlite_replay_and_upgrade_from_every_release():
    assert mc.replay(None, verbose=False) == []


@needs_pg
def test_postgres_replay_and_upgrade_from_every_release():
    assert mc.replay(PG, verbose=False) == []


@needs_pg
def test_sqlite_and_postgres_schemas_match():
    assert mc.parity(PG, verbose=False) == []


def test_fingerprint_diff_notices_each_kind_of_drift():
    f = mc.Factory(None)
    try:
        s = f.new()
        from prepzy_check import migrate
        migrate.apply(s)
        ref = mc.fingerprint(s)
    finally:
        f.close()
    assert "accounts" in ref and "schema_migrations" not in ref
    assert ref["accounts"]["pk"] == ["id"] and ref["accounts"]["columns"]["email"][0] == "text"
    for mutate, needle in (
        (lambda d: d.pop("goals"), "table goals"),
        (lambda d: d["accounts"]["columns"].pop("email"), "accounts.email"),
        (lambda d: d["accounts"]["columns"].__setitem__("email", ["integer", True]), "accounts.email"),
        (lambda d: d["attempts"].__setitem__("pk", []), "attempts primary key"),
        (lambda d: d["checkouts"]["indexes"].pop("checkouts_payment"), "checkouts indexes"),
    ):
        other = copy.deepcopy(ref)
        mutate(other)
        problems = mc.diff(ref, other)
        assert problems and any(needle in p for p in problems), (needle, problems)


def test_type_families_cover_both_dialects():
    assert {mc.type_family(t) for t in ("INTEGER", "bigint", "BIGSERIAL")} == {"integer"}
    assert {mc.type_family(t) for t in ("REAL", "double precision", "numeric")} == {"real"}
    assert {mc.type_family(t) for t in ("TEXT", "text", "character varying", "")} == {"text"}
