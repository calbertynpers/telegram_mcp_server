from __future__ import annotations

from typing import Any

import httpx

from telegram_mcp_server.config import TelegramSettings


_BASE_URL = "https://api.telegram.org"
_TIMEOUT_SECONDS = 10.0


class TelegramClient:
    """Async wrapper around the Telegram Bot API.

    All methods return either a success dict or an error dict of shape
    ``{"error": str, "status_code": int, "description": str}``. They never
    raise: ``httpx.HTTPError`` (connection / timeout) is caught and returned
    as ``status_code=0`` so the MCP server process stays alive.
    """

    def __init__(self, settings: TelegramSettings) -> None:
        self._settings = settings
        self._http: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=_TIMEOUT_SECONDS)
        return self._http

    def _url(self, method: str) -> str:
        return f"{_BASE_URL}/bot{self._settings.telegram_bot_token}/{method}"

    @staticmethod
    def _parse(resp: httpx.Response) -> dict[str, Any]:
        if resp.status_code != 200:
            try:
                body = resp.json()
                description = body.get("description", "Unknown error")
            except Exception:
                description = resp.text or "Unknown error"
            return {
                "error": "Bot API error",
                "status_code": resp.status_code,
                "description": description,
            }
        return resp.json()

    async def _post(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            client = await self._ensure_client()
            resp = await client.post(self._url(method), json=payload)
        except httpx.HTTPError as exc:
            return {"error": "HTTP error", "status_code": 0, "description": str(exc)}
        return self._parse(resp)

    async def _get(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            client = await self._ensure_client()
            resp = await client.get(self._url(method), params=params)
        except httpx.HTTPError as exc:
            return {"error": "HTTP error", "status_code": 0, "description": str(exc)}
        return self._parse(resp)

    async def send_message(
        self,
        text: str,
        *,
        chat_id: str | None = None,
        parse_mode: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id or self._settings.telegram_chat_id,
            "text": text,
        }
        if parse_mode is not None:
            payload["parse_mode"] = parse_mode
        result = await self._post("sendMessage", payload)
        if "error" in result:
            return result
        return {"message_id": result["result"]["message_id"]}

    async def edit_message(
        self,
        message_id: int,
        text: str,
        *,
        chat_id: str | None = None,
        parse_mode: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id or self._settings.telegram_chat_id,
            "message_id": message_id,
            "text": text,
        }
        if parse_mode is not None:
            payload["parse_mode"] = parse_mode
        result = await self._post("editMessageText", payload)
        if "error" in result:
            return result
        return {"ok": True}

    async def send_photo(
        self,
        image_url: str,
        *,
        chat_id: str | None = None,
        caption: str | None = None,
        parse_mode: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id or self._settings.telegram_chat_id,
            "photo": image_url,
        }
        if caption is not None:
            payload["caption"] = caption
        if parse_mode is not None:
            payload["parse_mode"] = parse_mode
        result = await self._post("sendPhoto", payload)
        if "error" in result:
            return result
        return {"message_id": result["result"]["message_id"]}

    async def get_updates(
        self,
        *,
        offset: int | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if offset is not None:
            params["offset"] = offset
        if limit is not None:
            params["limit"] = limit
        return await self._get("getUpdates", params)

    async def close(self) -> None:
        if self._http is not None and not self._http.is_closed:
            await self._http.aclose()
