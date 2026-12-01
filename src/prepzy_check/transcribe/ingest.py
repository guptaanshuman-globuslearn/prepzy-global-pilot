"""Uploads -> original assets and page views, with the transform that links each view back to the original.

Photos (JPEG, PNG, WebP, HEIC/HEIF), PDFs and pages written on screen are accepted; for the last, the raw
strokes arrive as a digital-ink record and are kept unchanged beside the rendered pages. The original bytes are kept unchanged and hashed;
every page gets one working view (orientation fixed, metadata stripped, at most VIEW_MAX_SIDE pixels on its
long side) and a transform record, so a point found on the view maps back to the original:

    photo:  view (x, y) --(÷ scale)--> oriented original --(inverse EXIF orientation)--> original pixels
    PDF:    view (x, y) --(÷ scale)--> PDF page points (the PDF page is the original coordinate frame)

Nothing here enhances, sharpens, thresholds or flattens a page: those operations are not exactly invertible,
and a reader must see the student's marks as they are. A page that is too small is flagged, not "improved".
"""

from __future__ import annotations

import hashlib
import io
import warnings
from dataclasses import dataclass, field

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError

try:  # iPhone photos are HEIC by default
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIC_SUPPORTED = True
except ImportError:  # pragma: no cover - the production image installs it (requirements.lock)
    HEIC_SUPPORTED = False

IMAGE_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "HEIF": "image/heic",
                 "HEIC": "image/heic"}
MAX_FILES = 10
MAX_FILE_BYTES = 15_000_000
MAX_TOTAL_BYTES = 40_000_000
MAX_PIXELS = 40_000_000
VIEW_MAX_SIDE = 2000
MIN_READABLE_SIDE = 700          # below this on the long side, small handwriting is usually unreadable
SHARPNESS_RATIO = 1.08           # below this, probably out of focus (a heuristic flag only; see quality())
RED_MARKS_FRACTION = 0.0005      # share of strongly red pixels above which a page is probably marked in red


class IngestError(ValueError):
    """The upload cannot be used. The message is safe to show to the student."""


@dataclass
class Asset:
    index: int
    media_type: str
    data: bytes
    sha256: str
    page_count: int


@dataclass
class Page:
    index: int                    # position in the submission, 0-based, in upload order
    asset_index: int
    source_page: int | None       # page number inside a PDF, else None
    original_width: int           # in the original frame (raw image pixels, or PDF points)
    original_height: int
    view: bytes                   # JPEG the reader sees
    view_width: int
    view_height: int
    transform: dict
    quality: dict = field(default_factory=dict)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


INK_MEDIA_TYPE = "application/vnd.prepzy.ink+json"
INK_FORMAT = "prepzy-ink-1"
MAX_INK_BYTES = 5_000_000
MAX_INK_STROKES = 5_000
MAX_INK_POINTS = 400_000


def is_ink(data: bytes) -> bool:
    return data[:1] == b"{" and b'"prepzy-ink-1"' in data[:200]


def validate_ink(data: bytes, image_pages: int) -> int:
    """Check a digital-ink record (the pad's raw strokes) and return its page count. The strokes are kept
    unchanged as an original; the rendered page images are what the readers see.

        {"format": "prepzy-ink-1", "frame": [w, h], "pages": [{"strokes": [{"tool": "pen", "device": "touch",
          "points": [[x, y, t_ms, pressure], ...]}, ...]}, ...]}
    """
    import json
    if len(data) > MAX_INK_BYTES:
        raise IngestError("The handwriting is too long to send in one go. Send fewer pages.")
    try:
        doc = json.loads(data)
    except ValueError as exc:
        raise IngestError("The handwriting could not be read. Try again.") from exc
    if not isinstance(doc, dict) or doc.get("format") != INK_FORMAT:
        raise IngestError("The handwriting could not be read. Try again.")
    frame = doc.get("frame")
    pages = doc.get("pages")
    if (not isinstance(frame, list) or len(frame) != 2 or not all(isinstance(v, (int, float)) and 0 < v <= 10_000
                                                                   for v in frame)):
        raise IngestError("The handwriting could not be read. Try again.")
    if not isinstance(pages, list) or not pages or len(pages) > image_pages:
        raise IngestError("The handwriting pages do not match the pages sent. Try again.")
    strokes = points = 0
    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get("strokes"), list):
            raise IngestError("The handwriting could not be read. Try again.")
        for st in page["strokes"]:
            pts = st.get("points") if isinstance(st, dict) else None
            if not isinstance(pts, list) or not pts:
                raise IngestError("The handwriting could not be read. Try again.")
            for pt in pts:
                if (not isinstance(pt, list) or not 2 <= len(pt) <= 4
                        or not all(isinstance(v, (int, float)) and v == v for v in pt)):
                    raise IngestError("The handwriting could not be read. Try again.")
            strokes += 1
            points += len(pts)
    if strokes > MAX_INK_STROKES or points > MAX_INK_POINTS:
        raise IngestError("The handwriting is too long to send in one go. Send fewer pages.")
    return len(pages)


def ingest(uploads: list[bytes], *, max_pages: int = 10) -> tuple[list[Asset], list[Page]]:
    """Validate every upload and build the page views. Raises IngestError; never returns a partial set.
    One upload may be a digital-ink record (is_ink); it is kept as an original and is not a page itself."""
    if not uploads:
        raise IngestError("Add at least one photo or PDF of your working.")
    inks = [u for u in uploads if is_ink(u)]
    if len(inks) > 1:
        raise IngestError("Send one handwriting record at a time.")
    if len(uploads) - len(inks) > MAX_FILES:
        raise IngestError(f"Upload at most {MAX_FILES} files at a time.")
    if inks and len(uploads) == 1:
        raise IngestError("Add at least one photo or PDF of your working.")
    if sum(len(u) for u in uploads) > MAX_TOTAL_BYTES:
        raise IngestError("These files are too large together. Upload fewer pages at a time.")
    assets: list[Asset] = []
    pages: list[Page] = []
    for index, data in enumerate(uploads):
        if not data:
            raise IngestError(f"File {index + 1} is empty.")
        if len(data) > MAX_FILE_BYTES:
            raise IngestError(f"File {index + 1} is larger than {MAX_FILE_BYTES // 1_000_000} MB.")
        if is_ink(data):
            continue                                       # validated below, once the pages are known
        if data[:5] == b"%PDF-":
            new_pages = _pdf_pages(data, index, start=len(pages), limit=max_pages - len(pages))
            media = "application/pdf"
        else:
            new_pages, media = _image_page(data, index, start=len(pages))
        assets.append(Asset(index, media, data, sha256(data), len(new_pages)))
        pages.extend(new_pages)
        if len(pages) > max_pages:
            raise IngestError(f"Upload at most {max_pages} pages at a time.")
    for index, data in enumerate(uploads):
        if is_ink(data):
            validate_ink(data, len(pages))
            assets.append(Asset(index, INK_MEDIA_TYPE, data, sha256(data), 0))
    assets.sort(key=lambda a: a.index)
    return assets, pages


# ------------------------------------------------------------------ photos
def _image_page(data: bytes, asset_index: int, start: int) -> tuple[list[Page], str]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as raw:
                fmt = raw.format
                if fmt not in IMAGE_FORMATS:
                    raise IngestError(f"File {asset_index + 1}: use a JPEG, PNG, WebP, HEIC photo or a PDF.")
                width, height = raw.size
                if width < 1 or height < 1 or width * height > MAX_PIXELS:
                    raise IngestError(f"File {asset_index + 1}: the image is too large.")
                raw.verify()
            with Image.open(io.BytesIO(data)) as raw:
                orientation = int(raw.getexif().get(0x0112, 1) or 1)
                oriented = ImageOps.exif_transpose(raw).convert("RGB")
    except IngestError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
            Image.DecompressionBombWarning, ValueError) as exc:
        raise IngestError(f"File {asset_index + 1} could not be opened as an image.") from exc
    if orientation not in range(1, 9):
        orientation = 1
    page = _view(oriented, asset_index, start, None, (width, height), {
        "frame": "original_pixels", "orientation": orientation,
        "original_size": [width, height], "oriented_size": list(oriented.size)})
    return [page], IMAGE_FORMATS[fmt]


# ------------------------------------------------------------------ PDFs
def _pdf_pages(data: bytes, asset_index: int, start: int, limit: int) -> list[Page]:
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:  # pragma: no cover - installed with the app
        raise IngestError("PDF upload is not available on this server.") from exc
    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:     # pdfium raises its own error types for broken or locked files
        raise IngestError(f"File {asset_index + 1} could not be opened as a PDF (is it password-protected?).") from exc
    try:
        count = len(pdf)
        if count < 1:
            raise IngestError(f"File {asset_index + 1} has no pages.")
        if count > limit:
            raise IngestError("Upload at most 10 pages at a time." if limit >= 0 else "Too many pages.")
        pages = []
        for n in range(count):
            page = pdf[n]
            width_pt, height_pt = page.get_size()
            if width_pt <= 0 or height_pt <= 0:
                raise IngestError(f"File {asset_index + 1}, page {n + 1} is empty.")
            scale = min(VIEW_MAX_SIDE / max(width_pt, height_pt), 4.0)
            image = page.render(scale=scale).to_pil().convert("RGB")
            pages.append(_view(image, asset_index, start + n, n,
                               (round(width_pt), round(height_pt)),
                               {"frame": "pdf_points", "pdf_page": n,
                                "original_size": [width_pt, height_pt], "oriented_size": [width_pt, height_pt],
                                "orientation": 1, "render_scale": scale}, already_scaled=scale))
            page.close()
        return pages
    finally:
        pdf.close()


# ------------------------------------------------------------------ views
def _view(image: Image.Image, asset_index: int, index: int, source_page: int | None,
          original_size: tuple[int, int], transform: dict, already_scaled: float | None = None) -> Page:
    oriented_w, oriented_h = image.size
    view = image.copy()
    view.thumbnail((VIEW_MAX_SIDE, VIEW_MAX_SIDE), Image.Resampling.LANCZOS)
    vw, vh = view.size
    # one number per axis: view pixels per original-frame unit
    base = already_scaled or 1.0
    transform = {**transform, "scale_x": base * vw / oriented_w, "scale_y": base * vh / oriented_h,
                 "view_size": [vw, vh], "version": "tx-transform-1"}
    out = io.BytesIO()
    view.save(out, format="JPEG", quality=90, optimize=True)
    return Page(index=index, asset_index=asset_index, source_page=source_page,
                original_width=original_size[0], original_height=original_size[1],
                view=out.getvalue(), view_width=vw, view_height=vh, transform=transform,
                quality=quality(view, original_long_side=max(original_size) if source_page is None
                                else max(vw, vh)))


def quality(view: Image.Image, original_long_side: int) -> dict:
    """Flags for the student and the reviewer. They never change the image, and they are heuristics, not
    calibrated measurements: a flag means "look at this page more carefully", never "this page is unusable".

      low_resolution  the long side is under MIN_READABLE_SIDE pixels
      may_be_blurry   blurring the page a little more barely changes its edges (SHARPNESS_RATIO): the detail
                      is already gone. Tuned on synthetic pages: sharp ones scored 1.1 to 13, pages blurred by
                      2 pixels or more 1.05 or less (docs/54 section 3)
      too_dark        mean brightness under 70 of 255
      red_marks       more than RED_MARKS_FRACTION of the page is strongly red: usually a teacher's ticks,
                      crosses and scores on marked work. Their marks must never be read as the student's working,
                      so the student checks every line. Measured (v0.22.1) on 180 real exam pages: 0 of 180
                      unmarked pages and 0 of 59 equation photos flagged; about 95% of pages carrying a teacher's
                      red marks flagged. A student who writes in red pen is asked too; that costs one check.
    """
    grey = view.convert("L")
    w, h = grey.size
    inner = grey.crop((int(w * .03), int(h * .03), int(w * .97), int(h * .97))) if w > 40 and h > 40 else grey
    edges = ImageStat.Stat(inner.filter(ImageFilter.FIND_EDGES)).var[0]
    softer = ImageStat.Stat(inner.filter(ImageFilter.GaussianBlur(2)).filter(ImageFilter.FIND_EDGES)).var[0]
    ratio = edges / softer if softer > 1e-6 else 0.0
    mean = ImageStat.Stat(grey).mean[0]
    flags = []
    if original_long_side < MIN_READABLE_SIDE:
        flags.append("low_resolution")
    if ratio < SHARPNESS_RATIO:
        flags.append("may_be_blurry")
    if mean < 70:
        flags.append("too_dark")
    red = red_fraction(view)
    if red > RED_MARKS_FRACTION:
        flags.append("red_marks")
    return {"flags": flags, "sharpness_ratio": round(ratio, 2), "edge_variance": round(edges, 1),
            "mean_brightness": round(mean, 1), "red_fraction": round(red, 5), "heuristic": True}


def red_fraction(view: Image.Image) -> float:
    """Share of strongly red pixels (hue near red, saturated, not dark), on a copy at most 700 px long."""
    small = view.convert("RGB")
    small.thumbnail((700, 700))
    h, s, v = small.convert("HSV").split()
    hue = h.point(lambda x: 255 if x < 11 or x > 244 else 0)
    sat = s.point(lambda x: 255 if x > 110 else 0)
    val = v.point(lambda x: 255 if x > 110 else 0)
    mask = ImageChops.multiply(ImageChops.multiply(hue, sat), val)
    return ImageStat.Stat(mask).mean[0] / 255


# ------------------------------------------------------------------ coordinates
def view_to_original(transform: dict, x: float, y: float) -> tuple[float, float]:
    """A point on the page view, in the original frame (raw image pixels, or PDF points)."""
    ox, oy = x / transform["scale_x"], y / transform["scale_y"]       # oriented original
    if transform.get("frame") != "original_pixels":
        return ox, oy
    w, h = transform["original_size"]
    o = transform.get("orientation", 1)
    # inverse of Pillow's exif_transpose for each EXIF orientation value
    if o == 2:
        return w - ox, oy
    if o == 3:
        return w - ox, h - oy
    if o == 4:
        return ox, h - oy
    if o == 5:
        return oy, ox
    if o == 6:
        return oy, h - ox
    if o == 7:
        return w - oy, h - ox
    if o == 8:
        return w - oy, ox
    return ox, oy


def polygon_to_original(transform: dict, points: list[tuple[float, float]]) -> list[list[float]]:
    return [[round(v, 1) for v in view_to_original(transform, x, y)] for x, y in points]
