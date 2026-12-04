/* Home page demo. Replays results stored in #demo-pack (built from the real code-only checker); calls no model and no checker.
   Funnel events go only through window.PrepzyEvents (the consented client), a no-op otherwise, and never with DNT/GPC (docs/63). */
(function () {
  "use strict";
  var root = document.getElementById("try");
  if (!root) return;
  var APP = root.getAttribute("data-app") || "", PACK = null;
  /* The pack is the same file the app validates against (/site/demo_pack.json); it is fetched after the page has painted so the
     first screen stays small. Same-origin static file, no identifiers, no query string. Until it arrives the first example is the
     prerendered one and the buttons wait; if it cannot load the demo says so and nothing else breaks (fail closed). */
  var packUrl = root.getAttribute("data-pack");
  fetch(packUrl, { credentials: "omit", cache: "force-cache" }).then(function (r) { if (!r.ok) throw new Error("pack"); return r.json(); })
    .then(function (p) { PACK = p; start(); })
    .catch(function () { var f = document.getElementById("proof-note"); if (f) f.textContent = "The recorded examples could not load. Reload the page, or check your own working in the app."; Array.prototype.forEach.call(root.querySelectorAll("button"), function (b) { b.disabled = true; }); });
  function start() {
  var rm = matchMedia("(prefers-reduced-motion: reduce)");
  var ICON = {
    valid: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    first_wrong: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    unchecked: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="M7 12h10"/></svg>',
    cannot_prove: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.2 9a3 3 0 1 1 4.6 2.5c-1 .7-1.8 1.2-1.8 2.5"/><circle cx="12" cy="17.5" r=".6" fill="currentColor"/></svg>'
  };
  var WORD = { valid: "checked, it follows", first_wrong: "this is the first line I can prove wrong", unchecked: "not checked", cannot_prove: "I can't prove this line either way" };
  var EXAM = { sat_math: "SAT Math", gre_quant: "GRE Quant", gmat_quant: "GMAT Quant" };
  var S = { exam: "sat_math", sample: null, running: false, guess: false, picked: null };

  function $(s, r) { return (r || document).querySelector(s); }
  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    for (var k in (attrs || {})) { if (k === "text") n.textContent = attrs[k]; else if (k === "class") n.className = attrs[k]; else n.setAttribute(k, attrs[k]); }
    (kids || []).forEach(function (c) { n.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return n;
  }
  function wait(ms) { return new Promise(function (r) { setTimeout(r, rm.matches ? 0 : ms); }); }
  function inExam(e) { return PACK.samples.filter(function (s) { return s.exam === e; }); }
  function byId(id) { return PACK.samples.filter(function (s) { return s.sample_id === id; })[0]; }
  function say(t) { $("#live").textContent = t; }

  /* demo_start / demo_complete: consented client only; honours Do Not Track and Global Privacy Control */
  function track(event, s, outcome) {
    if (navigator.doNotTrack === "1" || navigator.globalPrivacyControl === true) return;
    var c = window.PrepzyEvents;
    if (!c || typeof c.track !== "function") return;
    c.track({ event: event, exam: s.exam, props: { sample: s.sample_id, outcome: outcome || null } });
  }

  /* One stage at a time: result, then (if chosen) a fresh question or the worked steps, then the save panel. The panels swap in the
     same place and the area keeps the height of the tallest one shown, so nothing below the card jumps. The save-and-consent panel
     is only built after "Save this as my first attempt". */
  var PANELS = ["verdict", "twin", "nextbox", "handoff"];
  function show(id, focus) {
    var stg = $("#stage"); stg.classList.add("on");
    PANELS.forEach(function (x) { if (x !== id) { var o = $("#" + x); o.hidden = true; o.classList.remove("show"); } });
    var p = $("#" + id); p.hidden = false; void p.offsetWidth; p.classList.add("show");
    var fit = function () { if (p.hidden) return; S.stageH = Math.max(S.stageH || 0, Math.ceil(stg.getBoundingClientRect().height)); stg.style.minHeight = S.stageH + "px"; };
    fit(); requestAnimationFrame(function () { fit(); requestAnimationFrame(fit); });   /* again once the page has settled (a scrollbar can re-wrap a line) */
    if (focus !== false) p.focus({ preventScroll: true });
    var r = p.getBoundingClientRect(); if (r.top < 0 || r.top > innerHeight * .7) p.scrollIntoView({ block: "nearest", behavior: rm.matches ? "auto" : "smooth" });
  }
  function backRow(extra) {
    var row = el("div", { class: "run-row" }), back = el("button", { class: "btn ghost sm", type: "button", text: "Back to the result" });
    back.addEventListener("click", function () { show("verdict"); });
    row.appendChild(back); (extra || []).forEach(function (b) { row.appendChild(b); }); return row;
  }
  function saveBtn() { var sv = el("button", { class: "btn sm", type: "button", text: "Save this as my first attempt" }); sv.addEventListener("click", save); return sv; }

  function lineNode(w) {
    return el("li", { class: "ln", "data-n": w.n }, [
      el("span", { class: "n", "aria-hidden": "true", text: String(w.n) }),
      el("span", { class: "tx" }, [el("span", { class: "sr", text: "Line " + w.n + ": " }), document.createTextNode(w.text)]),
      el("span", { class: "st", "aria-hidden": "true" }), el("span", { class: "ring", "aria-hidden": "true" })]);
  }
  function reset() {
    S.running = false; S.picked = null;
    var s = S.sample, ol = $("#lines"); ol.textContent = "";
    s.working.forEach(function (w) {
      var li = lineNode(w); li.addEventListener("click", function () { pick(li, w.n); });
      /* UX audit A4 (4 Dec): in guess mode each line is a keyboard button too (Enter or Space picks it) */
      li.addEventListener("keydown", function (e) { if (S.guess && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pick(li, w.n); } });
      ol.appendChild(li);
    });
    markTap();
    /* the "Here it goes wrong." note keeps its space (invisible) on a sample that will show it, so the card does not grow mid-animation */
    var note = $("#note"); note.classList.remove("show"); note.hidden = s.outcome !== "found_error"; note.classList.toggle("reserve", s.outcome === "found_error"); note.textContent = s.outcome === "found_error" ? "Here it goes wrong." : "";
    ["verdict", "twin", "handoff", "nextbox"].forEach(function (x) { var n = $("#" + x); n.hidden = true; n.classList.remove("show"); n.textContent = ""; });
    var stg = $("#stage"); stg.classList.remove("on"); stg.style.minHeight = ""; S.stageH = 0;
    $("#check").hidden = false; $("#check").disabled = false; $("#guess").hidden = false; $("#replay").hidden = true;
  }
  function load(id) {
    var s = S.sample = byId(id);
    $("#q-stem").textContent = s.question.stem;
    var ch = $("#q-choices"); ch.textContent = "";
    if (s.question.choices) { ch.hidden = false; Object.keys(s.question.choices).forEach(function (k) { ch.appendChild(el("li", {}, [el("b", { text: k }), document.createTextNode(s.question.choices[k])])); }); } else ch.hidden = true;
    S.guess = false; $("#guess").setAttribute("aria-pressed", "false"); $("#guess-hint").hidden = true;
    reset(); $("#sample-sel").value = id; say("");
  }
  function setExam(e) {
    S.exam = e;
    Array.prototype.forEach.call($("#exam-seg").children, function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-exam") === e)); });
    var sel = $("#sample-sel"); sel.textContent = "";
    inExam(e).forEach(function (s, i) { sel.appendChild(el("option", { value: s.sample_id, text: (i + 1) + ". " + s.skill })); });
    load(inExam(e)[0].sample_id);
  }
  function markTap() {
    Array.prototype.forEach.call($("#lines").children, function (li) {
      li.classList.toggle("tap", S.guess); li.classList.remove("picked");
      if (S.guess) { li.setAttribute("role", "button"); li.tabIndex = 0; li.setAttribute("aria-pressed", "false"); }
      else { li.removeAttribute("role"); li.removeAttribute("tabindex"); li.removeAttribute("aria-pressed"); }
    });
  }
  function pick(li, n) {
    if (!S.guess || S.running) return;
    S.picked = n; markTap(); li.classList.add("picked"); li.setAttribute("aria-pressed", "true"); say("You picked line " + n + ". Now check.");
  }

  async function run() {
    if (S.running) return; var s = S.sample; S.running = true;
    var picked = S.picked; S.guess = false; markTap(); $("#guess-hint").hidden = true;
    $("#check").disabled = true; $("#check").hidden = true; $("#guess").hidden = true;
    track("demo_start", s);
    var nodes = $("#lines").children, stopped = false, note = $("#note");
    say("Checking " + s.working.length + " lines.");
    for (var i = 0; i < s.working.length; i++) {
      var w = s.working[i], li = nodes[i], st = li.querySelector(".st");
      if (stopped) { li.classList.add("done", "unchecked", "after"); st.innerHTML = ICON.unchecked; continue; }
      li.classList.add("focus"); await wait(520);
      st.innerHTML = ICON[w.verdict]; li.classList.remove("focus"); void li.offsetWidth; li.classList.add("done", w.verdict);
      say("Line " + w.n + ": " + WORD[w.verdict] + ".");
      if (w.verdict === "first_wrong") { await wait(240); note.classList.remove("reserve"); void note.offsetWidth; note.classList.add("show"); stopped = true; await wait(260); }
      else await wait(120);
    }
    finish(picked);
  }
  function finish(picked) {
    var s = S.sample, v = $("#verdict"), fw = s.first_wrong, summary;
    S.running = false; v.className = "verdict"; v.textContent = "";
    var skipped = s.working.filter(function (w) { return w.verdict === "unchecked" || w.verdict === "cannot_prove"; }).length;
    if (s.outcome === "found_error") {
      v.classList.add("err");
      v.appendChild(el("h3", { text: "Line " + fw.line + " is the first line I can prove wrong." }));
      if (picked) v.appendChild(el("p", { text: picked === fw.line ? "You guessed it." : "You picked line " + picked + ". The first line that breaks is line " + fw.line + "." }));
      v.appendChild(el("p", { text: fw.reason }));
      v.appendChild(el("p", { class: "named" }, [el("b", { text: "It should be" }), el("span", { class: "mono", text: fw.correction })]));
      v.appendChild(el("p", { class: "named" }, [el("b", { text: "Mistake pattern" }), el("span", { text: fw.misconception_name || fw.misconception_id })]));
      summary = "Line " + fw.line + " is the first line I can prove wrong. " + fw.reason + " It should be " + fw.correction + ".";
    } else if (s.outcome === "all_correct") {
      v.classList.add("ok");
      v.appendChild(el("h3", { text: "Nothing to fix here." }));
      v.appendChild(el("p", { text: "Every line I could check is right, and your answer matches the key." + (skipped ? " " + skipped + (skipped === 1 ? " line is" : " lines are") + " words or notation I can't re-derive, so I left " + (skipped === 1 ? "it" : "them") + " unchecked instead of guessing." : "") }));
      summary = "Nothing to fix. Every line I could check is right.";
    } else {
      v.classList.add("cant");
      v.appendChild(el("h3", { text: "I can't pin down the line." }));
      v.appendChild(el("p", { text: "Your final answer doesn't match the answer key, so the working is wrong somewhere. But nothing here lets me prove which line went wrong, so I won't circle one. A confident guess could send you hunting in the wrong place." }));
      v.appendChild(el("p", { class: "next-h", text: "What to do next" }));
      var nx = el("div", { class: "run-row next", role: "group", "aria-label": "What to do next" });
      var cmp = el("button", { class: "btn sm", type: "button", text: "Compare with the worked steps" }), sim = el("button", { class: "btn ghost sm", type: "button", text: "Try a similar question" }), ask = el("button", { class: "btn ghost sm", type: "button", text: "Ask Prepzy in the app" });
      cmp.addEventListener("click", worked); sim.addEventListener("click", twin); ask.addEventListener("click", askNote);
      nx.appendChild(cmp); nx.appendChild(sim); nx.appendChild(ask); v.appendChild(nx);
      summary = "I can't pin down the line. The final answer doesn't match the key, but I can't prove which line went wrong, so I won't point at one. You can compare with the worked steps, try a similar question, or ask Prepzy in the app.";
    }
    var row = el("div", { class: "run-row" });
    var tw = el("button", { class: "btn ghost sm", type: "button", text: "Try a fresh question" }), sv = el("button", { class: "btn sm", type: "button", text: "Save this as my first attempt" });
    tw.addEventListener("click", twin); sv.addEventListener("click", save);
    if (s.outcome !== "cannot_prove") row.appendChild(tw);
    row.appendChild(sv); v.appendChild(row);
    show("verdict");
    $("#replay").hidden = false; say(summary); track("demo_complete", s, s.outcome);
  }

  /* "can't pin down the line" next steps: the worked steps beside the student's lines, and what Ask Prepzy does in the app */
  function worked() {
    var s = S.sample, box = $("#nextbox"); box.textContent = "";
    box.appendChild(el("h4", { text: "The worked steps" }));
    box.appendChild(el("p", { class: "fine", text: "Read them beside your lines and look for the first place they differ." }));
    var ol = el("ol", { class: "worked-steps" }); (s.worked || []).forEach(function (t) { ol.appendChild(el("li", { class: "mono", text: t })); });
    box.appendChild(ol); box.appendChild(backRow()); show("nextbox");
  }
  function askNote() {
    var box = $("#nextbox"); box.textContent = "";
    box.appendChild(el("h4", { text: "Ask Prepzy" }));
    box.appendChild(el("p", { text: "In the app you can ask Prepzy about this question in plain words: what the question is asking, what a hint would be, or where your lines differ from the worked steps. It explains; it never decides whether an answer is right. Available once you have an account." }));
    box.appendChild(backRow()); show("nextbox");
  }

  /* the twin's answer key is stored only as a hash of "sample_id|token"; checked here with no network */
  function hex(buf) { return Array.prototype.map.call(new Uint8Array(buf), function (b) { return ("0" + b.toString(16)).slice(-2); }).join(""); }
  function twin() {
    var s = S.sample, t = s.twin, box = $("#twin"); box.textContent = "";
    box.appendChild(el("h4", { text: "A fresh question: same skill, new numbers" }));
    box.appendChild(el("p", { class: "q-stem small", text: t.stem }));
    var res = el("p", { class: "twin-result", role: "status", "aria-live": "polite" }), opts = el("div", { class: "opts", role: "group", "aria-label": "Your answer" });
    function verdict(ans) {
      var token = t.choices ? String(ans).toUpperCase() : String(ans).trim().toLowerCase().replace(/\s+/g, "");
      if (!(window.crypto && crypto.subtle)) { res.textContent = "Your answer is checked in the app."; return; }
      crypto.subtle.digest("SHA-256", new TextEncoder().encode(s.sample_id + "|" + token)).then(function (b) {
        res.textContent = hex(b) === t.key_hash ? "That matches the stored key. In the app a twin only counts once you get a different question right after a delay." : "Not that one. In the app you would get a hint first, then the worked solution, before any answer is shown.";
      });
    }
    if (t.choices) {
      Object.keys(t.choices).forEach(function (k) {
        var b = el("button", { type: "button", "aria-pressed": "false", text: k + "  " + t.choices[k] });
        b.addEventListener("click", function () { Array.prototype.forEach.call(opts.children, function (x) { x.setAttribute("aria-pressed", "false"); }); b.setAttribute("aria-pressed", "true"); verdict(k); });
        opts.appendChild(b);
      });
    } else {
      var inp = el("input", { type: "text", "aria-label": "Your answer", placeholder: "Your answer", autocomplete: "off" }), go = el("button", { class: "btn ghost sm", type: "button", text: "Check" });
      go.addEventListener("click", function () { if (inp.value.trim()) verdict(inp.value); });
      inp.addEventListener("keydown", function (e) { if (e.key === "Enter") go.click(); });
      opts.appendChild(inp); opts.appendChild(go);
    }
    box.appendChild(opts); box.appendChild(res); box.appendChild(el("p", { class: "fine", text: "Demo only: nothing you answer here is saved." }));
    box.appendChild(backRow([saveBtn()])); show("twin");
  }

  /* handoff (contract C2): prepzy.demo.v1, no free text, no identifiers; the tab only, unless the student ticks the box */
  function record() {
    var s = S.sample, fw = s.first_wrong;
    return { sample_id: s.sample_id, exam: s.exam, ran_at: new Date().toISOString(), outcome: s.outcome, first_wrong_line: fw ? fw.line : null, misconception_id: fw ? fw.misconception_id : null };
  }
  function save() {
    var rec = record(), box = $("#handoff"); box.textContent = "";
    try { sessionStorage.setItem("prepzy.demo.v1", JSON.stringify(rec)); } catch (e) {}
    box.appendChild(el("h4", { text: "Saved as your first attempt" }));
    box.appendChild(el("p", { class: "fine", text: "Kept in this tab only: which example, the outcome and the line. None of your own typing, nothing that identifies you." }));
    var cb = el("input", { type: "checkbox", id: "keep" });
    cb.addEventListener("change", function () { try { if (cb.checked) localStorage.setItem("prepzy.demo.v1", JSON.stringify(rec)); else localStorage.removeItem("prepzy.demo.v1"); } catch (e) {} });
    box.appendChild(el("label", { class: "checkbox", for: "keep" }, [cb, el("span", { text: "Also keep it on this device after I close this tab, so it is still here when I sign up. I can delete it any time." })]));
    var row = el("div", { class: "run-row" }), cta = el("a", { class: "btn", href: APP + "/#demo=" + encodeURIComponent(JSON.stringify(rec)), text: "Create your free account" }), no = el("button", { class: "btn ghost sm", type: "button", text: "Forget it" });
    no.addEventListener("click", function () { try { sessionStorage.removeItem("prepzy.demo.v1"); localStorage.removeItem("prepzy.demo.v1"); } catch (e) {} box.textContent = ""; show("verdict"); say("Forgotten. Nothing is kept."); });
    cta.addEventListener("click", function () { document.body.classList.add("leaving"); });
    row.appendChild(cta); row.appendChild(no); box.appendChild(row);
    box.appendChild(el("p", { class: "fine", text: "When you sign up and accept the AI-processing consent, the app records this once as a checked demo attempt. It never counts as your own mastery." }));
    show("handoff", false); say("Saved as your first attempt. Create your free account is next."); cta.focus({ preventScroll: true });
  }

  /* wiring */
  Array.prototype.forEach.call($("#exam-seg").children, function (b) { b.addEventListener("click", function () { if (!S.running) setExam(b.getAttribute("data-exam")); }); });
  $("#sample-sel").addEventListener("change", function (e) { if (!S.running) load(e.target.value); });
  $("#check").addEventListener("click", run);
  $("#replay").addEventListener("click", function () { load(S.sample.sample_id); run(); });
  $("#guess").addEventListener("click", function () {
    if (S.running) return; S.guess = !S.guess; this.setAttribute("aria-pressed", String(S.guess)); $("#guess-hint").hidden = !S.guess; S.picked = null; markTap();
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-sample-kind=cannot_prove]"), function (b) {
    b.addEventListener("click", function () {
      var s = PACK.samples.filter(function (x) { return x.outcome === "cannot_prove"; })[0]; if (!s) return;
      setExam(s.exam); $("#sample-sel").value = s.sample_id; load(s.sample_id); root.scrollIntoView({ behavior: rm.matches ? "auto" : "smooth", block: "start" }); run();
    });
  });
  setExam("sat_math");

  /* story: one card, five stages; the stage nearest the middle of the screen is shown */
  var card = $("#story-card"), steps = Array.prototype.slice.call(document.querySelectorAll(".st-step"));
  if (card && steps.length && "IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { var n = e.target.getAttribute("data-stage"); card.setAttribute("data-stage", n); steps.forEach(function (x) { x.classList.toggle("on", x === e.target); }); } });
    }, { rootMargin: "-40% 0px -50% 0px" });
    steps.forEach(function (s) { io.observe(s); });
  }

  /* price currency: India sees rupees first by default; the visitor can switch to INR or USD. The choice stays on this device. */
  var root = document.documentElement, curBtns = document.querySelectorAll(".cur-btn");
  function setCur(c, save) {
    if (c === "in") root.setAttribute("data-region", "in"); else root.removeAttribute("data-region");
    for (var i = 0; i < curBtns.length; i++) curBtns[i].setAttribute("aria-pressed", String(curBtns[i].getAttribute("data-cur") === c));
    if (save) { try { localStorage.setItem("prepzy_cur", c); } catch (e) {} }
  }
  var cur = "";
  try { cur = localStorage.getItem("prepzy_cur") || ""; } catch (e) {}
  if (cur !== "in" && cur !== "us") {
    try { var tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; cur = /^Asia\/(Kolkata|Calcutta)$/.test(tz) ? "in" : "us"; } catch (e) { cur = "us"; }
  }
  setCur(cur, false);
  for (var ci = 0; ci < curBtns.length; ci++) curBtns[ci].addEventListener("click", function () { setCur(this.getAttribute("data-cur"), true); });

  /* phone-only sticky call to action: hidden while the hero button or the pricing section is on screen */
  var sticky = $("#sticky-cta"), hero = $("#hero-cta");
  if (sticky && "IntersectionObserver" in window) {
    sticky.hidden = false; sticky.classList.add("away");
    /* UX audit A13: while away the bar is inert (no focus, not read out), and it also steps aside at the demo form */
    var vis = {}, upd = function () { var away = !!(vis.hero || vis.pricing || vis.try || vis.demo); sticky.classList.toggle("away", away); sticky.inert = away; };
    var io2 = new IntersectionObserver(function (es) { es.forEach(function (e) { vis[e.target.id === "hero-cta" ? "hero" : e.target.id === "try" ? "try" : e.target.id === "demo" ? "demo" : "pricing"] = e.isIntersecting; }); upd(); });
    io2.observe(hero); var pr = $("#pricing"); if (pr) io2.observe(pr); io2.observe(root); var dm = $("#demo"); if (dm) io2.observe(dm);
    sticky.inert = true;
  }
  }
})();
/* "How it works" video: nothing loads until the reader opens it (preload="none"). On open it plays muted, unless the
   reader asks for reduced motion; then it waits for the play button. It never plays with sound on its own. */
(function () {
  "use strict";
  var box = document.getElementById("hiw-video");
  var v = box && box.querySelector("video");
  if (!v) return;
  box.addEventListener("toggle", function () {
    if (!box.open) { v.pause(); return; }
    if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    v.muted = true;
    var p = v.play();
    if (p && p.catch) p.catch(function () { /* the controls are there; the reader presses play */ });
  });
})();
