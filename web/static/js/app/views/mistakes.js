// Mistake library: every mistake pattern on this exam, wherever it was found (practice, a mock, Find my mistake), how
// the student worked on it, and what the patterns say (by kind, by skill, by source, over time). Read from
// /v1/coach/library (coach.py). Then the fix loop (fresh twin questions, a delayed review, a transfer question)
// that proves a pattern is gone.
"use strict";
import { el, icon, skeleton, errorToast, fmtDate, prettyMath, fill } from "../ui.js";
import { get, post } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle, setMistakeCount } from "../layout.js";
import { itemPlayer } from "./player.js";

// learning.py states, mapped onto the five steps a student sees
const STAGE = {
  detected: 0, diagnosed: 0, reopened: 1, practising: 1, review_due: 2, provisionally_mastered: 3, mastered: 4,
};
const STAGE_NAMES = ["Spotted", "Practising", "Review", "Transfer", "Mastered"];

export function stageOf(m) { return STAGE[m.state] ?? (m.state === "mastered" ? 4 : 1); }

function track(stage) {
  return el("div", { class: "stack", style: null },
    el("div", { class: "track", role: "img", "aria-label": `Step ${stage + 1} of 5: ${STAGE_NAMES[stage]}` },
      STAGE_NAMES.map((_, i) => el("i", { class: i <= stage ? (stage === 4 ? "win" : "on") : "" }))),
    el("div", { class: "track-labels", "aria-hidden": "true" }, STAGE_NAMES.map((n) => el("span", {}, n))));
}

const STATE_TABS = [
  { id: "fix", name: "To fix", test: (m) => m.open && !waiting(m) },
  { id: "review", name: "Waiting for review", test: (m) => m.open && waiting(m) },
  { id: "done", name: "Beaten", test: (m) => !m.open },
  { id: "all", name: "All", test: () => true },
];
const waiting = (m) => (m.next_step || {}).action === "wait";
const TYPE_CLASS = { concept: "t-concept", slip: "t-slip", misread: "t-misread", strategy: "t-strategy", unclassified: "t-un" };

// one word for where a mistake stands: Active (still costing you points), Fading (beaten once, waiting on a review
// or a new context), Beaten (proven fixed on questions you had not seen)
export function statusOf(m, stage = stageOf(m)) { return stage >= 4 || m.open === false ? "beaten" : stage >= 2 ? "fading" : "active"; }
function statusPill(m, stage) {
  const k = statusOf(m, stage);
  return el("span", { class: "state-pill " + k }, k === "beaten" ? "Beaten" : k === "fading" ? "Fading" : "Active");
}

function libCard(m) {
  const stage = stageOf(m);
  const step = m.next_step || {};
  const unnamed = m.evidence === "unclassified";
  const found = Object.entries(m.found_in || {}).map(([k, v]) => v > 1 ? `${k} ×${v}` : k).join(" · ");
  const w = m.work || {};
  const worked = w.attempts ? `${w.attempts} fix attempt${w.attempts > 1 ? "s" : ""}, ${w.right} right` + (w.hints ? `, ${w.hints} hint${w.hints > 1 ? "s" : ""}` : "") : "Not worked on yet";
  return el("article", { class: "lib-card" + (stage === 4 ? " mastered" : "") },
    el("div", { class: "lib-top" },
      el("span", { class: "pill " + (TYPE_CLASS[m.error_type] || "") }, m.error_label || "Mistake"),
      m.reopened ? el("span", { class: "pill pill-bad" }, "Came back") : null,
      el("span", { class: "small muted" }, m.occurrences > 1 ? `Seen ${m.occurrences} times` : "Seen once"),
      statusPill(m, stage)),
    el("h3", {}, m.name),
    unnamed ? null : el("p", { class: "sk" }, m.skill_name || ""),
    m.why ? el("p", { class: "lib-why" }, prettyMath(m.why)) : null,
    el("dl", { class: "lib-facts" },
      el("div", {}, el("dt", {}, "Found in"), el("dd", {}, found || m.origin || "Practice")),
      el("div", {}, el("dt", {}, "First seen"), el("dd", {}, fmtDate(m.first_seen) || "—")),
      el("div", {}, el("dt", {}, "Worked on"), el("dd", {}, worked))),
    track(stage),
    m.origin_question ? el("details", { class: "lib-q" }, el("summary", {}, "The question where it started"), el("p", { class: "math" }, prettyMath(m.origin_question))) : null,
    m.fix_tip && stage < 4 ? el("p", { class: "small" }, el("b", {}, "Next time: "), prettyMath(m.fix_tip)) : null,
    stage === 4 ? el("p", { class: "small muted" }, "Beaten " + fmtDate(m.mastered_at) + ". If it comes back, it reopens here.") :
      el("div", { class: "row-between" },
        el("span", { class: "small muted" }, waiting(m) && m.review_due ? `Review unlocks ${fmtDate(m.review_due)}` : step.label || ""),
        waiting(m) ? el("span", { class: "pill" }, "Come back later") :
          el("a", { class: "btn btn-primary btn-sm", href: `/app/mistakes/${encodeURIComponent(m.id)}` }, "Beat it", icon("arrow"))));
}

function bars(rows, { label, value, max, cls }) {
  const top = max || Math.max(1, ...rows.map(value));
  return el("ul", { class: "hbars" }, rows.map((r) => {
    const i = el("i", { class: cls ? cls(r) : "" }); i.style.width = Math.max(4, (value(r) / top) * 100) + "%";
    return el("li", {}, el("span", { class: "hb-l" }, label(r)), el("span", { class: "hb-b" }, i), el("b", {}, String(value(r))));
  }));
}

function analytics(a, checks) {
  const t = a.totals || {};
  const weeks = a.weekly || [];
  const peak = Math.max(1, ...weeks.map((w) => Math.max(w.new, w.fixed)));
  const fr = a.fix_rate || { attempts: 0, right: 0 };
  return el("aside", { class: "lib-side" },
    a.dominant ? el("section", { class: "panel coach-note" },
      el("span", { class: "label-k" }, "What your mistakes say"),
      el("h3", {}, a.dominant.type === "unclassified" ? "No single pattern named yet" : `Your most common kind: ${a.dominant.label.toLowerCase()}`),
      el("p", { class: "small" }, a.dominant.means),
      el("p", { class: "small" }, el("b", {}, "What helps: "), a.dominant.do),
      el("a", { class: "btn btn-sm", href: a.dominant.link === "ask" ? "/app/ask" : a.dominant.link === "mocks" ? "/app/mocks" : "/app/plan" },
        a.dominant.link === "ask" ? "Check my working" : a.dominant.link === "mocks" ? "Take a timed set" : "See my plan")) : null,
    (a.by_type || []).length ? el("section", { class: "panel" }, el("h3", {}, "By kind of mistake"),
      bars(a.by_type, { label: (r) => r.label, value: (r) => r.count, cls: (r) => TYPE_CLASS[r.type] })) : null,
    (a.by_skill || []).length ? el("section", { class: "panel" }, el("h3", {}, "By skill"),
      bars(a.by_skill.slice(0, 6), { label: (r) => r.name, value: (r) => r.times })) : null,
    (a.by_source || []).length ? el("section", { class: "panel" }, el("h3", {}, "Where you got them wrong"),
      bars(a.by_source, { label: (r) => r.source, value: (r) => r.count })) : null,
    t.patterns ? el("section", { class: "panel" }, el("h3", {}, "Last 8 weeks"),
      el("div", { class: "cols", role: "img", "aria-label": weeks.map((w) => `week of ${w.week}: ${w.new} new, ${w.fixed} beaten`).join("; ") },
        weeks.map((w) => { const n = el("i", { class: "c-new" }), f = el("i", { class: "c-fix" });
          n.style.height = (w.new / peak) * 100 + "%"; f.style.height = (w.fixed / peak) * 100 + "%";
          return el("span", { class: "col" }, n, f); })),
      el("div", { class: "split-k small muted" }, el("span", {}, el("i", { class: "c-new" }), "New"), el("span", {}, el("i", { class: "c-fix" }), "Beaten")),
      fr.attempts ? el("p", { class: "small mt" }, `Fix questions: ${fr.right} of ${fr.attempts} right (${Math.round((fr.right / fr.attempts) * 100)}%).`) : null) : null,
    el("section", { class: "panel" }, el("div", { class: "panel-head" }, el("h3", {}, "From Find my mistake"), el("a", { class: "small", href: "/app/ask" }, "Check one")),
      checks.length ? el("ul", { class: "checks" }, checks.slice(0, 6).map((c) => el("li", {},
        el("span", { class: "ck " + (c.right ? "ok" : "bad") }, icon(c.right ? "check" : "x")),
        el("span", { class: "txt" }, el("span", { class: "q1 math" }, prettyMath((c.question || "Your question").slice(0, 90))),
          el("span", { class: "small muted" }, [fmtDate(c.at), c.right ? "every line held up" : c.wrong_line ? `went wrong at line ${c.wrong_line}` : "a wrong step", c.skill].filter(Boolean).join(" · ")))))) :
        el("p", { class: "small muted" }, "Questions you check land here, with the line that went wrong.")));
}

export async function mistakesView() {
  setTitle("Mistake library");
  const main = shell(el("div", { class: "stack" }, skeleton(60), skeleton(160, 3)));
  let data;
  try { data = await get("/v1/coach/library", { cartridge: state.exam }); } catch (e) { errorToast(e); data = { mistakes: [], analytics: {}, checks: [] }; }
  const all = data.mistakes || [], a = data.analytics || {}, t = a.totals || {};
  setMistakeCount(t.ready || 0);
  const ui = { tab: all.some(STATE_TABS[0].test) ? "fix" : "all", skill: "", type: "" };
  const list = el("div", { class: "lib-list" });
  const skills = [...new Map(all.map((m) => [m.skill, m.skill_name])).entries()];
  const types = [...new Map(all.map((m) => [m.error_type, m.error_label])).entries()];
  const skillSel = el("select", { class: "select select-sm", "aria-label": "Skill" }, el("option", { value: "" }, "Every skill"), skills.map(([k, v]) => el("option", { value: k }, v)));
  const typeSel = el("select", { class: "select select-sm", "aria-label": "Kind of mistake" }, el("option", { value: "" }, "Every kind"), types.map(([k, v]) => el("option", { value: k }, v)));
  const tabs = el("div", { class: "seg", role: "group", "aria-label": "Show" });
  function draw() {
    fill(tabs, STATE_TABS.map((tb) => el("button", { type: "button", "aria-pressed": String(ui.tab === tb.id), onclick: () => { ui.tab = tb.id; draw(); } },
      tb.name, el("span", { class: "n" }, String(all.filter(tb.test).length)))));
    const tab = STATE_TABS.find((x) => x.id === ui.tab);
    const shown = all.filter((m) => tab.test(m) && (!ui.skill || m.skill === ui.skill) && (!ui.type || m.error_type === ui.type));
    fill(list, shown.length ? shown.map(libCard) : el("p", { class: "muted lib-none" }, ui.tab === "fix" ? "Nothing to fix right now." : "Nothing here with these filters."));
  }
  skillSel.addEventListener("change", () => { ui.skill = skillSel.value; draw(); });
  typeSel.addEventListener("change", () => { ui.type = typeSel.value; draw(); });
  draw();
  fill(main,
    el("div", { class: "page-head" },
      el("div", {}, el("h1", {}, "Mistake library"), el("p", {}, `${EXAMS[state.exam].name} · every mistake from practice, mocks and Find my mistake, how you worked on it, and what it says about how you lose points.`))),
    el("div", { class: "grid-4 lib-stats" },
      el("div", { class: "stat" }, el("span", { class: "k" }, "Open"), el("span", { class: "v" }, String(t.open || 0))),
      el("div", { class: "stat" }, el("span", { class: "k" }, "Ready to fix now"), el("span", { class: "v" }, String(t.ready || 0))),
      el("div", { class: "stat" }, el("span", { class: "k" }, "Beaten"), el("span", { class: "v" }, String(t.mastered || 0))),
      el("div", { class: "stat" }, el("span", { class: "k" }, "Came back after a fix"), el("span", { class: "v" }, String(t.reopened || 0)))),
    all.length ? el("div", { class: "lib" },
      el("section", { class: "stack" }, el("div", { class: "lib-tools" }, tabs, el("div", { class: "row" }, skillSel, typeSel)), list),
      analytics(a, data.checks || [])) :
      el("div", { class: "lib" },
        el("section", { class: "panel empty" },
          el("span", { class: "ic" }, icon("check")),
          el("h3", {}, "No mistakes yet. That won't last."),
          el("p", {}, "Every question you miss in practice, a mock or Find my mistake lands here as a named pattern, with how you beat it."),
          el("div", { class: "row" }, el("a", { class: "btn btn-primary", href: "/app/practice" }, "Start practising"), el("a", { class: "btn", href: "/app/ask" }, "Check a question"))),
        analytics(a, data.checks || [])));
}

const EVENT_TEXT = {
  "attempt:practice": ["Missed in practice", "Right in practice"], "attempt:mock": ["Missed in a mock", "Right in a mock"],
  "attempt:check": ["Wrong step found by Find my mistake", "Checked: every line held up"],
  "attempt:remediation:twin": ["Fresh question: missed", "Fresh question: right"], "attempt:remediation:review": ["Delayed review: missed", "Delayed review: right"],
  "attempt:remediation:transfer": ["Transfer question: missed", "Transfer question: right"], "attempt:remediation:retention": ["Retention check: missed", "Retention check: right"],
};
function historyList(events) {
  const rows = events.filter((e) => EVENT_TEXT[e.kind] || e.kind === "hint" || e.kind === "repair");
  if (!rows.length) return null;
  return el("details", { class: "why" }, el("summary", {}, `How you have worked on it (${rows.length})`),
    el("ol", { class: "history" }, rows.map((e) => el("li", { class: e.correct === 1 ? "ok" : e.correct === 0 ? "bad" : "" },
      el("span", { class: "small muted" }, fmtDate(e.at)),
      el("span", {}, e.kind === "hint" ? "Used a hint" : e.kind === "repair" ? (e.correct ? "Rewrote the wrong line correctly" : "Tried to rewrite the wrong line") :
        EVENT_TEXT[e.kind][e.correct ? 1 : 0] + (e.independent === 0 ? " (with help)" : ""))))));
}

/* ---------------------------------------------------------------- the fix loop for one pattern */
export async function fixView({ id }, q, alive) {
  setTitle("Beat this mistake");
  const main = shell(skeleton(320), { narrow: true });
  const back = el("a", { class: "back", href: "/app/mistakes" }, icon("back"), "Mistakes");
  async function round() {
    let n;
    try { n = await post(`/v1/learning/mistakes/${encodeURIComponent(id)}/next`, {}); } catch (e) {
      fill(main, back, el("div", { class: "alert alert-bad", role: "alert" }, e.message));
      return;
    }
    if (!alive()) return;
    const m = n.mistake, stage = stageOf(m);
    const hist = await get(`/v1/learning/mistakes/${encodeURIComponent(id)}`).then((d) => historyList(d.timeline || [])).catch(() => null);
    if (!alive()) return;
    const head = el("section", { class: "panel fix-head" },
      el("div", { class: "row-between" }, el("span", { class: "pill pill-hl" }, STAGE_NAMES[stage]), el("span", { class: "small muted" }, m.skill_name || "")),
      el("h1", { style: null }, m.evidence === "unclassified" ? `Mistakes in ${m.skill_name}` : m.name),
      track(stage),
      n.key_idea ? el("p", { class: "small" }, el("b", {}, "Key idea: "), prettyMath(n.key_idea)) : null,
      hist);
    if (stage === 4 || m.state === "mastered") {
      fill(main, back, head, el("section", { class: "win" }, el("h3", {}, "Mastered. Gone for good."),
        el("p", {}, "You beat this on fresh questions, after a delay, and in a new context. If it ever comes back, it reopens here."),
        el("div", { class: "row" }, el("a", { class: "btn btn-mark", href: "/app/mistakes" }, "Next mistake"), el("a", { class: "btn btn-on-ink", href: "/app" }, "Today"))));
      return;
    }
    if (!n.item) {
      const waiting = m.next_step && m.next_step.action === "wait";
      fill(main, back, head, el("section", { class: "panel empty" },
        el("span", { class: "ic" }, icon("clock")),
        el("h3", {}, waiting ? "Nice work. Now let it settle." : "No fresh question for this one yet"),
        el("p", {}, waiting ? `Your review unlocks ${fmtDate(m.review_due) || "soon"}. Coming back after a gap is what makes it stick.` : (n.unavailable || "We'll let you know when there's a new question for it.")),
        el("a", { class: "btn btn-primary", href: "/app/mistakes" }, "Back to mistakes")));
      return;
    }
    const step = m.next_step || {};
    fill(main, back, head,
      el("p", { class: "muted" }, step.action === "transfer" ? "Transfer question: same idea, different kind of question." :
        step.action === "review" ? "Review: a fresh question, a few days later." : `A fresh question that sets the same trap. ${step.remaining ? step.remaining + " to go." : ""}`),
      itemPlayer(n.item, {
        cartridge: m.cartridge,
        returnTo: location.pathname,
        submit: async (response) => {
          const r = await post(`/v1/learning/mistakes/${encodeURIComponent(id)}/answer`, { item_id: n.item.id, response });
          const g = r.grade || {};
          const counted = r.correct && r.counted !== false;
          return { ...g, correct: Boolean(r.correct), learning: null,
            headline: r.correct ? (counted ? "Correct, and it counts" : "Correct") : null,
            message: r.message || (r.correct && r.mistake && r.mistake.next_step && r.mistake.next_step.label ? "Next: " + r.mistake.next_step.label : null) };
        },
        next: round,
        nextLabel: "Continue",
      }));
  }
  round();
}
