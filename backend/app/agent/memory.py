"""Bounded state for follow-ups. Never replay assistant prose as financial evidence."""
import json
import re
from functools import lru_cache
from hashlib import sha256

from app.agent.finance_guide import fold_text
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)
QUOTES = {"query_stock_data", "get_market_summary", "query_historical_price"}
FIELDS = {"symbol", "strategy", "horizon", "model_name", "as_of", "sessions_ago", "topic", "kind"}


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
def compact(name, raw):
    try:
        args = json.loads(raw or "{}")
    except ValueError:
        args = {}
    return {"tools": (name or "").split(",")[:6],
            "args": {k: v for k, v in args.items() if k in FIELDS and isinstance(v, str | int)
                     and len(str(v)) <= 40} if isinstance(args, dict) else {}}


# Tra các lượt thuộc đúng người dùng và hội thoại. Khi thiếu trong Redis, đọc chúng từ cơ sở dữ liệu.
def read_context(repository, session_id):
    # Only the IDs still visible to this owner may be served from Redis.
    url = settings.agent_redis_url
    # Python xét url rồi chỉ tính nhánh được chọn để gán cho ids.
    ids = repository.recent_ids(session_id) if url else []
    if ids:
        prefix = sha256(f"{repository.owner}:{session_id}".encode()).hexdigest()
        keys = [f"anchor:turn:{prefix}:{i}" for i in ids]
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
                    entries[idx] = json.dumps(compact(row.tool_name, row.tool_arguments))
                    cache.setex(keys[idx], 900, entries[idx])
            return [json.loads(v) for v in entries if v]
        except Exception as exc:
            logger.warning("Agent memory fallback (%s)", type(exc).__name__)
    return [compact(row.tool_name, row.tool_arguments) for row in repository.recent_tools(session_id)]


# Dùng công cụ và mã ở lượt trước để hiểu câu hỏi nối tiếp. Ba giá trị trả về gồm câu hỏi đã làm rõ, mã
# được chọn và mã vừa hỏi giá.
def resolve(message, memory, selected):
    """Explicit names still win in the ticker extractor. Only inherit on follow-ups."""
    if not memory:
        return message, selected, None
    last = memory[0]
    args = last["args"]
    symbol = args.get("symbol")
    tools = last["tools"]
    # Python xét len(tools) == 1 and tools[0] in QUOTES rồi chỉ tính nhánh được chọn để gán cho previous.
    previous = symbol if len(tools) == 1 and tools[0] in QUOTES else None
    text = fold_text(message).strip(" .?!")
    if symbol and re.match(r"^(con |the |vay |tai sao|vi sao|ma do|ma nay|no |rsi\b|macd\b|giai thich them)", text):
        selected = symbol
    switch = re.fullmatch(r"(?:con|the)\s+(\^?[a-z0-9.=-]{1,15})(?: thi sao)?", text)
    if switch and switch[1] in {"gia", "rsi", "macd", "tin", "no"}:
        return message, selected, previous
    if switch and previous:
        # Tra 'as_of' trong args. Nếu thiếu khóa, when nhận ''.
        when = args.get("as_of", "")
        if args.get("sessions_ago"):
            when = f"{args['sessions_ago']} phiên trước"
        message = f"Giá {switch[1].upper()} {when}".strip()
    elif switch and "calculate_indicators" in tools:
        message = f"Phân tích kỹ thuật {switch[1].upper()}"
    return message, selected, previous
