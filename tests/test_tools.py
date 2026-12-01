"""Command-line safety contracts for CI gates."""

from prepzy_check import tools


def test_benchmark_command_fails_ci_when_any_gate_fails(monkeypatch):
    monkeypatch.setattr(tools, "load_all", lambda _root, include_generated=True, include_unserved=False: {"fake": object()})
    monkeypatch.setattr(tools.benchmark, "synthetic", lambda *_args: [])
    monkeypatch.setattr(tools.benchmark, "run", lambda *_args: {})
    monkeypatch.setattr(tools.benchmark, "report", lambda _tallies: ("FAIL row", {"fake|area|bank": {"gate": False}}))
    assert tools.main(["benchmark", "--cartridges", "unused"]) == 1


def test_benchmark_command_succeeds_only_when_all_gates_pass(monkeypatch):
    monkeypatch.setattr(tools, "load_all", lambda _root, include_generated=True, include_unserved=False: {"fake": object()})
    monkeypatch.setattr(tools.benchmark, "synthetic", lambda *_args: [])
    monkeypatch.setattr(tools.benchmark, "run", lambda *_args: {})
    monkeypatch.setattr(tools.benchmark, "report", lambda _tallies: ("PASS row", {"fake|area|bank": {"gate": True}}))
    assert tools.main(["benchmark", "--cartridges", "unused"]) == 0
