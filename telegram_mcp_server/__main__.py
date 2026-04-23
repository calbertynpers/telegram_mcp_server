"""Entry point for ``python -m telegram_mcp_server`` and the console script."""

from __future__ import annotations

import sys


def main() -> None:
    try:
        from telegram_mcp_server.server import mcp
    except Exception as exc:
        print(f"telegram-mcp-server startup error: {exc}", file=sys.stderr)
        sys.exit(1)
    mcp.run()


if __name__ == "__main__":
    main()
