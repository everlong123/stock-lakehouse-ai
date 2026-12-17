"""AI agent application service."""

# Hoãn đánh giá kiểu chú thích để giảm phụ thuộc vào thứ tự khai báo.
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout

from sqlalchemy.orm import Session

from app.agent import learning
from app.agent.agent import StockAnalysisAgent
from app.agent.memory import read_context
from app.core.config import settings
from app.core.exceptions import AgentTimeoutError
from app.core.logging_config import get_logger
from app.database.repositories.conversation_repository import ConversationRepository
from app.database.session import check_database_connection

# Gắn tên mô-đun vào log để xác định nguồn thông báo.
logger = get_logger(__name__)
_active_chats = threading.BoundedSemaphore(4)

# Chỉ đọc lại kết quả run_backtest để giải thích số liệu ở lượt sau.
# Kết quả kiểm thử cuốn chiếu có thể rất dài nên bản lưu có giới hạn.
# Giới hạn số ký tự của bản kết quả công cụ được lưu, không giới hạn phản hồi HTTP.
PERSISTED_TOOL_RESULT_LIMIT = 32_000


# Chuẩn bị dữ liệu công cụ ở dạng phù hợp để lưu lịch sử hội thoại.
def _persistable_tool_result(tools: list[dict]) -> str | None:
    """Serialise the tool trace for storage, capped at a sane size.

    WHY A CAP
    ---------
    A ``run_walk_forward`` call returns every window it evaluated. For one
    symbol that is ~70 KB of JSON; across a busy session the transcript
    table becomes the largest thing in MySQL. The full payload is still
    returned to the caller in the HTTP response - only the stored copy is
    trimmed, and the cut is marked so a reader knows it is a summary.
    """
    # Không có công cụ thì không tạo dữ liệu kết quả để lưu.
    if not tools:
        return None
    # Chỉ lấy kết quả từng công cụ; default=str chuyển kiểu không hỗ trợ JSON thành chuỗi.
    payload = json.dumps([item.get("tool_result") for item in tools], default=str)
    if len(payload) <= PERSISTED_TOOL_RESULT_LIMIT:
        return payload
    # Cắt theo số ký tự và thêm dấu báo cắt; chuỗi sau cắt không nhất thiết là JSON hợp lệ.
    kept = payload[:PERSISTED_TOOL_RESULT_LIMIT]
    return (
        f"{kept}\n…[truncated: {len(payload)} characters total, "
        f"stored {PERSISTED_TOOL_RESULT_LIMIT}]"
    )


# Ghi vị trí thực thi của các luồng đang chạy để tìm chỗ bị kẹt khi yêu cầu quá hạn.
def _dump_agent_threads() -> None:
    """Log the stack of every live thread when an agent request times out.

    WHY: the deadline fires on a wall clock, and the worker thread cannot be
    killed. Without a stack dump there is no way to tell whether the stall was
    Python (GIL starvation from the background refresh) or an external wait
    (MinIO pool, the Gemini socket, MySQL). The dump turns a guess into a
    fact, so the fix can target the real blocker.
    """
    import sys
    import traceback

    # Lấy frame hiện tại theo mã định danh luồng để chẩn đoán thời điểm quá hạn.
    frames = sys._current_frames()
    counts: dict[str, int] = {}
    for thread in threading.enumerate():
        frame = frames.get(thread.ident)
        if frame is None:
            continue
        stack = traceback.format_stack(frame)
        # Python xét stack rồi chỉ tính nhánh được chọn để gán cho leaf.
        leaf = stack[-1].strip() if stack else "?"
        # Bucket by the leaf frame so the hot path is visible at a glance.
        key = f"{thread.name} | {leaf}"
        counts[key] = counts.get(key, 0) + 1
    # Ghi thống kê theo số lần xuất hiện giảm dần, sau đó ghi tối đa 10 frame cuối mỗi luồng.
    for key, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        logger.warning("Agent timeout thread state (%s): %s", count, key)

    for thread in threading.enumerate():
        frame = frames.get(thread.ident)
        if frame is None:
            continue
        stack = traceback.format_stack(frame)
        logger.warning(
            "Stack dump for thread %s (alive=%s):\n%s",
            thread.name,
            thread.is_alive(),
            "".join(stack[-10:]),
        )


# Lớp dịch vụ nối agent phân tích với lưu trữ hội thoại và giới hạn thời gian.
class AgentService:
    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.agent.
    def __init__(self) -> None:
        # Tạo agent dùng cho các lượt trò chuyện của dịch vụ.
        self.agent = StockAnalysisAgent()

    # Điều phối câu trả lời và ghi lại cuộc trao đổi theo phiên.
    def chat(self, session_id: str, message: str, symbol: str | None, db: Session | None = None, *,
             owner: str | None = None, on_evidence=None) -> dict:
        started = time.monotonic()
        repository = ConversationRepository(db, owner) if owner and db is not None and check_database_connection() else None
        memory = []
        lookup = None
        if repository:
            try:
                memory = read_context(repository, session_id)
                learned = learning.rules(repository.learned_arguments())
                lookup = learning.resolve(message, memory, learned)
            except Exception as exc:
                db.rollback()
                logger.warning("Unable to read agent context (%s)", type(exc).__name__)
        memory_ms = round((time.monotonic() - started) * 1000)
        first = None

        # Đo số mili giây đã trôi qua và chuyển bằng chứng cho hàm nhận sự kiện nếu nơi gọi đã đăng
        # ký.
        def evidence(text):
            nonlocal first
            first = round((time.monotonic() - started) * 1000)
            if on_evidence:
                on_evidence(text)

        # Chỉ chuyển câu đã chuẩn hóa vào bộ tra cứu. Lịch sử vẫn giữ nguyên lời người dùng.
        if lookup and lookup.confirm:
            result = {"assistant_message": f"Cách hỏi này gần giống lần bạn đã sửa. Bạn muốn xem “{lookup.message}” phải không? "
                      "Chọn gợi ý bên dưới rồi gửi để xác nhận, hoặc nhập lại yêu cầu.",
                      "suggested_questions": [lookup.message], "tools": [], "tool_count": 0, "answer_source": "local"}
        else:
            result = self._reply_with_deadline(lookup.message if lookup else message, symbol, memory, evidence)
        tools = result.get("tools") or []
        message_id = None
        # Lưu tham số theo đúng thứ tự gọi để có thể tra lại đủ mã khi người dùng đổi ngày.
        # Chỉ ghi lịch sử khi có phiên cơ sở dữ liệu và kết nối khả dụng.
        if repository:
            try:
                arguments = [dict(item.get("tool_arguments") or {}) for item in tools]
                answer = result.get("assistant_message")
                if lookup and lookup.verified(tools):
                    if lookup.teaching:
                        # Gắn bài học vào đúng lượt sửa. Xóa lượt này cũng xóa bài học.
                        arguments[0] = {learning.MARKER: [lookup.key, lookup.value], **arguments[0]}
                        answer += "\n\nMình đã ghi nhớ cách hỏi này. Nếu bạn xóa cuộc trò chuyện này, mình cũng sẽ quên lần sửa này."
                    else:
                        # Ghi mẫu đã dùng để người hỏi có thể vô hiệu hóa nó bằng một phiếu chê.
                        arguments[0] = {learning.APPLIED: [lookup.key, lookup.value], **arguments[0]}
                        answer += f"\n\nMình hiểu theo cách bạn đã dạy là “{lookup.message}”."
                record = repository.create(
                    {
                        "session_id": session_id,
                        "selected_symbol": symbol,
                        "user_message": message,
                        "assistant_message": answer,
                        "tool_name": ",".join(item.get("tool_name") or "" for item in tools)[:128] or None,
                        "tool_arguments": json.dumps(arguments, default=str)
                        if tools else (json.dumps({"pending": result["pending"]}) if result.get("pending") else None),
                        "tool_result": _persistable_tool_result(tools),
                    }
                )
                message_id = record.id
                result["assistant_message"] = answer
            # Lỗi lưu lịch sử chỉ được ghi log, không chặn câu trả lời đã tạo.
            except Exception as exc:
                db.rollback()
                logger.warning("Unable to persist agent conversation (%s)", type(exc).__name__)
        total = round((time.monotonic() - started) * 1000)
        timing = {**result.get("timings", {}), "memory_ms": memory_ms, "total_ms": total,
                  "first_content_ms": first if first is not None else total}
        logger.info("Agent usage=%s timings=%s planner=%s source=%s tools=%s failures=%d", result.get("usage"), timing,
                    result.get("planner", "local"), result.get("answer_source"),
                    [t["tool_name"] for t in tools], sum(bool(t.get("error")) for t in tools))
        return {
            "session_id": session_id,
            "message_id": message_id,
            "timings": timing,
            "usage": result.get("usage"),
            "planner": result.get("planner", "local"),
            "assistant_message": result.get("assistant_message"),
            "answer_source": result.get("answer_source"),
            "tools": tools,
            # Forward UI hints the offline / LLM path computed: the chat
            # front-end surfaces them as quick-reply chips + a citation
            # badge ("Đã gọi N tool"). Stripping them here would silently
            # break the UX even though the agent already produced them.
            "suggested_questions": result.get("suggested_questions") or [],
            "tool_count": result.get("tool_count"),
        }

    # Giới hạn thời gian chờ để yêu cầu trò chuyện có thể kết thúc khi Agent xử lý lâu.
    def _reply_with_deadline(self, message: str, symbol: str | None, memory=(), on_evidence=None) -> dict:
        """Run the agent under a wall-clock deadline.

        WHY: the browser aborts the request after 90s and renders "Yêu cầu
        mất quá lâu". Without a server-side deadline the backend keeps
        working on an abandoned request, and that orphaned work competes for
        CPU and MinIO connections with whatever the user asks next - so one
        slow request made the following ones slow too.

        The agent call runs in a worker thread so the HTTP request can be
        answered with a real 504 instead of hanging. A worker thread cannot
        be force-killed in Python, so the thread is left to finish on its own
        (daemon=True means it dies with the process) - but the client gets a
        clear, actionable error rather than an opaque timeout.
        """
        # Giá trị không dương tắt giới hạn và gọi agent trực tiếp.
        timeout = settings.agent_request_timeout_seconds
        # Ở nhánh có return, chuyển kết quả của self.agent.reply về nơi gọi hàm.
        def _work() -> dict:
            if not _active_chats.acquire(blocking=False):
                raise AgentTimeoutError("Agent đang phục vụ các yêu cầu khác. Bạn thử lại sau.")
            try:
                return self.agent.reply(message, default_symbol=symbol, memory=memory, on_evidence=on_evidence)
            finally:
                _active_chats.release()

        if timeout <= 0:
            return _work()

        # Chạy một tác vụ trong luồng riêng để có thể chờ với thời hạn.
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agent-chat")
        try:
            future = executor.submit(_work)
            try:
                return future.result(timeout=timeout)
            # Quá hạn: ghi trạng thái luồng, yêu cầu hủy tác vụ và báo lỗi timeout.
            # cancel() không dừng được tác vụ đã bắt đầu chạy.
            except FuturesTimeout:
                logger.warning(
                    "Agent request exceeded the %ss deadline; returning 504 to the client.",
                    timeout,
                )
                _dump_agent_threads()
                future.cancel()
                raise AgentTimeoutError(
                    f"Yêu cầu vượt quá giới hạn {timeout}s. Backend vẫn đang xử lý — "
                    "hãy thử lại với câu hỏi ngắn hơn hoặc bỏ bớt số mã."
                )
        finally:
            # Do not block on a still-running worker: the thread is daemonic
            # and will be abandoned when the process exits.
            executor.shutdown(wait=False)

    # Lấy các lượt trò chuyện của một phiên và chuyển thời gian sang chuỗi ISO.
    # Đọc dữ liệu của một phiên để giao diện khôi phục các lượt trao đổi.
    def history(self, session_id: str, db: Session | None = None, *, owner: str) -> list[dict]:
        if db is None or not check_database_connection():
            return []
        # Thiếu kết nối trả danh sách rỗng; repository chịu trách nhiệm truy vấn.
        rows = ConversationRepository(db, owner).list_by_session(session_id)
        return [
            {
                "id": row.id,
                "feedback": row.feedback,
                "feedback_reason": row.feedback_reason,
                "session_id": row.session_id,
                "user_message": row.user_message,
                "assistant_message": row.assistant_message,
                "tool_name": row.tool_name,
                "tool_arguments": row.tool_arguments,
                "tool_result": row.tool_result,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]

    # Liệt kê các phiên đã lưu; thiếu kết nối trả danh sách rỗng.
    def sessions(self, db: Session | None = None, *, owner: str) -> list[dict]:
        """Every past chat session, newest activity first.

        WHY THIS EXISTS: the chat page needs a "past chats" list. Without
        it, closing the tab loses the conversation even though the server
        kept every turn in MySQL.
        """
        if db is None or not check_database_connection():
            return []
        return ConversationRepository(db, owner).list_sessions()

    # Xóa toàn bộ lượt của phiên; trả số dòng đã xóa hoặc 0 khi thiếu kết nối.
    def delete_session(self, session_id: str, db: Session | None = None, *, owner: str) -> int:
        """Delete a whole chat session. Returns the number of turns removed."""
        if db is None or not check_database_connection():
            return 0
        return ConversationRepository(db, owner).delete_session(session_id)

    # Xóa một lượt theo mã; trả số dòng đã xóa hoặc 0 khi thiếu kết nối.
    def delete_message(self, message_id: int, db: Session | None = None, *, owner: str) -> int:
        """Delete a single turn. Returns the number of rows removed."""
        if db is None or not check_database_connection():
            return 0
        return ConversationRepository(db, owner).delete_message(message_id)
