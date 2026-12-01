"""Configuration registry, production start-up refusal, .env.example and the local-stack env generator."""

import importlib.util
import re
import secrets
from pathlib import Path

import pytest

from prepzy_check import config

ROOT = Path(__file__).resolve().parent.parent
GOOD = {
    "PREPZY_ENV": "production",
    "PREPZY_AUTH_SECRET": secrets.token_hex(32),
    "PROFILE_SECRET": secrets.token_hex(32),
    "DATABASE_URL": "postgresql://u:p@db.example.internal:5432/prepzy?sslmode=require",
    "PREPZY_PUBLIC_URL": "https://app.prepzy.ai",
    "PREPZY_SMTP_HOST": "email-smtp.ap-south-1.amazonaws.com",
    "PREPZY_MAIL_FROM": "Prepzy <no-reply@prepzy.ai>",
    "PREPZY_TRUSTED_PROXIES": "10.0.0.0/8",
}
NAME = re.compile(r"""(?:environ\.get|getenv|environ\[|env\.get|env\[|_env)\(?\s*["']([A-Z][A-Z0-9_]{3,})["']""")
# Read by libraries/platform or only inside tests, not application settings.
EXTERNAL = {"HOME", "PATH", "PORT", "TMPDIR", "PYTHONPATH", "PLAYWRIGHT_BROWSERS_PATH"}


def test_every_env_var_the_code_reads_is_registered():
    known = {v.name for v in config.VARS}
    found = {}
    for base in ("src", "whitelabel", "doubt_solver_app", "engine"):
        for f in (ROOT / base).rglob("*.py"):
            for m in NAME.finditer(f.read_text(encoding="utf-8", errors="ignore")):
                found.setdefault(m.group(1), f.relative_to(ROOT))
    missing = {k: str(v) for k, v in found.items() if k not in known and k not in EXTERNAL}
    assert not missing, f"env vars read in code but absent from config.VARS / .env.example: {missing}"


def test_env_example_is_generated_from_the_registry():
    assert (ROOT / ".env.example").read_text() == config.render_env_example()
    text = (ROOT / ".env.example").read_text()
    for v in config.VARS:
        assert re.search(rf"^#?\s*{v.name}=", text, re.M), v.name


def test_env_example_holds_no_real_looking_secret():
    for line in (ROOT / ".env.example").read_text().splitlines():
        m = re.match(r"^([A-Z_]+)=(.*)$", line)
        if m and any(w in m.group(1) for w in ("SECRET", "TOKEN", "KEY", "PASSWORD")):
            assert m.group(2) == "" or config.weak_secret(m.group(2)), \
                f"{m.group(1)} in the template must be blank or an obvious placeholder the start-up check rejects"


def test_good_production_config_passes():
    errors, _ = config.check(GOOD)
    assert errors == []
    config.enforce_production(GOOD)


def test_non_production_is_never_blocked():
    config.enforce_production({})
    config.enforce_production({"PREPZY_ENV": "development"})


@pytest.mark.parametrize("key", ["PREPZY_AUTH_SECRET", "PROFILE_SECRET", "DATABASE_URL", "PREPZY_PUBLIC_URL",
                                 "PREPZY_SMTP_HOST", "PREPZY_MAIL_FROM", "PREPZY_TRUSTED_PROXIES"])
def test_missing_required_setting_refuses_to_start(key):
    env = {k: v for k, v in GOOD.items() if k != key}
    with pytest.raises(config.ConfigError) as e:
        config.enforce_production(env)
    assert key in str(e.value)


@pytest.mark.parametrize("secret", ["", "short", "change-me-change-me-change-me-change-me", "password" * 6,
                                    "dev-only-secret-dev-only-secret-dev-only", "a" * 40])
def test_weak_secrets_are_refused(secret):
    for key in ("PREPZY_AUTH_SECRET", "PROFILE_SECRET"):
        env = dict(GOOD, **{key: secret})
        errors, _ = config.check(env)
        assert any(key in e for e in errors), (key, secret)


def test_same_secret_for_both_is_refused():
    s = secrets.token_hex(32)
    errors, _ = config.check(dict(GOOD, PREPZY_AUTH_SECRET=s, PROFILE_SECRET=s))
    assert errors


def test_a_real_random_secret_is_not_rejected_for_digit_runs():
    s = "0000" + secrets.token_hex(30) + "1234"
    errors, _ = config.check(dict(GOOD, PREPZY_AUTH_SECRET=s))
    assert errors == []


def test_production_refuses_sqlite_http_and_no_tls():
    for key, bad in [("DATABASE_URL", "sqlite:///x.db"),
                     ("DATABASE_URL", "postgresql://u:p@h/db"),
                     ("DATABASE_URL", "postgresql://u:p@h/db?sslmode=disable"),
                     ("PREPZY_PUBLIC_URL", "http://app.prepzy.ai"),
                     ("PREPZY_PUBLIC_URL", "https://localhost")]:
        errors, _ = config.check(dict(GOOD, **{key: bad}))
        assert errors, (key, bad)


def test_local_stack_relaxes_only_transport_checks():
    local = dict(GOOD, PREPZY_LOCAL_STACK="1", PREPZY_PUBLIC_URL="http://localhost:8000",
                 DATABASE_URL="postgresql://u:p@db:5432/prepzy", PREPZY_SMTP_TLS="none",
                 PREPZY_SMTP_HOST="mail", PREPZY_MAIL_FROM="Prepzy <no-reply@prepzy.local>")
    assert config.check(local)[0] == []
    weak = dict(local, PREPZY_AUTH_SECRET="short")
    assert config.check(weak)[0], "local stack must still refuse weak secrets"


def test_app_from_env_refuses_to_start_in_production_with_defaults(monkeypatch):
    from prepzy_check import api                      # import first: it builds the module-level app
    for k in list(GOOD):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PREPZY_ENV", "production")
    with pytest.raises(config.ConfigError):
        api._app_from_env()


def test_local_env_generator_output_passes_the_production_check(tmp_path):
    spec = importlib.util.spec_from_file_location("make_local_env", ROOT / "scripts" / "make_local_env.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    text = mod.build((ROOT / ".env.example").read_text())
    env = dict(re.findall(r"^([A-Z][A-Z0-9_]+)=(.*)$", text, re.M))
    assert env["PREPZY_ENV"] == "production" and env["PREPZY_LOCAL_STACK"] == "1"
    errors, _ = config.check(env)
    assert errors == []
    assert env["POSTGRES_PASSWORD"] in env["DATABASE_URL"]
    again = dict(re.findall(r"^([A-Z][A-Z0-9_]+)=(.*)$", mod.build((ROOT / ".env.example").read_text()), re.M))
    assert again["PREPZY_AUTH_SECRET"] != env["PREPZY_AUTH_SECRET"]
