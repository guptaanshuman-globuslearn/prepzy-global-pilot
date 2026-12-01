// Runs the stimulus renderers of web/app.html (the block between STIM:BEGIN and STIM:END) in a bare
// sandbox: no DOM, no network. Usage: node stim_harness.js web/app.html < items.json > out.json
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const a = html.indexOf("/*STIM:BEGIN*/"), b = html.indexOf("/*STIM:END*/");
if (a < 0 || b < 0) { console.error("STIM markers missing"); process.exit(2); }
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const lib = new Function("esc", html.slice(a, b) + "\nreturn {stimulusHtml};")(esc);
const items = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(items.map((it) => { try { return lib.stimulusHtml(it); } catch (e) { return "THROW:" + e.message; } })));
