// Find my mistake: a chat that takes a question and the student's working (typed, spoken or photographed),
// shows the first line that is provably wrong, and then coaches the fix one step at a time.
//
// Guardrails: nothing is sent until the student presses Send or Check. A photo is read once, shown as text the
// student corrects, and only then checked (one metered check for the whole read-and-check). Hints, the corrected
// step and the full solution come from the check already made: asking for them costs nothing and calls nothing.
"use strict";
import { el, icon, fill, prettyMath, errorToast, toast, busy } from "../ui.js";
import { post, upload } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle } from "../layout.js";
import { startSession } from "./practice.js";

const STORE = "pz_ask";               // this tab only: the conversation survives moving around the app
const MAX_PAGES = 4;
const EXAMPLES = {
  sat_math: { q: "If 3x + 5 = 20, what is the value of x?", w: "3x + 5 = 20\n3x = 20 + 5\nx = 25/3" },
  gre_quant: { q: "A tank was 45 percent full of dye. After 6 quarts of dye were added, it was 60 percent full. What is the capacity of the tank, in quarts?", w: "0.45t + 6 = 0.60t\n6 = 0.15t\nt = 6 × 0.15\nt = 0.9" },
  gmat_quant: { q: "The average of 5 numbers is 18. If the number 30 is removed, what is the average of the remaining 4 numbers?", w: "sum = 5 × 18 = 90\nsum = 90 − 30 = 60\na = 60/5 = 12" },
};

/* ------------------------------------------------------------------ conversation state */
const blank = () => ({ stage: "question", question: "", questionPhoto: null, working: [], wrongLine: null, result: null, msgs: [] });
let convo = load();
let pending = [];                    // photos attached in the composer: { file, url }

function load() {
  try { const c = JSON.parse(sessionStorage.getItem(STORE) || "null"); if (c && c.msgs && c.cart === state.exam) return c; } catch { /* start fresh */ }
  return { ...blank(), cart: state.exam };
}
function save() {
  const { questionPhoto, ...rest } = convo;          // photos are never kept: they stay on the device only while needed
  try { sessionStorage.setItem(STORE, JSON.stringify({ ...rest, questionPhoto: null, cart: state.exam })); } catch { /* full */ }
}
function reset() { convo = { ...blank(), cart: state.exam }; pending = []; save(); }

/* ------------------------------------------------------------------ spoken maths (dictation) */
const SPOKEN = [
  [/\b(new|next) line\b/gi, "\n"], [/\bis equal to\b|\bequals\b|\bequal to\b/gi, "="],
  [/\bplus\b/gi, "+"], [/\bminus\b/gi, "−"], [/\btimes\b|\bmultiplied by\b/gi, "×"],
  [/\bdivided by\b|\bover\b/gi, "/"], [/\bsquared\b/gi, "^2"], [/\bcubed\b/gi, "^3"],
  [/\bto the power of\b|\bto the\b/gi, "^"], [/\bsquare root of\b|\broot\b/gi, "√"],
  [/\bopen bracket\b|\bopen paren(thesis)?\b/gi, "("], [/\bclose bracket\b|\bclose paren(thesis)?\b/gi, ")"],
  [/\bpercent\b/gi, "%"], [/\bpi\b/gi, "π"], [/\bpoint\b/gi, "."],
  [/\bzero\b/gi, "0"], [/\bone\b/gi, "1"], [/\btwo\b/gi, "2"], [/\bthree\b/gi, "3"], [/\bfour\b/gi, "4"],
  [/\bfive\b/gi, "5"], [/\bsix\b/gi, "6"], [/\bseven\b/gi, "7"], [/\beight\b/gi, "8"], [/\bnine\b/gi, "9"], [/\bten\b/gi, "10"],
];
export function spokenToMaths(text) {
  let s = ` ${text} `;
  for (const [re, rep] of SPOKEN) s = s.replace(re, rep);
  return s.replace(/(\d) (?=\d)/g, "$1").replace(/[ \t]+/g, " ").replace(/ *\n */g, "\n").trim();
}

/* ------------------------------------------------------------------ photos */
async function shrink(file) {
  // phones take 4-12 MB photos; 2000 px is plenty to read handwriting and keeps the upload quick
  try {
    const bmp = await createImageBitmap(file);
    const k = Math.min(1, 2000 / Math.max(bmp.width, bmp.height));
    if (k === 1 && file.size < 2.5e6) return file;
    const c = document.createElement("canvas");
    c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
    const blob = await new Promise((r) => c.toBlob(r, "image/jpeg", 0.88));
    return blob ? new File([blob], "photo.jpg", { type: "image/jpeg" }) : file;
  } catch { return file; }
}

/* ------------------------------------------------------------------ messages */
function linesBlock(lines, { wrong = null, statuses = null } = {}) {
  return el("ol", { class: "c-lines" }, lines.map((t, i) => {
    const st = statuses ? statuses[i] : null;
    const isWrong = wrong != null && i + 1 === wrong;
    const after = wrong != null && i + 1 > wrong;
    return el("li", { class: isWrong ? "bad" : st === "ok" ? "ok" : after ? "after" : "" },
      el("span", { class: "ln" }, String(i + 1)),
      el("span", { class: "m math" }, prettyMath(t)),
      isWrong ? el("span", { class: "c-mk bad", "aria-label": "first wrong line" }, icon("x"))
        : st === "ok" ? el("span", { class: "c-mk ok", "aria-label": "proven" }, icon("check")) : el("span", { class: "c-mk" }));
  }));
}

function bubble(m) {
  if (m.role === "me") {
    return el("div", { class: "msg me" }, el("div", { class: "b" },
      m.photos ? el("div", { class: "c-photos" }, Array.from({ length: m.photos }, () => el("span", { class: "c-photo-ph" }, icon("image")))) : null,
      m.kind === "working" ? linesBlock(m.lines) : m.text ? el("p", { class: "c-text" }, prettyMath(m.text)) : null));
  }
  const body = el("div", { class: "b" });
  if (m.kind === "result") body.append(...resultParts(m));
  else if (m.kind === "lines") body.append(el("p", {}, m.text), linesBlock(m.lines, { wrong: m.wrong }));
  else if (m.kind === "list") body.append(el("p", {}, m.text), el("ol", { class: "c-sol" }, m.items.map((t) => el("li", { class: "math" }, prettyMath(t)))));
  else body.append(...String(m.text).split("\n\n").map((p) => el("p", {}, prettyMath(p))));
  return el("div", { class: "msg ai" + (m.tone ? " " + m.tone : "") }, el("span", { class: "av", "aria-hidden": "true" }, icon("sparkles")), body);
}

function resultParts(m) {
  const r = m.r;
  const fw = r.first_wrong_step;
  const out = [];
  if (r.verdict === "correct") {
    out.push(el("p", { class: "c-head ok" }, el("span", { class: "dot ok" }, icon("check")), "Every line holds up."),
      el("p", {}, r.headline));
  } else if (fw) {
    out.push(el("p", { class: "c-head bad" }, el("span", { class: "dot bad" }, icon("x")), `Line ${fw.line_number} is where it goes wrong.`),
      el("p", {}, fw.reason));
    if (fw.evidence) out.push(el("p", { class: "c-ev" }, "Check it yourself: " + fw.evidence));
  } else {
    out.push(el("p", { class: "c-head" }, r.headline));
    (r.notes || []).slice(0, 2).forEach((n) => out.push(el("p", { class: "small muted" }, n)));
  }
  const lines = (r.lines || []).map((l) => l.text);
  if (lines.length) out.push(linesBlock(lines, { wrong: fw ? fw.line_number : null, statuses: (r.lines || []).map((l) => l.status) }));
  const pattern = r.question && r.question.skill_name;
  if (fw && fw.misconception || pattern) {
    out.push(el("div", { class: "c-tags" },
      pattern ? el("span", { class: "pill" }, pattern) : null,
      fw && fw.error_type ? el("span", { class: "pill pill-bad" }, { concept: "Concept", slip: "Slip", misread: "Misread", strategy: "Strategy" }[fw.error_type] || fw.error_type) : null,
      r.attempt_id || r.misconception ? el("span", { class: "pill pill-hl" }, icon("book"), "Saved to your notebook") : null));
  }
  if (r.ai_paused) out.push(el("p", { class: "small muted" }, r.ai_paused));
  return out;
}

/* ------------------------------------------------------------------ the view */
export async function askView() {
  setTitle("Find my mistake");
  if (convo.cart !== state.exam) reset();
  const exam = EXAMS[state.exam];
  const scroll = el("div", { class: "chat-scroll", "aria-live": "polite" });
  const actions = el("div", { class: "c-actions" });
  const chips = el("div", { class: "c-attach" });
  const ta = el("textarea", { class: "c-input", rows: "1", "aria-label": "Message", maxlength: "4000" });
  const fileIn = el("input", { type: "file", accept: "image/*", multiple: true, hidden: true });
  const camIn = el("input", { type: "file", accept: "image/*", capture: "environment", hidden: true });
  const sendBtn = el("button", { class: "c-send", type: "submit", "aria-label": "Send" }, icon("send"));
  const photoBtn = el("button", { class: "c-tool", type: "button", "aria-label": "Add a photo", title: "Add a photo" }, icon("image"));
  const camBtn = el("button", { class: "c-tool c-cam", type: "button", "aria-label": "Take a photo", title: "Take a photo" }, icon("camera"));
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  const micBtn = Speech ? el("button", { class: "c-tool", type: "button", "aria-label": "Dictate", title: "Speak your maths", "aria-pressed": "false" }, icon("mic")) : null;
  const form = el("form", { class: "composer" }, chips,
    el("div", { class: "c-row" }, el("div", { class: "c-tools" }, photoBtn, camBtn, micBtn), ta, sendBtn), fileIn, camIn);
  const note = el("p", { class: "c-note" }, `Checking against ${exam.name}. A line is only marked wrong when the maths engine proves it.`);
  const newBtn = el("button", { class: "btn btn-sm", type: "button" }, icon("plus"), "New question");
  newBtn.addEventListener("click", () => { reset(); paint(); ta.focus(); });

  const head = el("header", { class: "chat-head" },
    el("div", {}, el("h1", {}, "Find my mistake"), el("p", { class: "muted small" }, "Send a question and your working. Type it, say it or snap it.")),
    newBtn);
  const main = shell(el("div", { class: "chat" }, head, scroll, el("div", { class: "chat-dock" }, actions, form, note)), { chat: true });

  /* ---------------- composer behaviour */
  const grow = () => { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight, 220) + "px"; };
  ta.addEventListener("input", grow);
  ta.addEventListener("keydown", (e) => {
    // a question is one message (Enter sends); working is several lines (Enter is a new line, Ctrl+Enter sends)
    if (e.key === "Enter" && ((e.ctrlKey || e.metaKey) || (!e.shiftKey && convo.stage === "question"))) { e.preventDefault(); form.requestSubmit(); }
  });
  const addFiles = async (files) => {
    for (const f of [...files].slice(0, MAX_PAGES - pending.length)) {
      if (!f.type.startsWith("image/")) continue;
      const small = await shrink(f);
      pending.push({ file: small, url: URL.createObjectURL(small) });
    }
    paintChips();
  };
  photoBtn.addEventListener("click", () => fileIn.click());
  camBtn.addEventListener("click", () => camIn.click());
  fileIn.addEventListener("change", () => { addFiles(fileIn.files); fileIn.value = ""; });
  camIn.addEventListener("change", () => { addFiles(camIn.files); camIn.value = ""; });
  ta.addEventListener("paste", (e) => { const fs = [...(e.clipboardData || {}).files || []]; if (fs.length) { e.preventDefault(); addFiles(fs); } });
  form.addEventListener("dragover", (e) => { e.preventDefault(); form.classList.add("drop"); });
  form.addEventListener("dragleave", () => form.classList.remove("drop"));
  form.addEventListener("drop", (e) => { e.preventDefault(); form.classList.remove("drop"); addFiles(e.dataTransfer.files); });

  if (micBtn) {
    let rec = null;
    micBtn.addEventListener("click", () => {
      if (rec) { rec.stop(); return; }
      rec = new Speech(); rec.lang = "en-US"; rec.interimResults = false; rec.continuous = true;
      const base = ta.value;
      let heard = "";
      rec.onresult = (e) => { for (let i = e.resultIndex; i < e.results.length; i++) if (e.results[i].isFinal) heard += " " + e.results[i][0].transcript;
        ta.value = (base ? base + (convo.stage === "question" ? " " : "\n") : "") + spokenToMaths(heard); grow(); };
      rec.onend = () => { rec = null; micBtn.setAttribute("aria-pressed", "false"); micBtn.classList.remove("live"); };
      rec.onerror = (e) => { if (e.error === "not-allowed") toast("Allow the microphone for Prepzy to dictate.", "bad"); };
      micBtn.setAttribute("aria-pressed", "true"); micBtn.classList.add("live");
      rec.start();
    });
  }

  function paintChips() {
    fill(chips, pending.map((p, i) => el("span", { class: "chip-ph" }, el("img", { src: p.url, alt: `Photo ${i + 1}` }),
      el("button", { type: "button", "aria-label": `Remove photo ${i + 1}`, onclick: () => { URL.revokeObjectURL(p.url); pending.splice(i, 1); paintChips(); } }, icon("x")))));
    chips.hidden = !pending.length;
    sendBtn.disabled = !ta.value.trim() && !pending.length;
  }
  ta.addEventListener("input", () => { sendBtn.disabled = !ta.value.trim() && !pending.length; });

  /* ---------------- the conversation */
  const say = (m) => { convo.msgs.push(m); save(); };

  function placeholder() {
    const small = matchMedia("(max-width:640px)").matches;
    if (convo.stage === "question") return pending.length ? "Add a note, or just send" : small ? "Type the question or add a photo" : "Paste or type the question, or add a photo of it…";
    if (convo.stage === "working") return small ? "Your working, one step per line" : "Your working, one step per line. Or add photos of your page.";
    if (convo.stage === "fix") return `Rewrite line ${convo.wrongLine} and the steps after it…`;
    return "Ask about another question…";
  }

  function paint() {
    const empty = !convo.msgs.length;
    const intro = empty ? el("section", { class: "c-intro" },
      el("span", { class: "c-orb", "aria-hidden": "true" }, icon("sparkles")),
      el("h2", {}, "Where did it go wrong?"),
      el("p", {}, `Send any ${exam.short} maths question and how you solved it. Prepzy finds the exact line that breaks, then helps you fix it yourself.`),
      el("div", { class: "c-starts" },
        startCard("camera", "Snap your page", "Photograph the question and your working.", () => camIn.click()),
        startCard("pencil", "Type it in", "Paste the question, then your steps.", () => ta.focus()),
        startCard("sparkles", "See an example", `A real ${exam.short} slip, checked.`, example))) : null;
    fill(scroll, intro, convo.msgs.map(bubble));
    ta.placeholder = placeholder();
    paintActions();
    paintChips();
    requestAnimationFrame(() => { scroll.scrollTop = scroll.scrollHeight; });
  }

  function startCard(ic, title, sub, onclick) {
    return el("button", { class: "c-start", type: "button", onclick }, el("span", { class: "ic" }, icon(ic)), el("b", {}, title), el("span", {}, sub));
  }

  function example() {
    const ex = EXAMPLES[state.exam];
    convo.question = ex.q; convo.stage = "working";
    say({ role: "me", text: ex.q });
    say({ role: "ai", text: "Got the question. Now send your working, one step per line." });
    ta.value = ex.w; grow(); sendBtn.disabled = false;
    paint(); ta.focus();
  }

  function paintActions() {
    const r = convo.result, fw = r && r.first_wrong_step, ex = r && r.explanation || {};
    const btns = [];
    const add = (label, ic, fn, cls = "") => btns.push(el("button", { class: "btn btn-sm " + cls, type: "button", onclick: fn }, icon(ic), label));
    if (r && convo.stage === "fix") {
      if (fw && fw.hint && !convo.usedHint) add("Hint", "bulb", () => { convo.usedHint = true; say({ role: "ai", text: fw.hint }); paint(); });
      if (ex.what_went_wrong && !convo.usedWhy) add("Why is it wrong?", "ask", () => { convo.usedWhy = true; say({ role: "ai", text: ex.what_went_wrong }); paint(); });
      if (ex.corrected_step && !convo.usedFix) add("Show the right step", "edit", () => { convo.usedFix = true; say({ role: "ai", text: `Line ${convo.wrongLine} should be:\n\n${ex.corrected_step}\n\nCarry on from there. Send the rest of your steps.` }); paint(); });
      if ((ex.full_solution || []).length && !convo.usedSol) add("Full solution", "book", () => { convo.usedSol = true; say({ role: "ai", kind: "list", text: "Here is a full solution" + (ex.correct_answer ? `. Answer: ${ex.correct_answer}.` : "."), items: ex.full_solution }); paint(); });
    }
    if (r && (convo.stage === "fix" || convo.stage === "done")) {
      const q = r.question || {};
      if (q.question_id && q.matched_by === "id" || q.question_id && (q.match_score || 0) >= 0.9) {
        btns.push(el("a", { class: "btn btn-sm", href: `/app/solve/${encodeURIComponent(q.cartridge || state.exam)}/${encodeURIComponent(q.question_id)}` }, icon("pencil"), "Guided solver"));
      }
      if (q.skill) {
        const b = el("button", { class: "btn btn-sm btn-primary", type: "button", dataset: { busyLabel: "Picking questions…" } }, icon("bolt"), `Practise ${q.skill_name || "this skill"}`);
        b.addEventListener("click", () => startSession(b, { mode: "skill", skill: q.skill, length: 6 }));
        btns.push(b);
      }
    }
    fill(actions, btns);
    actions.hidden = !btns.length;
  }

  /* ---------------- send */
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = ta.value.trim();
    if (!text && !pending.length) return;
    const photos = pending.slice(); pending = [];
    ta.value = ""; grow();

    if (convo.stage === "question" || convo.stage === "done") {
      if (convo.stage === "done") { const keep = convo.msgs; reset(); convo.msgs = keep; }
      if (photos.length > 1) toast("Using the first photo for the question. Add your working photos next.");
      convo.question = text; convo.questionPhoto = photos[0] ? photos[0].file : null;
      say({ role: "me", text: text || "", photos: photos[0] ? 1 : 0 });
      convo.stage = "working";
      say({ role: "ai", text: photos[0] && !text ? "Got the photo of the question. Now send your working: type the steps, one per line, or add photos of your page." : "Got it. Now send your working, one step per line. Photos of your page work too." });
      paint(); ta.focus();
      return;
    }

    if (convo.stage === "working") {
      const lines = text.split("\n").map((s) => s.trim()).filter(Boolean);
      say(photos.length ? { role: "me", text: text, photos: photos.length } : { role: "me", kind: "working", lines });
      paint();
      if (photos.length || convo.questionPhoto) await readPhotos(photos, text);
      else await runCheck(lines);
      return;
    }

    if (convo.stage === "fix") {
      const fixLines = text.split("\n").map((s) => s.trim()).filter(Boolean);
      const lines = convo.working.slice(0, convo.wrongLine - 1).concat(fixLines);
      say({ role: "me", kind: "working", lines: fixLines });
      paint();
      await runCheck(lines, { retry: true });
    }
  });

  async function thinking(label, fn) {
    const t = el("div", { class: "msg ai thinking" }, el("span", { class: "av", "aria-hidden": "true" }, icon("sparkles")),
      el("div", { class: "b" }, el("span", { class: "dots" }, el("i"), el("i"), el("i")), el("span", { class: "small muted" }, label)));
    scroll.append(t); scroll.scrollTop = scroll.scrollHeight;
    form.classList.add("busy"); sendBtn.disabled = true;
    try { return await fn(); } finally { t.remove(); form.classList.remove("busy"); sendBtn.disabled = false; }
  }

  async function readPhotos(photos, typed) {
    const fd = new FormData();
    fd.append("cartridge", state.exam);
    if (convo.question) fd.append("question_text", convo.question);
    if (convo.questionPhoto) fd.append("question_photo", convo.questionPhoto, "question.jpg");
    photos.forEach((p, i) => fd.append("photos", p.file, `page-${i + 1}.jpg`));
    if (!photos.length && typed) fd.append("working_text", typed);
    let read;
    try {
      read = await thinking(photos.length ? "Reading your handwriting…" : "Reading the question…", () => upload("/v1/check/photo/preview", fd));
    } catch (err) {
      say({ role: "ai", tone: "warn", text: (err && err.message) || "That photo could not be read. Try a sharper, brighter photo, or type it." });
      paint(); return;
    } finally { photos.forEach((p) => URL.revokeObjectURL(p.url)); }
    convo.questionPhoto = null;
    reviewCard(read);
  }

  function reviewCard(read) {
    // the student confirms what was read before anything is judged
    const qBox = read.question_text && !convo.question ? el("textarea", { class: "input c-edit", rows: "3", "aria-label": "Question as read" }, read.question_text) : null;
    const wBox = el("textarea", { class: "input c-edit mono", rows: String(Math.max(3, read.lines.length + 1)), "aria-label": "Working as read" },
      read.lines.map((l) => l.text).join("\n"));
    const unsure = read.lines.map((l, i) => l.needs_attention ? i + 1 : null).filter(Boolean);
    const go = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Checking…" } }, icon("check"), "Check my working");
    const card = el("div", { class: "msg ai" }, el("span", { class: "av", "aria-hidden": "true" }, icon("sparkles")),
      el("div", { class: "b review" },
        el("p", {}, "Here's what I read. Fix anything I got wrong, then check."),
        qBox ? el("label", { class: "label" }, "Question") : null, qBox,
        el("label", { class: "label" }, "Your working"), wBox,
        unsure.length ? el("p", { class: "small c-warn" }, `I'm not sure about line${unsure.length > 1 ? "s" : ""} ${unsure.join(", ")}. Please check ${unsure.length > 1 ? "them" : "it"}.`) : null,
        el("div", { class: "row" }, go)));
    scroll.append(card); scroll.scrollTop = scroll.scrollHeight;
    go.addEventListener("click", () => busy(go, async () => {
      const lines = wBox.value.split("\n").map((s) => s.trim()).filter(Boolean);
      if (!lines.length) { toast("Add at least one line of working.", "bad"); return; }
      const q = qBox ? qBox.value.trim() : convo.question;
      if (qBox) { convo.question = q; }
      let r;
      try { r = await post("/v1/check/photo/confirm", { preview_id: read.preview_id, working: lines.join("\n"), question_text: q || undefined }); }
      catch (err) { errorToast(err); return; }
      card.remove();
      if (qBox) say({ role: "me", text: q });
      say({ role: "me", kind: "working", lines });
      handleResult(r, lines);
    }));
  }

  async function runCheck(lines, { retry = false } = {}) {
    let r;
    try {
      r = await thinking("Checking every line…", () => post("/v1/check", { cartridge: state.exam, question_text: convo.question, working: lines.join("\n") }));
    } catch (err) {
      say({ role: "ai", tone: "warn", text: (err && err.message) || "That check didn't go through. Please try again." });
      if (retry) convo.stage = "fix";
      paint(); return;
    }
    handleResult(r, lines, { retry });
  }

  function handleResult(r, lines, { retry = false } = {}) {
    convo.result = r; convo.working = (r.lines || []).length ? r.lines.map((l) => l.text) : lines;
    convo.usedHint = convo.usedWhy = convo.usedFix = convo.usedSol = false;
    say({ role: "ai", kind: "result", r });
    const fw = r.first_wrong_step;
    if (r.verdict === "correct") {
      convo.stage = "done";
      say({ role: "ai", tone: "good", text: retry ? "That's it. You found and fixed the mistake yourself, which is what makes it stick. Practise the skill once more so it's still there on test day." : "Nothing to fix here. Send another question whenever you like." });
    } else if (fw) {
      convo.stage = "fix"; convo.wrongLine = fw.line_number;
      const okPart = fw.line_number === 1 ? "The very first step needs another look." : fw.line_number === 2 ? "Line 1 holds up." : `Lines 1 to ${fw.line_number - 1} hold up.`;
      say({ role: "ai", text: `${okPart} Rewrite line ${fw.line_number} and carry on from there. Stuck? Ask for a hint.` });
    } else {
      convo.stage = "done";
      say({ role: "ai", text: "I couldn't prove a line wrong here, so I won't guess. If your answer doesn't match, check each step again or try the full solution in Practice." });
    }
    paint(); ta.focus();
  }

  paint();
  ta.focus();
  return main;
}
