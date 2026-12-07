// Today: the one next step, the day's plan, how far to test day, and an honest readiness range.
"use strict";
import { el, icon, skeleton, errorToast, greeting, daysUntil, fmtDate, fill } from "../ui.js";
import { get } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle, setMistakeCount } from "../layout.js";
import { startSession } from "./practice.js";

function primaryAction(p) {
  if (!p) return null;
  if (p.kind === "remediate" && p.mistake_id) return { href: `/app/mistakes/${encodeURIComponent(p.mistake_id)}`, label: "Start fixing" };
  if (p.kind === "diagnostic") return { href: "/app/welcome/diagnostic", label: "Continue the baseline" };
  return { session: { mode: p.skill || (p.detail && p.detail.skill) ? "skill" : "adaptive", skill: p.skill || (p.detail && p.detail.skill) || undefined, length: 10 }, label: "Start" };
}

export async function todayView() {
  setTitle("Today");
  const main = shell(el("div", { class: "stack" }, skeleton(40), skeleton(220), el("div", { class: "grid-4" }, skeleton(96), skeleton(96), skeleton(96), skeleton(96)), skeleton(200)));
  const cart = state.exam, exam = EXAMS[cart];
  let today = null, dash = null, mistakes = null;
  try {
    [today, dash, mistakes] = await Promise.all([
      get("/v1/journey/today", { cartridge: cart }).catch(() => null),
      get("/v1/dashboard", { cartridge: cart }),
      get("/v1/learning/mistakes", { cartridge: cart }).catch(() => ({ mistakes: [] })),
    ]);
  } catch (e) { errorToast(e); }
  const goal = state.goal && state.goal.exam === exam.goal ? state.goal : null;
  const days = daysUntil((goal && goal.test_date) || (state.me && state.me.exam_date));
  const open = (mistakes && mistakes.mistakes || []).filter((m) => m.state !== "mastered");
  const due = open.filter((m) => (m.next_step || {}).action !== "wait");
  setMistakeCount(due.length);

  // ------------------------------------------------ the next step
  const p = today && today.primary;
  const act = primaryAction(p);
  let cta;
  if (act && act.href) cta = el("a", { class: "btn btn-hl btn-lg", href: act.href }, act.label, icon("arrow"));
  else {
    cta = el("button", { class: "btn btn-hl btn-lg", type: "button", dataset: { busyLabel: "Picking questions…" } }, (act && act.label) || "Start", icon("arrow"));
    cta.addEventListener("click", () => startSession(cta, (act && act.session) || { mode: "adaptive", length: 10 }));
  }
  const next = el("section", { class: "next-card", "aria-labelledby": "next-h" },
    el("span", { class: "k" }, "Your next step"),
    el("h2", { id: "next-h" }, p ? p.what : "A quick adaptive set"),
    el("p", {}, p ? [p.for ? `For: ${p.for}. ` : "", p.why ? p.why.charAt(0).toUpperCase() + p.why.slice(1) + "." : ""].join("") : "Ten questions picked around your weakest, highest-value skills."),
    el("div", { class: "meta" },
      p && p.minutes ? el("span", { class: "pill" }, icon("clock"), `About ${p.minutes} min`) : null,
      p && p.detail && p.detail.skill_name ? el("span", { class: "pill" }, p.detail.skill_name) : null),
    cta,
    p && p.detail && p.detail.at_stake_line ? el("p", { class: "tiny" }, p.detail.at_stake_line) : null);

  // ------------------------------------------------ stats
  const r = dash && dash.readiness;
  const week = dash && dash.this_week || { answered: 0, correct: 0 };
  const stats = el("div", { class: "grid-4" },
    el("div", { class: "stat" }, el("span", { class: "k" }, "Test day"),
      days == null ? [el("span", { class: "v" }, "—"), el("a", { class: "s", href: "/app/settings#goal" }, "Add your date")]
        : [el("span", { class: "v" }, days > 0 ? String(days) : days === 0 ? "Today" : "Done", days > 0 ? el("small", {}, " days") : null),
          el("span", { class: "s" }, fmtDate((goal && goal.test_date) || state.me.exam_date))]),
    el("div", { class: "stat" }, el("span", { class: "k" }, "This week"), el("span", { class: "v" }, String(week.answered), el("small", {}, " answered")),
      el("span", { class: "s" }, week.answered ? `${Math.round((week.correct / week.answered) * 100)}% correct` : "Nothing yet")),
    el("div", { class: "stat" }, el("span", { class: "k" }, "Streak"), el("span", { class: "v" }, String(dash ? dash.streak_days : 0), el("small", {}, " days")),
      el("span", { class: "s" }, "Practise daily to keep it")),
    el("div", { class: "stat" }, el("span", { class: "k" }, "Mistakes to fix"), el("span", { class: "v" }, String(due.length)),
      el("a", { class: "s", href: "/app/mistakes" }, due.length ? "Fix them now" : "All clear")));

  // ------------------------------------------------ plan list
  const items = [];
  for (const m of due.slice(0, 3)) {
    items.push(el("li", {}, el("a", { class: "plan-item", href: `/app/mistakes/${encodeURIComponent(m.id)}` },
      el("span", { class: "ic bad" }, icon("mistakes")),
      el("span", { class: "txt" }, el("b", {}, m.evidence === "unclassified" ? `Mistakes in ${m.skill_name}` : m.name), el("span", {}, (m.next_step || {}).label || "Fix it")),
      el("span", { class: "go" }, icon("arrow")))));
  }
  for (const s of (dash && dash.worth_most_points || []).slice(0, 3)) {
    const b = el("button", { class: "plan-item", type: "button", style: null, dataset: { busyLabel: "Starting…" } },
      el("span", { class: "ic hl" }, icon("target")),
      el("span", { class: "txt" }, el("b", {}, `Practise ${s.name}`), el("span", {}, `Worth about ${s.questions_at_stake.toFixed(1)} questions on test day`)),
      el("span", { class: "go" }, icon("arrow")));
    b.addEventListener("click", () => startSession(b, { mode: "skill", skill: s.skill, length: 8 }));
    items.push(el("li", {}, b));
  }
  items.push(el("li", {}, el("a", { class: "plan-item", href: "/app/mocks" },
    el("span", { class: "ic" }, icon("mock")),
    el("span", { class: "txt" }, el("b", {}, `Timed ${exam.short} mock`), el("span", {}, "Real timing and format. Best once or twice a week.")),
    el("span", { class: "go" }, icon("arrow")))));

  // ------------------------------------------------ readiness range
  let readiness = null;
  if (r && r.questions_per_test) {
    const lo = Math.round(r.range[0] * r.questions_per_test), hi = Math.round(r.range[1] * r.questions_per_test);
    const band = el("span", { class: "band" }), pt = el("span", { class: "pt" });
    band.style.left = r.range[0] * 100 + "%"; band.style.width = Math.max(2, (r.range[1] - r.range[0]) * 100) + "%";
    pt.style.left = r.expected_share * 100 + "%";
    readiness = el("section", { class: "panel" },
      el("div", { class: "panel-head" }, el("h2", {}, "Where you are now"), el("span", { class: "pill" }, "Practice estimate")),
      el("p", {}, `About `, el("b", {}, `${Math.round(r.expected_correct)} of ${r.questions_per_test}`), ` questions right on a full ${exam.short} maths section, likely between ${lo} and ${hi}.`),
      el("div", { class: "range", role: "img", "aria-label": `Estimate ${Math.round(r.expected_correct)} of ${r.questions_per_test}, range ${lo} to ${hi}` }, band, pt),
      el("div", { class: "range-labels" }, el("span", {}, "0"), el("span", {}, String(r.questions_per_test))),
      el("p", { class: "small muted" }, r.note));
  }

  fill(main, 
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "small muted" }, new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })),
        el("h1", { class: "display" }, `${greeting()}${state.firstName ? ", " + state.firstName : ""}.`)),
      goal && goal.target ? el("span", { class: "pill pill-info" }, icon("target"), `Target ${goal.target}`) : null),
    next, stats,
    el("div", { class: "grid-2" },
      el("section", { class: "panel" }, el("div", { class: "panel-head" }, el("h2", {}, "Today's plan"), el("a", { href: "/app/practice" }, "All practice")),
        el("ul", { class: "plan-list" }, items)),
      readiness || el("section", { class: "panel empty" }, el("span", { class: "ic" }, icon("chart")), el("h3", {}, "Your estimate appears here"),
        el("p", {}, "Answer a few questions and Prepzy shows where you stand, as a range."))));
}
