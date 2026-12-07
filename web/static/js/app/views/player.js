// One question at a time: question, answer input, check, feedback, then "find my mistake" or next.
// Used by practice sets, the diagnostic and the mistake-fixing loop.
"use strict";
import { el, icon, questionBlock, answerInput, answerKeys, solutionDetails, prettyMath, busy, errorToast, fill } from "../ui.js";

/**
 * @param item      the served item (id, question, choices, answer_format, ...)
 * @param opts.submit async (response, seconds) => result from the server
 * @param opts.next   () => void, called by "Next question"
 * @param opts.cartridge the exam section, for the step-by-step link
 * @param opts.header optional node above the card (progress)
 * @param opts.nextLabel label for the next button
 * @param opts.allowSolve offer the step-by-step solver on a wrong answer (default true)
 * @param opts.quiet     diagnostic mode: no solution, short feedback
 */
export function itemPlayer(item, opts) {
  const started = performance.now();
  const input = answerInput(item, { onSubmit: () => checkBtn.click() });
  const fb = el("div", { "aria-live": "polite" });
  const checkBtn = el("button", { class: "btn btn-primary btn-lg", type: "button", disabled: true, dataset: { busyLabel: "Checking…" } }, "Check answer");
  const skipBtn = opts.skip ? el("button", { class: "btn btn-ghost", type: "button", onclick: opts.skip }, opts.skipLabel || "Skip") : null;
  input.onChange(() => { checkBtn.disabled = !input.filled(); });
  const actions = el("div", { class: "qactions" }, checkBtn, skipBtn,
    item.choices && Object.keys(item.choices).length ? el("span", { class: "kbd-hint" }, "Tip: press A–E to choose, Enter to check") : null);
  const card = el("section", { class: "qcard", "aria-label": "Question" }, questionBlock(item), input.node, actions, fb);

  checkBtn.addEventListener("click", () => {
    if (!input.filled() || checkBtn.disabled) return;
    busy(checkBtn, async () => {
      let res;
      try {
        res = await opts.submit(input.value(), Math.round((performance.now() - started) / 1000));
      } catch (e) { errorToast(e); return; }
      actions.remove();
      const correctKeys = answerKeys(res.correct_answer);
      input.lock(correctKeys.length ? correctKeys : null, input.value());
      fill(fb, feedback(item, res, opts));
      const nb = fb.querySelector("[data-next]");
      if (nb) nb.focus({ preventScroll: false });
      fb.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "nearest" });
    });
  });
  if (input.focus && matchMedia("(min-width: 900px)").matches) setTimeout(() => input.focus(), 50);
  return el("div", { class: "stack" }, opts.header || null, card);
}

export function feedback(item, res, opts) {
  const nextBtn = opts.next ? el("button", { class: "btn " + (res.correct ? "btn-primary" : ""), type: "button", "data-next": true, onclick: opts.next },
    opts.nextLabel || "Next question", icon("arrow")) : null;
  // "after" is an extra way out once the answer is in (e.g. "Stop here and see results" in the diagnostic)
  const afterBtn = opts.after ? el("button", { class: "btn btn-ghost", type: "button", onclick: opts.after.onclick }, opts.after.label) : null;
  if (res.correct) {
    return el("div", { class: "feedback ok" },
      el("h3", {}, el("span", { class: "dotc" }, "✓"), res.headline || "Correct"),
      res.message ? el("p", { class: "why" }, res.message) : null,
      opts.quiet ? null : solutionDetails(res.solution, res.faster_method, { label: "Compare with the worked solution" }),
      el("div", { class: "qactions" }, nextBtn, afterBtn));
  }
  const learn = res.learning;
  const named = learn && learn.evidence && learn.evidence !== "unclassified" ? learn.name : null;
  const solveHref = opts.cartridge ? `/app/solve/${encodeURIComponent(opts.cartridge)}/${encodeURIComponent(item.id)}` : null;
  return el("div", { class: "feedback bad" },
    el("h3", {}, el("span", { class: "dotc" }, "✕"), "Not quite"),
    res.correct_answer ? el("p", {}, "The answer is ", el("b", { class: "math" }, prettyMath(res.correct_answer)), ".") : null,
    res.why ? el("p", { class: "why" }, prettyMath(res.why)) : null,
    res.corrected_step ? el("p", { class: "small" }, el("b", {}, "The step that fixes it: "), el("span", { class: "math" }, prettyMath(res.corrected_step))) : null,
    named ? el("div", {}, el("span", { class: "pill pill-hl" }, "Mistake pattern: " + named)) : null,
    !opts.quiet && opts.allowSolve !== false && solveHref ? el("div", { class: "cta-box" },
      el("p", {}, el("b", {}, "Don't just read the answer. "), "Write your working and Prepzy will show you the exact line where it went wrong, with hints until you get it."),
      el("div", { class: "row" },
        el("a", { class: "btn btn-primary", href: solveHref + (opts.returnTo ? "?back=" + encodeURIComponent(opts.returnTo) : "") }, icon("pencil"), "Find my mistake, step by step"))) : null,
    opts.quiet ? null : solutionDetails(res.solution, res.faster_method),
    el("div", { class: "qactions" }, nextBtn, afterBtn));
}

export function progressHeader(done, total, label) {
  const pct = total ? Math.round((done / total) * 100) : 0;
  const bar = el("div", { class: "bar hl", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": String(total), "aria-valuenow": String(done), "aria-label": label || "Progress" }, el("i"));
  bar.firstChild.style.width = pct + "%";
  return el("div", { class: "sess-top" }, bar, el("span", { class: "count" }, `${Math.min(done + 1, total)} of ${total}`));
}
