# Changelog

## 0.3.0
- Anthropic Directory plugin bundle packaging: `.claude-plugin/plugin.json`
  and `marketplace.json`, icon, privacy and support sections. Skill moved
  to `plugin/skills/kdp-preflight/` (plugin lives in `plugin/` because the directory rejects repos with other files at the plugin root).
- Skill-only bundle: the local MCP server (`mcp/server.py`, `.mcp.json`)
  is removed because the directory accepts local MCP servers only from
  Verified organizations. It remains available in the v0.2.0 release.
- Tests 15 → 14 (MCP handshake test removed with the server).
- No change to the checker itself.

## 0.2.0 — 2026-12-19
- Claude skill wrapper: `skills/kdp-preflight/SKILL.md` (when to use,
  how to run, interpreting PASS/WARN/FAIL, guardrails).
- MCP server: `mcp/server.py` — stdlib-only JSON-RPC 2.0 over stdio
  exposing a `check_book` tool (initialize/tools/list/tools/call).
  Minimal protocol implementation; validate with the host inspector
  before marketplace submission.
- Hardened CLI: friendly errors (missing / empty / non-PDF / corrupt /
  password-protected / folder paths), `--version`, exit codes in
  `--help`, no tracebacks shown to users.
- Reusable `run_preflight()` API shared by CLI and MCP server.
- Tests expanded 7 → 15 (error paths, CLI contract, MCP handshake).

## 0.1.1 — 2026-12-19
- Tiered gutter minimum by page count (0.375 in ≤150 pp → 0.875 in 701+);
  v0.1's flat minimum would false-pass thick books.
- Honest install line (not on PyPI yet).

## 0.1.0 — 2026-12-19
- Initial release: 9 checks over real interior + cover PDFs, born from
  four defects that nearly shipped in a real book.
