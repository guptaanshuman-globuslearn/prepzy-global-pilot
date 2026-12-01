"""Geometry diagrams and coordinate graphs, drawn from a spec (the same idea as charts.py).

    {"kind": "geometry", "shape": "right_triangle" | "triangle" | "circle" | "rectangle" | "parallel_lines", ...}
    {"kind": "graph", "xrange": [-6, 6], "yrange": [-6, 6], "curves": [...], "points": [...]}

A picture of a figure cannot be checked; a spec can. Every figure in a cartridge is stored as data and drawn here as
SVG, so the answer key is computed from the same numbers the student sees, the image is reproducible byte for byte
(charts.check_figure re-renders and compares), and the SVG ships as a `data:image/svg+xml` image: an <img> never
runs script, and every label is escaped. Every figure also carries a text description and a table of what it labels.

Conventions follow the Digital SAT: plain black line art on white, point letters, a small square at a right angle,
tick marks for equal sides, arrowheads on parallel lines, and a "Note: Figure not drawn to scale." line when the
drawing is not to scale (spec["not_to_scale"]).
"""
from __future__ import annotations

import base64
import math
from html import escape
from typing import Any

W, H = 640, 380
INK, MUTED, GRID, CARD, FILL = "#1f2933", "#52606d", "#d9e2ec", "#ffffff", "#e8f1fb"
CURVE, POINT = "#2a6fb0", "#d55e00"
SHAPES = {"right_triangle", "triangle", "circle", "rectangle", "parallel_lines"}


class FigureError(ValueError):
    pass


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate(spec: dict[str, Any]) -> None:
    kind = spec.get("kind")
    if not str(spec.get("title", "")).strip():
        raise FigureError("a figure needs a title")
    if not str(spec.get("description", "")).strip():
        raise FigureError("a figure needs a text description")
    if kind == "geometry":
        if spec.get("shape") not in SHAPES:
            raise FigureError(f"unknown shape {spec.get('shape')!r}")
        if spec["shape"] == "right_triangle" and not (_num(spec.get("a")) and _num(spec.get("b")) and spec["a"] > 0 and spec["b"] > 0):
            raise FigureError("a right triangle needs positive legs a and b (drawing proportions)")
        if spec["shape"] == "triangle":
            ang = spec.get("angles")
            if not (isinstance(ang, list) and len(ang) == 3 and all(_num(x) and x > 0 for x in ang) and abs(sum(ang) - 180) < 1e-6):
                raise FigureError("a triangle needs three drawing angles that sum to 180")
        if spec["shape"] == "circle" and not (_num(spec.get("sector_deg", 0)) and 0 <= spec.get("sector_deg", 0) < 360):
            raise FigureError("sector_deg must be a number from 0 to 360")
        if spec["shape"] == "rectangle" and not (_num(spec.get("w")) and _num(spec.get("h")) and spec["w"] > 0 and spec["h"] > 0):
            raise FigureError("a rectangle needs a positive w and h (drawing proportions)")
        if spec["shape"] == "parallel_lines" and not (_num(spec.get("theta")) and 20 <= spec["theta"] <= 160):
            raise FigureError("parallel_lines needs theta between 20 and 160 degrees")
    elif kind == "graph":
        for key in ("xrange", "yrange"):
            r = spec.get(key)
            if not (isinstance(r, list) and len(r) == 2 and all(_num(x) for x in r) and r[0] < r[1]):
                raise FigureError(f"{key} must be [low, high]")
        for c in spec.get("curves") or []:
            if c.get("type") == "line":
                if not (_num(c.get("m")) and _num(c.get("b"))):
                    raise FigureError("a line curve needs numeric m and b")
            elif c.get("type") == "parabola":
                if not all(_num(c.get(k)) for k in ("a", "h", "k")) or c["a"] == 0:
                    raise FigureError("a parabola curve needs a (non-zero), h and k")
            else:
                raise FigureError(f"unknown curve type {c.get('type')!r}")
        for p in spec.get("points") or []:
            if not (_num(p.get("x")) and _num(p.get("y"))):
                raise FigureError("points need numeric x and y")
    else:
        raise FigureError(f"unknown figure kind {kind!r}")


def _f(v: float) -> str:
    return f"{v:.1f}"


def _text(x: float, y: float, s: str, *, size: int = 16, anchor: str = "middle", fill: str = INK, style: str = "",
          halo: bool = False) -> str:
    if halo:                                  # a white outline keeps a label readable where it crosses a line
        style += f' stroke="{CARD}" stroke-width="4" paint-order="stroke" stroke-linejoin="round"'
    return (f'<text x="{_f(x)}" y="{_f(y)}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{style}>'
            f'{escape(str(s))}</text>')


def _svg_open() -> list[str]:
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
            f'font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif" role="img">',
            f'<rect width="{W}" height="{H}" rx="10" fill="{CARD}"/>']


class _Frame:
    """Maps math coordinates (y up) into the drawing box, keeping the aspect ratio and centring the figure."""

    def __init__(self, pts: list[tuple[float, float]], margin: float = 62, bottom: float = 62):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.x0, self.y0 = min(xs), min(ys)
        bw, bh = max(xs) - self.x0 or 1.0, max(ys) - self.y0 or 1.0
        avail_w, avail_h = W - 2 * margin, H - margin - bottom
        self.s = min(avail_w / bw, avail_h / bh)
        self.ox = (W - bw * self.s) / 2
        self.oy = margin + (avail_h - bh * self.s) / 2 + bh * self.s

    def __call__(self, p: tuple[float, float]) -> tuple[float, float]:
        return (self.ox + (p[0] - self.x0) * self.s, self.oy - (p[1] - self.y0) * self.s)


def _line(a, b, *, w: float = 2.2, colour: str = INK, extra: str = "") -> str:
    return f'<line x1="{_f(a[0])}" y1="{_f(a[1])}" x2="{_f(b[0])}" y2="{_f(b[1])}" stroke="{colour}" stroke-width="{w}"{extra}/>'


def _unit(a, b) -> tuple[float, float]:
    d = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def _side_label(a, b, away_from, text: str, off: float = 18) -> str:
    """A label beside side a-b, on the side away from the figure's centre."""
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    ux, uy = _unit(a, b)
    nx, ny = -uy, ux
    if (mx + nx - away_from[0]) ** 2 + (my + ny - away_from[1]) ** 2 < (mx - nx - away_from[0]) ** 2 + (my - ny - away_from[1]) ** 2:
        nx, ny = -nx, -ny
    return _text(mx + nx * off, my + ny * off + 5, text, size=17)


def _right_mark(v, p, q, size: float = 13) -> str:
    u, w = _unit(v, p), _unit(v, q)
    a = (v[0] + u[0] * size, v[1] + u[1] * size)
    b = (v[0] + (u[0] + w[0]) * size, v[1] + (u[1] + w[1]) * size)
    c = (v[0] + w[0] * size, v[1] + w[1] * size)
    return f'<polyline points="{_f(a[0])},{_f(a[1])} {_f(b[0])},{_f(b[1])} {_f(c[0])},{_f(c[1])}" fill="none" stroke="{INK}" stroke-width="1.6"/>'


def _angle_label(v, p, q, text: str, r: float = 30) -> str:
    """Arc and label for the angle at v between rays towards p and q."""
    u, w = _unit(v, p), _unit(v, q)
    bis = _unit((0, 0), (u[0] + w[0], u[1] + w[1]))
    a0 = (v[0] + u[0] * (r - 8), v[1] + u[1] * (r - 8))
    a1 = (v[0] + w[0] * (r - 8), v[1] + w[1] * (r - 8))
    cross = u[0] * w[1] - u[1] * w[0]
    sweep = 1 if cross > 0 else 0
    out = f'<path d="M{_f(a0[0])},{_f(a0[1])} A{r - 8},{r - 8} 0 0 {sweep} {_f(a1[0])},{_f(a1[1])}" fill="none" stroke="{INK}" stroke-width="1.4"/>'
    return out + _text(v[0] + bis[0] * (r + 14), v[1] + bis[1] * (r + 14) + 5, text, size=16)


def _tick(a, b, n: int = 1) -> str:
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    ux, uy = _unit(a, b)
    out = []
    for i in range(n):
        off = (i - (n - 1) / 2) * 6
        cx, cy = mx + ux * off, my + uy * off
        out.append(_line((cx - uy * 7, cy + ux * 7), (cx + uy * 7, cy - ux * 7), w=1.8))
    return "".join(out)


def _geometry(spec: dict[str, Any]) -> list[str]:
    shape = spec["shape"]
    out: list[str] = []
    labels = spec.get("labels") or {}
    if shape == "right_triangle":
        a, b = float(spec["a"]), float(spec["b"])
        ratio = max(a / b, b / a)
        if ratio > 2.6:                                           # keep the drawing readable; the note says it is not to scale
            a, b = (a / ratio * 2.6, b) if a > b else (a, b / ratio * 2.6)
        C, B, A = (0.0, 0.0), (a, 0.0), (0.0, b)
        fr = _Frame([A, B, C])
        pA, pB, pC = fr(A), fr(B), fr(C)
        centre = ((pA[0] + pB[0] + pC[0]) / 3, (pA[1] + pB[1] + pC[1]) / 3)
        out.append(f'<polygon points="{_f(pA[0])},{_f(pA[1])} {_f(pB[0])},{_f(pB[1])} {_f(pC[0])},{_f(pC[1])}" fill="{FILL}" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>')
        out.append(_right_mark(pC, pB, pA))
        if labels.get("horizontal"):
            out.append(_side_label(pC, pB, centre, labels["horizontal"]))
        if labels.get("vertical"):
            out.append(_side_label(pC, pA, centre, labels["vertical"]))
        if labels.get("hypotenuse"):
            out.append(_side_label(pA, pB, centre, labels["hypotenuse"]))
        vl = spec.get("vertex_labels")
        if vl:
            for name, p, dx, dy in ((vl[0], pA, -14, -6), (vl[1], pB, 14, 18), (vl[2], pC, -14, 18)):
                out.append(_text(p[0] + dx, p[1] + dy, name, size=17, style=' font-style="italic"'))
        if spec.get("angle"):
            at = spec["angle"]
            v, p, q = (pB, pC, pA) if at["at"] == "B" else (pA, pC, pB)
            out.append(_angle_label(v, p, q, at["text"]))
    elif shape == "triangle":
        a1, a2, a3 = (math.radians(x) for x in spec["angles"])
        # base from P to Q on the x axis; apex R via the law of sines with the base length 10
        base = 10.0
        s = base / math.sin(a3)
        P, Q = (0.0, 0.0), (base, 0.0)
        R = (s * math.sin(a2) * math.cos(a1), s * math.sin(a2) * math.sin(a1))
        # angles: a1 at P, a2 at Q, a3 at R
        fr = _Frame([P, Q, R])
        pP, pQ, pR = fr(P), fr(Q), fr(R)
        centre = ((pP[0] + pQ[0] + pR[0]) / 3, (pP[1] + pQ[1] + pR[1]) / 3)
        out.append(f'<polygon points="{_f(pP[0])},{_f(pP[1])} {_f(pQ[0])},{_f(pQ[1])} {_f(pR[0])},{_f(pR[1])}" fill="{FILL}" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>')
        verts = [(pP, pQ, pR), (pQ, pR, pP), (pR, pP, pQ)]
        for i, text in enumerate(spec.get("angle_labels") or [None, None, None]):
            if text:
                v, p, q = verts[i]
                out.append(_angle_label(v, p, q, text, r=36))
        sides = {"PQ": (pP, pQ), "QR": (pQ, pR), "RP": (pR, pP)}
        for name, (n, text) in ((k, (spec.get("ticks", {}).get(k, 0), spec.get("side_labels", {}).get(k))) for k in sides):
            if n:
                out.append(_tick(*sides[name], n))
            if text:
                out.append(_side_label(*sides[name], centre, text))
        vl = spec.get("vertex_labels")
        if vl:
            for name, p, dx, dy in ((vl[0], pP, -14, 18), (vl[1], pQ, 14, 18), (vl[2], pR, 0, -12)):
                out.append(_text(p[0] + dx, p[1] + dy, name, size=17, style=' font-style="italic"'))
        if spec.get("exterior"):                                  # extend side PQ beyond Q and mark the exterior angle at Q
            ext = (pQ[0] + (pQ[0] - pP[0]) * 0.28, pQ[1] + (pQ[1] - pP[1]) * 0.28)
            out.append(_line(pQ, ext))
            out.append(_angle_label(pQ, ext, pR, spec["exterior"], r=40))
    elif shape == "circle":
        R = 1.0
        fr = _Frame([(-R, -R), (R, R)], margin=58, bottom=70)
        O = fr((0, 0))
        r_px = R * fr.s
        out.append(f'<circle cx="{_f(O[0])}" cy="{_f(O[1])}" r="{_f(r_px)}" fill="{CARD}" stroke="{INK}" stroke-width="2.2"/>')
        sd = float(spec.get("sector_deg", 0) or 0)
        if sd:
            e0 = (O[0] + r_px, O[1])
            e1 = (O[0] + r_px * math.cos(math.radians(sd)), O[1] - r_px * math.sin(math.radians(sd)))
            large = 1 if sd > 180 else 0
            out.append(f'<path d="M{_f(O[0])},{_f(O[1])} L{_f(e0[0])},{_f(e0[1])} A{_f(r_px)},{_f(r_px)} 0 {large} 0 {_f(e1[0])},{_f(e1[1])} Z" fill="{FILL}" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>')
            if spec.get("sector_label"):
                m = math.radians(sd / 2)
                out.append(_text(O[0] + math.cos(m) * r_px * 0.46, O[1] - math.sin(m) * r_px * 0.46 + 5, spec["sector_label"], size=16))
        if spec.get("diameter"):
            p0, p1 = (O[0] - r_px, O[1]), (O[0] + r_px, O[1])
            out.append(_line(p0, p1))
            out.append(_text(O[0], O[1] + 22, spec["diameter"], size=17))
        elif spec.get("radius"):
            e = (O[0] + r_px, O[1])
            out.append(_line(O, e))
            out.append(_text(O[0] + r_px / 2, O[1] + 22, spec["radius"], size=17))
        out.append(f'<circle cx="{_f(O[0])}" cy="{_f(O[1])}" r="3.4" fill="{INK}"/>')
        out.append(_text(O[0] - 12, O[1] - 8, "O", size=16, style=' font-style="italic"'))
    elif shape == "rectangle":
        w, h = float(spec["w"]), float(spec["h"])
        ratio = max(w / h, h / w)
        if ratio > 2.4:
            w, h = (w / ratio * 2.4, h) if w > h else (w, h / ratio * 2.4)
        A, B, C, D = (0.0, 0.0), (w, 0.0), (w, h), (0.0, h)
        fr = _Frame([A, C])
        pA, pB, pC, pD = fr(A), fr(B), fr(C), fr(D)
        centre = ((pA[0] + pC[0]) / 2, (pA[1] + pC[1]) / 2)
        out.append(f'<polygon points="{_f(pA[0])},{_f(pA[1])} {_f(pB[0])},{_f(pB[1])} {_f(pC[0])},{_f(pC[1])} {_f(pD[0])},{_f(pD[1])}" fill="{FILL}" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>')
        for corner, p, q in ((pA, pB, pD), (pB, pC, pA), (pC, pD, pB), (pD, pA, pC)):
            out.append(_right_mark(corner, p, q, 11))
        if labels.get("width"):
            out.append(_side_label(pA, pB, centre, labels["width"]))
        if labels.get("height"):
            out.append(_side_label(pB, pC, centre, labels["height"]))
        if spec.get("diagonal"):
            out.append(_line(pA, pC, w=1.8, extra=' stroke-dasharray="7 5"'))
            mx, my = (pA[0] + pC[0]) / 2, (pA[1] + pC[1]) / 2
            out.append(_text(mx - 16, my - 10, spec["diagonal"], size=17))
        vl = spec.get("vertex_labels")
        if vl:
            for name, p, dx, dy in ((vl[0], pA, -14, 18), (vl[1], pB, 14, 18), (vl[2], pC, 14, -8), (vl[3], pD, -14, -8)):
                out.append(_text(p[0] + dx, p[1] + dy, name, size=17, style=' font-style="italic"'))
    else:                                                          # parallel_lines
        theta = float(spec["theta"])
        x_l, x_r, y_top, y_bot = 70.0, W - 70.0, 130.0, 250.0
        dx = (y_bot - y_top) / math.tan(math.radians(theta))
        cx = W / 2
        p1, p2 = (cx + dx / 2, y_top), (cx - dx / 2, y_bot)       # intersections (theta is measured up-right at each)
        out.append(_line((x_l, y_top), (x_r, y_top)))
        out.append(_line((x_l, y_bot), (x_r, y_bot)))
        for yy in (y_top, y_bot):                                  # arrowheads mark the lines as parallel
            ax = x_r - 40
            out.append(f'<polyline points="{_f(ax - 8)},{_f(yy - 7)} {_f(ax)},{_f(yy)} {_f(ax - 8)},{_f(yy + 7)}" fill="none" stroke="{INK}" stroke-width="1.8"/>')
        ext = 60.0
        ux, uy = math.cos(math.radians(theta)), -math.sin(math.radians(theta))
        out.append(_line((p1[0] + ux * ext, p1[1] + uy * ext), (p2[0] - ux * ext, p2[1] - uy * ext)))
        for yy, name in ((y_top, spec.get("line_names", ["", ""])[0]), (y_bot, spec.get("line_names", ["", ""])[1])):
            if name:
                out.append(_text(x_l - 22, yy + 5, name, size=17, style=' font-style="italic"'))
        slots = {"ur": theta / 2, "ul": (theta + 180) / 2, "ll": 180 + theta / 2, "lr": (theta + 180) / 2 + 180}
        for key, text in (spec.get("angles") or {}).items():
            which, slot = key.split("_")
            p = p1 if which == "p1" else p2
            m = math.radians(slots[slot])
            out.append(_text(p[0] + math.cos(m) * 40, p[1] - math.sin(m) * 40 + 5, text, size=16))
    if spec.get("not_to_scale"):
        out.append(_text(W / 2, H - 18, "Note: Figure not drawn to scale.", size=13, fill=MUTED))
    return out


def _nice_step(span: float) -> float:
    return 1.0 if span <= 14 else 2.0 if span <= 28 else 5.0


def _graph(spec: dict[str, Any]) -> list[str]:
    (xlo, xhi), (ylo, yhi) = spec["xrange"], spec["yrange"]
    step_x = float(spec.get("xstep") or _nice_step(xhi - xlo))
    step_y = float(spec.get("ystep") or _nice_step(yhi - ylo))
    pad_l, pad_r, pad_t, pad_b = 52, 26, 22, 44
    unit = min((W - pad_l - pad_r) / (xhi - xlo), (H - pad_t - pad_b) / (yhi - ylo))
    pw, ph = unit * (xhi - xlo), unit * (yhi - ylo)
    left, top = (W - pw) / 2 + 8, pad_t + ((H - pad_t - pad_b) - ph) / 2
    sx = lambda v: left + (v - xlo) * unit            # noqa: E731
    sy = lambda v: top + ph - (v - ylo) * unit        # noqa: E731
    out = []
    k = math.ceil(xlo / step_x - 1e-9)
    while k * step_x <= xhi + 1e-9:
        x = k * step_x
        out.append(_line((sx(x), top), (sx(x), top + ph), w=1, colour=GRID))
        k += 1
    k = math.ceil(ylo / step_y - 1e-9)
    while k * step_y <= yhi + 1e-9:
        y = k * step_y
        out.append(_line((left, sy(y)), (left + pw, sy(y)), w=1, colour=GRID))
        k += 1
    ax_x = sy(0) if ylo <= 0 <= yhi else top + ph
    ax_y = sx(0) if xlo <= 0 <= xhi else left
    out.append(_line((left, ax_x), (left + pw, ax_x), w=1.6))
    out.append(_line((ax_y, top + ph), (ax_y, top), w=1.6))
    out.append(f'<polyline points="{_f(left + pw - 8)},{_f(ax_x - 5)} {_f(left + pw)},{_f(ax_x)} {_f(left + pw - 8)},{_f(ax_x + 5)}" fill="none" stroke="{INK}" stroke-width="1.6"/>')
    out.append(f'<polyline points="{_f(ax_y - 5)},{_f(top + 8)} {_f(ax_y)},{_f(top)} {_f(ax_y + 5)},{_f(top + 8)}" fill="none" stroke="{INK}" stroke-width="1.6"/>')
    out.append(_text(left + pw + 2, ax_x - 10, "x", size=15, anchor="end", style=' font-style="italic"', halo=True))
    out.append(_text(ax_y + 12, top + 12, "y", size=15, anchor="start", style=' font-style="italic"'))
    lab = float(spec.get("label_step") or (step_x if (xhi - xlo) <= 16 else step_x * 2))
    k = math.ceil(xlo / lab - 1e-9)
    while k * lab <= xhi + 1e-9:
        v = k * lab
        if abs(v) > 1e-9:
            out.append(_text(sx(v), ax_x + 17, f"{v:g}", size=12, fill=MUTED, halo=True))
        k += 1
    lab_y = float(spec.get("label_step_y") or (step_y if (yhi - ylo) <= 16 else step_y * 2))
    k = math.ceil(ylo / lab_y - 1e-9)
    while k * lab_y <= yhi + 1e-9:
        v = k * lab_y
        if abs(v) > 1e-9:
            out.append(_text(ax_y - 7, sy(v) + 4, f"{v:g}", size=12, anchor="end", fill=MUTED, halo=True))
        k += 1
    out.append(f'<clipPath id="plot"><rect x="{_f(left)}" y="{_f(top)}" width="{_f(pw)}" height="{_f(ph)}"/></clipPath>')
    for c in spec.get("curves") or []:
        if c["type"] == "line":
            pts = f'{_f(sx(xlo))},{_f(sy(c["m"] * xlo + c["b"]))} {_f(sx(xhi))},{_f(sy(c["m"] * xhi + c["b"]))}'
        else:
            n = 240
            pts = " ".join(f'{_f(sx(xlo + (xhi - xlo) * i / n))},{_f(sy(c["a"] * (xlo + (xhi - xlo) * i / n - c["h"]) ** 2 + c["k"]))}' for i in range(n + 1))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{CURVE}" stroke-width="2.6" stroke-linejoin="round" clip-path="url(#plot)"/>')
    for p in spec.get("points") or []:
        out.append(f'<circle cx="{_f(sx(p["x"]))}" cy="{_f(sy(p["y"]))}" r="5" fill="{POINT if not p.get("hollow") else CARD}" stroke="{POINT}" stroke-width="2"/>')
        if p.get("label"):
            below = abs(p["y"]) < (yhi - ylo) * 0.07           # a point on the x axis is labelled below it, clear of the tick numbers
        out.append(_text(sx(p["x"]) + (9 if not below else 0), sy(p["y"]) + (-9 if not below else 28), p["label"], size=14,
                         anchor="start" if not below else "middle", halo=True))
    return out


def render(spec: dict[str, Any]) -> str:
    validate(spec)
    out = _svg_open()
    out += _geometry(spec) if spec["kind"] == "geometry" else _graph(spec)
    out.append("</svg>")
    return "".join(out)


def data_table(spec: dict[str, Any]) -> dict[str, Any]:
    """What the figure labels, as a table (for screen readers and for review). It never lists an unknown."""
    validate(spec)
    if spec["kind"] == "graph":
        rows = [[p.get("label") or "", f"{p['x']:g}", f"{p['y']:g}"] for p in spec.get("points") or []]
        return {"caption": spec["title"], "headers": ["Point", "x", "y"], "rows": rows}
    rows = [[str(k), str(v)] for k, v in (spec.get("measures") or [])]
    return {"caption": spec["title"], "headers": ["Part of the figure", "Label"], "rows": rows}


def alt_text(spec: dict[str, Any]) -> str:
    validate(spec)
    return str(spec["description"]).strip()


def data_uri(spec: dict[str, Any]) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(render(spec).encode("utf-8")).decode("ascii")
