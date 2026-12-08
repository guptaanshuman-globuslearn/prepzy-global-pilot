// Study plan: works back from the test date to a daily dose of questions, a weekly rhythm and the phases of
// prep, and says what to work on and why. The dose is worked out on the device from the goal (buildPlan); the focus,
// the reasons and the week-by-week roadmap come from /v1/coach/plan, which reads the same evidence as the mistake
// library and the mock results (coach.py). No model call, nothing random.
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
import { el, icon, fill, skeleton, fmtDate, daysUntil, errorToast, toast, busy, prettyMath } from "../ui.js";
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
  let dash = null, coach = null;
  try {
    await loadGoal();
    [dash, coach] = await Promise.all([get("/v1/dashboard", { cartridge: cart }).catch(() => null), get("/v1/coach/plan", { cartridge: cart })]);
  } catch (e) { errorToast(e); }
  coach = coach || {};
  const goal = state.examGoal;                       // this exam's goal only: never another exam's date
  const testDate = (goal && goal.test_date) || null;
  const plan = buildPlan({ cart, testDate, hoursPerWeek: goal && goal.hours_per_week });
  const time = localStorage.getItem(TIME_KEY) || "";
  const week = (dash && dash.this_week) || { answered: 0 };
  const weekTarget = plan.questions * 6;
  const todayIdx = (new Date().getDay() + 6) % 7;
  const scale = (state.scales[exam.goal] && state.scales[exam.goal].scale) || null;
  const head = el("div", { class: "page-head" }, el("div", {}, el("h1", {}, "Study plan"),
    el("p", {}, `${exam.long}. Rebuilt from your answers, your mistakes and your mocks every time you open it.`)));

  // ------------------------------------------------ the goal editor (also the first screen for an exam with no goal)
  const dateIn = el("input", { class: "input", type: "date", value: testDate || "", min: new Date(Date.now() + DAY).toISOString().slice(0, 10), "aria-label": "Test date" });
  const hrsIn = el("input", { class: "input", type: "number", min: "1", max: "40", value: String((goal && goal.hours_per_week) || 6), "aria-label": "Hours a week" });
  const tgtIn = scale ? el("input", { class: "input", type: "number", min: String(scale[0]), max: String(scale[1]), step: exam.goal === "sat" ? "10" : "1",
    value: goal && goal.target != null ? String(goal.target) : "", placeholder: `${scale[0]}–${scale[1]}`, "aria-label": "Target score" }) : null;
  const save = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Saving…" } }, goal ? "Update plan" : `Make my ${exam.short} plan`);
  save.addEventListener("click", () => busy(save, async () => {
    try {
      await put("/v1/goals", { exam: exam.goal, target: tgtIn && tgtIn.value ? Number(tgtIn.value) : null, test_date: dateIn.value || null, hours_per_week: Number(hrsIn.value) || 6 });
      await planView();
    } catch (e) { errorToast(e); }
  }));
  const goalFields = el("div", { class: "goal-grid" },
    el("label", { class: "field" }, el("span", { class: "label" }, "Test date"), dateIn),
    el("label", { class: "field" }, el("span", { class: "label" }, "Hours a week"), hrsIn),
    tgtIn ? el("label", { class: "field" }, el("span", { class: "label" }, "Target score"), tgtIn) : null);

  const focus = focusSection(coach.focus || []);
  if (!goal) {
    const others = Object.values(EXAMS).filter((e) => e.goal !== exam.goal && state.goals[e.goal]).map((e) => e.short);
    fill(main, head,
      el("section", { class: "panel plan-setup" },
        el("span", { class: "label-k" }, `${exam.short} plan`),
        el("h2", {}, `When is your ${exam.short}?`),
        el("p", { class: "muted" }, `You have no ${exam.short} test date yet, so there is no countdown to show. ` +
          (others.length ? `Your ${others.join(" and ")} plan keeps its own date; nothing carries over. ` : "") +
          "Pick a date and the plan works back from it."),
        goalFields, el("div", { class: "row mt" }, save)),
      focus);
    return;
  }

  // ------------------------------------------------ hero numbers
  const days = coach.days_to_test != null ? coach.days_to_test : plan.days;
  const cur = coach.current || {};
  const est = cur.estimate != null ? `${cur.estimate}` : null;
  const hero = el("section", { class: "plan-hero" },
    el("div", { class: "ph-main" },
      el("span", { class: "k" }, plan.dated ? `${exam.short} on ${fmtDate(testDate)}` : "No test date yet: planned for 8 weeks"),
      el("h2", {}, el("span", { class: "big" }, String(days)), days === 1 ? " day to go" : " days to go"),
      el("p", {}, `${plan.questions} questions a day, about ${plan.minutes} minutes. Six days a week, one rest day.`),
      coach.pace ? el("p", { class: "small muted" }, paceLine(coach, goal)) : null),
    el("div", { class: "ph-stats" },
      stat(String(plan.questions), "questions a day"),
      stat(`${plan.minutes}`, "minutes a day"),
      stat(String((coach.mistakes || {}).open || 0), "open mistakes"),
      stat(est ? `${est}${goal.target ? " → " + goal.target : ""}` : (goal.target ? String(goal.target) : "—"), est ? "estimate → target" : "target")));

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

  // ------------------------------------------------ schedule: time + calendar
  const timeIn = el("input", { class: "input", type: "time", value: time, "aria-label": "Daily study time" });
  const cal = el("a", { class: "btn", download: "prepzy-study-plan.ics", href: "#" }, icon("plan"), "Add to calendar");
  cal.addEventListener("click", () => { if (cal.href.startsWith("blob:")) URL.revokeObjectURL(cal.href); cal.href = icsFile(plan, timeIn.value); });
  timeIn.addEventListener("change", () => { localStorage.setItem(TIME_KEY, timeIn.value); toast(timeIn.value ? `Study time set for ${fmtTime(timeIn.value)}` : "Study time cleared"); });
  const schedule = el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, "When you study")),
    el("p", { class: "muted small" }, "Same time, same place makes it a habit. Pick a time and add the plan to your calendar."),
    el("div", { class: "row mt" }, timeIn, cal));
  const goalCard = el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, `Your ${exam.short} goal`)), goalFields, el("div", { class: "row mt" }, save));

  const why = el("details", { class: "why" },
    el("summary", {}, "How this plan is made"),
    el("ul", {},
      el("li", {}, "Focus skills are ranked from three things Prepzy has measured: how much of the test a skill is worth and your mastery of it, the mistake patterns you have open in it, and the questions you missed on it in your last two mocks."),
      el("li", {}, "Every reason on a focus card is a number from your own record. Answer more and the ranking changes; the plan is rebuilt each time you open it."),
      el("li", {}, `It aims for about ${exam.hours} hours of ${exam.short} maths prep. For scale, College Board and Khan Academy linked 20 hours of practice with a 115-point average SAT gain, and GMAC reports that top GMAT scorers studied more than 90 hours for the whole exam.`),
      el("li", {}, "Mixed sets come after single-skill blocks, because interleaving topics helps you choose the right method on test day. Every mistake comes back after a few days: spacing beats cramming."),
      el("li", {}, `Questions a day follow the real ${exam.short} pace (${exam.format.parts}), with about half your time kept for reviewing what went wrong.`)));

  fill(main, head, hero,
    focus,
    el("div", { class: "grid-2 plan-cols" }, mistakesSection(coach), mocksSection(coach, exam)),
    roadmap(coach),
    weekCard,
    el("div", { class: "grid-2 plan-cols" }, schedule, goalCard),
    why);
}

function paceLine(coach, goal) {
  const p = coach.pace, c = coach.current || {};
  if (!p || c.estimate == null) return null;
  if (p.gap <= 0) return `Your practice estimate (${c.estimate}) is already at your target. Keep it there.`;
  const word = { comfortable: "a comfortable pace", stretch: "a stretch, but doable", ambitious: "ambitious: more hours or a later date would help" }[p.label] || p.label;
  return `${p.gap} points from your practice estimate (${c.estimate}) to ${goal.target}: about ${p.per_week} a week, ${word}.`;
}

const STEP_ICON = { understand: "bulb", fix: "mistakes", practise: "practice", check: "ask" };

function focusSection(focus) {
  if (!focus.length) return null;
  return el("section", { class: "stack" },
    el("div", { class: "row-between" }, el("h2", {}, "What to work on, and why"),
      el("span", { class: "small muted" }, "Ranked from your answers, mistakes and mocks")),
    el("div", { class: "focus-grid" }, focus.map((f, i) => {
      const meter = el("i"); meter.style.width = Math.max(3, f.mastery) + "%";
      return el("article", { class: "focus" + (i === 0 ? " first" : "") },
        el("div", { class: "row-between" }, el("span", { class: "label-k" }, i === 0 ? "Start here" : `Focus ${i + 1}`),
          el("span", { class: "small muted" }, f.area || "")),
        el("h3", {}, f.name),
        el("div", { class: "fmeter" }, el("div", { class: "bar " + (f.mastery >= 70 ? "ok" : "") }, meter),
          el("span", { class: "small" }, f.answers >= 5 ? `${f.mastery}% mastery` : "Level not known yet")),
        el("div", { class: "chips" },
          f.open_mistakes ? el("span", { class: "pill pill-bad" }, `${f.open_mistakes} open mistake${f.open_mistakes > 1 ? "s" : ""}`) : null,
          f.mock_misses ? el("span", { class: "pill pill-hl" }, `${f.mock_misses} missed in mocks`) : null,
          f.answers ? el("span", { class: "pill" }, `${f.answers} answered`) : null),
        el("div", { class: "why-list" }, el("b", { class: "small" }, "Why this"), el("ul", {}, f.why.map((w) => el("li", {}, w)))),
        el("ol", { class: "path" }, f.path.map((s, n) => el("li", { class: "ps " + s.step },
          el("span", { class: "pn" }, String(n + 1)),
          el("div", { class: "pt" }, el("b", {}, s.label),
            s.step === "understand" ? el("details", {}, el("summary", {}, "Show the key idea"), el("p", { class: "math" }, prettyMath(s.detail))) :
              s.detail ? el("span", { class: "small muted" }, s.detail) : null),
          stepAction(s, f)))));
    })));
}

function stepAction(s, f) {
  if (s.step === "fix") return el("a", { class: "btn btn-sm", href: `/app/mistakes/${encodeURIComponent(s.mistake_id)}` }, "Fix it");
  if (s.step === "practise") {
    const b = el("button", { class: "btn btn-sm btn-primary", type: "button", dataset: { busyLabel: "Picking…" } }, "Practise");
    b.addEventListener("click", () => startSession(b, { mode: "skill", skill: f.skill, length: 6 }));
    return b;
  }
  if (s.step === "check") return el("a", { class: "btn btn-sm", href: "/app/ask" }, "Open");
  return null;
}

function mistakesSection(coach) {
  const m = coach.mistakes || {}, ec = coach.error_coaching, due = coach.mistakes_due || [];
  return el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, "What your mistakes say"), el("a", { class: "small", href: "/app/mistakes" }, "Mistake library")),
    !m.patterns ? el("p", { class: "muted" }, "No mistakes recorded yet. Every question you miss in practice, a mock or Find my mistake is named here, and the plan turns towards it.") :
      el("div", { class: "stack" },
        el("p", {}, `${m.open} open pattern${m.open === 1 ? "" : "s"}, ${m.mastered} beaten` + (m.reopened ? `, ${m.reopened} came back after being fixed.` : ".")),
        ec ? el("div", { class: "coach-note" },
          el("b", {}, ec.type === "unclassified" ? `${ec.count} open, no single pattern named yet` : `Your most common kind of mistake: ${ec.label.toLowerCase()} (${ec.count})`),
          el("p", { class: "small" }, ec.means),
          el("p", { class: "small" }, el("b", {}, "What helps: "), ec.do)) : null,
        due.length ? el("ul", { class: "due-list" }, due.map((d) => el("li", {},
          el("span", { class: "txt" }, el("b", {}, d.name), el("span", { class: "small muted" }, [d.skill_name, d.step].filter(Boolean).join(" · "))),
          el("a", { class: "btn btn-sm", href: `/app/mistakes/${encodeURIComponent(d.id)}` }, "Fix")))) : null));
}

function mocksSection(coach, exam) {
  const mk = coach.mocks || { taken: 0, recent: [] };
  const weeks = coach.weeks || [];
  const sim = weeks.find((w) => w.phase === "simulate");
  return el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, "Mock tests"), el("a", { class: "small", href: "/app/mocks" }, "All mocks")),
    mk.taken ? el("ul", { class: "mock-mini" }, mk.recent.slice(0, 3).map((r) => el("li", {},
      el("span", {}, fmtDate(r.date)), el("b", {}, `${r.right} of ${r.of}`),
      el("a", { class: "small", href: `/app/mocks/${encodeURIComponent(r.id)}/results` }, "Review")))) :
      el("p", { class: "muted" }, `No ${exam.short} mock yet. Take one early: it shows where points leak and the plan uses it to rank your focus skills.`),
    el("p", { class: "small muted" }, sim ? `Timed mocks start in earnest the week of ${fmtDate(sim.starts)}.` : "Your plan is short, so take timed sections from now on."),
    el("a", { class: "btn btn-sm mt", href: "/app/mocks" }, icon("mock"), mk.taken ? "Take another" : "Take a mock"));
}

const SPLIT_NAMES = { "weak skills": "Focus skills", "fix mistakes": "Fix mistakes", review: "Review", "timed sets": "Timed sets",
  "adaptive practice": "Find your level", "full-length simulation": "Timed mocks", "light review": "Light review", "rest and logistics": "Rest and logistics" };
const PHASE_NAMES = { diagnose: "Find your level", build: "Build", simulate: "Test conditions", taper: "Taper" };

function roadmap(coach) {
  const weeks = coach.weeks || [];
  if (!weeks.length) return null;
  const row = (w, i) => el("li", { class: "wk " + w.phase + (i === 0 ? " now" : "") },
    el("div", { class: "wk-h" }, el("b", {}, `Week ${w.week}`), el("span", { class: "small muted" }, fmtDate(w.starts)),
      el("span", { class: "pill" }, PHASE_NAMES[w.phase] || w.phase)),
    el("p", { class: "small" }, w.why),
    el("div", { class: "split", role: "img", "aria-label": Object.entries(w.minutes).map(([k, v]) => `${SPLIT_NAMES[k] || k} ${v} min`).join(", ") },
      Object.entries(w.minutes).map(([k, v]) => { const s = el("i", { class: "s-" + k.split(" ")[0], title: `${SPLIT_NAMES[k] || k}: ${v} min` }); s.style.flexGrow = String(v); return s; })),
    el("div", { class: "split-k small muted" }, Object.entries(w.minutes).map(([k, v]) => el("span", {}, el("i", { class: "s-" + k.split(" ")[0] }), `${SPLIT_NAMES[k] || k} ${v} min`))),
    w.focus_skills && w.focus_skills.length ? el("p", { class: "small" }, el("b", {}, "Focus: "), w.focus_skills.join(", ")) : null);
  const first = weeks.slice(0, 4), rest = weeks.slice(4);
  return el("section", { class: "panel" },
    el("div", { class: "panel-head" }, el("h2", {}, "Week by week"), el("span", { class: "small muted" }, `${weeks.length} week${weeks.length === 1 ? "" : "s"} to test day`)),
    (coach.milestones || []).length ? el("div", { class: "milestones" }, coach.milestones.map((m) =>
      el("div", { class: "ms" }, el("span", { class: "small muted" }, "By " + fmtDate(m.by)), el("b", {}, m.what)))) : null,
    el("ol", { class: "weeks" }, first.map(row)),
    rest.length ? el("details", { class: "more-weeks" }, el("summary", {}, `Show the other ${rest.length} weeks`),
      el("ol", { class: "weeks", start: "5" }, rest.map((w, i) => row(w, i + 4)))) : null);
}

function stat(v, k) { return el("div", { class: "ph-stat" }, el("b", {}, v), el("span", {}, k)); }
