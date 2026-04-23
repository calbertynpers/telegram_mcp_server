# Requirements Document

## Introduction

A standalone MCP server that wraps the Telegram Bot API, exposing tools for sending messages, sending structured alerts, reading incoming messages, editing messages, and sending media. The server is a thin, stateless wrapper — no business logic, no deduplication, no rate limiting. It follows the same FastMCP + stdio transport pattern used by other MCP servers in the ecosystem (coingecko-scanner, binance-data-collector). Any agent can use it to communicate via Telegram without embedding Telegram-specific code.

This is a new standalone project, installable via `uvx` or `pip`, targeting Python 3.12+ with `httpx` for HTTP and `pydantic` for models.

## Glossary

- **Server**: The Telegram MCP Server process, a FastMCP application communicating over stdio transport
- **Bot_API**: The Telegram Bot API at `https://api.telegram.org/bot<token>/`
- **Caller**: Any MCP client (agent, CLI, IDE) that invokes tools exposed by the Server
- **Message**: A Telegram message object identified by a chat_id and message_id
- **Alert**: A structured notification with severity level, emoji prefix, title, body, and optional detail fields — formatted as HTML for Telegram
- **Severity**: One of CRITICAL, WARNING, or INFO, each mapped to a fixed emoji prefix (🔴, ⚠️, ℹ️)
- **Parse_Mode**: The Telegram formatting mode used when sending messages (HTML or plain text)
- **Update**: A Telegram update object returned by the getUpdates endpoint, containing a message or callback query
- **Offset**: An integer cursor used with getUpdates to acknowledge processed updates and receive only newer ones

## Requirements

### Requirement 1: Send a plain text or HTML message

**User Story:** As an agent, I want to send a message to a Telegram chat, so that I can notify the trader of events or information.

#### Acceptance Criteria

1. WHEN the Caller invokes the `send_message` tool with `text` content, THE Server SHALL send the message to the configured chat via the Bot_API `sendMessage` endpoint and return the sent message_id.
2. WHEN the Caller provides an optional `parse_mode` parameter set to "HTML", THE Server SHALL include `parse_mode: HTML` in the Bot_API request.
3. WHEN the Caller omits the `parse_mode` parameter, THE Server SHALL send the message as plain text without a parse_mode field.
4. WHEN the Caller provides an optional `chat_id` parameter, THE Server SHALL send the message to that chat_id instead of the default configured chat.
5. IF the Bot_API returns a non-200 status code, THEN THE Server SHALL return an error result containing the HTTP status code and the Bot_API error description.

### Requirement 2: Send a structured alert

**User Story:** As an agent, I want to send a structured alert with severity, title, and details, so that the trader receives consistently formatted notifications.

#### Acceptance Criteria

1. WHEN the Caller invokes the `send_alert` tool with `severity`, `title`, and `body` parameters, THE Server SHALL format the alert as an HTML message with the severity emoji prefix, bold title, body text, and optional detail lines, and send it via the Bot_API `sendMessage` endpoint.
2. THE Server SHALL map severity values to emoji prefixes: "CRITICAL" to 🔴, "WARNING" to ⚠️, and "INFO" to ℹ️.
3. WHEN the Caller provides an optional `details` parameter as a dictionary, THE Server SHALL append each key-value pair as a separate line below the body text.
4. WHEN the Caller provides an optional `suggested_action` parameter, THE Server SHALL append it as the final line prefixed with "→ ".
5. THE Server SHALL produce alert formatting that matches the pattern: `{emoji} <b>{severity}</b> | {title}\n{body}\n{key}: {value}\n→ {suggested_action}`.
6. FOR ALL valid Alert inputs, formatting then parsing the output back into its components SHALL recover the original severity, title, body, details, and suggested_action (round-trip property).

### Requirement 3: Read incoming messages

**User Story:** As an agent, I want to read new messages from a Telegram chat, so that I can process commands or replies from the trader.

#### Acceptance Criteria

1. WHEN the Caller invokes the `get_updates` tool, THE Server SHALL call the Bot_API `getUpdates` endpoint and return a list of new messages since the last poll.
2. THE Server SHALL track the last seen update offset internally and pass it as the `offset` parameter to subsequent getUpdates calls so that already-returned updates are not returned again.
3. WHEN the Caller provides an optional `limit` parameter, THE Server SHALL pass it to the Bot_API to cap the number of returned updates.
4. THE Server SHALL return each update as a structured object containing `update_id`, `chat_id`, `sender_name`, `text`, and `date` fields.
5. WHEN the Bot_API returns updates from a chat_id that does not match the configured default chat_id, THE Server SHALL still include those updates in the result (the Server does not filter by chat).
6. IF the Bot_API returns a non-200 status code or a non-ok response, THEN THE Server SHALL return an error result containing the status code and error description.

### Requirement 4: Edit an existing message

**User Story:** As an agent, I want to edit a previously sent message, so that I can update status displays or correct information without sending a new message.

#### Acceptance Criteria

1. WHEN the Caller invokes the `edit_message` tool with `message_id` and `text` parameters, THE Server SHALL call the Bot_API `editMessageText` endpoint to update the specified message.
2. WHEN the Caller provides an optional `parse_mode` parameter, THE Server SHALL include it in the Bot_API request.
3. WHEN the Caller provides an optional `chat_id` parameter, THE Server SHALL use that chat_id; otherwise THE Server SHALL use the default configured chat_id.
4. IF the Bot_API returns a non-200 status code, THEN THE Server SHALL return an error result containing the HTTP status code and the Bot_API error description.

### Requirement 5: Send an image or media file

**User Story:** As an agent, I want to send an image to a Telegram chat, so that I can share chart screenshots or visual data with the trader.

#### Acceptance Criteria

1. WHEN the Caller invokes the `send_photo` tool with an `image_url` parameter, THE Server SHALL call the Bot_API `sendPhoto` endpoint with the `photo` field set to the provided URL.
2. WHEN the Caller provides an optional `caption` parameter, THE Server SHALL include it in the Bot_API request.
3. WHEN the Caller provides an optional `parse_mode` parameter for the caption, THE Server SHALL include it in the Bot_API request.
4. WHEN the Caller provides an optional `chat_id` parameter, THE Server SHALL use that chat_id; otherwise THE Server SHALL use the default configured chat_id.
5. THE Server SHALL return the sent message_id on success.
6. IF the Bot_API returns a non-200 status code, THEN THE Server SHALL return an error result containing the HTTP status code and the Bot_API error description.

### Requirement 6: Configuration via environment variables

**User Story:** As a developer, I want to configure the server via environment variables, so that I can deploy it without config files and keep secrets out of code.

#### Acceptance Criteria

1. THE Server SHALL read the bot token from the `TELEGRAM_BOT_TOKEN` environment variable.
2. THE Server SHALL read the default chat ID from the `TELEGRAM_CHAT_ID` environment variable.
3. IF `TELEGRAM_BOT_TOKEN` is not set or is empty at startup, THEN THE Server SHALL exit with a clear error message indicating the missing variable.
4. IF `TELEGRAM_CHAT_ID` is not set or is empty at startup, THEN THE Server SHALL exit with a clear error message indicating the missing variable.
5. THE Server SHALL validate that `TELEGRAM_BOT_TOKEN` is a non-empty string and `TELEGRAM_CHAT_ID` is a non-empty string at startup, before accepting any tool calls.

### Requirement 7: Stateless thin wrapper design

**User Story:** As a developer, I want the MCP server to be a thin wrapper with no business logic, so that callers retain full control over deduplication, rate limiting, and message formatting.

#### Acceptance Criteria

1. THE Server SHALL NOT implement message deduplication logic.
2. THE Server SHALL NOT implement rate limiting logic.
3. THE Server SHALL NOT filter or transform incoming updates beyond structuring the raw Bot_API response into the documented return format.
4. THE Server SHALL NOT persist any state between restarts except the in-memory getUpdates offset (which resets on restart).
5. WHEN the same message content is sent multiple times via `send_message`, THE Server SHALL send each request to the Bot_API independently without suppression.

### Requirement 8: MCP server transport and packaging

**User Story:** As a developer, I want the server to follow standard MCP packaging conventions, so that it integrates with existing MCP client configurations.

#### Acceptance Criteria

1. THE Server SHALL use FastMCP as the MCP framework and stdio as the transport protocol.
2. THE Server SHALL be runnable via `python -m telegram_mcp_server`.
3. THE Server SHALL be installable via `pip install` from the project directory.
4. THE Server SHALL be runnable via `uvx` when published to PyPI.
5. THE Server SHALL declare `httpx`, `pydantic`, and `mcp` as its runtime dependencies in `pyproject.toml`.
6. THE Server SHALL target Python 3.12 or later as declared in `requires-python`.

### Requirement 9: Telegram Bot API HTTP client

**User Story:** As a developer, I want the server to use a reliable HTTP client with proper error handling, so that Bot API calls are robust.

#### Acceptance Criteria

1. THE Server SHALL use `httpx.AsyncClient` for all Bot_API HTTP requests.
2. THE Server SHALL configure a request timeout of 10 seconds for all Bot_API calls.
3. IF an HTTP connection error or timeout occurs, THEN THE Server SHALL return an error result describing the failure without crashing the server process.
4. THE Server SHALL construct Bot_API URLs using the pattern `https://api.telegram.org/bot{token}/{method}`.

### Requirement 10: Alert formatting round-trip

**User Story:** As a developer, I want alert formatting to be invertible, so that I can verify formatting correctness through round-trip testing.

#### Acceptance Criteria

1. THE Server SHALL expose the alert formatting logic as a pure function that accepts severity, title, body, details, and suggested_action and returns an HTML string.
2. THE Server SHALL expose a parse function that accepts the formatted HTML string and returns the original severity, title, body, details, and suggested_action components.
3. FOR ALL valid combinations of severity, title, body, details, and suggested_action, formatting then parsing SHALL produce values equivalent to the original inputs (round-trip property).
4. WHEN the `title` or `body` contains HTML special characters (`<`, `>`, `&`), THE Server SHALL escape those characters in the formatted output to prevent Telegram HTML parse errors.
