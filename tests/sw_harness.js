// Runs web/sw.js in a sandbox with fake caches/fetch and prints one JSON line of observations.
// Used by tests/test_pwa.py. No browser needed.
const fs = require("fs"), vm = require("vm");
const src = fs.readFileSync(process.argv[2], "utf8");
const origin = "https://prepzy.test";
const stores = new Map();                       // cache name -> Map(key -> Response)
const handlers = {};
let network = (req) => Promise.resolve(mkResponse(200, "net:" + req.url));
const fetched = [];
function mkResponse(status, body, headers = {}, type = "basic") {
  return {status, body, type, headers: {get: (k) => headers[k] || headers[k.toLowerCase()] || null},
          clone() { return mkResponse(status, body, headers, type); }};
}
const caches = {
  async open(name) {
    if (!stores.has(name)) stores.set(name, new Map());
    const m = stores.get(name);
    return {put: async (k, r) => { m.set(typeof k === "string" ? k : new URL(k.url).pathname, r); },
            match: async (k) => m.get(typeof k === "string" ? k : new URL(k.url).pathname)};
  },
  async keys() { return [...stores.keys()]; },
  async delete(n) { return stores.delete(n); },
};
const self = {location: {origin}, clients: {claim: async () => {}}, skipWaiting: async () => {},
  addEventListener: (t, f) => { handlers[t] = f; }};
const sandbox = {self, caches, URL, Response: function (b, o) { return mkResponse(o.status, b); },
  fetch: (req, opts) => { const url = typeof req === "string" ? origin + req : req.url; fetched.push(url);
    return network(typeof req === "string" ? {url} : req); }, console, module: {exports: {}}, Promise};
vm.runInNewContext(src, sandbox);

function req(path, {method = "GET", mode = "cors", auth = false, cross = false} = {}) {
  return {method, mode, url: (cross ? "https://other.test" : origin) + path,
          headers: {get: (k) => (k.toLowerCase() === "authorization" && auth ? "Bearer t" : null)}};
}
async function fire(request) {
  let responded = null;
  handlers.fetch({request, respondWith: (p) => { responded = p; }});
  return responded ? await responded : "NOT_HANDLED";
}
const cacheKeys = () => [...stores.values()].flatMap((m) => [...m.keys()]);
(async () => {
  const out = {};
  const waits = [];
  handlers.install({waitUntil: (p) => waits.push(p)});
  await Promise.all(waits);
  out.precached = cacheKeys().sort();
  // 1-4: never cache or answer API traffic, credentials, writes or foreign origins
  const before = cacheKeys().length;
  out.api_get_auth = await fire(req("/v1/me", {auth: true}));
  out.api_get_noauth = await fire(req("/v1/dashboard"));
  out.api_post = await fire(req("/v1/practice/sessions", {method: "POST"}));
  out.api_nav = await fire(req("/v1/me/export", {mode: "navigate"}));
  out.cross_origin = await fire(req("/icons/icon.svg", {cross: true}));
  out.unknown_asset = await fire(req("/secret.json"));
  out.wellknown = await fire(req("/.well-known/assetlinks.json"));
  out.api_added_to_cache = cacheKeys().length - before;
  // 5: an allowlisted asset is served and stored
  network = () => Promise.resolve(mkResponse(200, "icon-bytes"));
  stores.clear();
  out.icon_first = (await fire(req("/icons/icon-192.png"))).body;
  await new Promise((r) => setTimeout(r, 5));
  out.icon_stored = cacheKeys();
  // 6: no-store / private / non-200 / opaque responses are not stored
  stores.clear();
  for (const [label, resp] of [["private", mkResponse(200, "x", {"Cache-Control": "private"})],
      ["nostore", mkResponse(200, "x", {"Cache-Control": "no-store"})], ["404", mkResponse(404, "x")],
      ["opaque", mkResponse(200, "x", {}, "opaque")]]) {
    network = () => Promise.resolve(resp);
    await fire(req("/icons/icon-512.png")); await new Promise((r) => setTimeout(r, 5));
    out["stored_" + label] = cacheKeys().length;
  }
  // 7: offline navigation falls back to the cached shell, then to the offline page, then to a plain 503
  stores.clear();
  network = () => Promise.resolve(mkResponse(200, "shell-html"));
  await fire(req("/app", {mode: "navigate"})); await new Promise((r) => setTimeout(r, 5));
  out.shell_cached = cacheKeys();
  network = () => Promise.reject(new Error("offline"));
  out.offline_nav = (await fire(req("/app?source=pwa", {mode: "navigate"}))).body;
  out.offline_nav_deep = (await fire(req("/app/practice", {mode: "navigate"}))).body;
  stores.clear();
  const c = await caches.open(sandbox.module.exports.SW_VERSION); await c.put("/offline.html", mkResponse(200, "offline-page"));
  out.offline_fallback = (await fire(req("/anything", {mode: "navigate"}))).body;
  stores.clear();
  out.offline_last_resort = (await fire(req("/anything", {mode: "navigate"}))).status;
  // navigation to an API-looking path never gets the shell
  // 8: sign-out wipes every cache
  await caches.open("prepzy-shell-v1"); await caches.open("old-cache");
  const w2 = []; handlers.message({data: {type: "CLEAR"}, waitUntil: (p) => w2.push(p)}); await Promise.all(w2);
  out.after_clear = [...stores.keys()];
  // 9: activate removes stale caches
  stores.clear(); await caches.open("prepzy-shell-v0"); await caches.open(sandbox.module.exports.SW_VERSION);
  const w3 = []; handlers.activate({waitUntil: (p) => w3.push(p)}); await Promise.all(w3);
  out.after_activate = [...stores.keys()];
  out.exports = {cacheable_fn: typeof sandbox.module.exports.cacheable, version: sandbox.module.exports.SW_VERSION};
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
