// Study plan: works back from the test date to a daily dose of questions, a weekly rhythm and the phases of
// prep. Worked out on the device from the student's goal; no model call, nothing random.
//
// The rules (kept deliberately simple and explainable):
//  * hours: the maths prep a plan aims for (EXAMS[].hours: SAT Math 30, GRE Quant 45, GMAT Quant 45). For scale:
//    College Board / Khan Academy linked ~20 hours of practice to a 115-point average SAT gain (both sections);
//    GMAC reports top GMAT scorers studied 90+ hours for the whole exam.
//  * dose: a daily time from the student's hours per week (6 study days), raised if the date is close.
//    About half of that time is answering, half reviewing what went wrong; questions follow the real exam pace.
//  * phases: Foundation (skills one at a time), Build (mixed sets: interleaving), Peak (timed mocks), Taper.
//  * spacing: every mistake comes back after 1, 3 and 7 days (the notebook schedules it).
"use strict";
import { el, icon, fill, skeleton, fmtDate, daysUntil, errorToast, toast, busy } from "../ui.js";
import { get, put } from "../api.js";
import { state, EXAMS, loadGoal } from "../state.js";
import { shell, setTitle } from "../layout.js";
import { startSession } from "./practice.js";

const TIME_KEY = "pz_study_time";
const DAY = 86400000;

export function buildPlan({ cart, testDate, hoursPerWeek, today = new Date() }) {
  const exam = EXAMS[cart];
  const days = testDate ? Math.max(1, daysUntil(testDate)) : 56;
  const studyDays = Math.max(1, Math.round(days * 6 / 7));
  const own = Math.max(15, Math.round(((hoursPerWeek || 6) * 60) / 6));
  const needed = Math.round((exam.hours * 60) / studyDays);
  const minutes = Math.min(120, Math.max(own, Math.min(needed, 90)));
  const rounded = Math.max(15, Math.round(minutes / 5) * 5);
  const pace = exam.format.minutes / exam.format.questions;            // minutes per question on test day
  const questions = Math.max(6, Math.round((rounded * 0.5) / (pace * 1.15)));
  const phases = [];
  const push = (name, share, focus, mocksPerWeek) => phases.push({ name, share, focus, mocksPerWeek });
  if (days >= 21) {
    push("Foundation", 0.33, "One skill at a time, starting with the ones worth most points. Fix every mistake the same day.", 0);
    push("Build", 0.45, "Mixed sets that switch between topics, so you learn to spot which method a question needs.", 1);
    push("Peak", 0.22, "Full timed sections under real conditions, then a careful review of each one.", 2);
  } else if (days >= 8) {
    push("Build", 0.7, "Mixed sets on your weakest high-value skills, and every open mistake fixed.", 1);
    push("Peak", 0.3, "Timed sections in the real format, then review.", 2);
  } else {
    push("Peak", 1, "Timed sections, your open mistakes and nothing brand new.", 2);
  }
  // lay the phases on the calendar; the last two days are always a taper
  const taper = days > 3 ? 2 : 0;
  let start = 0;
  const span = days - taper;
  phases.forEach((p, i) => {
    const len = i === phases.length - 1 ? span - start : Math.max(1, Math.round(span * p.share));
    p.from = new Date(today.getTime() + start * DAY); p.to = new Date(today.getTime() + (start + len - 1) * DAY); p.days = len;
    start += len;
  });
  if (taper) phases.push({ name: "Taper", focus: "Light review of your notebook and an early night. No new topics, no full mock.", mocksPerWeek: 0,
    from: new Date(today.getTime() + start * DAY), to: new Date(today.getTime() + (days - 1) * DAY), days: taper });
  const mocks = phases.reduce((n, p) => n + Math.round((p.mocksPerWeek * p.days) / 7), 0) + (days >= 21 ? 1 : 0);
  return { days, minutes: rounded, questions, phases, mocks, totalHours: Math.round((rounded * studyDays) / 60), dated: Boolean(testDate), exam };
}

// the weekly rhythm (one rest day); the day kinds map onto real actions in the app
export const WEEK = [
  { d: "Mon", kind: "skill", t: "Skill block", s: "Your highest-value weak skill" },
  { d: "Tue", kind: "mixed", t: "Mixed set", s: "Interleaved topics" },
  { d: "Wed", kind: "fix", t: "Fix mistakes", s: "Reviews due + notebook" },
  { d: "Thu", kind: "skill", t: "Skill block", s: "Next weak skill" },
  { d: "Fri", kind: "mixed", t: "Mixed set", s: "Interleaved topics" },
  { d: "Sat", kind: "mock", t: "Timed section", s: "Real timing, then review" },
  { d: "Sun", kind: "rest", t: "Rest", s: "Sleep helps it stick" },
];

function fmtTime(v) {
  if (!v) return null;
  const [h, m] = v.split(":").map(Number);
  return new Date(2000, 0, 1, h, m).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}

function icsFile(plan, time) {
  // a daily reminder until test day, made on the device (nothing is sent anywhere)
  const [h, m] = (time || "19:00").split(":");
  const d = new Date(); d.setHours(Number(h), Number(m), 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  const stamp = (x) => `${x.getFullYear()}${pad(x.getMonth() + 1)}${pad(x.getDate())}T${pad(x.getHours())}${pad(x.getMinutes())}00`;
  const end = new Date(d.getTime() + plan.minutes * 60000);
  const until = new Date(Date.now() + plan.days * DAY);
  const body = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Prepzy//Study plan//EN", "BEGIN:VEVENT",
    `UID:prepzy-plan-${Date.now()}@prepzy`, `DTSTAMP:${stamp(new Date())}`, `DTSTART:${stamp(d)}`, `DTEND:${stamp(end)}`,
    `RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR,SA;UNTIL=${stamp(until)}`,
    `SUMMARY:Prepzy · ${plan.exam.short} maths (${plan.minutes} min)`,
    `DESCRIPTION:${plan.questions} questions and your due mistakes. Open Prepzy and press Start.`,
    "END:VEVENT", "END:VCALENDAR"].join("\r\n");
  return URL.createObjectURL(new Blob([body], { type: "text/calendar" }));
}

export async function planView() {
  setTitle("Study plan");
  const main = shell(el("div", { class: "stack" }, skeleton(60), skeleton(180), skeleton(260)));
  const cart = state.exam, exam = EXAMS[cart];
  let dash = null;
  try { await loadGoal(); dash = await get("/v1/dashboard", { cartridge: cart }).catch(() => null); } catch (e) { errorToast(e); }
  const goal = state.goal && state.goal.exam === exam.goal ? state.goal : null;
  const testDate = (goal && goal.test_date) || (state.me && state.me.exam_date) || null;
  const plan = buildPlan({ cart, testDate, hoursPerWeek: goal && goal.hours_per_week });
  const time = localStorage.getItem(TIME_KEY) || "";
  const week = (dash && dash.this_week) || { answered: 0 };
  const weekTarget = plan.questions * 6;
  const todayIdx = (new Date().getDay() + 6) % 7;

  // ------------------------------------------------ hero numbers
  const hero = el("section", { class: "plan-hero" },
    el("div", { class: "ph-main" },
      el("span", { class: "k" }, plan.dated ? `${exam.short} on ${fmtDate(testDate)}` : "No test date yet: planned for 8 weeks"),
      el("h2", {}, el("span", { class: "big" }, String(plan.days)), plan.days === 1 ? " day to go" : " days to go"),
      el("p", {}, `${plan.questions} questions a day, about ${plan.minutes} minutes. Six days a week, one rest day.`)),
    el("div", { class: "ph-stats" },
      stat(String(plan.questions), "questions a day"),
      stat(`${plan.minutes}`, "minutes a day"),
      stat(String(plan.mocks), plan.mocks === 1 ? "timed section" : "timed sections"),
      stat(`${plan.totalHours}`, "hours in total")));

  // ------------------------------------------------ this week's progress
  const pct = Math.min(100, Math.round((week.answered / weekTarget) * 100));
  const bar = el("i"); bar.style.width = pct + "%";
  const go = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Picking questions…" } }, icon("bolt"), "Start today's set");
  go.addEventListener("click", () => startSession(go, { mode: "adaptive", length: Math.min(plan.questions, 20) }));
  const weekCard = el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, "This week"), el("span", { class: "small muted" }, `${week.answered} of ${weekTarget} questions`)),
    el("div", { class: "bar hl", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": String(weekTarget), "aria-valuenow": String(week.answered) }, bar),
    el("div", { class: "rhythm" }, WEEK.map((w, i) => el("div", { class: "rh " + w.kind + (i === todayIdx ? " now" : "") },
      el("span", { class: "rd" }, w.d), el("b", {}, w.t), el("span", {}, w.s)))),
    el("div", { class: "row mt" }, go, el("a", { class: "btn", href: "/app/mistakes" }, "Fix mistakes"), el("a", { class: "btn", href: "/app/mocks" }, "Timed section")));

  // ------------------------------------------------ phases
  const phaseList = el("ol", { class: "phases" }, plan.phases.map((p, i) => el("li", { class: "phase" + (i === 0 ? " now" : "") },
    el("div", { class: "pz-dot" }),
    el("div", { class: "pz-body" },
      el("div", { class: "row-between" }, el("h3", {}, p.name), el("span", { class: "small muted" }, `${fmtShort(p.from)} – ${fmtShort(p.to)} · ${p.days} day${p.days > 1 ? "s" : ""}`)),
      el("p", {}, p.focus),
      p.mocksPerWeek ? el("span", { class: "pill" }, icon("mock"), `${p.mocksPerWeek} timed section${p.mocksPerWeek > 1 ? "s" : ""} a week`) : null))));

  // ------------------------------------------------ schedule: time + calendar
  const timeIn = el("input", { class: "input", type: "time", value: time, "aria-label": "Daily study time" });
  const cal = el("a", { class: "btn", download: "prepzy-study-plan.ics", href: "#" }, icon("plan"), "Add to calendar");
  cal.addEventListener("click", () => { if (cal.href.startsWith("blob:")) URL.revokeObjectURL(cal.href); cal.href = icsFile(plan, timeIn.value); });
  timeIn.addEventListener("change", () => { localStorage.setItem(TIME_KEY, timeIn.value); toast(timeIn.value ? `Study time set for ${fmtTime(timeIn.value)}` : "Study time cleared"); });
  const schedule = el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, "When you study")),
    el("p", { class: "muted small" }, "Same time, same place makes it a habit. Pick a time and add the plan to your calendar."),
    el("div", { class: "row mt" }, timeIn, cal));

  // ------------------------------------------------ goal editor
  const dateIn = el("input", { class: "input", type: "date", value: testDate || "", min: new Date().toISOString().slice(0, 10), "aria-label": "Test date" });
  const hrsIn = el("input", { class: "input", type: "number", min: "1", max: "40", value: String((goal && goal.hours_per_week) || 6), "aria-label": "Hours a week" });
  const save = el("button", { class: "btn", type: "button", dataset: { busyLabel: "Saving…" } }, "Update plan");
  save.addEventListener("click", () => busy(save, async () => {
    try {
      await put("/v1/goals", { exam: exam.goal, target: goal ? goal.target : null, test_date: dateIn.value || null, hours_per_week: Number(hrsIn.value) || 6 });
      await planView();
    } catch (e) { errorToast(e); }
  }));
  const goalCard = el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, "Your goal")),
    el("div", { class: "goal-grid" },
      el("label", { class: "field" }, el("span", { class: "label" }, "Test date"), dateIn),
      el("label", { class: "field" }, el("span", { class: "label" }, "Hours a week"), hrsIn),
      el("div", { class: "field" }, el("span", { class: "label" }, "Target"), el("span", { class: "goal-v" }, goal && goal.target ? String(goal.target) : "Not set"))),
    el("div", { class: "row mt" }, save));

  const why = el("details", { class: "why" },
    el("summary", {}, "How this plan is made"),
    el("ul", {},
      el("li", {}, `It aims for about ${exam.hours} hours of ${exam.short} maths prep. For scale, College Board and Khan Academy linked 20 hours of practice with a 115-point average SAT gain, and GMAC reports that top GMAT scorers studied more than 90 hours for the whole exam.`),
      el("li", {}, "Mixed sets come after single-skill blocks, because interleaving topics helps you choose the right method on test day."),
      el("li", {}, "Every mistake comes back after 1, 3 and 7 days. Spacing practice out beats cramming it."),
      el("li", {}, `Questions a day follow the real ${exam.short} pace (${exam.format.parts}), with about half your time kept for reviewing what went wrong.`)));

  fill(main,
    el("div", { class: "page-head" }, el("div", {}, el("h1", {}, "Study plan"), el("p", {}, `${exam.long}. Built from your test date, rebuilt whenever it changes.`))),
    hero, weekCard,
    el("div", { class: "grid-2 plan-cols" }, el("section", { class: "panel" }, el("div", { class: "panel-head" }, el("h2", {}, "The road to test day")), phaseList),
      el("div", { class: "stack" }, schedule, goalCard)),
    why);
}

function stat(v, k) { return el("div", { class: "ph-stat" }, el("b", {}, v), el("span", {}, k)); }
function fmtShort(d) { return d.toLocaleDateString(undefined, { day: "numeric", month: "short" }); }
