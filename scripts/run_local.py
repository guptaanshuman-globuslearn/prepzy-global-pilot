"""Run Prepzy on this machine with the keys from .env, but never against production data.

    python scripts/run_local.py            # http://localhost:8000

.env holds the production configuration. This launcher reads it and keeps the service keys (model provider,
Mathpix, Google sign-in, payments in test mode), then overrides everything that would touch real users:
development mode, a local SQLite database, email written to the console log instead of being sent, and
local public URLs so links in emails point back at this machine.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# never taken from .env on a developer machine
LOCAL_OVERRIDES = {
    "PREPZY_ENV": "development",
    "PREPZY_LIMITS_PROFILE": "local",
    "PREPZY_PUBLIC_URL": "http://localhost:8000",
    "PREPZY_SITE_URL": "http://localhost:8000",
}
DROP = ("DATABASE_URL", "PREPZY_BANK_DB_URL", "PREPZY_SMTP_HOST", "PREPZY_SMTP_PORT", "PREPZY_SMTP_USER",
        "PREPZY_SMTP_PASSWORD", "PREPZY_SMTP_TLS", "PREPZY_MAIL_FROM", "PREPZY_TRUSTED_PROXIES",
        "PREPZY_ALERT_EMAIL", "PREPZY_DEMO_REQUEST_EMAIL")


def read_env(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        out[k.strip()] = v
    return out


def main() -> None:
    env_file = ROOT / ".env"
    values = read_env(env_file) if env_file.is_file() else {}
    for k in DROP:
        values.pop(k, None)
    live_payments = [k for k in ("STRIPE_SECRET_KEY", "RAZORPAY_KEY_SECRET")
                     if values.get(k, "").startswith(("sk_live", "rzp_live"))]
    for k in live_payments:                       # a live payment key never runs on a laptop
        values.pop(k)
    values.update(LOCAL_OVERRIDES)
    os.environ.update(values)
    os.environ.setdefault("PYTHONPATH", str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "src"))
    print("Prepzy local: development mode, SQLite in .data/, mail to the console, keys from .env:",
          ", ".join(sorted(k for k in values if k.endswith(("_KEY", "_SECRET", "_APP_ID", "_CLIENT_ID")))) or "none")
    if live_payments:
        print("Skipped live payment keys:", ", ".join(live_payments))
    import uvicorn
    uvicorn.run("prepzy_check.api:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
