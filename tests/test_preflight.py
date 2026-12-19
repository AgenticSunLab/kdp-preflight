"""Generate tiny sample PDFs and assert the checks catch real defects."""
import pymupdf
import pytest

from kdp_preflight.cli import Report, check_cover, check_interior

PT = 72


def make_interior(path, pages=30, margin_in=0.6):
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=8.5 * PT, height=11 * PT)
        m = margin_in * PT
        page.draw_rect(pymupdf.Rect(m, m, 8.5 * PT - m, 11 * PT - m))
        page.insert_text((m + 10, m + 30), "Hello")
    doc.save(path)
    return pymupdf.open(path)


def make_cover(path, pages=30, bleed_art=True, barcode_text=False):
    spine = pages * 0.002252
    w, h = (2 * 8.5 + spine + 0.25) * PT, 11.25 * PT
    doc = pymupdf.open()
    page = doc.new_page(width=w, height=h)
    inset = 0 if bleed_art else 0.3 * PT
    page.draw_rect(pymupdf.Rect(inset, inset, w - inset, h - inset),
                   fill=(0.1, 0.3, 0.9), color=(0.1, 0.3, 0.9))
    # Blank barcode box, bottom-right of back cover.
    back_right = (0.125 + 8.5) * PT
    page.draw_rect(pymupdf.Rect(back_right - 2.25 * PT, h - 1.7 * PT,
                                back_right - 0.25 * PT, h - 0.375 * PT),
                   fill=(1, 1, 1), color=(1, 1, 1))
    if barcode_text:
        page.insert_text((back_right - 2.1 * PT, h - 0.6 * PT), "hidden text")
    doc.save(path)
    return pymupdf.open(path)


def statuses(report):
    return {c.name: c.status for c in report.checks}


def test_good_interior_passes(tmp_path):
    report = Report(interior="x")
    check_interior(report, make_interior(tmp_path / "in.pdf"))
    assert statuses(report)["Interior margins"] == "PASS"
    assert report.worst == "PASS"


def test_tight_margins_fail(tmp_path):
    report = Report(interior="x")
    check_interior(report, make_interior(tmp_path / "in.pdf", margin_in=0.2))
    assert statuses(report)["Interior margins"] == "FAIL"


def test_good_cover_passes(tmp_path):
    report = Report(interior="x", cover="y")
    check_cover(report, make_cover(tmp_path / "cov.pdf"), 30, 8.5, 11.0, "white")
    s = statuses(report)
    assert s["Cover wrap size"] == "PASS"
    assert s["Cover full bleed"] == "PASS"
    assert s["Barcode clearance"] == "PASS"


def test_white_strips_fail_bleed(tmp_path):
    report = Report(interior="x", cover="y")
    check_cover(report, make_cover(tmp_path / "cov.pdf", bleed_art=False),
                30, 8.5, 11.0, "white")
    assert statuses(report)["Cover full bleed"] == "FAIL"


def test_barcode_text_overlap_fails(tmp_path):
    report = Report(interior="x", cover="y")
    check_cover(report, make_cover(tmp_path / "cov.pdf", barcode_text=True),
                30, 8.5, 11.0, "white")
    assert statuses(report)["Barcode clearance"] == "FAIL"


def test_wrong_spine_fails(tmp_path):
    report = Report(interior="x", cover="y")
    check_cover(report, make_cover(tmp_path / "cov.pdf", pages=30),
                200, 8.5, 11.0, "white")  # cover built for 30pp, book is 200pp
    assert statuses(report)["Cover wrap size"] == "FAIL"
