"""Static checks of the container artifacts (no Docker daemon needed; the build itself is verified in CI/by the team)."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCKERFILE = (ROOT / "Dockerfile").read_text()


def test_dockerfile_is_non_root_pinned_and_healthchecked():
    assert re.search(r"^FROM python:3\.12-slim AS runtime", DOCKERFILE, re.M)
    assert "--require-hashes" in DOCKERFILE
    assert re.search(r"^USER 10001", DOCKERFILE, re.M)
    assert "HEALTHCHECK" in DOCKERFILE and "/healthz" in DOCKERFILE
    assert "--no-proxy-headers" in DOCKERFILE and "--workers\", \"1\"" in DOCKERFILE
    assert not re.search(r"COPY\s+(\.|tests|\.env)", DOCKERFILE), "never copy the whole tree, tests or .env"


def test_lock_is_hash_pinned_and_covers_the_runtime_inputs():
    lock = (ROOT / "requirements.lock").read_text()
    pins = re.findall(r"^([A-Za-z0-9_.\-]+)==", lock, re.M)
    assert pins and lock.count("--hash=sha256:") >= len(pins)
    names = {p.lower().replace("_", "-") for p in pins}
    for needed in ("fastapi", "uvicorn", "psycopg"):
        assert needed in names


def test_dockerignore_keeps_secrets_and_data_out():
    ign = (ROOT / ".dockerignore").read_text().split()
    for item in (".env", ".git", "tests", "*.db"):
        assert item in ign


def test_compose_runs_production_mode_against_postgres_and_a_mail_catcher():
    d = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    assert set(d["services"]) >= {"app", "db", "mail", "migrate"}
    assert d["services"]["db"]["image"].startswith("postgres:16")
    assert "healthcheck" in d["services"]["db"]
    assert d["services"]["app"]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    text = (ROOT / "docker-compose.yml").read_text()
    assert "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?" in text, "no default database password"
    for svc in d["services"].values():
        for p in svc.get("ports", []):
            assert str(p).startswith("127.0.0.1:"), "local stack must bind to loopback only"
