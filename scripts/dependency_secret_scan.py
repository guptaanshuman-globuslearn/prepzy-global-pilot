"""Weekly dependency and secret scan (backlog section 9). Offline: no network, no download.

    PYTHONPATH=src python scripts/dependency_secret_scan.py                  # both parts; exit 1 on any finding
    python scripts/dependency_secret_scan.py --secrets-only | --deps-only
    python scripts/dependency_secret_scan.py --advisories security/advisories.json

Secrets: every git-tracked text file (under 2 MB) is searched for key-shaped strings: provider keys (OpenAI, AWS,
GitHub, Slack, Google, Stripe/Razorpay live keys), private-key blocks, and `SECRET/TOKEN/PASSWORD/KEY = <long random
value>` assignments outside tests. Matches are printed MASKED (first 4 characters and a fingerprint), never in full.
A false positive is cleared either with `secret-scan: allow` on that line, or by adding the printed fingerprint to
`.secret-scan-allow` (one sha256 fingerprint per line, never the value). CI also runs gitleaks over the full history.

Dependencies: the pinned versions in requirements.lock (production) are listed; a line that is not `name==version`
is reported. When an advisory file exists (default `security/advisories.json`, a JSON list of
{"id", "package", "affected": "<2.0,>=1.0" (a PEP 440 specifier), "fixed": "2.0", "note"}), every pinned package
inside an advisory's range is a finding. Keep that file by hand from pip-audit output or vendor notices.
On the server (has network) run the real audit weekly as well:
    python -m pip_audit --requirement requirements.lock --require-hashes --disable-pip --strict
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOW_FILE = ".secret-scan-allow"
ALLOW_MARK = "secret-scan: allow"
MAX_BYTES = 2_000_000

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("openai_key", re.compile(r"\bsk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{32,}")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})")),
    ("slack_token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("live_payment_key", re.compile(r"\b(?:sk_live_|rk_live_|rzp_live_)[A-Za-z0-9]{14,}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY( BLOCK)?-----")),
]
GENERIC = re.compile(r"(?i)\b[A-Z0-9_]*(?:SECRET|TOKEN|PASSWORD|PASSWD|API_KEY|APP_KEY|PRIVATE_KEY)[A-Z0-9_]*"
                     r"""\s*[:=]\s*["']?([A-Za-z0-9+/_\-]{24,})["']?""")


@dataclass
class Finding:
    path: str
    line: int
    kind: str
    masked: str
    fingerprint: str


def fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:16]


def _entropy(s: str) -> float:
    counts = {c: s.count(c) for c in set(s)}
    return -sum(n / len(s) * math.log2(n / len(s)) for n in counts.values())


PLACEHOLDER = re.compile(r"(?i)change.?me|example|placeholder|your[_-]|dummy|fake|sample|regression|test|xxxx")


def _looks_random(value: str) -> bool:
    return (not PLACEHOLDER.search(value) and _entropy(value) >= 3.5 and any(c.isdigit() for c in value) and any(c.isalpha() for c in value)
            and not re.fullmatch(r"(.)\1+", value))


def tracked_files(root: Path) -> list[Path]:
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True)
    return [root / p for p in out.stdout.decode().split("\0") if p]


def scan_text(rel: str, text: str, allowed: set[str]) -> list[Finding]:
    found: list[Finding] = []
    generic_ok = not (rel.startswith("tests/") or "/tests/" in rel)
    for n, line in enumerate(text.splitlines(), 1):
        if ALLOW_MARK in line:
            continue
        hits = [(kind, m.group(0)) for kind, rx in PATTERNS for m in rx.finditer(line)]
        if generic_ok and not hits:
            hits += [("assigned_secret", m.group(1)) for m in GENERIC.finditer(line) if _looks_random(m.group(1))]
        for kind, value in hits:
            fp = fingerprint(value)
            if fp not in allowed:
                found.append(Finding(rel, n, kind, value[:4] + "..." + f"({len(value)} chars)", fp))
    return found


def scan_secrets(root: Path = ROOT, files: list[Path] | None = None) -> list[Finding]:
    allow_path = root / ALLOW_FILE
    allowed = {ln.split("#")[0].strip() for ln in allow_path.read_text().splitlines()} if allow_path.exists() else set()
    allowed.discard("")
    findings: list[Finding] = []
    for path in files if files is not None else tracked_files(root):
        try:
            if not path.is_file() or path.stat().st_size > MAX_BYTES:
                continue
            raw = path.read_bytes()
        except OSError:
            continue
        if b"\0" in raw[:4096]:
            continue                                         # binary
        rel = path.relative_to(root).as_posix()
        findings += scan_text(rel, raw.decode("utf-8", errors="replace"), allowed)
    return findings


# ------------------------------------------------------------------------------------------------ dependencies
_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?==([^\s;\\]+)")


def pinned(lock: Path) -> tuple[dict[str, str], list[str]]:
    pins: dict[str, str] = {}
    loose: list[str] = []
    for line in lock.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "--")):
            continue
        m = _PIN.match(s)
        if m:
            pins[re.sub(r"[-_.]+", "-", m.group(1)).lower()] = m.group(3)
        elif not s.startswith("\\"):
            loose.append(s.rstrip("\\ ").strip())
    return pins, loose


def check_advisories(pins: dict[str, str], advisories: list[dict]) -> list[str]:
    from packaging.specifiers import SpecifierSet
    from packaging.version import InvalidVersion, Version
    hits = []
    for adv in advisories:
        name = re.sub(r"[-_.]+", "-", str(adv.get("package", ""))).lower()
        if name not in pins:
            continue
        try:
            if Version(pins[name]) in SpecifierSet(str(adv.get("affected", ""))):
                hits.append(f"{name}=={pins[name]}: {adv.get('id', '?')} (fixed in {adv.get('fixed', '?')}) "
                            f"{adv.get('note', '')}".rstrip())
        except InvalidVersion:
            hits.append(f"{name}=={pins[name]}: version not understood, check {adv.get('id', '?')} by hand")
    return hits


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--lock", type=Path)
    ap.add_argument("--advisories", type=Path)
    part = ap.add_mutually_exclusive_group()
    part.add_argument("--secrets-only", action="store_true")
    part.add_argument("--deps-only", action="store_true")
    a = ap.parse_args(argv)
    root = a.root.resolve()
    bad = 0
    if not a.deps_only:
        findings = scan_secrets(root)
        print(f"secret scan: {len(findings)} finding(s)")
        for f in findings:
            print(f"  {f.path}:{f.line} {f.kind} {f.masked} fingerprint {f.fingerprint}")
        bad += len(findings)
    if not a.secrets_only:
        lock = a.lock or root / "requirements.lock"
        pins, loose = pinned(lock)
        print(f"dependencies: {len(pins)} pinned in {lock.name}")
        for name in sorted(pins):
            print(f"  {name}=={pins[name]}")
        for s in loose:
            print(f"  NOT PINNED: {s}")
        bad += len(loose)
        adv_path = a.advisories or root / "security" / "advisories.json"
        if adv_path.exists():
            hits = check_advisories(pins, json.loads(adv_path.read_text(encoding="utf-8")))
            print(f"advisories ({adv_path.name}): {len(hits)} affected")
            for h in hits:
                print(f"  {h}")
            bad += len(hits)
        else:
            print(f"advisories: no local file ({adv_path.relative_to(root) if adv_path.is_relative_to(root) else adv_path}); "
                  "run pip-audit on the server")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
