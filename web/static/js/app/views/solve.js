// The step-by-step solver: the student writes their working one line at a time; code checks every
// line and marks the first one it can prove wrong. Hints come in a ladder; the full solution is a
// last resort. Nothing here asks a model to judge: verdicts come from the checker (POST /v1/guided/*).
"use strict";
import { el, icon, skeleton, questionBlock, prettyMath, busy, errorToast, dialog, fill } from "../ui.js";
import { post } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle } from "../layout.js";
import { startSession } from "./practice.js";

const KEYS = [["x²", "^2"], ["xⁿ", "^"], ["√", "sqrt("], ["π", "pi"], ["×", "*"], ["÷", "/"], ["(", "("], [")", ")"], ["≤", "<="], ["≥", ">="], ["=", " = "]];

const TURN = {
  start: { cls: "t-info", mark: "i" }, progress: { cls: "t-progress", mark: "✓" }, wrong: { cls: "t-wrong", mark: "!" },
  look_again: { cls: "t-look", mark: "?" }, solution: { cls: "t-info", mark: "★" }, error: { cls: "t-look", mark: "!" },
  working: { cls: "t-student", mark: "✎" }, stuck: { cls: "t-student", mark: "✎" },
};

function turnNode(t) {
  const kind = /^hint\d/.test(t.kind) ? "hint" : t.kind;
  const solved = t.who === "prepzy" && /That is right/.test(t.text || "");
  const meta = solved ? { cls: "t-solved", mark: "✓" } : kind === "hint" ? { cls: "t-hint", mark: "💡" } : (TURN[kind] || { cls: "t-info", mark: "i" });
  const title = t.who === "student" ? (kind === "stuck" ? "You asked for a hint" : "You checked your working") :
    kind === "hint" ? "Hint " + t.kind.slice(4) : kind === "wrong" ? "Found the first wrong line" :
      kind === "look_again" ? "Take another look" : kind === "progress" ? "So far, so good" : solved ? "Solved" : null;
  return el("div", { class: "turn " + meta.cls },
    el("span", { class: "ti", "aria-hidden": "true" }, meta.mark),
    el("div", { class: "tb" }, title ? el("b", {}, title) : null,
      t.who === "student" && kind === "working" ? el("pre", {}, t.text) : el("p", {}, prettyMath(t.text))));
}

export async function solveView({ cartridge, item }, q) {
  setTitle("Solve step by step");
  const main = shell(skeleton(380));
  const backTo = q.get("back") && q.get("back").startsWith("/app") ? q.get("back") : "/app/practice";
  let sess;
  try {
    sess = await post("/v1/guided", { cartridge, question_id: item });
  } catch (e) {
    fill(main, el("a", { class: "back", href: backTo }, icon("back"), "Back"),
      el("div", { class: "alert alert-bad", role: "alert" }, e.status === 404 || e.status === 422 ? "This question isn't available for step-by-step solving." : e.message));
    return;
  }

  // ------------------------------------------------ editor
  const ta = el("textarea", { "aria-label": "Your working, one step per line", spellcheck: "false", autocapitalize: "off", autocomplete: "off",
    placeholder: "Write one step per line, e.g.\n3x + 5 = 20\n3x = 15\nx = 5", value: sess.working || "" });
  const gutter = el("div", { class: "gutter", "aria-hidden": "true" });
  let badLine = null;
  const syncGutter = () => {
    const n = Math.max(7, ta.value.split("\n").length + 1);
    fill(gutter, ...Array.from({ length: n }, (_, i) => el("div", { class: i + 1 === badLine ? "bad" : "" }, el("span", {}, String(i + 1)))));
    ta.style.height = "auto";
    ta.style.height = Math.max(224, ta.scrollHeight) + "px";
  };
  ta.addEventListener("input", () => { badLine = null; syncGutter(); });
  ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); checkBtn.click(); } });
  const insert = (text) => {
    const { selectionStart: a, selectionEnd: b, value } = ta;
    ta.value = value.slice(0, a) + text + value.slice(b);
    ta.selectionStart = ta.selectionEnd = a + text.length;
    ta.focus(); ta.dispatchEvent(new Event("input"));
  };
  const keys = el("div", { class: "keys", role: "toolbar", "aria-label": "Maths symbols" },
    KEYS.map(([label, ins]) => el("button", { type: "button", "aria-label": "Insert " + label, onclick: () => insert(ins) }, label)));

  const turns = el("div", { class: "turns", "aria-live": "polite" });
  const after = el("div");
  const checkBtn = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Checking every line…" } }, icon("check"), "Check my steps");
  const hintBtn = el("button", { class: "btn", type: "button", dataset: { busyLabel: "Thinking…" } }, icon("bulb"), "Hint");
  const revealBtn = el("button", { class: "btn btn-ghost", type: "button", dataset: { busyLabel: "Loading…" } }, "Show solution");
  const actions = el("div", { class: "work-actions" }, checkBtn, hintBtn, revealBtn, el("span", { class: "kbd-hint", style: null }, "Ctrl + Enter to check"));

  function apply(s) {
    sess = s;
    fill(turns, ...(s.turns || []).filter((t) => t.kind !== "start" || (s.turns || []).length === 1).map(turnNode));
    const lastWrong = [...(s.turns || [])].reverse().find((t) => t.who === "prepzy");
    const m = lastWrong && lastWrong.kind === "wrong" ? /Line (\d+)/i.exec(lastWrong.text) : null;
    badLine = m ? Number(m[1]) : null;
    syncGutter();
    hintBtn.lastChild.textContent = s.help_level ? `Another hint` : "Hint";
    const done = s.status && s.status !== "open";
    [checkBtn, hintBtn, revealBtn].forEach((b) => { b.disabled = done; });
    ta.readOnly = done;
    fill(after);
    if (s.solution && s.solution.length) {
      after.append(el("section", { class: "panel" },
        el("div", { class: "panel-head" }, el("h2", {}, "Worked solution")),
        el("ol", { class: "stack", style: null }, s.solution.map((l) => el("li", { class: "math" }, prettyMath(l)))),
        s.faster_method ? el("p", { class: "small muted" }, el("b", {}, "Faster: "), prettyMath(s.faster_method)) : null));
    }
    if (done) after.append(finish(s));
  }

  function finish(s) {
    const solved = s.status === "solved";
    const more = el("button", { class: "btn btn-hl", type: "button", dataset: { busyLabel: "Finding questions…" } }, "Practise this skill", icon("arrow"));
    more.addEventListener("click", () => startSession(more, { mode: "skill", skill: s.question.skill, length: 5 }));
    return el("section", { class: "win" },
      el("span", { class: "pill pill-hl" }, solved ? (s.help_level ? "Solved with hints" : "Solved on your own") : "Solution shown"),
      el("h3", {}, solved ? "Every step checks out." : "Now make it stick."),
      el("p", {}, solved ? "The mistake is on your list. Beat it on fresh questions to make it count as fixed."
        : "Reading a solution isn't the same as fixing the mistake. Try fresh questions on this skill while it's fresh."),
      el("div", { class: "row" }, more, el("a", { class: "btn btn-on-ink", href: "/app/mistakes" }, "My mistakes"),
        el("a", { class: "btn btn-on-ink", href: backTo }, "Back")));
  }

  checkBtn.addEventListener("click", () => {
    const working = ta.value.replace(/\s+$/g, "");
    if (!working.trim()) { ta.focus(); return; }
    busy(checkBtn, async () => {
      try { apply(await post(`/v1/guided/${encodeURIComponent(sess.id)}/step`, { working })); } catch (e) { errorToast(e); }
    });
  });
  hintBtn.addEventListener("click", () => busy(hintBtn, async () => {
    try { apply(await post(`/v1/guided/${encodeURIComponent(sess.id)}/hint`, {})); } catch (e) { errorToast(e); }
  }));
  revealBtn.addEventListener("click", async () => {
    const ok = await dialog({ title: "Show the full solution?", body: "You'll learn more if you try one more hint first. If you show the solution, this question won't count as solved on your own.", confirm: "Show solution", cancel: "Keep trying" });
    if (!ok) return;
    busy(revealBtn, async () => {
      try { apply(await post(`/v1/guided/${encodeURIComponent(sess.id)}/reveal`, {})); } catch (e) { errorToast(e); }
    });
  });

  const qv = { ...sess.question, skill_name: null };
  fill(main, 
    el("div", { class: "row-between" }, el("a", { class: "back", href: backTo }, icon("back"), "Back"),
      el("span", { class: "pill" }, EXAMS[cartridge] ? EXAMS[cartridge].name : cartridge)),
    el("div", { class: "page-head" }, el("div", {}, el("h1", {}, "Solve it step by step"),
      el("p", {}, "Write one step per line. Prepzy checks each line with code and shows the first one it can prove wrong."))),
    el("div", { class: "solver" },
      el("section", { class: "qcard", "aria-label": "Question" }, questionBlock(qv),
        qv.choices && Object.keys(qv.choices).length ? el("ul", { class: "stack", style: null }, Object.entries(qv.choices).map(([k, v]) =>
          el("li", { class: "math" }, el("b", {}, k + ". "), prettyMath(v)))) : null),
      el("div", {},
        el("section", { class: "work", "aria-label": "Your working" },
          el("div", { class: "work-head" }, el("h2", {}, "Your working"), el("span", { class: "small muted" }, "End with your answer, e.g. “Answer: B”")),
          el("div", { class: "editor" }, gutter, ta), keys, actions),
        turns, after)));
  apply(sess);
  if (!ta.value && matchMedia("(min-width: 900px)").matches) ta.focus();
}
