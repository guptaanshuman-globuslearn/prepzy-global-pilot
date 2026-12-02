"""Record the "How it works" video for the marketing home, from the real app (keyless, local, demo account).

    PYTHONPATH=src python scripts/record_how_it_works.py

Starts the app on 127.0.0.1 with a fresh SQLite file (as tests/e2e/conftest.py does, with no model provider),
signs up a demo account (no personal data: "Demo Student", demo@example.test), and records at phone width
(390 x 844) one real SAT Math bank question (sat-alg-001): a wrong answer, "Show me where I went wrong", typed
working, the first wrong line circled, "Beat this mistake", the line fixed, and a fresh question answered right.
Every verdict on screen is the app's own; the script only clicks and types, slowly enough to read.

Writes web/assets/how-it-works.webm, how-it-works.jpg (poster: the circled line) and how-it-works.vtt (captions,
timed from the recording). Needs Playwright Chromium and no network. If an ffmpeg is present (a system one, or the
one Playwright installs) the recording is re-encoded to VP9 at 15 fps, which makes it about five times smaller;
without one Playwright's own .webm is kept as it is.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
ASSETS = ROOT / "web" / "assets"
QUESTION_ID = "sat-alg-001"            # "If 3x + 5 = 20, what is the value of x?" (an original bank item)
WRONG_WORKING = ["3x + 5 = 20", "3x = 20 + 5", "3x = 25", "x = 25/3", "Answer: C"]
FIXED_FROM_LINE_2 = ["3x = 20 - 5", "3x = 15", "x = 5"]
SIZE = {"width": 390, "height": 844}


def start_server(tmp: Path):
    os.environ.update(PREPZY_AUTH_SECRET="record-secret-" + "x" * 24, PREPZY_ADMIN_TOKEN="record-admin-0123456789",
                      PREPZY_SIGNUP_MODE="instant", PREPZY_LIMITS_PROFILE="local")
    import logging
    logging.disable(logging.INFO)
    import uvicorn
    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    from prepzy_check.skill_profile import ProfileStore
    db = Store(str(tmp / "record.db"))
    app = create_app(store=ProfileStore(tmp, b"0123456789abcdef-secret"), serve_web=True, db=db)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(0.05)
    return server, db, f"http://127.0.0.1:{port}"


def call(base, token, method, path, body=None):
    req = urllib.request.Request(base + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": "Bearer " + token} if token else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def solve_linear(stem: str) -> Fraction | None:
    """x for a stem like "Solve for x: 7x + 15 = 92." (the fresh twin), so the demo answers it right."""
    m = re.search(r"(-?\d*)x\s*([+-])\s*(\d+)\s*=\s*(-?\d+)", stem.replace("−", "-"))
    if not m:
        return None
    a = int(m.group(1)) if m.group(1) not in ("", "-") else (-1 if m.group(1) == "-" else 1)
    b = int(m.group(3)) * (1 if m.group(2) == "+" else -1)
    return Fraction(int(m.group(4)) - b, a)


def ffmpeg() -> str | None:
    """A system ffmpeg, else the one Playwright installs beside Chromium (it decodes and encodes VP9). Never downloaded."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cache in (Path.home() / "Library" / "Caches" / "ms-playwright", Path.home() / ".cache" / "ms-playwright"):
        for f in sorted(cache.glob("ffmpeg-*/ffmpeg-*")):
            if f.is_file() and os.access(f, os.X_OK):
                return str(f)
    return None


def shrink(src: Path, dst: Path) -> bool:
    """Re-encode to VP9 at 15 fps (screens of text compress well): about 0.6 MB instead of about 3 MB."""
    exe = ffmpeg()
    if not exe:
        return False
    out = subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-c:v", "libvpx-vp9",
                          "-b:v", "0", "-crf", "32", "-r", "15", "-an", str(dst)], capture_output=True, text=True)
    return out.returncode == 0 and dst.is_file() and dst.stat().st_size > 10_000


def vtt_time(t: float) -> str:
    return f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}"


def main() -> None:
    from playwright.sync_api import sync_playwright
    tmp = Path(tempfile.mkdtemp(prefix="prepzy-record-"))
    server, db, base = start_server(tmp)
    acct = call(base, None, "POST", "/v1/auth/signup", {"email": "demo@example.test", "password": "demo-pass-1",
                                                        "name": "Demo Student", "birth_year": 1995, "country": "US",
                                                        "accept_terms": True})
    tok = acct["token"]
    call(base, tok, "PUT", "/v1/goals", {"exam": "sat", "target": 1300, "hours_per_week": 5})
    sess = call(base, tok, "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "skill",
                                                            "skill": "linear_equations_one_variable", "length": 1})
    sid = sess.get("session_id") or sess.get("id")
    with db.tx() as c:                                   # this one set serves the chosen bank question
        c.execute("UPDATE sessions SET items=? WHERE id=?", (json.dumps([QUESTION_ID]), sid))

    cues: list[tuple[float, str]] = []
    video_dir = tmp / "video"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # sign in first in a context that is not recorded, then hand the stored tokens to the recorded one
        pre = browser.new_context(viewport=SIZE)
        pg = pre.new_page()
        pg.goto(base + "/favicon.ico")
        pg.evaluate("""([t, r, id]) => { localStorage.setItem('pz_token', t); localStorage.setItem('pz_refresh', r);
            localStorage.setItem('pz_exam', 'sat_math'); localStorage.setItem('pz_tour_' + id, '1'); }""",
                    [tok, acct.get("refresh_token"), acct["student_id"]])
        state = pre.storage_state()
        pre.close()
        ctx = browser.new_context(viewport=SIZE, device_scale_factor=1, color_scheme="light", storage_state=state,
                                  record_video_dir=str(video_dir), record_video_size=SIZE, reduced_motion="no-preference")
        pg = ctx.new_page()
        t0 = time.monotonic()

        def cue(text: str) -> None:
            cues.append((time.monotonic() - t0, text))

        def show(selector: str, wait: float = 0.0) -> None:
            pg.locator(selector).first.evaluate("(e) => e.scrollIntoView({behavior: 'smooth', block: 'center'})")
            pg.wait_for_timeout(700 + int(wait * 1000))

        def type_lines(selector: str, lines: list[str]) -> None:
            pg.click(selector)
            for i, line in enumerate(lines):
                pg.keyboard.type(line, delay=55)
                if i < len(lines) - 1:
                    pg.keyboard.press("Enter")
                pg.wait_for_timeout(250)

        pg.goto(base + "/#practice")
        pg.wait_for_selector("#main h1")
        pg.evaluate("(sid) => practiceLoop(sid)", sid)
        pg.wait_for_selector("#check")
        cue("A real SAT Math question from the bank, on a demo account.")
        pg.wait_for_timeout(2000)
        pg.locator('.choice[data-k="C"]').click()
        cue("The student picks 25/3 and checks: not right.")
        pg.wait_for_timeout(1200)
        pg.click("#check")
        pg.wait_for_selector("#checkwork")
        show("#checkwork", 2.2)
        cue("They tap \"Show me where I went wrong\".")
        pg.wait_for_timeout(1200)
        pg.click("#checkwork")
        pg.wait_for_selector("#working")
        show("#working", 0.6)
        cue("They type their working, one step per line.")
        type_lines("#working", WRONG_WORKING)
        pg.wait_for_timeout(800)
        show("#submitCheck", 0.3)
        pg.click("#submitCheck")
        pg.wait_for_selector("#checkresult .panel")
        show("#checkresult .feedback", 0.0)
        cue("Code finds the first line it can prove wrong: line 2. The 5 was added instead of subtracted when it crossed the = sign.")
        pg.wait_for_timeout(3400)
        show("#checkresult [aria-current=step]", 0.0)
        pg.wait_for_timeout(1400)
        pg.screenshot(path=str(tmp / "poster.jpg"), type="jpeg", quality=72)
        pg.wait_for_timeout(1200)
        show("#beatcheck", 0.6)
        cue("They tap \"Beat this mistake\".")
        pg.wait_for_timeout(1000)
        pg.click("#beatcheck")
        pg.wait_for_selector("#rpw")
        show("#rpw", 1.4)
        cue("They rewrite their working from line 2, then check the fix.")
        type_lines("#rpw", FIXED_FROM_LINE_2)
        pg.wait_for_timeout(700)
        pg.click("#rpgo")
        pg.wait_for_selector("#rpnext")
        show("#rpnext", 0.0)
        cue("Fixed. That step is right now.")
        pg.wait_for_timeout(2600)
        pg.click("#rpnext")
        pg.wait_for_selector("#go")
        stem = pg.inner_text("#main")
        show("#main .choice", 0.4)
        cue("A fresh question on the same trap, with new numbers.")
        pg.wait_for_timeout(2200)
        x = solve_linear(stem.split("Fresh question", 1)[-1])
        choices = pg.locator("#main .choice")
        pick = None
        for i in range(choices.count()):
            txt = choices.nth(i).inner_text().split("\n")[-1].strip()
            try:
                if x is not None and Fraction(txt) == x:
                    pick = choices.nth(i)
            except (ValueError, ZeroDivisionError):
                pass
        if pick is None:
            raise SystemExit("could not work out the fresh question's answer; the recording was not written")
        pick.click()
        pg.wait_for_timeout(1200)
        pg.click("#go")
        pg.wait_for_timeout(1200)
        result = pg.inner_text("#main")
        show("#main .feedback, #main [role=status], #main .panel", 0.0)
        cue("Right this time. It counts as beaten only after another fresh question, a review days later and a different kind of question.")
        pg.wait_for_timeout(4500)
        end = time.monotonic() - t0
        video = pg.video
        ctx.close()
        browser.close()
        webm = Path(video.path())
    server.should_exit = True
    print(result[-700:])
    if "correct" not in result.lower() and "right" not in result.lower():
        print("warning: the fresh-question result did not say correct:\n" + result[:600])

    ASSETS.mkdir(parents=True, exist_ok=True)
    if not shrink(webm, ASSETS / "how-it-works.webm"):
        shutil.copyfile(webm, ASSETS / "how-it-works.webm")
    shutil.copyfile(tmp / "poster.jpg", ASSETS / "how-it-works.jpg")
    lines = ["WEBVTT", ""]
    for i, (start, text) in enumerate(cues):
        stop = cues[i + 1][0] if i + 1 < len(cues) else end
        lines += [str(i + 1), f"{vtt_time(start)} --> {vtt_time(max(start + 1, stop - 0.05))}", text, ""]
    (ASSETS / "how-it-works.vtt").write_text("\n".join(lines), encoding="utf-8")
    size = (ASSETS / "how-it-works.webm").stat().st_size
    print(f"how-it-works.webm: {end:.1f} s, {size / 1e6:.2f} MB; poster and captions written")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
