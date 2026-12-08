// Home: where a student starts every session.
//   0. "Next up": the single most useful thing to do now, one button (baseline → a due mistake → today's set → mock day → check one)
//   1. a door into every section, each with a live number
//   2. today's plan as a short checklist, with how much of today's questions are done
//   3. "stuck on a question?": straight into Find my mistake, typed or as a photo
//   4. the skills worth the most points on this exam, one tap to practise
//   5. progress: days left, this week, streak, practice estimate
"use strict";
import { el, icon, skeleton, errorToast, greeting, daysUntil, fill } from "../ui.js";
import { get } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle, setMistakeCount, go } from "../layout.js";
import { startSession } from "./practice.js";
import { buildPlan, WEEK } from "./plan.js";
import { handoffToAsk } from "./ask.js";

function tile(href, ic, title, value, sub, cls = "") {
  return el("a", { class: "tile2 " + cls, href },
    el("span", { class: "t-ic" }, icon(ic)),
    el("span", { class: "t-txt" }, el("b", {}, title), el("span", {}, sub)),
    value != null ? el("span", { class: "t-v" }, value) : null);
}

function task({ done = false, ic, title, sub, action, tone = "" }) {
  return el("li", { class: "task" + (done ? " done" : "") },
    el("span", { class: "task-ic " + tone }, icon(done ? "check" : ic)),
    el("span", { class: "task-t" }, el("b", {}, title), el("span", {}, sub)),
    action);
}

export async function todayView() {
  setTitle("Home");
  const main = shell(el("div", { class: "stack-lg" }, skeleton(56), el("div", { class: "tiles" }, skeleton(76, 1), skeleton(76, 1), skeleton(76, 1), skeleton(76, 1)),
    el("div", { class: "home-grid" }, skeleton(320), skeleton(320))));
  const cart = state.exam, exam = EXAMS[cart];
  let today = null, dash = null, mistakes = null;
  try {
    [today, dash, mistakes] = await Promise.all([
      get("/v1/journey/today", { cartridge: cart }).catch(() => null),
      get("/v1/dashboard", { cartridge: cart }),
      get("/v1/learning/mistakes", { cartridge: cart }).catch(() => ({ mistakes: [] })),
    ]);
  } catch (e) { errorToast(e); }
  const goal = state.examGoal;
  const testDate = (goal && goal.test_date) || null;
  const days = daysUntil(testDate);
  const plan = buildPlan({ cart, testDate, hoursPerWeek: goal && goal.hours_per_week });
  const open = (mistakes && mistakes.mistakes || []).filter((m) => m.state !== "mastered");
  const due = open.filter((m) => (m.next_step || {}).action !== "wait");
  setMistakeCount(due.length);
  const week = dash && dash.this_week || { answered: 0, correct: 0 };
  const doneToday = (dash && dash.entitlement && dash.entitlement.used_today && dash.entitlement.used_today.practice) || 0;
  const goalToday = plan.questions;
  const pctToday = Math.min(100, Math.round((doneToday / Math.max(1, goalToday)) * 100));
  const dayPlan = WEEK[(new Date().getDay() + 6) % 7];

  /* ------------------------------------------------ 1. doors */
  const tiles = el("nav", { class: "tiles", "aria-label": "Sections" },
    tile("/app/ask", "camera", "Find my mistake", null, "Snap or type your working", "t-hl"),
    tile("/app/practice", "practice", "Practice", week.answered ? String(week.answered) : null, week.answered ? `answered this week` : "Adaptive sets and skills"),
    tile("/app/mocks", "mock", "Mock tests", null, `${exam.format.questions} Q · ${exam.format.minutes} min, real format`),
    tile("/app/mistakes", "mistakes", "Mistakes", (due.length || open.length) ? String(due.length || open.length) : null, due.length ? "to fix now" : open.length ? "in progress" : "Nothing to fix yet", due.length ? "t-bad" : ""),
    tile("/app/plan", "plan", "Study plan", plan.dated ? String(plan.days) : null, plan.dated ? "days to test day" : "Set your test date"));

  /* ------------------------------------------------ 2. today's plan */
  const p = today && today.primary;
  const startBtn = (label, body, primary = true) => {
    const b = el("button", { class: "btn btn-sm " + (primary ? "btn-primary" : ""), type: "button", dataset: { busyLabel: "Starting…" } }, label);
    b.addEventListener("click", () => startSession(b, body));
    return b;
  };
  const tasks = [];
  if (p && p.kind === "diagnostic") {
    tasks.push(task({ ic: "target", tone: "hl", title: "Finish your baseline", sub: "12 questions that find your gaps", action: el("a", { class: "btn btn-sm btn-primary", href: "/app/welcome/diagnostic" }, "Continue") }));
  }
  if (due.length) {
    const m = due[0];
    tasks.push(task({ ic: "mistakes", tone: "bad", title: due.length === 1 ? `Fix: ${m.name || "1 mistake"}` : `Fix ${due.length} mistakes`,
      sub: "Fresh questions that set the same trap", action: el("a", { class: "btn btn-sm btn-primary", href: due.length === 1 && m.id ? `/app/mistakes/${encodeURIComponent(m.id)}` : "/app/mistakes" }, "Fix") }));
  }
  const skill = p && p.detail && p.detail.skill;
  const practiceDone = doneToday >= goalToday;
  tasks.push(task({ done: practiceDone, ic: "bolt", tone: "hl",
    title: practiceDone ? `${goalToday} questions done` : skill ? `Practise ${p.detail.skill_name}` : "A smart practice set",
    sub: practiceDone ? "Today's practice is in. More is a bonus." : `${Math.max(0, goalToday - doneToday)} questions to go · about ${plan.minutes} min`,
    action: startBtn(practiceDone ? "More" : doneToday ? "Continue" : "Start", skill ? { mode: "skill", skill, length: 10 } : { mode: "adaptive", length: 10 }, !due.length && !practiceDone) }));
  if (dayPlan.kind === "mock") tasks.push(task({ ic: "mock", tone: "warn", title: "Timed section", sub: exam.format.parts, action: el("a", { class: "btn btn-sm", href: "/app/mocks" }, "Open") }));
  else if (dayPlan.kind === "fix" && !due.length) tasks.push(task({ ic: "ask", tone: "hl", title: "Check a question you got wrong", sub: "From homework or a past paper", action: el("a", { class: "btn btn-sm", href: "/app/ask" }, "Check") }));
  else if (dayPlan.kind === "rest") tasks.push(task({ ic: "clock", title: "Rest day on your plan", sub: "Light review only, if you want it", action: null }));

  /* ------------------------------------------------ the one thing to do next: the first open task, said plainly */
  let next;
  if (p && p.kind === "diagnostic") next = { kicker: "Next up · 12 questions", title: "Find your level", why: "A short baseline so your plan starts from what you actually know.",
    cta: el("a", { class: "btn btn-mark btn-lg", href: "/app/welcome/diagnostic" }, "Start the baseline", icon("arrow")) };
  else if (due.length) {
    const m = due[0];
    next = { kicker: `Next up · ${due.length} mistake${due.length === 1 ? "" : "s"} to fix`, title: m.name ? `Beat “${m.name}”` : "Fix your open mistakes",
      why: "Fresh questions that set the same trap. Two in a row on your own and it starts to fade.",
      cta: el("a", { class: "btn btn-mark btn-lg", href: m.id ? `/app/mistakes/${encodeURIComponent(m.id)}` : "/app/mistakes" }, "Fix it now", icon("arrow")) };
  } else if (!practiceDone) {
    const b = el("button", { class: "btn btn-mark btn-lg", type: "button", dataset: { busyLabel: "Starting…" } }, doneToday ? "Keep going" : "Start today's set", icon("arrow"));
    b.addEventListener("click", () => startSession(b, skill ? { mode: "skill", skill, length: 10 } : { mode: "adaptive", length: 10 }));
    next = { kicker: `Next up · about ${plan.minutes} min`, title: skill ? `Practise ${p.detail.skill_name}` : "Today's practice set",
      why: skill ? "Picked by your plan: the skill with the most points to win right now." : "Mixed questions at your level, chosen from your answers so far.", cta: b };
  } else if (dayPlan.kind === "mock") next = { kicker: "Next up · timed", title: "A timed section", why: `${exam.format.parts}. Real clock, real format, then review every miss.`,
    cta: el("a", { class: "btn btn-mark btn-lg", href: "/app/mocks" }, "Open mocks", icon("arrow")) };
  else next = { kicker: "Today's practice is done", title: "Check one you got wrong", why: "From homework or a past paper. Write it out and see the exact line that breaks.",
    cta: el("a", { class: "btn btn-mark btn-lg", href: "/app/ask" }, "Find my mistake", icon("arrow")) };
  const nextCard = el("section", { class: "next-up", "aria-label": "Next up" },
    el("div", { class: "nu-main" },
      el("p", { class: "nu-kicker" }, next.kicker),
      el("h2", { class: "nu-title" }, next.title),
      el("p", { class: "nu-why" }, next.why),
      el("div", { class: "nu-cta" }, next.cta, el("a", { class: "nu-alt", href: "/app/plan" }, "See the whole plan"))),
    el("div", { class: "nu-side" },
      el("div", { class: "nu-stat" }, el("b", {}, days != null && days > 0 ? String(days) : "—"), el("span", {}, days != null && days > 0 ? `days to your ${exam.short}` : el("a", { href: "/app/plan" }, "Add your test date"))),
      el("div", { class: "nu-stat" }, el("b", {}, `${doneToday}/${goalToday}`), el("span", {}, "questions today"))));

  const todayCard = el("section", { class: "panel today" },
    el("div", { class: "panel-head" },
      el("div", {}, el("h2", {}, "Today"), el("p", { class: "small muted" }, `${dayPlan.d} · ${dayPlan.t}`)),
      el("a", { href: "/app/plan" }, "Your plan")),
    el("div", { class: "today-meter" },
      el("div", { class: "row-between" }, el("span", {}, el("b", {}, String(doneToday)), ` of ${goalToday} questions`), el("span", { class: "small muted" }, `${pctToday}%`)),
      el("div", { class: "bar hl", role: "progressbar", "aria-valuenow": String(pctToday), "aria-valuemin": "0", "aria-valuemax": "100", "aria-label": "Today's questions" }, el("i", { style: `width:${Math.max(pctToday, 2)}%` }))),
    el("ul", { class: "tasks" }, tasks));

  /* ------------------------------------------------ 3. stuck on a question? */
  const qBox = el("textarea", { class: "input", rows: "2", "aria-label": "Your question", placeholder: `Paste a ${exam.short} question you're stuck on…` });
  const photoIn = el("input", { type: "file", accept: "image/*", hidden: true });
  photoIn.addEventListener("change", () => { const f = photoIn.files[0]; if (!f) return; handoffToAsk({ question: qBox.value.trim(), photo: f }); go("/app/ask"); });
  const askGo = () => { handoffToAsk({ question: qBox.value.trim() }); go("/app/ask"); };
  qBox.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); askGo(); } });
  const stuck = el("section", { class: "panel stuck" },
    el("div", {}, el("h2", { class: "h-sm" }, "Stuck on a question?"),
      el("p", { class: "small muted" }, "Add your working next. Prepzy shows the exact line that goes wrong.")),
    qBox,
    el("div", { class: "row" },
      el("button", { class: "btn btn-primary btn-sm", type: "button", onclick: askGo }, "Next: add my working", icon("arrow")),
      el("button", { class: "btn btn-sm", type: "button", onclick: () => photoIn.click() }, icon("camera"), "Use a photo")),
    photoIn);

  /* ------------------------------------------------ 4. skills worth the most points */
  const worth = (dash && dash.worth_most_points || []).slice(0, 4);
  const skills = worth.length ? el("section", { class: "panel skills-card" },
    el("div", { class: "panel-head" }, el("h2", {}, "Worth the most points"), el("a", { href: "/app/practice" }, "All skills")),
    el("ul", { class: "skills" }, worth.map((s) => {
      const pct = Math.round((s.mastery || 0) * 100);
      return el("li", {},
        el("div", { class: "sk-t" }, el("b", {}, s.name), el("span", {}, `≈ ${s.questions_at_stake.toFixed(1)} questions per test`)),
        el("div", { class: "sk-m" }, el("div", { class: "bar hl" }, el("i", { style: `width:${Math.max(pct, 2)}%` })), el("span", {}, `${pct}%`)),
        startBtn("Practise", { mode: "skill", skill: s.skill, length: 8 }, false));
    })),
    el("p", { class: "tiny muted" }, "Level is a practice estimate from your answers. It firms up as you answer more.")) : null;

  /* ------------------------------------------------ 5. progress */
  const r = dash && dash.readiness;
  const acc = week.answered ? Math.round((week.correct / week.answered) * 100) : null;
  const progress = el("section", { class: "panel prog" },
    el("div", { class: "panel-head" }, el("h2", {}, "Progress")),
    el("dl", { class: "kv" },
      kv("Test day", days == null ? el("a", { href: "/app/plan" }, "Add your date") : days > 0 ? `${days} days` : days === 0 ? "Today" : "Done"),
      kv("Target", goal && goal.target ? String(goal.target) : "—"),
      kv("This week", `${week.answered} answered` + (acc != null ? ` · ${acc}%` : "")),
      kv("Streak", `${dash ? dash.streak_days : 0} day${dash && dash.streak_days === 1 ? "" : "s"}`),
      kv("Practice estimate", r && r.questions_per_test ? `${Math.round(r.expected_correct)} of ${r.questions_per_test}` : "—")),
    r && r.evidence_checks < 20 ? el("p", { class: "tiny muted" }, "The estimate is wide until you've answered 20 questions.") : null);

  fill(main,
    el("div", { class: "page-head" },
      el("div", {},
        el("h1", {}, `${greeting()}${state.firstName ? ", " + state.firstName : ""}`),
        el("p", {}, [exam.name, days != null && days > 0 ? `${days} days to test day` : null, goal && goal.target ? `target ${goal.target}` : null].filter(Boolean).join(" · ")))),
    nextCard,
    tiles,
    el("div", { class: "home-grid" },
      el("div", { class: "stack" }, todayCard, skills),
      el("div", { class: "stack" }, stuck, progress)));
}

function kv(k, v) { return el("div", { class: "kv-r" }, el("dt", {}, k), el("dd", {}, v)); }
