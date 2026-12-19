# KDP Preflight (Claude plugin)

Check your KDP paperback PDF before Amazon rejects it. This plugin gives
Claude a skill that runs the open-source `kdp-preflight` checker on your
interior and cover PDFs and explains each PASS, WARN or FAIL: per-page margins,
effective image DPI, spine width against the cover wrap, full-bleed white edges
and barcode clearance.

Install the checker first (see the package manager's own instructions for pip):
`pip install git+https://github.com/AgenticSunLab/kdp-preflight`

## Privacy

kdp-preflight runs entirely on your machine. It reads only the PDF paths you
give it, never modifies them, makes no network requests, and collects, stores
or transmits no data.

## Support

Questions and bug reports: https://github.com/AgenticSunLab/kdp-preflight/issues

Source and full documentation: https://github.com/AgenticSunLab/kdp-preflight
