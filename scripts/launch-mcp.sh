#!/bin/sh
# Self-healing launcher for the telegram-mcp-server MCP process.
# Strips macOS UF_HIDDEN from .venv (no-op on Linux/Windows), then exec's
# the venv interpreter so the MCP stdio transport stays connected.
# See ticket TMS-004 and .kiro/specs/TMS-004/.

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
REPO_DIR=$(cd "$SCRIPT_DIR/.." && pwd)

chflags -R nohidden "$REPO_DIR/.venv" 2>/dev/null || true

exec "$REPO_DIR/.venv/bin/python" -m telegram_mcp_server "$@"
