"""AI agent chat schemas."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FeedbackRequest(BaseModel):
    """Gửi null để bỏ phiếu. Lý do là tùy chọn, chỉ nhận các nhóm có sẵn."""

    model_config = ConfigDict(extra="forbid")
    feedback: Literal["up", "down"] | None
    reason: Literal["symbol", "date", "numbers", "intent", "other"] | None = None

    @model_validator(mode="after")
    def validate_reason(self) -> Self:
        if self.feedback != "down" and self.reason:
            raise ValueError("Chỉ chọn lý do khi đánh giá chưa hữu ích.")
        return self


# Định nghĩa tin nhắn, mã phiên và mã cổ phiếu mà endpoint trò chuyện nhận.
class ChatRequest(BaseModel):
    session_id: str = Field(min_length=4, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    symbol: str | None = Field(default=None, max_length=32, pattern=r"^\^?[A-Za-z0-9]+([.=\-][A-Za-z0-9]+)*$")
