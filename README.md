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

Add to your MCP client config (Claude / Kiro / etc.):

```json
{
  "mcpServers": {
    "telegram": {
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

For a source install, use `python -m telegram_mcp_server` (or the `telegram-mcp-server` console script) as the `command`.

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
