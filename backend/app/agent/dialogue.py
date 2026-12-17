"""Xác định đối tượng được hỏi độc lập với mã do mô hình đề xuất."""

import re

from app.agent.conversation import has_time_reference, quote_time, without_time_reference
from app.agent.finance_guide import fold_text
from app.agent.memory import QUOTES
from app.agent.retrieval import ALIASES
from app.core.constants import SUPPORTED_UNIVERSE

# Chỉ đổi tên doanh nghiệp đã đối chiếu với danh mục. Không suy ra mã từ chữ đầu.
_COMPANIES = {name.casefold(): code for code, name in ALIASES.items() if code in SUPPORTED_UNIVERSE}
_NAME = re.compile(r"\b(?:" + "|".join(map(re.escape, _COMPANIES)) + r")\b", re.I)
_TOKEN = re.compile(r"(?<![\w.^=-])\^?[a-zA-Z0-9]+(?:[.=-][a-zA-Z0-9]+)*(?!\w)")
_ORDINAL = re.compile(r"\b(?:mã|cổ phiếu|con|bên)\s+(?:thứ\s+)?(đầu tiên|đầu|nhất|một|1|hai|2|sau|cuối)\b", re.I)
_REFERENCE = re.compile(r"\b(?:nó|mã đó|mã ấy|mã vừa rồi|cổ phiếu đó|con đó|con này|công ty đó)\b", re.I)


def instruments(message):
    """Giữ thứ tự nhắc tới để 'mã thứ hai' không phụ thuộc thứ tự bảng chữ cái."""
    result = []
    for token in _TOKEN.findall(without_time_reference(message)):
        code = token.upper()
        if code not in SUPPORTED_UNIVERSE or code in result:
            continue
        # Nhiều mã ngắn trùng với từ trong văn nói, ví dụ 'so', 'on', 'ko'.
        if not token.isupper() and (len(code) < 3 or token in {"con", "cho", "hay", "nay", "the", "anh", "ban"}):
            continue
        result.append(code)
    return result


def prior_instruments(memory):
    if not memory:
        return []
    last = memory[0]
    calls = last.get("calls") or [{"args": last.get("args", {})}]
    return list(dict.fromkeys(c["args"]["symbol"] for c in calls if c["args"].get("symbol")))


def clarify(slot, choices=()):
    """Câu hỏi do backend tạo, không đưa số liệu chưa xác thực của mô hình ra giao diện."""
    questions = {
        "symbol": "Bạn muốn xem mã cổ phiếu nào?",
        "date": "Bạn muốn xem phiên nào? Bạn có thể nhập ngày/tháng/năm.",
        "metric": "Bạn muốn so sánh mức thay đổi giá, khối lượng hay chỉ báo nào?",
        "request": "Bạn muốn xem giá, phân tích xu hướng hay tìm hiểu một khái niệm?",
    }
    question = questions.get(slot, questions["request"])
    if slot == "symbol" and choices:
        question = f"Bạn đang nói đến {' hay '.join(choices)}?"
    return {"assistant_message": question, "clarification": True, "pending": slot, "answer_source": "local",
            "suggested_questions": list(choices), "tools": [], "tool_count": 0}


def resolve_references(message, memory):
    """Giải quyết tham chiếu rõ ràng trước khi chọn công cụ. Giữ nguyên câu nếu chưa chắc."""
    message = _NAME.sub(lambda match: _COMPANIES[match[0].casefold()], message)
    codes = prior_instruments(memory)
    text = fold_text(message).strip(" .?!")
    # Khi người dùng tự sửa, loại mã đã phủ định trước khi đếm mã cần tra.
    correction = re.search(r"\b(?:không phải|khong phai)\s+([\w.^=-]+)[, ]+(?:mà là|ma la|mà|ma|là|la)\s+([\w.^=-]+)", message, re.I)
    if correction and correction[1].upper() in SUPPORTED_UNIVERSE:
        code = correction[2].upper()
        if code not in SUPPORTED_UNIVERSE:
            return clarify("symbol")
        message = message[:correction.start()] + code + message[correction.end():]
        if message.strip(" .?!") == code:
            message = f"Giá {code}{prior_date(memory)}"
    # Lưu loại thông tin đang thiếu, tránh suy diễn từ lời văn của trợ lý.
    if memory and memory[0].get("pending") == "symbol" and message.strip().upper() in SUPPORTED_UNIVERSE:
        last = memory[0].get("user_message", "")
        code = message.strip().upper()
        try:
            when = quote_time(last)
        except ValueError:
            return clarify("date")
        suffix = prior_date(memory[1:]) if _REFERENCE.search(last) else ""
        if when:
            suffix = f" {when['sessions_ago']} phiên trước" if when.get("sessions_ago") else f" {when['as_of']}"
        elif "hom nay" in fold_text(last):
            suffix = ""
        if re.search(r"\b(rsi|macd|ky thuat)\b", fold_text(last)):
            return f"Phân tích kỹ thuật {code}" + (suffix if when else "")
        if re.search(r"\b(du bao|forecast)\b", fold_text(last)):
            model = re.search(r"\b(lstm|arima|linear)\b", fold_text(last))
            horizon = re.search(r"\b(\d+)\s*(?:phien|ngay)\b", fold_text(last))
            return f"Dự báo {code}" + (f" {model[1]}" if model else "") + (f" {horizon[1]} phiên" if horizon else "")
        return f"Giá {code}{suffix}"
    # Một đại từ có thể chỉ đúng một mã, nhiều mã hoặc không có tiền đề trong cuộc trò chuyện.
    if _REFERENCE.search(message) and not instruments(message):
        if len(codes) == 1:
            message = _REFERENCE.sub(codes[0], message)
            if (not has_time_reference(message) and not re.search(r"\b(hom nay|hien tai|moi nhat|bay gio)\b", text)
                    and re.search(r"\b(gia|dong cua|khoi luong)\b", text)):
                message += prior_date(memory)
        elif codes or re.search(r"\b(gia|dong cua|khoi luong|du bao|rsi|macd|tang|giam)\b", text):
            return clarify("symbol", codes)
    if len(codes) == 2:
        def replace(match):
            second = match[1].casefold() in {"hai", "2", "sau", "cuối"}
            return codes[int(second)]

        message, count = _ORDINAL.subn(replace, message)
        if count and set(instruments(message)) <= set(codes):
            # Lượt chỉ chọn một bên của phép so sánh kế thừa ngày cũ, trừ khi đã nhập ngày mới.
            code = without_time_reference(message).strip(" ?!.,")
            if code in codes:
                message = "Giá " + message
            if not has_time_reference(message) and "hom nay" not in text and re.search(r"\b(gia|dong cua|khoi luong)\b", fold_text(message)):
                message += prior_date(memory)
    return message


def prior_date(memory):
    if not memory or not all(tool in QUOTES for tool in memory[0].get("tools", [])):
        return ""
    args = memory[0].get("args", {})
    if args.get("sessions_ago"):
        return f" {args['sessions_ago']} phiên trước"
    return f" {args['as_of']}" if args.get("as_of") else ""


def comparison(message, memory):
    """Nhận phép so sánh giá dù câu có từ đệm hoặc đảo vị trí ngày."""
    text = fold_text(message)
    if re.search(r"\b(rsi|macd|chi bao|du bao|mo hinh|tin tuc|loi nhuan|doanh thu|khoi luong|vi sao|tai sao)\b", text):
        return None
    if not re.search(r"\b(so sanh|doi chieu|so voi|compare|ma nao|ben nao|chenh nhau|vs)\b", text):
        return None
    codes = instruments(message)
    if len(codes) == 2:
        return tuple(codes), message
    prior = prior_instruments(memory)
    if not codes and len(prior) == 2 and re.search(r"\b(hai ma|2 ma|trong do|vua roi|ben nao)\b", text):
        return tuple(prior), message if has_time_reference(message) else message + prior_date(memory)
    return None
