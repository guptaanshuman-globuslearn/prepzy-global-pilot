// API client for the student app.
//
// Guardrails (client side; the server enforces its own limits, consent gates and AI budgets):
//  * one place makes requests, always same-origin, always JSON, always with a timeout;
//  * an identical GET already in flight is shared, never sent twice;
//  * a POST/PUT/PATCH/DELETE with the same body can't be sent while the first is still in flight
//    (double clicks and retried taps never double-submit an answer or a payment);
//  * a 401 triggers ONE shared token refresh, then the request is retried once; a second 401 signs out;
//  * errors come back as ApiError with a status, a machine code and a message a student can read.
"use strict";

const RT_KEY = "pz_rt";          // refresh token: survives a reload (rotated on every refresh)
const AT_KEY = "pz_at";          // access token: this tab only
const TIMEOUT_MS = 20000;

export class ApiError extends Error {
  constructor(status, code, message, detail) {
    super(message);
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

let accessToken = sessionStorage.getItem(AT_KEY) || null;
let refreshing = null;
const inflight = new Map();
const listeners = new Set();

export const auth = {
  get signedIn() { return Boolean(accessToken || localStorage.getItem(RT_KEY)); },
  set(tokens) {
    accessToken = tokens.token || null;
    if (accessToken) sessionStorage.setItem(AT_KEY, accessToken); else sessionStorage.removeItem(AT_KEY);
    if (tokens.refresh_token) localStorage.setItem(RT_KEY, tokens.refresh_token);
  },
  clear() {
    accessToken = null;
    sessionStorage.removeItem(AT_KEY);
    localStorage.removeItem(RT_KEY);
    inflight.clear();
  },
  onSignedOut(fn) { listeners.add(fn); return () => listeners.delete(fn); },
  refreshToken() { return localStorage.getItem(RT_KEY); },
};

function friendly(status, body) {
  const msg = (body && (body.message || (typeof body.detail === "string" ? body.detail : null))) || null;
  if (status === 0) return "You seem to be offline. Check your connection and try again.";
  if (status === 429) return msg || "That's a lot of requests in a short time. Wait a moment and try again.";
  if (status === 402) return msg || "You've used today's free allowance for this. Upgrade for more, or come back tomorrow.";
  if (status >= 500) return "Something went wrong on our side. Please try again.";
  if (msg) return msg.charAt(0).toUpperCase() + msg.slice(1);
  return "That didn't work. Please try again.";
}

async function raw(method, path, { body, query, auth: useAuth = true, signal, timeout = TIMEOUT_MS } = {}) {
  const url = new URL(path, location.origin);
  if (url.origin !== location.origin) throw new ApiError(0, "blocked", "Blocked a request to another site.");
  if (query) for (const [k, v] of Object.entries(query)) if (v != null && v !== "") url.searchParams.set(k, v);
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (useAuth && accessToken) headers.Authorization = "Bearer " + accessToken;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeout);
  if (signal) signal.addEventListener("abort", () => ctl.abort(), { once: true });
  let res;
  try {
    res = await fetch(url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin", cache: "no-store", signal: ctl.signal });
  } catch (e) {
    throw new ApiError(0, ctl.signal.aborted ? "timeout" : "offline",
      ctl.signal.aborted ? "This is taking too long. Please try again." : friendly(0));
  } finally {
    clearTimeout(timer);
  }
  let data = null;
  const text = await res.text();
  if (text) { try { data = JSON.parse(text); } catch { data = null; } }
  if (!res.ok) throw new ApiError(res.status, (data && data.code) || "http_" + res.status, friendly(res.status, data), data);
  return data;
}

async function refresh() {
  const rt = localStorage.getItem(RT_KEY);
  if (!rt) return false;
  if (!refreshing) {
    refreshing = raw("POST", "/v1/auth/refresh", { body: { refresh_token: rt }, auth: false })
      .then((t) => { auth.set(t); return true; })
      .catch((e) => { if (e.status === 401 || e.status === 400 || e.status === 403) auth.clear(); return false; })
      .finally(() => { refreshing = null; });
  }
  return refreshing;
}

async function withAuth(method, path, opts) {
  if (!accessToken && localStorage.getItem(RT_KEY)) await refresh();
  try {
    return await raw(method, path, opts);
  } catch (e) {
    if (e.status === 401 && opts.auth !== false && localStorage.getItem(RT_KEY)) {
      if (await refresh()) return raw(method, path, opts);
    }
    if (e.status === 401 && opts.auth !== false) {
      auth.clear();
      listeners.forEach((fn) => fn());
    }
    throw e;
  }
}

export function api(path, opts = {}) {
  const method = (opts.method || (opts.body !== undefined ? "POST" : "GET")).toUpperCase();
  const key = method + " " + path + "?" + JSON.stringify(opts.query || {}) + "#" + JSON.stringify(opts.body ?? null);
  if (inflight.has(key)) return inflight.get(key);
  const p = withAuth(method, path, opts).finally(() => inflight.delete(key));
  inflight.set(key, p);
  return p;
}

export const get = (path, query, opts = {}) => api(path, { ...opts, method: "GET", query });
export const post = (path, body = {}, opts = {}) => api(path, { ...opts, method: "POST", body });
export const put = (path, body = {}, opts = {}) => api(path, { ...opts, method: "PUT", body });
export const patch = (path, body = {}, opts = {}) => api(path, { ...opts, method: "PATCH", body });

/** Multipart upload (photos). Same origin, same auth and one-refresh rule as api(); a longer timeout,
 *  because reading handwriting takes a few seconds. Never deduplicated: each call is a deliberate tap. */
export async function upload(path, form, { timeout = 90000 } = {}) {
  const send = async () => {
    const url = new URL(path, location.origin);
    if (url.origin !== location.origin) throw new ApiError(0, "blocked", "Blocked a request to another site.");
    const headers = { Accept: "application/json" };
    if (accessToken) headers.Authorization = "Bearer " + accessToken;
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), timeout);
    let res;
    try {
      res = await fetch(url, { method: "POST", headers, body: form, credentials: "same-origin", cache: "no-store", signal: ctl.signal });
    } catch {
      throw new ApiError(0, ctl.signal.aborted ? "timeout" : "offline",
        ctl.signal.aborted ? "Reading the photo is taking too long. Please try again." : friendly(0));
    } finally { clearTimeout(timer); }
    const text = await res.text();
    let data = null;
    if (text) { try { data = JSON.parse(text); } catch { data = null; } }
    if (!res.ok) throw new ApiError(res.status, (data && data.code) || "http_" + res.status, friendly(res.status, data), data);
    return data;
  };
  if (!accessToken && localStorage.getItem(RT_KEY)) await refresh();
  try { return await send(); } catch (e) {
    if (e.status === 401 && localStorage.getItem(RT_KEY) && await refresh()) return send();
    if (e.status === 401) { auth.clear(); listeners.forEach((fn) => fn()); }
    throw e;
  }
}
