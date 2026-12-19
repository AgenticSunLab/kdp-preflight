# kdp-preflight

<!-- Badges: add real ones once CI/PyPI exist; placeholders kept honest, no fake status. -->
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

**Calculators check your math. This opens your PDF.**

`kdp-preflight` inspects an actual Amazon KDP paperback interior + cover
wrap PDF before you upload — page by page, with exact numbers — and tells
you PASS / WARN / FAIL per check.

It was born from four real defects that nearly shipped in a real book:

1. Cover art at **171 dpi** (KDP minimum: 300) that looked fine on screen.
2. **Margin violations on every activity page** — borders 0.22 in from the
   edge, flagged by the KDP previewer only after upload.
3. A **barcode box overlapping back-cover text**, hiding the end of a
   sentence under where Amazon prints the barcode.
4. **White strips on the cover** — artwork that didn't bleed to the edge.

Every check below exists because one of those happened.

## Quickstart

```sh
pip install git+https://github.com/AgenticSunLab/kdp-preflight
kdp-preflight interior.pdf cover.pdf   # PASS/WARN/FAIL per check, exact numbers
```

Exit `0` = safe to upload, `1` = fix something first, `2` = file/usage
error. Also usable as a Claude skill (`skills/kdp-preflight/SKILL.md`)
or an MCP tool (`mcp/server.py`, stdlib-only `check_book`).

## Install

```sh
pip install git+https://github.com/AgenticSunLab/kdp-preflight
```

(Or clone this repo and run `pip install .` in it. Requires Python 3.9+
and PyMuPDF. Not on PyPI yet.)

## Usage

```sh
kdp-preflight interior.pdf cover.pdf
kdp-preflight interior.pdf                 # interior only
kdp-preflight interior.pdf cover.pdf --paper cream
kdp-preflight interior.pdf cover.pdf --trim 6x9
kdp-preflight interior.pdf cover.pdf --json    # machine-readable
kdp-preflight interior.pdf cover.pdf --strict  # WARN counts as failure
```

Exit codes: `0` pass, `1` fail (or warn with `--strict`), `2` usage error —
so it drops straight into a build script or CI.

## What it checks

**Interior**
- Page count (KDP paperback minimum 24) and odd/even parity
- Uniform trim size on every page
- **Content margins on every non-blank page** (text + vector drawings +
  images): FAIL below KDP minimums (gutter by page count: 0.375 in up to
  150 pages, rising to 0.875 in at 701+; 0.25 in outside/top/bottom),
  WARN below a 0.5 in safe margin. Gutter side
  alternates correctly for right/left-hand pages.
- **Effective image DPI** per placement (pixels ÷ printed size), FAIL
  below 300.

**Cover wrap**
- Wrap dimensions vs. trim + spine (page count × paper thickness:
  white 0.002252 in/page, cream 0.0025) + 0.125 in bleed
- Effective image DPI, FAIL below 300
- **Full-bleed check**: renders the cover and measures white-pixel
  fraction on each edge strip
- **Barcode clearance**: the 2.0 × 1.2 in box at the bottom-right of the
  back cover must be blank and free of overlapping text
- Spine text presence (heuristic; narrow spines reported as info)

## Example output

```
[PASS] Interior page count: 106 pages (KDP paperback minimum is 24)
[PASS] Trim size: 8.5 x 11.0 in on every page
[PASS] Interior margins: 53 non-blank pages; min margins in: gutter 0.517, outside 0.556, top 0.556, bottom 0.500; all >= 0.5 in
[PASS] Interior images: 53 placements, lowest 587 dpi effective
[PASS] Cover wrap size: 17.489 x 11.250 in; spine 0.239 in for 106 pages on white paper
[PASS] Cover images: 2 placements, lowest 371 dpi effective
[PASS] Cover full bleed: white-pixel fraction per edge: left 0.000, right 0.000, top 0.000, bottom 0.000
[PASS] Barcode clearance: barcode box 97% blank, no text overlap
[PASS] Spine text: text found in spine column: 'My First Scissor Skills Book  •  Wiggly Crayon Studio'

Result: PASS
```

And on the same book *before* its margin fix:

```
[FAIL] Interior margins: 53 non-blank pages; min margins in: gutter 0.250, outside 0.236, top 0.250, bottom 0.250; below KDP minimums (gutter 0.375, outside/top/bottom 0.25) on pages [5, 7, 9, 11, ...]

Result: FAIL
```

## FAQ

**Does it modify or upload my files?** No. Read-only, local, no network.

**PASS means Amazon will accept it?** It means the measured specs meet
KDP minimums. The KDP previewer is still the final word — eyeball it once.

**Why WARN instead of PASS?** Legal but risky: margins above KDP minimum
but under a 0.5 in safe margin, a not-quite-blank barcode box, or no
spine text detected. Your call; `--strict` makes WARN fail in CI.

**My artwork intentionally bleeds to the edge. Why margin FAIL?**
Content touching the edge reads as a margin violation by design — if
it's intentional bleed, confirm and move on; if it isn't, it just saved
you a rejection.

**Hardcover / ebook / color interior?** Paperback only for now;
contributions welcome.

**Is it on PyPI?** Not yet — install from git (above).

## Honest limits

- Margin detection uses content bounding boxes; full-page background fills
  are ignored, but a decorative element intentionally bleeding off-page
  will read as a margin violation. That's usually what you want to know.
- Spine-text and barcode checks are heuristics, not a substitute for
  eyeballing the KDP previewer once.
- Paperback only for now. Hardcover, color-interior specs, and more trim
  presets are welcome contributions — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE). Built by
[Agentic Sun Lab](https://agenticsunlab.com).

## Use as a Claude plugin

On Claude Code 2.1.275 or later:

```
/plugin install kdp-preflight --marketplace AgenticSunLab/kdp-preflight
```

The plugin bundles the `kdp-preflight` skill and a local MCP server (`mcp/server.py`, stdio, stdlib only). The server needs PyMuPDF: `pip install pymupdf`.

## Privacy

kdp-preflight runs entirely on your machine. It reads only the PDF paths you give it, never modifies them, makes no network requests, and collects, stores or transmits no data. Full policy: this section of the README.

## Support

Questions, bug reports and feature requests: https://github.com/AgenticSunLab/kdp-preflight/issues

