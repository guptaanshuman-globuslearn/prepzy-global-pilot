"""Web-side files for installing Prepzy as an app: manifest, service worker, icons, offline page,
and the two association files the store wrappers need.

  /manifest.webmanifest              the web app manifest
  /sw.js                             the service worker, served from the root so its scope is the whole app
  /offline.html, /icons/<name>       static, allowlisted
  /fonts/<name>                      the app's self-hosted web font (woff2, allowlisted; licence at OFL.txt)
  /.well-known/assetlinks.json       Android Trusted Web Activity: only when PREPZY_ANDROID_PACKAGE and
                                     PREPZY_ANDROID_SHA256 (comma-separated signing-cert fingerprints) are set
  /.well-known/apple-app-site-association
                                     iOS universal links: only when PREPZY_IOS_APP_ID (TEAMID.bundle.id) is set

  /admin                             the internal admin screen (web/admin.html): no-index, no-store, a strict
                                     CSP of its own (hashes of its inline script and style, connect-src 'self',
                                     nothing third-party). The page holds no data; every call it makes needs
                                     the admin token, which the operator types in (sessionStorage only).
  /cms                               the content management system (web/cms.html, docs/48 section 7): same
                                     standards as /admin (no-index, no-store, no-referrer, its own strict CSP
                                     from the hashes of its one inline script and style). It holds no data;
                                     every call goes to /v1/cms/* with the staff session cookie. The student
                                     service worker never stores it (sw.js caches only its allowlist and "/").

Association files answer 404 until configured: publishing someone else's package name or an empty
fingerprint list would be wrong. None of these routes touches student data.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse, Response

from prepzy_check.errors import ApiError

NO_CACHE = {"Cache-Control": "no-cache"}
LONG_CACHE = {"Cache-Control": "public, max-age=86400"}
PACKAGE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")
FINGERPRINT = re.compile(r"^([0-9A-F]{2}:){31}[0-9A-F]{2}$")
APP_ID = re.compile(r"^[A-Z0-9]{10}\.[A-Za-z0-9.\-]+$")


ADMIN_HEADERS = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow, noarchive",
                 "Referrer-Policy": "no-referrer"}


def admin_csp(html: str) -> str:
    from prepzy_check.security import inline_hashes
    scripts, styles = inline_hashes(html)
    return "; ".join([
        "default-src 'none'", "script-src " + (" ".join(scripts) or "'none'"),
        "style-src-elem " + (" ".join(styles) or "'none'"), "style-src-attr 'none'",
        "img-src 'self' data:", "connect-src 'self'", "font-src 'none'", "object-src 'none'",
        "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'"])


# The student app shell (web/app.html) is one page for every app URL; the router in
# web/static/js/app/main.js draws the right screen. Its scripts and styles are files under /static (no
# inline script or style), so its CSP needs no hashes: 'self' plus the one payment provider it may load.
APP_SHELL_PATHS = ("/app", "/signin", "/signup", "/forgot", "/reset", "/verify", "/guardian")
APP_CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' https://checkout.razorpay.com",
    "style-src 'self'",
    "style-src-attr 'unsafe-inline'",          # Razorpay's checkout sets inline styles on the elements it adds
    "font-src 'self'",
    "img-src 'self' data: blob:",
    "connect-src 'self' https://api.razorpay.com https://lumberjack.razorpay.com",
    "frame-src https://checkout.razorpay.com https://api.razorpay.com",
    "worker-src 'self'",
    "manifest-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])
STATIC_TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp",
                ".woff2": "font/woff2"}


def static_files(web_dir: Path) -> dict[str, Path]:
    """Every file under web/static that may be served, keyed by its URL path below /static/. An allowlist
    built once at start-up: a request can never name a path outside it (no path joins on user input)."""
    root = web_dir / "static"
    if not root.is_dir():
        return {}
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*")
            if p.is_file() and p.suffix in STATIC_TYPES}


def build_web_router(web_dir: Path, env=None) -> APIRouter:
    env = env if env is not None else os.environ
    r = APIRouter()
    icons = {p.name for p in (web_dir / "icons").glob("*") if p.suffix in (".png", ".svg")}
    fonts = {p.name for p in (web_dir / "fonts").glob("*") if p.suffix in (".woff2", ".txt")}
    statics = static_files(web_dir)
    shell_file = web_dir / "app.html"

    def shell() -> Response:
        return FileResponse(shell_file, media_type="text/html; charset=utf-8",
                            headers={**NO_CACHE, "Content-Security-Policy": APP_CSP,
                                     "X-Robots-Tag": "noindex, nofollow"})

    for path in APP_SHELL_PATHS:
        r.add_api_route(path, shell, methods=["GET", "HEAD"], include_in_schema=False)

    @r.api_route("/app/{rest:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def app_deep(rest: str) -> Response:
        return shell()

    @r.get("/static/{path:path}", include_in_schema=False)
    def static(path: str) -> FileResponse:
        f = statics.get(path)
        if f is None:
            raise ApiError(404, "not_found", "unknown file")
        # no-cache: the browser revalidates (ETag / Last-Modified), so a deploy is picked up at once
        return FileResponse(f, media_type=STATIC_TYPES[f.suffix], headers=NO_CACHE)

    @r.get("/manifest.webmanifest", include_in_schema=False)
    def manifest() -> FileResponse:
        return FileResponse(web_dir / "manifest.webmanifest", media_type="application/manifest+json",
                            headers=NO_CACHE)

    @r.get("/sw.js", include_in_schema=False)
    def service_worker() -> FileResponse:
        return FileResponse(web_dir / "sw.js", media_type="text/javascript",
                            headers={**NO_CACHE, "Service-Worker-Allowed": "/"})

    @r.get("/admin", include_in_schema=False)
    def admin_page() -> Response:
        html = (web_dir / "admin.html").read_text(encoding="utf-8")
        return Response(html, media_type="text/html; charset=utf-8",
                        headers={**ADMIN_HEADERS, "Content-Security-Policy": admin_csp(html)})

    @r.get("/cms", include_in_schema=False)
    def cms_page() -> Response:
        html = (web_dir / "cms.html").read_text(encoding="utf-8")
        return Response(html, media_type="text/html; charset=utf-8",
                        headers={**ADMIN_HEADERS, "Content-Security-Policy": admin_csp(html)})

    @r.get("/offline.html", include_in_schema=False)
    def offline() -> FileResponse:
        return FileResponse(web_dir / "offline.html", headers=NO_CACHE)

    @r.get("/icons/{name}", include_in_schema=False)
    def icon(name: str) -> FileResponse:
        if name not in icons:                                  # an allowlist, not a path join
            raise ApiError(404, "not_found", "unknown icon")
        media = "image/svg+xml" if name.endswith(".svg") else "image/png"
        return FileResponse(web_dir / "icons" / name, media_type=media, headers=LONG_CACHE)

    @r.get("/fonts/{name}", include_in_schema=False)
    def font(name: str) -> FileResponse:
        if name not in fonts:                                  # an allowlist, not a path join
            raise ApiError(404, "not_found", "unknown font file")
        media = "font/woff2" if name.endswith(".woff2") else "text/plain; charset=utf-8"
        return FileResponse(web_dir / "fonts" / name, media_type=media,
                            headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @r.get("/favicon.ico", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(web_dir / "icons" / "favicon-32.png", media_type="image/png",
                            headers=LONG_CACHE)

    @r.get("/.well-known/assetlinks.json", include_in_schema=False)
    def assetlinks() -> Response:
        package = env.get("PREPZY_ANDROID_PACKAGE", "").strip()
        prints = [f.strip().upper() for f in env.get("PREPZY_ANDROID_SHA256", "").split(",") if f.strip()]
        if not PACKAGE.match(package) or not prints or not all(FINGERPRINT.match(f) for f in prints):
            raise ApiError(404, "not_found", "this server is not set up for an Android app")
        return JSONResponse([{"relation": ["delegate_permission/common.handle_all_urls"],
                              "target": {"namespace": "android_app", "package_name": package,
                                         "sha256_cert_fingerprints": prints}}], headers=NO_CACHE)

    @r.get("/.well-known/apple-app-site-association", include_in_schema=False)
    def aasa() -> Response:
        app_id = env.get("PREPZY_IOS_APP_ID", "").strip()
        if not APP_ID.match(app_id):
            raise ApiError(404, "not_found", "this server is not set up for an iOS app")
        return JSONResponse({"applinks": {"details": [{"appIDs": [app_id], "components": [
            {"/": "/*", "comment": "the app opens Prepzy links"}]}]},
            "webcredentials": {"apps": [app_id]}}, headers=NO_CACHE)

    return r
