// Generates test/math_plain_goldens.json for typesetPlain() in lib/util/math_text.dart.
// Usage:  node tool/gen_plain_goldens.js [path/to/web/app.html]
// mathText() is cut unchanged out of web/app.html. typesetPlain() below is the JavaScript twin of the Dart function
// (same regular expressions, same order); the Dart test compares the Dart function with this output.
const fs = require("fs");
const path = require("path");
const html = process.argv[2] || path.join(__dirname, "..", "..", "..", "web", "app.html");
const src = fs.readFileSync(html, "utf8");
const start = src.indexOf("function mathText(t){");
const end = src.indexOf("\n}\n", start);
const mathText = new Function(src.slice(start, end + 2) + "\nreturn mathText;")();

const SUP = {"0":"⁰","1":"¹","2":"²","3":"³","4":"⁴","5":"⁵","6":"⁶","7":"⁷","8":"⁸","9":"⁹","-":"⁻","+":"⁺","n":"ⁿ","x":"ˣ"};
const SUB = {"0":"₀","1":"₁","2":"₂","3":"₃","4":"₄","5":"₅","6":"₆","7":"₇","8":"₈","9":"₉"};
const mapAll = (s, table) => { let o = ""; for (const c of s) { if (!(c in table)) return ""; o += table[c]; } return o; };
function typesetPlain(t) {
  let x = String(t || "");
  x = x.replace(/\^\(((?:[^()]|\([^()]*\)){1,24})\)/g, (m, a) => mapAll(a.replace(/ /g, ""), SUP) || `^(${a})`);
  x = x.replace(/\bsqrt\(((?:[^()]|\([^()]*\))*)\)/g, (m, a) => `√(${a})`);
  x = x.replace(/\b([A-Za-z])_(\{[^{}]{1,6}\}|\d{1,3}|[a-z])(?![A-Za-z0-9])/g, (m, b, s) => {
    const inner = s.startsWith("{") ? s.slice(1, -1) : s; const mp = mapAll(inner, SUB); return mp ? b + mp : m; });
  x = x.replace(/<=/g, "≤").replace(/>=/g, "≥");
  x = x.replace(/(\d)\s*\*\s*(?=\d)/g, "$1 × ").replace(/\s*\*\s*/g, "·");
  return mathText(x);
}

const hand = ["", "3^(2x) = 81", "2^(x + 1) = 32", "sqrt(16) + sqrt(x + 1)", "sqrt((4*x - 2)^2)", "a_1 + a_{12} + a_n", "x <= 5 and y >= 2",
  "3*3^((h - 2)/3) = 243", "4*x + 2 * 5", "A jacket costs $40 after a 20% discount.", "(x - 7)^2 and f(-2)^3", "2^(t + 4) and 5^(-1)", "\\frac{1}{2} x^2"];
const sample = JSON.parse(fs.readFileSync(path.join(__dirname, "bank_sample.json"), "utf8"));
const cases = [...hand, ...sample].map((input) => ({ input, expected: typesetPlain(input) }));
fs.writeFileSync(path.join(__dirname, "..", "test", "math_plain_goldens.json"), JSON.stringify({ generated_from: "web/app.html mathText + the JS twin of typesetPlain", cases }, null, 1));
console.log("wrote", cases.length, "cases");
