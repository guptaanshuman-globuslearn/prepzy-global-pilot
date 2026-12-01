"""Charts drawn from data, so every key that depends on a chart is computed by code.

GMAT Graphics Interpretation, GRE data-interpretation sets, ACT Science and SAT/ACT data items
show a bar chart, line graph or scatterplot. A picture of a chart cannot be checked; a chart
*spec* can. Every chart in a cartridge is stored as data (`spec`) and drawn here as SVG, so:

  * the answer key reads the same numbers the student sees (no hand-copied values),
  * the figure is reproducible byte-for-byte (tests re-render and compare),
  * the SVG is shipped as a `data:image/svg+xml` image: an <img> never runs script, so a chart
    cannot carry active content into the app, and the renderer escapes every label anyway,
  * every chart also carries its data table for screen readers (`alt` + `data_table`).

    from prepzy_check.charts import figure
    stimulus["figure"] = figure({"kind": "bar", "title": "Visitors", "categories": [...],
                                 "series": [{"name": "2024", "values": [...]}],
                                 "y_label": "Visitors (thousands)"})

Spec kinds: "bar" (grouped when there are several series), "line", "scatter". Colours are a
fixed, colour-blind-safe set on a white card, so the figure reads the same in light and dark
themes (it is an image on its own background, like a printed figure).
"""
from __future__ import annotations

import base64
import math
from html import escape
from typing import Any

W, H = 640, 380
PAD_L, PAD_R, PAD_T, PAD_B = 72, 24, 66, 64
# Okabe-Ito derived, distinguishable with common colour-vision deficiencies
COLOURS = ("#2a6fb0", "#d55e00", "#009e73", "#cc79a7", "#e69f00", "#56b4e9")
MARKERS = ("circle", "square", "triangle", "diamond", "circle", "square")
INK, MUTED, GRID, CARD = "#1f2933", "#52606d", "#d9e2ec", "#ffffff"
KINDS = {"bar", "line", "scatter"}
GEO_KINDS = {"geometry", "graph"}          # drawn by geofig.py: SAT-style geometry diagrams and coordinate graphs


class ChartError(ValueError):
    pass


def validate(spec: dict[str, Any]) -> None:
    kind = spec.get("kind")
    if kind in GEO_KINDS:
        from prepzy_check import geofig
        try:
            geofig.validate(spec)
        except geofig.FigureError as exc:
            raise ChartError(str(exc)) from exc
        return
    if kind not in KINDS:
        raise ChartError(f"unknown chart kind {kind!r}")
    if not str(spec.get("title", "")).strip():
        raise ChartError("a chart needs a title")
    if kind in {"bar", "line"}:
        cats = spec.get("categories")
        series = spec.get("series")
        if not isinstance(cats, list) or not cats:
            raise ChartError("bar and line charts need categories")
        if not isinstance(series, list) or not series:
            raise ChartError("bar and line charts need at least one series")
        for s in series:
            vals = s.get("values")
            if not isinstance(vals, list) or len(vals) != len(cats):
                raise ChartError(f"series {s.get('name')!r} needs one value per category")
            if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals):
                raise ChartError("chart values must be finite numbers")
        if len(series) > 1 and not all(str(s.get("name", "")).strip() for s in series):
            raise ChartError("every series of a multi-series chart needs a name for the legend")
    else:
        pts = spec.get("points")
        if not isinstance(pts, list) or len(pts) < 2:
            raise ChartError("a scatterplot needs at least two points")
        for p in pts:
            if not all(isinstance(p.get(k), (int, float)) and math.isfinite(p[k]) for k in ("x", "y")):
                raise ChartError("scatter points need finite x and y")


def nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    """Round tick values covering [lo, hi] (the usual 1-2-5 rule)."""
    if hi == lo:
        hi = lo + 1
    raw = (hi - lo) / max(1, n)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.floor(lo / step) * step
    ticks, t = [], start
    while t <= hi + step * 1e-9:
        ticks.append(round(t, 10))
        t += step
    if ticks[-1] < hi:
        ticks.append(round(ticks[-1] + step, 10))
    return ticks


def _fmt(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}"
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def _t(x: float, y: float, text: str, *, size: int = 12, anchor: str = "middle", fill: str = INK,
       weight: str = "400", rotate: float | None = None) -> str:
    rot = f' transform="rotate({rotate} {x:.1f} {y:.1f})"' if rotate is not None else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{fill}" font-weight="{weight}"{rot}>{escape(str(text))}</text>')


def _marker(shape: str, x: float, y: float, colour: str, r: float = 4.5) -> str:
    if shape == "square":
        return f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r:.1f}" height="{2 * r:.1f}" fill="{colour}"/>'
    if shape == "triangle":
        return (f'<polygon points="{x:.1f},{y - r - 1:.1f} {x - r - 0.5:.1f},{y + r:.1f} '
                f'{x + r + 0.5:.1f},{y + r:.1f}" fill="{colour}"/>')
    if shape == "diamond":
        return (f'<polygon points="{x:.1f},{y - r - 1:.1f} {x + r + 1:.1f},{y:.1f} {x:.1f},'
                f'{y + r + 1:.1f} {x - r - 1:.1f},{y:.1f}" fill="{colour}"/>')
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{colour}"/>'


def render(spec: dict[str, Any]) -> str:
    """The chart as a standalone SVG document (deterministic for a given spec)."""
    validate(spec)
    if spec["kind"] in GEO_KINDS:
        from prepzy_check import geofig
        return geofig.render(spec)
    kind = spec["kind"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif" role="img">',
           f'<rect width="{W}" height="{H}" rx="10" fill="{CARD}"/>',
           _t(W / 2, 26, spec["title"], size=15, weight="600")]
    x0, x1, y0, y1 = PAD_L, W - PAD_R, H - PAD_B, PAD_T
    if kind == "scatter":
        xs = [p["x"] for p in spec["points"]]
        ys = [p["y"] for p in spec["points"]]
        xt = nice_ticks(min(0, min(xs)) if spec.get("x_from_zero", True) else min(xs), max(xs))
        yt = nice_ticks(min(0, min(ys)) if spec.get("y_from_zero", True) else min(ys), max(ys))
    else:
        vals = [v for s in spec["series"] for v in s["values"]]
        yt = nice_ticks(min(0, min(vals)), max(vals))
        xt = []
    ylo, yhi = yt[0], yt[-1]
    sy = lambda v: y0 - (v - ylo) / (yhi - ylo) * (y0 - y1)  # noqa: E731
    for t in yt:                                                    # y grid and labels
        out.append(f'<line x1="{x0}" y1="{sy(t):.1f}" x2="{x1}" y2="{sy(t):.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(_t(x0 - 8, sy(t) + 4, _fmt(t) + spec.get("y_suffix", ""), size=11, anchor="end", fill=MUTED))
    out.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="{INK}" stroke-width="1.2"/>')
    out.append(f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="{INK}" stroke-width="1.2"/>')
    if spec.get("y_label"):
        out.append(_t(18, (y0 + y1) / 2, spec["y_label"], size=12, fill=MUTED, rotate=-90))
    if spec.get("x_label"):
        out.append(_t((x0 + x1) / 2, H - 14, spec["x_label"], size=12, fill=MUTED))
    series = spec.get("series", [])
    if kind == "bar":
        cats = spec["categories"]
        band = (x1 - x0) / len(cats)
        inner = band * 0.72
        bw = inner / len(series)
        for ci, cat in enumerate(cats):
            bx = x0 + ci * band + (band - inner) / 2
            for si, s in enumerate(series):
                v = s["values"][ci]
                top, base = sy(max(v, 0)), sy(min(v, 0) if ylo < 0 else ylo)
                out.append(f'<rect x="{bx + si * bw:.1f}" y="{top:.1f}" width="{bw - 2:.1f}" '
                           f'height="{max(0.5, base - top):.1f}" fill="{COLOURS[si % len(COLOURS)]}"/>')
                if spec.get("labels"):
                    out.append(_t(bx + si * bw + (bw - 2) / 2, top - 4, _fmt(v), size=10, fill=INK))
            out.append(_t(x0 + (ci + 0.5) * band, y0 + 18, cat, size=11, fill=INK))
    elif kind == "line":
        cats = spec["categories"]
        px = lambda i: x0 + 24 + i * (x1 - x0 - 48) / max(1, len(cats) - 1)  # noqa: E731
        for si, s in enumerate(series):
            c = COLOURS[si % len(COLOURS)]
            pts = " ".join(f"{px(i):.1f},{sy(v):.1f}" for i, v in enumerate(s["values"]))
            dash = ' stroke-dasharray="6 4"' if si % 2 else ""
            out.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2.4"{dash}/>')
            for i, v in enumerate(s["values"]):
                out.append(_marker(MARKERS[si % len(MARKERS)], px(i), sy(v), c))
                if spec.get("labels"):
                    out.append(_t(px(i), sy(v) + (-9 if si % 2 == 0 else 17), _fmt(v), size=10, fill=c))
        for i, cat in enumerate(cats):
            out.append(_t(px(i), y0 + 18, cat, size=11))
    else:                                                            # scatter
        xlo, xhi = xt[0], xt[-1]
        sx = lambda v: x0 + (v - xlo) / (xhi - xlo) * (x1 - x0)  # noqa: E731
        for t in xt:
            out.append(f'<line x1="{sx(t):.1f}" y1="{y0}" x2="{sx(t):.1f}" y2="{y1}" stroke="{GRID}" stroke-width="1"/>')
            out.append(_t(sx(t), y0 + 18, _fmt(t) + spec.get("x_suffix", ""), size=11, fill=MUTED))
        for p in spec["points"]:
            out.append(_marker("circle", sx(p["x"]), sy(p["y"]), COLOURS[0], 5))
            if p.get("label"):
                out.append(_t(sx(p["x"]) + 8, sy(p["y"]) - 7, p["label"], size=10, anchor="start"))
        if spec.get("trend"):
            a, b = spec["trend"]                                     # y = a + b x
            xa, xb = xlo, xhi
            out.append(f'<clipPath id="plot"><rect x="{x0}" y="{y1}" width="{x1 - x0}" height="{y0 - y1}"/></clipPath>')
            out.append(f'<line x1="{sx(xa):.1f}" y1="{sy(a + b * xa):.1f}" x2="{sx(xb):.1f}" '
                       f'y2="{sy(a + b * xb):.1f}" stroke="{COLOURS[1]}" stroke-width="2" stroke-dasharray="6 4" '
                       f'clip-path="url(#plot)"/>')
    if len(series) > 1:                                              # legend, top right
        lx = x1 - 10
        for si, s in reversed(list(enumerate(series))):
            label = str(s["name"])
            width = 22 + 7 * len(label)
            lx -= width + 12
            c = COLOURS[si % len(COLOURS)]
            out.append(f'<rect x="{lx:.1f}" y="{PAD_T - 32}" width="12" height="12" fill="{c}"/>')
            out.append(_t(lx + 17, PAD_T - 22, label, size=11, anchor="start"))
    out.append("</svg>")
    return "".join(out)


def data_table(spec: dict[str, Any]) -> dict[str, Any]:
    """The numbers behind the chart, as a table (for screen readers and for review)."""
    validate(spec)
    if spec["kind"] in GEO_KINDS:
        from prepzy_check import geofig
        return geofig.data_table(spec)
    if spec["kind"] == "scatter":
        return {"caption": spec["title"],
                "headers": [spec.get("point_label", "Point"), spec.get("x_label", "x"), spec.get("y_label", "y")],
                "rows": [[p.get("label", str(i + 1)), _fmt(p["x"]), _fmt(p["y"])]
                         for i, p in enumerate(spec["points"])]}
    return {"caption": spec["title"],
            "headers": [spec.get("x_label", ""), *[str(s.get("name") or spec.get("y_label", "Value"))
                                                  for s in spec["series"]]],
            "rows": [[c, *[_fmt(s["values"][i]) for s in spec["series"]]]
                     for i, c in enumerate(spec["categories"])]}


def alt_text(spec: dict[str, Any]) -> str:
    validate(spec)
    if spec["kind"] in GEO_KINDS:
        from prepzy_check import geofig
        return geofig.alt_text(spec)
    if spec["kind"] == "scatter":
        return (f"Scatterplot: {spec['title']}. {len(spec['points'])} points; horizontal axis "
                f"{spec.get('x_label', 'x')}, vertical axis {spec.get('y_label', 'y')}.")
    names = ", ".join(str(s.get("name", "")) for s in spec["series"] if s.get("name"))
    kind = "Bar chart" if spec["kind"] == "bar" else "Line graph"
    return (f"{kind}: {spec['title']}. Categories {', '.join(map(str, spec['categories']))}"
            + (f"; series {names}" if names else "") + ". The data table below lists every value.")


def data_uri(spec: dict[str, Any]) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(render(spec).encode("utf-8")).decode("ascii")


def figure(spec: dict[str, Any], caption: str | None = None) -> dict[str, Any]:
    """A stimulus figure: the image, its accessible text, its data and the spec it came from."""
    return {"src": data_uri(spec), "alt": alt_text(spec), "caption": caption,
            "data_table": data_table(spec), "spec": spec}


def check_figure(fig: dict[str, Any]) -> None:
    """The stored image is exactly what the stored spec draws (content audit and cartridge load)."""
    spec = fig.get("spec")
    if not isinstance(spec, dict):
        raise ChartError("a chart figure must carry its spec")
    if fig.get("src") != data_uri(spec):
        raise ChartError("figure image does not match its data spec (re-render it)")
