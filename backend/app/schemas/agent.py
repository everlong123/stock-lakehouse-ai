"""AI agent chat schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


# Định nghĩa tin nhắn, mã phiên và mã cổ phiếu mà endpoint trò chuyện nhận.
class ChatRequest(BaseModel):
    session_id: str = Field(min_length=4, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    symbol: str | None = Field(default=None, max_length=32, pattern=r"^\^?[A-Za-z0-9]+([.=\-][A-Za-z0-9]+)*$")
