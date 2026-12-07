// Mistakes notebook: every named mistake pattern and where it stands on the way to mastered, and the
// fix loop (fresh twin questions, a delayed review, a transfer question) that proves it's gone.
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

function card(m) {
  const stage = stageOf(m);
  const step = m.next_step || {};
  const waiting = step.action === "wait";
  const unnamed = m.evidence === "unclassified";
  return el("article", { class: "mk" + (stage === 4 ? " mastered" : "") },
    el("div", { class: "row-between" },
      el("span", { class: "pill " + (stage === 4 ? "pill-ok" : m.evidence === "confirmed" ? "pill-bad" : "pill-hl") },
        stage === 4 ? "Mastered" : m.evidence === "confirmed" ? "Confirmed pattern" : unnamed ? "Skill gap" : "Suspected"),
      m.occurrences > 1 ? el("span", { class: "small muted" }, `Seen ${m.occurrences} times`) : null),
    el("h3", {}, unnamed ? `Mistakes in ${m.skill_name || "this skill"}` : m.name),
    unnamed ? el("p", { class: "sk" }, "Questions you missed here, with no single named pattern yet") : el("p", { class: "sk" }, m.skill_name || ""),
    track(stage),
    stage === 4 ? el("p", { class: "small muted" }, "Mastered " + fmtDate(m.mastered_at) + ". If it comes back, it reopens.") :
      el("div", { class: "row-between" },
        el("span", { class: "small muted" }, waiting && m.review_due ? `Review unlocks ${fmtDate(m.review_due)}` : step.label || ""),
        waiting ? el("span", { class: "pill" }, "Come back later") :
          el("a", { class: "btn btn-primary btn-sm", href: `/app/mistakes/${encodeURIComponent(m.id)}` }, "Beat it", icon("arrow"))));
}

export async function mistakesView() {
  setTitle("Mistakes");
  const main = shell(el("div", { class: "stack" }, skeleton(60), skeleton(160, 3)));
  let data;
  try { data = await get("/v1/learning/mistakes", { cartridge: state.exam }); } catch (e) { errorToast(e); data = { mistakes: [] }; }
  const all = data.mistakes || [];
  const open = all.filter((m) => m.state !== "mastered");
  const done = all.filter((m) => m.state === "mastered");
  setMistakeCount(open.filter((m) => (m.next_step || {}).action !== "wait").length);
  const ready = open.filter((m) => (m.next_step || {}).action !== "wait");
  const later = open.filter((m) => (m.next_step || {}).action === "wait");
  fill(main, 
    el("div", { class: "page-head" },
      el("div", {}, el("h1", {}, "Your mistakes"), el("p", {}, `${EXAMS[state.exam].name} · every pattern Prepzy found in your answers, and how close you are to beating it.`))),
    el("div", { class: "grid-3" },
      el("div", { class: "stat" }, el("span", { class: "k" }, "To fix now"), el("span", { class: "v" }, String(ready.length))),
      el("div", { class: "stat" }, el("span", { class: "k" }, "Waiting for review"), el("span", { class: "v" }, String(later.length))),
      el("div", { class: "stat" }, el("span", { class: "k" }, "Mastered"), el("span", { class: "v" }, String(done.length)))),
    all.length ? null : el("section", { class: "panel empty" },
      el("span", { class: "ic" }, icon("check")),
      el("h3", {}, "No mistakes yet. That won't last."),
      el("p", {}, "Practise or take a mock. Every question you miss lands here as a named pattern you can beat."),
      el("a", { class: "btn btn-primary", href: "/app/practice" }, "Start practising")),
    ready.length ? el("section", { class: "stack" }, el("h2", {}, "Fix these next"), el("div", { class: "grid-2" }, ready.map(card))) : null,
    later.length ? el("section", { class: "stack" }, el("h2", {}, "Coming back for review"), el("div", { class: "grid-2" }, later.map(card))) : null,
    done.length ? el("section", { class: "stack" }, el("h2", {}, "Mastered"), el("div", { class: "grid-2" }, done.map(card))) : null);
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
    const head = el("section", { class: "panel fix-head" },
      el("div", { class: "row-between" }, el("span", { class: "pill pill-hl" }, STAGE_NAMES[stage]), el("span", { class: "small muted" }, m.skill_name || "")),
      el("h1", { style: null }, m.evidence === "unclassified" ? `Mistakes in ${m.skill_name}` : m.name),
      track(stage),
      n.key_idea ? el("p", { class: "small" }, el("b", {}, "Key idea: "), prettyMath(n.key_idea)) : null);
    if (stage === 4 || m.state === "mastered") {
      fill(main, back, head, el("section", { class: "win" }, el("h3", {}, "Mastered. Gone for good."),
        el("p", {}, "You beat this on fresh questions, after a delay, and in a new context. If it ever comes back, it reopens here."),
        el("div", { class: "row" }, el("a", { class: "btn btn-hl", href: "/app/mistakes" }, "Next mistake"), el("a", { class: "btn btn-on-ink", href: "/app" }, "Today"))));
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
