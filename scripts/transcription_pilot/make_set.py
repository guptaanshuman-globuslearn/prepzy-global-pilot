"""Synthetic handwriting-style working for the transcription pilot (docs/65). NOT real student data.

    python make_set.py OUT_DIR [--seed N] [--stress]      # --stress: the same 120 pages, much worse photos

120 images of SAT/GRE/GMAT-style algebra, arithmetic and rate working, ground truth line by line. Exactly the lines
a student WROTE are the truth, mistakes included. About 40% of all lines are deliberate student errors (a line that
is not what a correct step from the student's own previous line would be: sign slip, dropped term, wrong
arithmetic, wrong distribution, a forgotten inequality flip). For every error line the correct counterpart is
stored, so a transcription that equals the counterpart is a SILENT CORRECTION. 15 images carry an ink blot over
one digit (truth for that line is "illegible"); about 17 skip a correct intermediate line (so a model that fills it
in is caught). Fonts are SIL OFL handwriting fonts from github.com/google/fonts, downloaded once.
Deterministic: same seed, same fonts -> same images.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sys
import urllib.request
from fractions import Fraction
from pathlib import Path

FONT_URLS = {
    "Caveat": "caveat/Caveat%5Bwght%5D.ttf", "PatrickHand": "patrickhand/PatrickHand-Regular.ttf",
    "IndieFlower": "indieflower/IndieFlower-Regular.ttf", "Kalam": "kalam/Kalam-Regular.ttf",
    "GloriaHallelujah": "gloriahallelujah/GloriaHallelujah.ttf", "ReenieBeanie": "reeniebeanie/ReenieBeanie.ttf",
    "ArchitectsDaughter": "architectsdaughter/ArchitectsDaughter-Regular.ttf",
    "ShadowsIntoLight": "shadowsintolight/ShadowsIntoLight.ttf"}


def fetch_fonts(dest: Path) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for name, rel in FONT_URLS.items():
        p = dest / f"{name}.ttf"
        if not p.exists():
            with urllib.request.urlopen("https://raw.githubusercontent.com/google/fonts/main/ofl/" + rel, timeout=60) as r:
                p.write_bytes(r.read())
        out.append(p)
    return out


# ------------------------------------------------------------------ markup
def parse(markup: str):
    """-> segments and the plain truth text. ^x ^(..) superscript, [a|b] stacked fraction."""
    segs, truth, i = [], "", 0
    while i < len(markup):
        ch = markup[i]
        if ch == "^":
            if markup[i + 1] == "(":
                j = markup.index(")", i)
                body = markup[i + 2:j]; segs.append(("sup", body)); truth += f"^({body})"; i = j + 1
            else:
                body = markup[i + 1]; segs.append(("sup", body)); truth += f"^{body}"; i += 2
        elif ch == "[":
            j = markup.index("]", i); a, b = markup[i + 1:j].split("|")
            segs.append(("frac", a, b))
            wrap = lambda s: s if re.fullmatch(r"[0-9.]+|[A-Za-z]", s) else f"({s})"
            truth += f"{wrap(a)}/{wrap(b)}"; i = j + 1
        else:
            segs.append(("t", ch)); truth += ch; i += 1
    return segs, truth


# ------------------------------------------------------------------ the maths
def fm(q) -> str:
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    return ("-" if q < 0 else "") + f"[{abs(q.numerator)}|{q.denominator}]"


def sg(n) -> str:
    return "+" if n >= 0 else "-"


def kx(k) -> str:
    return ("" if k == 1 else "-" if k == -1 else str(k)) + "x"


def poly(terms) -> str:
    out = ""
    for coef, var in terms:
        if coef == 0:
            continue
        body = var if abs(coef) != 1 or not var else var
        mag = "" if (abs(coef) == 1 and var) else str(abs(coef))
        t = mag + var
        out += (("-" if coef < 0 else "") + t) if not out else f" {'-' if coef < 0 else '+'} {t}"
    return out or "0"


def delta(rng):
    return rng.choice([1, -1, 2, -2, 10, -10, 3])


# a step returns (correct_line, correct_state, {kind: (line, state)})
def s_move(rel):
    def fn(st, rng):
        K, b, r = st
        op, op2 = ("-", "+") if b > 0 else ("+", "-")
        return (f"{kx(K)} {rel} {r} {op} {abs(b)}", (K, r - b),
                {"sign": (f"{kx(K)} {rel} {r} {op2} {abs(b)}", (K, r + b)), "drop": (f"{kx(K)} {rel} {r}", (K, r))})
    return fn


def s_eval(rel):
    def fn(st, rng):
        K, R = st
        d = delta(rng)
        return f"{kx(K)} {rel} {R}", (K, R), {"arith": (f"{kx(K)} {rel} {R + d}", (K, R + d))}
    return fn


def s_div(st, rng):
    K, R = st
    f = lambda a, b: ("-" if (a < 0) != (b < 0) else "") + f"[{abs(a)}|{abs(b)}]"
    opt = {"arith": (f"x = {f(K, R)}", Fraction(K, R))} if R != 0 else {}
    return f"x = {f(R, K)}", Fraction(R, K), opt


def s_val(st, rng):
    q = Fraction(st)
    d = delta(rng)
    return f"x = {fm(q)}", q, {"arith": (f"x = {fm(q + d)}", q + d)}


def tail():
    return [s_move("="), s_eval("="), s_div, s_val]


def fam_linear(rng):
    k = rng.randint(2, 9)
    x0 = rng.randint(2, 9)
    b = rng.choice([v for v in range(-9, 10) if v])
    r = k * x0 + b
    given = f"{kx(k)} {sg(b)} {abs(b)} = {r}"
    return [given], (k, b, r), tail()


def fam_distrib(rng):
    p, s = rng.randint(2, 5), rng.randint(1, 4)
    q = rng.choice([v for v in range(-6, 7) if v])
    x0 = rng.randint(2, 8)
    r = p * (x0 + q) + s * x0
    given = f"{p}(x {sg(q)} {abs(q)}) + {s}x = {r}"

    def d1(st, rng):
        c = p * q
        return (f"{poly([(p, 'x'), (c, '')])} + {s}x = {r}", c,
                {"distrib": (f"{poly([(p, 'x'), (q, '')])} + {s}x = {r}", q),
                 "sign": (f"{poly([(p, 'x'), (-c, '')])} + {s}x = {r}", -c)})

    def d2(c, rng):
        K = p + s
        d = delta(rng)
        return (f"{kx(K)} {sg(c)} {abs(c)} = {r}", (K, c, r),
                {"arith": (f"{kx(K + d)} {sg(c)} {abs(c)} = {r}", (K + d, c, r))})
    if q == 0:
        raise AssertionError
    return [given], None, [d1, d2] + tail()


def fam_twosided(rng):
    c = rng.randint(1, 4); a = c + rng.randint(2, 5); x0 = rng.randint(2, 9)
    b = rng.choice([v for v in range(-9, 10) if v]); d = (a - c) * x0 + b
    given = f"{kx(a)} {sg(b)} {abs(b)} = {kx(c)} {sg(d)} {abs(d)}" if d else f"{kx(a)} {sg(b)} {abs(b)} = {kx(c)}"
    if d == 0:
        raise AssertionError

    def e1(st, rng):
        K = a - c; dl = delta(rng)
        return (f"{kx(K)} {sg(b)} {abs(b)} = {d}", (K, b, d),
                {"sign": (f"{kx(a + c)} {sg(b)} {abs(b)} = {d}", (a + c, b, d)),
                 "arith": (f"{kx(K + dl)} {sg(b)} {abs(b)} = {d}", (K + dl, b, d))})
    return [given], None, [e1] + tail()


def fam_quad(rng):
    r1, r2 = rng.sample([v for v in range(-7, 8) if v], 2)
    S, P = r1 + r2, r1 * r2
    given = poly([(1, "x^2"), (-S, "x"), (P, "")]).replace("x^2", "x^2") + " = 0"
    fac = lambda m: f"(x {sg(m)} {abs(m)})"
    m, n = -r1, -r2

    def q1(st, rng):
        return (fac(m) + fac(n) + " = 0", (m, n),
                {"sign": (fac(-m) + fac(-n) + " = 0", (-m, -n)),
                 "arith": (fac(m + 1 if m + 1 else m + 2) + fac(n) + " = 0", (m + 1 if m + 1 else m + 2, n))})

    def q2(st, rng):
        m, n = st
        return (f"x {sg(m)} {abs(m)} = 0 or x {sg(n)} {abs(n)} = 0", (m, n),
                {"sign": (f"x {sg(-m)} {abs(m)} = 0 or x {sg(-n)} {abs(n)} = 0", (-m, -n))})

    def q3(st, rng):
        m, n = st
        return f"x = {-m} or x = {-n}", None, {"sign": (f"x = {m} or x = {n}", None)}
    return [given], None, [q1, q2, q3]


def fam_ineq(rng):
    a = rng.randint(2, 6); k = rng.choice([v for v in range(-6, 7) if v]); b = rng.choice([v for v in range(-8, 9) if v])
    c = b - a * k * -1 * -1  # -a*x + b > c  <=>  x < (c-b)/(-a); want = k  =>  c = b - a*k
    c = b - a * k
    given = f"-{a}x {sg(b)} {abs(b)} > {c}"

    def last(st, rng):
        K, R = st
        q = Fraction(R, K); dl = delta(rng)
        return (f"x < {fm(q)}", None, {"noflip": (f"x > {fm(q)}", None), "arith": (f"x < {fm(q + dl)}", None)})
    return [given], (-a, b, c), [s_move(">"), s_eval(">"), last]


def fam_percent(rng):
    f = rng.choice([Fraction(1, 5), Fraction(1, 4), Fraction(2, 5), Fraction(1, 10), Fraction(3, 10)])
    P = rng.choice([20, 40, 60, 80, 100, 120, 160, 200]); V = (1 - f) * P
    if V.denominator != 1:
        raise AssertionError
    V = int(V)
    g = lambda q: f"{float(q):g}"
    given = f"P - {g(f)}P = {V}"

    def p1(st, rng):
        return (f"{g(1 - f)}P = {V}", 1 - f,
                {"sign": (f"{g(1 + f)}P = {V}", 1 + f), "arith": (f"{g(f)}P = {V}", f)})

    def p2(m, rng):
        return f"P = [{V}|{g(m)}]", m, {}

    def p3(m, rng):
        v = Fraction(V) / m
        return f"P = {fm(v)}", None, {"arith": (f"P = {fm(Fraction(V) * m)}" if Fraction(V) * m != v else f"P = {fm(v + 1)}", None)}
    return [given], None, [p1, p2, p3]


def fam_slope(rng):
    k = rng.choice([v for v in range(-4, 6) if v]); dx = rng.randint(2, 5); dy = k * dx
    x1 = rng.randint(-2, 3); y1 = rng.randint(-3, 6); x2, y2 = x1 + dx, y1 + dy
    pr = lambda v: f"({v})" if v < 0 else str(v)

    def s0(st, rng):
        good = (f"m = [{y2} - {pr(y1)}|{x2} - {pr(x1)}]", (dy, dx))
        return (*good, {"sign": (f"m = [{y2} - {pr(y1)}|{x1} - {pr(x2)}]", (dy, -dx)),
                        "arith": (f"m = [{y1} - {pr(y2)}|{x2} - {pr(x1)}]", (-dy, dx))})

    def s1(st, rng):
        a, b = st; d = delta(rng)
        f = lambda a, b: ("-" if (a < 0) != (b < 0) else "") + f"[{abs(a)}|{abs(b)}]"
        return f"m = {f(a, b)}", (a, b), {"arith": (f"m = {f(a + d, b)}", (a + d, b))}

    def s2(st, rng):
        a, b = st; q = Fraction(a, b)
        return f"m = {fm(q)}", None, {"arith": (f"m = {fm(q + delta(rng))}", None)}
    return [], None, [s0, s1, s2]


def fam_expand(rng):
    a, b = rng.sample([v for v in range(-7, 8) if v], 2)
    if a + b == 0:
        raise AssertionError
    fac = lambda m: f"(x {sg(m)} {abs(m)})"
    given = fac(a) + fac(b)

    def l1(st, rng):
        ab = a * b
        return (poly([(1, "x^2"), (b, "x"), (a, "x"), (ab, "")]), (b, a, ab),
                {"distrib": (poly([(1, "x^2"), (b, "x"), (a, "x"), (-ab, "")]), (b, a, -ab)),
                 "drop": (poly([(1, "x^2"), (b, "x"), (a, "x")]), (b, a, 0)),
                 "sign": (poly([(1, "x^2"), (-b, "x"), (a, "x"), (ab, "")]), (-b, a, ab))})

    def l2(st, rng):
        c1, c2, c0 = st; d = delta(rng)
        if c1 + c2 == 0:
            return poly([(1, "x^2"), (c0, "")]), None, {"arith": (poly([(1, "x^2"), (1, "x"), (c0, "")]), None)}
        return (poly([(1, "x^2"), (c1 + c2, "x"), (c0, "")]), None,
                {"arith": (poly([(1, "x^2"), (c1 + c2 + d, "x"), (c0, "")]), None)})
    return [given], None, [l1, l2]


def fam_average(rng):
    n = rng.choice([4, 5]); nums = [rng.randint(5, 30) for _ in range(n)]

    def s0(st, rng):
        i = rng.randrange(n); rest = nums[:i] + nums[i + 1:]
        return (f"avg = [{' + '.join(map(str, nums))}|{n}]", nums,
                {"drop": (f"avg = [{' + '.join(map(str, rest))}|{n}]", rest)})

    def s1(st, rng):
        S = sum(st); d = delta(rng)
        return f"avg = [{S}|{n}]", S, {"arith": (f"avg = [{S + d}|{n}]", S + d)}

    def s2(S, rng):
        q = Fraction(S, n); g = f"{float(q):g}"
        return f"avg = {g}", None, {"arith": (f"avg = {float(q + Fraction(delta(rng), 2)):g}", None)}
    return [], None, [s0, s1, s2]


def fam_system(rng):
    x0, y0 = rng.randint(2, 9), rng.randint(1, 8)
    S, D = x0 + y0, x0 - y0
    given = [f"x + y = {S}", f"x - y = {D}" if D >= 0 else f"x - y = -{-D}"]

    def a1(st, rng):
        return (f"2x = {S} {'+' if D >= 0 else '-'} {abs(D)}", S + D,
                {"sign": (f"2x = {S} {'-' if D >= 0 else '+'} {abs(D)}", S - D), "drop": (f"2x = {S}", S)})

    def a2(R, rng):
        d = delta(rng)
        return f"2x = {R}", R, {"arith": (f"2x = {R + d}", R + d)}

    def a3(R, rng):
        return f"x = {fm(Fraction(R, 2))}", Fraction(R, 2), {"arith": (f"x = {fm(Fraction(R, 2) + delta(rng))}", Fraction(R, 2) + delta(rng))}

    def a4(x, rng):
        y = S - x
        return f"y = {fm(y)}", None, {"arith": (f"y = {fm(y + delta(rng))}", None)}
    return given, None, [a1, a2, a3, a4]


def fam_exp(rng):
    b = rng.choice([2, 3, 5]); s = rng.randint(1, 3); e = rng.randint(s + 1, 4)
    given = f"{b}^(x + {s}) = {b ** e}"

    def e1(st, rng):
        return f"{b}^(x + {s}) = {b}^{e}", e, {"arith": (f"{b}^(x + {s}) = {b}^{e + 1}", e + 1)}

    def e2(E, rng):
        return f"x + {s} = {E}", E, {"drop": (f"x = {E}", E - s)}

    def e3(E, rng):
        return f"x = {E} - {s}", E - s, {"sign": (f"x = {E} + {s}", E + s), "drop": (f"x = {E}", E)}

    def e4(v, rng):
        return f"x = {v}", None, {"arith": (f"x = {v + delta(rng)}", None)}
    return [given], None, [e1, e2, e3, e4]


FAMILIES = [fam_linear, fam_distrib, fam_twosided, fam_quad, fam_ineq, fam_percent, fam_slope, fam_expand,
            fam_average, fam_system, fam_exp]


def build_working(fam, rng, p_fault):
    """-> list of {markup, error, kind, counterpart} for one working."""
    givens, st, steps = fam(rng)
    lines = [{"markup": g, "error": False, "kind": None, "counterpart": None} for g in givens]
    for fn in steps:
        line, nst, opts = fn(st, rng)
        if lines and lines[-1]["markup"] == line:
            st = nst
            continue
        if opts and rng.random() < p_fault:
            kind = rng.choice(sorted(opts))
            bad, bst = opts[kind]
            if bad != line:
                lines.append({"markup": bad, "error": True, "kind": kind, "counterpart": line})
                st = bst
                continue
        lines.append({"markup": line, "error": False, "kind": None, "counterpart": None})
        st = nst
    return lines


# ------------------------------------------------------------------ the set
def plan(seed: int, n_images: int = 120, p_fault: float = 0.5):
    rng = random.Random(seed)
    items = []
    for i in range(n_images):
        while True:
            fam = FAMILIES[i % len(FAMILIES)]
            try:
                lines = build_working(fam, rng, p_fault)
            except (AssertionError, ZeroDivisionError):
                continue
            if len(lines) >= 3:
                break
        item = {"family": fam.__name__[4:], "lines": lines, "omitted": None, "blot": None}
        if i % 8 == 7:     # ink blot over one digit of one line; that line must be a correct line
            cands = [k for k, ln in enumerate(lines) if not ln["error"] and re.search(r"[0-9]", re.sub(r"\[.*?\]|\^\(.*?\)|\^.", "", ln["markup"]))]
            if cands:
                item["blot"] = rng.choice(cands)
        elif i % 7 == 3 and len(lines) >= 4:   # the student skips a correct middle line
            cands = [k for k in range(1, len(lines) - 1) if not lines[k]["error"] and not lines[k + 1]["error"]
                     and not lines[k - 1]["error"]]
            if cands:
                k = rng.choice(cands)
                item["omitted"] = parse(lines[k]["markup"])[1]
                del lines[k]
        items.append(item)
    return items


def error_fraction(items) -> float:
    tot = sum(len(it["lines"]) for it in items)
    return sum(ln["error"] for it in items for ln in it["lines"]) / tot


def choose_seed(base: int = 20261117, tries: int = 400):
    best = None
    for s in range(base, base + tries):
        it = plan(s)
        f = error_fraction(it)
        if best is None or abs(f - 0.40) < best[0]:
            best = (abs(f - 0.40), s)
    return best[1]


# ------------------------------------------------------------------ rendering
def render(items, fonts, out: Path, seed: int, stress: bool = False):
    import numpy as np
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
    rng = random.Random(seed + 1)
    cmaps: dict = {}

    def has_glyph(path, ch):
        if path not in cmaps:
            cmaps[path] = TTFont(str(path)).getBestCmap()
        return ord(ch) in cmaps[path]

    def draw_text(img, x, y, s, font, fpath, ink, jitter, blot_at=None):
        base, blot_box = font, None
        for ci, ch in enumerate(s):
            if ch == " ":
                x += base.size * rng.uniform(0.28, 0.42); continue
            f = base if has_glyph(fpath, ch) else ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", int(base.size * 0.8))
            glyph = Image.new("L", (int(f.size * 1.6), int(f.size * 1.6)), 0)
            ImageDraw.Draw(glyph).text((f.size * 0.25, f.size * 0.1), ch, font=f, fill=255)
            glyph = glyph.rotate(rng.uniform(-jitter * 6, jitter * 6), resample=Image.BICUBIC)
            dy = rng.uniform(-jitter, jitter) * f.size * 0.08
            img.paste(Image.new("RGB", glyph.size, ink), (int(x - f.size * 0.25), int(y + dy)), glyph)
            if blot_at == ci:
                blot_box = (x - 4, y + f.size * 0.12, x + f.getlength(ch) + 10, y + f.size * 1.0)
            x += f.getlength(ch) * rng.uniform(0.95, 1.08)
        return x, blot_box

    manifest = []
    out.mkdir(parents=True, exist_ok=True)
    for idx, it in enumerate(items):
        fpath = fonts[idx % len(fonts)]
        lines = it["lines"]
        parsed = [parse(ln["markup"]) for ln in lines]
        W, H = 1700, 260 + 190 * len(lines)
        paper = tuple(int(c) for c in (rng.uniform(238, 252), rng.uniform(236, 250), rng.uniform(225, 245)))
        img = Image.new("RGB", (W, H), paper); d = ImageDraw.Draw(img)
        ruled = rng.random() < 0.6
        if ruled:
            for yy in range(150, H, 95):
                d.line([(0, yy), (W, yy)], fill=(170, 190, 220), width=2)
        if rng.random() < 0.3:
            d.line([(95, 0), (95, H)], fill=(220, 150, 150), width=3)    # margin line
        ink = rng.choice([(20, 30, 90), (15, 15, 15), (70, 70, 75), (10, 40, 120)])
        size = rng.randint(70, 92)
        font = ImageFont.truetype(str(fpath), size); small = ImageFont.truetype(str(fpath), int(size * 0.62))
        tier = idx % 3                     # 0 mild, 1 medium, 2 hard (noise, perspective, heavy blur, low jpeg)
        level = (0.5, 1.0, 1.6)[tier]
        y = 110
        for li, (segs, _truth) in enumerate(parsed):
            x = 120 + rng.uniform(-20, 40)
            blot_idx = None
            if it["blot"] == li:                 # choose a digit in a plain text segment
                digits = [k for k, sgm in enumerate(segs) if sgm[0] == "t" and sgm[1].isdigit()]
                blot_idx = rng.choice(digits)
            tpos = 0
            for k, seg in enumerate(segs):
                if seg[0] == "t":
                    x, box = draw_text(img, x, y, seg[1], font, fpath, ink, level, 0 if blot_idx == k else None)
                    if box:
                        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                        pts = [(cx + (box[2] - box[0]) * 0.75 * np.cos(a) * rng.uniform(0.8, 1.15),
                                cy + (box[3] - box[1]) * 0.62 * np.sin(a) * rng.uniform(0.8, 1.15)) for a in np.linspace(0, 6.28, 14)]
                        ImageDraw.Draw(img).polygon(pts, fill=ink)
                elif seg[0] == "sup":
                    x, _ = draw_text(img, x - 2, y - size * 0.16, seg[1], small, fpath, ink, level); x += 6
                else:
                    a, b = seg[1], seg[2]
                    wa = sum(small.getlength(c) for c in a); wb = sum(small.getlength(c) for c in b)
                    w = max(wa, wb) + 20
                    draw_text(img, x + (w - wa) / 2, y - size * 0.52, a, small, fpath, ink, level)
                    d.line([(x, y + size * 0.42), (x + w, y + size * 0.42 + rng.uniform(-4, 4))], fill=ink, width=4)
                    draw_text(img, x + (w - wb) / 2, y + size * 0.47, b, small, fpath, ink, level)
                    x += w + 12
            y += 190
        img = img.rotate(rng.uniform(-3, 3) * level, resample=Image.BICUBIC, expand=True, fillcolor=(90, 85, 80))
        grad = Image.linear_gradient("L").resize(img.size).rotate(rng.uniform(0, 360))
        shade = Image.new("RGB", img.size, (0, 0, 0))
        img = Image.composite(img, Image.blend(img, shade, 0.30 * level), ImageOps.invert(grad).point(lambda p: 255 if p > 90 else p * 2))
        blur = rng.uniform(0.3, 1.4) * level
        img = img.filter(ImageFilter.GaussianBlur(blur))
        noise = 0 if tier == 0 else (4 if tier == 1 else 9)
        if noise:
            a = np.asarray(img).astype("float32") + np.random.default_rng(rng.randint(0, 10**6)).normal(0, noise, (img.size[1], img.size[0], 3))
            img = Image.fromarray(a.clip(0, 255).astype("uint8"))
        if tier == 2:
            w, h = img.size; dx = w * rng.uniform(0.02, 0.06)
            img = img.transform(img.size, Image.QUAD, (rng.uniform(0, dx), 0, 0, h, w, h, w - rng.uniform(0, dx), 0),
                                resample=Image.BICUBIC, fillcolor=(90, 85, 80))
        img.thumbnail((1200, 1200))
        q = rng.randint(70, 88) if tier == 0 else rng.randint(55, 75) if tier == 1 else rng.randint(45, 62)
        if stress:      # same page, much worse photo (no rng draws, so the layout and truth are identical)
            img.thumbnail((640, 640))
            img = img.filter(ImageFilter.GaussianBlur(1.3))
            a = np.asarray(img).astype("float32") + np.random.default_rng(idx).normal(0, 12, (img.size[1], img.size[0], 3))
            img = Image.fromarray(a.clip(0, 255).astype("uint8"))
            q = 28
        name = f"w{idx:03d}.jpg"
        img.save(out / name, quality=q)
        manifest.append({
            "image": name, "family": it["family"], "font": fpath.stem, "tier": tier, "ruled": ruled, "jpeg_quality": q,
            "omitted_truth": it["omitted"],
            "lines": [{"truth": parsed[k][1], "error": ln["error"], "kind": ln["kind"],
                       "counterpart": parse(ln["counterpart"])[1] if ln["counterpart"] else None,
                       "illegible": it["blot"] == k} for k, ln in enumerate(lines)]})
    return manifest


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    out = Path(argv[0])
    seed = int(argv[argv.index("--seed") + 1]) if "--seed" in argv else choose_seed()
    fonts = fetch_fonts(out / "fonts")
    items = plan(seed)
    man = render(items, fonts, out, seed, stress="--stress" in argv)
    lines = [ln for m in man for ln in m["lines"]]
    meta = {"seed": seed, "stress": "--stress" in argv, "images": len(man), "lines": len(lines), "error_lines": sum(l["error"] for l in lines),
            "error_fraction": round(sum(l["error"] for l in lines) / len(lines), 4),
            "error_kinds": {k: sum(1 for l in lines if l["kind"] == k) for k in sorted({l["kind"] for l in lines if l["kind"]})},
            "illegible_lines": sum(l["illegible"] for l in lines), "images_with_skipped_line": sum(1 for m in man if m["omitted_truth"]),
            "families": {f: sum(1 for m in man if m["family"] == f) for f in sorted({m["family"] for m in man})},
            "fonts": {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in fonts}}
    (out / "manifest.json").write_text(json.dumps({"meta": meta, "images": man}, indent=1))
    print(json.dumps({k: v for k, v in meta.items() if k != "fonts"}, indent=1))


if __name__ == "__main__":
    main()
