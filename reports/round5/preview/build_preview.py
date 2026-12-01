"""Builds a clickable, file:// -safe preview of the generated home, how-we-verify and trust pages into ./site/.
    python reports/round5/preview/build_preview.py      then open reports/round5/preview/site/index.html
The preview is a copy of web/*.html with root-relative links made relative and the demo pack embedded (browsers block fetch() on file://).
It changes no generated file and no source; regenerate it after every build."""
import json, re, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; OUT = Path(__file__).resolve().parent / "site"
shutil.rmtree(OUT, ignore_errors=True); (OUT / "assets").mkdir(parents=True); (OUT / "site").mkdir()
for f in ("site.css", "site.js", "home.css", "home.js"): shutil.copy(ROOT / "web/assets" / f, OUT / "assets" / f)
pack = (ROOT / "web/site/demo_pack.json").read_text(encoding="utf-8"); (OUT / "site/demo_pack.json").write_text(pack, encoding="utf-8")
shim = "<script>(function(){var P=" + json.dumps(json.loads(pack), separators=(",", ":")).replace("</", "<\\/") + ";var f=window.fetch;window.fetch=function(u,o){return String(u).indexOf('demo_pack.json')>-1?Promise.resolve(new Response(JSON.stringify(P))):f.apply(this,arguments)}})();</script>"
PAGES = {"index.html": "index.html", "how-we-verify.html": "how-we-verify.html", "trust.html": "trust.html"}
for src, dst in PAGES.items():
    h = (ROOT / "web" / src).read_text(encoding="utf-8")
    h = h.replace("{{BASE_URL}}", ".").replace("{{APP_URL}}", "#app")
    h = re.sub(r'(href|src)="/assets/', r'\1="assets/', h)
    for a, b in (('href="/home"', 'href="index.html"'), ('href="/home#', 'href="index.html#'), ('href="/how-we-verify"', 'href="how-we-verify.html"'),
                 ('href="/trust"', 'href="trust.html"'), ('href="#app/"', 'href="#app"')):
        h = h.replace(a, b)
    h = h.replace('data-pack="/site/demo_pack.json"', 'data-pack="site/demo_pack.json"').replace('<script src="assets/home.js', shim + '<script src="assets/home.js')
    (OUT / dst).write_text(h, encoding="utf-8")
print("preview written to", OUT)
