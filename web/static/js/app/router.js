// Tiny History-API router. Routes are patterns like "/app/solve/:cartridge/:item".
"use strict";

const routes = [];
let notFound = null;
let current = null;

export function route(pattern, handler) {
  const keys = [];
  const re = new RegExp("^" + pattern.replace(/\/:(\w+)/g, (_, k) => { keys.push(k); return "/([^/]+)"; }) + "/?$");
  routes.push({ re, keys, handler });
}
export function fallback(handler) { notFound = handler; }

export function navigate(path, { replace = false } = {}) {
  if (path === location.pathname + location.search + location.hash) return render();
  history[replace ? "replaceState" : "pushState"]({}, "", path);
  return render();
}

export async function render() {
  const path = location.pathname;
  for (const r of routes) {
    const m = r.re.exec(path);
    if (!m) continue;
    const params = {};
    r.keys.forEach((k, i) => { params[k] = decodeURIComponent(m[i + 1]); });
    const token = {};
    current = token;
    window.scrollTo(0, 0);
    await r.handler(params, new URLSearchParams(location.search), () => current === token);
    return;
  }
  if (notFound) notFound();
}

export function start() {
  window.addEventListener("popstate", render);
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.target && a.target !== "_self") return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin) return;
    const p = url.pathname;
    const internal = p === "/app" || p.startsWith("/app/") || ["/signin", "/signup", "/forgot", "/reset", "/verify", "/guardian"].includes(p);
    if (!internal) return;
    e.preventDefault();
    if (url.pathname === location.pathname && url.hash && !url.search) { location.hash = url.hash; return; }
    navigate(url.pathname + url.search + url.hash);
  });
  return render();
}
