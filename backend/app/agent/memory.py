"""Bounded state for follow-ups. Never replay assistant prose as financial evidence."""
import json
import re
from functools import lru_cache
from hashlib import sha256

from app.agent.backtest_context import snapshot
from app.agent.conversation import time_correction
from app.agent.finance_guide import fold_text
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)
QUOTES = {"query_stock_data", "get_market_summary", "query_historical_price"}
FIELDS = {"symbol", "market", "strategy", "horizon", "model_name", "as_of", "sessions_ago", "topic", "kind", "initial_capital"}


# Kết nối Redis với thời gian chờ ngắn. Decorator lru_cache cho phép các lượt sau dùng lại đối tượng kết
# nối cho cùng URL.
@lru_cache(maxsize=2)
def _client(url):
    from redis import Redis
    from redis.backoff import NoBackoff
    from redis.retry import Retry
    return Redis.from_url(url, socket_connect_timeout=0.05, socket_timeout=0.05,
                          retry=Retry(NoBackoff(), 0), decode_responses=True)


# Đọc chuỗi JSON thành dữ liệu Python rồi giữ những tham số ngắn cần cho câu hỏi nối tiếp, như mã và ngày.
def compact(name, raw, user_message=None, assistant_message=None):
    try:
        args = json.loads(raw or "{}")
    except (ValueError, TypeError):
        args = {}
    names = (name or "").split(",")[:6]
    # Lượt mới lưu tham số từng công cụ. Lượt cũ chỉ có một bộ tham số.
    entries = args if isinstance(args, list) else [args]
    calls = []
    for tool, values in zip(names, entries):
        if tool and isinstance(values, dict):
            calls.append({"name": tool, "args": {
                k: v for k, v in values.items() if k in FIELDS and isinstance(v, str | int | float)
                and not isinstance(v, bool) and len(str(v)) <= 40
            }})
    state = {"tools": [n for n in names if n], "args": calls[0]["args"] if calls else {}}
    if not name and isinstance(args, dict):
        pending = args.get("pending")
        if pending in ("symbol", "metric", "date", "request", "backtest"):
            state["pending"] = pending
        elif isinstance(pending, dict) and type(pending.get("review_of")) is int and pending["review_of"] > 0:
            state["review_of"] = pending["review_of"]
        # Chỉ giữ mã và chiến lược đã xác định. Số vốn phải do người dùng nhập lại.
        elif (isinstance(pending, dict) and pending.get("slot") == "capital"
              and pending.get("strategy") in ("ma_crossover", "rsi_strategy")
              and isinstance(pending.get("symbol"), str)
              and re.fullmatch(r"\^?[A-Z0-9.=-]{1,15}", pending["symbol"])):
            state["pending"] = {k: pending[k] for k in ("slot", "symbol", "strategy")}
    if calls:
        state["calls"] = calls
    if user_message:
        state["user_message"] = user_message[:1200]
    if assistant_message:
        state["assistant_message"] = assistant_message[:1800]
    return state


def _row_context(row):
    # Vẫn cần nguyên văn câu hỏi để hiểu lời sửa “Ý mình là ...” ở lượt sau.
    if getattr(row, "feedback", None) == "down":
        return compact(None, None, row.user_message)
    state = compact(row.tool_name, row.tool_arguments, getattr(row, "user_message", None),
                    getattr(row, "assistant_message", None))
    if state["tools"] == ["run_backtest"]:
        state["snapshot"] = snapshot(getattr(row, "tool_result", None), state["args"])
        state["run_id"] = getattr(row, "id", None)
    # Với hội thoại cũ, tìm lại cặp mã trong câu người dùng đã nhập.
    if len(state["tools"]) == 2 and all(t in QUOTES for t in state["tools"]) and len(state.get("calls", [])) == 1:
        from app.agent.agent import _comparison_pair
        pair = _comparison_pair(state.get("user_message", ""))
        if pair:
            state["calls"] = [{"name": name, "args": {**state["args"], "symbol": symbol}}
                              for name, symbol in zip(state["tools"], pair)]
    return state


# Tra các lượt thuộc đúng người dùng và hội thoại. Khi thiếu trong Redis, đọc chúng từ cơ sở dữ liệu.
def read_context(repository, session_id):
    # Only the IDs still visible to this owner may be served from Redis.
    url = settings.agent_redis_url
    # Python xét url rồi chỉ tính nhánh được chọn để gán cho ids.
    recent = repository.recent_ids(session_id) if url else []
    if recent:
        ids = [i for i, _ in recent]
        prefix = sha256(f"{repository.owner}:{session_id}".encode()).hexdigest()
        keys = [f"anchor:turn:v6:{prefix}:{i}:{vote == 'down'}" for i, vote in recent]
        try:
            cache = _client(url)
            entries = cache.mget(keys)
            # Trong biểu thức tạo missing, (i, value) lần lượt nhận từng phần tử của zip(ids, entries,
            # strict=True). Phần if giữ lại các phần tử thỏa điều kiện.
            missing = [i for i, value in zip(ids, entries, strict=True) if not value]
            if missing:
                rows = repository.recent_tools(session_id, missing)
                for row in rows:
                    idx = ids.index(row.id)
                    entries[idx] = json.dumps(_row_context(row))
                    cache.setex(keys[idx], 900, entries[idx])
            return [json.loads(v) for v in entries if v]
        except Exception as exc:
            logger.warning("Agent memory fallback (%s)", type(exc).__name__)
    return [_row_context(row) for row in repository.recent_tools(session_id)]


# Dùng công cụ và mã ở lượt trước để hiểu câu hỏi nối tiếp. Ba giá trị trả về gồm câu hỏi đã làm rõ, mã
# được chọn và mã vừa hỏi giá.
def resolve(message, memory, selected):
    """Explicit names still win in the ticker extractor. Only inherit on follow-ups."""
    if not memory:
        return message, selected, None
    correction = time_correction(message)
    last = memory[0]
    if correction:
        # Có thể vừa nhập sai ngày rồi sửa lại. Chỉ bỏ qua các lượt sửa ngày
        # chưa gọi được công cụ, dừng ngay khi gặp chủ đề khác.
        for turn in memory:
            last = turn
            if turn["tools"] or not time_correction(turn.get("user_message", "")):
                break
    args = last["args"]
    symbol = args.get("symbol")
    tools = last["tools"]
    previous = symbol if len(tools) == 1 and tools[0] in QUOTES else None
    text = fold_text(message).strip(" .?!")
    if correction and tools and all(tool in QUOTES for tool in tools):
        calls = last.get("calls") or [{"name": tools[0], "args": args}]
        symbols = [call["args"].get("symbol") for call in calls]
        if len(symbols) == len(tools) and all(symbols):
            if len(symbols) == 2:
                return f"So sánh {symbols[0]} và {symbols[1]} {correction}", symbols[0], None
            if len(symbols) == 1:
                return f"Giá {symbol} {correction}", symbol, symbol
        return message, selected, None
    if symbol and re.match(r"^(con |the |vay |tai sao|vi sao|ma do|ma nay|no |rsi\b|macd\b|giai thich them)", text):
        selected = symbol
    switch = re.fullmatch(r"(?:con|the)\s+(\^?[a-z0-9.=-]{1,15})(?: thi sao)?", text)
    if switch and switch[1] in {"gia", "rsi", "macd", "tin", "no"}:
        return message, selected, previous
    if switch and tools and all(tool in QUOTES for tool in tools):
        # Tra 'as_of' trong args. Nếu thiếu khóa, when nhận ''.
        when = args.get("as_of", "")
        if args.get("sessions_ago"):
            when = f"{args['sessions_ago']} phiên trước"
        message = f"Giá {switch[1].upper()} {when}".strip()
    elif switch and "calculate_indicators" in tools:
        message = f"Phân tích kỹ thuật {switch[1].upper()}"
    elif switch and "forecast_stock" in tools and switch[1] not in {"lstm", "arima", "linear"}:
        message = f"Dự báo {switch[1].upper()} {args.get('model_name', 'linear_regression')} {args.get('horizon', 5)} phiên"
    elif switch and "compare_models" in tools:
        message = f"So sánh mô hình {switch[1].upper()}"
    if symbol and "forecast_stock" in tools:
        horizon = re.fullmatch(r"(?:con|the|vay|doi sang)?\s*(?:t\+(\d+)|(\d+)\s*(?:phien|ngay))(?: thi sao)?", text)
        if horizon:
            message = f"Dự báo {symbol} {args.get('model_name', 'linear_regression')} {horizon[1] or horizon[2]} phiên"
        model_switch = re.fullmatch(r"(?:con|the|vay)?\s*(lstm|arima|linear(?: regression)?)(?: thi sao)?", text)
        if model_switch:
            model = "linear_regression" if model_switch[1].startswith("linear") else model_switch[1]
            message = f"Dự báo {symbol} {model} {args.get('horizon', 5)} phiên"
    return message, selected, previous
