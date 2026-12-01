"""Screenshots of the real generated pages at 360, 390, 430, 768, 1024, 1440, light and dark (headless Chrome, Playwright).
Serve:  cd reports/round5/preview && PYTHONPATH=../../../src python -m uvicorn mini:app --port 8801
Run:    python3 reports/round5/preview/take_screens.py [http://localhost:8801]"""
import asyncio, os, sys
from pathlib import Path
from playwright.async_api import async_playwright
OUT = Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8801").rstrip("/")
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")
WIDTHS = [360, 390, 430, 768, 1024, 1440]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for theme in ("light", "dark"):
            for w in WIDTHS:
                ctx = await b.new_context(viewport={"width": w, "height": 900 if w >= 768 else 800}, color_scheme=theme)
                pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
                await pg.goto(f"{BASE}/home"); await pg.wait_for_timeout(700)
                await pg.screenshot(path=str(OUT / f"top-{w}-{theme}.png"))
                await pg.click("#check"); await pg.wait_for_selector("#verdict.show", timeout=9000); await pg.wait_for_timeout(500)
                await pg.locator("#try").screenshot(path=str(OUT / f"demo-found-{w}-{theme}.png"))
                await pg.click("#verdict >> text=Try a fresh question"); await pg.wait_for_timeout(300)
                await pg.click("#verdict >> text=Save this as my first attempt"); await pg.wait_for_timeout(400)
                await pg.locator("#try").screenshot(path=str(OUT / f"demo-handoff-{w}-{theme}.png"))
                await pg.screenshot(path=str(OUT / f"page-{w}-{theme}.png"), full_page=True)
                for st in (2, 4):
                    await pg.evaluate(f"document.querySelector('.st-step[data-stage=\"{st}\"]').scrollIntoView({{block:'center'}})"); await pg.wait_for_timeout(1000)
                    await pg.screenshot(path=str(OUT / f"story{st}-{w}-{theme}.png"))
                await pg.evaluate("document.querySelector('#pricing').scrollIntoView()"); await pg.wait_for_timeout(500)
                await pg.screenshot(path=str(OUT / f"pricing-{w}-{theme}.png"))
                await pg.goto(f"{BASE}/home"); await pg.wait_for_timeout(500)
                await pg.click("[data-sample-kind=cannot_prove]"); await pg.wait_for_selector("#verdict.show", timeout=9000); await pg.wait_for_timeout(400)
                await pg.locator("#try").screenshot(path=str(OUT / f"demo-cantprove-{w}-{theme}.png"))
                await pg.goto(f"{BASE}/how-we-verify"); await pg.wait_for_timeout(300)
                await pg.screenshot(path=str(OUT / f"verify-{w}-{theme}.png"), full_page=True)
                await pg.goto(f"{BASE}/home"); await pg.wait_for_timeout(400)
                ov = await pg.evaluate("document.documentElement.scrollWidth - innerWidth")
                print(theme, w, "overflow", ov, "errors", errs, flush=True)
                await ctx.close()
        await b.close()
asyncio.run(main())
