from __future__ import annotations

import json

import httpx
import pytest
import respx

from telegram_mcp_server.client import TelegramClient
from telegram_mcp_server.config import TelegramSettings

from tests.conftest import BASE_URL, TEST_CHAT_ID


# ---------------------------------------------------------------------------
# send_message
# ---------------------------------------------------------------------------


@respx.mock
async def test_send_message_success(client: TelegramClient) -> None:
    route = respx.post(f"{BASE_URL}/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 42}})
    )
    result = await client.send_message("hello")
    assert result == {"message_id": 42}
    body = json.loads(route.calls[0].request.content)
    assert body == {"chat_id": TEST_CHAT_ID, "text": "hello"}


@respx.mock
async def test_send_message_with_parse_mode(client: TelegramClient) -> None:
    route = respx.post(f"{BASE_URL}/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
    )
    await client.send_message("<b>hi</b>", parse_mode="HTML")
    body = json.loads(route.calls[0].request.content)
    assert body["parse_mode"] == "HTML"


@respx.mock
async def test_send_message_omits_parse_mode_by_default(client: TelegramClient) -> None:
    route = respx.post(f"{BASE_URL}/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
    )
    await client.send_message("plain")
    body = json.loads(route.calls[0].request.content)
    assert "parse_mode" not in body


@respx.mock
async def test_send_message_chat_id_override(client: TelegramClient) -> None:
    route = respx.post(f"{BASE_URL}/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
    )
    await client.send_message("hi", chat_id="99999")
    body = json.loads(route.calls[0].request.content)
    assert body["chat_id"] == "99999"


@pytest.mark.parametrize("status", [400, 401, 403, 429])
@respx.mock
async def test_send_message_error_responses(client: TelegramClient, status: int) -> None:
    respx.post(f"{BASE_URL}/sendMessage").mock(
        return_value=httpx.Response(status, json={"ok": False, "description": "boom"})
    )
    result = await client.send_message("hi")
    assert result == {
        "error": "Bot API error",
        "status_code": status,
        "description": "boom",
    }


@respx.mock
async def test_send_message_non_json_error_body(client: TelegramClient) -> None:
    respx.post(f"{BASE_URL}/sendMessage").mock(
        return_value=httpx.Response(500, text="<html>oops</html>")
    )
    result = await client.send_message("hi")
    assert result["error"] == "Bot API error"
    assert result["status_code"] == 500
    assert "oops" in result["description"]


# ---------------------------------------------------------------------------
# edit_message
# ---------------------------------------------------------------------------


@respx.mock
async def test_edit_message_success(client: TelegramClient) -> None:
    route = respx.post(f"{BASE_URL}/editMessageText").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": True})
    )
    result = await client.edit_message(42, "updated", parse_mode="HTML", chat_id="99999")
    assert result == {"ok": True}
    body = json.loads(route.calls[0].request.content)
    assert body == {
        "chat_id": "99999",
        "message_id": 42,
        "text": "updated",
        "parse_mode": "HTML",
    }


@respx.mock
async def test_edit_message_error(client: TelegramClient) -> None:
    respx.post(f"{BASE_URL}/editMessageText").mock(
        return_value=httpx.Response(400, json={"ok": False, "description": "bad id"})
    )
    result = await client.edit_message(42, "x")
    assert result["error"] == "Bot API error"
    assert result["status_code"] == 400
    assert result["description"] == "bad id"


# ---------------------------------------------------------------------------
# send_photo
# ---------------------------------------------------------------------------


@respx.mock
async def test_send_photo_success(client: TelegramClient) -> None:
    route = respx.post(f"{BASE_URL}/sendPhoto").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})
    )
    result = await client.send_photo(
        "https://example.com/a.png", caption="chart", parse_mode="HTML"
    )
    assert result == {"message_id": 7}
    body = json.loads(route.calls[0].request.content)
    assert body == {
        "chat_id": TEST_CHAT_ID,
        "photo": "https://example.com/a.png",
        "caption": "chart",
        "parse_mode": "HTML",
    }


@respx.mock
async def test_send_photo_minimal(client: TelegramClient) -> None:
    route = respx.post(f"{BASE_URL}/sendPhoto").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
    )
    await client.send_photo("https://example.com/b.png")
    body = json.loads(route.calls[0].request.content)
    assert "caption" not in body
    assert "parse_mode" not in body


@respx.mock
async def test_send_photo_error(client: TelegramClient) -> None:
    respx.post(f"{BASE_URL}/sendPhoto").mock(
        return_value=httpx.Response(403, json={"ok": False, "description": "forbidden"})
    )
    result = await client.send_photo("https://example.com/c.png")
    assert result["status_code"] == 403
    assert result["description"] == "forbidden"


# ---------------------------------------------------------------------------
# get_updates
# ---------------------------------------------------------------------------


@respx.mock
async def test_get_updates_no_params(client: TelegramClient) -> None:
    route = respx.get(f"{BASE_URL}/getUpdates").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": []})
    )
    result = await client.get_updates()
    assert result == {"ok": True, "result": []}
    assert route.calls[0].request.url.query == b""


@respx.mock
async def test_get_updates_with_offset_and_limit(client: TelegramClient) -> None:
    route = respx.get(f"{BASE_URL}/getUpdates").mock(
        return_value=httpx.Response(200, json={"ok": True, "result": []})
    )
    await client.get_updates(offset=100, limit=5)
    url = route.calls[0].request.url
    assert url.params["offset"] == "100"
    assert url.params["limit"] == "5"


@respx.mock
async def test_get_updates_error(client: TelegramClient) -> None:
    respx.get(f"{BASE_URL}/getUpdates").mock(
        return_value=httpx.Response(502, json={"ok": False, "description": "upstream"})
    )
    result = await client.get_updates()
    assert result["error"] == "Bot API error"
    assert result["status_code"] == 502


# ---------------------------------------------------------------------------
# Connection errors — must not crash the client
# ---------------------------------------------------------------------------


@respx.mock
async def test_connect_error_returns_error_dict(client: TelegramClient) -> None:
    respx.post(f"{BASE_URL}/sendMessage").mock(side_effect=httpx.ConnectError("refused"))
    result = await client.send_message("hi")
    assert result["error"] == "HTTP error"
    assert result["status_code"] == 0
    assert "refused" in result["description"]


@respx.mock
async def test_timeout_returns_error_dict(client: TelegramClient) -> None:
    respx.post(f"{BASE_URL}/sendMessage").mock(side_effect=httpx.TimeoutException("slow"))
    result = await client.send_message("hi")
    assert result["error"] == "HTTP error"
    assert result["status_code"] == 0
    assert "slow" in result["description"]


# ---------------------------------------------------------------------------
# Client configuration
# ---------------------------------------------------------------------------


async def test_client_uses_10_second_timeout(client: TelegramClient) -> None:
    http = await client._ensure_client()
    assert http.timeout.connect == 10.0
    assert http.timeout.read == 10.0
    assert http.timeout.write == 10.0
    assert http.timeout.pool == 10.0


def test_client_url_construction(settings: TelegramSettings) -> None:
    c = TelegramClient(settings)
    assert c._url("sendMessage") == f"{BASE_URL}/sendMessage"
