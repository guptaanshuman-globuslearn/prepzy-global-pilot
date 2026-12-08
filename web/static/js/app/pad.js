// The writing pad: a sheet of squared paper to write maths working on with a finger, a mouse or a stylus
// (Apple Pencil, Surface Pen, S Pen). Used by Find my mistake ("Write it") and as the scratch pad in mocks.
//
// How it works
//  * Strokes are vectors: [{ t: "pen", w, c, p: [[x, y, pressure], ...] }] in sheet coordinates (CSS pixels of a
//    fixed 1000-wide sheet), so they redraw sharply at any size or pixel density and are small to keep.
//  * Pointer events with touch-action:none. Once a pen has touched the sheet, finger touches are ignored
//    (palm rejection), so a student can rest their hand while writing with a pencil.
//  * Pen width follows pressure when the device reports it; curves are smoothed through midpoints.
//  * The eraser removes whole strokes it touches (what students expect from GoodNotes/Notability).
//  * exportPng() renders the strokes on plain white, cropped to the writing with a margin: the squared paper is
//    only on screen, so the handwriting reader sees ink and nothing else.
// Nothing is sent anywhere from here: the caller decides what to do with the image.
"use strict";
import { el, icon } from "./ui.js";

const SHEET_W = 1000;                 // sheet coordinate width; height grows with "More space"
const START_H = 1300;
const INK = { black: "#1d1d1f", blue: "#0a5bd8", red: "#d70015" };

/** Draw strokes onto a 2D context already scaled to sheet coordinates. */
function drawStrokes(ctx, strokes) {
  for (const s of strokes) drawStroke(ctx, s);
}
function drawStroke(ctx, s) {
  const p = s.p;
  if (!p.length) return;
  ctx.strokeStyle = INK[s.c] || s.c || INK.black;
  ctx.fillStyle = ctx.strokeStyle;
  ctx.lineCap = "round"; ctx.lineJoin = "round";
  if (p.length === 1) {
    ctx.beginPath(); ctx.arc(p[0][0], p[0][1], width(s, p[0]) / 2, 0, Math.PI * 2); ctx.fill(); return;
  }
  for (let i = 1; i < p.length; i++) {
    const a = p[i - 1], b = p[i];
    const m0 = i > 1 ? mid(p[i - 2], a) : a, m1 = mid(a, b);
    ctx.lineWidth = width(s, b);
    ctx.beginPath(); ctx.moveTo(m0[0], m0[1]); ctx.quadraticCurveTo(a[0], a[1], m1[0], m1[1]); ctx.stroke();
  }
  const last = p[p.length - 1], prev = mid(p[p.length - 2], last);
  ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(last[0], last[1]); ctx.stroke();
}
const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
const width = (s, pt) => s.w * (pt[2] ? 0.55 + pt[2] * 0.9 : 1);

function bounds(strokes) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const s of strokes) for (const [x, y] of s.p) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  return x0 === Infinity ? null : { x0, y0, x1, y1 };
}

/** Render strokes to a PNG File on white, cropped to the writing. Resolves null when there is no ink. */
export function exportPng(strokes, name = "written-working.png") {
  const b = bounds(strokes);
  if (!b) return Promise.resolve(null);
  const pad = 40, scale = 2;
  const w = Math.min(SHEET_W, b.x1 - b.x0 + pad * 2), h = b.y1 - b.y0 + pad * 2;
  const c = document.createElement("canvas");
  c.width = Math.ceil(w * scale); c.height = Math.ceil(h * scale);
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, c.width, c.height);
  ctx.setTransform(scale, 0, 0, scale, (pad - b.x0) * scale, (pad - b.y0) * scale);
  drawStrokes(ctx, strokes.map((s) => ({ ...s, c: "black" })));        // one ink colour for the reader
  return new Promise((res) => c.toBlob((blob) => res(blob ? new File([blob], name, { type: "image/png" }) : null), "image/png"));
}

/** A live sheet: canvas + strokes + history. Mount `node` anywhere; call `destroy()` when done. */
export function sheet({ strokes = [], height = START_H, onChange } = {}) {
  let list = strokes.map((s) => ({ ...s, p: s.p.slice() }));
  let h = Math.max(height, (bounds(list) || { y1: 0 }).y1 + 300);
  const undo = [], redo = [];
  let tool = "pen", colour = "black", size = 3.2, penSeen = false, cur = null, pid = null;
  const canvas = el("canvas", { class: "pad-canvas", "aria-label": "Writing area. Write with a finger, mouse or stylus." });
  const wrap = el("div", { class: "pad-sheet" }, canvas);
  let ctx, k = 1;

  function layout() {
    const cssW = wrap.clientWidth || SHEET_W;
    k = cssW / SHEET_W;
    const dpr = Math.min(3, window.devicePixelRatio || 1);
    canvas.style.width = cssW + "px"; canvas.style.height = h * k + "px";
    canvas.width = Math.round(cssW * dpr); canvas.height = Math.round(h * k * dpr);
    wrap.style.setProperty("--grid", 32 * k + "px");
    ctx = canvas.getContext("2d");
    ctx.setTransform(dpr * k, 0, 0, dpr * k, 0, 0);
    redraw();
  }
  function redraw() {
    if (!ctx) return;
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, canvas.width, canvas.height); ctx.restore();
    drawStrokes(ctx, list);
  }
  const at = (e) => {
    const r = canvas.getBoundingClientRect();
    return [Math.round(((e.clientX - r.left) / k) * 10) / 10, Math.round(((e.clientY - r.top) / k) * 10) / 10,
      e.pointerType === "pen" && e.pressure ? Math.round(e.pressure * 100) / 100 : 0];
  };
  const changed = () => { if (onChange) onChange(list); };
  function eraseAt(pt) {
    const r = 14 / Math.max(k, 0.4);
    const before = list.length;
    const keep = list.filter((s) => !s.p.some(([x, y]) => Math.abs(x - pt[0]) < r && Math.abs(y - pt[1]) < r));
    if (keep.length !== before) { undo.push(list); redo.length = 0; list = keep; redraw(); changed(); }
  }
  canvas.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "pen") penSeen = true;
    else if (penSeen && e.pointerType === "touch") return;               // palm rejection
    if (pid !== null) return;
    e.preventDefault();
    pid = e.pointerId;
    try { canvas.setPointerCapture(e.pointerId); } catch { /* no capture: the stroke still draws while over the sheet */ }
    const pt = at(e);
    const erasing = tool === "eraser" || e.button === 5 || (e.buttons & 32);
    if (erasing) { cur = { erase: true }; eraseAt(pt); return; }
    cur = { t: "pen", w: size, c: colour, p: [pt] };
    drawStroke(ctx, cur);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (e.pointerId !== pid || !cur) return;
    e.preventDefault();
    const evs = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
    for (const ev of evs.length ? evs : [e]) {
      const pt = at(ev);
      if (cur.erase) { eraseAt(pt); continue; }
      const last = cur.p[cur.p.length - 1];
      if (Math.abs(pt[0] - last[0]) + Math.abs(pt[1] - last[1]) < 0.8) continue;
      cur.p.push(pt);
      const n = cur.p.length;
      drawStroke(ctx, { ...cur, p: cur.p.slice(Math.max(0, n - 3)) });
    }
  });
  const end = (e) => {
    if (e.pointerId !== pid) return;
    pid = null;
    if (cur && !cur.erase) {
      undo.push(list); redo.length = 0;
      list = [...list, cur];
      if (cur.p.some(([, y]) => y > h - 160)) { h += 500; layout(); }   // keep room below the writing
      changed();
    }
    cur = null;
  };
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", end);
  const ro = new ResizeObserver(() => layout());
  ro.observe(wrap);
  requestAnimationFrame(layout);
  return {
    node: wrap,
    get strokes() { return list; },
    get empty() { return !list.length; },
    setTool(t) { tool = t; wrap.classList.toggle("erasing", t === "eraser"); },
    setColour(c) { colour = c; tool = "pen"; wrap.classList.remove("erasing"); },
    setSize(s) { size = s; },
    undo() { if (!undo.length) return; redo.push(list); list = undo.pop(); redraw(); changed(); },
    redo() { if (!redo.length) return; undo.push(list); list = redo.pop(); redraw(); changed(); },
    clear() { if (!list.length) return; undo.push(list); redo.length = 0; list = []; redraw(); changed(); },
    more() { h += 600; layout(); },
    destroy() { ro.disconnect(); },
  };
}

/** The toolbar for a sheet: pen colours, eraser, undo, redo, clear, more space. */
export function toolbar(sh, { compact = false } = {}) {
  const btn = (label, ic, fn, extra = {}) => el("button", { type: "button", class: "pad-tool", "aria-label": label, title: label, onclick: fn, ...extra }, icon(ic), compact ? null : el("span", {}, label));
  const tools = el("div", { class: "pad-tools", role: "toolbar", "aria-label": "Writing tools" });
  const swatches = Object.keys(INK).map((c) => el("button", { type: "button", class: "pad-ink", "aria-label": `${c} pen`, title: `${c[0].toUpperCase() + c.slice(1)} pen`, "aria-pressed": String(c === "black"), style: `--ink:${INK[c]}`,
    onclick: () => { sh.setColour(c); mark(c); } }));
  const eraser = btn("Eraser", "eraser", () => { sh.setTool("eraser"); mark("eraser"); }, { "aria-pressed": "false" });
  function mark(which) {
    swatches.forEach((s, i) => s.setAttribute("aria-pressed", String(Object.keys(INK)[i] === which)));
    eraser.setAttribute("aria-pressed", String(which === "eraser"));
  }
  tools.append(el("div", { class: "pad-group" }, swatches, eraser),
    el("div", { class: "pad-group" }, btn("Undo", "undo", () => sh.undo()), btn("Redo", "redo", () => sh.redo()), btn("Clear", "trash", () => sh.clear())),
    el("div", { class: "pad-group" }, btn("More space", "plus", () => sh.more())));
  return tools;
}

/**
 * A full-screen pad. Resolves { file, strokes } when the student presses the main button, or null if they close it.
 * `done` labels the main button; `strokes` re-opens earlier writing to edit.
 */
export function openPad({ title = "Write your working", hint = "One step per line, top to bottom. A stylus works best; a finger or mouse works too.",
  done = "Use this page", strokes = [] } = {}) {
  return new Promise((resolve) => {
    const sh = sheet({ strokes });
    const finish = async (keep) => {
      if (keep && sh.empty) { sh.node.classList.add("shake"); setTimeout(() => sh.node.classList.remove("shake"), 400); return; }
      const file = keep ? await exportPng(sh.strokes) : null;
      document.removeEventListener("keydown", onKey);
      sh.destroy(); overlay.remove(); document.body.classList.remove("pad-open");
      if (opener && opener.focus) opener.focus();
      resolve(keep ? { file, strokes: sh.strokes } : null);
    };
    const onKey = (e) => {
      if (e.key === "Escape") { e.preventDefault(); finish(false); }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? sh.redo() : sh.undo(); }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") { e.preventDefault(); sh.redo(); }
    };
    const opener = document.activeElement;
    const useBtn = el("button", { class: "btn btn-primary", type: "button", onclick: () => finish(true) }, icon("check"), done);
    const overlay = el("div", { class: "pad-overlay", role: "dialog", "aria-modal": "true", "aria-label": title },
      el("header", { class: "pad-head" },
        el("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: () => finish(false) }, icon("x"), "Cancel"),
        el("div", { class: "pad-title" }, el("b", {}, title), el("span", {}, hint)),
        useBtn),
      toolbar(sh),
      el("div", { class: "pad-scroll" }, sh.node));
    document.body.append(overlay);
    document.body.classList.add("pad-open");
    document.addEventListener("keydown", onKey);
    useBtn.focus();
  });
}

/** Render saved strokes to a PNG File (used to send a mock's scratch work to Find my mistake). */
export const strokesToFile = (strokes, name) => exportPng(strokes, name);
