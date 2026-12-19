"""kdp-preflight: inspect an actual KDP paperback interior + cover PDF.

Born from four real defects that nearly shipped in a real book:
171 dpi cover art, margin violations on every page, a barcode box
overlapping back-cover text, and white strips on a non-bleed cover.
Calculators check your math; this opens your PDF.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, dataclass, field

import pymupdf

PT = 72.0  # points per inch
BLEED = 0.125
PAPER_THICKNESS = {"white": 0.002252, "cream": 0.0025}  # inches per page
OUTSIDE_MIN = 0.25
SAFE_MARGIN = 0.5
MIN_DPI = 300
__version__ = "0.3.0"


def gutter_min(pages: int) -> float:
    """KDP's minimum inside (gutter) margin, which grows with page count."""
    if pages <= 150:
        return 0.375
    if pages <= 300:
        return 0.5
    if pages <= 500:
        return 0.625
    if pages <= 700:
        return 0.75
    return 0.875


@dataclass
class Check:
    name: str
    status: str  # PASS | WARN | FAIL | INFO
    detail: str


@dataclass
class Report:
    interior: str
    cover: str | None = None
    checks: list[Check] = field(default_factory=list)

    def add(self, name: str, status: str, detail: str) -> None:
        self.checks.append(Check(name, status, detail))

    @property
    def worst(self) -> str:
        order = {"PASS": 0, "INFO": 0, "WARN": 1, "FAIL": 2}
        return max((c.status for c in self.checks), key=lambda s: order[s], default="PASS")


def _page_content_bbox(page: "pymupdf.Page"):
    """Union bbox of text, vector drawings, and images on a page."""
    rect = None
    for block in page.get_text("blocks"):
        r = pymupdf.Rect(block[:4])
        if not r.is_empty:
            rect = r if rect is None else rect | r
    for drawing in page.get_drawings():
        r = drawing["rect"]
        # Ignore full-page background fills.
        if r.width >= page.rect.width - 1 and r.height >= page.rect.height - 1:
            continue
        if not r.is_empty:
            rect = r if rect is None else rect | r
    for img in page.get_images(full=True):
        for r in page.get_image_rects(img[0]):
            if r.width >= page.rect.width - 1 and r.height >= page.rect.height - 1:
                continue
            if not r.is_empty:
                rect = r if rect is None else rect | r
    return rect


def check_interior(report: Report, doc: "pymupdf.Document") -> tuple[float, float]:
    pages = doc.page_count
    report.add("Interior page count", "PASS" if pages >= 24 else "FAIL",
               f"{pages} pages (KDP paperback minimum is 24)")
    if pages % 2:
        report.add("Interior parity", "WARN", f"{pages} pages is odd; KDP adds a blank page")

    sizes = {(round(p.rect.width / PT, 3), round(p.rect.height / PT, 3)) for p in doc}
    trim_w, trim_h = next(iter(sizes))
    if len(sizes) == 1:
        report.add("Trim size", "PASS", f"{trim_w} x {trim_h} in on every page")
    else:
        report.add("Trim size", "FAIL", f"mixed page sizes: {sorted(sizes)}")

    # Margins: odd pages (1-indexed) are right-hand, gutter on the left.
    gutter_floor = gutter_min(pages)
    mins = {"gutter": 99.0, "outside": 99.0, "top": 99.0, "bottom": 99.0}
    violations, warnings, checked = [], [], 0
    for i, page in enumerate(doc):
        bbox = _page_content_bbox(page)
        if bbox is None:
            continue  # blank page
        checked += 1
        left, right = bbox.x0 / PT, (page.rect.width - bbox.x1) / PT
        top, bottom = bbox.y0 / PT, (page.rect.height - bbox.y1) / PT
        gutter, outside = (left, right) if i % 2 == 0 else (right, left)
        for key, val in (("gutter", gutter), ("outside", outside),
                         ("top", top), ("bottom", bottom)):
            mins[key] = min(mins[key], val)
        if gutter < gutter_floor or outside < OUTSIDE_MIN or top < OUTSIDE_MIN or bottom < OUTSIDE_MIN:
            violations.append(i + 1)
        elif min(gutter, outside, top, bottom) < SAFE_MARGIN:
            warnings.append(i + 1)
    detail = (f"{checked} non-blank pages; min margins in: gutter {mins['gutter']:.3f}, "
              f"outside {mins['outside']:.3f}, top {mins['top']:.3f}, bottom {mins['bottom']:.3f}")
    if violations:
        report.add("Interior margins", "FAIL",
                   f"{detail}; below KDP minimums for {pages} pages (gutter {gutter_floor}, outside/top/bottom "
                   f"{OUTSIDE_MIN}) on pages {violations[:12]}{'...' if len(violations) > 12 else ''}")
    elif warnings:
        report.add("Interior margins", "WARN",
                   f"{detail}; {len(warnings)} pages under the {SAFE_MARGIN} in safe margin")
    else:
        report.add("Interior margins", "PASS", f"{detail}; all >= {SAFE_MARGIN} in")

    _check_images(report, doc, "Interior images")
    return trim_w, trim_h


def _check_images(report: Report, doc: "pymupdf.Document", name: str) -> None:
    worst, count, low = None, 0, []
    for pno, page in enumerate(doc):
        for img in page.get_images(full=True):
            xref = img[0]
            try:
                info = doc.extract_image(xref)
            except Exception:
                continue
            for r in page.get_image_rects(xref):
                if r.width <= 0 or r.height <= 0:
                    continue
                count += 1
                dpi = min(info["width"] / (r.width / PT), info["height"] / (r.height / PT))
                worst = dpi if worst is None else min(worst, dpi)
                if dpi < MIN_DPI:
                    low.append((pno + 1, round(dpi)))
    if count == 0:
        report.add(name, "INFO", "no raster images (fully vector)")
    elif low:
        report.add(name, "FAIL",
                   f"{count} placements, lowest {worst:.0f} dpi effective; below {MIN_DPI} dpi "
                   f"on pages {sorted(set(p for p, _ in low))[:12]}")
    else:
        report.add(name, "PASS", f"{count} placements, lowest {worst:.0f} dpi effective")


def _white_fraction(pix: "pymupdf.Pixmap", x0: int, y0: int, x1: int, y1: int) -> float:
    white = total = 0
    step = 2
    for y in range(max(0, y0), min(pix.height, y1), step):
        for x in range(max(0, x0), min(pix.width, x1), step):
            r, g, b = pix.pixel(x, y)[:3]
            total += 1
            if r > 245 and g > 245 and b > 245:
                white += 1
    return white / total if total else 0.0


def check_cover(report: Report, doc: "pymupdf.Document", pages: int,
                trim_w: float, trim_h: float, paper: str) -> None:
    if doc.page_count != 1:
        report.add("Cover pages", "FAIL", f"cover PDF has {doc.page_count} pages, expected 1 wrap")
        return
    page = doc[0]
    w, h = page.rect.width / PT, page.rect.height / PT
    spine = pages * PAPER_THICKNESS[paper]
    exp_w = 2 * trim_w + spine + 2 * BLEED
    exp_h = trim_h + 2 * BLEED
    tol = 0.02
    if abs(w - exp_w) <= tol and abs(h - exp_h) <= tol:
        report.add("Cover wrap size", "PASS",
                   f"{w:.3f} x {h:.3f} in; spine {spine:.3f} in for {pages} pages on {paper} paper")
    else:
        report.add("Cover wrap size", "FAIL",
                   f"{w:.3f} x {h:.3f} in, expected {exp_w:.3f} x {exp_h:.3f} in "
                   f"(spine {spine:.3f} in for {pages} pages on {paper} paper, "
                   f"trim {trim_w} x {trim_h}, bleed {BLEED})")

    _check_images(report, doc, "Cover images")

    # Full-bleed: render and inspect the outermost edge strips.
    pix = page.get_pixmap(dpi=100)
    edge = max(2, int(0.03 * 100))
    strips = {
        "left": _white_fraction(pix, 0, 0, edge, pix.height),
        "right": _white_fraction(pix, pix.width - edge, 0, pix.width, pix.height),
        "top": _white_fraction(pix, 0, 0, pix.width, edge),
        "bottom": _white_fraction(pix, 0, pix.height - edge, pix.width, pix.height),
    }
    worst_edge, worst_frac = max(strips.items(), key=lambda kv: kv[1])
    detail = ", ".join(f"{k} {v:.3f}" for k, v in strips.items())
    if worst_frac > 0.5:
        report.add("Cover full bleed", "FAIL",
                   f"white edge strips ({detail}); artwork does not reach the {worst_edge} edge")
    elif worst_frac > 0.05:
        report.add("Cover full bleed", "WARN", f"mostly-white edge strips ({detail})")
    else:
        report.add("Cover full bleed", "PASS", f"white-pixel fraction per edge: {detail}")

    # Barcode box: 2.0 x 1.2 in, bottom-right of the BACK cover (left panel),
    # 0.25 in inside the trim edges. KDP overlays the barcode there.
    back_right = (BLEED + trim_w) * PT
    box = pymupdf.Rect(back_right - (0.25 + 2.0) * PT, page.rect.height - (BLEED + 0.25 + 1.2) * PT,
                       back_right - 0.25 * PT, page.rect.height - (BLEED + 0.25) * PT)
    overlap = [b[4].strip()[:40] for b in page.get_text("blocks")
               if pymupdf.Rect(b[:4]).intersects(box) and b[4].strip()]
    scale = 100 / PT
    blank = _white_fraction(pix, int(box.x0 * scale), int(box.y0 * scale),
                            int(box.x1 * scale), int(box.y1 * scale))
    if overlap:
        report.add("Barcode clearance", "FAIL",
                   f"back-cover text overlaps the barcode box: {overlap}")
    elif blank < 0.8:
        report.add("Barcode clearance", "WARN",
                   f"barcode box is only {blank:.0%} blank; KDP needs a clear 2.0 x 1.2 in area")
    else:
        report.add("Barcode clearance", "PASS",
                   f"barcode box {blank:.0%} blank, no text overlap")

    # Spine text heuristic: any text block intersecting the spine column.
    spine_x0 = (BLEED + trim_w) * PT
    spine_rect = pymupdf.Rect(spine_x0, 0, spine_x0 + spine * PT, page.rect.height)
    spine_text = [b[4].strip() for b in page.get_text("blocks")
                  if pymupdf.Rect(b[:4]).intersects(spine_rect) and b[4].strip()]
    if spine < 0.15:
        report.add("Spine text", "INFO",
                   f"spine {spine:.3f} in is too narrow for spine text (KDP needs ~0.15+ in)")
    elif spine_text:
        report.add("Spine text", "PASS", f"text found in spine column: {spine_text[0][:60]!r}")
    else:
        report.add("Spine text", "WARN",
                   "no text detected in spine column; verify manually in the previewer")


class PreflightError(Exception):
    """User-facing error: message is safe to print, no traceback."""

def _open_pdf(path: str, label: str) -> "pymupdf.Document":
    if not os.path.exists(path):
        raise PreflightError(f"{label} file not found: {path}\nCheck the path and try again.")
    if os.path.isdir(path):
        raise PreflightError(f"{label} path is a folder, not a PDF: {path}")
    if os.path.getsize(path) == 0:
        raise PreflightError(f"{label} file is empty (0 bytes): {path}")
    try:
        with open(path, "rb") as fh:
            header = fh.read(1024)
    except OSError as e:
        raise PreflightError(f"cannot read {label} file {path}: {e.strerror or e}")
    if b"%PDF-" not in header:
        raise PreflightError(f"{label} file is not a PDF (no %PDF header): {path}")
    try:
        doc = pymupdf.open(path)
    except Exception:
        raise PreflightError(f"{label} PDF is corrupt or unreadable: {path}\nRe-export it from your layout tool and try again.")
    if doc.needs_pass:
        doc.close()
        raise PreflightError(f"{label} PDF is password-protected: {path}\nRemove the password (KDP rejects encrypted files) and try again.")
    if doc.page_count == 0:
        doc.close()
        raise PreflightError(f"{label} PDF has no pages: {path}")
    return doc

def _parse_trim(trim: str | None) -> tuple[float, float] | None:
    if not trim:
        return None
    try:
        w, h = (float(v) for v in trim.lower().replace("in", "").split("x"))
        if w <= 0 or h <= 0:
            raise ValueError
        return w, h
    except ValueError:
        raise PreflightError(f"--trim must look like 8.5x11 (inches), got: {trim!r}")

def run_preflight(interior_path: str, cover_path: str | None = None,
                  paper: str = "white", trim: str | None = None) -> Report:
    """Run all checks; raises PreflightError with a friendly message."""
    if paper not in PAPER_THICKNESS:
        raise PreflightError(f"paper must be one of {sorted(PAPER_THICKNESS)}, got: {paper!r}")
    parsed_trim = _parse_trim(trim)
    interior = _open_pdf(interior_path, "interior")
    try:
        report = Report(interior=interior_path, cover=cover_path)
        trim_w, trim_h = check_interior(report, interior)
        if parsed_trim:
            trim_w, trim_h = parsed_trim
        if cover_path:
            cover = _open_pdf(cover_path, "cover")
            try:
                check_cover(report, cover, interior.page_count, trim_w, trim_h, paper)
            finally:
                cover.close()
        return report
    finally:
        interior.close()

def report_to_dict(report: Report) -> dict:
    return {"interior": report.interior, "cover": report.cover,
            "result": report.worst,
            "checks": [asdict(c) for c in report.checks]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="kdp-preflight",
        description="Preflight a KDP paperback interior + cover wrap PDF before upload.",
        epilog="Exit codes: 0 = PASS (WARN allowed unless --strict), 1 = FAIL (or WARN with --strict), 2 = usage/file error.")
    ap.add_argument("interior", help="interior PDF")
    ap.add_argument("cover", nargs="?", help="cover wrap PDF (optional)")
    ap.add_argument("--paper", choices=sorted(PAPER_THICKNESS), default="white")
    ap.add_argument("--trim", help="trim size WxH in inches, e.g. 8.5x11 (default: from interior)")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    ap.add_argument("--strict", action="store_true", help="treat WARN as failure")
    ap.add_argument("--version", action="version", version=f"kdp-preflight {__version__}")
    args = ap.parse_args(argv)
    try:
        report = run_preflight(args.interior, args.cover, paper=args.paper, trim=args.trim)
    except PreflightError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # never show a traceback to the user
        print(f"error: could not preflight these files ({type(e).__name__}: {e})", file=sys.stderr)
        print("If the PDFs open normally elsewhere, please file an issue with this message.", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report_to_dict(report), indent=2))
    else:
        icons = {"PASS": "PASS", "WARN": "WARN", "FAIL": "FAIL", "INFO": "INFO"}
        for c in report.checks:
            print(f"[{icons[c.status]}] {c.name}: {c.detail}")
        print(f"\nResult: {report.worst}")
    if report.worst == "FAIL" or (args.strict and report.worst == "WARN"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
