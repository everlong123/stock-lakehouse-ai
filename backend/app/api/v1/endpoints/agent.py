"""AI agent endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_agent_service, get_db
from app.schemas.agent import ChatRequest
from app.schemas.common import ok
from app.services.agent_service import AgentService

router = APIRouter(prefix="/agent", tags=["agent"])


# Gửi nội dung và ngữ cảnh phiên đến dịch vụ hội thoại.
# Chuyển tin nhắn và mã cổ phiếu từ biểu mẫu đến dịch vụ AI Agent.
@router.post("/chat")
def agent_chat(
    payload: ChatRequest,
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    result = service.chat(payload.session_id, payload.message, payload.symbol, db=db)
    return ok(result)


# Đọc lịch sử hội thoại theo mã phiên.
# Trả các lượt trò chuyện thuộc phiên đã chọn để giao diện có thể mở lại cuộc hội thoại.
@router.get("/history/{session_id}")
def agent_history(
    session_id: str,
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    return ok(service.history(session_id, db=db))


# Liệt kê các phiên hội thoại đã lưu.
# Liệt kê các phiên đã lưu cho danh sách lịch sử.
@router.get("/sessions")
def agent_sessions(
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    """Every past chat session, newest activity first.

    WHY THIS EXISTS: the chat page shows a "past chats" list so a
    conversation survives closing the tab. The backend already stored
    every turn in MySQL — this endpoint is what makes it reachable.
    """
    return ok(service.sessions(db=db))


# Xóa một phiên và trả trạng thái xóa.
# Chuyển yêu cầu xóa toàn bộ phiên dựa trên mã phiên.
@router.delete("/sessions/{session_id}")
def delete_agent_session(
    session_id: str,
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    """Delete one chat session and all of its turns."""
    removed = service.delete_session(session_id, db=db)
    return ok({"session_id": session_id, "deleted": removed})


# Xóa một tin nhắn theo mã định danh.
# Dùng mã tin nhắn để xác định mục cần xóa trong lịch sử.
@router.delete("/messages/{message_id}")
def delete_agent_message(
    message_id: int,
    db: Session | None = Depends(get_db),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    """Delete a single turn from a chat session."""
    removed = service.delete_message(message_id, db=db)
    return ok({"message_id": message_id, "deleted": removed})
