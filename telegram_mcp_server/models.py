from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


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
    title: str
    body: str
    details: dict[str, str] = Field(default_factory=dict)
    suggested_action: str | None = None


class TelegramUpdate(BaseModel):
    update_id: int
    chat_id: int
    sender_name: str
    text: str
    date: int


class SendResult(BaseModel):
    message_id: int


class ErrorResult(BaseModel):
    error: str
    status_code: int
    description: str
