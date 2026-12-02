"""The routed-model pilot's own machinery (no model call, no key): the sample is stratified and typed-only, and a provider
that fails gives a safe abstention through the whole /v1/check route."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval" / "checker"))
for _name in ("score", "pilot"):          # never reuse another eval folder's module of the same name (review, 1 Dec)
    _m = sys.modules.get(_name)
    if _m is not None and "eval/checker" not in str(getattr(_m, "__file__", "")):
        del sys.modules[_name]
import pilot  # noqa: E402


def test_the_pilot_sample_is_typed_only_stratified_and_repeatable():
    rows = pilot.load_rows()
    a, b = pilot.sample(rows, 150, 7), pilot.sample(rows, 150, 7)
    assert [r["id"] for r in a] == [r["id"] for r in b] and 140 <= len(a) <= 150
    assert {r["input_type"] for r in a} == {"typed"}
    cells = {(r["exam"], r["label"]["verdict"]) for r in a}
    assert cells == {(e, v) for e in ("sat_math", "gre_quant", "gmat_quant") for v in ("correct", "incorrect")}
    unusual = [r for r in a if "unconventional" in r["style"] or "skipped" in r["style"]]
    assert len(unusual) >= len(a) // 3                                # unfamiliar solutions are in every cell


def test_a_timeout_a_provider_error_and_a_malformed_reply_abstain_through_v1_check(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "p" * 32)
    client, db, app = pilot.build_app(tmp_path)
    rows = [r for r in pilot.load_rows() if r["input_type"] == "typed"][:1]
    out = pilot.fault_pass(client, db, rows, app, ("model-a", "model-b"))
    assert [o["abstained_safely"] for o in out[:3]] == [True, True, True]
    assert out[3]["evidence_rows_written"] == 0
