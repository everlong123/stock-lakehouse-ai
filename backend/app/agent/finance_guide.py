"""Local glossary. Keep user-supplied examples separate from market observations."""

import math
import re
import unicodedata

GUIDES = {
    "close": "Giá đóng cửa là mức giá được ghi nhận khi kết thúc phiên. Nếu phiên trước đóng cửa ở 100 và phiên này ở 102, giá tăng 2% so với phiên trước.",
    "session": "Một phiên là một kỳ giao dịch theo lịch của thị trường. T+1 trên biểu đồ dự báo là phiên kế tiếp. Nếu thứ Hai là ngày nghỉ thì phiên sau thứ Sáu có thể là thứ Ba.",
    "volume": "Khối lượng giao dịch là số đơn vị được mua bán trong kỳ. Với cổ phiếu, đây là số cổ phiếu đã giao dịch. Khối lượng lớn tự nó chưa cho biết giá tăng hay giảm.",
    "candle": "Mỗi nến biểu diễn một khoảng thời gian. Hai đầu thân nến là giá mở cửa và đóng cửa. Đỉnh và đáy của cả nến cho biết giá cao nhất và thấp nhất trong kỳ.",
    "rsi": "RSI so sánh mức tăng và mức giảm trung bình của giá trên thang 0–100. Thường dùng 70 và 30 làm ngưỡng tham khảo. RSI cao vẫn có thể đi cùng đà tăng kéo dài.",
    "averages": "SMA và EMA đều làm mượt biến động giá. SMA 20 tính trung bình 20 mức giá đóng cửa gần nhất với trọng số bằng nhau. EMA dành trọng số lớn hơn cho giá gần đây nên thường phản ứng nhanh hơn khi giá thay đổi.",
    "macd": "MACD là chênh lệch giữa EMA ngắn hạn và EMA dài hạn. MACD dương nghĩa là đường trung bình ngắn hạn nằm trên đường dài hạn. Đường tín hiệu là trung bình động của chính MACD.",
    "bollinger": "Dải Bollinger gồm một đường trung bình và hai biên tính theo độ lệch chuẩn của giá. Dải mở rộng khi giá phân tán nhiều hơn. Chạm biên chưa đủ để kết luận giá sẽ đảo chiều.",
    "direction": "Tỷ lệ đúng hướng cho biết mô hình dự báo đúng chiều biến động trong bao nhiêu trường hợp đã kiểm tra. Ví dụ, 52% tương ứng 52 lần đúng trên 100 lần. Đây không phải xác suất giá tăng ở phiên tới. Cần so với một quy tắc đơn giản trên cùng giai đoạn.",
    "error": "MAE là trung bình độ lớn của các sai số, cùng đơn vị với giá. Nếu hai lần dự báo lệch 1 USD và 3 USD thì MAE là 2 USD. Từng lần vẫn có thể lệch nhiều hơn. RMSE cũng cùng đơn vị giá và chịu ảnh hưởng mạnh hơn từ sai số lớn. MAPE tính sai số tuyệt đối theo phần trăm giá thực tế.",
    "drawdown": "Mức sụt giảm (drawdown) được tính từ đỉnh vốn đã đạt đến mức vốn sau đó. Từ 120 triệu xuống 90 triệu là giảm 25%. Mức sụt giảm tối đa là lần giảm sâu nhất từ một đỉnh đến đáy tiếp theo trong kỳ.",
    "backtest": "Kiểm thử trên dữ liệu lịch sử (backtest) mô phỏng điều gì sẽ xảy ra nếu áp dụng một quy tắc giao dịch trong quá khứ. Hãy so với mua và nắm giữ trong cùng thời gian, xem cả chi phí và mức sụt giảm tối đa.",
    "walk": "Kiểm thử cuốn chiếu (walk-forward) dùng một giai đoạn trước để chọn tham số, sau đó kiểm tra trên giai đoạn tiếp theo. Lặp lại ở nhiều mốc thời gian giúp đánh giá kết quả khi thị trường thay đổi.",
    "sharpe": "Hệ số Sharpe đo lợi suất vượt mức tham chiếu phi rủi ro trên mỗi đơn vị biến động của lợi suất. Khi so sánh, hãy dùng cùng kỳ đánh giá và cùng cách tính.",
    "win": "Tỷ lệ giao dịch có lãi là phần trăm giao dịch kết thúc có lãi. Dù nhiều lần có lãi, tổng vốn vẫn có thể giảm nếu vài lần lỗ quá lớn.",
    "lakehouse": "Anchor lưu dữ liệu theo ba tầng. Bronze giữ dữ liệu nguồn. Silver chuẩn hóa dữ liệu theo phiên và loại bản ghi trùng. Gold bổ sung chỉ báo và các biến đầu vào cho mô hình. Để biết giá mới đến đâu, hãy xem ngày của phiên gần nhất cho từng mã.",
}

_TOPICS = (
    ("lakehouse", r"lakehouse|bronze|silver|gold|tang du lieu|du lieu qua"),
    ("walk", r"walk[ -]?forward|cuon chieu"),
    ("drawdown", r"drawdown|sut giam toi da|sut giam lon nhat"),
    ("sharpe", r"sharpe"), ("win", r"win rate|giao dich co lai"),
    ("direction", r"dung huong|dung chieu|directional accuracy"),
    ("error", r"mae|rmse|mape"), ("backtest", r"backtest(?:ing)?|kiem thu chien luoc"),
    ("rsi", r"rsi"), ("macd", r"macd"), ("bollinger", r"bollinger"),
    ("averages", r"sma|ema|trung binh dong"),
    ("volume", r"khoi luong|volume"), ("candle", r"nen nhat|bieu do nen|candlestick|ohlcv"),
    ("close", r"gia dong cua|closing price"), ("forecast", r"duong du bao|mean forecast"),
    ("session", r"phien giao dich|mot phien|t\+1|trading session"),
)


# Chuyển kết quả của join về nơi gọi hàm.
def fold_text(question: str) -> str:
    decomposed = unicodedata.normalize("NFD", question.casefold().replace("đ", "d"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


# Vòng for lấy lần lượt từng phần tử trong _TOPICS và gán vào (topic, pattern) để xử lý.
def guide_request(question: str) -> tuple[str, float | None] | None:
    text = fold_text(question)
    if not re.search(r"\b(la gi|nghia la|dinh nghia|khac nhau|phan biet|cach doc|"
                     r"what (?:is|are)|difference|qua nhung tang nao|giai thich|hieu the nao)\b", text):
        return None
    if re.search(r"\b(bao nhieu|gan nhat|hien tai|hom nay|latest|today|current)\b", text):
        return None
    if re.search(r"\brsi\b", text):
        number = re.search(r"\brsi\s*(?:=|:|la|bang)?\s*([+-]?\d+(?:[.,]\d+)?)\b", text)
        if number and not re.match(r"\s*(?:phien|ngay|ky)\b", text[number.end():]):
            return "rsi", float(number[1].replace(",", "."))
    if re.search(r"\b(?:giai thich|what is)\b.*\b(?:rsi|macd|ema|sma|gia dong cua)\s+(?:cua|of|for)\b", text):
        return None
    for topic, pattern in _TOPICS:
        if re.search(rf"\b(?:{pattern})\b", text):
            return topic, None
    return None


# Chuyển kết quả của replace về nơi gọi hàm.
def number_vi(value: float | None, percent: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return "chưa có số liệu"
    return (f"{value:.2%}" if percent else f"{value:.2f}").replace(".", ",")


# Kiểm tra giá trị RSI và diễn giải vùng của chỉ báo. RSI hợp lệ nằm trong khoảng từ 0 đến 100.
def explain_rsi(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "Chưa đủ dữ liệu để tính RSI."
    if not 0 <= value <= 100:
        return "RSI chỉ nhận giá trị từ 0 đến 100. Hãy kiểm tra lại số đã nhập."
    zone = "vùng cao (từ 70)" if value >= 70 else "vùng thấp (đến 30)" if value <= 30 else "vùng trung tính (giữa 30 và 70)"
    return f"RSI {number_vi(value)} nằm trong {zone}. Chỉ báo này không tự xác nhận giá sẽ tăng hay giảm ở phiên tới."
