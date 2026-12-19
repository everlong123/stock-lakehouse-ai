"""Lớp kiểm soát đầu vào cho Agent.

Mục tiêu của module này là ngăn câu hỏi thiếu thông tin bị gán nhầm vào mã
đang chọn trên giao diện. Module không cố đoán mã, ngày hay phạm vi. Nó chỉ
cho phép router tiếp tục khi các ô bắt buộc đã rõ, còn lại trả về câu hỏi làm
rõ ngắn gọn.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.agent import markets
from app.agent.conversation import has_time_reference, quote_time
from app.agent.dialogue import instruments, prior_instruments
from app.agent.finance_guide import fold_text
from app.core.constants import SUPPORTED_UNIVERSE


@dataclass(frozen=True)
class IntentDecision:
    """Kết quả phân loại tối thiểu dùng để quyết định có cần hỏi lại hay không."""

    family: str
    symbols: tuple[str, ...]
    previous_symbols: tuple[str, ...]
    requires_symbol: bool
    has_scope: bool
    has_time: bool
    confidence: float


# Các câu hỏi này có thể trả lời bằng dữ liệu hệ thống hoặc tài liệu, không cần mã.
_PROJECT_OR_GUIDE = re.compile(
    r"\b(?:đồ án|do an|dự án|du an|hệ thống|he thong|kiến trúc|kien truc|"
    r"công nghệ|cong nghe|tech stack|lakehouse|minio|parquet|api key|"
    r"rag|memory|nhớ|nho|mae|rmse|drawdown|sharpe|tỷ lệ thắng|ty le thang|"
    r"là gì|la gi|giải thích|giai thich|khái niệm|khai niem)\b", re.I,
)

# Các câu hỏi xếp hạng không cần mã riêng. Phạm vi và đơn vị sẽ được router
# kiểm tra trong _ranking_reply trước khi trả kết quả.
_RANKING = re.compile(
    r"\b(?:mã nào|ma nao|cổ phiếu nào|co phieu nao|mã có giá|ma co gia|"
    r"giá thấp nhất|gia thap nhat|giá cao nhất|gia cao nhat|"
    r"thấp tiền|thap tien|rẻ nhất|re nhat|đắt nhất|dat nhat|"
    r"lowest|highest|cheapest|most expensive)\b", re.I,
)

_INDEX_OR_MARKET = re.compile(
    r"\b(?:thị trường|thi truong|market|chỉ số|chi so|vnindex|vn-index|"
    r"s&p\s*500|sp500|dow jones|nasdaq|hang seng)\b", re.I,
)

_FINANCE_OPERATION = re.compile(
    r"\b(?:giá|gia|price|đóng cửa|dong cua|mở cửa|mo cua|khối lượng|khoi luong|"
    r"rsi|macd|sma|ema|bollinger|chỉ báo|chi bao|kỹ thuật|ky thuat|"
    r"xu hướng|xu huong|trend|dự báo|du bao|forecast|lstm|arima|"
    r"backtest|back-test|mô phỏng|mo phong|so sánh|so sanh|compare|"
    r"cổ phiếu|co phieu|mã chứng khoán|ma chung khoan|phân tích|phan tich)\b", re.I,
)

_CONVERSATION = re.compile(
    r"^(?:xin chào|xin chao|hello|hi|hey|alo|cảm ơn|cam on|thanks|"
    r"bạn là ai|ban la ai|who are you|bạn khỏe|ban khoe|how are you)\b", re.I,
)

_NON_DATA_CONVERSATION = re.compile(
    r"\b(?:giải thích lại|giai thich lai|ví dụ đơn giản|vi du don gian|"
    r"không cần tra|khong can tra|chỉ nói|chi noi|nói chuyện|noi chuyen)\b", re.I,
)

_FOLLOW_UP = re.compile(
    r"\b(?:còn|con|vậy|vay|thế|the|nó|no|mã đó|ma do|mã ấy|ma ay|"
    r"tiếp|tiep|ở trên|o tren|cùng mã|cung ma)\b", re.I,
)

_NON_TICKER_WORDS = {
    "APPL", "RSI", "MACD", "SMA", "EMA", "LSTM", "ARIMA", "USD", "VND",
    "MA", "AI", "API", "RAG", "KO", "VN", "US", "HK", "TW", "KS",
}


def _candidate_tickers(message: str) -> tuple[str, ...]:
    """Nhận diện token giống mã để nhường việc xác thực cho router chính.

    Guard không có nhiệm vụ kết luận token đó tồn tại. Với mã lưu trữ ngoài
    danh mục cấu hình, router sẽ kiểm tra lại bằng symbol catalog. Cách này
    giữ được các mã hai ký tự như KO và các mã lịch sử như AVB.
    """
    candidates = []
    for token in re.findall(r"(?<![\w.^=\-])\^?[A-Za-z0-9]+(?:[.=\-][A-Za-z0-9]+)*(?![\w.^=\-])", message):
        upper = token.upper().lstrip("$")
        if upper in _NON_TICKER_WORDS and upper not in SUPPORTED_UNIVERSE:
            continue
        if upper in SUPPORTED_UNIVERSE or token.isupper() and 2 <= len(upper) <= 15:
            if upper not in candidates:
                candidates.append(upper)
    return tuple(candidates)


def decide(message: str, memory: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
           default_symbol: str | None = None) -> IntentDecision:
    """Phân loại câu hỏi ở mức đủ để kiểm tra các ô bắt buộc.

    Đây không phải mô hình dự đoán ý định hoàn chỉnh. Điểm confidence chỉ là
    tín hiệu giải thích cho log và kiểm thử, không được dùng để tự chọn mã.
    """
    text = fold_text(message).strip()
    symbols = tuple(instruments(message)) or _candidate_tickers(message)
    previous = tuple(prior_instruments(memory))
    has_scope = bool(markets.parse_market(message) or _INDEX_OR_MARKET.search(text))
    has_time = has_time_reference(message)

    if _CONVERSATION.search(text) or _NON_DATA_CONVERSATION.search(text):
        family = "conversation"
    elif _PROJECT_OR_GUIDE.search(text) and not _FINANCE_OPERATION.search(text):
        family = "knowledge"
    elif _RANKING.search(text):
        family = "ranking"
    elif has_scope:
        family = "market"
    elif _FINANCE_OPERATION.search(text):
        family = "finance"
    else:
        family = "other"

    # Follow-up chỉ kế thừa một mã nếu lịch sử đã xác định đúng một mã.
    inherited = bool(previous) and len(previous) == 1 and bool(_FOLLOW_UP.search(text))
    # APPL là lỗi gõ phổ biến của AAPL. Chỉ cho phép kế thừa trong trường hợp
    # giao diện đang chọn AAPL, còn mọi mã lạ khác vẫn phải hỏi lại.
    known_typo = bool(default_symbol and default_symbol.upper() == "AAPL"
                      and re.search(r"\bappl\b", text, re.I))
    requires_symbol = family == "finance" and not symbols and not inherited and not known_typo
    confidence = 0.95 if symbols else 0.84 if family in {"ranking", "market", "conversation"} else 0.55
    return IntentDecision(family, symbols, previous, requires_symbol, has_scope, has_time, confidence)


def clarification(message: str, memory: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
                  default_symbol: str | None = None) -> str | None:
    """Trả nội dung hỏi lại khi câu hỏi tài chính chưa đủ thông tin.

    Hàm trả ``None`` cho câu hỏi đã đủ mã, câu hỏi xếp hạng, câu hỏi thị
    trường, câu hội thoại và câu hỏi kiến thức. Các mốc ngày sai vẫn để
    ``conversation.quote_time`` xử lý với thông báo lỗi cụ thể.
    """
    decision = decide(message, memory, default_symbol)
    if decision.family != "finance" or not decision.requires_symbol:
        return None
    try:
        quote_time(message)
    except ValueError as exc:
        return str(exc)

    text = fold_text(message)
    if any(word in text for word in ("backtest", "back-test", "mô phỏng", "mo phong")):
        return "Bạn muốn chạy mô phỏng cho mã nào? Hãy gửi mã, ví dụ **FPT** hoặc **VCB**."
    if decision.has_time:
        return "Bạn muốn tra mã nào ở mốc thời gian đó? Hãy gửi mã, ví dụ **FPT** hoặc **VCB**."
    if any(word in text for word in ("rsi", "macd", "sma", "ema", "bollinger", "chỉ báo", "chi bao", "kỹ thuật", "ky thuat")):
        return "Bạn muốn xem chỉ báo hoặc phân tích kỹ thuật của mã nào? Ví dụ **RSI VCB**."
    if any(word in text for word in ("dự báo", "du bao", "forecast", "lstm", "arima")):
        return "Bạn muốn dự báo mã nào? Hãy gửi mã và số phiên, ví dụ **Dự báo FPT 5 phiên**."
    return "Bạn muốn xem thông tin của mã nào? Hãy gửi mã, ví dụ **Giá FPT** hoặc **Giá VCB**."

