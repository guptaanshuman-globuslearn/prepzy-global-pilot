"""The "How it works" video on the home (scripts/record_how_it_works.py): the recording, its poster and its captions
exist, the home references them inside the How it works section only, the player never autoplays or loads early,
and the three files are served (with byte ranges for the player) while other names stay unknown."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "web" / "assets"
HOME = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
NAMES = ("how-it-works.webm", "how-it-works.jpg", "how-it-works.vtt")


def test_video_poster_and_captions_exist_and_are_small():
    webm, jpg, vtt = (ASSETS / n for n in NAMES)
    assert webm.read_bytes()[:4] == b"\x1a\x45\xdf\xa3"                     # an EBML (WebM) file
    assert 10_000 < webm.stat().st_size < 3_200_000
    assert jpg.read_bytes()[:2] == b"\xff\xd8" and jpg.stat().st_size < 200_000
    text = vtt.read_text(encoding="utf-8")
    assert text.startswith("WEBVTT")
    cues = re.findall(r"(\d\d):(\d\d):(\d\d\.\d{3}) --> (\d\d):(\d\d):(\d\d\.\d{3})\n(.+)", text)
    assert len(cues) >= 6
    end = cues[-1]
    assert 30 <= int(end[4]) * 60 + float(end[5]) <= 60                      # a 30 to 60 second walk-through
    words = " ".join(c[-1] for c in cues).lower()
    for step in ("demo account", "show me where i went wrong", "line 2", "beat this mistake", "fresh question"):
        assert step in words, step
    for banned in ("score", "guarantee", "@", "points"):
        assert banned not in words, banned                                  # no score promises, no personal data


def test_home_embeds_the_video_in_how_it_works_only():
    assert HOME.count("<video") == 1
    how = HOME.split('id="how"', 1)[1].split("</section>", 1)[0]
    assert '<video' in how
    tag = re.search(r"<video[^>]*>", how).group(0)
    for attr in ("controls", "muted", "playsinline", 'preload="none"', 'poster="/assets/how-it-works.jpg'):
        assert attr in tag, attr
    assert "autoplay" not in tag
    assert re.search(r'<source src="/assets/how-it-works\.webm\?v=[0-9a-f]{10}" type="video/webm">', how)
    assert re.search(r'<track kind="captions" src="/assets/how-it-works\.vtt\?v=[0-9a-f]{10}" srclang="en"', how)
    assert "Recorded from the real app, demo account" in how
    assert "can't play this video" in how
    after = how.split("</video>", 1)[1]                                     # UX audit A14: the steps are readable by everyone,
    assert '<details class="hiw-steps"><summary>Read what the video shows</summary><ol>' in after   # not only without video
    assert '<details class="hiw-video"' in how and "<details class=\"hiw-video\" open" not in how   # one line on a phone until opened


def test_home_js_plays_only_muted_on_open_and_respects_reduced_motion():
    js = (ASSETS / "home.js").read_text(encoding="utf-8")
    block = js.split('getElementById("hiw-video")', 1)[1]
    assert "prefers-reduced-motion: reduce" in block and "v.muted = true" in block and '"toggle"' in block


def test_the_three_files_are_served_with_ranges_and_nothing_else_is():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from prepzy_check import site_routes
    app = FastAPI()
    app.include_router(site_routes.site_router)
    c = TestClient(app)
    for name, media in (("how-it-works.webm", "video/webm"), ("how-it-works.jpg", "image/jpeg"),
                        ("how-it-works.vtt", "text/vtt")):
        r = c.get("/assets/" + name)
        assert r.status_code == 200 and r.headers["content-type"].startswith(media), name
        assert r.headers["x-content-type-options"] == "nosniff"
    part = c.get("/assets/how-it-works.webm", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100
    assert "immutable" in c.get("/assets/how-it-works.webm?v=abc").headers["cache-control"]
    for other in ("other.webm", "how-it-works.mp4", "poster.jpg", "x.vtt"):
        assert c.get("/assets/" + other).status_code == 404, other
