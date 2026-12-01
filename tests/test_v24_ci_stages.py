"""CI workflows and test stages (docs/51 section 2a): the YAML parses and refers only to things that exist.

Nothing here runs GitHub; it checks what can be checked offline: syntax, scripts, markers, local workflow
calls, pinned standard actions, no secrets in the test workflow, memory-safe pytest settings.
"""
import json
import re
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
CI = ROOT / ".github" / "workflows" / "ci.yml"
ALLOWED_ACTIONS = {
    "actions/checkout", "actions/setup-python", "actions/setup-java", "subosito/flutter-action", "actions/upload-artifact", "actions/download-artifact",
    "docker/setup-buildx-action", "docker/build-push-action", "docker/login-action", "docker/metadata-action",
    "aws-actions/configure-aws-credentials", "anchore/sbom-action", "sigstore/cosign-installer",
}
PIN = re.compile(r"^[\w.-]+/[\w.-]+@(v\d+(\.\d+)*|[0-9a-f]{40})$")


def load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def steps(doc):
    for job_name, job in doc["jobs"].items():
        for st in job.get("steps", []):
            yield job_name, st


def registered_markers():
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return {m.split(":")[0].strip() for m in cfg["tool"]["pytest"]["ini_options"]["markers"]}


def code_only(text):
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


def marker_expressions(text):
    """The argument of every `-m <expr>` in a shell text."""
    out = []
    for line in text.splitlines():
        if "pytest" not in line:
            continue
        for m in re.finditer(r"""(?:^|\s)-m\s+("[^"]*"|'[^']*'|[\w$]+)""", line.split("pytest", 1)[1]):
            out.append(m.group(1).strip("\"'"))
    return out


def test_every_workflow_parses_and_has_triggers_and_jobs():
    assert CI in WORKFLOWS
    for path in WORKFLOWS:
        doc = load(path)
        assert isinstance(doc, dict), path
        assert True in doc or "on" in doc, f"{path.name}: no trigger"     # YAML 1.1 reads `on` as True
        assert doc["jobs"], path.name


def test_ci_runs_the_stages_the_docs_promise():
    doc = load(CI)
    on = doc.get("on", doc.get(True))
    assert {"push", "pull_request", "workflow_call", "workflow_dispatch"} <= set(on)
    assert {"plan", "lint", "fast", "standard", "nightly-stage", "coverage", "postgres", "e2e", "audit", "docker"} \
        <= set(doc["jobs"])
    # nightly.yml owns the schedule and calls ci.yml, which then runs the slow tier and the release gate
    nightly = load(ROOT / ".github" / "workflows" / "nightly.yml")
    assert "schedule" in nightly.get("on", nightly.get(True))
    assert any(j.get("uses") == "./.github/workflows/ci.yml" for j in nightly["jobs"].values())
    plan = doc["jobs"]["plan"]["steps"][0]["run"]
    assert "schedule" in plan and "full=true" in plan and "gate=true" in plan


def test_fast_stage_has_no_conditions_and_slow_stages_wait_for_it():
    jobs = load(CI)["jobs"]
    assert "if" not in jobs["fast"] and "needs" not in jobs["fast"]
    assert "fast" in jobs["standard"]["needs"] and "fast" in jobs["nightly-stage"]["needs"]
    assert "full" in jobs["nightly-stage"]["if"]


def test_secret_scan_reads_the_full_history():
    lint = load(CI)["jobs"]["lint"]
    checkout = next(s for s in lint["steps"] if str(s.get("uses", "")).startswith("actions/checkout"))
    assert checkout["with"]["fetch-depth"] == 0
    runs = "\n".join(s.get("run", "") for s in lint["steps"])
    assert "gitleaks" in runs and "pip_audit" in runs and "ruff check" in runs


def test_actions_are_standard_and_pinned_and_ci_needs_no_secret():
    for path in WORKFLOWS:
        for _, st in steps(load(path)):
            use = st.get("uses")
            if use and not use.startswith("./"):
                assert PIN.match(use), f"{path.name}: {use} is not pinned to a version or a commit"
                assert use.split("@")[0] in ALLOWED_ACTIONS, f"{path.name}: {use} is not on the allow-list"
    assert "secrets." not in CI.read_text(encoding="utf-8").replace("secrets: inherit", "")


def test_local_workflow_calls_and_scripts_exist():
    for path in WORKFLOWS:
        text = path.read_text(encoding="utf-8")
        doc = load(path)
        for job in doc["jobs"].values():
            if str(job.get("uses", "")).startswith("./"):
                assert (ROOT / job["uses"]).is_file(), f"{path.name}: {job['uses']}"
        for ref in set(re.findall(r"\bscripts/[\w./-]+\.(?:py|sh)\b", text)):
            assert (ROOT / ref).is_file(), f"{path.name} refers to missing {ref}"
        for ref in set(re.findall(r"(?:-f|--requirement|< ) ?((?:docker-compose[\w.-]*\.yml|requirements\.lock|Dockerfile))", text)):
            assert (ROOT / ref).is_file(), f"{path.name} refers to missing {ref}"
        for mod in set(re.findall(r"python -m (prepzy_check\.\w+)", text)):
            assert (ROOT / "src" / (mod.replace(".", "/") + ".py")).is_file(), f"{path.name}: {mod}"
        assert ".github/coverage-floor.txt" not in text or (ROOT / ".github" / "coverage-floor.txt").is_file()


def test_every_marker_expression_in_workflows_and_scripts_is_registered():
    known = registered_markers()
    texts = [code_only(p.read_text(encoding="utf-8")) for p in WORKFLOWS] + [code_only((ROOT / "scripts" / "regression.sh").read_text())]
    seen = set()
    for text in texts:
        for expr in marker_expressions(text):
            if expr.startswith("$"):
                continue
            for word in re.findall(r"[A-Za-z_]\w*", expr):
                if word in {"and", "or", "not"}:
                    continue
                seen.add(word)
                assert word in known, f"marker {word!r} in `-m {expr}` is not registered in pyproject.toml"
    assert {"fast", "standard", "nightly", "e2e"} <= seen


def test_pytest_is_memory_safe_in_ci_and_regression():
    for text in [code_only(CI.read_text(encoding="utf-8")), code_only((ROOT / "scripts" / "regression.sh").read_text())]:
        for m in re.finditer(r"(?:pytest[^\n]*?\s-n\s+(\S+))|(?:XDIST=\(-n\s+(\S+))", text):
            n = m.group(1) or m.group(2)
            assert n in {"2", '"${REGRESSION_WORKERS:-2}"'}, f"xdist worker count {n} is not the memory-safe 2"
    doc = load(CI)
    for _, st in steps(doc):
        run = st.get("run", "")
        if "-m e2e" in run:
            assert " -n " not in run, "the browser tests must not run under xdist"


def test_stages_cover_every_test_file_and_nothing_else():
    import importlib.util
    spec = importlib.util.spec_from_file_location("test_stages", ROOT / "scripts" / "test_stages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.problems() == []
    data = json.loads((ROOT / "tests" / "stages.json").read_text(encoding="utf-8"))
    assert data["nightly"], "the slow groups must be listed"
    # the known slow groups of the 1,800 s full run are nightly
    for f in ("tests/test_robustness.py", "tests/test_v23_exam_bank.py", "tests/test_v22_generation_gates.py"):
        assert mod.stage_of(f, data) == "nightly", f
    # e2e files carry no stage
    assert not any("e2e" in f for s in ("standard", "nightly") for f in data[s])


def test_regression_script_has_the_stage_tiers():
    text = (ROOT / "scripts" / "regression.sh").read_text(encoding="utf-8")
    for tier in ("fast", "standard", "core", "full", "release", "smoke"):
        assert f"tier_{tier}()" in text, tier
    assert 'stage_suite fast "fast"' in text and 'stage_suite standard "fast or standard"' in text
