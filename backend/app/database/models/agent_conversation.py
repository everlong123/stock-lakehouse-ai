"""AI agent conversation history stored in MySQL."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Integer, String, func
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


# Lưu nội dung và thông tin từng lượt trong một phiên trò chuyện của AI Agent.
class AgentConversation(Base):
    """One user/assistant turn, including optional tool invocation."""

    __tablename__ = "agent_conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # WHY MEDIUMTEXT AND NOT TEXT
    # --------------------------
    # `tool_result` stores the whole JSON payload of every tool call. A
    # walk-forward over one symbol produces ~70 KB of windows, and MySQL's
    # TEXT tops out at 65,535 BYTES - the INSERT failed with
    # "Data too long for column 'tool_result'" and the request returned
    # HTTP 500. MEDIUMTEXT holds 16 MB, which is far above any payload the
    # agent can produce.
    user_message: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False)
    assistant_message: Mapped[str | None] = mapped_column(MEDIUMTEXT, nullable=True)
    tool_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tool_arguments: Mapped[str | None] = mapped_column(MEDIUMTEXT, nullable=True)
    tool_result: Mapped[str | None] = mapped_column(MEDIUMTEXT, nullable=True)
    # Mỗi câu trả lời có tối đa một phiếu. Xóa hội thoại sẽ xóa luôn phiếu.
    feedback: Mapped[str | None] = mapped_column(String(4))
    feedback_reason: Mapped[str | None] = mapped_column(String(24))
    feedback_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    selected_symbol: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AgentQualityDaily(Base):
    """Mỗi ngày một báo cáo tổng hợp, không chứa câu hỏi hay mã người dùng."""

    __tablename__ = "agent_quality_daily"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    metrics: Mapped[dict] = mapped_column(JSON)
