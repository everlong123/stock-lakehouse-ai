"""Vòng lập kế hoạch thứ hai. Gemini chỉ có thể chọn phương án đọc do backend tạo."""
import json
import logging
import time

from app.agent.evidence import INVALID, reconcile
from app.agent.orchestration import retrieve
from app.core.config import settings

logger = logging.getLogger(__name__)


QUOTES = {"get_market_summary", "query_stock_data"}


def recovered(trace, traces):
    """Chỉ ẩn cảnh báo khi đã có giá hợp lệ cùng mã. Nhật ký vẫn giữ lần lỗi."""
    return (trace["error"] and trace["error"] != INVALID and trace["tool_name"] in QUOTES
            and any(not t["error"] and t["tool_name"] in QUOTES
                    and t["tool_arguments"].get("symbol") == trace["tool_arguments"].get("symbol")
                    for t in traces))


def alternatives(traces):
    """Giữ nguyên đối tượng và kỳ hỏi. Không thay số dự báo thiếu bằng giá thị trường."""
    choices = {}
    seen = {(t["tool_name"], t["tool_arguments"].get("symbol")) for t in traces}
    for trace in traces:
        name, args = trace["tool_name"], trace["tool_arguments"]
        code = args.get("symbol")
        if not code or trace["error"] == INVALID:
            continue
        options = []
        if trace["error"] and name in QUOTES and set(args) <= {"symbol", "price_only"}:
            options = ["query_stock_data" if name == "get_market_summary" else "get_market_summary"]
        if name == "search_documents" and args.get("kind") == "report" and (
                trace["error"] or not trace["tool_result"].get("documents")):
            options = ["get_income_statement", "get_fundamental_metrics"]
        for tool in options:
            if (tool, code) not in seen:
                choices[str(len(choices)+1)] = (tool, {"symbol": code})
                seen.add((tool, code))
    return choices


def review(llm, message, traces, execute, deadline):
    """Tối đa một lượt bổ sung. Không gửi nội dung thô hay lỗi nội bộ vào lời nhắc."""
    if len(traces) >= 6 or deadline-time.monotonic() < 1:
        return 0
    choices = alternatives(traces)
    if not choices:
        return 0
    observations = []
    for trace in traces:
        data = trace["tool_result"]
        status = "error" if trace["error"] else "empty" if data.get("documents") == [] else "ok"
        observations.append({"name": trace["tool_name"], "symbol": trace["tool_arguments"].get("symbol"),
                             "status": status})
    messages = [{"role": "system", "content": (
        "Xem kết quả truy xuất. Chọn đúng một nguồn thay thế phù hợp với câu hỏi bằng choose_followup. "
        "Chọn 0 nếu không có phương án nào đủ căn cứ. Không coi số liệu khác loại là tương đương.")},
        {"role": "user", "content": json.dumps({"question": message, "observations": observations,
                                                "choices": choices}, ensure_ascii=False)}]
    tools = [{"type": "function", "function": {"name": "choose_followup",
              "description": "Chọn nguồn thay thế hoặc dừng.",
              "parameters": {"type": "object", "properties": {"option": {"type": "string",
                             "enum": ["0", *choices]}}, "required": ["option"]}}}]
    try:
        response = llm.chat(messages, tools, deadline=min(deadline, time.monotonic()+settings.agent_planner_seconds))
        call, = response.get("tool_calls") or []
        args = json.loads(call["arguments"])
        if call["name"] != "choose_followup" or set(args) != {"option"} or args["option"] not in choices:
            return 1
        remaining = deadline-time.monotonic()
        if remaining > 0:
            traces.extend(retrieve([choices[args["option"]]], execute, min(remaining, 8)))
            reconcile(traces)
    except Exception as exc:
        logger.info("Dừng vòng bổ sung (%s)", type(exc).__name__)
    return 1


def missing_symbols(explicit, plan):
    """Không trả lời một phần như thể đã tra đủ mọi mã."""
    requested = {args.get("symbol") for _, args in plan if args.get("symbol")}
    if len(explicit) > 1 and requested:
        return [s for s in explicit if s not in requested]
    return []
