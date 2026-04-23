from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from telegram_mcp_server.client import TelegramClient
from telegram_mcp_server.config import TelegramSettings
from telegram_mcp_server.formatter import format_alert
from telegram_mcp_server.models import Severity, TelegramUpdate


settings = TelegramSettings()
client = TelegramClient(settings)

_last_update_offset: int = 0

mcp = FastMCP("telegram-mcp-server")


def _parse_updates(
    raw_result: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int | None]:
    """Convert a Bot API ``getUpdates`` result list into ``TelegramUpdate`` dicts.

    Updates lacking a ``message`` field (callback queries, edits, etc.) are
    skipped but still advance the offset so they aren't re-delivered. Returns
    the parsed updates and the maximum ``update_id`` seen (``None`` for empty
    batches).
    """
    updates: list[dict[str, Any]] = []
    max_id: int | None = None
    for item in raw_result:
        update_id = item.get("update_id")
        if update_id is None:
            continue
        if max_id is None or update_id > max_id:
            max_id = update_id
        message = item.get("message")
        if not message:
            continue
        chat = message.get("chat") or {}
        sender = message.get("from") or {}
        updates.append(
            TelegramUpdate(
                update_id=update_id,
                chat_id=chat.get("id", 0),
                sender_name=sender.get("first_name", ""),
                text=message.get("text", ""),
                date=message.get("date", 0),
            ).model_dump()
        )
    return updates, max_id


def _advance_offset(current: int, max_id: int | None) -> int:
    return current if max_id is None else max_id + 1


@mcp.tool()
async def send_message(
    text: str,
    chat_id: str | None = None,
    parse_mode: str | None = None,
) -> dict[str, Any]:
    """Send a plain text or HTML message to a Telegram chat."""
    return await client.send_message(text, chat_id=chat_id, parse_mode=parse_mode)


@mcp.tool()
async def send_alert(
    severity: Severity,
    title: str,
    body: str,
    details: dict[str, str] | None = None,
    suggested_action: str | None = None,
    chat_id: str | None = None,
) -> dict[str, Any]:
    """Send a structured HTML alert (severity emoji + title + body + details + action)."""
    formatted = format_alert(severity, title, body, details, suggested_action)
    return await client.send_message(formatted, chat_id=chat_id, parse_mode="HTML")


@mcp.tool()
async def get_updates(limit: int | None = None) -> dict[str, Any]:
    """Fetch new Telegram updates since the last call. Offset is tracked in-process."""
    global _last_update_offset
    raw = await client.get_updates(offset=_last_update_offset, limit=limit)
    if "error" in raw:
        return raw
    updates, max_id = _parse_updates(raw.get("result", []))
    _last_update_offset = _advance_offset(_last_update_offset, max_id)
    return {"updates": updates}


@mcp.tool()
async def edit_message(
    message_id: int,
    text: str,
    chat_id: str | None = None,
    parse_mode: str | None = None,
) -> dict[str, Any]:
    """Edit a previously sent message."""
    return await client.edit_message(
        message_id, text, chat_id=chat_id, parse_mode=parse_mode
    )


@mcp.tool()
async def send_photo(
    image_url: str,
    chat_id: str | None = None,
    caption: str | None = None,
    parse_mode: str | None = None,
) -> dict[str, Any]:
    """Send an image by URL to a Telegram chat."""
    return await client.send_photo(
        image_url, chat_id=chat_id, caption=caption, parse_mode=parse_mode
    )
