from __future__ import annotations

import importlib
from typing import Any

import pytest
from hypothesis import given, settings as hyp_settings, strategies as st
from pydantic import ValidationError

from telegram_mcp_server import server
from telegram_mcp_server.config import TelegramSettings
from telegram_mcp_server.models import Severity


# ---------------------------------------------------------------------------
# Property 2 — offset tracking monotonicity
# ---------------------------------------------------------------------------


@given(
    st.lists(
        st.lists(st.integers(min_value=0, max_value=1_000_000), min_size=1, max_size=10),
        min_size=1,
        max_size=5,
    )
)
@hyp_settings(max_examples=100)
def test_offset_advances_to_max_plus_one(batches: list[list[int]]) -> None:
    offset = 0
    for batch in batches:
        offset = server._advance_offset(offset, max(batch))
        assert offset == max(batch) + 1


def test_offset_unchanged_when_no_updates() -> None:
    assert server._advance_offset(42, None) == 42


# ---------------------------------------------------------------------------
# Property 3 — update parsing completeness
# ---------------------------------------------------------------------------


@given(
    update_id=st.integers(min_value=0, max_value=1_000_000),
    chat_id=st.integers(min_value=-1_000_000, max_value=1_000_000),
    sender_name=st.text(max_size=50),
    text=st.text(max_size=200),
    date=st.integers(min_value=0, max_value=2_000_000_000),
)
@hyp_settings(max_examples=100)
def test_parse_updates_preserves_all_fields(
    update_id: int, chat_id: int, sender_name: str, text: str, date: int
) -> None:
    raw = [
        {
            "update_id": update_id,
            "message": {
                "chat": {"id": chat_id},
                "from": {"first_name": sender_name},
                "text": text,
                "date": date,
            },
        }
    ]
    updates, max_id = server._parse_updates(raw)
    assert len(updates) == 1
    u = updates[0]
    assert u["update_id"] == update_id
    assert u["chat_id"] == chat_id
    assert u["sender_name"] == sender_name
    assert u["text"] == text
    assert u["date"] == date
    assert max_id == update_id


def test_parse_updates_skips_non_message_updates_but_advances_offset() -> None:
    raw = [
        {"update_id": 10, "callback_query": {"id": "abc"}},
        {
            "update_id": 11,
            "message": {
                "chat": {"id": 1},
                "from": {"first_name": "A"},
                "text": "hi",
                "date": 1,
            },
        },
    ]
    updates, max_id = server._parse_updates(raw)
    assert len(updates) == 1
    assert updates[0]["update_id"] == 11
    assert max_id == 11


def test_parse_updates_defaults_missing_text_to_empty_string() -> None:
    raw = [
        {
            "update_id": 1,
            "message": {
                "chat": {"id": 1},
                "from": {"first_name": "A"},
                "date": 1,
                # no "text" field
            },
        }
    ]
    updates, _ = server._parse_updates(raw)
    assert updates[0]["text"] == ""


# ---------------------------------------------------------------------------
# Task 6.4 — tool registration and flow
# ---------------------------------------------------------------------------


async def test_all_five_tools_registered() -> None:
    tools = await server.mcp.list_tools()
    names = {t.name for t in tools}
    assert names == {
        "send_message",
        "send_alert",
        "get_updates",
        "edit_message",
        "send_photo",
    }


class _RecordingClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.send_result: dict[str, Any] = {"message_id": 1}
        self.edit_result: dict[str, Any] = {"ok": True}
        self.photo_result: dict[str, Any] = {"message_id": 2}
        self.updates_result: dict[str, Any] = {"ok": True, "result": []}

    async def send_message(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("send_message", args, kwargs))
        return dict(self.send_result)

    async def edit_message(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("edit_message", args, kwargs))
        return dict(self.edit_result)

    async def send_photo(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("send_photo", args, kwargs))
        return dict(self.photo_result)

    async def get_updates(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("get_updates", args, kwargs))
        return dict(self.updates_result)


@pytest.fixture
def fake_client(monkeypatch: pytest.MonkeyPatch) -> _RecordingClient:
    fake = _RecordingClient()
    monkeypatch.setattr(server, "client", fake)
    return fake


async def test_send_alert_formats_and_delegates(fake_client: _RecordingClient) -> None:
    await server.send_alert(
        Severity.CRITICAL,
        "DB down",
        "Primary unreachable",
        {"region": "us-east-1"},
        "page oncall",
    )
    assert len(fake_client.calls) == 1
    name, args, kwargs = fake_client.calls[0]
    assert name == "send_message"
    sent_text = args[0]
    assert "🔴 <b>CRITICAL</b> | DB down" in sent_text
    assert "Primary unreachable" in sent_text
    assert "region: us-east-1" in sent_text
    assert "→ page oncall" in sent_text
    assert kwargs["parse_mode"] == "HTML"


async def test_send_message_does_not_dedupe(fake_client: _RecordingClient) -> None:
    for _ in range(3):
        await server.send_message("same")
    assert len(fake_client.calls) == 3
    assert all(call[0] == "send_message" for call in fake_client.calls)


async def test_get_updates_tracks_offset_across_calls(
    fake_client: _RecordingClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "_last_update_offset", 0)
    fake_client.updates_result = {
        "ok": True,
        "result": [
            {
                "update_id": 5,
                "message": {"chat": {"id": 1}, "from": {"first_name": "A"}, "text": "hi", "date": 1},
            },
            {
                "update_id": 7,
                "message": {"chat": {"id": 1}, "from": {"first_name": "A"}, "text": "yo", "date": 2},
            },
        ],
    }
    result = await server.get_updates()
    assert len(result["updates"]) == 2
    assert server._last_update_offset == 8

    fake_client.updates_result = {"ok": True, "result": []}
    await server.get_updates()
    # second call sent offset=8
    second_call_kwargs = fake_client.calls[-1][2]
    assert second_call_kwargs["offset"] == 8


async def test_get_updates_propagates_error(fake_client: _RecordingClient) -> None:
    fake_client.updates_result = {
        "error": "Bot API error",
        "status_code": 502,
        "description": "upstream",
    }
    result = await server.get_updates()
    assert result["error"] == "Bot API error"


# ---------------------------------------------------------------------------
# Configuration validation
# ---------------------------------------------------------------------------


def test_settings_missing_token_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "x")
    with pytest.raises(ValidationError):
        TelegramSettings()


def test_settings_empty_chat_id_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "")
    with pytest.raises(ValidationError):
        TelegramSettings()


def test_settings_loads_when_both_present(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "tok")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "chat")
    s = TelegramSettings()
    assert s.telegram_bot_token == "tok"
    assert s.telegram_chat_id == "chat"
