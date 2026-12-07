// The signed-in shell: sidebar (desktop), top bar and tab bar (mobile), exam switcher, banners.
"use strict";
import { el, icon, logo, $, fill } from "./ui.js";
import { state, EXAMS } from "./state.js";
import { patch } from "./api.js";
import { navigate, render } from "./router.js";

const NAV = [
  { href: "/app", label: "Today", ic: "today", match: (p) => p === "/app" || p === "/app/" },
  { href: "/app/practice", label: "Practice", ic: "practice", match: (p) => p.startsWith("/app/practice") || p.startsWith("/app/solve") },
  { href: "/app/mocks", label: "Mock tests", ic: "mock", match: (p) => p.startsWith("/app/mocks") },
  { href: "/app/mistakes", label: "Mistakes", ic: "mistakes", match: (p) => p.startsWith("/app/mistakes") },
];

let openMistakes = 0;
export function setMistakeCount(n) {
  openMistakes = n;
  document.querySelectorAll("[data-mk-badge]").forEach((b) => { b.textContent = n; b.hidden = !n; });
}

function examSelect(cls) {
  const sel = el("select", { class: "select " + cls, "aria-label": "Exam" },
    Object.entries(EXAMS).map(([id, e]) => el("option", { value: id, selected: id === state.exam }, e.name)));
  sel.addEventListener("change", async () => {
    const exam = sel.value;
    localStorage.setItem("pz_exam", exam);
    try { state.me = { ...state.me, ...(await patch("/v1/me", { exam })) }; } catch { /* the local choice still applies */ }
    if (state.me) state.me.exam = exam;
    render();
  });
  return sel;
}

function initials() {
  const n = (state.me && (state.me.name || state.me.email)) || "?";
  return n.trim().split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
}

function banners() {
  const me = state.me || {};
  const out = [];
  if (me.consent && ["none", "pending", "declined", "revoked"].includes(me.consent.state)) {
    out.push(el("div", { class: "banner", role: "note" },
      el("span", {}, "Some features are waiting for your parent or guardian's approval."),
      el("a", { class: "btn btn-sm", href: "/app/settings#guardian", "data-link": true }, "Details")));
  }
  if (me.email && me.email_verified === false && me.has_password && !sessionStorage.getItem("pz_hide_verify")) {
    const b = el("div", { class: "banner", role: "note" },
      el("span", {}, "Confirm your email so you can always get back into your account."),
      el("a", { class: "btn btn-sm", href: "/app/settings#account", "data-link": true }, "Send link"),
      el("button", { class: "btn btn-sm btn-ghost", type: "button", onclick: () => { sessionStorage.setItem("pz_hide_verify", "1"); b.remove(); } }, "Later"));
    out.push(b);
  }
  return out;
}

/** Render a signed-in page. `content` is a node; returns the <main> so pages can fill it later. */
export function shell(content, { narrow = false } = {}) {
  const path = location.pathname;
  const navLinks = NAV.map((n) => el("a", { class: "navlink", href: n.href, "aria-current": n.match(path) ? "page" : null },
    icon(n.ic), el("span", {}, n.label),
    n.ic === "mistakes" ? el("span", { class: "badge", "data-mk-badge": true, hidden: !openMistakes }, String(openMistakes)) : null));
  const me = state.me || {};
  const planChip = state.paid ? null : el("div", { class: "plan-chip" },
    el("b", {}, "Free plan"), el("span", { class: "muted" }, "Unlimited practice and mocks with a prep pass."),
    el("a", { class: "btn btn-sm btn-primary", href: "/app/settings#plan" }, "See passes"));
  const side = el("aside", { class: "side", "aria-label": "Main" },
    logo("/app"),
    el("div", { class: "exam-switch" }, examSelect("")),
    el("nav", { class: "navlist" }, navLinks),
    el("div", { class: "side-foot" }, planChip,
      el("a", { class: "user-btn", href: "/app/settings", "aria-current": path.startsWith("/app/settings") ? "page" : null },
        el("span", { class: "avatar", "aria-hidden": "true" }, initials()),
        el("span", { class: "who" }, el("b", {}, me.name || "Your account"), el("span", {}, me.email || "Settings")))));
  const top = el("header", { class: "topbar" }, logo("/app"), examSelect(""),
    el("a", { href: "/app/settings", "aria-label": "Account and settings" }, el("span", { class: "avatar" }, initials())));
  const tabs = el("nav", { class: "tabbar", "aria-label": "Main" }, NAV.map((n) =>
    el("a", { href: n.href, "aria-current": n.match(path) ? "page" : null }, icon(n.ic), el("span", {}, n.label.replace("Mock tests", "Mocks")),
      n.ic === "mistakes" ? el("span", { class: "badge", "data-mk-badge": true, hidden: !openMistakes }, String(openMistakes)) : null)));
  const main = el("main", { class: "page" + (narrow ? " page-narrow" : ""), id: "main", tabindex: "-1" }, content);
  const root = document.getElementById("root");
  fill(root, el("div", { class: "shell" }, side, el("div", { class: "main" }, top, banners(), main), tabs));
  return main;
}

export function setTitle(t) { document.title = t + " · Prepzy"; }
export function go(path) { return navigate(path); }
export { $ };
