"""Local glossary. Keep user-supplied examples separate from market observations."""

import math
import re
import unicodedata

from app.agent.domain import TOPICS

GUIDES = {
    **{name: content for name, (_, content) in TOPICS.items()},
    "close": "Giá đóng cửa là mức giá được ghi nhận khi kết thúc phiên. Nếu phiên trước đóng cửa ở 100 và phiên này ở 102, giá tăng 2% so với phiên trước.",
    "session": "Một phiên là một kỳ giao dịch theo lịch của thị trường. Phiên kéo dài từ lúc mở cửa đến lúc đóng cửa, có thể có giờ nghỉ giữa phiên tùy sàn. T+1 là phiên kế tiếp. Nếu thứ Hai là ngày nghỉ thì phiên sau thứ Sáu có thể là thứ Ba.",
    "volume": "Khối lượng giao dịch là số đơn vị được mua bán trong kỳ. Với cổ phiếu, đây là số cổ phiếu đã giao dịch. Khối lượng lớn tự nó chưa cho biết giá tăng hay giảm.",
    "candle": "Mỗi nến biểu diễn một khoảng thời gian. Hai đầu thân nến là giá mở cửa và đóng cửa. Đỉnh và đáy của cả nến cho biết giá cao nhất và thấp nhất trong kỳ.",
    "rsi": "RSI so sánh mức tăng và mức giảm trung bình của giá trên thang 0–100. Thường dùng 70 và 30 làm ngưỡng tham khảo. RSI cao vẫn có thể đi cùng đà tăng kéo dài.",
    "averages": "SMA (trung bình động đơn giản) và EMA (trung bình động hàm mũ) đều làm mượt biến động giá. SMA 20 tính trung bình 20 mức giá đóng cửa gần nhất với trọng số bằng nhau. EMA dành trọng số lớn hơn cho giá gần đây nên thường phản ứng nhanh hơn khi giá thay đổi.",
    "macd": "MACD là chênh lệch giữa EMA ngắn hạn và EMA dài hạn. MACD dương nghĩa là đường trung bình ngắn hạn nằm trên đường dài hạn. Đường tín hiệu là trung bình động của chính MACD.",
    "bollinger": "Dải Bollinger gồm một đường trung bình và hai biên tính theo độ lệch chuẩn của giá. Dải mở rộng khi giá phân tán nhiều hơn. Chạm biên chưa đủ để kết luận giá sẽ đảo chiều.",
    "direction": "Tỷ lệ đúng hướng cho biết mô hình dự báo đúng chiều biến động trong bao nhiêu trường hợp đã kiểm tra. Ví dụ, 52% tương ứng 52 lần đúng trên 100 lần. Đây không phải xác suất giá tăng ở phiên tới. Cần so với một quy tắc đơn giản trên cùng giai đoạn.",
    "error": "MAE là trung bình độ lớn của các sai số, cùng đơn vị với giá. Nếu hai lần dự báo lệch 1 USD và 3 USD thì MAE là 2 USD. Trên cùng tập kiểm tra, MAE càng nhỏ càng tốt. Từng lần vẫn có thể lệch nhiều hơn. RMSE cũng cùng đơn vị giá và chịu ảnh hưởng mạnh hơn từ sai số lớn. MAPE tính sai số tuyệt đối theo phần trăm giá thực tế.",
    "drawdown": "Drawdown là mức giảm của giá trị danh mục so với đỉnh cao nhất đã đạt đến lúc đó. Ví dụ, danh mục tăng từ 80 lên 120 triệu rồi giảm còn 90 triệu. Drawdown khi đó là (120 − 90) / 120 = 25%, dù bạn vẫn lãi 10 triệu so với lúc bắt đầu. Trong kết quả mô phỏng, mức sụt giảm tối đa (max drawdown) là lần giảm sâu nhất trong cả kỳ, kể cả khi chưa bán.",
    "backtest": "Kiểm thử trên dữ liệu lịch sử (backtest) mô phỏng điều gì sẽ xảy ra nếu áp dụng một quy tắc giao dịch trong quá khứ. Hãy so với mua và nắm giữ trong cùng thời gian, xem cả chi phí và mức sụt giảm tối đa.",
    "walk": "Kiểm thử cuốn chiếu (walk-forward) dùng một giai đoạn trước để chọn tham số, sau đó kiểm tra trên giai đoạn tiếp theo. Lặp lại ở nhiều mốc thời gian giúp đánh giá kết quả khi thị trường thay đổi.",
    "sharpe": "Hệ số Sharpe đo lợi suất vượt mức tham chiếu phi rủi ro trên mỗi đơn vị biến động của lợi suất. Khi so sánh, hãy dùng cùng kỳ đánh giá và cùng cách tính.",
    "win": "Tỷ lệ giao dịch có lãi là phần trăm giao dịch kết thúc có lãi. Dù nhiều lần có lãi, tổng vốn vẫn có thể giảm nếu vài lần lỗ quá lớn.",
    "slippage": "Trượt giá là chênh lệch giữa giá dự kiến và giá khớp lệnh. Phí giao dịch là khoản trả riêng cho việc mua hoặc bán. Ví dụ, bạn định mua một cổ phiếu ở 100 USD, khớp ở 100,05 USD và trả 0,10 USD phí. Bạn chi tổng cộng 100,15 USD, trong đó 0,05 USD là phần chênh lệch do trượt giá.",
    "fees": "Phí giao dịch là khoản trả khi mua hoặc bán. Ví dụ, với phí 0,1%, một lệnh mua trị giá 1 triệu đồng tốn 1.000 đồng phí. Khi bán, phí được tính riêng trên giá trị lệnh bán.",
    "hold": "Mua và giữ là mua cổ phiếu từ đầu kỳ rồi giữ đến cuối kỳ. Anchor dùng kết quả này làm mốc để xem việc mua bán theo chiến lược có hiệu quả hơn giữ cùng cổ phiếu trong cùng thời gian hay không.",
    "lakehouse": "Anchor lưu dữ liệu theo ba tầng. Bronze giữ dữ liệu nguồn. Silver chuẩn hóa dữ liệu theo phiên và loại bản ghi trùng. Gold bổ sung chỉ báo và các biến đầu vào cho mô hình. Để biết giá mới đến đâu, hãy xem ngày của phiên gần nhất cho từng mã.",
}

# Dùng chung với bộ tìm tài liệu để hai cách hỏi về giá cuối phiên dẫn đến cùng khái niệm.
CLOSING_PRICE = r"gia dong cua|gia chot (?:phien|cuoi ngay|(?:luc |khi )?ket thuc (?:phien|giao dich))|closing price"

_TOPICS = (
    ("lakehouse", r"lakehouse|bronze|silver|gold|tang du lieu|du lieu qua|(?:ba|3) (?:lop|tang)"),
    ("walk", r"walk[ -]?forward|cuon chieu"),
    ("drawdown", r"draw[ -]?down|mdd|sut giam(?: toi da| lon nhat)?|giam tu dinh"),
    ("sharpe", r"sharpe"), ("win", r"win ?rate|giao dich co lai|ti le thang|ty le thang"),
    ("slippage", r"truot gia|slippage"), ("fees", r"phi giao dich|transaction fees?"),
    ("hold", r"mua va (?:nam )?giu|buy and hold"),
    ("direction", r"dung huong|dung chieu|directional accuracy"),
    ("error", r"mae|rmse|mape"),
    ("rsi", r"rsi"), ("macd", r"macd"), ("bollinger", r"bollinger"),
    ("averages", r"sma|ema|trung binh dong"),
    ("volume", r"khoi luong|volume"), ("candle", r"nen nhat|bieu do nen|candlestick|ohlcv"),
    ("close", CLOSING_PRICE), ("forecast", r"duong du bao|mean forecast"),
    ("session", r"phien giao dich|mot phien|t\+1|trading session"),
    # Tên chức năng thường chỉ là bối cảnh. Ưu tiên thuật ngữ cụ thể trong câu hỏi.
    ("backtest", r"back[- ]?test(?:ing)?|kiem thu chien luoc|mo phong giao dich"),
)


# Chuyển kết quả của join về nơi gọi hàm.
def fold_text(question: str) -> str:
    decomposed = unicodedata.normalize("NFD", question.casefold().replace("đ", "d"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


_ALIASES = [(name, re.compile(r"\b(?:" + "|".join(re.escape(fold_text(s)) for s in aliases) + r")\b"))
            for name, (aliases, _) in TOPICS.items()]


# Tách câu hỏi kiến thức khỏi yêu cầu lấy số liệu của một mã cụ thể.
def guide_request(question: str) -> tuple[str, float | None] | None:
    text = " ".join(fold_text(question).split())
    # Câu hỏi phương pháp huấn luyện có thể nhắc tới giá. Giá ở đây là biến
    # đầu vào hoặc nhãn cần dự đoán, không phải yêu cầu tra mã trên giao diện.
    if (re.search(r"\b(?:train|training|huan luyen|tap hoc|tap train)\b", text)
            and re.search(r"\b(?:ngay mai|phien sau|tuong lai|biet truoc)\b", text)
            and re.search(r"\b(?:vi sao|tai sao|giai thich|duoc khong|dung khong|sai|hop le)\b", text)
            and not re.search(r"\b(?:bao nhieu|hien tai|hom nay|tin tuc)\b", text)):
        return "leakage", None
    if not re.search(r"\b(la gi|la sao|nghia la|y nghia|dinh nghia|khac nhau|khac biet|phan biet|cach doc|"
                     r"vai tro|cong dung|tac dung|de lam gi|lam gi|viec gi|giup gi|ich gi|chua hieu|"
                     r"cang tot|noi de hieu|la the nao|dung de|hoat dong ra sao|hoat dong the nao|"
                     r"cach tinh|tinh (?:nhu )?the nao|tinh ra sao|explain|what (?:is|are)|difference|"
                     r"qua nhung tang nao|giai thich|hieu the nao)\b", text):
        if not re.search(r"\b(?:vi sao|tai sao|lam sao|ly do|sao lai)\b", text):
            return None
        # Câu hỏi nhân quả theo mã phải dựa trên dữ liệu, tránh lấy định nghĩa làm câu trả lời.
        from app.agent.dialogue import instruments
        if instruments(question):
            return None
        # "Giá của" có thể chỉ cả danh mục. Tách phạm vi trước khi tìm một mã riêng lẻ.
        if (re.search(r"\b(?:moi|tat ca|toan bo|mot so|nhieu|vai|du cac) (?:cac )?(?:ma|co phieu)\b", text)
                and re.search(r"\b(?:thieu|khuyet|khong (?:co|du)|chua (?:co|du))\b", text)
                and re.search(r"\b(?:gia|du lieu|phien)\b", text)
                and not re.search(r"\b(?:hom nay|hien tai|bao nhieu|api key|mat khau)\b|\d", text)):
            return "coverage", None
        if re.search(r"\b(?:tang|giam|gia cua|tin tuc|ket qua|lan nay)\b", text):
            return None
        if not (any(pattern.search(text) for _, pattern in _ALIASES)
                or re.search(r"\b(?:lakehouse|bronze|silver|gold|(?:ba|3) (?:lop|tang))\b", text)):
            return None
    if re.search(r"\b(?:mat khau|api key|token|password|bao nhieu file|dung luong)\b", text):
        return None
    if re.search(r"\b(bao nhieu|gan nhat|hien tai|hom nay|latest|today|current)\b", text):
        return None
    if re.search(r"\brsi\b", text):
        number = re.search(r"\brsi\s*(?:=|:|la|bang)?\s*([+-]?\d+(?:[.,]\d+)?)\b", text)
        if number and not re.match(r"\s*(?:phien|ngay|ky)\b", text[number.end():]):
            return "rsi", float(number[1].replace(",", "."))
    if re.search(r"\b(?:giai thich|what is|explain)\b.*\b(?:rsi|macd|ema|sma|gia dong cua)\s+(?:cua|of|for)\b", text):
        return None
    if any(t == "baseline" and pattern.search(text) for t, pattern in _ALIASES):
        return "baseline", None
    for topic, pattern in _TOPICS:
        if re.search(rf"\b(?:{pattern})\b", text):
            return topic, None
    for topic, pattern in _ALIASES:
        if pattern.search(text):
            return topic, None
    return None


def related_questions(topic):
    """Gợi ý ba câu cùng nhóm và tránh hỏi lại đúng chủ đề vừa giải thích."""
    groups = (
        ({"lakehouse", "coverage", "quality", "airflow", "minio", "etl", "docker", "api"},
         {"lakehouse": "Lakehouse", "minio": "MinIO", "airflow": "Airflow", "etl": "ETL"}),
        ({"rag", "function", "embedding", "memory"},
         {"rag": "RAG", "embedding": "Embedding", "function": "Function calling", "memory": "Bộ nhớ hội thoại"}),
        ({"baseline", "error", "leakage", "lstm", "arima", "direction", "forecast"},
         {"error": "MAE", "baseline": "Baseline", "leakage": "Data leakage", "lstm": "LSTM"}),
    )
    for topics, names in groups:
        if topic in topics:
            return [f"{name} là gì?" for key, name in names.items() if key != topic][:3]
    return ["SMA và EMA khác nhau thế nào?", "MAE là gì?", "Drawdown là gì?"]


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
