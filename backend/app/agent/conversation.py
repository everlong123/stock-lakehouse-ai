"""Short conversational turns and explicit dates in Anchor price questions."""

import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.agent.finance_guide import fold_text


# Nhận diện câu chào và câu hỏi về chính trợ lý để trả lời trực tiếp.
def conversational_reply(message: str, provider: str, symbol: str) -> str | None:
    text = " ".join(re.findall(r"\w+", fold_text(message)))
    if re.fullmatch(r"(?:xin chao |hello |hi )?(?:ban la (?:ai|gi)|ban ten (?:la )?gi|who are you)", text):
        return ("Mình là trợ lý AI của Anchor. Mình có thể tra giá theo ngày, giải thích chỉ báo "
                "và mô phỏng giao dịch trên dữ liệu lịch sử.")
    if re.fullmatch(r"(?:ban )?(?:co )?khoe (?:khong|ko|k|hong|khum)(?: ban)?|how are you", text):
        return "Mình vẫn ổn, cảm ơn bạn đã hỏi! Còn bạn thì sao?"
    if re.fullmatch(r"(?:xin )?chao(?: ban| anh| chi| buoi (?:sang|chieu|toi))?|hello|hi|hey|alo|good (?:morning|afternoon|evening|day)", text):
        return f"Chào bạn! Bạn muốn xem thông tin về **{symbol}** hay hỏi chuyện khác?"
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
    r"|hom qua|hom kia|yesterday|(?P<iso>\d{4}-\d{2}-\d{2})|(?P<vn>\d{1,2}/\d{1,2}/\d{4}))\b"
)


# Xác định ngày hiện tại theo múi giờ Việt Nam để hiểu các cụm như “hôm qua”.
def today_vn() -> date:
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()


# Kiểm tra câu hỏi có nhắc tới mốc thời gian cần dùng khi tra giá hay không.
def has_time_reference(message: str) -> bool:
    return bool(_WHEN.search(fold_text(message)))


# Bỏ cụm chỉ thời gian trước khi phân tích phần còn lại của câu hỏi.
def without_time_reference(message: str) -> str:
    """Exclude shorthand like 'trc' from ticker matching, preserving accents elsewhere."""
    match = _WHEN.search(fold_text(message))
    return message[:match.start()] + " " + message[match.end():] if match else message


# Đổi cách nói về thời gian trong câu hỏi thành tham số tra cứu giá lịch sử.
def quote_time(message: str) -> dict | None:
    """Resolve relative dates against the user's day, never the latest stored row."""
    text = fold_text(message)
    matches = list(_WHEN.finditer(text))
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError("Bạn muốn tra giá tại ngày nào? Mình có thể tra từng mốc một.")
    match = matches[0]
    today = today_vn()
    try:
        if match["iso"]:
            target = date.fromisoformat(match["iso"])
        elif match["vn"]:
            target = datetime.strptime(match["vn"], "%d/%m/%Y").date()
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
        raise ValueError("Ngày đó chưa tới nên chưa có giá đóng cửa thực tế.")
    return {"as_of": target.isoformat()}
