"""Synthetic handwriting-style pages of SAT working, with ground truth. NOT real handwriting.

Markup per line: ^x or ^(...) superscript, [a|b] stacked fraction. Ground truth is the plain form
(x^2, (a)/(b)) exactly as written, mistakes included.
"""
import json
import os
import random
import re
import sys
HARD = os.environ.get('HARD') == '1'
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
FONTS = sorted(Path(os.environ.get("HW_FONTS", Path(__file__).with_name("fonts"))).glob("*.ttf"))
C = "correct"
def I(n): return ("incorrect", n)

# (question id, lines in markup, expected)
CASES = [
 ("sat-alg-001", ["3x + 5 = 20", "3x = 15", "x = 5"], C),
 ("sat-alg-001", ["3x + 5 = 20", "3x = 20 - 5", "x = [15|3]", "x = 5"], C),
 ("sat-alg-001", ["3x + 5 = 20", "3x = 25", "x = [25|3]"], I(2)),
 ("sat-alg-001", ["3x + 5 = 20", "3x = 15", "x = 12"], I(3)),
 ("sat-alg-001", ["3x + 5 = 20", "x + 5 = [20|3]", "x = [5|3]"], I(2)),
 ("sat-alg-002", ["x + y = 10", "x - y = 4", "2x = 14", "x = 7"], C),
 ("sat-alg-002", ["x + y = 10", "x - y = 4", "2x = 6", "x = 3"], I(3)),
 ("sat-alg-002", ["y = 10 - x", "x - (10 - x) = 4", "2x - 10 = 4", "2x = 14", "x = 7"], C),
 ("sat-alg-003", ["f(3) = 4(3) - 7", "f(3) = 12 - 7", "f(3) = 5"], C),
 ("sat-alg-003", ["f(3) = 4(3) - 7", "f(3) = 12 + 7", "f(3) = 19"], I(2)),
 ("sat-alg-004", ["2x - 3 < 11", "2x < 14", "x < 7", "x = 6"], C),
 ("sat-alg-004", ["2x - 3 < 11", "2x < 8", "x < 4", "x = 3"], I(2)),
 ("sat-adv-001", ["x^2 - 5x - 14 = 0", "(x - 7)(x + 2) = 0", "x = 7"], C),
 ("sat-adv-001", ["x^2 - 5x - 14 = 0", "(x + 7)(x - 2) = 0", "x = 2"], I(2)),
 ("sat-adv-002", ["2^(x+1) = 32", "2^(x+1) = 2^5", "x + 1 = 5", "x = 4"], C),
 ("sat-adv-002", ["2^(x+1) = 32", "x + 1 = 16", "x = 15"], I(2)),
 ("sat-adv-003", ["g(-2) = (-2)^2 - 3(-2)", "g(-2) = 4 + 6", "g(-2) = 10"], C),
 ("sat-adv-003", ["g(-2) = (-2)^2 - 3(-2)", "g(-2) = -4 + 6", "g(-2) = 2"], I(2)),
 ("sat-adv-004", ["x^2 - 9 = (x + 3)(x - 3)"], C),
 ("sat-adv-004", ["x^2 - 9 = (x - 3)^2"], I(1)),
 ("sat-psd-001", ["0.8P = 40", "P = [40|0.8]", "P = 50"], C),
 ("sat-psd-001", ["0.8P = 40", "P = 40(0.8)", "P = 32"], I(2)),
 ("sat-psd-001", ["P - 0.2P = 40", "0.8P = 40", "P = 50"], C),
 ("sat-psd-002", ["150 / 2.5 = 60", "60 × 4 = 240"], C),
 ("sat-psd-002", ["150 / 2.5 = 60", "60 × 4 = 250"], I(2)),
 ("sat-psd-003", ["5 × 12 = 60", "10 + 14 + 8 + 15 = 47", "60 - 47 = 13"], C),
 ("sat-psd-003", ["10 + 14 + 8 + 15 = 47", "47 / 4 = 11.75"], I(2)),
 ("sat-psd-004", ["P = [5|4 + 5 + 3]", "P = [5|12]"], C),
 ("sat-psd-004", ["P = [5|4 + 3]", "P = [5|7]"], I(1)),
 ("sat-geo-001", ["d^2 = 12^2 + 5^2", "d^2 = 144 + 25", "d^2 = 169", "d = 13"], C),
 ("sat-geo-001", ["d^2 = 12^2 + 5^2", "d^2 = 144 + 25", "d^2 = 179"], I(3)),
 ("sat-geo-001", ["d = 12 + 5", "d = 17"], I(1)),
 ("sat-geo-002", ["cos A = [4|5]"], C),
 ("sat-geo-003", ["πr^2 = 49π", "r = 7", "C = 2πr", "C = 14π"], C),
 ("sat-geo-003", ["πr^2 = 49π", "r = 7", "C = πr^2 = 49π"], I(3)),
 ("sat-geo-004", ["x + 3x = 180", "4x = 180", "x = 45", "3x = 135"], C),
 ("sat-geo-004", ["x + 3x = 90", "4x = 90", "x = 22.5", "3x = 67.5"], I(1)),
 ("sat-geo-004", ["x + 3x = 180", "3x = 180", "x = 60"], I(2)),
]


def parse(markup):
    """-> list of segments ('t', s) | ('sup', s) | ('frac', a, b) and the ground-truth text."""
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


from fontTools.ttLib import TTFont
_CMAPS = {}
def has_glyph(font, ch):
    p = font.path
    if p not in _CMAPS:
        _CMAPS[p] = TTFont(p).getBestCmap()
    return ord(ch) in _CMAPS[p]


def draw_text(img, d, x, y, s, font, ink, rng, jitter):
    base = font
    for ch in s:
        font = base if has_glyph(base, ch) else ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", int(base.size * 0.8))
        if ch == " ":
            x += font.size * rng.uniform(0.28, 0.42); continue
        glyph = Image.new("L", (int(font.size * 1.6), int(font.size * 1.6)), 0)
        ImageDraw.Draw(glyph).text((font.size * 0.25, font.size * 0.1), ch, font=font, fill=255)
        glyph = glyph.rotate(rng.uniform(-jitter * 6, jitter * 6), resample=Image.BICUBIC)
        dy = rng.uniform(-jitter, jitter) * font.size * 0.08
        img.paste(Image.new("RGB", glyph.size, ink), (int(x - font.size * 0.25), int(y + dy)), glyph)
        x += font.getlength(ch) * rng.uniform(0.95, 1.08)
    return x


def render(lines, font_path, rng, level):
    W, H = 1700, 260 + 190 * len(lines)
    paper = tuple(int(c) for c in (rng.uniform(238, 252), rng.uniform(236, 250), rng.uniform(225, 245)))
    img = Image.new("RGB", (W, H), paper); d = ImageDraw.Draw(img)
    if rng.random() < 0.6:                                   # ruled notebook paper
        for yy in range(150, H, 95):
            d.line([(0, yy), (W, yy)], fill=(170, 190, 220), width=2)
    ink = rng.choice([(20, 30, 90), (15, 15, 15), (70, 70, 75), (10, 40, 120)])
    size = rng.randint(70, 92)
    font = ImageFont.truetype(str(font_path), size)
    small = ImageFont.truetype(str(font_path), int(size * 0.62))
    y = 110
    for segs in lines:
        x = 120 + rng.uniform(-20, 40)
        for seg in segs:
            if seg[0] == "t":
                x = draw_text(img, d, x, y, seg[1], font, ink, rng, level)
            elif seg[0] == "sup":
                x = draw_text(img, d, x - 2, y - size * 0.16, seg[1], small, ink, rng, level) + 6
            else:
                a, b = seg[1], seg[2]
                wa, wb = small.getlength(a), small.getlength(b)
                w = max(wa, wb) + 20
                draw_text(img, d, x + (w - wa) / 2, y - size * 0.52, a, small, ink, rng, level)
                d.line([(x, y + size * 0.42), (x + w, y + size * 0.42 + rng.uniform(-4, 4))], fill=ink, width=4)
                draw_text(img, d, x + (w - wb) / 2, y + size * 0.47, b, small, ink, rng, level)
                x += w + 12
        y += 190
    # phone-photo effects
    img = img.rotate(rng.uniform(-3, 3) * level, resample=Image.BICUBIC, expand=True, fillcolor=(90, 85, 80))
    if level > 0:
        grad = Image.linear_gradient("L").resize(img.size).rotate(rng.uniform(0, 360))
        shade = Image.new("RGB", img.size, (0, 0, 0))
        img = Image.composite(img, Image.blend(img, shade, 0.35 * level), ImageOps.invert(grad).point(lambda p: 255 if p > 90 else p * 2))
        img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 1.4) * level))
    if HARD:
        import numpy as np
        a = np.asarray(img).astype('float32')
        a += np.random.default_rng(rng.randint(0, 10**6)).normal(0, 9, a.shape)
        img = Image.fromarray(a.clip(0, 255).astype('uint8'))
        w, h = img.size                                   # mild perspective (phone held at an angle)
        dx = w * rng.uniform(0.02, 0.06)
        img = img.transform(img.size, Image.QUAD, (rng.uniform(0, dx), 0, 0, h, w, h, w - rng.uniform(0, dx), 0),
                            resample=Image.BICUBIC, fillcolor=(90, 85, 80))
    img.thumbnail((1100, 1100) if HARD else (1600, 1600))
    return img


def main():
    rng = random.Random(20261115 if HARD else 20261114)
    manifest = []
    n = 0
    for rep in range(2):
        for cid, (qid, lines, exp) in enumerate(CASES):
            font = FONTS[(cid + rep * 3) % len(FONTS)]
            level = (1.5 if rep == 0 else 2.0) if HARD else (0.5 if rep == 0 else 1.0)
            parsed = [parse(l) for l in lines]
            img = render([p[0] for p in parsed], font, rng, level)
            name = f"p{n:03d}.jpg"; n += 1
            img.save(OUT / name, quality=rng.randint(45, 65) if HARD else rng.randint(70, 88))
            manifest.append({"image": name, "question_id": qid, "truth": [p[1] for p in parsed],
                             "expected": exp if exp == C else {"verdict": "incorrect", "first_wrong_line": exp[1]},
                             "font": font.stem, "level": level})
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(len(manifest), "pages")


main()
