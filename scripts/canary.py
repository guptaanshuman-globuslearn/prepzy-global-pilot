"""Hourly canary (backlog section 9; src/prepzy_check/canary.py). Exit 0 when every open exam's canary passes, 1 when
one fails, 2 when the server could not be asked.

    PYTHONPATH=src python scripts/canary.py                                   # local cartridges, code only
    PREPZY_METRICS_TOKEN=... python scripts/canary.py --url https://app.global.prepzy.ai   # GET /canary on a server

Cron (host, hourly):  7 * * * *  deploy  cd /srv/prepzy && PREPZY_METRICS_TOKEN=$(cat /etc/prepzy/metrics_token) \
                       python3 scripts/canary.py --url https://app.global.prepzy.ai || <alert command>
Or point an uptime monitor at GET /canary with the bearer header: any status other than 200 is an alert.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def remote(url: str, token: str, timeout: float) -> tuple[int, dict]:
    req = urllib.request.Request(url.rstrip("/") + "/canary", headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:     # noqa: S310 - https URL given by the operator
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", help="base URL of a running server; omit to check the local cartridges")
    ap.add_argument("--timeout", type=float, default=30.0)
    a = ap.parse_args(argv)
    if a.url:
        token = (os.environ.get("PREPZY_METRICS_TOKEN") or "").strip()
        if not token:
            print("PREPZY_METRICS_TOKEN is not set", file=sys.stderr)
            return 2
        try:
            status, body = remote(a.url, token, a.timeout)
        except (urllib.error.URLError, OSError) as e:
            print(f"canary: server not reachable ({type(e).__name__})", file=sys.stderr)
            return 2
        print(json.dumps({"status": status, **body}, indent=1))
        return 0 if status == 200 and body.get("ok") is True else 1
    from prepzy_check import canary
    from prepzy_check.cartridge import load_all
    body = canary.run(load_all(ROOT / "cartridges"))
    print(json.dumps(body, indent=1))
    return 0 if body["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
