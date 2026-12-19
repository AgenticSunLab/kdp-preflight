"""Generate tiny sample PDFs and assert the checks catch real defects."""
import pymupdf
import pytest

from kdp_preflight.cli import Report, check_cover, check_interior, gutter_min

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


def test_gutter_minimum_grows_with_page_count(tmp_path):
    assert [gutter_min(p) for p in (24, 150, 151, 300, 301, 500, 501, 700, 701)] == [
        0.375, 0.375, 0.5, 0.5, 0.625, 0.625, 0.75, 0.75, 0.875]
    # 0.45 in margins are legal at 30 pages but below the 0.5 in gutter
    # minimum for a 200-page book.
    report = Report(interior="x")
    check_interior(report, make_interior(tmp_path / "thick.pdf", pages=200, margin_in=0.45))
    assert statuses(report)["Interior margins"] == "FAIL"


# --- v0.2.0: friendly errors, CLI contract, MCP server -------------------
import json
import subprocess
import sys
from pathlib import Path

from kdp_preflight.cli import PreflightError, main, run_preflight

ROOT = Path(__file__).resolve().parent.parent


def test_missing_file_friendly(tmp_path):
    with pytest.raises(PreflightError, match="not found"):
        run_preflight(str(tmp_path / "nope.pdf"))


def test_non_pdf_friendly(tmp_path):
    p = tmp_path / "fake.pdf"; p.write_text("hello, not a pdf")
    with pytest.raises(PreflightError, match="not a PDF"):
        run_preflight(str(p))


def test_empty_and_corrupt_friendly(tmp_path):
    p = tmp_path / "empty.pdf"; p.write_bytes(b"")
    with pytest.raises(PreflightError, match="empty"):
        run_preflight(str(p))
    p.write_bytes(b"%PDF-1.4 garbage not really a pdf" * 10)
    with pytest.raises(PreflightError, match="corrupt|no pages"):
        run_preflight(str(p))


def test_bad_trim_and_paper_friendly(tmp_path):
    make_interior(tmp_path / "in.pdf")
    with pytest.raises(PreflightError, match="--trim"):
        run_preflight(str(tmp_path / "in.pdf"), trim="banana")
    with pytest.raises(PreflightError, match="paper"):
        run_preflight(str(tmp_path / "in.pdf"), paper="glossy")


def test_cli_exit_codes_and_no_traceback(tmp_path, capsys):
    make_interior(tmp_path / "in.pdf")
    make_interior(tmp_path / "bad.pdf", margin_in=0.2)
    assert main([str(tmp_path / "in.pdf")]) == 0
    assert main([str(tmp_path / "bad.pdf")]) == 1
    assert main([str(tmp_path / "missing.pdf")]) == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err and "not found" in err


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert "0.3.0" in capsys.readouterr().out


def test_cli_json_shape(tmp_path, capsys):
    make_interior(tmp_path / "in.pdf")
    assert main([str(tmp_path / "in.pdf"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["result"] == "PASS"
    assert {c["status"] for c in data["checks"]} <= {"PASS", "WARN", "FAIL", "INFO"}


def _mcp(messages):
    proc = subprocess.run(
        [sys.executable, str(ROOT / "mcp" / "server.py")],
        input="\n".join(json.dumps(m) for m in messages),
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return [json.loads(l) for l in proc.stdout.splitlines() if l.strip()]


def test_mcp_handshake_and_tool_call(tmp_path):
    make_interior(tmp_path / "in.pdf")
    replies = _mcp([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "check_book",
                    "arguments": {"interior_path": str(tmp_path / "in.pdf")}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
         "params": {"name": "check_book",
                    "arguments": {"interior_path": str(tmp_path / "missing.pdf")}}},
        {"jsonrpc": "2.0", "id": 5, "method": "bogus/method"},
    ])
    by_id = {r["id"]: r for r in replies}
    assert by_id[1]["result"]["serverInfo"]["name"] == "kdp-preflight"
    assert by_id[2]["result"]["tools"][0]["name"] == "check_book"
    payload = json.loads(by_id[3]["result"]["content"][0]["text"])
    assert payload["result"] == "PASS" and by_id[3]["result"]["isError"] is False
    assert by_id[4]["result"]["isError"] is True
    assert "not found" in by_id[4]["result"]["content"][0]["text"]
    assert by_id[5]["error"]["code"] == -32601
