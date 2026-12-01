// Generates test/math_text_goldens.json from the REAL mathText() in web/app.html.
// Usage (from anywhere):  node tool/gen_math_goldens.js [path/to/web/app.html]
// The function source is cut out of app.html and evaluated unchanged, so the golden outputs are exactly what the
// web app produces. Re-run when mathText changes in the web app.
const fs = require("fs");
const path = require("path");

const html = process.argv[2] || path.join(__dirname, "..", "..", "..", "web", "app.html");
const src = fs.readFileSync(html, "utf8");
const start = src.indexOf("function mathText(t){");
if (start < 0) throw new Error("mathText not found in " + html);
const end = src.indexOf("\n}\n", start);
if (end < 0) throw new Error("end of mathText not found");
const fnSource = src.slice(start, end + 2);
// eslint-disable-next-line no-new-func
const mathText = new Function(fnSource + "\nreturn mathText;")();

const inputs = [
  "",
  "plain text 12 + 3 = 15",
  "x^2 - 5x - 14 = 0",
  "2^(x + 1) = 32",
  "\\frac{1}{2}",
  "\\frac{x+1}{2}",
  "\\dfrac{3}{4} + \\tfrac{a b}{c}",
  "\\frac{\\frac{1}{2}}{3}",
  "\\frac{\\frac{1}{2}}{\\frac{3}{4}}",
  "\\frac{1}{2",
  "\\sqrt{16} + \\sqrt{x+1}",
  "\\sqrt{\\frac{1}{4}}",
  "x^{2} + y^{10} + z^{-1} + w^{n+1}",
  "x^{abc} and 2^{1234} and e^{x}",
  "x^2 y^3 z^n w^a",
  "e^{-x} + 3^{+2}",
  "90^{\\circ} and 45^\\circ",
  "\\pi r^2 \\cdot 2 \\times 3 \\div 4",
  "a \\leq b \\le c \\geq d \\ge e \\neq f \\pm g \\approx h",
  "\\theta = \\infty",
  "\\left( x \\right) \\text{ units } \\mathrm{cm}",
  "a\\,b\;c\\!d\\quad e",
  "\\pix \\cdotx \\timesx",
  "\\pi\\cdot\\times",
  "  leading   and\ttrailing\n\nwhitespace  ",
  "line one\nline two\r\nline three",
  "{braces} {{nested}} stay removed",
  "A circle has an area of 49π. What is the circumference?",
  "\\frac{-3}{x}",
  "\\frac{3.5}{2.25}",
  "\\frac{a_1}{b_2}",
  "\\frac{}{}",
  "\\sqrt{}",
  "x^{} y^",
  "5 units wide　done",
  "\\\\frac{1}{2}",
  "if \\frac{2x+3}{5} = 7 then x^{2} - \\sqrt{x} = ?",
  "\\leq\\geq\\neq",
  "price is $40 after 20% off",
  "emoji 😀 and \\pi",
  "\\frac{1}{2}\\frac{3}{4}",
  "\\text{if } x^{2}=4",
  "3^{12} 3^{123} 3^{1234}",
  "\\left\\{ 1, 2 \\right\\}",
];

const cases = inputs.map((input) => ({ input, expected: mathText(input) }));
const out = path.join(__dirname, "..", "test", "math_text_goldens.json");
fs.writeFileSync(out, JSON.stringify({ source: "web/app.html mathText", cases }, null, 1) + "\n");
console.log("wrote", cases.length, "cases to", out);
