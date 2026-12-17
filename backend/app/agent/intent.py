"""Phân loại câu hỏi chỉ đọc bằng câu mẫu và vector cục bộ. Không suy ra mã, vốn hay lệnh."""
import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer

from app.agent import semantic
from app.agent.finance_guide import fold_text

# Các câu ví dụ diễn tả ý định, không chứa dữ liệu giao dịch. Thêm một cách hỏi
# bằng cách thêm ví dụ vào đúng nhóm, không phải thay đổi bộ thực thi.
EXAMPLES = {
    "knowledge": {
        "lakehouse": ("Tổ chức kho thành các tầng để làm gì", "Tại sao cần tách riêng dữ liệu thô và đã xử lý"),
        "coverage": ("Tại sao danh sách cổ phiếu có dữ liệu không đầy đủ", "Số lượng mã mỗi phiên khác nhau vì sao"),
        "leakage": ("Làm sao tránh để mô hình biết trước đáp án", "Tập huấn luyện lẫn thông tin của tập kiểm tra"),
        "airflow": ("Công cụ nào tự xếp lịch chạy các công việc hằng ngày", "Tác vụ phụ thuộc nhau chạy theo thứ tự nào"),
        "baseline": ("Vì sao phải đối chiếu dự đoán với giá hôm trước", "Dự đoán kém hơn dùng lại giá hôm nay thì sao"),
        "error": ("Đọc sai số dự đoán như thế nào cho dễ hiểu", "Giá dự báo lệch giá thật thì đo bằng gì"),
        "win": ("Tính tỉ lệ lệnh có lời thế nào", "Tỷ lệ thắng khi giao dịch nghĩa là gì"),
        "drawdown": ("Rủi ro danh mục giảm từ mức cao nhất được tính thế nào", "Vốn rơi từ đỉnh xuống đáy nghĩa là gì"),
        "rag": ("Trợ lý tìm tài liệu trước khi trả lời bằng cách nào", "Vì sao phải tìm kiếm trước khi sinh câu trả lời"),
        "memory": ("Trợ lý nhớ những gì tôi vừa hỏi bằng cách nào", "Bot nhớ được câu trước nhờ đâu"),
    },
    "review": {
        "compare": ("Nếu mua một lần và không bán thì vốn cuối kỳ thế nào", "Phương án nào hơn giữa chiến lược và giữ cổ phiếu"),
        "summary": ("Cho mình xem lại hiệu quả lần chạy trước", "Kể ngắn gọn kết quả thử nghiệm lúc nãy",
                    "Cuối cùng mình còn lại bao nhiêu tiền", "Kết thúc mô phỏng thì tài khoản còn lại mấy đồng"),
        "risk": ("Tài khoản giảm sâu nhất bao nhiêu phần trăm", "Danh mục từng mất bao nhiêu từ mức cao nhất"),
        "wins": ("Bao nhiêu phần trăm các lệnh kiếm ra tiền", "Số lần giao dịch có lời trong mô phỏng vừa xong"),
    },
}


@lru_cache(maxsize=2)
def _index(scope):
    # Dùng cùng tiền tố query cho cả hai phía vì đang so câu hỏi với câu hỏi.
    pairs = [(key, phrase) for key, examples in EXAMPLES[scope].items() for phrase in examples]
    labels, phrases = zip(*pairs, strict=True)
    encoder = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    sparse = encoder.fit_transform(map(fold_text, phrases))
    return labels, encoder, sparse, semantic.encode(list(phrases), query=True)


def nearest(message, scope):
    """Nếu hai mục gần như nhau, từ chối chọn. Điểm gần nghĩa không phải xác suất đúng."""
    if not 5 <= len(message.split()) <= 36:
        return None
    labels, encoder, sparse, vectors = _index(scope)
    lexical = (sparse @ encoder.transform([fold_text(message)]).T).toarray().ravel()
    query = semantic.encode([message], query=True) if vectors is not None else None
    if query is None:
        scores, threshold, margin = lexical, .52, .12
    else:
        scores = .8 * (vectors @ query[0]) + .2 * lexical
        threshold, margin = .77, .035
    # Lấy câu gần nhất cho từng chủ đề rồi mới so hai chủ đề đứng đầu.
    best = {}
    for key, score in zip(labels, scores, strict=True):
        best[key] = max(score, best.get(key, 0))
    first, second = sorted(best, key=best.get, reverse=True)[:2]
    if best[first] >= threshold and best[first] - best[second] >= margin:
        return first
    return None


def knowledge(message):
    """Chỉ tìm theo nghĩa khi câu hỏi mang tính giải thích và không yêu cầu dữ liệu theo mã."""
    text = fold_text(message)
    if not re.search(r"\b(?:vi sao|tai sao|lam sao|lam gi|nhu the nao|nghia gi|la gi|giai thich|"
                     r"mo ta|cach nao|the nao|de lam gi|bang gi|luon khong|nho.*nho dau)\b", text):
        return None
    if re.search(r"\b(?:gia cua|co phieu cua|hom nay|hien tai|moi nhat|tin tuc|gia [a-z]{2,5} (?:tang|giam)|"
                 r"chay|mua hay ban|backtest|mo phong|bao nhieu|api key|mat khau)\b|\d", text):
        return None
    from app.agent.dialogue import instruments
    return None if instruments(message) else nearest(message, "knowledge")
