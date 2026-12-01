"""Viewport (not stitched) screenshots for the approval pack: 360, 390, 430, 768, 1024, 1440; light at every width, dark at 360, 390 and
1440. Each image is exactly what a visitor sees in one window. Also reports whether the sticky header covers an anchor target.
Serve:  cd reports/round5/preview && PYTHONPATH=../../../src python -m uvicorn mini:app --port 8801
Run:    python3 reports/round5/preview/take_viewports.py [http://localhost:8801]"""
import asyncio, sys
from pathlib import Path
from playwright.async_api import async_playwright
OUT = Path(__file__).resolve().parent / "viewport"; OUT.mkdir(exist_ok=True)
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8801").rstrip("/")
WIDTHS = [360, 390, 430, 768, 1024, 1440]
DARK = {360, 390, 1440}

async def shot(pg, name):
    await pg.wait_for_timeout(350); await pg.screenshot(path=str(OUT / name))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for theme in ("light", "dark"):
            for w in WIDTHS:
                if theme == "dark" and w not in DARK: continue
                h = 900 if w >= 1024 else 844 if w >= 768 else 800
                ctx = await b.new_context(viewport={"width": w, "height": h}, color_scheme=theme)
                pg = await ctx.new_page(); await pg.goto(f"{BASE}/home"); await pg.wait_for_selector("#check:not([disabled])")
                tag = f"{w}-{theme}"
                await shot(pg, f"home-top-{tag}.png")
                await pg.click("#check"); await pg.wait_for_selector("#verdict.show")
                await pg.evaluate("document.getElementById('try').scrollIntoView({block:'start'})"); await shot(pg, f"demo-result-{tag}.png")
                await pg.click("#verdict >> text=Save this as my first attempt"); await pg.evaluate("document.getElementById('handoff').scrollIntoView({block:'center'})"); await shot(pg, f"demo-save-{tag}.png")
                await pg.goto(f"{BASE}/home"); await pg.wait_for_selector("#check:not([disabled])")
                await pg.click("[data-sample-kind=cannot_prove]"); await pg.wait_for_selector("#verdict.show"); await pg.evaluate("document.getElementById('try').scrollIntoView({block:'start'})"); await shot(pg, f"demo-cant-pin-down-{tag}.png")
                await pg.evaluate("document.querySelector('.st-step[data-stage=\"2\"]').scrollIntoView({block:'center'})"); await shot(pg, f"story-{tag}.png")
                await pg.evaluate("document.querySelector('#pricing').scrollIntoView()"); await shot(pg, f"pricing-{tag}.png")
                cover = await pg.evaluate("""() => { document.documentElement.style.scrollBehavior='auto'; const hd = document.querySelector('header'); const hb = hd.getBoundingClientRect().bottom; const out = [];
                  for (const id of ['try','how','differences','honest','pricing']) { const e = document.getElementById(id); if (!e) continue; e.scrollIntoView({behavior:'instant', block:'start'}); const t = (e.querySelector('h2')||e).getBoundingClientRect().top; out.push([id, Math.round(t - hb), getComputedStyle(hd).position]); } return out }""")
                print(tag, "heading minus header bottom (px, negative = covered):", cover, flush=True)
                await pg.goto(f"{BASE}/how-we-verify"); await shot(pg, f"verify-top-{tag}.png")
                await ctx.close()
        await b.close()
asyncio.run(main())
