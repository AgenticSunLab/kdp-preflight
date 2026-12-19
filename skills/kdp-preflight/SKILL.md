---
name: kdp-preflight
description: Preflight an Amazon KDP paperback interior + cover wrap PDF before upload — per-page margins vs KDP minimums, effective image DPI, spine/wrap size, full-bleed edges, barcode clearance, spine text. Use when a user is about to upload a paperback to KDP, asks whether a book PDF is print-ready, hits KDP previewer margin/DPI errors, or wants a cover checked. Read-only; never modifies the PDFs.
---

# kdp-preflight

Calculators check the math. This opens the actual PDF, page by page,
and reports PASS / WARN / FAIL with exact numbers. It exists because
four real defects nearly shipped in a real book: 171 dpi cover art,
margin violations on every page, a barcode box overlapping back-cover
text, and white strips on a non-bleed cover.

## When to use

- User is about to upload a paperback interior/cover to Amazon KDP.
- User asks "is this print-ready?", "will KDP accept this?", or reports
  KDP previewer errors about margins, DPI, or cover size.
- After generating or editing book PDFs, before declaring them ready.
- Not for: ebooks/Kindle (no margins/spine), hardcover (different
  specs, not yet supported), or judging design quality.

## How to run

Install once (Python 3.9+, pulls PyMuPDF; not on PyPI yet):

```sh
pip install git+https://github.com/AgenticSunLab/kdp-preflight
```

Then:

```sh
kdp-preflight interior.pdf cover.pdf            # full check
kdp-preflight interior.pdf                      # interior only
kdp-preflight interior.pdf cover.pdf --paper cream
kdp-preflight interior.pdf cover.pdf --trim 6x9 # if trim isn't in the PDF
kdp-preflight interior.pdf cover.pdf --json     # machine-readable
kdp-preflight interior.pdf cover.pdf --strict   # WARN counts as failure
```

If an MCP host has the bundled server (`mcp/server.py`) configured,
call its `check_book` tool with `interior_path` (required) and
optional `cover_path`, `paper`, `trim` instead — same checks, same
report shape as `--json`.

Exit codes: `0` PASS (WARN allowed unless `--strict`), `1` FAIL (or
WARN with `--strict`), `2` usage/file error (missing, corrupt,
password-protected, or non-PDF file — message says which).

## Interpreting the report

- **PASS** — meets KDP minimums and the 0.5 in safe margin. Safe to
  upload; still eyeball the KDP previewer once.
- **WARN** — legal but risky: margins between KDP minimum and 0.5 in,
  mostly-white cover edges, barcode box under 80% blank, or no spine
  text detected. Tell the user exactly which and let them decide;
  don't silently call it ready.
- **FAIL** — KDP will likely flag or reject it: margins below minimum
  (gutter minimum grows with page count: 0.375 in ≤150 pp up to
  0.875 in at 701+), images under 300 dpi effective, wrong wrap size,
  white edge strips, or text under the barcode box. Report the exact
  pages/numbers from the output and fix the source, then re-run.
- **INFO** — not applicable (e.g. fully vector interior, spine too
  narrow for text). Not a problem.

Quote the tool's numbers; don't paraphrase them into vaguer claims.
If it FAILs, name the failing check and the measured value.

## Guardrails

- Read-only: the tool never modifies, uploads, or publishes anything.
  Publishing to KDP is always the user's own click.
- Never claim a book is "ready" from visual inspection alone — run
  the check on the exact files that will be uploaded.
- Spine-text and barcode checks are heuristics; the KDP previewer is
  the final word. Say so when reporting PASS.
- Intentional bleed artwork touching the edge will read as a margin
  violation — that's the tool doing its job; confirm intent with the
  user rather than dismissing it.
- If files are missing/corrupt/encrypted, relay the friendly error
  verbatim; don't invent a cause.
