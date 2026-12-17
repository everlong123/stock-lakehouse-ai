"""AI agent endpoints."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from queue import SimpleQueue
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_agent_service, get_db
from app.database.repositories.conversation_repository import ConversationRepository
from app.schemas.agent import ChatRequest, FeedbackRequest
from app.schemas.common import ok
from app.services.agent_service import AgentService

router = APIRouter(prefix="/agent", tags=["agent"])
_streams = ThreadPoolExecutor(max_workers=6, thread_name_prefix="anchor-stream")


# Chuyển kết quả của hexdigest về nơi gọi hàm.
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


# FastAPI gọi hàm này khi nhận yêu cầu POST tại đường dẫn con '/chat/stream'.
@router.post("/chat/stream")
def stream_chat(payload: ChatRequest, owner: str = Depends(chat_owner),
                service: AgentService = Depends(get_agent_service)):
    """Send only checked facts, then the final answer. Never stream raw model output."""
    events = SimpleQueue()

    # Xử lý lượt trò chuyện trong phiên cơ sở dữ liệu rồi chuyển sự kiện cho luồng gửi kết quả về
    # trình duyệt.
    def run():
        try:
            with contextmanager(get_db)() as db:
                result = service.chat(payload.session_id, payload.message, payload.symbol, db=db,
                                      owner=owner, on_evidence=lambda text: events.put({"evidence": text}))
            events.put({"data": result})
        except Exception:
            events.put({"error": "Anchor chưa hoàn thành yêu cầu. Bạn thử lại sau nhé."})

    # Trong thân hàm có lời gọi _streams.submit(run).
    def stream():
        _streams.submit(run)
        while True:
            event = events.get()
            yield json.dumps(jsonable_encoder(event), ensure_ascii=False) + "\n"
            if "evidence" not in event:
                break

    return StreamingResponse(stream(), media_type="application/x-ndjson",
                             headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store",
                                      "Content-Encoding": "identity"})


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


@router.put("/messages/{message_id}/feedback")
def rate_message(message_id: int, payload: FeedbackRequest, owner: str = Depends(chat_owner),
                 db: Session | None = Depends(get_db)) -> dict:
    """Cập nhật phiếu của chính trình duyệt đã gửi câu hỏi. Không gọi mô hình."""
    if db is None:
        raise HTTPException(503, "Chưa kết nối được kho hội thoại.")
    row = ConversationRepository(db, owner).rate(message_id, payload.feedback, payload.reason)
    if row is None:
        raise HTTPException(404, "Không tìm thấy câu trả lời.")
    return ok({"id": row.id, "feedback": row.feedback, "feedback_reason": row.feedback_reason})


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
