// Practice: smart (adaptive) sets, practice by skill, and the session player with its summary.
"use strict";
import { el, icon, skeleton, busy, errorToast, toast, fill } from "../ui.js";
import { get, post } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle } from "../layout.js";
import { navigate } from "../router.js";
import { itemPlayer, progressHeader } from "./player.js";

const LEVEL = { new: "Not started", learning: "Learning", practising: "Practising", "review due": "Review due", mastered: "Strong" };

export async function startSession(btn, body) {
  return busy(btn, async () => {
    try {
      const s = await post("/v1/practice/sessions", { cartridge: state.exam, ...body });
      navigate(`/app/practice/s/${encodeURIComponent(s.session_id)}`);
    } catch (e) { errorToast(e); }
  });
}

export async function practiceHome() {
  setTitle("Practice");
  const exam = EXAMS[state.exam];
  const main = shell(el("div", { class: "stack" }, skeleton(150), skeleton(60, 4)));
  let mastery = [], active = [];
  try {
    [mastery, active] = await Promise.all([
      get("/v1/mastery", { cartridge: state.exam }),
      get("/v1/practice/sessions/active").then((r) => r.sessions || []).catch(() => []),
    ]);
  } catch (e) { errorToast(e); }
  const resume = active.find((s) => s.cartridge === state.exam && s.mode !== "diagnostic");
  const smartBtn = el("button", { class: "btn btn-hl btn-lg", type: "button", dataset: { busyLabel: "Picking questions…" } }, icon("bolt"), "Start a smart set");
  smartBtn.addEventListener("click", () => startSession(smartBtn, { mode: "adaptive", length: 10 }));

  const areas = new Map();
  for (const m of mastery) {
    if (!areas.has(m.area)) areas.set(m.area, []);
    areas.get(m.area).push(m);
  }
  const skillRow = (m) => {
    const pct = Math.round((m.expected_success ?? 0) * 100);
    const btn = el("button", { class: "btn btn-sm", type: "button", dataset: { busyLabel: "Starting…" }, "aria-label": "Practise " + m.name }, "Practise");
    btn.addEventListener("click", () => startSession(btn, { mode: "skill", skill: m.skill, length: 8 }));
    // no bar until there are answers: a starting guess is not a level
    const bar = el("div", { class: "bar " + (pct >= 75 ? "ok" : ""), "aria-hidden": "true" }, el("i"));
    bar.firstChild.style.width = (m.answers ? Math.max(4, pct) : 0) + "%";
    return el("li", { class: "skill-row" },
      el("div", { class: "txt" },
        el("b", {}, m.name),
        el("span", {}, (LEVEL[m.level] || m.level || "") + (m.answers ? ` · ${m.answers} answered` : "") + (m.open_patterns ? ` · ${m.open_patterns} open mistake${m.open_patterns > 1 ? "s" : ""}` : "")),
        bar),
      btn);
  };
  fill(main, 
    el("div", { class: "page-head" }, el("div", {}, el("h1", {}, "Practice"), el("p", {}, `${exam.name} · questions pick themselves around your weakest, highest-value skills.`))),
    resume ? el("div", { class: "alert alert-hl", role: "note" },
      el("span", {}, `You have an unfinished set (${resume.answered} of ${resume.length} answered).`),
      el("a", { class: "btn btn-sm btn-primary", href: `/app/practice/s/${encodeURIComponent(resume.session_id)}` }, "Resume")) : null,
    el("section", { class: "next-card" },
      el("span", { class: "k" }, "Smart practice"),
      el("h2", {}, "10 questions, chosen for you."),
      el("p", {}, "Adaptive: it gets harder as you get them right and focuses on the skills worth the most points on your exam. Got one wrong? You'll fix it step by step."),
      smartBtn),
    el("section", { class: "panel" },
      el("div", { class: "panel-head" }, el("h2", {}, "Practise a skill"), el("span", { class: "small muted" }, "Level is a practice estimate from your answers")),
      mastery.length ? el("div", { class: "stack" }, [...areas.entries()].map(([area, rows]) =>
        el("div", { class: "skill-area" }, el("h3", { class: "label-k" }, area), el("ul", { class: "skill-grid" }, rows.map(skillRow)))))
        : el("p", { class: "muted" }, "Skills load here once the question bank is available.")));
}

/* ---------------------------------------------------------------- session */
export async function sessionView({ sid }, q, alive) {
  setTitle("Practice set");
  const main = shell(skeleton(320), { narrow: true });
  const back = el("a", { class: "back", href: "/app/practice" }, icon("back"), "Practice");
  async function next() {
    let n;
    try { n = await get(`/v1/practice/sessions/${encodeURIComponent(sid)}/next`); } catch (e) {
      fill(main, back, el("div", { class: "alert alert-bad" }, e.status === 404 ? "This practice set doesn't exist any more." : e.message));
      return;
    }
    if (!alive()) return;
    if (n.done || !n.item) return summary();
    const it = n.item;
    const header = progressHeader((it.position || 1) - 1, it.total || 10, "Set progress");
    fill(main, back, itemPlayer(it, {
      header,
      cartridge: state.exam,
      returnTo: location.pathname,
      submit: (response, seconds) => post(`/v1/practice/sessions/${encodeURIComponent(sid)}/answer`, { item_id: it.id, response, seconds }),
      next,
      nextLabel: it.position >= it.total ? "See results" : "Next question",
    }));
  }
  async function summary() {
    let s;
    try { s = await get(`/v1/practice/sessions/${encodeURIComponent(sid)}/summary`); } catch (e) { return errorToast(e); }
    if (!alive()) return;
    const right = s.correct ?? s.right ?? 0, total = s.answered ?? s.total ?? 0;
    const pct = total ? Math.round((right / total) * 100) : 0;
    const wrongs = s.mistakes || [];
    fill(main, back,
      el("section", { class: "win" },
        el("span", { class: "pill pill-hl" }, "Set complete"),
        el("h3", {}, `${right} of ${total} correct`),
        el("p", {}, pct >= 80 ? "Strong set. Prepzy will push the difficulty up next time." : wrongs.length ? "Every miss is now on your mistakes list. Fix them while they're fresh: that's where the points are." : "Keep going. Each set sharpens your plan."),
        el("div", { class: "row" },
          el("a", { class: "btn btn-hl", href: "/app/mistakes" }, "Fix my mistakes"),
          el("a", { class: "btn btn-on-ink", href: "/app/practice" }, "Another set"))),
      wrongs.length ? el("section", { class: "panel" },
        el("div", { class: "panel-head" }, el("h2", {}, "Questions to revisit")),
        el("ul", { class: "plan-list" }, wrongs.map((w) => el("li", {},
          el("a", { class: "plan-item", href: `/app/solve/${encodeURIComponent(state.exam)}/${encodeURIComponent(w.item_id || w.id)}` },
            el("span", { class: "ic bad" }, icon("x")),
            el("span", { class: "txt" }, el("b", {}, w.name || "A question you missed"), el("span", {}, "Solve it step by step")),
            el("span", { class: "go" }, icon("arrow"))))))) : null);
    toast("Set saved to your progress.", "ok");
  }
  next();
}
