"""Backlog section 9: offline dependency and secret scan (scripts/dependency_secret_scan.py).
Fake keys are assembled at run time so that neither this scanner nor gitleaks ever sees one in the source."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dep_secret_scan", ROOT / "scripts" / "dependency_secret_scan.py")
scan = importlib.util.module_from_spec(spec)
sys.modules["dep_secret_scan"] = scan          # dataclasses look the module up
spec.loader.exec_module(scan)

OPENAI = "sk" + "-" + "Q7f" * 14
AWS = "AK" + "IA" + "Z3Q5W7E9R2T4Y6U8"
RANDOM = "k9" + "Xq2Lm8Vb4Nz7Rt1Yp6Wd3Hs5"


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_key_shaped_strings_are_found_and_masked(tmp_path):
    files = [_write(tmp_path, "src/a.py", f'KEY = "{OPENAI}"\nother = 1\n'),
             _write(tmp_path, "deploy/env", f"aws={AWS}\nPREPZY_AUTH_SECRET={RANDOM}\n"),
             _write(tmp_path, "docs/b.md", "PREPZY_AUTH_SECRET=CHANGE_ME_generate_with_openssl_rand_hex_32\n"),
             _write(tmp_path, "tests/t.py", f'PREPZY_AUTH_SECRET="{RANDOM}"\n'),            # generic rule skips tests
             _write(tmp_path, "src/ok.py", f'x = "{OPENAI}"  # secret-scan: allow\n'),
             _write(tmp_path, "img.bin", "\0\0" + OPENAI)]
    found = scan.scan_secrets(tmp_path, files)
    got = sorted((f.path, f.line, f.kind) for f in found)
    assert got == [("deploy/env", 1, "aws_access_key"), ("deploy/env", 2, "assigned_secret"),
                   ("src/a.py", 1, "openai_key")]
    text = repr(found)
    assert OPENAI not in text and AWS not in text and RANDOM not in text


def test_a_fingerprint_in_the_allow_file_clears_a_false_positive(tmp_path):
    f = _write(tmp_path, "src/a.py", f'KEY = "{OPENAI}"\n')
    [hit] = scan.scan_secrets(tmp_path, [f])
    _write(tmp_path, scan.ALLOW_FILE, f"{hit.fingerprint}  # reviewed: a documented sample\n")
    assert scan.scan_secrets(tmp_path, [f]) == []


def test_pins_are_listed_and_checked_against_a_local_advisory_file(tmp_path, capsys):
    lock = _write(tmp_path, "requirements.lock", "# header\nfastapi==0.115.0 \\\n    --hash=sha256:abc\n"
                  "Pydantic_Core==2.20.1\n    # via pydantic\nrequests>=2\n")
    pins, loose = scan.pinned(lock)
    assert pins == {"fastapi": "0.115.0", "pydantic-core": "2.20.1"} and loose == ["requests>=2"]
    adv = _write(tmp_path, "adv.json", json.dumps([
        {"id": "ADV-1", "package": "pydantic_core", "affected": "<2.21", "fixed": "2.21"},
        {"id": "ADV-2", "package": "fastapi", "affected": "<0.100", "fixed": "0.100"}]))
    assert scan.check_advisories(pins, json.loads(adv.read_text())) == ["pydantic-core==2.20.1: ADV-1 (fixed in 2.21)"]
    assert scan.main(["--root", str(tmp_path), "--deps-only", "--lock", str(lock), "--advisories", str(adv)]) == 1
    out = capsys.readouterr().out
    assert "NOT PINNED: requests>=2" in out and "ADV-1" in out


def test_the_production_lock_is_fully_pinned(capsys):
    assert scan.main(["--deps-only", "--advisories", str(ROOT / "no-such-file.json")]) == 0
    assert "run pip-audit on the server" in capsys.readouterr().out
