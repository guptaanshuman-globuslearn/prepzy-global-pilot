// Landing page behaviour: translucent nav state, mobile menu, the hero check animation, the
// "spot the wrong line" demo, scroll reveals and the price currency toggle.
// No network calls: the demo examples below were recorded from the real checker
// (POST /v1/check on the same questions and working; verdict, line and evidence copied verbatim).
"use strict";

const DEMOS = {
  sat: {
    exam: "SAT Math · Linear equations",
    question: "If 3x + 5 = 20, what is the value of x?",
    choices: { A: "3", B: "5", C: "25/3", D: "15" },
    lines: ["3x + 5 = 20", "3x = 20 + 5", "x = 25/3", "Answer: C"],
    wrong: 2,
    reason: "5 was added to 20 instead of subtracted when it moved across the = sign.",
    evidence: "x = 5 makes the line before true, but not this line.",
    fix: "3x = 20 − 5 = 15, so x = 5 (B).",
    pattern: "Moved a term across = without changing its sign",
  },
  gre: {
    exam: "GRE Quant · Percents",
    question: "A tank was 45 percent full of dye. After 6 quarts of dye were added, it was 60 percent full. What is the capacity of the tank, in quarts?",
    choices: { A: "40/3", B: "15", C: "40/7", D: "10", E: "40" },
    lines: ["0.45t + 6 = 0.60t", "6 = 0.15t", "t = 6 × 0.15", "t = 0.9"],
    wrong: 3,
    reason: "Line 3 does not follow from the line before it.",
    evidence: "t = 40 makes the line before true, but not this line.",
    fix: "Divide, don't multiply: t = 6 ÷ 0.15 = 40 (E).",
    pattern: null,   // the checker proved the line wrong but named no pattern for this one
  },
  gmat: {
    exam: "GMAT Quant · Averages",
    question: "The average of 5 numbers is 18. If the number 30 is removed, what is the average of the remaining 4 numbers?",
    choices: { A: "12", B: "15", C: "16", D: "17", E: "18" },
    lines: ["sum = 5 × 18 = 90", "sum = 90 − 30 = 60", "a = 60/5 = 12", "Answer: A"],
    wrong: 3,
    reason: "After removing one number there are 4 numbers left, so divide by 4, not 5.",
    evidence: "This line is not true for the answer (a = 15).",
    fix: "a = 60 ÷ 4 = 15 (B).",
    pattern: "Used the wrong count to rebuild the total from the mean",
  },
};

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat()) if (k != null) n.append(k.nodeType ? k : document.createTextNode(String(k)));
  return n;
}

/* ---------------------------------------------------------------- nav */
function nav() {
  const bar = $(".nav");
  const onScroll = () => bar.classList.toggle("scrolled", window.scrollY > 8);
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });
  const toggle = $(".nav-toggle"), menu = $("#mobile-menu");
  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    menu.hidden = !open;
  });
  menu.addEventListener("click", (e) => {
    if (e.target.closest("a")) { toggle.setAttribute("aria-expanded", "false"); menu.hidden = true; }
  });
}

/* ---------------------------------------------------------------- hero animation */
function hero() {
  const sheet = $("#hero-sheet"), status = $("#hero-status");
  const lines = $$(".sheet-lines li", sheet);
  const finish = () => {
    lines.forEach((l) => { l.classList.add("in"); $(".tick", l).classList.add("show"); });
    sheet.classList.add("done");
    status.lastChild.textContent = "First wrong step found";
  };
  if (reduced) return finish();
  sheet.classList.add("anim");
  let t = 500;
  lines.forEach((l) => { setTimeout(() => l.classList.add("in"), t); t += 420; });
  t += 250;
  lines.forEach((l) => { setTimeout(() => $(".tick", l).classList.add("show"), t); t += 330; });
  setTimeout(finish, t + 150);
}

/* ---------------------------------------------------------------- demo */
function renderDemo(key) {
  const d = DEMOS[key], box = $("#demo");
  box.replaceChildren();
  let picked = null;
  const list = el("ol", { class: "demo-lines" });
  const result = el("div", { "aria-live": "polite" });
  const reveal = () => {
    $$(".demo-line", list).forEach((b, i) => {
      const n = i + 1;
      b.disabled = true;
      b.classList.add(n < d.wrong ? "ok" : n === d.wrong ? "wrong" : "after");
      $(".tag", b).textContent = n < d.wrong ? "Proven" : n === d.wrong ? "First wrong step" : "";
    });
    const right = picked === d.wrong;
    result.replaceChildren(el("div", { class: "demo-result" },
      el("p", { class: "score " + (picked == null ? "" : right ? "yes" : "no") },
        picked == null ? `Line ${d.wrong} is the first wrong step.`
          : right ? `You found it. Line ${d.wrong} is the first wrong step.`
            : `Close, but the first wrong step is line ${d.wrong}.`),
      el("p", {}, d.reason),
      el("p", { class: "ev" }, "Checker's evidence: " + d.evidence),
      el("p", {}, el("b", {}, "Fix: "), d.fix),
      el("div", { class: "demo-actions" },
        d.pattern ? el("span", { class: "pill pill-hl" }, "Pattern: " + d.pattern) : null,
        el("a", { class: "btn btn-primary btn-sm", href: "/signup" }, "Check my own working"),
        el("button", { class: "btn btn-sm", type: "button", onclick: () => renderDemo(key) }, "Try again"))));
  };
  d.lines.forEach((text, i) => {
    const btn = el("button", { class: "demo-line", type: "button", "aria-label": `Line ${i + 1}: ${text}. Choose as the wrong line` },
      el("span", { class: "ln" }, String(i + 1)), el("span", {}, text), el("span", { class: "tag" }));
    btn.addEventListener("click", () => { picked = i + 1; btn.classList.add("picked"); reveal(); });
    list.append(el("li", {}, btn));
  });
  box.append(
    el("span", { class: "pill" }, d.exam),
    el("p", { class: "demo-q" }, d.question),
    el("div", { class: "demo-choices" }, Object.entries(d.choices).map(([k, v]) => el("span", {}, el("b", {}, k), v))),
    el("p", { class: "demo-hint" }, "A student's working. Which line is the first one that's wrong?"),
    list,
    result,
    el("div", {}, el("button", { class: "linkbtn small", type: "button", onclick: () => { picked = null; reveal(); } }, "Just show me")));
}

function demo() {
  const tabs = $$("[data-demo]");
  tabs.forEach((t) => t.addEventListener("click", () => {
    tabs.forEach((x) => x.setAttribute("aria-selected", String(x === t)));
    renderDemo(t.dataset.demo);
  }));
  // arrow keys move between tabs (WAI-ARIA tabs pattern)
  $(".seg").addEventListener("keydown", (e) => {
    if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    const i = tabs.indexOf(document.activeElement);
    if (i < 0) return;
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    next.focus(); next.click();
  });
  renderDemo("sat");
}

/* ---------------------------------------------------------------- reveal + currency */
function reveals() {
  // only what starts below the fold fades in; anything already on screen is never hidden
  const targets = $$(".sec-head, .feat-copy, .feat-art, .step, .duo .card, .exam, .plan, .compare, .big-copy, .demo, .final-in")
    .filter((t) => t.getBoundingClientRect().top > window.innerHeight);
  if (reduced || !("IntersectionObserver" in window)) return;
  targets.forEach((t) => t.classList.add("reveal"));
  window.addEventListener("beforeprint", () => targets.forEach((t) => t.classList.add("in")));
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
  }, { rootMargin: "0px 0px -8% 0px" });
  targets.forEach((t, i) => { t.style.transitionDelay = `${(i % 5) * 60}ms`; io.observe(t); });
}

function currency() {
  const btn = $("#cur-toggle");
  let usd = false;
  const guessUSD = !/^(en-IN|hi|bn|ta|te|mr|gu|kn|ml|pa)/i.test(navigator.language || "") &&
    !/Asia\/(Kolkata|Calcutta)/.test(Intl.DateTimeFormat().resolvedOptions().timeZone || "");
  const set = (v) => {
    usd = v;
    $$("[data-price-inr]").forEach((n) => { n.textContent = usd ? n.dataset.priceUsd : n.dataset.priceInr; });
    const free = $(".plan .amt:not([data-price-inr])");
    if (free) free.textContent = usd ? "$0" : "₹0";
    btn.textContent = usd ? "Show INR" : "Show USD";
  };
  btn.addEventListener("click", () => set(!usd));
  set(guessUSD);
}

// Links in emails sent before the app moved to /app used "/#verify/<token>" and friends: forward them.
(function legacyLinks() {
  const m = /^#(verify|reset|guardian|sso|sso-error)\/(.+)$/.exec(location.hash);
  if (!m) return;
  const to = m[1] === "sso" || m[1] === "sso-error" ? "/signin#" + m[1] + "/" + m[2] : "/" + m[1] + "#" + m[2];
  location.replace(to);
})();

document.addEventListener("DOMContentLoaded", () => {
  const yr = $("#yr"); if (yr) yr.textContent = String(new Date().getFullYear());
  nav(); hero(); demo(); reveals(); currency();
  // already signed in on this device: the nav leads straight back into the app
  if (localStorage.getItem("pz_rt")) {
    document.querySelectorAll('a[href="/signin"]').forEach((a) => { a.textContent = "Open the app"; a.href = "/app"; });
    document.querySelectorAll('.nav-cta .btn-primary, .mobile-menu-cta .btn-primary').forEach((a) => { a.textContent = "Continue learning"; a.href = "/app"; });
  }
});
