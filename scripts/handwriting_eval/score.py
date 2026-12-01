"""Score cached readings against ground truth: reading accuracy, silent alterations, and end-to-end checks."""
import difflib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(REPO / "src"))
import sympy
from sympy.parsing.sympy_parser import (convert_xor, implicit_multiplication_application, parse_expr,
                                        standard_transformations)
from engine.pipeline.latex import latex_to_checkable

CORPUS = Path(sys.argv[1]); CACHE = CORPUS / "cache"
ACCEPT = float(sys.argv[2]) if len(sys.argv) > 2 else 0.85
T = standard_transformations + (implicit_multiplication_application, convert_xor)
LOCAL = {"pi": sympy.pi, "π": sympy.pi, "C": sympy.Symbol("C"), "P": sympy.Symbol("P"), "A": sympy.Symbol("A"),
         "E": sympy.Symbol("E"), "S": sympy.Symbol("S"), "N": sympy.Symbol("N"), "I": sympy.Symbol("I"),
         "Q": sympy.Symbol("Q"), "O": sympy.Symbol("O"), "d": sympy.Symbol("d"), "r": sympy.Symbol("r"),
         "f": sympy.Function("f"), "g": sympy.Function("g"), "cos": sympy.cos}
REL = re.compile(r"(<=|>=|=|<|>)")


def plain(text: str) -> str:
    """Reader output or truth -> plain checkable text."""
    t = (text or "").strip()
    if "\\" in t or "{" in t:
        t = latex_to_checkable(t) or t
    return t.replace("×", "*").replace("·", "*").replace("π", "pi").replace("−", "-")


def key(text: str):
    """Meaning-preserving canonical form: same symbols, same structure, nothing evaluated. Reader output
    and ground truth go through the same converter, so a placeholder it introduces appears on both."""
    t = (text or "").replace("π", " pi ").replace("×", "*").replace("−", "-").strip()
    t = latex_to_checkable(t) or plain(t)
    parts = REL.split(t)
    out = []
    for i, p in enumerate(parts):
        if i % 2:
            out.append(p); continue
        s = p.strip()
        if not s:
            out.append(""); continue
        try:
            e = parse_expr(s, local_dict=dict(LOCAL), transformations=T, evaluate=False)
            out.append(sympy.srepr(e))
        except Exception:
            out.append("RAW:" + re.sub(r"\s+", "", s))
    return "|".join(out)


def mp_line(raw, split=False):
    lines = []
    for ln in raw.get("line_data") or []:
        if not ln.get("included", True) or not str(ln.get("text", "")).strip():
            continue
        txt, conf = ln["text"], float(ln.get("confidence", 0.5) or 0)
        if split and re.match(r"\\begin\{(array|aligned|gathered|align\*?)\}", txt):
            body = re.sub(r"^\\begin\{[a-z*]+\}(\{[lcr|]+\})?|\\end\{[a-z*]+\}$", "", txt)
            for row in re.split(r"\\\\", body):
                row = row.replace("&", "").strip()
                if row:
                    lines.append((row, conf))
        else:
            lines.append((txt, conf))
    return lines


def mp_word(raw):
    """Group word_data into rows by vertical overlap, left to right."""
    items = []
    for w in raw.get("word_data") or []:
        cnt = w.get("cnt") or []
        if not cnt or not str(w.get("text", "")).strip():
            continue
        ys = [p[1] for p in cnt]; xs = [p[0] for p in cnt]
        items.append(dict(text=w["text"], conf=float(w.get("confidence", 0.5) or 0), y0=min(ys), y1=max(ys),
                          x0=min(xs)))
    items.sort(key=lambda i: (i["y0"] + i["y1"]) / 2)
    rows = []
    for it in items:
        for row in rows:
            ov = min(row["y1"], it["y1"]) - max(row["y0"], it["y0"])
            if ov > 0.5 * min(row["y1"] - row["y0"], it["y1"] - it["y0"]):
                row["items"].append(it); row["y0"] = min(row["y0"], it["y0"]); row["y1"] = max(row["y1"], it["y1"]); break
        else:
            rows.append(dict(items=[it], y0=it["y0"], y1=it["y1"]))
    out = []
    for row in rows:
        row["items"].sort(key=lambda i: i["x0"])
        out.append((" ".join(i["text"] for i in row["items"]), min(i["conf"] for i in row["items"])))
    return out


def luna_lines(raw):
    return [((s.get("latex") or ""), float(s.get("read_confidence", 0)), s.get("alternatives") or [])
            for s in raw.get("steps", [])]


def align(truth_keys, read_keys):
    """Index pairs (truth i, read j) matched by order; unmatched reads are extra lines."""
    sm = difflib.SequenceMatcher(a=truth_keys, b=read_keys, autojunk=False)
    pairs = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                pairs[j1 + k] = i1 + k
    return pairs


def evaluate(manifest, strategy):
    st = dict(pages=0, truth_lines=0, read_lines=0, exact=0, accepted=0, silent=0, confirm=0,
              unnecessary=0, mistake_lines=0, mistake_fixed_silently=0, mistake_fixed_any=0,
              pages_all_exact=0, latency=[], page_reads={})
    for e in manifest:
        cache = {r: json.loads((CACHE / f"{e['image']}.{r}.json").read_text())
                 for r in ("mathpix_line", "mathpix_word", "luna_low")}
        lines = strategy(cache)              # [(text, accepted: bool)]
        tk = [key(t) for t in e["truth"]]
        rk = [key(t) for t, _ in lines]
        pairs = align(tk, rk)
        st["pages"] += 1; st["truth_lines"] += len(tk); st["read_lines"] += len(rk)
        wrong_line = e["expected"]["first_wrong_line"] - 1 if isinstance(e["expected"], dict) else None
        page_exact = len(rk) == len(tk)
        for j, (_txt, acc) in enumerate(lines):
            i = pairs.get(j)
            ok = i is not None and rk[j] == tk[i]
            page_exact &= ok
            st["exact"] += ok
            if acc:
                st["accepted"] += 1; st["silent"] += not ok
            else:
                st["confirm"] += 1; st["unnecessary"] += ok
            if i is not None and i == wrong_line:
                st["mistake_lines"] += 1
                # did the reader turn the student's mistake into something else (e.g. the correct step)?
                if not ok:
                    st["mistake_fixed_any"] += 1
                    st["mistake_fixed_silently"] += acc
        st["pages_all_exact"] += page_exact
        st["page_reads"][e["image"]] = lines
    return st


def thr(c): return c >= ACCEPT


STRATEGIES = {
    "A mathpix (app today: line_data)": lambda c: [(t, thr(cf) and latex_to_checkable(t) is not None)
                                                   for t, cf in mp_line(c["mathpix_line"])],
    "B mathpix rows (word_data)": lambda c: [(t, thr(cf) and latex_to_checkable(t) is not None)
                                             for t, cf in mp_word(c["mathpix_word"])],
    "C gpt-6-luna low": lambda c: [(t, thr(cf) and not alts) for t, cf, alts in luna_lines(c["luna_low"])],
}


def both(c):
    """D: Mathpix rows primary; accepted only when gpt-6-luna read the same line (same meaning) and Mathpix
    is confident. Otherwise the student confirms."""
    m = mp_word(c["mathpix_word"]); l = [t for t, _, _ in luna_lines(c["luna_low"])]
    lk = [key(t) for t in l]; mk = [key(t) for t, _ in m]
    pairs = align(lk, mk)
    out = []
    for j, (t, cf) in enumerate(m):
        i = pairs.get(j)
        agree = i is not None and lk[i] == mk[j]
        out.append((t, agree and thr(cf) and latex_to_checkable(t) is not None and len(m) == len(l)))
    return out


STRATEGIES["D mathpix rows + luna must agree"] = both


if __name__ == "__main__":
    manifest = json.loads((CORPUS / "manifest.json").read_text())
    report = {}
    for name, fn in STRATEGIES.items():
        s = evaluate(manifest, fn)
        r = lambda a, b: f"{100 * a / b:.1f}% ({a}/{b})" if b else "-"
        report[name] = s
        print(f"\n== {name}")
        print("  pages fully right      ", r(s["pages_all_exact"], s["pages"]))
        print("  lines read exactly     ", r(s["exact"], s["truth_lines"]), " lines returned", s["read_lines"])
        print("  auto-accepted lines    ", r(s["accepted"], s["read_lines"]))
        print("  SILENT ALTERATIONS     ", r(s["silent"], s["read_lines"]), "  (wrong but accepted without asking)")
        print("  asked to confirm       ", r(s["confirm"], s["read_lines"]), "  of which already right:", s["unnecessary"])
        print("  student mistakes altered", r(s["mistake_fixed_any"], s["mistake_lines"]),
              " silently:", s["mistake_fixed_silently"])
    json.dump({k: {kk: vv for kk, vv in v.items() if kk != "latency"} for k, v in report.items()},
              open(CORPUS / "report.json", "w"), indent=1, default=str)


def luna_first(c):
    """E: gpt-6-luna's reading shown first; accepted only when Mathpix (rows) read the same meaning on the
    aligned line, both readers returned the same number of lines, and Mathpix is confident."""
    l = luna_lines(c["luna_low"]); m = mp_word(c["mathpix_word"])
    lk = [key(t) for t, _, _ in l]; mk = [key(t) for t, _ in m]
    pairs = align(mk, lk)          # luna index -> mathpix index
    out = []
    for j, (t, _cf, alts) in enumerate(l):
        i = pairs.get(j)
        agree = i is not None and mk[i] == lk[j]
        out.append((t, agree and not alts and thr(m[i][1]) and len(m) == len(l)))
    return out


STRATEGIES["E luna shown first, Mathpix must agree"] = luna_first
if __name__ == "__main__":
    manifest = json.loads((CORPUS / "manifest.json").read_text())
    s = evaluate(manifest, luna_first)
    r = lambda a, b: f"{100 * a / b:.1f}% ({a}/{b})" if b else "-"
    print("\n== E luna shown first, Mathpix must agree")
    print("  pages fully right      ", r(s["pages_all_exact"], s["pages"]))
    print("  lines read exactly     ", r(s["exact"], s["truth_lines"]), " lines returned", s["read_lines"])
    print("  auto-accepted lines    ", r(s["accepted"], s["read_lines"]))
    print("  SILENT ALTERATIONS     ", r(s["silent"], s["read_lines"]))
    print("  asked to confirm       ", r(s["confirm"], s["read_lines"]), "  of which already right:", s["unnecessary"])
    print("  student mistakes altered", r(s["mistake_fixed_any"], s["mistake_lines"]), " silently:", s["mistake_fixed_silently"])
