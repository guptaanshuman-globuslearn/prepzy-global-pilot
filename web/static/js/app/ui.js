// UI kit: DOM builder (no innerHTML with data, ever), icons, toasts, dialogs, maths formatting,
// question rendering and answer inputs.
"use strict";

/** node.replaceChildren(), but null / false children are skipped instead of printed as "null". */
export function fill(node, ...kids) {
  node.replaceChildren(...kids.flat(Infinity).filter((k) => k != null && k !== false)
    .map((k) => (k.nodeType ? k : document.createTextNode(String(k)))));
  return node;
}

export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];

/** el("div", {class: "x", onclick: fn}, child, "text", [more]) - text is always text, never HTML. */
export function el(tag, attrs = {}, ...kids) {
  const n = tag === "svg" || tag === "path" || tag === "circle" || tag === "rect" || tag === "g"
    ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") n.setAttribute("class", v);
    else if (k === "dataset") Object.assign(n.dataset, v);
    else if (k.startsWith("on") && typeof v === "function") n.addEventListener(k.slice(2), v);
    else if (k === "value" && "value" in n) n.value = v;
    else if (k === "checked" || k === "disabled" || k === "hidden" || k === "selected") { n[k] = Boolean(v); }
    else n.setAttribute(k, v === true ? "" : String(v));
  }
  append(n, kids);
  return n;
}
function append(n, kids) {
  for (const k of kids.flat(Infinity)) {
    if (k == null || k === false) continue;
    n.append(k.nodeType ? k : document.createTextNode(String(k)));
  }
}

/* ---------------------------------------------------------------- icons (inline, stroke) */
const P = {
  today: "M4 11.5 12 4l8 7.5V20a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z",
  practice: "M4 19.5V5a2 2 0 0 1 2-2h12v15H6a2 2 0 0 0-2 2Zm0 0A2 2 0 0 0 6 22h12M9 8h6M9 12h4",
  mock: "M12 22a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-13v4l2.5 2.5M9.5 2h5",
  mistakes: "M12 3 2 20h20L12 3Zm0 6v5m0 3.2v.3",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7.5 7.5 0 0 0-2-1.2L14.5 3h-5l-.4 2.6a7.5 7.5 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7.5 7.5 0 0 0 2 1.2l.4 2.6h5l.4-2.6a7.5 7.5 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2Z",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  back: "M19 12H5m6 6-6-6 6-6",
  check: "m5 12.5 4.5 4.5L19 7.5",
  x: "M6 6l12 12M18 6 6 18",
  bolt: "M13 2 4 14h7l-1 8 9-12h-7l1-8Z",
  target: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-4a5 5 0 1 0 0-10 5 5 0 0 0 0 10Zm0-4a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z",
  flag: "M5 21V4m0 0h11l-2 4 2 4H5",
  bulb: "M9 18h6m-5 3h4m-6.5-8.5a6 6 0 1 1 9 0c-.9.9-1.5 2-1.5 3.5h-6c0-1.5-.6-2.6-1.5-3.5Z",
  pencil: "M4 20h4L19 9l-4-4L4 16v4Zm10-14 4 4",
  calc: "M6 3h12a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Zm2 4h8v3H8zm0 7h.01M12 14h.01M16 14h.01M8 17.5h.01M12 17.5h.01M16 17.5h.01",
  book: "M12 6.5C10.5 5 8 4.5 4 4.5v14c4 0 6.5.5 8 2 1.5-1.5 4-2 8-2v-14c-4 0-6.5.5-8 2Zm0 0v14",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-13v4l3 2",
  spark: "M12 3v4m0 10v4M3 12h4m10 0h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6",
  trophy: "M8 21h8m-4-4v4m-5-17h10v5a5 5 0 0 1-10 0V4Zm10 2h3a3 3 0 0 1-3 4M7 6H4a3 3 0 0 0 3 4",
  logout: "M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l-5-5 5-5M5 12h11",
  refresh: "M20 11a8 8 0 0 0-14.9-3M4 5v3h3m-3 5a8 8 0 0 0 14.9 3M20 19v-3h-3",
  chart: "M4 20V4m0 16h16M8 16v-5m4 5V8m4 8v-3",
  ask: "M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v8a2.5 2.5 0 0 1-2.5 2.5H11l-4.5 4v-4h0A2.5 2.5 0 0 1 4 13.5v-8ZM9 9.5h6M9 12.5h3.5",
  camera: "M4 8a2 2 0 0 1 2-2h1.6l1.2-2h6.4l1.2 2H18a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8Zm8 8.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z",
  image: "M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6Zm0 11 4.5-4.5 3.5 3.5 2.5-2.5L20 18M15.5 9.5h.01",
  mic: "M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm-6-4a6 6 0 0 0 12 0M12 17v4m-3 0h6",
  send: "M12 19V5m-6 6 6-6 6 6",
  plan: "M7 3v3m10-3v3M4.5 9h15M6 5h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Zm2.5 8h2m3 0h2m-7 4h2",
  plus: "M12 5v14M5 12h14",
  stop: "M7 7h10v10H7z",
  sparkles: "M10 3.5 11.6 8 16 9.5 11.6 11 10 15.5 8.4 11 4 9.5 8.4 8 10 3.5Zm7.5 9 .8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2Z",
  edit: "M4 20h4L19 9l-4-4L4 16v4Z",
  scribble: "M3 17c2.5-6 4.5-9 6-9 2.5 0-1 9 1.5 9 2 0 3.5-7 6-7 1.6 0 .4 5 2 5 .8 0 1.6-.6 2.5-1.5",
  eraser: "m7 21 -4-4a1.5 1.5 0 0 1 0-2.1L13.9 4a1.5 1.5 0 0 1 2.1 0l4 4a1.5 1.5 0 0 1 0 2.1L10.1 21H7Zm2-9 6 6M21 21H10",
  undo: "M9 14 4 9l5-5M4 9h10.5a5.5 5.5 0 0 1 0 11H11",
  redo: "m15 14 5-5-5-5m5 5H9.5a5.5 5.5 0 0 0 0 11H13",
  trash: "M4 7h16M10 11v6m4-6v6M5 7l1 13a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1l1-13M9 7V4h6v3",
};
export function icon(name, cls = "") {
  return el("svg", { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "1.9",
    "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", class: cls },
  el("path", { d: P[name] || P.spark }));
}
export function logoMark(cls = "logo-mark") {
  const s = el("svg", { viewBox: "0 0 512 512", class: cls, "aria-hidden": "true" });
  s.append(
    el("rect", { width: "512", height: "512", rx: "113", fill: "#1D1D1F" }),
    el("rect", { x: "157.7", y: "127", width: "61.4", height: "258", fill: "#FFFFFF" }),
    el("rect", { x: "157.7", y: "127", width: "113.7", height: "153.6", fill: "#FFFFFF" }),
    el("path", { d: "M271.4 127A76.8 76.8 0 0 1 271.4 280.6Z", fill: "#FFFFFF" }),
    el("rect", { x: "219.1", y: "170", width: "46.1", height: "67.6", fill: "#1D1D1F" }),
    el("path", { d: "M265.2 170A33.8 33.8 0 0 1 265.2 237.6Z", fill: "#1D1D1F" }));
  return s;
}
export const logo = (href = "/") => el("a", { class: "logo", href, "data-link": true }, logoMark(), el("span", {}, "Prepzy"));
export function googleIcon() {
  const s = el("svg", { viewBox: "0 0 48 48", "aria-hidden": "true" });
  s.append(
    el("path", { fill: "#FFC107", d: "M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" }),
    el("path", { fill: "#FF3D00", d: "m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" }),
    el("path", { fill: "#4CAF50", d: "M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" }),
    el("path", { fill: "#1976D2", d: "M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" }));
  return s;
}

/* ---------------------------------------------------------------- toasts and dialogs */
let toastBox;
export function toast(message, kind = "") {
  if (!toastBox) { toastBox = el("div", { class: "toasts", role: "status", "aria-live": "polite" }); document.body.append(toastBox); }
  const t = el("div", { class: "toast " + kind }, message);
  toastBox.append(t);
  setTimeout(() => t.remove(), kind === "bad" ? 6000 : 3800);
}
export function errorToast(e) { toast(e && e.message ? e.message : "Something went wrong. Please try again.", "bad"); }

export function dialog({ title, body, confirm = "OK", cancel = "Cancel", danger = false }) {
  return new Promise((resolve) => {
    const prev = document.activeElement;
    const close = (v) => { bg.remove(); document.removeEventListener("keydown", onKey); if (prev && prev.focus) prev.focus(); resolve(v); };
    const onKey = (e) => { if (e.key === "Escape") close(false); };
    const ok = el("button", { class: "btn " + (danger ? "btn-danger" : "btn-primary"), type: "button", onclick: () => close(true) }, confirm);
    const bg = el("div", { class: "modal-bg", onclick: (e) => { if (e.target === bg) close(false); } },
      el("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-labelledby": "dlg-t" },
        el("h2", { id: "dlg-t" }, title),
        typeof body === "string" ? el("p", { class: "muted" }, body) : body,
        el("div", { class: "row" }, cancel ? el("button", { class: "btn", type: "button", onclick: () => close(false) }, cancel) : null, ok)));
    document.body.append(bg);
    document.addEventListener("keydown", onKey);
    ok.focus();
  });
}

/** Run an async action with a button showing a spinner; the button can't be pressed twice. */
export async function busy(btn, fn) {
  if (!btn || btn.dataset.busy) return;
  btn.dataset.busy = "1";
  const old = [...btn.childNodes];
  btn.disabled = true;
  btn.replaceChildren(el("span", { class: "spin", "aria-hidden": "true" }), el("span", {}, btn.dataset.busyLabel || "Working…"));
  try { return await fn(); } finally {
    if (btn.isConnected) { btn.replaceChildren(...old); btn.disabled = false; }
    delete btn.dataset.busy;
  }
}

export const skeleton = (h = 120, n = 1) => el("div", { class: "stack", "aria-busy": "true", "aria-label": "Loading" },
  Array.from({ length: n }, () => { const d = el("div", { class: "skel" }); d.style.height = h + "px"; return d; }));

/* ---------------------------------------------------------------- maths display */
// Plain text in the bank ("x^2 + 3x", "sqrt(2)", "<=") is shown with real symbols. Display only:
// the text sent back to the server is always what the student typed.
function prettyText(s) {
  return String(s ?? "")
    .replace(/<=/g, "≤").replace(/>=/g, "≥").replace(/!=/g, "≠")
    .replace(/\bsqrt\s*\(/g, "√(").replace(/\bpi\b/g, "π")
    .replace(/(\d)\s*\*\s*(\d)/g, "$1 × $2");
}

/**
 * Maths text as DOM children: comparison signs, √ and π as symbols, and every exponent as a real <sup>.
 * `x^2`, `x^-1`, `3^(t + 3)` and `e^{2x}` all become superscripts; brackets are matched, never guessed.
 * Returns an array of strings and <sup> elements, ready to pass to el().
 */
/** Bank text sometimes carries light LaTeX ("$E_0(1.5)^t$", "\frac{a}{b}"). Make it plain typed maths. A currency
 *  dollar ("$5", "$ 12") is left alone: only a "$" that opens maths (a letter, bracket or backslash) is a delimiter. */
const TEX_SYMBOL = { times: "×", cdot: "·", div: "÷", le: "≤", leq: "≤", ge: "≥", geq: "≥", ne: "≠", neq: "≠", pi: "π", theta: "θ",
  alpha: "α", beta: "β", infty: "∞", pm: "±", approx: "≈", circ: "°", degree: "°", left: "", right: "", quad: " ", ",": " " };
export function delatex(s) {
  // an escaped "\$" is a price: hide it from the delimiter pass, then put a plain "$" back
  let t = String(s ?? "").replace(/\\\$/g, "\u0000").replace(/\$(?=[A-Za-z\\(])([^$\n]*)\$/g, "$1").replace(/\u0000/g, "$");
  for (let n = 0; n < 4 && /\\(d?frac|sqrt)\{/.test(t); n++) {
    t = t.replace(/\\d?frac\{([^{}]*)\}\{([^{}]*)\}/g, (_, a, b) => `${/^\w+$/.test(a) ? a : `(${a})`}/${/^\w+$/.test(b) ? b : `(${b})`}`)
      .replace(/\\sqrt\{([^{}]*)\}/g, "√($1)");
  }
  return t.replace(/\\([A-Za-z]+|,)/g, (m, w) => (w in TEX_SYMBOL ? TEX_SYMBOL[w] : w)).replace(/\\%/g, "%");
}

export function prettyMath(s) {
  const src = delatex(s);
  const out = [];
  let buf = "", i = 0;
  while (i < src.length) {
    const c = src[i];
    if (c === "^" && i + 1 < src.length) {
      let j = i + 1, exp = null;
      const open = src[j];
      if (open === "(" || open === "{") {
        const close = open === "(" ? ")" : "}";
        let depth = 0, k = j;
        for (; k < src.length; k++) {
          if (src[k] === open) depth++;
          else if (src[k] === close && --depth === 0) break;
        }
        if (k < src.length) { exp = src.slice(j + 1, k); j = k + 1; }
      } else {
        const m = /^-?[0-9]+(\.[0-9]+)?|^-?[a-zA-Z]/.exec(src.slice(j));
        if (m) { exp = m[0]; j += m[0].length; }
      }
      if (exp !== null && exp.trim()) {
        if (buf) out.push(prettyText(buf));
        buf = "";
        out.push(el("sup", {}, prettyMath(exp)));
        i = j;
        continue;
      }
    }
    // a subscript only straight after a letter (E_0, x_{n}); underscores in prose ("___") are left alone
    if (c === "_" && i > 0 && /[A-Za-z]/.test(src[i - 1])) {
      const m = /^\{([^{}]+)\}|^[A-Za-z0-9]/.exec(src.slice(i + 1));
      if (m) {
        if (buf) out.push(prettyText(buf));
        buf = "";
        out.push(el("sub", {}, m[1] ?? m[0]));
        i += 1 + m[0].length;
        continue;
      }
    }
    buf += c;
    i++;
  }
  if (buf) out.push(prettyText(buf));
  return out;
}

/* ---------------------------------------------------------------- question rendering */
const FORMAT_LABEL = {
  multiple_choice: "Choose one", multiple_choice_one: "Choose one", multiple_choice_multi: "Choose all that apply",
  student_produced_response: "Enter your answer", numeric_entry: "Enter your answer", quantitative_comparison: "Compare the quantities",
};
export const diffLabel = (d) => ({ easy: "Easy", medium: "Medium", hard: "Hard" }[d] || null);

function figure(f) {
  if (!f || typeof f.src !== "string") return null;
  // same-origin paths or inline data images only, never a remote URL
  if (!/^(data:image\/(png|jpeg|gif|webp|svg\+xml);base64,|\/[^/])/i.test(f.src)) return null;
  return el("figure", { class: "fig" },
    el("img", { src: f.src, alt: f.alt || "Figure for this question", loading: "lazy" }),
    f.caption ? el("figcaption", {}, f.caption) : null,
    f.data_table ? el("details", { class: "small" }, el("summary", {}, "Data behind this figure"), table(f.data_table)) : null);
}
function table(t) {
  if (!t || !Array.isArray(t.rows)) return null;
  const head = t.headers || t.columns || [];
  return el("div", { class: "tablewrap", tabindex: "0", role: "region", "aria-label": t.caption || t.title || "Table" },
    el("table", { class: "data" },
      t.caption || t.title ? el("caption", {}, t.caption || t.title) : null,
      head.length ? el("thead", {}, el("tr", {}, head.map((h) => el("th", { scope: "col" }, h)))) : null,
      el("tbody", {}, t.rows.map((r) => el("tr", {}, [].concat(r).map((c, i) => i === 0 ? el("th", { scope: "row" }, c) : el("td", {}, c)))))));
}
export function stimulus(s) {
  if (!s || typeof s !== "object") return null;
  const parts = [];
  if (s.title) parts.push(el("b", {}, s.title));
  if (typeof s.text === "string") parts.push(el("p", { class: "qtext" }, prettyMath(s.text)));
  if (s.table) parts.push(table(s.table));
  if (s.figure) parts.push(figure(s.figure));
  return parts.length ? el("div", { class: "stack" }, parts) : null;
}

/** Quantitative Comparison stems carry "Quantity A: ... Quantity B: ..." in the text. */
function qcSplit(text) {
  const m = /Quantity A\s*[:\-]?\s*([\s\S]*?)\s*Quantity B\s*[:\-]?\s*([\s\S]*)$/i.exec(text || "");
  if (!m) return null;
  const pre = text.slice(0, m.index).trim();
  return { pre, a: m[1].trim(), b: m[2].trim() };
}

export function questionBlock(item, { meta = true } = {}) {
  const fmt = item.answer_format;
  const qc = fmt === "quantitative_comparison" ? qcSplit(item.question) : null;
  return el("div", { class: "stack" },
    meta ? el("div", { class: "qmeta" },
      item.skill_name || item.skill ? el("span", { class: "pill" }, item.skill_name || humanSkill(item.skill)) : null,
      diffLabel(item.difficulty) ? el("span", { class: "pill" }, diffLabel(item.difficulty)) : null) : null,
    stimulus(item.stimulus),
    qc ? [qc.pre ? el("p", { class: "qtext" }, prettyMath(qc.pre)) : null,
      el("div", { class: "qc-cols" }, el("div", { class: "qc-col" }, el("b", {}, "Quantity A"), el("span", { class: "qtext" }, prettyMath(qc.a))),
        el("div", { class: "qc-col" }, el("b", {}, "Quantity B"), el("span", { class: "qtext" }, prettyMath(qc.b))))]
      : el("p", { class: "qtext" }, prettyMath(item.question)));
}
export const humanSkill = (s) => String(s || "").replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

/**
 * Answer input for an item. Returns {node, value(), set(v), lock(correctKey, givenKey), onChange}.
 * Multiple choice: buttons A-E (keyboard: letters and 1-5). Multi: toggles. Otherwise a text box.
 */
export function answerInput(item, { onSubmit } = {}) {
  const fmt = item.answer_format || "";
  const choices = item.choices && Object.keys(item.choices).length ? item.choices : null;
  const multi = Boolean(item.multi) || fmt === "multiple_choice_multi";
  let picked = multi ? new Set() : null;
  const changeFns = [];
  const fire = () => changeFns.forEach((f) => f());
  if (choices) {
    const btns = Object.entries(choices).map(([k, v]) => {
      const b = el("button", { type: "button", class: "choice", [multi ? "aria-checked" : "aria-pressed"]: "false", role: multi ? "checkbox" : null, dataset: { key: k } },
        el("span", { class: "key" }, k), el("span", { class: "ctext" }, prettyMath(v)));
      b.addEventListener("click", () => {
        if (multi) {
          picked.has(k) ? picked.delete(k) : picked.add(k);
          b.setAttribute("aria-checked", String(picked.has(k)));
        } else {
          picked = k;
          btns.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
        }
        fire();
      });
      return b;
    });
    const node = el("div", { class: "choices", role: multi ? "group" : "radiogroup", "aria-label": FORMAT_LABEL[fmt] || "Answer choices" }, btns);
    const keys = Object.keys(choices);
    const onKey = (e) => {
      if (!node.isConnected) { document.removeEventListener("keydown", onKey); return; }
      if (e.target.closest("input, textarea, select") || e.metaKey || e.ctrlKey || e.altKey) return;
      const k = e.key.toUpperCase();
      const idx = keys.indexOf(k) >= 0 ? keys.indexOf(k) : /^[1-9]$/.test(e.key) ? Number(e.key) - 1 : -1;
      if (idx >= 0 && btns[idx] && !btns[idx].disabled) { btns[idx].click(); e.preventDefault(); }
      else if (e.key === "Enter" && onSubmit && !e.target.closest("button")) { onSubmit(); }
    };
    document.addEventListener("keydown", onKey);
    return {
      node,
      value: () => multi ? [...picked].sort() : picked,
      filled: () => multi ? picked.size > 0 : picked != null,
      set(v) { if (multi) { picked = new Set([].concat(v || [])); btns.forEach((b) => b.setAttribute("aria-checked", String(picked.has(b.dataset.key)))); } else { picked = v || null; btns.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.key === picked))); } },
      lock(correct, given) {
        const right = new Set([].concat(correct || []));
        const mine = new Set([].concat(given || []));
        btns.forEach((b) => { b.disabled = true; const k = b.dataset.key; if (right.has(k)) b.classList.add("is-correct"); else if (mine.has(k)) b.classList.add("is-wrong"); });
      },
      onChange(f) { changeFns.push(f); },
    };
  }
  const input = el("input", { class: "input", type: "text", inputmode: "decimal", autocomplete: "off", spellcheck: "false",
    "aria-label": "Your answer", placeholder: fmt === "student_produced_response" ? "e.g. 12, 3/4 or 0.75" : "Your answer", maxlength: "40" });
  input.addEventListener("input", fire);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && onSubmit) { e.preventDefault(); onSubmit(); } });
  return {
    node: el("div", { class: "numeric" }, input, el("span", { class: "hint" }, "Fractions like 3/4 are fine.")),
    value: () => input.value.trim(),
    filled: () => input.value.trim().length > 0,
    set(v) { input.value = v || ""; },
    lock() { input.disabled = true; },
    onChange(f) { changeFns.push(f); },
    focus() { input.focus(); },
  };
}

/** Pull the choice letter(s) out of "D (9)" or "B" or "120". */
export function answerKeys(display) {
  if (Array.isArray(display)) return display;
  const s = String(display ?? "");
  const m = s.match(/^([A-E](?:\s*,\s*[A-E])*)\b/);
  return m ? m[1].split(/\s*,\s*/) : [];
}

export function solutionDetails(lines, faster, { open = false, label = "See the worked solution" } = {}) {
  if (!lines || !lines.length) return null;
  return el("details", { class: "sol", open },
    el("summary", {}, label),
    el("ol", {}, lines.map((l) => el("li", { class: "math" }, prettyMath(l)))),
    faster ? el("p", { class: "small muted", style: null }, el("b", {}, "Faster: "), prettyMath(faster)) : null);
}

export function fmtDate(iso) {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
  return isNaN(d) ? "" : d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: d.getFullYear() === new Date().getFullYear() ? undefined : "numeric" });
}
export function daysUntil(iso) {
  if (!iso) return null;
  const d = new Date(iso + "T00:00:00"), now = new Date();
  now.setHours(0, 0, 0, 0);
  return Math.round((d - now) / 86400000);
}
export function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}
