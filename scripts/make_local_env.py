"""Create a `.env` for the local docker compose stack from `.env.example`, with fresh random secrets.

    python scripts/make_local_env.py            # writes .env (refuses to overwrite an existing one)
    python scripts/make_local_env.py --force

Every secret is generated here (never a default), so the strict production start-up check passes for the
right reason. The stack runs in production mode with PREPZY_LOCAL_STACK=1, which relaxes only the checks
that cannot hold on a laptop: an http://localhost public URL, Postgres and the mail catcher without TLS.
"""

from __future__ import annotations

import argparse
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(example_text: str) -> str:
    pg_password = secrets.token_hex(16)
    values = {
        "PREPZY_ENV": "production",
        "PREPZY_AUTH_SECRET": secrets.token_hex(32),
        "PROFILE_SECRET": secrets.token_hex(32),
        "PREPZY_METRICS_TOKEN": secrets.token_hex(24),
        "PREPZY_PUBLIC_URL": "http://localhost:8000",
        "PREPZY_SITE_URL": "https://global.prepzy.ai",
        "DATABASE_URL": f"postgresql://prepzy:{pg_password}@db:5432/prepzy",
        "PREPZY_SMTP_HOST": "mail",
        "PREPZY_SMTP_PORT": "1025",
        "PREPZY_SMTP_TLS": "none",
        "PREPZY_MAIL_FROM": "Prepzy <no-reply@prepzy.local>",
        "PREPZY_TRUSTED_PROXIES": "none",
        "PREPZY_LOCAL_STACK": "1",
    }
    out, seen = [], set()
    for line in example_text.splitlines():
        m = re.match(r"^#?\s*([A-Z][A-Z0-9_]+)=(.*)$", line)
        if m and m.group(1) in values:
            out.append(f"{m.group(1)}={values[m.group(1)]}")
            seen.add(m.group(1))
        else:
            out.append(line)
    out += ["", "# " + "=" * 74, "# docker compose only (not read by the app)", "# " + "=" * 74,
            f"POSTGRES_PASSWORD={pg_password}"]
    out += [f"{k}={v}" for k, v in values.items() if k not in seen]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out", default=str(ROOT / ".env"))
    args = ap.parse_args()
    target = Path(args.out)
    if target.exists() and not args.force:
        print(f"{target} exists; use --force to overwrite", file=sys.stderr)
        return 1
    target.write_text(build((ROOT / ".env.example").read_text()), encoding="utf-8")
    target.chmod(0o600)
    print(f"wrote {target} (mode 600). Next: docker compose up --build")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
