# Design Document: Telegram MCP Server

## Overview

The Telegram MCP Server is a standalone Python project that wraps the Telegram Bot API as an MCP server, exposing tools for sending messages, sending structured alerts, reading incoming messages, editing messages, and sending photos. It is a thin, stateless wrapper — no business logic, no deduplication, no rate limiting. Callers retain full control over message management.

The server follows the same FastMCP + stdio transport pattern used by `coingecko-scanner` and `binance-data-collector`. It is packaged as an installable Python project (`telegram-mcp-server`) runnable via `python -m telegram_mcp_server` or `uvx`.

### Key Design Decisions

1. **FastMCP + stdio transport** — consistent with the ecosystem. The server registers tools on a `FastMCP` instance and runs via `mcp.run()`.
2. **httpx.AsyncClient** for all Bot API calls — async, connection pooling, 10s timeout. Same library used across the ecosystem.
3. **Pydantic BaseSettings** for configuration — reads `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` from environment variables. Validates at import time, fails fast with clear error messages.
4. **Pure functions for alert formatting/parsing** — `format_alert()` and `parse_alert()` are stateless functions in `formatter.py`, enabling property-based testing of the round-trip property.
5. **No business logic** — the server does not deduplicate, rate-limit, filter, or transform beyond structuring Bot API responses. Each tool call maps directly to a Bot API endpoint.
6. **HTML escaping** — alert formatting escapes `<`, `>`, `&` in user-provided text to prevent Telegram HTML parse errors.

## Architecture

```mermaid
graph TD
    subgraph "MCP Client (Agent / IDE / CLI)"
        C[Caller]
    end

    subgraph "telegram-mcp-server process"
        S[FastMCP Server<br/>server.py]
        F[Formatter<br/>formatter.py]
        CL[TelegramClient<br/>client.py]
        CFG[Settings<br/>config.py]
        M[Models<br/>models.py]
    end

    subgraph "External"
        T[Telegram Bot API<br/>api.telegram.org]
    end

    C -- "stdio (JSON-RPC)" --> S
    S -- "format_alert / parse_alert" --> F
    S -- "send_message / get_updates / ..." --> CL
    CL -- "httpx POST/GET" --> T
    S -- "reads config" --> CFG
    S -- "uses types" --> M
    CL -- "uses types" --> M
    F -- "uses types" --> M
```

### Project Structure

```
telegram-mcp-server/
├── pyproject.toml
├── README.md
├── telegram_mcp_server/
│   ├── __init__.py
│   ├── __main__.py          # Entry point: python -m telegram_mcp_server
│   ├── server.py             # FastMCP instance + tool definitions
│   ├── client.py             # TelegramClient — httpx wrapper for Bot API
│   ├── formatter.py          # Pure functions: format_alert, parse_alert
│   ├── models.py             # Pydantic models: Severity, AlertInput, TelegramUpdate, etc.
│   └── config.py             # Pydantic BaseSettings for env var config
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── test_formatter.py     # Property-based + unit tests for formatting
    ├── test_client.py        # Unit tests with respx mocks
    └── test_server.py        # Integration tests for tool definitions
```

### Data Flow

1. **Caller** invokes a tool (e.g., `send_message`) over stdio.
2. **server.py** receives the call, validates parameters via Pydantic models, and delegates to `TelegramClient` or `formatter.py`.
3. **client.py** constructs the Bot API URL, sends the HTTP request via `httpx.AsyncClient`, and returns the result or error.
4. **server.py** returns the structured result to the caller.

For `send_alert`, the flow adds a formatting step: server.py calls `format_alert()` to produce the HTML string, then passes it to `TelegramClient.send_message()`.

## Components and Interfaces

### 1. `config.py` — Settings

Uses `pydantic_settings.BaseSettings` to read environment variables at startup. Fails fast if required variables are missing.

```python
from pydantic_settings import BaseSettings

class TelegramSettings(BaseSettings):
    telegram_bot_token: str
    telegram_chat_id: str

    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)
```

**Validation behavior:**
- If `TELEGRAM_BOT_TOKEN` is unset or empty → `ValidationError` at startup with a clear message.
- If `TELEGRAM_CHAT_ID` is unset or empty → `ValidationError` at startup with a clear message.
- The `__main__.py` entry point catches `ValidationError` and prints a human-readable error before exiting with code 1.

### 2. `models.py` — Data Models

```python
from enum import Enum
from pydantic import BaseModel

class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"

SEVERITY_EMOJI: dict[Severity, str] = {
    Severity.CRITICAL: "🔴",
    Severity.WARNING: "⚠️",
    Severity.INFO: "ℹ️",
}

class AlertInput(BaseModel):
    """Input for the send_alert tool."""
    severity: Severity
    title: str
    body: str
    details: dict[str, str] = {}
    suggested_action: str | None = None

class TelegramUpdate(BaseModel):
    """Structured representation of a Telegram update."""
    update_id: int
    chat_id: int
    sender_name: str
    text: str
    date: int

class SendResult(BaseModel):
    """Result of a successful send operation."""
    message_id: int

class ErrorResult(BaseModel):
    """Result of a failed Bot API call."""
    error: str
    status_code: int
    description: str
```

### 3. `client.py` — TelegramClient

Thin async wrapper around the Telegram Bot API. One method per Bot API endpoint. All methods accept an optional `chat_id` override; if omitted, the default from settings is used.

```python
class TelegramClient:
    def __init__(self, settings: TelegramSettings) -> None:
        self._settings = settings
        self._http: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=10.0)
        return self._http

    def _url(self, method: str) -> str:
        return f"https://api.telegram.org/bot{self._settings.telegram_bot_token}/{method}"

    async def send_message(
        self, text: str, *, chat_id: str | None = None, parse_mode: str | None = None
    ) -> dict:
        """Call sendMessage. Returns raw Bot API response dict."""
        ...

    async def edit_message(
        self, message_id: int, text: str, *, chat_id: str | None = None, parse_mode: str | None = None
    ) -> dict:
        """Call editMessageText. Returns raw Bot API response dict."""
        ...

    async def send_photo(
        self, image_url: str, *, chat_id: str | None = None, caption: str | None = None, parse_mode: str | None = None
    ) -> dict:
        """Call sendPhoto with a URL. Returns raw Bot API response dict."""
        ...

    async def get_updates(self, *, offset: int | None = None, limit: int | None = None) -> dict:
        """Call getUpdates. Returns raw Bot API response dict."""
        ...

    async def close(self) -> None:
        """Close the underlying httpx client."""
        ...
```

**Error handling:** Each method checks `response.status_code`. If non-200, it returns an `ErrorResult`-compatible dict with `error`, `status_code`, and `description` fields. On `httpx.HTTPError` (connection/timeout), it catches the exception and returns an error dict without crashing the server.

### 4. `formatter.py` — Alert Formatting (Pure Functions)

Two pure functions that are inverses of each other. This is the core testable logic.

```python
import html

def format_alert(
    severity: Severity,
    title: str,
    body: str,
    details: dict[str, str] | None = None,
    suggested_action: str | None = None,
) -> str:
    """Format an alert into Telegram HTML.

    Output pattern:
        {emoji} <b>{severity}</b> | {title}
        {body}
        {key}: {value}
        → {suggested_action}

    All user-provided text (title, body, detail keys/values, suggested_action)
    is HTML-escaped to prevent Telegram parse errors.
    """
    emoji = SEVERITY_EMOJI[severity]
    lines = [
        f"{emoji} <b>{severity.value}</b> | {html.escape(title)}",
        html.escape(body),
    ]
    if details:
        for k, v in details.items():
            lines.append(f"{html.escape(k)}: {html.escape(v)}")
    if suggested_action:
        lines.append(f"→ {html.escape(suggested_action)}")
    return "\n".join(lines)


def parse_alert(text: str) -> dict:
    """Parse a formatted alert string back into its components.

    Returns a dict with keys: severity, title, body, details, suggested_action.
    Raises ValueError if the text does not match the expected format.
    """
    ...
```

**HTML escaping strategy:** `html.escape()` is applied to all user-provided strings (title, body, detail keys, detail values, suggested_action) before embedding them in the HTML template. The structural HTML tags (`<b>`, `</b>`) and the emoji/arrow prefixes are not escaped. `parse_alert()` reverses the escaping with `html.unescape()`.

### 5. `server.py` — FastMCP Tool Definitions

Bootstraps the `TelegramClient` and `TelegramSettings`, then registers five tools on a `FastMCP` instance.

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("telegram-mcp-server")

# Bootstrap at module level (same pattern as coingecko-scanner)
_settings = TelegramSettings()
_client = TelegramClient(_settings)
_last_update_offset: int = 0  # In-memory offset for getUpdates
```

**Tool definitions:**

| Tool | Parameters | Returns | Bot API Endpoint |
|------|-----------|---------|-----------------|
| `send_message` | `text: str`, `chat_id?: str`, `parse_mode?: str` | `{"message_id": int}` or error | `sendMessage` |
| `send_alert` | `severity: str`, `title: str`, `body: str`, `details?: dict`, `suggested_action?: str`, `chat_id?: str` | `{"message_id": int}` or error | `sendMessage` (with formatted HTML) |
| `get_updates` | `limit?: int` | `{"updates": [...]}` or error | `getUpdates` |
| `edit_message` | `message_id: int`, `text: str`, `chat_id?: str`, `parse_mode?: str` | `{"ok": true}` or error | `editMessageText` |
| `send_photo` | `image_url: str`, `chat_id?: str`, `caption?: str`, `parse_mode?: str` | `{"message_id": int}` or error | `sendPhoto` |

**Offset tracking:** The `get_updates` tool maintains a module-level `_last_update_offset` integer. After each successful `getUpdates` call, it updates the offset to `max(update_id) + 1`. This offset resets on server restart (stateless design).

### 6. `__main__.py` — Entry Point

```python
"""Telegram MCP Server — entry point.

Usage: python -m telegram_mcp_server
"""
from __future__ import annotations

import sys

def main() -> None:
    try:
        from telegram_mcp_server.server import mcp
    except Exception as exc:
        print(f"Startup error: {exc}", file=sys.stderr)
        sys.exit(1)
    mcp.run()

if __name__ == "__main__":
    main()
```

The `TelegramSettings()` instantiation happens at `server.py` module import time. If env vars are missing, `pydantic_settings` raises a `ValidationError`, which the `__main__.py` `try/except` catches and prints before exiting.

## Data Models

### Configuration Model

```python
class TelegramSettings(BaseSettings):
    telegram_bot_token: str          # Required — from TELEGRAM_BOT_TOKEN env var
    telegram_chat_id: str            # Required — from TELEGRAM_CHAT_ID env var

    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)
```

No optional fields. Both are required strings validated at startup.

### Alert Domain Models

```python
class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"

SEVERITY_EMOJI: dict[Severity, str] = {
    Severity.CRITICAL: "🔴",
    Severity.WARNING: "⚠️",
    Severity.INFO: "ℹ️",
}

class AlertInput(BaseModel):
    severity: Severity
    title: str                        # Non-empty
    body: str                         # Non-empty
    details: dict[str, str] = {}      # Optional key-value pairs
    suggested_action: str | None = None
```

### Bot API Response Models

```python
class TelegramUpdate(BaseModel):
    update_id: int
    chat_id: int
    sender_name: str
    text: str
    date: int                         # Unix timestamp

class SendResult(BaseModel):
    message_id: int

class ErrorResult(BaseModel):
    error: str
    status_code: int
    description: str
```

### Relationships

```mermaid
classDiagram
    class TelegramSettings {
        +str telegram_bot_token
        +str telegram_chat_id
    }

    class Severity {
        <<enum>>
        CRITICAL
        WARNING
        INFO
    }

    class AlertInput {
        +Severity severity
        +str title
        +str body
        +dict details
        +str? suggested_action
    }

    class TelegramUpdate {
        +int update_id
        +int chat_id
        +str sender_name
        +str text
        +int date
    }

    class SendResult {
        +int message_id
    }

    class ErrorResult {
        +str error
        +int status_code
        +str description
    }

    class TelegramClient {
        +send_message()
        +edit_message()
        +send_photo()
        +get_updates()
        +close()
    }

    AlertInput --> Severity
    TelegramClient --> TelegramSettings
    TelegramClient ..> SendResult
    TelegramClient ..> ErrorResult
    TelegramClient ..> TelegramUpdate
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Alert formatting round-trip

*For any* valid alert input consisting of a severity (CRITICAL, WARNING, or INFO), a non-empty title, a non-empty body, an optional dictionary of string key-value detail pairs, and an optional suggested action string — where title, body, detail keys/values, and suggested action may contain HTML special characters (`<`, `>`, `&`) and arbitrary Unicode but do not contain newline characters — calling `format_alert` followed by `parse_alert` on the result SHALL produce values equivalent to the original severity, title, body, details, and suggested_action.

**Validates: Requirements 2.1, 2.3, 2.4, 2.5, 2.6, 10.1, 10.2, 10.3, 10.4**

### Property 2: Update offset tracking monotonicity

*For any* sequence of `get_updates` responses where each response contains a non-empty list of updates with integer `update_id` values, after processing each response the tracked offset SHALL equal `max(update_ids_in_response) + 1`, and this offset SHALL be passed as the `offset` parameter in the subsequent `getUpdates` Bot API call.

**Validates: Requirements 3.2**

### Property 3: Update parsing completeness

*For any* valid Telegram Bot API `getUpdates` response containing message updates with `update_id`, `message.chat.id`, `message.from.first_name`, `message.text`, and `message.date` fields, the parsed output SHALL contain a `TelegramUpdate` object for each update with all five required fields (`update_id`, `chat_id`, `sender_name`, `text`, `date`) populated with the corresponding values from the raw response.

**Validates: Requirements 3.4**

## Error Handling

### Bot API HTTP Errors

All five tools follow the same error handling pattern:

1. **Non-200 status code** — The `TelegramClient` method checks `response.status_code`. If non-200, it returns an error dict:
   ```python
   {"error": "Bot API error", "status_code": 403, "description": "Forbidden: bot was blocked by the user"}
   ```
   The description is extracted from the Bot API JSON response body (`response.json().get("description", "Unknown error")`).

2. **Connection error / timeout** — `httpx.HTTPError` (covers `ConnectError`, `TimeoutException`, etc.) is caught. The server returns:
   ```python
   {"error": "HTTP error", "status_code": 0, "description": "Connection refused"}
   ```
   The server process does NOT crash. The MCP connection remains open for subsequent tool calls.

3. **Malformed Bot API response** — If the response body is not valid JSON, the raw text is included in the description field.

### Configuration Errors

- Missing `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID` at startup → `pydantic_settings.ValidationError` → caught in `__main__.py` → printed to stderr → `sys.exit(1)`.
- This happens before the MCP server starts accepting connections, so no tool calls are possible with invalid config.

### Alert Formatting Errors

- `format_alert` cannot fail for valid inputs (it only concatenates strings with HTML escaping).
- `parse_alert` raises `ValueError` if the input text does not match the expected format. This is used in testing only — the server never calls `parse_alert` in production.

### getUpdates Edge Cases

- Empty update list → returns `{"updates": []}`.
- Updates without a `message` field (e.g., callback queries, edited messages) → skipped, not included in the structured output.
- Updates with missing `text` field → `text` defaults to empty string `""`.

## Testing Strategy

### Test Framework

- **pytest** as the test runner
- **hypothesis** for property-based tests
- **respx** for mocking httpx requests
- **pytest-asyncio** for async test support

### Property-Based Tests (`test_formatter.py`)

Property-based tests target the pure formatting logic in `formatter.py`. These are the highest-value tests because they verify correctness across a wide input space.

**Property 1: Alert formatting round-trip**
- Library: Hypothesis
- Minimum iterations: 100
- Generator: random `Severity` (sampled from enum), random non-empty strings for title/body (including HTML special chars `<>&`, Unicode), random dicts with 0-5 string key-value pairs (keys and values non-empty, no newlines), optional suggested_action string.
- Assertion: `parse_alert(format_alert(severity, title, body, details, suggested_action))` equals the original inputs.
- Tag: `Feature: telegram-mcp-server, Property 1: Alert formatting round-trip`

**Property 2: Update offset tracking monotonicity**
- Library: Hypothesis
- Minimum iterations: 100
- Generator: random lists of 1-10 integers (update_ids), simulating multiple sequential get_updates responses.
- Assertion: after each batch, the tracked offset equals `max(batch_update_ids) + 1`.
- Tag: `Feature: telegram-mcp-server, Property 2: Update offset tracking monotonicity`

**Property 3: Update parsing completeness**
- Library: Hypothesis
- Minimum iterations: 100
- Generator: random valid Bot API update dicts with `update_id` (int), `message.chat.id` (int), `message.from.first_name` (str), `message.text` (str), `message.date` (int).
- Assertion: parsed `TelegramUpdate` contains all five fields with correct values.
- Tag: `Feature: telegram-mcp-server, Property 3: Update parsing completeness`

### Unit Tests (`test_client.py`)

Example-based tests using respx to mock the Telegram Bot API. These cover:

- **send_message**: correct endpoint called, parse_mode included/omitted, chat_id override, error responses (400, 401, 403, 429).
- **edit_message**: correct endpoint called, parse_mode forwarding, chat_id override, error responses.
- **send_photo**: correct endpoint called, caption and parse_mode forwarding, chat_id override, error responses.
- **get_updates**: correct endpoint called, limit parameter forwarding, offset parameter included after first call, error responses, non-ok response handling.
- **Connection errors**: simulated httpx.ConnectError and httpx.TimeoutException, verifying error dicts are returned without crashing.
- **Timeout configuration**: verify httpx.AsyncClient is created with timeout=10.0.

### Unit Tests (`test_server.py`)

Integration tests verifying the FastMCP tool definitions:

- **Tool registration**: verify all 5 tools are registered on the FastMCP instance.
- **send_alert flow**: verify format_alert is called, then send_message is called with the formatted HTML and parse_mode="HTML".
- **No deduplication**: send same message 3 times, verify 3 Bot API calls.

### Configuration Tests

- **Missing TELEGRAM_BOT_TOKEN**: verify ValidationError with clear message.
- **Missing TELEGRAM_CHAT_ID**: verify ValidationError with clear message.
- **Both set**: verify TelegramSettings loads correctly.

### Test Dependencies

Declared in `pyproject.toml` under `[project.optional-dependencies]`:
```toml
[project.optional-dependencies]
test = [
    "hypothesis>=6.100",
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "respx>=0.21",
]
```
