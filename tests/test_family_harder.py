"""`family_gen --harder` / `--twins` (offline: a fake model, no key, no paid call)."""
import json
from decimal import Decimal

import httpx
import pytest

from prepzy_check import bank_gen, family_gen, family_harder as fh
from prepzy_check.cartridge import load_all
from prepzy_check.family_gen import BudgetExceeded, Client, Spend


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


def _family(cid, suffix):
    doc = json.loads((bank_gen.BANK_DIR / f"{cid}.json").read_text(encoding="utf-8"))
    f = next(x for x in doc["families"] if x["name"].endswith(suffix))
    return {k: v for k, v in f.items() if k != "provenance"}


class Fake:
    """A scripted model: returns the queued payloads in order and records every call."""

    def __init__(self, model, payloads):
        self.model, self.payloads, self.calls = model, list(payloads), 0

    def ask(self, task, system, user, version):
        self.calls += 1
        p = self.payloads.pop(0) if self.payloads else None
        return p, {"model": self.model, "snapshot": self.model}


def _agree(spec):
    return {"traps": [{"misconception": t["misconception"], "matches": True, "reason": "ok"} for t in spec["traps"]],
            "one_defensible_answer": True, "exam_level": True, "band_ok": True, "original": True, "issues": [], "agree": True}


def _target(carts, spec, band):
    t = {"mode": "harder", "cartridge": spec["cartridge"], "skill": spec["skill"], "skill_name": "x", "content_area": "Algebra",
         "band": band, "answer_format": spec["answer_format"], "slot": 100, "avoid": [], "must_include": [], "library": []}
    t["name"] = fh._slug(t)
    return t


def _run(carts, spec, band, verdict=None, **kw):
    t = _target(carts, spec, band)
    drafter = Fake("gpt-6-luna", [{"spec": spec, "new_misconceptions": []}] * 3)
    confirmer = Fake("gpt-5.4-2026-03-05", [verdict or _agree(spec)] * 3)
    log = []
    kw.setdefault("stems", [])
    r = fh.run_harder_target(t, carts, drafter, confirmer, set(), log.append, rounds=1, seeds=40, **kw)
    return r, log, drafter, confirmer


def test_a_deep_spec_is_accepted_with_provenance(carts):
    spec = _family("gmat_quant", "_b2")
    r, log, _, _ = _run(carts, spec, 2)
    assert r["ok"], log
    prov = r["spec"]["provenance"]
    assert prov["drafter"] == "gpt-6-luna" and prov["confirmer"] == "gpt-5.4-2026-03-05" and prov["band"] == 2
    assert prov["confirmation_independent"] is True and prov["key_proved_by"] == "serve_gate.key_is_proved"
    assert r["spec"]["name"].startswith("g_xh")


def test_an_easy_drill_is_rejected_by_code_before_the_confirmer_is_asked(carts):
    spec = _family("gmat_quant", "_b1")
    r, log, _, confirmer = _run(carts, spec, 3)
    assert not r["ok"] and confirmer.calls == 0
    assert any("level" in str(x.get("errors")) or "band" in str(x.get("errors")) or "drill" in str(x.get("errors")) for x in log)


def test_an_unproved_key_is_rejected(carts, monkeypatch):
    spec = _family("gmat_quant", "_b2")
    monkeypatch.setattr(fh.serve_gate, "key_is_proved", lambda q: (False, "no machine proof of the key on record"))
    r, log, _, confirmer = _run(carts, spec, 2)
    assert not r["ok"] and confirmer.calls == 0
    assert any("not proved" in str(x.get("errors")) for x in log)


def test_a_duplicate_stem_is_rejected(carts):
    spec = _family("gmat_quant", "_b2")
    cart = carts["gmat_quant"]
    stems = [q.question for q in cart.questions.values() if q.skill == spec["skill"]]
    r, log, *_ = _run(carts, spec, 2, stems=stems)           # the family's own stems are in the bank already
    assert not r["ok"] and any("near-duplicate" in str(x.get("errors")) for x in log)
    assert fh.stem_overlap("A tank holds 40 liters of oil", "A tank holds 75 liters of oil") == 1.0


def test_the_confirmer_can_veto(carts):
    spec = _family("gmat_quant", "_b2")
    bad = dict(_agree(spec), agree=False, issues=["the second trap is not the named misconception"])
    r, *_ = _run(carts, spec, 2, verdict=bad)
    assert not r["ok"]


def test_the_spend_cap_stops_the_run(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-not-a-key")        # a placeholder, never a key
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200, json={"model": "m", "choices": [{"message": {"content": "{}"}}],
                                         "usage": {"prompt_tokens": 10, "completion_tokens": 10}})
    c = Client("gpt-6-luna", Spend(Decimal("0.000001")), tmp_path, transport=httpx.MockTransport(handler))
    with pytest.raises(BudgetExceeded):
        c.ask("t", "system", "user", "v")
    assert calls == []                                            # refused before any request left


def test_targets_and_models(carts, monkeypatch):
    t = fh.harder_targets(carts, ["gre_quant", "gmat_quant"], 3)
    assert t and all(x["band"] in (2, 3) for x in t) and len({x["name"] for x in t}) == len(t)
    assert not any(x["skill"] in ("data_interpretation", "algebraic_comparison") and x["cartridge"] == "gre_quant" for x in t)
    assert sum(x["band"] == 3 for x in t) / len(t) >= 0.3
    assert "gpt-6-luna" in fh.model_problems("gpt-6-luna")[0]
    monkeypatch.setenv("PREPZY_UNPINNED_MODEL_ALLOW", "gpt-6-luna")
    assert fh.model_problems("gpt-6-luna", "gpt-5.4-2026-03-05") == []
    assert "easy one-step drills" in fh.system_prompt(t[0]).replace("Easy one-step", "easy one-step")


def test_twin_targets_name_the_missing_misconceptions(carts):
    pairs = dict((m, s) for s, m in fh.missing_twin_pairs(carts, "sat_math"))
    tw = fh.twin_targets(carts, ["sat_math"])
    assert {t["must_include"][0] for t in tw} == set(pairs)
    assert all(t["mode"] == "twin" and t["band"] == 2 for t in tw)


def test_cli_dry_run_makes_no_call_and_needs_no_key(monkeypatch, capsys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    rc = family_gen.main(["--harder", "--cartridge", "gmat_quant", "--per-skill", "1", "--dry-run",
                          "--drafter-model", "gpt-6-luna", "--confirmer-model", "gpt-5.4-2026-03-05"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["targets"] >= 6 and out["mode"] == ["harder"]
    rc = family_gen.main(["--harder", "--cartridge", "gmat_quant", "--drafter-model", "x", "--confirmer-model", "x"])
    assert rc == 2
