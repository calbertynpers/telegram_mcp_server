from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class TelegramSettings(BaseSettings):
    """Runtime configuration loaded from environment variables.

    Missing or empty values raise ``ValidationError`` at import time so the
    server fails fast before accepting any MCP tool calls.
    """

    telegram_bot_token: str = Field(min_length=1)
    telegram_chat_id: str = Field(min_length=1)

    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)
