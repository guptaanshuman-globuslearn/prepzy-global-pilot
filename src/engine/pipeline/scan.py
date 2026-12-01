"""Turns a phone photo into a clean "scan" before reading, and scores photo quality.

Uses OpenCV (opencv-python-headless, Apache 2.0):
- finds the page (largest four-cornered shape) and flattens it with a perspective warp;
- removes shadows and uneven light by dividing out the blurred background;
- evens out contrast (CLAHE), which helps both OCR engines and vision models on faint pencil.

Every step is conservative: if the page cannot be found reliably, the photo is only cleaned,
never cropped. If OpenCV is not installed, photos pass through unchanged.

quality() gives instant feedback before any AI cost: blurry, too dark, glare, too small.
"""

from __future__ import annotations

import io
from dataclasses import asdict, dataclass, field

from PIL import Image

try:  # optional dependency: the app still works without it
    import cv2
    import numpy as np

    AVAILABLE = True
except ImportError:  # pragma: no cover
    AVAILABLE = False

MIN_PAGE_AREA = 0.25      # the page must cover at least a quarter of the photo to be cropped
BLUR_THRESHOLD = 60.0     # variance of the Laplacian on a 1000 px wide copy
DARK_THRESHOLD = 70
GLARE_SHARE = 0.08


@dataclass
class PhotoQuality:
    ok: bool
    blur_score: float
    brightness: float
    glare_share: float
    width: int
    height: int
    issues: list[str] = field(default_factory=list)
    tips: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def _to_cv(image: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)


def _to_pil(array: np.ndarray) -> Image.Image:
    if array.ndim == 2:
        return Image.fromarray(array)
    return Image.fromarray(cv2.cvtColor(array, cv2.COLOR_BGR2RGB))


def quality(image: Image.Image) -> PhotoQuality:
    width, height = image.size
    if not AVAILABLE:
        return PhotoQuality(ok=True, blur_score=0, brightness=0, glare_share=0,
                            width=width, height=height)
    gray = cv2.cvtColor(_to_cv(image), cv2.COLOR_BGR2GRAY)
    scale = 1000 / max(gray.shape)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) \
        if scale < 1 else gray
    blur = float(cv2.Laplacian(small, cv2.CV_64F).var())
    brightness = float(small.mean())
    glare = float((small > 250).mean())
    issues, tips = [], []
    if blur < BLUR_THRESHOLD:
        issues.append("blurry")
        tips.append("Hold the phone steady and tap the screen to focus on the writing.")
    if brightness < DARK_THRESHOLD:
        issues.append("too_dark")
        tips.append("Move to brighter light, or switch on a lamp.")
    if glare > GLARE_SHARE:
        issues.append("glare")
        tips.append("Tilt the page slightly to remove the shiny patch.")
    if min(width, height) < 600:
        issues.append("too_small")
        tips.append("Move closer so the working fills the screen.")
    return PhotoQuality(ok=not issues, blur_score=round(blur, 1), brightness=round(brightness, 1),
                        glare_share=round(glare, 3), width=width, height=height,
                        issues=issues, tips=tips)


def _order_corners(points: np.ndarray) -> np.ndarray:
    points = points.reshape(4, 2).astype("float32")
    sums, diffs = points.sum(axis=1), np.diff(points, axis=1).ravel()
    return np.array([points[np.argmin(sums)], points[np.argmin(diffs)],
                     points[np.argmax(sums)], points[np.argmax(diffs)]], dtype="float32")


def find_page(bgr: np.ndarray) -> np.ndarray | None:
    """Corners of the page, or None when there is no clear four-cornered page."""
    height, width = bgr.shape[:2]
    scale = 800 / max(height, width)
    small = cv2.resize(bgr, None, fx=scale, fy=scale) if scale < 1 else bgr.copy()
    scale = min(scale, 1.0)
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    edges = cv2.dilate(cv2.Canny(gray, 50, 150), np.ones((3, 3), np.uint8), iterations=2)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    area = small.shape[0] * small.shape[1]
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        approx = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        if len(approx) == 4 and cv2.isContourConvex(approx) and \
                cv2.contourArea(approx) >= MIN_PAGE_AREA * area:
            corners = _order_corners(approx) / scale
            side = np.linalg.norm(corners[1] - corners[0]), np.linalg.norm(corners[3] - corners[0])
            if min(side) > 0 and 0.3 < side[0] / side[1] < 3.0:  # a sheet, not a sliver
                return corners
    return None


def _flatten(bgr: np.ndarray, corners: np.ndarray) -> np.ndarray:
    top_left, top_right, bottom_right, bottom_left = corners
    width = int(max(np.linalg.norm(top_right - top_left),
                    np.linalg.norm(bottom_right - bottom_left)))
    height = int(max(np.linalg.norm(bottom_left - top_left),
                     np.linalg.norm(bottom_right - top_right)))
    target = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
                      dtype="float32")
    matrix = cv2.getPerspectiveTransform(corners, target)
    return cv2.warpPerspective(bgr, matrix, (width, height), flags=cv2.INTER_CUBIC)


# 1.0.22: the paper's background (light and shadow) is smooth, so it is estimated on a copy
# a quarter the size and scaled back up: about 3x less time per page, the same decisions and
# near-identical output on real student photos (docs/PERFORMANCE.md, equivalence check).
FAST_BACKGROUND = True
_SHRINK = 4


def _background(plane: np.ndarray, close: int, median: int) -> np.ndarray:
    """The page without its writing: a closing (removes dark strokes) and a median blur."""
    height, width = plane.shape[:2]
    if not FAST_BACKGROUND or min(height, width) < 200 * _SHRINK:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close, close))
        return cv2.medianBlur(cv2.morphologyEx(plane, cv2.MORPH_CLOSE, kernel), median)
    small = cv2.resize(plane, (width // _SHRINK, height // _SHRINK),
                       interpolation=cv2.INTER_AREA)
    k, m = max(3, (close // _SHRINK) | 1), max(3, (median // _SHRINK) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    background = cv2.medianBlur(cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel), m)
    return cv2.resize(background, (width, height), interpolation=cv2.INTER_LINEAR)


def _even_light(bgr: np.ndarray) -> np.ndarray:
    """Divide out the background (shadows, uneven light), then even out contrast (CLAHE)."""
    planes = []
    for plane in cv2.split(bgr):
        background = _background(plane, 31, 21)
        planes.append(cv2.divide(plane, background, scale=255))
    flattened = cv2.merge(planes)
    lab = cv2.cvtColor(flattened, cv2.COLOR_BGR2LAB)
    lightness, a, b = cv2.split(lab)
    lightness = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(lightness)
    return cv2.cvtColor(cv2.merge((lightness, a, b)), cv2.COLOR_LAB2BGR)


UNEVEN_LIGHT = 18.0      # spread of background brightness (0-255) that calls for shadow removal
FAINT_INK = 70.0         # ink-to-paper contrast below which pencil is "faint"
SMALL_SIDE = 800         # pages smaller than this (px, short side) are upscaled for the reader


@dataclass
class PageDiagnosis:
    page_found: bool
    uneven_light: float
    ink_contrast: float
    short_side: int
    steps: list[str] = field(default_factory=list)


def diagnose(bgr: np.ndarray) -> tuple[float, float]:
    """(how uneven the lighting is, how strong the ink is against the paper)."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    background = _background(gray, 31, 31)
    levels = np.asarray(background, dtype=np.float64)
    uneven = float(np.percentile(levels, 95) - np.percentile(levels, 5)) / 2
    # Ink strength: how much darker the strongest strokes are than the paper around them.
    # Writing covers well under 1% of a page, so a whole-page percentile would only see paper.
    darker = background.astype(np.int16) - gray.astype(np.int16)
    return uneven, float(np.percentile(darker, 99.8))


def _boost_faint_ink(bgr: np.ndarray) -> np.ndarray:
    """Darken faint pencil strokes without touching the paper: stretch contrast below the paper
    level, then sharpen lightly (unsharp mask)."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    paper = float(np.percentile(gray, 90))
    darkest = float(np.percentile(gray, 0.05))
    span = max(paper - darkest, 1.0)
    stretched = np.clip((gray - darkest) / span * 255.0, 0, 255)
    blurred = cv2.GaussianBlur(stretched, (0, 0), 1.2)
    sharp = cv2.addWeighted(stretched, 1.5, blurred, -0.5, 0)
    return cv2.cvtColor(np.clip(sharp, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


def enhance_adaptive(image: Image.Image) -> tuple[Image.Image, PageDiagnosis]:
    """Only the clean-up a page needs. Clean, well-lit photos are left as they are (heavy
    processing can hurt modern readers); shadows, faint pencil and small photos each get their
    own fix. The steps applied are recorded so the benchmark can compare recipes."""
    if not AVAILABLE:
        return image, PageDiagnosis(False, 0.0, 255.0, min(image.size))
    bgr = _to_cv(image)
    corners = find_page(bgr)
    if corners is not None:
        bgr = _flatten(bgr, corners)
    uneven, contrast = diagnose(bgr)
    diagnosis = PageDiagnosis(page_found=corners is not None, uneven_light=round(uneven, 1),
                              ink_contrast=round(contrast, 1), short_side=min(bgr.shape[:2]))
    if corners is not None:
        diagnosis.steps.append("flattened page")
    if uneven > UNEVEN_LIGHT:
        bgr = _even_light(bgr)
        diagnosis.steps.append("removed shadows")
        uneven, contrast = diagnose(bgr)
    if contrast < FAINT_INK:
        bgr = _boost_faint_ink(bgr)
        diagnosis.steps.append("strengthened faint writing")
    if min(bgr.shape[:2]) < SMALL_SIDE:
        factor = SMALL_SIDE / min(bgr.shape[:2])
        bgr = cv2.resize(bgr, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
        diagnosis.steps.append("upscaled small photo")
    return _to_pil(bgr), diagnosis


def enhance(image: Image.Image) -> tuple[Image.Image, bool]:
    """Adaptive clean-up (see enhance_adaptive); returns (image, whether a page was found)."""
    cleaned, diagnosis = enhance_adaptive(image)
    return cleaned, diagnosis.page_found


def quality_from_bytes(data: bytes, *, max_pixels: int = 25_000_000,
                       max_side_px: int = 2000) -> PhotoQuality:
    """Safely inspect an uploaded image without trusting MIME metadata or decoding huge images."""
    import warnings

    from PIL import ImageOps, UnidentifiedImageError

    if not data:
        raise ValueError("empty image upload")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as raw:
                if raw.format not in {"JPEG", "PNG", "WEBP", "HEIF", "HEIC"}:
                    raise ValueError("unsupported image format")
                width, height = raw.size
                if width < 1 or height < 1 or width * height > max_pixels:
                    raise ValueError("image dimensions exceed permitted limit")
                raw.verify()
            with Image.open(io.BytesIO(data)) as raw:
                image = ImageOps.exif_transpose(raw).convert("RGB")
                image.thumbnail((max_side_px, max_side_px), Image.Resampling.LANCZOS)
                return quality(image)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise ValueError("invalid or unsafe image upload") from exc
