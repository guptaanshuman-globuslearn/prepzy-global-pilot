"""Real-browser CSP check (scripts/check_csp_browser.py). Off by default because it starts a server and a
Chromium (about 25 s); run with PREPZY_BROWSER_TESTS=1 where Playwright and a browser are installed."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("PREPZY_BROWSER_TESTS") != "1",
                                reason="set PREPZY_BROWSER_TESTS=1 (needs playwright and chromium)")


def test_app_and_site_run_under_their_content_security_policy():
    root = Path(__file__).resolve().parent.parent
    env = dict(os.environ, PYTHONPATH=f"{root}/src:{root}")
    done = subprocess.run([sys.executable, str(root / "scripts" / "check_csp_browser.py"), "--port", "8791"],
                          cwd=root, env=env, capture_output=True, text=True, timeout=180)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "PASS" in done.stdout
