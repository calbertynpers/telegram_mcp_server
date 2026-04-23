# Self-Healing Launcher Script — Tasks

## Task 1: Create the launcher script
- [x] 1.1 Create `scripts/launch-mcp.sh` with `#!/bin/sh` shebang (POSIX sh, no bashisms)
- [x] 1.2 Add path resolution: `SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)` and `REPO_DIR=$(cd "$SCRIPT_DIR/.." && pwd)` to resolve paths relative to the script location
- [x] 1.3 Add self-healing chflags step: `chflags -R nohidden "$REPO_DIR/.venv" 2>/dev/null || true`
- [x] 1.4 Add exec line: `exec "$REPO_DIR/.venv/bin/python" -m telegram_mcp_server "$@"`
- [x] 1.5 Make the script executable (`chmod +x scripts/launch-mcp.sh`)
- [x] 1.6 Verify the script is syntactically valid POSIX sh by running `sh -n scripts/launch-mcp.sh`

## Task 2: Update README MCP client configuration snippets
- [x] 2.1 Update the Claude Desktop (macOS) JSON snippet: change `command` to the `scripts/launch-mcp.sh` path and remove the `args` array (launcher handles `-m telegram_mcp_server` internally)
- [x] 2.2 Update the Claude Code `.mcp.json` snippet: same change as Claude Desktop
- [x] 2.3 Update the Claude Code `claude mcp add` CLI snippet: update the command to use `scripts/launch-mcp.sh`
- [x] 2.4 Update the explanatory text around the snippets to reference the launcher instead of the raw venv Python path where appropriate

## Task 3: Update README Troubleshooting section
- [x] 3.1 Add a note in the Troubleshooting section recommending `scripts/launch-mcp.sh` as the self-healing path for MCP client configuration
- [x] 3.2 Verify the existing manual `chflags -R nohidden .venv` instructions are preserved as a fallback

## Task 4: Update CLAUDE.md
- [x] 4.1 Add a `scripts/launch-mcp.sh` entry in Section 3 (Commands) explaining it as the recommended MCP client command that self-heals `UF_HIDDEN` on every cold start

## Task 5: Verify preservation of existing content
- [x] 5.1 Verify `Makefile` `venv` target is unchanged (still contains `uv sync && chflags -R nohidden .venv`)
- [x] 5.2 Verify README Troubleshooting section still contains the manual `chflags -R nohidden .venv` fallback
- [x] 5.3 Verify CLAUDE.md existing content (Section 3 `make venv` entry and all other sections) is preserved
- [x] 5.4 Verify `scripts/launch-mcp.sh` does not contain `uv sync`, `uv pip`, `TELEGRAM_BOT_TOKEN`, or `TELEGRAM_CHAT_ID`
