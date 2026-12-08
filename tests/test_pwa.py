"""Installable web app: manifest, icons, service-worker safety, store association files."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from prepzy_check.web_routes import build_web_router

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
FP = ":".join(["AB"] * 32)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "p" * 32)
    for k in ("PREPZY_ANDROID_PACKAGE", "PREPZY_ANDROID_SHA256", "PREPZY_IOS_APP_ID"):
        monkeypatch.delenv(k, raising=False)
    return TestClient(create_app(db=Store(":memory:"), serve_web=True,
                                 store=ProfileStore(tmp_path / "p", b"profile-secret-for-pwa-tests")))


def test_manifest_is_installable_and_every_icon_exists_at_its_declared_size():
    m = json.loads((WEB / "manifest.webmanifest").read_text())
    assert m["display"] == "standalone" and m["name"] and m["short_name"] and m["lang"] == "en"
    assert m["start_url"].startswith("/") and m["scope"] == "/" and m["id"] == "/"
    assert m["theme_color"].startswith("#") and m["background_color"].startswith("#")
    purposes = {(i["sizes"], i.get("purpose")) for i in m["icons"]}
    assert ("192x192", "any") in purposes and ("512x512", "any") in purposes
    assert ("512x512", "maskable") in purposes, "Android needs a maskable icon for adaptive masks"
    assert any(i["type"] == "image/svg+xml" for i in m["icons"])
    for icon in m["icons"]:
        path = WEB / icon["src"].lstrip("/")
        assert path.exists(), icon["src"]
        if icon["type"] == "image/png":
            assert "x".join(map(str, Image.open(path).size)) == icon["sizes"], icon["src"]
    for s in m["shortcuts"]:
        assert s["url"].startswith("/app/") and s["name"]
    assert "official" not in m["description"].lower() and "guarantee" not in m["description"].lower()


def test_maskable_icon_is_full_bleed_with_the_mark_inside_the_safe_zone():
    img = Image.open(WEB / "icons" / "icon-maskable-512.png").convert("RGBA")
    assert img.getpixel((0, 0))[3] == 255 and img.getpixel((511, 511))[3] == 255      # no transparent corners
    ys = [y for y in range(512) for x in range(0, 512, 4) if img.getpixel((x, y))[:3] == (255, 255, 255)]
    xs = [x for x in range(512) for y in range(0, 512, 4) if img.getpixel((x, y))[:3] == (255, 255, 255)]
    lo, hi = 512 * 0.1, 512 * 0.9                                                     # the 80% safe zone
    assert min(xs) >= lo and max(xs) <= hi and min(ys) >= lo and max(ys) <= hi


def test_png_icons_match_the_generator():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_pwa_icons.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr


def test_routes_serve_the_right_types_and_headers(client):
    m = client.get("/manifest.webmanifest")
    assert m.status_code == 200 and m.headers["content-type"].startswith("application/manifest+json")
    sw = client.get("/sw.js")
    assert sw.status_code == 200 and "javascript" in sw.headers["content-type"]
    assert sw.headers["service-worker-allowed"] == "/" and "no-cache" in sw.headers["cache-control"]
    assert client.get("/offline.html").status_code == 200
    assert client.get("/icons/icon-192.png").headers["content-type"] == "image/png"
    assert client.get("/icons/icon.svg").headers["content-type"] == "image/svg+xml"
    assert client.get("/favicon.ico").status_code == 200
    assert "no-cache" in client.get("/").headers["cache-control"]


@pytest.mark.parametrize("name", ["../app.html", "..%2Fapp.html", "%2e%2e/web/app.html", "manifest.webmanifest",
                                  "nope.png", "icon.svg/../../app.html", "..\\app.html"])
def test_icon_route_is_an_allowlist_not_a_path_join(client, name):
    r = client.get("/icons/" + name)
    assert r.status_code == 404 and "<html" not in r.text.lower()


def test_association_files_are_404_until_configured_and_validated(tmp_path):
    def app_for(env):
        a = __import__("fastapi").FastAPI()
        a.include_router(build_web_router(WEB, env=env))
        return TestClient(a)
    assert app_for({}).get("/.well-known/assetlinks.json").status_code == 404
    assert app_for({"PREPZY_ANDROID_PACKAGE": "app.prepzy.twa"}).get("/.well-known/assetlinks.json").status_code == 404
    assert app_for({"PREPZY_ANDROID_PACKAGE": "not a package", "PREPZY_ANDROID_SHA256": FP}
                   ).get("/.well-known/assetlinks.json").status_code == 404
    assert app_for({"PREPZY_ANDROID_PACKAGE": "app.prepzy.twa", "PREPZY_ANDROID_SHA256": "AA:BB"}
                   ).get("/.well-known/assetlinks.json").status_code == 404
    ok = app_for({"PREPZY_ANDROID_PACKAGE": "app.prepzy.twa", "PREPZY_ANDROID_SHA256": FP.lower()}
                 ).get("/.well-known/assetlinks.json")
    assert ok.status_code == 200 and ok.headers["content-type"].startswith("application/json")
    assert ok.json() == [{"relation": ["delegate_permission/common.handle_all_urls"],
                          "target": {"namespace": "android_app", "package_name": "app.prepzy.twa",
                                     "sha256_cert_fingerprints": [FP]}}]
    assert app_for({}).get("/.well-known/apple-app-site-association").status_code == 404
    assert app_for({"PREPZY_IOS_APP_ID": "bad"}).get("/.well-known/apple-app-site-association").status_code == 404
    aasa = app_for({"PREPZY_IOS_APP_ID": "ABCDE12345.app.prepzy.ios"}).get("/.well-known/apple-app-site-association")
    assert aasa.status_code == 200 and aasa.json()["webcredentials"]["apps"] == ["ABCDE12345.app.prepzy.ios"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the service-worker sandbox")
def test_service_worker_never_caches_student_data_and_degrades_safely():
    r = subprocess.run(["node", str(ROOT / "tests" / "sw_harness.js"), str(WEB / "sw.js")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout.strip().splitlines()[-1])
    # rule 1 and 4: API traffic, credentials, writes, foreign origins and unknown paths are left alone
    for k in ("api_get_auth", "api_get_noauth", "api_post", "api_nav", "cross_origin", "unknown_asset", "wellknown"):
        assert o[k] == "NOT_HANDLED", k
    assert o["api_added_to_cache"] == 0
    assert not [k for k in o["precached"] if k.startswith("/v1/")]
    fonts = {"/fonts/" + n for n in FONT_FILES}
    assert set(o["precached"]) <= {"/app", "/offline.html", "/manifest.webmanifest", "/icons/icon.svg",
                                   "/icons/icon-192.png", "/icons/icon-512.png", "/icons/favicon-32.png",
                                   "/static/css/base.css", "/static/css/app.css"} | fonts
    # rule 2 and 3: allowlisted assets only, and only plain cacheable 200s
    assert o["icon_stored"] == ["/icons/icon-192.png"]
    assert (o["stored_private"], o["stored_nostore"], o["stored_404"], o["stored_opaque"]) == (0, 0, 0, 0)
    # offline behaviour
    assert o["shell_cached"] == ["/app"] and o["offline_nav"] == "shell-html"
    assert o["offline_nav_deep"] == "shell-html"            # any /app/... route opens the cached app shell
    assert o["offline_fallback"] == "offline-page" and o["offline_last_resort"] == 503
    # rule 5 and housekeeping
    assert o["after_clear"] == [] and o["after_activate"] == [o["exports"]["version"]]


def test_service_worker_source_has_no_api_cache_path():
    src = (WEB / "sw.js").read_text()
    assert 'startsWith("/v1/")' in src and "ALLOW.has(url.pathname)" in src
    # the only cache writes are the guarded ones
    assert src.count(".put(") == 3
    if shutil.which("node"):
        assert subprocess.run(["node", "--check", str(WEB / "sw.js")], capture_output=True).returncode == 0


# ------------------------------------------------------------------ self-hosted web font (v0.19)
FONT_FILES = ["inter-var.woff2", "instrument-serif-regular.woff2", "instrument-serif-italic.woff2"]


def test_web_font_is_self_hosted_and_no_third_party_font_is_requested(client):
    html = (WEB / "app.html").read_text(encoding="utf-8") + (WEB / "landing.html").read_text(encoding="utf-8")
    css = (WEB / "static" / "css" / "base.css").read_text(encoding="utf-8")
    assert "googleapis" not in html + css and "gstatic" not in html + css
    for name in FONT_FILES:
        assert f"/fonts/{name}" in css, name                    # each @font-face points at this origin
        r = client.get("/fonts/" + name)
        assert r.status_code == 200 and r.headers["content-type"] == "font/woff2"
        assert r.content[:4] == b"wOF2" and "immutable" in r.headers["cache-control"]
    lic = client.get("/fonts/OFL.txt")
    assert lic.status_code == 200 and "SIL Open Font License" in lic.text
    csp = client.get("/").headers["content-security-policy"]
    assert "googleapis" not in csp and "gstatic" not in csp
    assert "font-src 'self'" in csp.split("; ")
    sw = (WEB / "sw.js").read_text()
    for name in FONT_FILES:
        assert f"/fonts/{name}" in sw, name                     # precached so the font works offline


@pytest.mark.parametrize("name", ["../app.html", "..%2Fapp.html", "nope.woff2", "OFL.txt/../../app.html"])
def test_font_route_is_an_allowlist_not_a_path_join(client, name):
    r = client.get("/fonts/" + name)
    assert r.status_code == 404 and "<html" not in r.text.lower()
