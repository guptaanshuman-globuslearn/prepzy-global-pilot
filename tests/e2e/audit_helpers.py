"""Contrast, tap-target and reduced-motion audit helpers for the R7 step 5 tests (run inside the page)."""
from __future__ import annotations

AUDIT_JS = r"""
() => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', {willReadFrequently: true});
  const rgba = (c) => { cx.clearRect(0,0,1,1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0,0,1,1); const d = cx.getImageData(0,0,1,1).data; return [d[0],d[1],d[2],d[3]/255]; };
  const lum = ([r,g,b]) => { const f = v => { v/=255; return v<=.03928 ? v/12.92 : Math.pow((v+.055)/1.055,2.4) }; return .2126*f(r)+.7152*f(g)+.0722*f(b); };
  const over = (top, bot) => { const a = top[3]; return [0,1,2].map(i => top[i]*a + bot[i]*(1-a)).concat([1]); };
  const bgOf = (el) => { let stack = []; for (let n = el; n; n = n.parentElement) { const s = getComputedStyle(n); const c = rgba(s.backgroundColor); if (c[3] > 0) stack.push(c); if (c[3] >= 1) break; }
    let base = rgba(getComputedStyle(document.documentElement).backgroundColor); if (base[3] < 1) base = over(base, [255,255,255,1]);
    for (let i = stack.length - 1; i >= 0; i--) base = over(stack[i], base); return base; };
  const visible = (el) => { const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false; for (let n = el; n; n = n.parentElement) { if (n.tagName === 'DETAILS' && !n.open && !(el.tagName === 'SUMMARY' && el.parentElement === n)) return false; const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) return false; } return true; };
  const low = [], small = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode; if (!t.nodeValue.trim()) continue; const el = t.parentElement; if (!el || seen.has(el) || el.closest('script,style,noscript,svg')) continue; seen.add(el);
    if (!visible(el)) continue; const s = getComputedStyle(el); if (s.position === 'fixed' && false) continue;
    if (el.closest('.sr') || el.matches('.sr')) continue;
    let fg = rgba(s.color); const bg = bgOf(el); fg = over(fg, bg); const L1 = lum(fg), L2 = lum(bg); const cr = (Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
    const px = parseFloat(s.fontSize), bold = parseInt(s.fontWeight) >= 700, large = px >= 24 || (px >= 18.66 && bold);
    if (cr < (large ? 3 : 4.5) - 0.01 && !el.disabled) low.push({text: t.nodeValue.trim().slice(0,40), ratio: +cr.toFixed(2), tag: el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '')});
  }
  const sel = 'button, [role=button], input:not([type=hidden]), select, textarea, summary, nav a, .btn, a.btn, [role=tab]';
  for (const el of document.querySelectorAll(sel)) {
    if (!visible(el) || el.closest('.sr') || el.closest('[aria-hidden="true"]')) continue; if (el.type === 'checkbox' || el.type === 'radio') { const l = el.closest('label'); if (l) { const r = l.getBoundingClientRect(); if (r.height >= 44) continue; } }
    const r = el.getBoundingClientRect(); if (r.height < 43.5 || r.width < 43.5) small.push({tag: el.tagName.toLowerCase() + (el.id ? '#' + el.id : ''), text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0,30), w: Math.round(r.width), h: Math.round(r.height)});
  }
  return {low, small};
}
"""


def audit(pg) -> dict:
    return pg.evaluate(AUDIT_JS)
