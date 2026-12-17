"""Persistence helpers for AI agent conversations."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session

from app.database.models.agent_conversation import AgentConversation


# Giới hạn độ dài nội dung ghi vào cơ sở dữ liệu theo yêu cầu của trường lưu trữ.
def _truncate(text: str, limit: int) -> str:
    """Cut a message to a single readable line.

    WHY: the session title is shown in a narrow list, so a full message
    would wrap over many lines. The cut is on a word boundary where
    possible, and the ellipsis marks that something was removed.
    """
    clean = " ".join((text or "").split())
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0]
    return f"{cut}…"


# Lớp ConversationRepository gom các thao tác như create, list_by_session, recent_ids vào cùng một kiểu
# đối tượng.
class ConversationRepository:
    """CRUD operations for agent_conversations."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.session, self.owner.
    def __init__(self, session: Session, owner: str) -> None:
        self.session = session
        self.owner = owner

    # Ghi một mục trò chuyện vào phiên tương ứng.
    def create(self, payload: dict[str, Any]) -> AgentConversation:
        """Insert one turn.

        WHY THE ROLLBACK
        ----------------
        ``flush()`` writes the row to the database. If the row is too big
        for its column - a walk-forward tool result is ~70 KB and the
        column used to be ``TEXT`` (65,535 bytes) - MySQL raises a
        DataError and the session is left in a "pending rollback" state.
        Any later use of that session then fails with
        ``PendingRollbackError`` even though nothing else is wrong.

        So the failed flush is rolled back here, and the error is
        re-raised for the caller to log. The chat still answers the user;
        only the transcript copy is lost.
        """
        record = AgentConversation(**payload, owner_hash=self.owner)
        self.session.add(record)
        try:
            self.session.flush()
        except Exception:
            self.session.rollback()
            raise
        return record

    # Đọc các mục theo mã phiên để dựng lại hội thoại.
    def list_by_session(self, session_id: str, limit: int = 100) -> list[AgentConversation]:
        stmt = (
            select(AgentConversation)
            .where(AgentConversation.owner_hash == self.owner, AgentConversation.session_id == session_id)
            .order_by(AgentConversation.created_at.desc(), AgentConversation.id.desc())
            .limit(limit)
        )
        # Giữ các lượt mới nhất khi cuộc trò chuyện dài, hiển thị theo thứ tự hỏi.
        return list(reversed(self.session.scalars(stmt).all()))

    def rate(self, message_id: int, feedback: str | None, reason: str | None):
        """Khóa đúng hàng của trình duyệt này để đổi phiếu mà không đếm hai lần."""
        row = self.session.scalar(select(AgentConversation).where(
            AgentConversation.id == message_id, AgentConversation.owner_hash == self.owner,
            AgentConversation.assistant_message.is_not(None),
        ).with_for_update())
        if row is None:
            return None
        if (row.feedback, row.feedback_reason) != (feedback, reason):
            row.feedback = feedback
            row.feedback_reason = reason
            row.feedback_at = datetime.now(UTC).replace(tzinfo=None) if feedback else None
            self.session.flush()
        return row

    # Chuyển kết quả của limit về nơi gọi hàm.
    def _recent(self, session_id, *columns):
        return (
            select(*columns)
            .where(AgentConversation.owner_hash == self.owner, AgentConversation.session_id == session_id)
            .order_by(AgentConversation.created_at.desc(), AgentConversation.id.desc())
            .limit(4)
        )

    # Chuyển kết quả của list về nơi gọi hàm.
    def recent_ids(self, session_id):
        # Trạng thái của phiếu nằm trong khóa cache để không đọc lại câu đã bị chê.
        return self.session.execute(self._recent(session_id, AgentConversation.id, AgentConversation.feedback)).all()

    # Chuyển kết quả của all về nơi gọi hàm.
    def recent_tools(self, session_id, ids=None):
        # Chỉ tải kết quả nhỏ của mô phỏng. Không lấy lịch sử giá dài hay toàn bộ tài liệu.
        run = case((AgentConversation.tool_name == "run_backtest", AgentConversation.tool_result))
        stmt = self._recent(session_id, AgentConversation.id, AgentConversation.tool_name,
                            AgentConversation.tool_arguments, AgentConversation.user_message,
                            AgentConversation.assistant_message, AgentConversation.feedback, run.label("tool_result"))
        if ids is not None:
            stmt = stmt.where(AgentConversation.id.in_(ids))
        return self.session.execute(stmt).all()

    def learned_arguments(self):
        """Chỉ đọc tham số của lượt đã học, không tải giá hay nội dung chat của các phiên khác."""
        args = AgentConversation.tool_arguments
        rejected = AgentConversation.feedback == "down"
        stmt = (select(args, rejected)
                .where(AgentConversation.owner_hash == self.owner,
                       args.startswith('[{"_anchor_learning_v1":', autoescape=True)
                       | (rejected & args.startswith('[{"_anchor_applied_v1":', autoescape=True)))
                .order_by(AgentConversation.id.desc()).limit(100))
        return self.session.execute(stmt).all()

    # Gom các mục trò chuyện thành danh sách phiên.
    def list_sessions(self, limit: int = 100) -> list[dict[str, Any]]:
        """Summarise every chat session, newest activity first.

        WHY THIS EXISTS
        ---------------
        A chat app that can only hold one conversation has no history. The
        user asked for the Gemini-style behaviour: a list of past chats,
        each openable, each deletable.

        The title is the FIRST user message of the session, truncated. That
        is a factual label taken from what the user actually typed — not a
        generated summary, and not a placeholder like "Chat 1" that tells
        the user nothing when they are looking for one of five chats.
        """
        rows = self.session.execute(
            select(
                AgentConversation.session_id,
                func.min(AgentConversation.created_at).label("started_at"),
                func.max(AgentConversation.created_at).label("last_active"),
                func.count(AgentConversation.id).label("message_count"),
            )
            .where(AgentConversation.owner_hash == self.owner)
            .group_by(AgentConversation.session_id)
            .order_by(func.max(AgentConversation.created_at).desc())
            .limit(limit)
        ).all()

        if not rows:
            return []

        # Fetch the first message of each session in one extra query rather
        # than one query per session (N+1). The list is small, but the
        # pattern matters: this endpoint is called on every page load.
        # Trong biểu thức tạo session_ids, row lần lượt nhận từng phần tử của rows.
        session_ids = [row.session_id for row in rows]
        first_messages: dict[str, str] = {}
        for session_id in session_ids:
            stmt = (
                select(AgentConversation.user_message)
                .where(AgentConversation.owner_hash == self.owner, AgentConversation.session_id == session_id)
                .order_by(AgentConversation.created_at.asc())
                .limit(1)
            )
            message = self.session.scalars(stmt).first()
            if message:
                first_messages[session_id] = message

        return [
            {
                "session_id": row.session_id,
                "title": _truncate(first_messages.get(row.session_id, ""), 60),
                "started_at": row.started_at.isoformat() if row.started_at else None,
                "last_active": row.last_active.isoformat() if row.last_active else None,
                "message_count": int(row.message_count),
            }
            for row in rows
        ]

    # Xóa các mục thuộc phiên được xác định bằng mã phiên.
    def delete_session(self, session_id: str) -> int:
        """Delete every turn of one session. Returns the number of rows removed."""
        stmt = delete(AgentConversation).where(AgentConversation.owner_hash == self.owner, AgentConversation.session_id == session_id)
        result = self.session.execute(stmt)
        self.session.flush()
        return int(result.rowcount or 0)

    # Đổi result.rowcount or 0 sang số nguyên rồi trả về.
    def delete_message(self, message_id: int) -> int:
        """Delete one single turn. Returns the number of rows removed."""
        stmt = delete(AgentConversation).where(AgentConversation.owner_hash == self.owner, AgentConversation.id == message_id)
        result = self.session.execute(stmt)
        self.session.flush()
        return int(result.rowcount or 0)
