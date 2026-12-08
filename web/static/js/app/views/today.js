// Home: a hub. One door into every part of Prepzy (Find my mistake, Practice, Mock tests, Mistakes, Study plan),
// the single next step, and a compact view of progress. The plan itself lives on its own page.
"use strict";
import { el, icon, skeleton, errorToast, greeting, daysUntil, fill } from "../ui.js";
import { get } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle, setMistakeCount } from "../layout.js";
import { startSession } from "./practice.js";
import { buildPlan } from "./plan.js";

function primaryAction(p) {
  if (!p) return null;
  if (p.kind === "remediate" && p.mistake_id) return { href: `/app/mistakes/${encodeURIComponent(p.mistake_id)}`, label: "Start fixing" };
  if (p.kind === "diagnostic") return { href: "/app/welcome/diagnostic", label: "Continue the baseline" };
  return { session: { mode: p.skill || (p.detail && p.detail.skill) ? "skill" : "adaptive", skill: p.skill || (p.detail && p.detail.skill) || undefined, length: 10 }, label: "Start" };
}

function door(href, ic, title, sub, meta, cls = "") {
  return el("a", { class: "door " + cls, href },
    el("span", { class: "door-ic" }, icon(ic)),
    el("span", { class: "door-t" }, title),
    el("span", { class: "door-s" }, sub),
    meta ? el("span", { class: "door-m" }, meta) : null,
    el("span", { class: "door-go", "aria-hidden": "true" }, icon("arrow")));
}

export async function todayView() {
  setTitle("Home");
  const main = shell(el("div", { class: "stack" }, skeleton(48), el("div", { class: "grid-2" }, skeleton(260), skeleton(260)), el("div", { class: "grid-4" }, skeleton(150), skeleton(150), skeleton(150), skeleton(150))));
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
  const testDate = (goal && goal.test_date) || (state.me && state.me.exam_date) || null;
  const days = daysUntil(testDate);
  const plan = buildPlan({ cart, testDate, hoursPerWeek: goal && goal.hours_per_week });
  const open = (mistakes && mistakes.mistakes || []).filter((m) => m.state !== "mastered");
  const due = open.filter((m) => (m.next_step || {}).action !== "wait");
  setMistakeCount(due.length);
  const week = dash && dash.this_week || { answered: 0, correct: 0 };

  // ------------------------------------------------ feature: find my mistake
  const feature = el("a", { class: "feature", href: "/app/ask" },
    el("div", { class: "f-copy" },
      el("span", { class: "k" }, icon("sparkles"), "Find my mistake"),
      el("h2", {}, "Stuck on a question?", el("br"), el("span", {}, "Snap it.")),
      el("p", {}, "Send the question and your working, typed or as a photo. See the exact line that breaks, then fix it yourself."),
      el("span", { class: "btn btn-hl f-btn" }, icon("camera"), "Check my working")),
    el("div", { class: "f-art", "aria-hidden": "true" },
      el("div", { class: "f-line" }, el("i", {}, "1"), el("span", {}, "2x − 6 = 10"), el("b", { class: "ok" }, icon("check"))),
      el("div", { class: "f-line bad" }, el("i", {}, "2"), el("span", {}, "2x = 4"), el("b", { class: "bad" }, icon("x"))),
      el("div", { class: "f-line dim" }, el("i", {}, "3"), el("span", {}, "x = 2"), el("b")),
      el("div", { class: "f-note" }, "−6 crossed the = sign but kept its sign.")));

  // ------------------------------------------------ up next (the one step the loop says to take)
  const p = today && today.primary;
  const act = primaryAction(p);
  let cta;
  if (act && act.href) cta = el("a", { class: "btn btn-primary", href: act.href }, act.label, icon("arrow"));
  else {
    cta = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Picking questions…" } }, (act && act.label) || "Start", icon("arrow"));
    cta.addEventListener("click", () => startSession(cta, (act && act.session) || { mode: "adaptive", length: 10 }));
  }
  const next = el("section", { class: "upnext", "aria-labelledby": "next-h" },
    el("span", { class: "k" }, "Up next"),
    el("h2", { id: "next-h" }, p ? p.what : "A quick adaptive set"),
    el("p", {}, p && p.why ? p.why.charAt(0).toUpperCase() + p.why.slice(1) + "." : "Ten questions picked around your weakest, highest-value skills."),
    el("div", { class: "meta" },
      p && p.minutes ? el("span", { class: "pill" }, icon("clock"), `About ${p.minutes} min`) : null,
      p && p.detail && p.detail.skill_name ? el("span", { class: "pill" }, p.detail.skill_name) : null),
    el("div", { class: "dose" },
      el("div", {}, el("b", {}, String(plan.questions)), el("span", {}, "questions today")),
      el("div", {}, el("b", {}, String(plan.minutes)), el("span", {}, "minutes")),
      el("div", {}, el("b", {}, String(due.length)), el("span", {}, due.length === 1 ? "mistake due" : "mistakes due"))),
    el("div", { class: "upnext-go" }, cta, el("a", { class: "more", href: "/app/plan" }, "Your plan")));

  // ------------------------------------------------ the doors
  const doors = el("nav", { class: "doors", "aria-label": "Sections" },
    door("/app/practice", "practice", "Practice", `Adaptive ${exam.short} sets and single skills`, week.answered ? `${week.answered} answered this week` : "Start with 10 questions"),
    door("/app/mocks", "mock", "Mock tests", exam.format.parts, "Real timing and format"),
    door("/app/mistakes", "mistakes", "Mistakes", "Your notebook of patterns to beat", due.length ? `${due.length} to fix now` : open.length ? `${open.length} in progress` : "All clear", due.length ? "hot" : ""),
    door("/app/plan", "plan", "Study plan", plan.dated ? `${plan.days} days to test day` : "Set your test date", `${plan.questions} questions a day`));

  // ------------------------------------------------ progress strip
  const r = dash && dash.readiness;
  const progress = el("section", { class: "progress-strip", "aria-label": "Progress" },
    pstat(days == null ? "—" : days > 0 ? String(days) : days === 0 ? "Today" : "Done", days > 0 ? "days to test day" : "test day", days == null ? { href: "/app/plan", text: "Add your date" } : null),
    pstat(String(week.answered), "answered this week", week.answered ? { text: `${Math.round((week.correct / week.answered) * 100)}% correct` } : null),
    pstat(String(dash ? dash.streak_days : 0), "day streak"),
    r && r.questions_per_test ? pstat(`${Math.round(r.expected_correct)}/${r.questions_per_test}`, "practice estimate", { text: `likely ${Math.round(r.range[0] * r.questions_per_test)}–${Math.round(r.range[1] * r.questions_per_test)}` })
      : pstat("—", "practice estimate", { text: "Answer a few to see it" }));

  fill(main,
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "small muted" }, new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })),
        el("h1", { class: "display" }, `${greeting()}${state.firstName ? ", " + state.firstName : ""}.`)),
      el("div", { class: "row" },
        goal && goal.target ? el("span", { class: "pill pill-info" }, icon("target"), `Target ${goal.target}`) : null,
        days != null && days > 0 ? el("span", { class: "pill" }, icon("plan"), `${days} days to ${exam.short}`) : null)),
    el("div", { class: "hub-top" }, feature, next),
    doors,
    progress);
}

function pstat(v, k, extra) {
  return el("div", { class: "ps" }, el("b", {}, v), el("span", {}, k),
    extra ? extra.href ? el("a", { href: extra.href }, extra.text) : el("small", {}, extra.text) : null);
}
