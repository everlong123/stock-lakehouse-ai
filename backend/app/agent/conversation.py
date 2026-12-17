"""Short conversational turns and explicit dates in Anchor price questions."""

import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.agent.finance_guide import fold_text


def capability_reply(message, selected):
    """Nhận câu hỏi về tính năng trước khi từ viết tắt 'ko' bị hiểu thành mã KO."""
    text = " ".join(fold_text(message).strip(" .?!").split())
    match = re.fullmatch(
        r"(?:(?:ban|anchor|bot|may) )?(?:co (?:the )?)?(?:biet |ho tro |lam )?"
        r"(?P<task>(?:xem |tra |tra cuu |lay )?gia(?: co phieu)?|du bao(?: gia)?|"
        r"(?:tinh |xem )?(?:rsi|macd|chi bao)|phan tich(?: ky thuat)?|so sanh(?: co phieu)?|"
        r"(?:tim |xem |tra )?tin tuc) (?:(?:duoc|dc|hay) )?(?:khong|ko|kh|k|hong|hok|khum|hem)"
        r"(?: (?:ban|a|nhi))?", text)
    if not match or re.search(r"\b(?:KO|K|KH)[?!. ]*$", message) and not re.search(r"\b(duoc|dc|hay)\b", text):
        return None
    # Câu ngắn như 'giá ko' cũng có thể là yêu cầu tra Coca-Cola. Hỏi lại thay vì đoán.
    if text == match["task"] + " ko":
        return {"assistant_message": "Bạn muốn hỏi về mã **KO** (Coca-Cola) hay hỏi mình có hỗ trợ tính năng này?",
                "answer_source": "local", "clarification": True, "tools": [], "tool_count": 0,
                "suggested_questions": [message.strip(" .?!")[:-2] + "KO", "Bạn làm được gì?"]}
    task = match["task"]
    symbol = selected or "AAPL"
    examples = {"du bao": f"Dự báo {symbol} 5 phiên", "so sanh": "So sánh AAPL và FPT",
                "rsi": f"RSI {symbol}", "macd": f"MACD {symbol}", "tin tuc": f"Tin tức {symbol}",
                "phan tich": f"Phân tích kỹ thuật {symbol}", "chi bao": f"Chỉ báo {symbol}"}
    example = next((q for name, q in examples.items() if name in task), f"Giá {symbol} hôm qua")
    return {"assistant_message": f"Có. Bạn muốn xem mã nào? Bạn có thể hỏi “{example}”.",
            "answer_source": "local", "conversation": True, "tools": [], "tool_count": 0,
            "suggested_questions": [example]}


# Nhận diện câu chào và câu hỏi về chính trợ lý để trả lời trực tiếp.
def conversational_reply(message: str, provider: str, symbol: str) -> str | None:
    text = " ".join(re.findall(r"\w+", fold_text(message)))
    if re.fullmatch(r"(?:xin chao |hello |hi )?(?:ban la (?:ai|gi)|ban ten (?:la )?gi|who are you)", text):
        return ("Mình là trợ lý AI của Anchor. Mình có thể tra giá theo ngày, giải thích chỉ báo "
                "và mô phỏng giao dịch trên dữ liệu lịch sử.")
    if re.fullmatch(r"(?:ban )?(?:co )?khoe (?:khong|ko|k|hong|khum)(?: ban)?|how are you", text):
        return "Mình vẫn ổn, cảm ơn bạn đã hỏi! Còn bạn thì sao?"
    if re.fullmatch(r"(?:xin )?chao(?: ban| anh| chi| buoi (?:sang|chieu|toi))?|hello|hi|hey|alo|good (?:morning|afternoon|evening|day)", text):
        return "Chào bạn! Hôm nay bạn muốn tìm hiểu điều gì?"
    if re.fullmatch(r"(?:cam on|thanks|thank you)(?: ban| nhe| nha)?", text):
        return "Không có gì, mình rất vui được giúp bạn!"
    if re.fullmatch(r"(?:ban )?(?:co the )?(?:lam duoc gi|giup gi duoc|lam gi|giup duoc gi|co gi)", text):
        return f"Mình có thể tra giá **{symbol}** hôm qua, đọc RSI, so sánh hai mã hoặc mô phỏng giao dịch."
    if re.search(r"\b(?:gemini|llm|model local|ai local)\b", text) and re.search(
        r"\b(?:ban|anchor|dang dung|dang la|su dung|hay|chay)\b", text
    ):
        if provider == "gemini":
            return ("Anchor đã cấu hình API Gemini để chọn công cụ và diễn giải bằng chứng khi cần. Các câu hỏi quen thuộc "
                    "được xử lý bằng quy tắc cục bộ, kể cả câu này. Giá lấy từ kho dữ liệu của Anchor.")
        return ("Anchor đang xử lý câu hỏi bằng quy tắc và công cụ cục bộ. "
                "Chế độ này không chạy LLM trên máy và không gọi API Gemini.")
    if re.search(r"\brag\b", text) and re.search(r"\b(co|dung|xai|anchor|ban|ho tro)\b", text):
        return ("Anchor có Hybrid RAG. Mình tra giá và dự báo qua các công cụ dữ liệu, "
                "tìm tài liệu bằng từ khóa và vector, rồi kiểm tra nguồn trước khi diễn giải.")
    return None


_WHEN = re.compile(
    r"\b(?:(?P<count>\d+)\s*(?P<unit>ngay|phien|days?|sessions?)\s*(?:truoc|trc|ago)"
    r"|hom qua|hom kia|yesterday|(?P<iso>\d{4}[-/]\d{1,2}[-/]\d{1,2})"
    r"|(?P<vn>(?:ngay\s+)?(?P<day>\d{1,2})(?:\s*[/.-]\s*|\s+thang\s+)(?P<month>\d{1,2})"
    r"(?:(?:\s*[/.-]\s*|\s+nam\s+)(?P<year>\d{1,4})|\s+(?P<spaced_year>\d{4}))?))\b"
)


# Mọi bước nhận diện, tách mã và chọn công cụ đều dùng chung các mốc này.
# Ví dụ 14.12 có thể là ngày, nhưng 14.12% và RSI 14.12 là số đo.
def _time_matches(text: str):
    for match in _WHEN.finditer(text):
        if match["vn"] and not (match["year"] or match["spaced_year"] or match[0].startswith("ngay ")):
            before, after = text[:match.start()], text[match.end():]
            if (re.search(r"(?:[$€₫]|\b(?:rsi|macd|pe|eps|usd|vnd|gia la|gia bang))\s*[:=]?\s*$", before)
                    or re.match(r"\s*(?:%|[$€₫]|(?:usd|vnd|dong|trieu|ty|phien|ngay|diem|lan)\b)", after)
                    or re.search(r"\d[.,]$", before)):
                continue
        yield match


# Xác định ngày hiện tại theo múi giờ Việt Nam để hiểu các cụm như “hôm qua”.
def today_vn() -> date:
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()


# Kiểm tra câu hỏi có nhắc tới mốc thời gian cần dùng khi tra giá hay không.
def has_time_reference(message: str) -> bool:
    return any(_time_matches(fold_text(message)))


# Khi người dùng chỉ sửa ngày, giữ nguyên mọi mốc để quote_time còn phát hiện
# câu mơ hồ. Loại lời đệm ở cả hai phía trước khi ghép lại yêu cầu trước.
def time_correction(message: str) -> str | None:
    text = fold_text(message)
    dates = [match[0] for match in _time_matches(text)]
    if not dates:
        return None
    words = set(re.findall(r"\w+", without_time_reference(text)))
    filler = {"ngay", "vao", "luc", "a", "ah", "nha", "nhe", "nhi", "do", "ay", "oi",
              "the", "con", "vay", "thi", "sao", "xem", "lai", "cho", "toi", "la", "khong",
              "phai", "y", "minh", "muon", "hoi", "thu", "giup", "ban", "nham", "doi",
              "sang", "lay", "moc", "on", "what", "about", "instead", "please"}
    if words <= filler:
        return " ".join(dates)
    return None


# Bỏ cụm chỉ thời gian trước khi phân tích phần còn lại của câu hỏi.
def without_time_reference(message: str) -> str:
    """Exclude shorthand like 'trc' from ticker matching, preserving accents elsewhere."""
    parts = []
    start = 0
    for match in _time_matches(fold_text(message)):
        parts.append(message[start:match.start()])
        start = match.end()
    parts.append(message[start:])
    return " ".join(parts)


# Đổi cách nói về thời gian trong câu hỏi thành tham số tra cứu giá lịch sử.
def quote_time(message: str) -> dict | None:
    """Resolve relative dates against the user's day, never the latest stored row."""
    text = fold_text(message)
    matches = list(_time_matches(text))
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError("Bạn muốn tra giá tại ngày nào? Mình có thể tra từng mốc một.")
    match = matches[0]
    today = today_vn()
    try:
        if match["iso"]:
            target = date(*map(int, re.split(r"[-/]", match["iso"])))
        elif match["vn"]:
            # Khi thiếu năm, dùng năm hiện tại ở Việt Nam và hiển thị đầy đủ ngày phiên.
            year = match["year"] or match["spaced_year"]
            if year and len(year) != 4:
                raise ValueError
            target = date(int(year) if year else today.year, int(match["month"]), int(match["day"]))
        elif match["unit"] in {"phien", "session", "sessions"}:
            offset = int(match["count"])
            if offset > 500:
                raise ValueError
            return {"as_of": today.isoformat(), "sessions_ago": offset}
        else:
            # Python xét match['count'] rồi chỉ tính nhánh được chọn để gán cho days.
            days = int(match["count"]) if match["count"] else (2 if match[0] == "hom kia" else 1)
            target = today - timedelta(days=days)
    except (ValueError, OverflowError):
        raise ValueError("Mốc thời gian không hợp lệ. Bạn hãy nhập ngày theo dạng DD/MM/YYYY hoặc lùi tối đa 500 phiên.") from None
    if target > today:
        if match["vn"] and not (match["year"] or match["spaced_year"]):
            raise ValueError(f"Ngày {target:%d/%m/%Y} chưa tới. Bạn muốn xem ngày {target:%d/%m} của năm nào?")
        raise ValueError("Ngày đó chưa tới nên chưa có giá đóng cửa thực tế.")
    return {"as_of": target.isoformat()}
