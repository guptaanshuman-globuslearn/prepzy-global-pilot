/* Prepzy service worker. Two jobs: make the app open when the network is down, and install as an app.
 *
 * SAFETY RULES (tests/test_pwa.py runs this file in a sandbox and checks each one):
 *   1. Nothing under /v1/ is ever cached, answered from a cache or touched: API responses carry student
 *      data, and a cache would outlive the sign-out. They always go to the network untouched.
 *   2. Only an explicit allowlist of same-origin GET assets is ever stored (the app shell, manifest,
 *      icons, offline page). Nothing else is written to a cache, whatever the server sends.
 *   3. A response is stored only if it is a plain 200, same-origin, and not `no-store` / `private`.
 *   4. A request that carries credentials (an Authorization header) is never cached.
 *   5. Signing out sends {type:"CLEAR"} and every cache is deleted.
 * Offline, a navigation inside the app (/app, /app/..., the sign-in pages) is answered with the cached app shell
 * (/app): the shell contains no student data and shows its own "you are offline" state when its API calls fail.
 * Any other page (the landing page, legal pages) falls back to /offline.html.
 */
"use strict";
const SW_VERSION = "prepzy-shell-v2";   // the name is in the privacy notice (site_legal.py); a changed SHELL list re-installs anyway
const SHELL = ["/app", "/offline.html", "/manifest.webmanifest", "/icons/icon.svg", "/icons/icon-192.png",
  "/icons/icon-512.png", "/icons/favicon-32.png", "/fonts/inter-var.woff2", "/fonts/instrument-serif-regular.woff2", "/fonts/instrument-serif-italic.woff2",
  "/static/css/base.css", "/static/css/app.css"];
const APP_PAGES = /^\/(app(\/.*)?|signin|signup|forgot|reset|verify|guardian)$/;
const ALLOW = new Set(SHELL);

function cacheable(request, url) {
  if (request.method !== "GET") return false;
  if (url.origin !== self.location.origin) return false;
  if (url.pathname.startsWith("/v1/") || url.pathname.startsWith("/.well-known/")) return false;
  if (request.headers.get("Authorization")) return false;
  return ALLOW.has(url.pathname);
}
function storable(response) {
  if (!response || response.status !== 200 || response.type !== "basic") return false;
  const cc = (response.headers.get("Cache-Control") || "").toLowerCase();
  return !/no-store|private/.test(cc);
}

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SW_VERSION).then((c) => Promise.all(SHELL.map((u) =>
    fetch(u, {cache: "reload"}).then((r) => (storable(r) ? c.put(u, r) : null)).catch(() => null))))
    .then(() => self.skipWaiting()));
});
self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== SW_VERSION)
    .map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "CLEAR") {
    event.waitUntil(caches.keys().then((keys) => Promise.all(keys.map((k) => caches.delete(k)))));
  }
});
self.addEventListener("fetch", (event) => {
  const request = event.request, url = new URL(request.url);
  if (url.origin === self.location.origin && url.pathname.startsWith("/v1/")) return;   // rule 1: hands off
  if (request.method !== "GET") return;
  if (request.mode === "navigate" && url.origin === self.location.origin) {
    const inApp = APP_PAGES.test(url.pathname);
    event.respondWith(fetch(request).then((r) => {
      if (url.pathname === "/app" && storable(r) && !request.headers.get("Authorization")) {
        const copy = r.clone();
        caches.open(SW_VERSION).then((c) => c.put("/app", copy));
      }
      return r;
    }).catch(() => caches.open(SW_VERSION).then((c) => (inApp ? c.match("/app") : Promise.resolve(null)).then((hit) => hit || c.match("/offline.html")))
      .then((hit) => hit || new Response("You are offline.", {status: 503, headers: {"Content-Type": "text/plain"}}))));
    return;
  }
  if (!cacheable(request, url)) return;                    // not ours to touch: the browser handles it
  // network first: a deploy shows at once (a cache-first stylesheet once paired new scripts with old styles);
  // the cached copy is only for when the network is down
  event.respondWith(caches.open(SW_VERSION).then((c) => fetch(request)
    .then((r) => { if (storable(r)) c.put(url.pathname, r.clone()); return r; })
    .catch(() => c.match(url.pathname).then((hit) => hit || Response.error()))));
});
if (typeof module !== "undefined") module.exports = {cacheable, storable, SHELL, SW_VERSION, APP_PAGES};
