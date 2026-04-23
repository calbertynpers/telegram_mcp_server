from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio


TEST_TOKEN = "test-token"
TEST_CHAT_ID = "12345"
BASE_URL = f"https://api.telegram.org/bot{TEST_TOKEN}"


os.environ.setdefault("TELEGRAM_BOT_TOKEN", TEST_TOKEN)
os.environ.setdefault("TELEGRAM_CHAT_ID", TEST_CHAT_ID)


from telegram_mcp_server.client import TelegramClient
from telegram_mcp_server.config import TelegramSettings


@pytest.fixture
def settings() -> TelegramSettings:
    return TelegramSettings(telegram_bot_token=TEST_TOKEN, telegram_chat_id=TEST_CHAT_ID)


@pytest_asyncio.fixture
async def client(settings: TelegramSettings) -> AsyncIterator[TelegramClient]:
    c = TelegramClient(settings)
    try:
        yield c
    finally:
        await c.close()
