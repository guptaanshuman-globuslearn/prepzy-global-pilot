#!/usr/bin/env python3
"""Rendering sweep: every served question and its choices rendered with the app's own mx() and CSS, in batches of 200, at 360, 768 and
1440 px. Per item: raw LaTeX left, horizontal overflow, clipped option, broken figure, console errors. Output feeds
reports/strict_5h_20261119/render_sweep.json and the review queue's worst_render_defect column."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from prepzy_check import serve_gate as G  # noqa: E402
from prepzy_check.cartridge import load_all  # noqa: E402

OUT = ROOT / "reports" / "strict_5h_20261119"
WIDTHS = (360, 768, 1440)
BATCH = 200

JS = """async (items) => {
  const out = [];
  const host = document.getElementById('host'); host.innerHTML = '';
  for (const it of items) {
    const card = document.createElement('div'); card.className = 'panel'; card.dataset.id = it.id; card.style.margin = '0 0 12px';
    let fig = '';
    if (it.fig) fig = `<img class="figimg" alt="${esc(it.fig.alt)}" src="${it.fig.src}" style="max-width:100%">`;
    card.innerHTML = `${fig}<div class="qtext">${mx(it.q)}</div>` + Object.entries(it.c).map(([k, v]) =>
      `<button class="choice" type="button"><b>${k}</b><span>${mx(v)}</span></button>`).join('');
    host.appendChild(card);
  }
  await Promise.all([...host.querySelectorAll('img')].map(i => i.decode().catch(() => null)));
  for (const card of host.children) {
    const defects = [];
    const w = card.getBoundingClientRect().width;
    if (card.scrollWidth > card.clientWidth + 1) defects.push('horizontal_overflow');
    for (const el of card.querySelectorAll('.qtext,.choice,.choice span')) {
      if (el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX !== 'visible') defects.push('clipped');
      const r = el.getBoundingClientRect(); if (r.right > window.innerWidth + 1) defects.push('beyond_viewport');
    }
    const text = card.innerText;
    if (/\\\\[A-Za-z]{2,}|\\^\\{|_\\{|\\$[^$]{0,80}[\\\\^_]/.test(text)) defects.push('raw_latex');
    const img = card.querySelector('img'); if (img && !(img.complete && img.naturalWidth > 0)) defects.push('figure_not_loaded');
    out.push([card.dataset.id, [...new Set(defects)]]);
  }
  return out;
}"""


def page_html() -> str:
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    esc = re.search(r"const esc=\(t\)=>[^\n]*", html).group(0)
    i = html.index("function mx(t){")
    j = html.index('/* "Talk it through"', i)
    k = html.index("function mxE(x){")                     # mx's rules live in mxE inside the MD block (S4)
    rules = html[k:html.index("function mdInline(", k)]
    return f"<!doctype html><meta name=viewport content='width=device-width'><style>{css}</style><body><main id=host></main><script>{esc}\n{rules}\n{html[i:j]}</script>"


def main() -> int:
    page = page_html()
    carts = load_all(ROOT / "cartridges")
    items = []
    for cid in G.OPEN_BANKS:
        for q in carts[cid].questions.values():
            fig = (q.stimulus or {}).get("figure") if q.stimulus and q.stimulus.get("type") == "figure" else None
            items.append({"id": q.id, "q": q.question, "c": q.choices, "fig": {"src": fig["src"], "alt": fig.get("alt", "")} if fig else None})
    result: dict[str, dict[str, list[str]]] = {}
    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w in WIDTHS:
            pg = b.new_page(viewport={"width": w, "height": 900})
            pg.on("console", lambda m: errors.append(m.text[:120]) if m.type == "error" else None)
            pg.set_content(page)
            for k in range(0, len(items), BATCH):
                for iid, d in pg.evaluate(JS, items[k:k + BATCH]):
                    if d:
                        result.setdefault(iid, {})[str(w)] = d
            pg.close()
        b.close()
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"items": len(items), "widths": list(WIDTHS), "batch": BATCH, "items_with_defects": len(result), "console_errors": errors[:20],
               "by_defect": {}, "defects": result}
    for per in result.values():
        for d in {x for v in per.values() for x in v}:
            summary["by_defect"][d] = summary["by_defect"].get(d, 0) + 1
    (OUT / "render_sweep.json").write_text(json.dumps(summary, indent=1, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("items", "items_with_defects", "by_defect", "console_errors")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
