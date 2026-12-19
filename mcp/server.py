#!/usr/bin/env python3
"""Minimal MCP server for kdp-preflight — stdlib only, no MCP SDK.

Implements the subset of the Model Context Protocol (JSON-RPC 2.0 over
stdio, newline-delimited) needed for a host such as Claude Desktop /
Claude Code to discover and call one tool:

    check_book(interior_path, cover_path?, paper?, trim?)
        -> structured PASS/WARN/FAIL report (same checks as the CLI)

Supported methods: initialize, notifications/initialized, ping,
tools/list, tools/call. Unknown methods return JSON-RPC -32601.

Honest status: this is a working minimal protocol implementation, not
built on the official MCP SDK. It follows the published wire format
(protocol version 2024-11-05) and is covered by tests, but before a
marketplace submission it should be validated against the host's
inspector and, ideally, ported to the official SDK.

Run:  python mcp/server.py        (requires the kdp_preflight package
                                   importable: pip install . first)
Logs go to stderr; stdout carries protocol messages only.
"""
from __future__ import annotations

import json
import sys

try:
    from kdp_preflight.cli import PreflightError, __version__, report_to_dict, run_preflight
except ImportError:  # running from a source checkout without install
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
    from kdp_preflight.cli import PreflightError, __version__, report_to_dict, run_preflight

PROTOCOL_VERSION = "2024-11-05"

TOOL = {
    "name": "check_book",
    "description": (
        "Preflight an Amazon KDP paperback interior PDF (and optional cover "
        "wrap PDF) before upload. Opens the actual PDFs and checks page "
        "count, trim, per-page content margins against KDP minimums "
        "(gutter grows with page count), effective image DPI (>=300), "
        "cover wrap size vs spine, full-bleed edges, barcode-box "
        "clearance, and spine text. Returns PASS/WARN/FAIL per check. "
        "Read-only: never modifies the files."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "interior_path": {"type": "string",
                              "description": "Path to the interior PDF on this machine."},
            "cover_path": {"type": "string",
                           "description": "Optional path to the 1-page cover wrap PDF."},
            "paper": {"type": "string", "enum": ["white", "cream"], "default": "white",
                      "description": "Paper stock, for spine width."},
            "trim": {"type": "string",
                     "description": "Optional trim override like '8.5x11' (inches). Default: read from interior."},
        },
        "required": ["interior_path"],
    },
}


def _result(id_, result):
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _error(id_, code, message):
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def handle(msg: dict) -> dict | None:
    method = msg.get("method", "")
    id_ = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return _result(id_, {
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "kdp-preflight", "version": __version__},
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None  # notifications get no reply
    if method == "ping":
        return _result(id_, {})
    if method == "tools/list":
        return _result(id_, {"tools": [TOOL]})
    if method == "tools/call":
        if params.get("name") != "check_book":
            return _error(id_, -32602, f"unknown tool: {params.get('name')!r}")
        args = params.get("arguments") or {}
        if not args.get("interior_path"):
            return _error(id_, -32602, "interior_path is required")
        try:
            report = run_preflight(
                args["interior_path"], args.get("cover_path"),
                paper=args.get("paper", "white"), trim=args.get("trim"))
            payload = report_to_dict(report)
            is_error = False
        except PreflightError as e:
            payload, is_error = {"error": str(e)}, True
        except Exception as e:  # never leak a traceback over the wire
            payload, is_error = {"error": f"could not preflight these files ({type(e).__name__}: {e})"}, True
        return _result(id_, {
            "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
            "isError": is_error,
        })
    if id_ is None:
        return None
    return _error(id_, -32601, f"method not found: {method}")


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps(_error(None, -32700, "parse error")), flush=True)
            continue
        reply = handle(msg)
        if reply is not None:
            print(json.dumps(reply), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
