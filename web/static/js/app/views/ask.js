// Find my mistake: a workspace, not a chat. The student gives the question and their working (typed, spoken or
// photographed). Prepzy shows the working back line by line with the first provably wrong line marked, and the
// student rewrites from that line, right there, until every line holds up. Help comes as a ladder (hint, why,
// the right step, the full solution) so the student reaches for as little as they need.
//
// Guardrails: nothing is sent until the student presses the button. A photo is read once and shown as text the
// student corrects before anything is judged (one metered check for the read and the check). Hints, the right
// step and the solution come from the check already made: opening them costs nothing and calls nothing.
"use strict";
import { el, icon, fill, prettyMath, errorToast, toast, busy } from "../ui.js";
import { post, upload } from "../api.js";
import { state, EXAMS } from "../state.js";
import { shell, setTitle } from "../layout.js";
import { startSession } from "./practice.js";
import { openPad } from "../pad.js";

const STORE = "pz_ask";               // this tab only: the work survives moving around the app
const MAX_PAGES = 4;
const EXAMPLES = {
  sat_math: { q: "If 3x + 5 = 20, what is the value of x?", w: "3x + 5 = 20\n3x = 20 + 5\nx = 25/3" },
  gre_quant: { q: "A tank was 45 percent full of dye. After 6 quarts of dye were added, it was 60 percent full. What is the capacity of the tank, in quarts?", w: "0.45t + 6 = 0.60t\n6 = 0.15t\nt = 6 × 0.15\nt = 0.9" },
  gmat_quant: { q: "The average of 5 numbers is 18. If the number 30 is removed, what is the average of the remaining 4 numbers?", w: "sum = 5 × 18 = 90\nsum = 90 − 30 = 60\na = 60/5 = 12" },
};
const ERROR_TYPE = { concept: "Concept gap", slip: "Slip", misread: "Misread the question", strategy: "Strategy" };

/* ------------------------------------------------------------------ state */
const blank = () => ({ stage: "input", question: "", working: "", read: null, attempts: [], opened: [], fix: null });
let work = load();
let qPhoto = null;                   // { file, url }: never stored, lives only while the page needs it
let wPhotos = [];                    // [{ file, url }]
let incoming = null;                 // handed over from Home or a mock: { question, photo, pages }

function load() {
  try { const c = JSON.parse(sessionStorage.getItem(STORE) || "null"); if (c && c.attempts && c.cart === state.exam) return c; } catch { /* fresh */ }
  return { ...blank(), cart: state.exam };
}
function save() { try { sessionStorage.setItem(STORE, JSON.stringify({ ...work, cart: state.exam })); } catch { /* full */ } }
function clearPhotos() {
  if (qPhoto) URL.revokeObjectURL(qPhoto.url);
  wPhotos.forEach((p) => URL.revokeObjectURL(p.url));
  qPhoto = null; wPhotos = [];
}
function reset() { clearPhotos(); work = { ...blank(), cart: state.exam }; save(); }

/** Home's "stuck on a question?" box hands the question (and maybe a photo of it) straight in. */
export function handoffToAsk({ question = "", photo = null, pages = [] } = {}) { incoming = { question, photo, pages }; }

/* ------------------------------------------------------------------ spoken maths (dictation) */
// Number words first ("twenty five" -> 25, "three hundred and four" -> 304, "three point five" -> 3.5), then the
// operators, then tidy-up so it reads like typed working ("5 x" -> "5x", "x ^2" -> "x^2", "√ 16" -> "√16").
const UNITS = { zero: 0, oh: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
  eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19 };
const TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
const SCALE = { hundred: 100, thousand: 1000, million: 1e6 };
const NUMWORD = new RegExp(`\\b(?:${[...Object.keys(UNITS), ...Object.keys(TENS), ...Object.keys(SCALE), "and", "a"].join("|")})\\b`, "i");

function wordsToNumbers(s) {
  const toks = s.split(/(\s+)/);
  const out = [];
  let i = 0;
  while (i < toks.length) {
    const w = toks[i].toLowerCase();
    if (!(w in UNITS || w in TENS)) { out.push(toks[i]); i++; continue; }
    let total = 0, cur = 0, j = i, last = i;
    while (j < toks.length) {
      const t = toks[j].toLowerCase();
      if (/^\s+$/.test(t)) { j++; continue; }
      if (t in UNITS) cur += UNITS[t];
      else if (t in TENS) cur += TENS[t];
      else if (t === "hundred") cur = (cur || 1) * 100;
      else if (t === "thousand" || t === "million") { total += (cur || 1) * SCALE[t]; cur = 0; }
      else if (t === "and" && j + 2 < toks.length && NUMWORD.test(toks[j + 2]) && (toks[j + 2].toLowerCase() in UNITS || toks[j + 2].toLowerCase() in TENS)) { j++; continue; }
      else break;
      last = j; j++;
      // "five five" is two numbers in maths speech unless joined by a scale word: stop after a unit/teen
      const nxt = toks.slice(j).find((x) => !/^\s+$/.test(x));
      if (nxt && (t in UNITS) && (nxt.toLowerCase() in UNITS || nxt.toLowerCase() in TENS)) break;
      if (nxt && (t in TENS) && (nxt.toLowerCase() in TENS)) break;
    }
    out.push(String(total + cur));
    i = last + 1;
  }
  return out.join("");
}

const SPOKEN = [
  [/\b(new|next) line\b/gi, "\n"],
  [/\bis less than or equal to\b|\bless than or equal to\b/gi, "≤"], [/\bis greater than or equal to\b|\bgreater than or equal to\b/gi, "≥"],
  [/\bis less than\b|\bless than\b/gi, "<"], [/\bis greater than\b|\bgreater than\b/gi, ">"],
  [/\bis equal to\b|\bequals\b|\bequal to\b|\bis\b(?= (negative |minus )?\d)/gi, "="],
  [/\bplus\b/gi, "+"], [/\bminus\b|\bnegative\b/gi, "−"], [/\btimes\b|\bmultiplied by\b/gi, "×"],
  [/\bdivided by\b|\bover\b/gi, "/"], [/\bsquared\b/gi, "^2"], [/\bcubed\b/gi, "^3"],
  [/\bto the power of\b|\bto the\b|\braised to\b/gi, "^"], [/\b(the )?square root of\b/gi, "√"],
  [/\bopen (bracket|paren(thesis)?)\b/gi, "("], [/\bclose (bracket|paren(thesis)?)\b/gi, ")"],
  [/\bpercent\b/gi, "%"], [/\bpi\b/gi, "π"],
];
export function spokenToMaths(text) {
  let s = wordsToNumbers(` ${text} `);
  s = s.replace(/(\d+) point (\d+)/gi, "$1.$2");
  for (const [re, rep] of SPOKEN) s = s.replace(re, rep);
  return s
    .replace(/(\d) (?=[a-zA-Z](?![a-zA-Z]))/g, "$1")      // 5 x -> 5x (a lone letter, not a word)
    .replace(/ (?=\^)|(?<=\^) /g, "")                     // x ^ 2 -> x^2
    .replace(/(√) /g, "$1")                               // √ 16 -> √16
    .replace(/(^|[=<>≤≥(×/^]\s?)− (?=\d)/g, "$1−")          // "= − 3" -> "= −3": a negative number, not a subtraction
    .replace(/[ \t]+/g, " ").replace(/ *\n */g, "\n").trim();
}
const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;

function micButton(target, { multiline = true, onChange } = {}) {
  if (!Speech) return null;
  const b = el("button", { class: "tool", type: "button", "aria-label": "Dictate", title: "Say it", "aria-pressed": "false" }, icon("mic"), el("span", {}, "Say it"));
  let rec = null;
  b.addEventListener("click", () => {
    if (rec) { rec.stop(); return; }
    rec = new Speech(); rec.lang = "en-US"; rec.interimResults = false; rec.continuous = true;
    const base = target.value; const heard = [];
    rec.onresult = (e) => {
      for (let i = e.resultIndex; i < e.results.length; i++) if (e.results[i].isFinal) heard[i] = e.results[i][0].transcript;
      // each pause is a new line of working: "x equals ten over two" then "x equals five" must not merge into
      // "x = 10/2x = 5" (the 2 and the next x used to be glued into 2x)
      const said = multiline ? heard.filter(Boolean).map(spokenToMaths).join("\n") : spokenToMaths(heard.filter(Boolean).join(" "));
      target.value = (base ? base + (multiline ? "\n" : " ") : "") + said;
      target.dispatchEvent(new Event("input")); if (onChange) onChange();
    };
    rec.onend = () => { rec = null; b.setAttribute("aria-pressed", "false"); b.classList.remove("live"); };
    rec.onerror = (e) => { if (e.error === "not-allowed") toast("Allow the microphone for Prepzy to dictate.", "bad"); };
    b.setAttribute("aria-pressed", "true"); b.classList.add("live");
    rec.start();
  });
  return b;
}

/* ------------------------------------------------------------------ photos */
const READABLE = /^image\/(jpeg|png|webp|gif)$/;
async function shrink(file) {
  // phones take 4-12 MB photos; 2000 px is plenty to read handwriting and keeps the upload quick.
  // A format the reader can't take (HEIC on Windows, say) is converted here when the browser can decode it;
  // when it can't, null: the caller says so instead of dropping the file quietly.
  try {
    const bmp = await createImageBitmap(file);
    const k = Math.min(1, 2000 / Math.max(bmp.width, bmp.height));
    if (k === 1 && file.size < 2.5e6 && READABLE.test(file.type)) return file;
    const c = document.createElement("canvas");
    c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
    const blob = await new Promise((r) => c.toBlob(r, "image/jpeg", 0.88));
    return blob ? new File([blob], "photo.jpg", { type: "image/jpeg" }) : READABLE.test(file.type) ? file : null;
  } catch { return READABLE.test(file.type) ? file : null; }
}
const UNREADABLE = "That file can't be read. Use a JPG or PNG photo or a screenshot (PDFs and HEIC photos aren't supported yet).";
const asPhoto = async (f) => { const s = await shrink(f); return s ? { file: s, url: URL.createObjectURL(s) } : null; };

/* ------------------------------------------------------------------ small pieces */
const splitLines = (t) => String(t || "").split("\n").map((s) => s.trim()).filter(Boolean);

/** A notebook editor: numbered lines on the left, the working on the right. */
function lineEditor({ value = "", placeholder = "", label, rows = 5, start = 1 }) {
  const gutter = el("div", { class: "gutter", "aria-hidden": "true" });
  const ta = el("textarea", { "aria-label": label, spellcheck: "false", autocapitalize: "off", placeholder }, value);
  const paint = () => {
    const n = Math.max(rows, ta.value.split("\n").length);
    fill(gutter, Array.from({ length: n }, (_, i) => el("div", {}, el("span", {}, String(i + start)))));
    ta.style.height = "auto"; ta.style.height = Math.max(n * 34 + 24, ta.scrollHeight) + "px";
  };
  ta.addEventListener("input", paint);
  const box = el("div", { class: "editor" }, gutter, ta);
  requestAnimationFrame(paint); paint();
  return { box, ta };
}

function thumbs(list, onRemove, onEdit) {
  return list.map((p, i) => el("span", { class: "thumb" + (p.strokes ? " written" : "") },
    p.strokes && onEdit ? el("button", { type: "button", class: "thumb-open", "aria-label": `Edit written page ${i + 1}`, onclick: () => onEdit(i) }, el("img", { src: p.url, alt: "" }))
      : el("img", { src: p.url, alt: p.strokes ? `Written page ${i + 1}` : `Photo ${i + 1}` }),
    el("button", { type: "button", class: "thumb-x", "aria-label": `Remove ${p.strokes ? "written page" : "photo"} ${i + 1}`, onclick: () => onRemove(i) }, icon("x"))));
}

function steps(current) {
  const names = ["Question and working", "Find the line", "Fix it", "Practise"];
  return el("ol", { class: "fm-steps", "aria-label": "Progress" }, names.map((n, i) =>
    el("li", { class: i < current ? "done" : i === current ? "now" : "", "aria-current": i === current ? "step" : null },
      el("span", { class: "n" }, i < current ? icon("check") : String(i + 1)), el("span", {}, n))));
}

/** The working, line by line, with the proof marks; the wrong line can open a rewrite box under it. */
// soft: the flagged line is "take another look" (nothing proved it wrong), so it is amber with a "?", never a red cross
function markedLines(lines, statuses, wrong, fixBox, soft = false) {
  return el("ol", { class: "wl" }, lines.flatMap((t, i) => {
    const n = i + 1, isWrong = wrong === n, after = wrong != null && n > wrong;
    const st = statuses ? statuses[i] : null;
    const look = (isWrong && soft) || (!isWrong && !after && st === "look_again");
    const row = el("li", { class: look ? "look" : isWrong ? "bad" : after ? "after" : st === "ok" ? "ok" : "" },
      el("span", { class: "ln" }, String(n)),
      el("span", { class: "m math" }, prettyMath(t)),
      look ? el("span", { class: "wmk look", "aria-label": "take another look" }, "?")
        : isWrong ? el("span", { class: "wmk bad", "aria-label": "first wrong line" }, icon("x"))
        : !after && st === "ok" ? el("span", { class: "wmk ok", "aria-label": "holds up" }, icon("check"))   : el("span", { class: "wmk" }));
    if (after && fixBox) return [];
    return isWrong && fixBox ? [row, el("li", { class: "fixrow" }, fixBox)] : [row];
  }));
}

/* ------------------------------------------------------------------ the view */
export async function askView() {
  setTitle("Find my mistake");
  if (work.cart !== state.exam) reset();
  if (incoming) {
    reset(); work.question = incoming.question || "";
    if (incoming.photo) qPhoto = await asPhoto(incoming.photo);
    for (const pg of incoming.pages || []) wPhotos.push({ ...(await asPhoto(pg.file)), strokes: pg.strokes || null });
    incoming = null; save();
  }
  const exam = EXAMS[state.exam];
  const body = el("div", { class: "fm" });
  const newBtn = el("button", { class: "btn btn-sm", type: "button" }, icon("plus"), "New question");
  newBtn.addEventListener("click", () => { reset(); paint(); });
  const head = el("div", { class: "page-head" },
    el("div", {}, el("h1", {}, "Find my mistake"),
      el("p", {}, `${exam.name}. Prepzy marks the first line that is provably wrong, then you fix it yourself.`)),
    newBtn);
  const main = shell(el("div", { class: "stack-lg" }, head, body));

  function paint() {
    newBtn.hidden = work.stage === "input" && !work.question && !work.working;
    if (work.stage === "input") fill(body, inputStage());
    else if (work.stage === "review") fill(body, reviewStage());
    else fill(body, resultStage());
    window.scrollTo({ top: 0 });
  }

  /* ---------------- 1. question and working */
  function inputStage() {
    const q = el("textarea", { class: "input fm-q", rows: "3", "aria-label": "Question", maxlength: "4000",
      placeholder: "Type or paste the question. Include the answer choices if it has them." }, work.question);
    const w = lineEditor({ value: work.working, label: "Your working, one step per line", placeholder: "One step per line, the way you wrote it.\ne.g.  3x + 5 = 20\n      3x = 15" });
    const qThumbs = el("div", { class: "thumbs" }), wThumbs = el("div", { class: "thumbs" });
    const go = el("button", { class: "btn btn-primary btn-lg", type: "button", dataset: { busyLabel: "Checking…" } }, icon("check"), "Find my mistake");
    const keep = () => { work.question = q.value; work.working = w.ta.value; save(); };
    q.addEventListener("input", keep); w.ta.addEventListener("input", keep);

    const pick = (multi, capture, onFiles) => {
      const inp = el("input", { type: "file", accept: "image/*", hidden: true, multiple: multi || null, capture: capture || null });
      inp.addEventListener("change", async () => { await onFiles([...inp.files]); inp.value = ""; });
      return inp;
    };
    const paintThumbs = () => {
      fill(qThumbs, qPhoto ? thumbs([qPhoto], () => { URL.revokeObjectURL(qPhoto.url); qPhoto = null; paintThumbs(); }) : null);
      fill(wThumbs, thumbs(wPhotos, (i) => { URL.revokeObjectURL(wPhotos[i].url); wPhotos.splice(i, 1); paintThumbs(); }, (i) => writePage(i)));
      qThumbs.hidden = !qPhoto; wThumbs.hidden = !wPhotos.length;
      w.box.classList.toggle("has-photos", wPhotos.length > 0);
    };
    // photos are resized in the background; "Find my mistake" waits for that instead of saying nothing was added
    let intake = Promise.resolve();
    const queue = (job) => { intake = intake.then(job, job); return intake; };
    const setQ = (fs) => queue(async () => {
      if (!fs.length) return;
      const ph = await asPhoto(fs[0]);
      if (!ph) { toast(UNREADABLE, "bad"); return; }
      if (qPhoto) URL.revokeObjectURL(qPhoto.url);
      qPhoto = ph; paintThumbs();
    });
    const addW = (fs) => queue(async () => {
      let bad = 0;
      if (fs.length > MAX_PAGES - wPhotos.length) toast(`Up to ${MAX_PAGES} pages at a time.`, "bad");
      for (const f of fs.slice(0, Math.max(0, MAX_PAGES - wPhotos.length))) { const ph = await asPhoto(f); if (ph) wPhotos.push(ph); else bad++; }
      if (bad) toast(UNREADABLE, "bad");
      paintThumbs();
    });
    const qIn = pick(false, null, setQ), wIn = pick(true, null, addW), wCam = pick(false, "environment", addW);
    // the writing pad: a page written with a stylus, finger or mouse is read like a photo, and stays editable
    async function writePage(i = -1) {
      if (i < 0 && wPhotos.length >= MAX_PAGES) { toast(`Up to ${MAX_PAGES} pages at a time.`, "bad"); return; }
      const r = await openPad({ title: "Write your working", done: i < 0 ? "Add this page" : "Save changes", strokes: i >= 0 ? wPhotos[i].strokes : [] });
      if (!r || !r.file) return;
      const page = { file: r.file, url: URL.createObjectURL(r.file), strokes: r.strokes };
      if (i >= 0) { URL.revokeObjectURL(wPhotos[i].url); wPhotos[i] = page; } else wPhotos.push(page);
      paintThumbs();
    }
    const tool = (ic, label, fn, cls = "") => el("button", { class: "tool " + cls, type: "button", onclick: fn }, icon(ic), el("span", {}, label));
    q.addEventListener("paste", (e) => { const fs = [...(e.clipboardData || {}).files || []]; if (fs.length) { e.preventDefault(); setQ(fs); } });
    w.ta.addEventListener("paste", (e) => { const fs = [...(e.clipboardData || {}).files || []]; if (fs.length) { e.preventDefault(); addW(fs); } });
    [[q, setQ], [w.box, addW]].forEach(([zone, fn]) => {
      zone.addEventListener("dragover", (e) => { e.preventDefault(); zone.classList.add("drop"); });
      zone.addEventListener("dragleave", () => zone.classList.remove("drop"));
      zone.addEventListener("drop", (e) => { e.preventDefault(); zone.classList.remove("drop"); fn([...e.dataTransfer.files]); });
    });
    w.ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); go.click(); } });

    go.addEventListener("click", () => busy(go, async () => {
      keep();
      await intake;
      const question = q.value.trim(), lines = splitLines(w.ta.value);
      if (!question && !qPhoto) { toast("Add the question first: type it or add a photo.", "bad"); q.focus(); return; }
      if (!lines.length && !wPhotos.length) { toast("Add your working: type your steps, write them or add a photo of your page.", "bad"); w.ta.focus(); return; }
      if (qPhoto || wPhotos.length) await readPhotos(question, lines);
      else await check(lines);
    }));
    const example = () => { const ex = EXAMPLES[state.exam]; q.value = ex.q; w.ta.value = ex.w; w.ta.dispatchEvent(new Event("input")); keep(); go.focus(); };
    paintThumbs();

    const card = el("section", { class: "panel fm-card" },
      el("div", { class: "fm-field" },
        el("div", { class: "fm-label" }, el("span", { class: "n" }, "1"), el("label", {}, "The question")),
        q, qThumbs,
        el("div", { class: "tools" }, tool("image", qPhoto ? "Change photo" : "Photo of the question", () => qIn.click()), micButton(q, { multiline: false })), qIn),
      el("div", { class: "fm-field" },
        el("div", { class: "fm-label" }, el("span", { class: "n" }, "2"), el("label", {}, "Your working"), el("span", { class: "hint" }, "One step per line")),
        w.box, wThumbs,
        el("div", { class: "tools" },
          tool("scribble", "Write it", () => writePage(), "tool-hl"),
          tool("image", "Photos of your page", () => wIn.click()),
          tool("camera", "Take a photo", () => wCam.click(), "only-touch"),
          micButton(w.ta)), wIn, wCam),
      el("div", { class: "fm-go" }, go, el("button", { class: "linkbtn", type: "button", onclick: example }, "Try an example")));

    const aside = el("aside", { class: "fm-aside" },
      el("section", { class: "panel" },
        el("h2", { class: "h-sm" }, "How it works"),
        el("ol", { class: "how" },
          el("li", {}, el("b", {}, "Send it your way."), " Type it, write it with a pen or finger, say it or photograph your page. You check what was read before anything is marked."),
          el("li", {}, el("b", {}, "See the exact line."), " A line is only marked wrong when the maths engine can show it."),
          el("li", {}, el("b", {}, "Fix it yourself."), " Rewrite from that line. Take a hint only if you need one."),
          el("li", {}, el("b", {}, "Beat it for good."), " The mistake goes to your notebook and comes back on fresh questions."))),
      el("section", { class: "panel tip" },
        el("h2", { class: "h-sm" }, "For a clean read"),
        el("ul", {}, el("li", {}, "One step per line, top to bottom"), el("li", {}, "Flat page, good light, no shadow"), el("li", {}, `Works for ${exam.short} maths: algebra, word problems, data, geometry`))));
    return el("div", { class: "fm-input" }, card, aside);
  }

  /* ---------------- photo review: the student confirms what was read */
  async function readPhotos(question, typedLines) {
    const fd = new FormData();
    fd.append("cartridge", state.exam);
    if (question) fd.append("question_text", question);
    if (qPhoto) fd.append("question_photo", qPhoto.file, "question.jpg");
    wPhotos.forEach((p, i) => fd.append("photos", p.file, p.strokes ? `written-${i + 1}.png` : `page-${i + 1}.jpg`));
    if (!wPhotos.length && typedLines.length) fd.append("working_text", typedLines.join("\n"));
    let read;
    try { read = await upload("/v1/check/photo/preview", fd); }
    catch (err) { toast((err && err.message) || "That photo could not be read. Try a sharper, brighter photo, or type it.", "bad"); return; }
    const written = wPhotos.length > 0 && wPhotos.every((p) => p.strokes);
    clearPhotos();
    work.read = { preview_id: read.preview_id, question_text: question || read.question_text || "", lines: read.lines.map((l) => ({ text: l.text, unsure: !!l.needs_attention })), askedQuestion: !question, written };
    work.stage = "review"; save(); paint();
  }

  function reviewStage() {
    const rd = work.read;
    const q = el("textarea", { class: "input fm-q", rows: "3", "aria-label": "Question as read" }, rd.question_text);
    const w = lineEditor({ value: rd.lines.map((l) => l.text).join("\n"), label: "Working as read", rows: Math.max(3, rd.lines.length) });
    const unsure = rd.lines.map((l, i) => (l.unsure ? i + 1 : null)).filter(Boolean);
    const go = el("button", { class: "btn btn-primary btn-lg", type: "button", dataset: { busyLabel: "Checking…" } }, icon("check"), "Looks right, check it");
    go.addEventListener("click", () => busy(go, async () => {
      const lines = splitLines(w.ta.value), question = q.value.trim();
      if (!lines.length) { toast("Add at least one line of working.", "bad"); return; }
      work.question = question;
      let r;
      try { r = await post("/v1/check/photo/confirm", { preview_id: rd.preview_id, working: lines.join("\n"), question_text: question || undefined }, { timeout: 75000 }); }
      catch (err) { errorToast(err); return; }
      work.read = null; record(r, lines);
    }));
    return el("div", { class: "stack" }, steps(0),
      el("section", { class: "panel fm-card fm-review" },
        el("div", { class: "row-between" }, el("h2", { class: "h-md" }, "Check what I read"), el("span", { class: "pill pill-hl" }, icon(rd.written ? "scribble" : "image"), rd.written ? "Read from your writing" : "Read from your photo")),
        el("p", { class: "muted" }, "Fix anything I misread. Nothing is marked until you press check."),
        unsure.length ? el("p", { class: "alert alert-hl" }, icon("flag"), `I'm not sure about line${unsure.length > 1 ? "s" : ""} ${unsure.join(", ")}. Please look closely.`) : null,
        el("div", { class: "fm-field" }, el("div", { class: "fm-label" }, el("label", {}, "Question")), q),
        el("div", { class: "fm-field" }, el("div", { class: "fm-label" }, el("label", {}, "Your working")), w.box),
        el("div", { class: "fm-go" }, go, el("button", { class: "linkbtn", type: "button", onclick: () => { work.stage = "input"; work.read = null; save(); paint(); } }, "Start again"))));
  }

  /* ---------------- 2-4. the line, the fix, the practice */
  let attemptKey = null;
  async function check(lines) {
    let r;
    // The same question and working keep one attempt key, so a retry after a timeout replays the check instead of using another one.
    const sig = `${state.exam}\u0000${work.question || ""}\u0000${lines.join("\n")}`;
    if (!attemptKey || attemptKey.sig !== sig) attemptKey = { sig, key: "web_" + Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("") };
    try { r = await post("/v1/check", { cartridge: state.exam, question_text: work.question, working: lines.join("\n"), attempt_key: attemptKey.key }, { timeout: 75000 }); }
    catch (err) { errorToast(err); return; }
    record(r, lines);
  }

  function record(r, lines) {
    const shown = (r.lines || []).length ? r.lines.map((l) => l.text) : lines;
    work.attempts.push({ lines: shown, r });
    work.opened = [];
    work.fix = null;
    const fw = r.first_wrong_step;
    work.stage = r.verdict === "correct" ? "solved" : fw ? "fixing" : "unproven";
    save(); paint();
  }

  function resultStage() {
    const last = work.attempts[work.attempts.length - 1];
    const r = last.r, fw = r.first_wrong_step, ex = r.explanation || {};
    const q = r.question || {};
    const solved = work.stage === "solved", fixing = work.stage === "fixing";
    const soft = fixing && fw.basis === "look_again";      // nothing proved the line wrong: ask, don't mark
    const statuses = (r.lines || []).map((l) => l.status);

    // the rewrite box sits right under the wrong line
    let fixBox = null;
    if (fixing) {
      const from = fw.line_number;
      const ed = lineEditor({ value: work.fix ?? last.lines.slice(from - 1).join("\n"), label: `Rewrite from line ${from}`, rows: 2, start: from });
      ed.ta.addEventListener("input", () => { work.fix = ed.ta.value; save(); });
      const again = el("button", { class: "btn btn-primary", type: "button", dataset: { busyLabel: "Checking…" } }, icon("check"), "Check again");
      again.addEventListener("click", () => busy(again, async () => {
        const fixLines = splitLines(ed.ta.value);
        if (!fixLines.length) { toast(`Rewrite line ${from} first.`, "bad"); return; }
        // nothing changed: the same working gets the same answer, so don't spend a check on it
        if (fixLines.join("\n") === last.lines.slice(from - 1).join("\n")) { toast(`Nothing has changed yet. Rewrite line ${from} first.`, "bad"); return; }
        await check(last.lines.slice(0, from - 1).concat(fixLines));
      }));
      ed.ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); again.click(); } });
      fixBox = el("div", { class: "fixbox" },
        el("p", { class: "fix-t" }, icon("edit"), `Rewrite line ${from} and carry on from there`),
        ed.box,
        el("div", { class: "row" }, again, micButton(ed.ta)));
      requestAnimationFrame(() => ed.ta.focus({ preventScroll: true }));
    }

    // verdict
    let verdict;
    if (solved) {
      verdict = el("section", { class: "verdict ok" },
        el("p", { class: "v-h" }, el("span", { class: "dot" }, icon("check")), "Every line holds up."),
        el("p", {}, work.attempts.length > 1
          ? `You found and fixed it yourself${work.attempts.length > 2 ? ` in ${work.attempts.length - 1} tries` : ""}. That is what makes it stick.`
          : r.headline || "Nothing to fix here."));
    } else if (soft) {
      verdict = el("section", { class: "verdict look" },
        el("p", { class: "v-h" }, el("span", { class: "dot" }, "?"), `Take another look at line ${fw.line_number}.`),
        el("p", { class: "v-why" }, fw.reason || r.headline),
        fw.evidence ? el("p", { class: "v-ev" }, el("b", {}, "Check it yourself: "), fw.evidence) : null,
        q.skill_name ? el("div", { class: "row" }, el("span", { class: "pill" }, q.skill_name)) : null);
    } else if (fixing) {
      verdict = el("section", { class: "verdict bad" },
        el("p", { class: "v-h" }, el("span", { class: "dot" }, icon("x")), `Line ${fw.line_number} is where it goes wrong.`),
        el("p", { class: "v-why" }, fw.reason),
        fw.evidence ? el("p", { class: "v-ev" }, el("b", {}, "Check it yourself: "), fw.evidence) : null,
        el("div", { class: "row" },
          q.skill_name ? el("span", { class: "pill" }, q.skill_name) : null,
          fw.error_type ? el("span", { class: "pill pill-bad" }, ERROR_TYPE[fw.error_type] || fw.error_type) : null,
          r.attempt_id || fw.misconception ? el("span", { class: "pill pill-hl" }, icon("book"), "Saved to your notebook") : null));
    } else {
      verdict = el("section", { class: "verdict" },
        el("p", { class: "v-h" }, el("span", { class: "dot" }, icon("flag")), r.headline || "I couldn't prove a line wrong."),
        el("p", {}, r.answer_status === "no_key" && !statuses.includes("wrong") && statuses.includes("ok")
          ? "Make sure your last line is in the form the question wants, for example simplified or with the denominator rationalised."
          : "I won't guess. If your answer doesn't match, check each step again, or open the full solution below."),
        (r.notes || []).slice(0, 2).map((n) => el("p", { class: "small muted" }, n)));
    }

    // the paper: question + marked working (+ the rewrite box)
    const paper = el("section", { class: "panel paper" },
      el("div", { class: "paper-q" }, el("span", { class: "label-k" }, "Question"), el("p", { class: "math" }, prettyMath(work.question || "From your photo"))),
      el("div", { class: "paper-w" },
        el("div", { class: "row-between" }, el("span", { class: "label-k" }, "Your working"),
          work.attempts.length > 1 ? el("span", { class: "small muted" }, `Attempt ${work.attempts.length}`) : null),
        markedLines(last.lines, statuses, fixing ? fw.line_number : null, fixBox, soft)));

    // help ladder: take as little as you need
    const rungs = [
      { id: "hint", label: "Hint", sub: "A nudge, not the answer", ic: "bulb", body: fw && fw.hint },
      { id: "why", label: soft ? "What to look at" : "Why is it wrong?", sub: soft ? "What to check in that step" : "What went wrong in that step", ic: "ask", body: ex.what_went_wrong },
      { id: "step", label: "Show the right step", sub: fw ? `What line ${fw.line_number} should be` : "The corrected step", ic: "edit", body: ex.corrected_step, math: true },
      { id: "sol", label: "Full solution", sub: ex.correct_answer ? "Every step, and the answer" : "Every step", ic: "book", list: ex.full_solution, answer: ex.correct_answer },
    ].filter((g) => g.body || (g.list && g.list.length));
    const help = rungs.length && !solved ? el("section", { class: "panel help" },
      el("div", { class: "panel-head" }, el("h2", {}, "Stuck? Get help one step at a time"), null),
      el("p", { class: "small muted help-sub" }, "Try the hint first. Fixing it yourself is what makes it stick."),
      el("ol", { class: "ladder" }, rungs.map((g, i) => {
        const open = work.opened.includes(g.id);
        const content = !open ? null : g.list
          ? el("div", { class: "rung-body" }, el("ol", { class: "sol math" }, g.list.map((t) => el("li", {}, prettyMath(t)))), g.answer ? el("p", { class: "ans" }, "Answer: ", el("b", { class: "math" }, prettyMath(g.answer))) : null)
          : el("div", { class: "rung-body" + (g.math ? " math mono" : "") }, prettyMath(g.body));
        return el("li", { class: "rung" + (open ? " open" : "") },
          el("button", { type: "button", class: "rung-h", "aria-expanded": String(open), onclick: () => {
            work.opened = open ? work.opened.filter((x) => x !== g.id) : [...work.opened, g.id]; save(); paint(); } },
            el("span", { class: "rn" }, String(i + 1)), el("span", { class: "rt" }, el("b", {}, g.label), el("span", {}, g.sub)), el("span", { class: "rc" }, icon(open ? "x" : "plus"))),
          content);
      }))) : null;

    // what next
    const nextBtns = [];
    if (q.skill) {
      const b = el("button", { class: "btn " + (solved ? "btn-primary" : ""), type: "button", dataset: { busyLabel: "Picking questions…" } }, icon("bolt"), `Practise ${q.skill_name || "this skill"}`);
      b.addEventListener("click", () => startSession(b, { mode: "skill", skill: q.skill, length: 6 }));
      nextBtns.push(b);
    }
    if (q.question_id && (q.matched_by === "id" || (q.match_score || 0) >= 0.9)) {
      nextBtns.push(el("a", { class: "btn", href: `/app/solve/${encodeURIComponent(q.cartridge || state.exam)}/${encodeURIComponent(q.question_id)}` }, icon("pencil"), "Guided solver"));
    }
    nextBtns.push(el("button", { class: "btn", type: "button", onclick: () => { reset(); paint(); } }, icon("plus"), "Check another question"));
    const next = el("section", { class: "panel next" + (solved ? " won" : "") },
      el("h2", { class: "h-sm" }, solved ? "Lock it in" : "When you've fixed it"),
      el("p", { class: "small muted" }, solved
        ? "Six fresh questions on the same skill. Getting them right on your own is how a mistake stays fixed."
        : "Fresh questions on the same skill turn this fix into a habit."),
      el("div", { class: "row" }, nextBtns));

    return el("div", { class: "stack" }, steps(solved ? 3 : fixing ? 2 : 1),
      el("div", { class: "fm-result" + (solved ? " is-solved" : "") },
        el("div", { class: "a-verdict" }, verdict), el("div", { class: "a-paper" }, paper),
        help ? el("div", { class: "a-help" }, help) : null, el("div", { class: "a-next" }, next)));
  }

  paint();
  return main;
}
