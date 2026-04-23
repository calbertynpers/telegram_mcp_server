# telegram-mcp-server

Standalone MCP server wrapping the [Telegram Bot API](https://core.telegram.org/bots/api). Exposes five tools over stdio + FastMCP so any MCP client (agent, IDE, CLI) can send and edit Telegram messages and read incoming ones without embedding Telegram-specific code.

Thin, stateless wrapper — no deduplication, no rate limiting, no filtering. Callers retain full control over cadence and formatting.

## Tools

| Tool | Purpose | Bot API endpoint |
|---|---|---|
| `send_message` | Plain text or HTML message | `sendMessage` |
| `send_alert` | Structured HTML alert (severity emoji + bold title + body + details + `→ action`) | `sendMessage` |
| `get_updates` | Pull new messages; offset tracked in-process | `getUpdates` |
| `edit_message` | Update a previously sent message | `editMessageText` |
| `send_photo` | Send an image URL with optional caption | `sendPhoto` |

All send tools accept an optional `chat_id` override; otherwise the default from `TELEGRAM_CHAT_ID` is used.

### `send_alert` severity → emoji

| Severity | Emoji |
|---|---|
| `CRITICAL` | 🔴 |
| `WARNING` | ⚠️ |
| `INFO` | ℹ️ |

## Requirements

- Python ≥ 3.12
- A Telegram bot token ([create one with @BotFather](https://t.me/BotFather))
- The chat ID of the destination chat ([how to get it](https://core.telegram.org/bots/api#getupdates))

## Environment variables

Both required. Missing or empty values fail fast at startup with a clear error to stderr.

| Variable | Description |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Bot token from BotFather. |
| `TELEGRAM_CHAT_ID` | Default chat ID for all send / edit / photo tools. |

## Installation

### From source (editable)

```bash
git clone https://github.com/yourorg/telegram-mcp-server.git
cd telegram-mcp-server
pip install -e .
```

### Via `uvx` (once published)

```bash
uvx telegram-mcp-server
```

## MCP client configuration

The server speaks MCP over stdio. Below are working snippets for the two clients this server is exercised against. Replace `/path/to/telegram-mcp-server` with the actual repo path on your machine, and substitute real values for the bot token and chat ID.

> **Secrets:** never commit a config containing a real `TELEGRAM_BOT_TOKEN`. The repo's `.gitignore` excludes `.mcp.json` for this reason.

> **macOS launch path:** the snippets below point at `scripts/launch-mcp.sh`, a thin POSIX-sh wrapper that runs `chflags -R nohidden .venv` before `exec`-ing the venv interpreter. This makes every cold start self-heal against the Python 3.14 + `uv` `UF_HIDDEN` issue described in the Troubleshooting section. On Linux / Windows the `chflags` step is a silent no-op, so the same `command` works everywhere.

### Claude Desktop (macOS)

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` and add an entry under `mcpServers`. Restart Claude Desktop after saving.

```json
{
  "mcpServers": {
    "telegram-mcp-server": {
      "command": "/path/to/telegram-mcp-server/scripts/launch-mcp.sh",
      "env": {
        "TELEGRAM_BOT_TOKEN": "123456:ABC-...",
        "TELEGRAM_CHAT_ID": "-1001234567890"
      }
    }
  }
}
```

Why the launcher and not raw `python`: Claude Desktop launches the subprocess from `$HOME`, not the repo. The launcher resolves the venv interpreter relative to its own location, strips the macOS hidden flag from `.venv/`, then `exec`s `python -m telegram_mcp_server`. On Linux/Windows the config file lives at `~/.config/Claude/claude_desktop_config.json` and `%APPDATA%\Claude\claude_desktop_config.json` respectively.

### Claude Code

Project-scoped config — drop a `.mcp.json` at the repo root (or wherever you want this server available). It's auto-loaded when Claude Code starts in that directory.

```json
{
  "mcpServers": {
    "telegram-mcp-server": {
      "command": "/path/to/telegram-mcp-server/scripts/launch-mcp.sh",
      "env": {
        "TELEGRAM_BOT_TOKEN": "123456:ABC-...",
        "TELEGRAM_CHAT_ID": "-1001234567890"
      }
    }
  }
}
```

User-scoped (available in every project) — register with the CLI instead:

```bash
claude mcp add telegram-mcp-server \
  --env TELEGRAM_BOT_TOKEN=123456:ABC-... \
  --env TELEGRAM_CHAT_ID=-1001234567890 \
  -- /path/to/telegram-mcp-server/scripts/launch-mcp.sh
```

### Alternative: `uvx` (once published)

```json
{
  "mcpServers": {
    "telegram-mcp-server": {
      "command": "uvx",
      "args": ["telegram-mcp-server"],
      "env": {
        "TELEGRAM_BOT_TOKEN": "123456:ABC-...",
        "TELEGRAM_CHAT_ID": "-1001234567890"
      }
    }
  }
}
```

## Tool reference

### `send_message`

```
send_message(text: str, chat_id?: str, parse_mode?: str) -> {"message_id": int} | error
```

- `text` — message body.
- `parse_mode` — set to `"HTML"` or `"MarkdownV2"` to enable formatting. Omit for plain text.
- `chat_id` — override the default chat.

### `send_alert`

```
send_alert(
  severity: "CRITICAL" | "WARNING" | "INFO",
  title: str,
  body: str,
  details?: dict[str, str],
  suggested_action?: str,
  chat_id?: str,
) -> {"message_id": int} | error
```

Formats a Telegram HTML message matching the pattern:

```
{emoji} <b>{SEVERITY}</b> | {title}
{body}
{key}: {value}
→ {suggested_action}
```

All user-provided text is HTML-escaped.

**Input constraints:** detail keys must not contain `": "` or start with `"→ "`.

### `get_updates`

```
get_updates(limit?: int) -> {"updates": [TelegramUpdate]} | error
```

Each `TelegramUpdate` has `update_id`, `chat_id`, `sender_name`, `text`, `date`. Updates without a `message` field (callback queries, edits) are skipped but still advance the internal offset. The offset resets on restart.

### `edit_message`

```
edit_message(message_id: int, text: str, chat_id?: str, parse_mode?: str) -> {"ok": true} | error
```

### `send_photo`

```
send_photo(image_url: str, chat_id?: str, caption?: str, parse_mode?: str) -> {"message_id": int} | error
```

### Error shape

Every tool returns an error dict on failure instead of raising:

```json
{"error": "Bot API error", "status_code": 403, "description": "Forbidden: bot was blocked by the user"}
```

Connection / timeout errors surface as `{"error": "HTTP error", "status_code": 0, "description": "..."}`. The server process never crashes on a Bot API failure.

## Development

```bash
pip install -e ".[test]"
pytest
```

The suite includes:

- Hypothesis property tests for alert round-trip, offset monotonicity, and update parsing completeness.
- `respx`-mocked unit tests for every client method (endpoints, parameters, error codes, connection failures).
- Server-level tests for tool registration, `send_alert` delegation, no-dedup behaviour, and configuration validation.

No live Bot API calls are made by the suite.

## Troubleshooting

### `No module named telegram_mcp_server` on macOS with Python 3.14

**Symptom.** Client logs show:

```
/path/to/.venv/bin/python: No module named telegram_mcp_server
```

even though `pip list` reports `telegram-mcp-server` as installed editable. From the repo directory `python -m telegram_mcp_server` works; from anywhere else it fails. Clients like Claude Desktop launch from `$HOME`, so they always hit the failure.

**Cause.** Three-way interaction:

1. `uv` on macOS sets the BSD `UF_HIDDEN` flag on every file it writes inside `.venv/` (so Finder hides them). Verify with `ls -lO .venv/lib/python*/site-packages/` — entries show `hidden`.
2. Python 3.14's `site._process_pth_file` was hardened to **skip any `.pth` file with `UF_HIDDEN` set** (security: prevent hidden files from injecting code at interpreter start).
3. Editable installs register their package via a `.pth` file (`__editable__.telegram_mcp_server-…pth`) that runs an `import` statement to install a meta-path finder. Skip the `.pth` and the package is unimportable from any cwd other than the repo root (where `python -m` accidentally finds it via `sys.path[0] = ''`).

Verify with `python -v -c "pass" 2>&1 | grep -i hidden` — you'll see `Skipping hidden .pth file: '...'`.

**Fix.**

Recommended: point your MCP client `command` at `scripts/launch-mcp.sh` (see the [Claude Desktop](#claude-desktop-macos) and [Claude Code](#claude-code) snippets above). The launcher runs `chflags -R nohidden .venv` before exec-ing the interpreter on every cold start, so the failure mode self-heals — even after a `uv sync` re-hides the files.

Manual fallback (if you prefer to run python directly, or to fix things ad-hoc):

```bash
chflags -R nohidden .venv
```

**Recurrence.** Any subsequent `uv sync`, `uv pip install`, or `uv venv` re-applies the flag. With the launcher this is invisible — the next cold start fixes itself. Without it, you must re-run `chflags` manually or use `make venv` to combine `uv sync` with the cleanup.
