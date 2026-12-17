"""Học từ lời sửa trực tiếp. Mẫu chỉ chọn cách tra, không chứa câu trả lời hay giá cũ."""

import json
import math
import re
from dataclasses import dataclass

from app.agent import markets, semantic
from app.agent.conversation import quote_time, without_time_reference
from app.agent.dialogue import instruments
from app.agent.finance_guide import GUIDES, fold_text, guide_request
from app.agent.memory import QUOTES
from app.agent.retrieval import ALIASES
from app.core.constants import SUPPORTED_UNIVERSE

MARKER = "_anchor_learning_v1"
APPLIED = "_anchor_applied_v1"
# Chỉ nhận lời sửa của chính người hỏi. Không lấy phản hồi do Gemini viết làm nhãn.
_CORRECTION = re.compile(r"^(?:y (?:minh|toi|em) la|y la|minh muon noi|toi muon noi)[:, ]+(.+)$")
_PRICE = re.compile(r"(?:(?:cho minh|cho toi) )?(?:xem |tra )?gia (?:cua )?(.+?)"
                    r"(?: nhu nao| nhu the nao| bao nhieu| ra sao| thi sao)?$")
_RESERVED = re.compile(r"\b(?:no|ma do|ma nay|con do|hom nay|thi truong|chi so|co phieu|"
                       r"du bao|rsi|macd|mua|ban|tin tuc|khong|mo phong|phan tich|khoi luong|"
                       r"ky thuat|loi nhuan|so sanh|gia|la gi|vi sao|tai sao)\b")
_COMPANIES = {fold_text(name) for name in ALIASES.values()}
# Chỉ ghi khóa chủ đề, không cho lời sửa của người dùng thay nội dung chuyên môn.
GUIDE_NAMES = {
    "drawdown": "Drawdown", "sharpe": "Sharpe", "win": "Tỷ lệ thắng", "fees": "Phí giao dịch",
    "slippage": "Trượt giá", "hold": "Mua và giữ", "rsi": "RSI", "averages": "SMA và EMA",
    "macd": "MACD", "error": "MAE", "backtest": "Backtest", "lakehouse": "Lakehouse",
    "airflow": "Airflow", "minio": "MinIO", "rag": "RAG", "embedding": "Embedding",
    "leakage": "Data leakage", "lstm": "LSTM", "baseline": "Baseline", "liquidity": "Thanh khoản",
}


def clean(message):
    """Bỏ dấu, khoảng trắng thừa và dấu hỏi để hai cách gõ có cùng khóa."""
    return " ".join(fold_text(message).strip(" .?!\n").split())


def _shape(message):
    """Tách riêng ngày và mã. Ví dụ 'chốt sổ FPT 14/12' thành 'chot so #'."""
    base = clean(without_time_reference(message))
    base = re.sub(r"\b(?:vao ngay|ngay|vao)\b", " ", base)
    base = " ".join(base.split())
    # Lời nhờ lịch sự không làm đổi nghiệp vụ. Giữ lại mọi từ có thể đổi ý định.
    base = re.sub(r"^(?:ban |anchor )?(?:cho minh |cho toi |giup minh |giup toi )?(?:xem )?", "", base)
    base = re.sub(r"(?: (?:giup minh|giup toi|nhe|nha|voi|di|a))+$", "", base)
    codes = instruments(message)
    if len(codes) > 2 or len(base) > 80 or markets.parse_market(message) or markets.named_indexes(message):
        return None, []
    if not codes:
        match = _PRICE.fullmatch(base)
        if not match:
            return None, []
        alias = match[1]
        # Không cho biệt danh chiếm tên thị trường, công ty hay mã chính thức.
        if (not re.fullmatch(r"[a-z]+(?: [a-z]+){1,3}", alias) or markets.parse_market(alias)
                or any(w.upper() in SUPPORTED_UNIVERSE or w in _COMPANIES for w in alias.split())
                or _RESERVED.search(alias)):
            return None, []
        return alias, []
    for code in codes:
        base, count = re.subn(r"(?<![\w.])" + re.escape(code.lower()) + r"(?![\w.])", "#", base)
        if count != 1:
            return None, []
    if (not re.fullmatch(r"[a-z #]+", base) or len(base.replace("#", "").strip()) < 3
            or _RESERVED.search(base) or any(w in _COMPANIES for w in base.split())):
        return None, []
    return base, codes


def rules(rows):
    """Lượt sửa mới nhất thắng. Dữ liệu cũ hoặc hỏng không được biến thành lệnh."""
    result = {}
    for row, rejected in rows:
        try:
            payload = json.loads(row)[0]
            key, value = payload[MARKER] if MARKER in payload else payload[APPLIED]
            if not isinstance(key, str) or not isinstance(value, str):
                continue
            if key.startswith("guide:"):
                valid = re.fullmatch("guide:[a-z ]{3,60}", key) and value in GUIDE_NAMES
            else:
                valid = re.fullmatch("[a-z #]{1,80}", key) and (
                    value == "quote" if "#" in key else value in SUPPORTED_UNIVERSE)
            if valid:
                # Phiếu chê khóa cả các bản cũ của mẫu cho tới khi người dùng dạy lại.
                result.setdefault(key, None if rejected else value)
        except (ValueError, KeyError, TypeError, IndexError):
            continue
    return {key: value for key, value in result.items() if value}


@dataclass(frozen=True)
class Lookup:
    message: str
    key: str
    value: str
    codes: list[str]
    when: dict
    teaching: bool
    confirm: bool = False

    def verified(self, tools):
        """Từng mã phải có giá thật từ công cụ đúng ngày yêu cầu trước khi ghi nhớ."""
        if self.key.startswith("guide:"):
            if len(tools) != 1 or self.value not in GUIDE_NAMES:
                return False
            tool = tools[0]
            data = tool.get("tool_result")
            return (not tool.get("error") and tool.get("tool_name") == "get_public_guide"
                    and tool.get("tool_arguments") == {"topic": self.value}
                    and isinstance(data, dict) and not data.get("error")
                    and data.get("topic") == self.value and data.get("text") == GUIDES[self.value])
        if len(tools) != len(self.codes):
            return False
        for code, tool in zip(self.codes, tools, strict=True):
            data = tool.get("tool_result")
            args = dict(tool.get("tool_arguments") or {})
            # Cờ này chỉ giới hạn số trường trả về, không thay đổi mã hay ngày.
            if args.get("price_only") is True:
                args.pop("price_only")
            if (tool.get("error") or tool.get("tool_name") not in QUOTES or not isinstance(data, dict)
                    or data.get("error") or data.get("symbol") != code or args != {"symbol": code, **self.when}
                    or not data.get("latest_session")):
                return False
            price = data.get("last_close", data.get("close"))
            if type(price) not in (int, float) or not math.isfinite(price) or price <= 0:
                return False
        return True


def _neighbor(key, learned):
    """So các mẫu cùng số mã. Dù gần nghĩa, người dùng vẫn phải xác nhận trước khi tra."""
    candidates = [k for k in learned if not k.startswith("guide:") and k.count("#") == key.count("#")][:32]
    if not candidates or len(key.replace("#", "").strip().split()) < 2:
        return None
    vectors = semantic.encode([key, *candidates], query=True)
    if vectors is None:
        return None
    scores = vectors[1:] @ vectors[0]
    best = int(scores.argmax())
    value = learned[candidates[best]]
    # Nếu hai biệt danh gần như nhau nhưng chỉ hai mã khác nhau, bỏ qua cả hai.
    if scores[best] < 0.90 or any(scores[best] - scores[i] < 0.03 and learned[k] != value
                                 for i, k in enumerate(candidates)):
        return None
    return value


def _guide_lesson(source, correction, learned):
    """Biệt danh thuật ngữ chỉ áp dụng cho câu hỏi định nghĩa chưa biết trong chính tài khoản."""
    match = re.fullmatch(r"(?:giai thich ([a-z ]{3,60})|([a-z ]{3,60}) (?:la gi|la sao))", clean(source))
    if not match or guide_request(source) or instruments(source) or markets.parse_market(source):
        return None
    phrase = match[1] or match[2]
    if re.search(r"\b(?:gia|ma|mua|ban|du bao|tin tuc|hom nay|von|mat khau|api key)\b", phrase):
        return None
    key = "guide:" + phrase
    if correction:
        answer = re.sub(r"^(?:giai thich |hoi ve )| (?:la gi|la sao)$", "", correction[1])
        # Chỉ nhận tên chính xác để một câu dài có nhiều ý không vô tình dạy sai.
        topic = next((k for k, name in GUIDE_NAMES.items() if clean(name) == answer), None)
    else:
        topic = learned.get(key)
    if topic in GUIDE_NAMES:
        return Lookup(f"{GUIDE_NAMES[topic]} là gì?", key, topic, [], {}, bool(correction))
    return None


def resolve(message, memory, learned):
    """Chỉ áp dụng mẫu trùng khớp. Mã và thời điểm luôn lấy lại từ lượt đang xử lý."""
    correction = _CORRECTION.fullmatch(clean(message))
    if (correction and not memory) or (not correction and not learned):
        return None
    source = memory[0].get("user_message", "") if correction else message
    guide = _guide_lesson(source, correction, learned)
    if guide:
        return guide
    key, codes = _shape(source)
    if not key:
        return None
    try:
        when = quote_time(message) or quote_time(source) or {}
    except ValueError:
        return None
    confirm = False
    if correction:
        answer = clean(without_time_reference(correction[1]))
        answer = re.sub(r" (?:vao )?ngay$", "", answer)
        if not codes:
            value = re.sub(r"^(?:gia (?:cua )?|ma )", "", answer).upper()
            if value not in SUPPORTED_UNIVERSE or markets.parse_market(value):
                return None
        else:
            # Không biến sửa sai một mã thành quy tắc đổi mã cho mọi câu sau.
            target = "gia" if len(codes) == 1 else "so sanh"
            full = target + " " + " va ".join(codes).lower()
            if re.sub(r"^(?:xem |tra )", "", answer) not in {target, full}:
                return None
            value = "quote"
    else:
        value = learned.get(key)
        if not value:
            value = _neighbor(key, learned)
            confirm = True
        if not value:
            return None
    codes = codes or [value]
    query = "Giá " + codes[0] if len(codes) == 1 else "So sánh " + " và ".join(codes)
    if when:
        query += f" {when['sessions_ago']} phiên trước" if "sessions_ago" in when else f" {when['as_of']}"
    return Lookup(query, key, value, codes, when, bool(correction), confirm)
