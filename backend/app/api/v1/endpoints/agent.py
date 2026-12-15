"""AI agent endpoints."""

from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_agent_service, get_db
from app.schemas.agent import ChatRequest
from app.schemas.common import ok
from app.services.agent_service import AgentService

router = APIRouter(prefix="/agent", tags=["agent"])


def chat_owner(x_anchor_chat: Annotated[str | None, Header()] = None) -> str:
    try:
        token = UUID(x_anchor_chat or "")
        if token.version != 4:
            raise ValueError
    except ValueError:
        raise HTTPException(status_code=401, detail="Thiếu định danh trình duyệt cho lịch sử chat.")
    return sha256(token.bytes).hexdigest()


# Gửi nội dung và ngữ cảnh phiên đến dịch vụ hội thoại.
# Chuyển tin nhắn và mã cổ phiếu từ biểu mẫu đến dịch vụ AI Agent.
@router.post("/chat")
def agent_chat(
    payload: ChatRequest,
    owner: str = Depends(chat_owner),
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    result = service.chat(payload.session_id, payload.message, payload.symbol, db=db, owner=owner)
    return ok(result)


# Đọc lịch sử hội thoại theo mã phiên.
# Trả các lượt trò chuyện thuộc phiên đã chọn để giao diện có thể mở lại cuộc hội thoại.
@router.get("/history/{session_id}")
def agent_history(
    session_id: str,
    owner: str = Depends(chat_owner),
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    return ok(service.history(session_id, db=db, owner=owner))


# Liệt kê các phiên hội thoại đã lưu.
# Liệt kê các phiên đã lưu cho danh sách lịch sử.
@router.get("/sessions")
def agent_sessions(
    owner: str = Depends(chat_owner),
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    """Every past chat session, newest activity first.

    WHY THIS EXISTS: the chat page shows a "past chats" list so a
    conversation survives closing the tab. The backend already stored
    every turn in MySQL — this endpoint is what makes it reachable.
    """
    return ok(service.sessions(db=db, owner=owner))


# Xóa một phiên và trả trạng thái xóa.
# Chuyển yêu cầu xóa toàn bộ phiên dựa trên mã phiên.
@router.delete("/sessions/{session_id}")
def delete_agent_session(
    session_id: str,
    owner: str = Depends(chat_owner),
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    """Delete one chat session and all of its turns."""
    removed = service.delete_session(session_id, db=db, owner=owner)
    return ok({"session_id": session_id, "deleted": removed})


# Xóa một tin nhắn theo mã định danh.
# Dùng mã tin nhắn để xác định mục cần xóa trong lịch sử.
@router.delete("/messages/{message_id}")
def delete_agent_message(
    message_id: int,
    owner: str = Depends(chat_owner),
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    """Delete a single turn from a chat session."""
    removed = service.delete_message(message_id, db=db, owner=owner)
    return ok({"message_id": message_id, "deleted": removed})
