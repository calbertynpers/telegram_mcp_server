# Implementation Plan: Telegram MCP Server

## Overview

Build a standalone MCP server (`telegram-mcp-server`) that wraps the Telegram Bot API, exposing five tools: `send_message`, `send_alert`, `get_updates`, `edit_message`, and `send_photo`. The server is a thin, stateless wrapper using FastMCP + stdio transport, following the same patterns as `coingecko-scanner` and `ftp-agent`. Implementation proceeds bottom-up: project scaffolding → data models → pure formatting logic → HTTP client → MCP server → entry point → tests → README.

## Tasks

- [x] 1. Scaffold project structure and configure packaging
  - Create `telegram-mcp-server/` directory at the workspace root as a standalone project
  - Create `telegram-mcp-server/pyproject.toml` with name `telegram-mcp-server`, Python ≥3.12, dependencies: `httpx>=0.27`, `pydantic>=2.5`, `pydantic-settings>=2.0`, `mcp>=1.0`, and test extras: `hypothesis>=6.100`, `pytest>=8.0`, `pytest-asyncio>=0.23`, `respx>=0.21`
  - Use `setuptools` build backend matching the ecosystem pattern (`coingecko-scanner`)
  - Include `[tool.setuptools.packages.find]` with `include = ["telegram_mcp_server*"]`
  - Include `[tool.pytest.ini_options]` with `asyncio_mode = "auto"`
  - Create `telegram_mcp_server/__init__.py` (empty)
  - Create `tests/__init__.py` (empty)
  - _Requirements: 8.1, 8.2, 8.3, 8.5, 8.6_

- [x] 2. Implement configuration and data models
  - [x] 2.1 Create `telegram_mcp_server/config.py` with `TelegramSettings(BaseSettings)`
    - Two required fields: `telegram_bot_token: str` and `telegram_chat_id: str`
    - Use `SettingsConfigDict(env_prefix="", case_sensitive=False)`
    - Missing or empty env vars produce a `ValidationError` at import time
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [x] 2.2 Create `telegram_mcp_server/models.py` with all data models
    - `Severity(str, Enum)` with CRITICAL, WARNING, INFO values
    - `SEVERITY_EMOJI` dict mapping each Severity to its emoji (🔴, ⚠️, ℹ️)
    - `AlertInput(BaseModel)` with severity, title, body, details (default `{}`), suggested_action (optional)
    - `TelegramUpdate(BaseModel)` with update_id, chat_id, sender_name, text, date
    - `SendResult(BaseModel)` with message_id
    - `ErrorResult(BaseModel)` with error, status_code, description
    - _Requirements: 2.1, 2.2, 3.4_

- [x] 3. Implement alert formatter (pure functions)
  - [x] 3.1 Create `telegram_mcp_server/formatter.py` with `format_alert` and `parse_alert`
    - `format_alert(severity, title, body, details, suggested_action) -> str` produces HTML following the pattern: `{emoji} <b>{severity}</b> | {title}\n{body}\n{key}: {value}\n→ {suggested_action}`
    - HTML-escape all user-provided text (title, body, detail keys/values, suggested_action) using `html.escape()`
    - `parse_alert(text) -> dict` reverses the formatting, returning severity, title, body, details, suggested_action with `html.unescape()` applied
    - Raise `ValueError` in `parse_alert` if text doesn't match expected format
    - _Requirements: 2.1, 2.3, 2.4, 2.5, 10.1, 10.2, 10.3, 10.4_

  - [x]* 3.2 Write property test for alert formatting round-trip
    - **Property 1: Alert formatting round-trip**
    - Generate random Severity (sampled from enum), non-empty strings for title/body (including HTML special chars `<>&` and Unicode, no newlines), random dicts with 0-5 string key-value pairs (non-empty keys/values, no newlines), optional suggested_action
    - Assert: `parse_alert(format_alert(severity, title, body, details, suggested_action))` recovers the original inputs
    - Minimum 100 iterations
    - **Validates: Requirements 2.1, 2.3, 2.4, 2.5, 2.6, 10.1, 10.2, 10.3, 10.4**

- [x] 4. Checkpoint — Verify formatter and models
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Implement Telegram Bot API client
  - [x] 5.1 Create `telegram_mcp_server/client.py` with `TelegramClient` class
    - Constructor takes `TelegramSettings`, lazily creates `httpx.AsyncClient` with 10s timeout
    - `_url(method)` helper builds `https://api.telegram.org/bot{token}/{method}`
    - `send_message(text, *, chat_id, parse_mode)` → POST to `sendMessage`, returns `{"message_id": int}` or error dict
    - `edit_message(message_id, text, *, chat_id, parse_mode)` → POST to `editMessageText`, returns success or error dict
    - `send_photo(image_url, *, chat_id, caption, parse_mode)` → POST to `sendPhoto`, returns `{"message_id": int}` or error dict
    - `get_updates(*, offset, limit)` → GET to `getUpdates`, returns raw Bot API response dict
    - `close()` → closes the httpx client
    - All methods: on non-200 status, return `{"error": "Bot API error", "status_code": N, "description": "..."}` extracted from response JSON
    - All methods: catch `httpx.HTTPError` and return error dict without crashing
    - Optional `chat_id` parameter on send methods; defaults to `settings.telegram_chat_id`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 3.1, 3.3, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 9.1, 9.2, 9.3, 9.4_

  - [x]* 5.2 Write unit tests for `TelegramClient` using respx
    - Create `tests/conftest.py` with shared fixtures (mock settings, respx router)
    - Create `tests/test_client.py` with tests for each client method
    - Test `send_message`: correct endpoint, parse_mode included/omitted, chat_id override, error responses (400, 401, 403)
    - Test `edit_message`: correct endpoint, parse_mode forwarding, chat_id override, error responses
    - Test `send_photo`: correct endpoint, caption and parse_mode forwarding, error responses
    - Test `get_updates`: correct endpoint, limit parameter, offset parameter, error responses
    - Test connection errors: simulated `httpx.ConnectError` and `httpx.TimeoutException` return error dicts
    - Test timeout configuration: verify client created with timeout=10.0
    - _Requirements: 9.1, 9.2, 9.3, 9.4_

- [x] 6. Implement FastMCP server with tool definitions
  - [x] 6.1 Create `telegram_mcp_server/server.py` with FastMCP instance and 5 tools
    - Instantiate `TelegramSettings()` and `TelegramClient(settings)` at module level
    - Create `mcp = FastMCP("telegram-mcp-server")`
    - Module-level `_last_update_offset: int = 0` for getUpdates offset tracking
    - `send_message` tool: accepts text, optional chat_id, optional parse_mode → delegates to client
    - `send_alert` tool: accepts severity, title, body, optional details, optional suggested_action, optional chat_id → calls `format_alert()` then `client.send_message()` with parse_mode="HTML"
    - `get_updates` tool: accepts optional limit → calls `client.get_updates(offset=_last_update_offset, limit=limit)`, parses response into `TelegramUpdate` objects, updates `_last_update_offset` to `max(update_ids) + 1`, skips updates without `message` field, defaults missing `text` to `""`
    - `edit_message` tool: accepts message_id, text, optional chat_id, optional parse_mode → delegates to client
    - `send_photo` tool: accepts image_url, optional chat_id, optional caption, optional parse_mode → delegates to client
    - All tools return structured dicts (SendResult-compatible or ErrorResult-compatible)
    - No deduplication, no rate limiting, no filtering — thin wrapper only
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 7.1, 7.2, 7.3, 7.4, 7.5, 8.1_

  - [x]* 6.2 Write property test for update offset tracking monotonicity
    - **Property 2: Update offset tracking monotonicity**
    - Generate random lists of 1-10 positive integers as update_ids, simulating sequential get_updates responses
    - Assert: after processing each batch, tracked offset equals `max(batch_update_ids) + 1`
    - Minimum 100 iterations
    - **Validates: Requirements 3.2**

  - [x]* 6.3 Write property test for update parsing completeness
    - **Property 3: Update parsing completeness**
    - Generate random valid Bot API update dicts with `update_id` (int), `message.chat.id` (int), `message.from.first_name` (str), `message.text` (str), `message.date` (int)
    - Assert: parsed `TelegramUpdate` contains all five fields with correct values from the raw response
    - Minimum 100 iterations
    - **Validates: Requirements 3.4**

  - [x]* 6.4 Write unit tests for server tool definitions
    - Create `tests/test_server.py`
    - Test tool registration: verify all 5 tools are registered on the FastMCP instance
    - Test `send_alert` flow: verify `format_alert` is called, then `send_message` is called with formatted HTML and parse_mode="HTML"
    - Test no deduplication: send same message 3 times, verify 3 Bot API calls
    - Test configuration validation: missing env vars produce clear error
    - _Requirements: 7.1, 7.2, 7.5, 8.1_

- [x] 7. Implement entry point
  - Create `telegram_mcp_server/__main__.py`
  - Import `mcp` from `server.py` inside a try/except block
  - On `ValidationError` or any startup exception, print human-readable error to stderr and `sys.exit(1)`
  - On success, call `mcp.run()`
  - _Requirements: 8.1, 8.2, 6.3, 6.4_

- [x] 8. Checkpoint — Ensure all tests pass
  - Install the project in dev mode (`pip install -e ".[test]"`)
  - Run `pytest` and verify all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. Create README with usage and MCP config example
  - Create `telegram-mcp-server/README.md`
  - Include: project description, installation instructions (`pip install` and `uvx`), environment variable setup (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`), MCP client configuration example (JSON snippet for Claude/Kiro config), available tools with parameter descriptions, example tool calls, development setup (install test deps, run tests)
  - _Requirements: 6.1, 6.2, 8.2, 8.3, 8.4_

- [x] 10. Final checkpoint — Ensure all tests pass
  - Run full test suite
  - Verify project installs cleanly
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate the 3 correctness properties from the design document
- Unit tests validate specific examples and edge cases using respx mocks
- This is a standalone project — all scaffolding (pyproject.toml, directory structure) is included
- The project follows the same patterns as `coingecko-scanner` and `ftp-agent` in the ecosystem
