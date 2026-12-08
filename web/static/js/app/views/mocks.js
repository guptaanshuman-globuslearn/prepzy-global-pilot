// Mock tests: the exam's real format and timing, answers revealed only at the end (as on test day),
// then a results page where every miss links to the step-by-step solver.
"use strict";
import { el, icon, skeleton, busy, errorToast, dialog, questionBlock, answerInput, prettyMath, solutionDetails, fmtDate, answerKeys, fill } from "../ui.js";
import { get, post } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle } from "../layout.js";
import { navigate } from "../router.js";
import { handoffToAsk } from "./ask.js";
import { sheet, toolbar, strokesToFile } from "../pad.js";

// scratch work per mock question, kept in this tab only (vectors, small): it never leaves the device unless the
// student sends a question's scratch work to Find my mistake from the results
const scratchKey = (mid) => `pz_scratch:${mid}`;
function scratchAll(mid) { try { return JSON.parse(sessionStorage.getItem(scratchKey(mid)) || "{}"); } catch { return {}; } }
function scratchSave(mid, qid, strokes) {
  const all = scratchAll(mid);
  if (strokes.length) all[qid] = strokes.map((st) => ({ ...st, p: st.p.map(([x, y, pr]) => [Math.round(x), Math.round(y), pr]) }));
  else delete all[qid];
  try { sessionStorage.setItem(scratchKey(mid), JSON.stringify(all)); } catch { /* full: scratch is a convenience */ }
}

export async function mocksHome() {
  setTitle("Mock tests");
  const main = shell(el("div", { class: "stack" }, skeleton(200), skeleton(120)));
  const cart = state.exam, exam = EXAMS[cart];
  let formats = {}, history = [];
  try {
    [formats, history] = await Promise.all([get("/v1/mocks/formats"), get("/v1/history").catch(() => [])]);
  } catch (e) { errorToast(e); }
  const fmt = formats[cart] || [];
  const totalQ = fmt.reduce((a, f) => a + f.questions, 0), totalMin = fmt.reduce((a, f) => a + f.minutes, 0);
  const extra = el("select", { class: "select", id: "extra", "aria-describedby": "extra-h" },
    el("option", { value: "1" }, "Standard time"), el("option", { value: "1.25" }, "Time and a quarter (+25%)"),
    el("option", { value: "1.5" }, "Time and a half (+50%)"), el("option", { value: "2" }, "Double time (+100%)"));
  const start = el("button", { class: "btn btn-hl btn-lg", type: "button", dataset: { busyLabel: "Building your test…" } }, icon("clock"), "Start the mock");
  start.addEventListener("click", async () => {
    const ok = await dialog({ title: `Start a ${exam.short} mock?`, body: `${totalQ} questions, ${Math.round(totalMin * Number(extra.value))} minutes. The clock starts now and answers are shown at the end, like the real test. Find a quiet spot.`, confirm: "Start now" });
    if (!ok) return;
    busy(start, async () => {
      try {
        const m = await api_newMock(cart, extra.value);
        navigate(`/app/mocks/${encodeURIComponent(m.id)}`);
      } catch (e) { errorToast(e); }
    });
  });
  const mine = (history || []).filter((h) => h.cartridge === cart && h.kind === "mock");
  fill(main, 
    el("div", { class: "page-head" }, el("div", {}, el("h1", {}, "Mock tests"), el("p", {}, `${exam.long} · real format, real timing, answers at the end.`))),
    el("section", { class: "next-card" },
      el("span", { class: "k" }, exam.name + " mock"),
      el("h2", {}, `${totalQ} questions · ${totalMin} minutes`),
      el("div", { class: "meta" }, fmt.map((f) => el("span", { class: "pill" }, `${f.name}: ${f.questions} Q in ${f.minutes} min${f.adaptive ? " · adaptive" : ""}`))),
      el("p", {}, fmt[0] && fmt[0].coverage ? fmt[0].coverage + " The score is a practice estimate with a range, not an official score." : "The score is a practice estimate with a range, not an official score."),
      el("div", { class: "row" }, el("div", { class: "field", style: null }, el("label", { for: "extra", class: "sr-only" }, "Timing"), extra), start),
      el("p", { class: "tiny", id: "extra-h" }, "Approved for extra time on test day? Practise with the same timing.")),
    el("section", { class: "panel" },
      el("div", { class: "panel-head" }, el("h2", {}, "Your mocks")),
      mine.length ? el("ul", { class: "plan-list" }, mine.map((h) => el("li", {},
        el("a", { class: "plan-item", href: h.finished ? `/app/mocks/${encodeURIComponent(h.id)}/results` : `/app/mocks/${encodeURIComponent(h.id)}` },
          el("span", { class: "ic " + (h.finished ? "ok" : "hl") }, icon(h.finished ? "chart" : "clock")),
          el("span", { class: "txt" }, el("b", {}, h.finished ? (h.answered ? `${h.right} right of ${h.answered} answered` : "Results") : "Unfinished: resume"),
            el("span", {}, (h.finished ? "Taken " + fmtDate(h.finished) : "Started " + fmtDate(h.created)) + (h.finished ? " · review every question" : ""))),
          el("span", { class: "go" }, icon("arrow")))))) : el("p", { class: "muted" }, "No mocks yet. Take one early: it shows you where the points are.")),
    el("section", { class: "panel" },
      el("div", { class: "panel-head" }, el("h2", {}, "How a mock feeds the rest of Prepzy")),
      el("ol", { class: "feeds" },
        el("li", {}, el("b", {}, "Every miss becomes a mistake"), el("span", {}, "It lands in your mistake library, named and with fresh questions to beat it.")),
        el("li", {}, el("b", {}, "Your plan re-ranks"), el("span", {}, "Skills you missed in your last two mocks move up your study plan, with the count shown as the reason.")),
        el("li", {}, el("b", {}, "Any question can be checked line by line"), el("span", {}, "From the results, send a missed question to Find my mistake and see which step went wrong.")))));
}

function api_newMock(cart, extra) {
  return post(`/v1/mocks?cartridge=${encodeURIComponent(cart)}&extra_time=${encodeURIComponent(extra)}`, {});
}

/* ---------------------------------------------------------------- the player */
const fmtClock = (s) => { s = Math.max(0, Math.floor(s)); const m = Math.floor(s / 60); return `${m}:${String(s % 60).padStart(2, "0")}`; };

export async function mockPlayer({ id }, q, alive) {
  setTitle("Mock test");
  const root = document.getElementById("root");
  fill(root, el("div", { class: "boot" }, el("div", { class: "skel", style: null })));
  let view, timerId = null, cur = 0, deadline = 0;
  const answers = {}, flags = new Set();
  const saveQueue = new Map();
  let calcOpen = false, reviewing = false, scratchOpen = false, pad = null, calcExpr = "";
  // On a narrow screen the calculator and the scratch pad share one spot, so opening one closes the other.
  const narrow = () => !window.matchMedia("(min-width:1100px)").matches;
  const isAnswered = (itemId) => answers[itemId] != null && answers[itemId] !== "" && !(Array.isArray(answers[itemId]) && !answers[itemId].length);

  async function load() {
    try { view = await get(`/v1/mocks/${encodeURIComponent(id)}`); } catch (e) {
      fill(root, el("div", { class: "page" }, el("div", { class: "alert alert-bad" }, e.message), el("a", { class: "btn", href: "/app/mocks" }, "Back to mocks")));
      return;
    }
    if (!alive()) return;
    if (view.finished) return navigate(`/app/mocks/${encodeURIComponent(id)}/results`, { replace: true });
    if (view.on_break) return breakScreen();
    const sec = view.section;
    Object.assign(answers, sec.answers || {});
    (sec.flags || []).forEach((f) => flags.add(f));
    deadline = Date.now() + (sec.time_left ?? 0) * 1000;
    if (sec.nav === "sequential") cur = Math.max(0, (sec.items || []).length - 1);
    else if (cur >= (sec.items || []).length) cur = 0;
    draw();
    tick();
  }

  function tick() {
    clearInterval(timerId);
    timerId = setInterval(() => {
      if (!document.body.contains(root.firstChild) || !alive()) return clearInterval(timerId);
      const left = (deadline - Date.now()) / 1000;
      const t = document.getElementById("mock-timer");
      if (t) { t.textContent = fmtClock(left); t.classList.toggle("low", left < 300); }
      if (left <= 0) { clearInterval(timerId); submitSection(true); }
    }, 500);
  }

  // answers are saved after a short pause in typing, never on every keystroke; flush() sends what's pending
  const pending = new Map();
  function queueSave(itemId, response) {
    answers[itemId] = response;
    const prev = pending.get(itemId);
    if (prev) clearTimeout(prev.t);
    pending.set(itemId, { v: response, t: setTimeout(() => { pending.delete(itemId); saveAnswer(itemId, response); }, 600) });
  }
  function flush() {
    for (const [itemId, p] of pending) { clearTimeout(p.t); saveAnswer(itemId, p.v); }
    pending.clear();
  }

  async function saveAnswer(itemId, response) {
    answers[itemId] = response;
    const p = post(`/v1/mocks/${encodeURIComponent(id)}/answer`, { item_id: itemId, response, flag: flags.has(itemId) || null }).catch(errorToast);
    saveQueue.set(itemId, p);
    return p;
  }

  function calculator() {
    const screen = el("div", { class: "calc-screen", "aria-live": "polite" }, calcExpr || "0");
    const show = (v) => { screen.textContent = v || "0"; };
    const keys = ["7", "8", "9", "÷", "4", "5", "6", "×", "1", "2", "3", "−", "0", ".", "(", "+", ")", "C", "⌫", "="];
    return el("div", { class: "drawer calc", role: "dialog", "aria-label": "Calculator" },
      el("div", { class: "row-between" }, el("b", {}, "Calculator"), el("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: () => { calcOpen = false; draw(); } }, "Close")),
      screen,
      el("div", { class: "calc-keys" }, keys.map((k) => el("button", { type: "button", class: "×÷−+".includes(k) ? "op" : k === "=" ? "eq" : "",
        onclick: () => {
          if (k === "C") calcExpr = ""; else if (k === "⌫") calcExpr = calcExpr.slice(0, -1);
          else if (k === "=") { const v = calc(calcExpr); calcExpr = v == null ? "" : String(v); show(v == null ? "Error" : calcExpr); return; }
          else calcExpr += k;
          show(calcExpr);
        } }, k))));
  }

  function draw() {
    const sec = view.section, items = sec.items || [], it = items[cur];
    const seq = sec.nav === "sequential";
    const reviewPhase = sec.phase === "review";
    const input = it ? answerInput(it) : null;
    if (input && answers[it.id] != null) input.set(answers[it.id]);
    if (input) input.onChange(() => { if (!seq) queueSave(it.id, input.value()); });
    const flagBtn = it ? el("button", { class: "btn btn-sm flag-btn", type: "button", "aria-pressed": String(flags.has(it.id)), onclick: () => {
      flags.has(it.id) ? flags.delete(it.id) : flags.add(it.id);
      post(`/v1/mocks/${encodeURIComponent(id)}/answer`, { item_id: it.id, response: answers[it.id] ?? null, flag: flags.has(it.id) }).catch(errorToast);
      draw();
    } }, icon("flag"), flags.has(it.id) ? "Flagged" : "Flag for review") : null;

    const nAns = items.filter((x) => isAnswered(x.id)).length, nFlag = items.filter((x) => flags.has(x.id)).length;
    const grid = seq && !reviewPhase ? null : el("div", { class: "qgrid", role: "navigation", "aria-label": "Questions" },
      items.map((x, i) => el("button", { type: "button", class: [isAnswered(x.id) ? "ans" : "", i === cur ? "cur" : "", flags.has(x.id) ? "flag" : ""].join(" "),
        "aria-label": `Question ${i + 1}${isAnswered(x.id) ? ", answered" : ", not answered"}${flags.has(x.id) ? ", flagged" : ""}`, "aria-current": i === cur ? "true" : null,
        onclick: () => { flush(); cur = i; reviewing = false; draw(); } }, String(i + 1))));
    const map = grid ? el("aside", { class: "qmap" },
      el("div", { class: "qmap-h" }, el("b", {}, "Question map"), el("span", { class: "small muted" }, `${nAns} of ${items.length} answered`)),
      el("div", { class: "qmap-bar" }, (() => { const i = el("i"); i.style.width = (nAns / Math.max(1, items.length)) * 100 + "%"; return i; })()),
      grid,
      el("ul", { class: "qmap-key small" },
        el("li", {}, el("span", { class: "k ans" }), `Answered (${nAns})`),
        el("li", {}, el("span", { class: "k" }), `Not answered (${items.length - nAns})`),
        el("li", {}, el("span", { class: "k flag" }), `Flagged (${nFlag})`))) : null;
    const status = it ? el("span", { class: "qstatus " + (isAnswered(it.id) ? "ok" : "") }, isAnswered(it.id) ? "Answered" : "Not answered yet") : null;

    const nextBtn = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Saving…" } }, seq && !reviewPhase ? "Confirm and next" : "Next", icon("arrow"));
    nextBtn.addEventListener("click", () => busy(nextBtn, async () => {
      if (seq && !reviewPhase) {
        if (!input || !input.filled()) { errorToast({ message: "Choose an answer first. On the GMAT you can't skip and come back." }); return; }
        await saveAnswer(it.id, input.value());
        if ((sec.answered || 0) + 1 >= sec.n) return submitSection(false, true);
        return load();
      }
      flush();
      if (cur < items.length - 1) { cur++; draw(); } else openReview();
    }));
    const prevBtn = !seq || reviewPhase ? el("button", { class: "btn", type: "button", disabled: cur === 0, onclick: () => { flush(); cur--; draw(); } }, icon("back"), "Back") : null;
    const tools = el("div", { class: "tools" },
      it ? el("button", { class: "btn", type: "button", "aria-expanded": String(scratchOpen), onclick: () => { scratchOpen = !scratchOpen; if (scratchOpen && narrow()) calcOpen = false; draw(); } }, icon("scribble"), "Scratch pad") : null,
      (sec.tools || []).includes("calculator") ? el("button", { class: "btn", type: "button", "aria-expanded": String(calcOpen), onclick: () => { calcOpen = !calcOpen; if (calcOpen && narrow()) scratchOpen = false; draw(); } }, icon("calc"), "Calculator") : null,
      el("button", { class: "btn", type: "button", onclick: () => (seq && !reviewPhase ? submitSection(false) : openReview()) }, seq && !reviewPhase ? "End section" : "Submit section"));

    fill(root, el("div", { class: "exam-ui" + (scratchOpen && it && !reviewing ? " scratch-on" : "") },
      el("header", { class: "exam-bar" },
        el("span", { class: "sec" }, sec.name, el("span", {}, `  ·  ${Math.min(cur + 1, sec.n)} of ${sec.n}`)),
        el("span", { class: "timer", id: "mock-timer", role: "timer", "aria-label": "Time left" }, fmtClock((deadline - Date.now()) / 1000)),
        tools),
      calcOpen ? calculator() : null,
      scratchOpen && it && !reviewing ? scratchDrawer(it) : null,
      el("main", { class: "exam-body" + (map ? " with-map" : ""), id: "main" },
        el("div", { class: "exam-q" },
          reviewPhase ? el("div", { class: "alert alert-info" }, `Review: you can change up to ${sec.edits_left} answer${sec.edits_left === 1 ? "" : "s"}.`) : null,
          sec.calculator_note ? el("p", { class: "small muted" }, sec.calculator_note) : null,
          reviewing ? reviewScreen(items) :
            it ? el("section", { class: "qcard", "aria-label": `Question ${cur + 1}` },
              el("div", { class: "row-between qcard-h" }, el("b", {}, `Question ${cur + 1}`), status),
              questionBlock({ ...it, difficulty: null }, { meta: false }), input.node,
              el("div", { class: "row" }, flagBtn)) : el("p", {}, "No question here.")),
        map),
      reviewing ? null : el("footer", { class: "exam-foot" }, prevBtn || el("span"), nextBtn)));
  }

  function openReview() { flush(); reviewing = true; draw(); }

  // the scratch pad: a sheet of squared paper per question, like the paper you get on test day
  function scratchDrawer(it) {
    if (pad) pad.destroy();
    pad = sheet({ strokes: scratchAll(id)[it.id] || [], height: 900, onChange: (list) => scratchSave(id, it.id, list) });
    return el("aside", { class: "drawer scratch", "aria-label": `Scratch pad for question ${cur + 1}` },
      el("div", { class: "row-between" }, el("b", {}, `Scratch pad · Q${cur + 1}`),
        el("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: () => { scratchOpen = false; draw(); } }, "Close")),
      toolbar(pad, { compact: true }),
      el("div", { class: "scratch-sheet" }, pad.node),
      el("p", { class: "tiny muted" }, "Kept for this question. After the test you can send it to Find my mistake."));
  }

  // the check before submitting: what is unanswered and what was flagged, each one a click away
  function reviewScreen(items) {
    const un = items.map((x, i) => ({ x, i })).filter(({ x }) => !isAnswered(x.id));
    const fl = items.map((x, i) => ({ x, i })).filter(({ x }) => flags.has(x.id));
    const jump = ({ i }) => el("button", { type: "button", class: "jump", onclick: () => { cur = i; reviewing = false; draw(); } }, String(i + 1));
    const submit = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Submitting…" } }, "Submit section");
    submit.addEventListener("click", () => busy(submit, () => submitSection(false, true)));
    return el("section", { class: "qcard review-screen", "aria-label": "Before you submit" },
      el("h2", {}, "Before you submit"),
      el("p", {}, `${items.length - un.length} of ${items.length} answered.` + (un.length ? " A blank answer scores nothing; a guess might." : " Every question has an answer.")),
      un.length ? el("div", { class: "stack" }, el("b", {}, `Not answered (${un.length})`), el("div", { class: "jumps" }, un.map(jump))) : null,
      fl.length ? el("div", { class: "stack" }, el("b", {}, `Flagged for review (${fl.length})`), el("div", { class: "jumps" }, fl.map(jump))) : null,
      el("p", { class: "small muted" }, "Once submitted you can't come back to this section."),
      el("div", { class: "row" }, el("button", { class: "btn", type: "button", onclick: () => { reviewing = false; draw(); } }, icon("back"), "Back to questions"), submit));
  }

  async function submitSection(timeUp, quiet) {
    if (!timeUp && !quiet) {
      const sec = view.section;
      const left = sec.n - Object.keys(answers).filter((k) => answers[k] != null && answers[k] !== "").length;
      const ok = await dialog({ title: "Submit this section?", body: left > 0 && sec.nav !== "sequential" ? `You have ${left} unanswered question${left === 1 ? "" : "s"}. You can't come back to this section.` : "You can't come back to this section.", confirm: "Submit section", cancel: "Keep working" });
      if (!ok) return;
    }
    clearInterval(timerId);
    reviewing = false;
    flush();
    await Promise.allSettled([...saveQueue.values()]);
    try {
      const out = await post(`/v1/mocks/${encodeURIComponent(id)}/submit-section`, {});
      if (out.finished) return navigate(`/app/mocks/${encodeURIComponent(id)}/results`, { replace: true });
      cur = 0;
      load();
    } catch (e) { errorToast(e); tick(); }
  }

  function breakScreen() {
    const go = el("button", { class: "btn btn-mark btn-lg", type: "button", dataset: { busyLabel: "Starting…" } }, "Start the next section");
    go.addEventListener("click", () => busy(go, async () => {
      try { const out = await post(`/v1/mocks/${encodeURIComponent(id)}/start-next`, {}); if (out.finished) return navigate(`/app/mocks/${encodeURIComponent(id)}/results`, { replace: true }); cur = 0; load(); } catch (e) { errorToast(e); }
    }));
    const br = view.break || {};
    const done = br.timed_out ? `Time ran out on ${br.after || "that section"}: your answers are saved.` : `${br.after || "Section"} is submitted.`;
    const nextLine = br.next ? `Next: ${br.next} (section ${(br.index ?? 0) + 1} of ${br.count || 2}).` : "";
    const breakLine = br.scheduled_seconds ? ` The real test gives a ${Math.round(br.scheduled_seconds / 60)}-minute break here.` : "";
    fill(root, el("div", { class: "exam-ui" },
      el("header", { class: "exam-bar" }, el("span", { class: "sec" }, ((EXAMS[view.cartridge] || {}).short || "") + " mock", el("span", {}, "  ·  break")), el("span"), el("span")),
      el("main", { class: "exam-body" },
        el("section", { class: "win" }, el("h3", {}, "Section done. Take a breath."),
          el("p", {}, done + " " + nextLine + breakLine),
          el("p", {}, "The next section's clock starts only when you press start. Stand up, drink some water, then go."),
          el("div", { class: "row" }, go)))));
  }

  load();
}

/** A small, safe calculator: + − × ÷ and brackets. Parsed by hand; nothing is ever evaluated as code. */
function calc(src) {
  const s = src.replace(/×/g, "*").replace(/÷/g, "/").replace(/−/g, "-");
  let i = 0;
  const peek = () => s[i], eat = (c) => (s[i] === c ? (i++, true) : false);
  function num() {
    if (eat("(")) { const v = expr(); if (!eat(")")) throw 0; return v; }
    if (eat("-")) return -num();
    const m = /^\d*\.?\d+/.exec(s.slice(i)); if (!m) throw 0; i += m[0].length; return parseFloat(m[0]);
  }
  function term() { let v = num(); for (;;) { if (eat("*")) v *= num(); else if (eat("/")) { const d = num(); if (d === 0) throw 0; v /= d; } else return v; } }
  function expr() { let v = term(); for (;;) { if (eat("+")) v += term(); else if (eat("-")) v -= term(); else return v; } }
  try { const v = expr(); if (i !== s.length || !isFinite(v)) return null; return Math.round(v * 1e10) / 1e10; } catch { return null; }
}

/* ---------------------------------------------------------------- results */
export async function mockResults({ id }) {
  setTitle("Mock results");
  const main = shell(el("div", { class: "stack" }, skeleton(220), skeleton(160)));
  let r;
  try { r = await get(`/v1/mocks/${encodeURIComponent(id)}/results`); } catch (e) {
    fill(main, el("div", { class: "alert alert-bad" }, e.message)); return;
  }
  const sc = r.score || {};
  const [lo, hi] = sc.scale || [0, 100];
  const pos = (v) => ((v - lo) / (hi - lo || 1)) * 100 + "%";
  const band = el("span", { class: "band" }), pt = el("span", { class: "pt" });
  if (sc.range) { band.style.left = pos(sc.range[0]); band.style.width = `calc(${pos(sc.range[1])} - ${pos(sc.range[0])})`; }
  if (sc.estimate != null) pt.style.left = pos(sc.estimate);
  const right = (r.sections || []).reduce((a, s) => a + s.correct, 0), of = (r.sections || []).reduce((a, s) => a + s.of, 0);
  const isNone = (x) => x.your_answer == null || x.your_answer === "" || (Array.isArray(x.your_answer) && !x.your_answer.length);
  // a blank is not a mistake: only answered-and-wrong questions go to the library and move the plan (coach.py)
  const wrong = (r.review || []).filter((x) => x.correct === false && !x.withdrawn && !isNone(x));
  const cart = r.cartridge;
  const missBy = {};
  wrong.forEach((x) => { missBy[x.skill_name] = (missBy[x.skill_name] || 0) + 1; });
  const weakest = Object.entries(missBy).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([name]) => ({ name }));
  // the API sends [id, {name, count, stage}] pairs
  const patterns = (r.mistake_patterns || []).map((p) => (Array.isArray(p) ? p[1] : p)).filter((p) => p && p.name);
  const timed = (r.review || []).filter((x) => x.seconds);
  const ex = EXAMS[cart];
  const pace = timed.length && ex ? (() => {
    const mine = Math.round(timed.reduce((a, x) => a + x.seconds, 0) / timed.length), test = Math.round((ex.format.minutes * 60) / ex.format.questions);
    return { mine, note: mine > test * 1.1 ? `Slower than the ${test} s the real test allows: practise timed sets.` : mine < test * 0.7 ? `Well inside the ${test} s the real test allows: use spare time to re-check.` : `Close to the ${test} s the real test allows.` };
  })() : null;
  const groups = [
    { id: "all", name: "All", test: () => true },
    { id: "wrong", name: "Wrong", test: (x) => x.correct === false && !isNone(x) },
    { id: "skipped", name: "Skipped", test: (x) => isNone(x) && !x.withdrawn },
    { id: "right", name: "Right", test: (x) => x.correct === true },
  ];
  let show = wrong.length ? "wrong" : "all";
  const filters = el("div", { class: "seg", role: "group", "aria-label": "Show questions" });
  const list = el("div", { class: "stack" });
  const review = (r.review || []).map((x, i) => ({ x, i }));
  const scratch = scratchAll(id);
  function draw() {
    fill(filters, groups.map((g) => el("button", { type: "button", "aria-pressed": String(show === g.id), onclick: () => { show = g.id; draw(); } },
      g.name, el("span", { class: "n" }, String(review.filter(({ x }) => g.test(x)).length)))));
    const g = groups.find((y) => y.id === show);
    const rows = review.filter(({ x }) => g.test(x));
    fill(list, rows.length ? rows.map(({ x, i }) => reviewItem(x, i, cart, scratch)) : el("p", { class: "muted" }, "None here."));
  }
  fill(main, 
    el("a", { class: "back", href: "/app/mocks" }, icon("back"), "Mock tests"),
    el("section", { class: "score-hero" },
      el("span", { class: "pill pill-hl" }, `${EXAMS[cart] ? EXAMS[cart].name : r.exam} · practice estimate`),
      el("div", { class: "big" }, sc.estimate != null ? String(sc.estimate) : `${right}/${of}`),
      sc.range ? el("p", { class: "rng" }, `Likely between ${sc.range[0]} and ${sc.range[1]} on the ${lo}–${hi} section scale. ${right} of ${of} correct.`) : el("p", { class: "rng" }, `${right} of ${of} correct.`),
      sc.range ? el("div", { class: "range", role: "img", "aria-label": `Estimate ${sc.estimate}, range ${sc.range[0]} to ${sc.range[1]}` }, band, pt) : null,
      sc.range ? el("div", { class: "range-labels" }, el("span", {}, String(lo)), el("span", {}, String(hi))) : null,
      el("p", { class: "tiny rng" }, sc.note || "Practice estimate, not an official score.")),
    el("div", { class: "grid-2" },
      el("section", { class: "panel" }, el("div", { class: "panel-head" }, el("h2", {}, "By skill")),
        el("div", { class: "stack" }, (r.skills || []).map((s) => {
          const bar = el("div", { class: "bar " + (s.correct / s.of >= 0.75 ? "ok" : "") }, el("i"));
          bar.firstChild.style.width = Math.max(3, (s.correct / (s.of || 1)) * 100) + "%";
          return el("div", { class: "stack", style: null }, el("div", { class: "row-between small" }, el("b", {}, s.name), el("span", { class: "muted" }, `${s.correct}/${s.of}`)), bar);
        }))),
      el("section", { class: "panel" }, el("div", { class: "panel-head" }, el("h2", {}, "What this mock changed")),
        el("ul", { class: "plan-list" },
          wrong.length ? el("li", {}, el("a", { class: "plan-item", href: "/app/mistakes" }, el("span", { class: "ic bad" }, icon("mistakes")),
            el("span", { class: "txt" }, el("b", {}, `${wrong.length} miss${wrong.length === 1 ? " is" : "es are"} in your mistake library`), el("span", {}, "Each one named, with fresh questions to beat it")), el("span", { class: "go" }, icon("arrow")))) : null,
          weakest.length ? el("li", {}, el("a", { class: "plan-item", href: "/app/plan" }, el("span", { class: "ic hl" }, icon("plan")),
            el("span", { class: "txt" }, el("b", {}, "Your study plan moved"), el("span", {}, `${weakest.map((s) => s.name).join(", ")} now rank higher, with these misses as the reason`)), el("span", { class: "go" }, icon("arrow")))) : null,
          patterns.slice(0, 3).map((m) => el("li", {}, el("div", { class: "plan-item" }, el("span", { class: "ic hl" }, icon("bolt")),
            el("span", { class: "txt" }, el("b", {}, m.name), el("span", {}, m.count > 1 ? `${m.count} times in this mock` : "Once in this mock"))))),
          !wrong.length && !weakest.length ? el("li", {}, el("div", { class: "plan-item" }, el("span", { class: "ic ok" }, icon("check")),
            el("span", { class: "txt" }, el("b", {}, "No answered question was wrong"), el("span", {}, "Blank answers score nothing on the real test, so answer every one next time")))) : null,
          pace ? el("li", {}, el("div", { class: "plan-item" }, el("span", { class: "ic" }, icon("clock")),
            el("span", { class: "txt" }, el("b", {}, `About ${pace.mine} s a question`), el("span", {}, pace.note)))) : null))),
    el("section", { class: "stack" },
      el("div", { class: "row-between" }, el("h2", {}, "Review every question"), filters),
      list));
  draw();
}

function reviewItem(x, i, cart, scratch) {
  const none = x.your_answer == null || x.your_answer === "" || (Array.isArray(x.your_answer) && !x.your_answer.length);
  const mine = scratch && scratch[x.id];
  const ask = el("button", { class: "btn btn-sm", type: "button" }, icon(mine ? "scribble" : "ask"), mine ? "Check my scratch work" : "Find the wrong step");
  ask.addEventListener("click", async () => {
    const choices = x.choices && Object.keys(x.choices).length ? "\n" + Object.entries(x.choices).map(([k, v]) => `${k}. ${v}`).join("\n") : "";
    const file = mine ? await strokesToFile(mine, `scratch-q${i + 1}.png`) : null;
    handoffToAsk({ question: x.question + choices, pages: file ? [{ file, strokes: mine }] : [] });
    navigate("/app/ask");
  });
  return el("details", { class: "review-item" },
    el("summary", {}, el("span", { class: "n " + (x.correct ? "ok" : none ? "skip" : "bad") }, String(i + 1)),
      el("span", { class: "q1" }, prettyMath(x.question)),
      el("span", { class: "small muted rv-meta" }, [x.skill_name, x.seconds ? `${Math.round(x.seconds)} s` : null, x.flagged ? "flagged" : null].filter(Boolean).join(" · "))),
    el("div", { class: "review-body" },
      questionBlock({ ...x, difficulty: null }, { meta: false }),
      x.choices && Object.keys(x.choices).length ? el("ul", { class: "stack" }, Object.entries(x.choices).map(([k, v]) => {
        const ck = answerKeys(x.correct_answer), mine = [].concat(x.your_answer || []);
        return el("li", { class: "math" + (ck.includes(k) ? " pill-ok" : mine.includes(k) ? " pill-bad" : "") }, el("b", {}, k + ". "), prettyMath(v), ck.includes(k) ? "  ✓" : mine.includes(k) ? "  (your answer)" : "");
      })) : null,
      el("p", {}, el("b", {}, "Your answer: "), none ? "No answer" : String([].concat(x.your_answer).join(", ")), " · ", el("b", {}, "Correct: "), prettyMath(x.correct_answer)),
      x.why ? el("p", { class: "muted" }, prettyMath(x.why)) : null,
      solutionDetails(x.solution, x.faster_method),
      !x.correct && !x.withdrawn ? el("div", { class: "row" },
        el("a", { class: "btn btn-primary btn-sm", href: `/app/solve/${encodeURIComponent(x.cartridge || cart)}/${encodeURIComponent(x.id)}?back=${encodeURIComponent(location.pathname)}` }, icon("pencil"), "Fix it step by step"),
        ask) : null));
}

