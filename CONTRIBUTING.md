# Contributing

Issues and PRs welcome — especially from people who got burned by a KDP
previewer error this tool didn't catch.

## Good first issues

- Hardcover cover specs (different bleed/wrap math)
- Trim-size presets (`--trim 6x9` is supported; named presets would help)
- Color-interior paper thickness options
- HTML report output (`--html`)
- More broken-sample PDFs for the test suite

## Dev setup

```sh
python3 -m venv .venv && .venv/bin/pip install -e . pytest
.venv/bin/python -m pytest tests/
```

## Ground rules

- Every check must run on the real PDF — no calculator-only features.
- New checks need a test with a generated sample PDF (see `tests/`).
- Keep the CLI dependency-light: PyMuPDF is the only runtime dependency.
