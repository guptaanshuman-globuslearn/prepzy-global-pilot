"""scripts/pilot_enable.py (owner, 30 Nov and 2 Dec 2026): one audited step switches the pilot on, including unlimited
free working checks a day, and keeps any other limit override staff already set."""
import importlib.util
from pathlib import Path

from prepzy_check import db as dbmod
from prepzy_check.limits import UNLIMITED, UsageLimits

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("pilot_enable", ROOT / "scripts" / "pilot_enable.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_apply_sets_unlimited_free_checks_and_keeps_other_overrides(monkeypatch):
    store = dbmod.Store(":memory:")
    monkeypatch.setattr(dbmod, "Store", lambda *a, **k: store)
    UsageLimits(store).update({"free": {"practice": 40}}, "staff-1")
    mod = _script()
    assert mod.main([]) == 0                                     # dry run changes nothing
    assert (UsageLimits(store).overrides(force=True).get("free") or {}).get("check") is None
    assert mod.main(["--apply"]) == 0
    free = UsageLimits(store).overrides(force=True)["free"]
    assert free["check"] == UNLIMITED and free["practice"] == 40
    assert store.one("SELECT COUNT(*) n FROM cms_audit WHERE action='pilot_enable'")["n"] == 1
    assert mod.main(["--apply"]) == 0                            # idempotent
    assert UsageLimits(store).overrides(force=True)["free"]["check"] == UNLIMITED
