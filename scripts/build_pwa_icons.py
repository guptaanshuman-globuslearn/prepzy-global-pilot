"""Generate the PNG icons for the installable web app from the same geometry as web/icons/icon.svg.

    python scripts/build_pwa_icons.py          # writes web/icons/*.png (needs Pillow)
    python scripts/build_pwa_icons.py --check  # fails if a committed PNG differs from the output

The mark is a rounded square (ink on paper) with a pencil-yellow "P" built from a stem and a bowl:
no font is needed, so the output is identical on every machine. The maskable icon keeps the mark
inside the central 80% safe zone and fills the whole canvas, as Android adaptive icons require.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "web" / "icons"
INK, PAPER, HI = (28, 37, 65, 255), (246, 248, 251, 255), (255, 230, 109, 255)
SCALE = 4                                     # draw large, then downsample for smooth edges


def geometry(size: float, safe: float):
    """The P as rectangles and two half-discs, in pixels of a `size` square."""
    box = size * safe
    x0 = (size - box) / 2
    u = lambda v: x0 + v * box                     # noqa: E731  unit (0..1 of the safe box) -> pixels
    r_out, r_in = 0.25 * box, 0.11 * box
    return {
        "stem": (u(.18), u(.08), u(.38), u(.92)),
        "bowl_rect": (u(.18), u(.08), u(.55), u(.58)),
        "bowl_disc": (u(.30), u(.08), u(.80), u(.58)), "r_out": r_out,
        "hole_rect": (u(.38), u(.22), u(.53), u(.44)),
        "hole_disc": (u(.42), u(.22), u(.64), u(.44)), "r_in": r_in}


def mark(size: int, safe: float, rounded: bool) -> Image.Image:
    s = size * SCALE
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.22) if rounded else 0, fill=INK)
    g = geometry(s, safe)
    d.rectangle(g["stem"], fill=HI)
    d.rectangle(g["bowl_rect"], fill=HI)
    d.pieslice(g["bowl_disc"], -90, 90, fill=HI)
    d.rectangle(g["hole_rect"], fill=INK)
    d.pieslice(g["hole_disc"], -90, 90, fill=INK)
    return img.resize((size, size), Image.LANCZOS)


def svg(safe: float, rounded: bool) -> str:
    g, f = geometry(512, safe), lambda v: f"{v:.1f}"      # noqa: E731
    rect = lambda k, fill: (f'<rect x="{f(g[k][0])}" y="{f(g[k][1])}" width="{f(g[k][2] - g[k][0])}" '  # noqa: E731
                            f'height="{f(g[k][3] - g[k][1])}" fill="{fill}"/>')
    disc = lambda k, r, fill: (f'<path d="M{f((g[k][0] + g[k][2]) / 2)} {f(g[k][1])}A{f(r)} {f(r)} 0 0 1 '  # noqa: E731
                               f'{f((g[k][0] + g[k][2]) / 2)} {f(g[k][3])}Z" fill="{fill}"/>')
    hole_r = (g["hole_disc"][3] - g["hole_disc"][1]) / 2
    bg = f'<rect width="512" height="512" rx="113" fill="#1C2541"/>' if rounded else '<rect width="512" height="512" fill="#1C2541"/>'
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="Prepzy">\n  '
            + "\n  ".join([bg, rect("stem", "#FFE66D"), rect("bowl_rect", "#FFE66D"),
                           disc("bowl_disc", g["r_out"], "#FFE66D"), rect("hole_rect", "#1C2541"),
                           disc("hole_disc", hole_r, "#1C2541")]) + "\n</svg>\n")


SPECS = {"icon-192.png": (192, 0.60, True), "icon-512.png": (512, 0.60, True),
         "icon-maskable-512.png": (512, 0.50, False), "apple-touch-icon-180.png": (180, 0.60, False),
         "favicon-32.png": (32, 0.64, True)}


def render() -> dict[str, bytes]:
    out = {}
    for name, (size, safe, rounded) in SPECS.items():
        buf = io.BytesIO()
        mark(size, safe, rounded).save(buf, "PNG", optimize=True)
        out[name] = buf.getvalue()
    return out


def main() -> int:
    files = render()
    if "--check" in sys.argv:
        bad = [n for n, b in files.items() if not (OUT / n).exists() or Image.open(OUT / n).tobytes() != Image.open(io.BytesIO(b)).tobytes()]
        bad += [n for n, text in (("icon.svg", svg(0.60, True)), ("icon-maskable.svg", svg(0.50, False)))
                if not (OUT / n).exists() or (OUT / n).read_text() != text]
        print("ok" if not bad else f"stale: {bad}")
        return 1 if bad else 0
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "icon.svg").write_text(svg(0.60, True))
    (OUT / "icon-maskable.svg").write_text(svg(0.50, False))
    for name, data in files.items():
        (OUT / name).write_bytes(data)
        print("wrote", OUT / name, len(data), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
