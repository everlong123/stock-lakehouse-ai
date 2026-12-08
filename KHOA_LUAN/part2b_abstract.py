# -*- coding: utf-8 -*-
"""Phan 2b: TOM TAT (Abstract) + TU KHOA + ENGLISH ABSTRACT + KEYWORDS."""

# Tạo nội dung tóm tắt và từ khóa theo hai ngôn ngữ.
from shared import (T, doc, center, left, right, blank, field, SV, GVHD, BOMON,
                    KHOA, TRUONG, DE_TAI, THOI_GIAN, KHOA_LUAN, CHUYEN_NGANH,
                    FIG, _set_font, _spacing, _no_autospace, qn, OxmlElement)
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


# =====================================================================
#  TOM TAT
# =====================================================================
def _abstract_body(lang="vi"):
    """Noi dung tom tat. lang='vi' hoac 'en'."""
    if lang == "vi":
        paras = [
            "Đề tài xây dựng một nền tảng kho dữ liệu và dự báo chứng khoán hoàn "
            "chỉnh, vận hành trên dữ liệu thật của hơn một nghìn mã cổ phiếu thuộc "
            "mười bốn nhóm thị trường trên năm châu lục. Điểm khởi đầu của đề tài "
            "không phải là một mô hình dự báo mới, mà là nhận ra rằng phần lớn các "
            "kết quả dự báo và kiểm thử chiến lược được công bố trên thị trường "
            "không đủ điều kiện để tin được, vì chúng được đo trên dữ liệu mà mô "
            "hình hoặc chiến lược đã “biết” trước.",

            "Về kiến trúc, hệ thống hiện thực mô hình Medallion ba tầng trên nền tảng "
            "lưu trữ đối tượng tương thích S3, định dạng Parquet phân vùng theo mã "
            "cổ phiếu, năm và tháng. Tầng ghi thô bất biến và mang theo tên nhà cung "
            "cấp cùng thời điểm thu thập; tầng làm sạch hiện thực bộ lọc hợp lý, "
            "phát hiện và sửa lỗi gãy thang giá do chia tách cổ phiếu, chuẩn hoá múi "
            "giờ theo phiên giao dịch từng sàn và loại bỏ bản ghi trùng lặp; tầng "
            "phân tích tính toán chỉ báo kỹ thuật và đặc trưng phái sinh. Một cổng "
            "chất lượng bảy lớp chạy theo lịch luân phiên trên tập mã, trả lời câu "
            "hỏi dữ liệu hiện tại trong kho có sạch không và sạch từ khi nào.",

            "Về phân tích, hệ thống cài đặt ba nhóm mô hình dự báo giá gồm hồi quy "
            "tuyến tính, mô hình ARIMA và mạng nơ-ron hồi quy LSTM, cùng một bộ "
            "đánh giá trên tập kiểm tra tách theo thời gian và một sổ kiểm chứng "
            "độc lập cho các dự báo đã công bố. Về kiểm thử chiến lược, đề tài xây "
            "dựng khung backtest trung thực với nguyên tắc thực thi ở bar kế tiếp, "
            "mô phỏng phí giao dịch và trượt giá, đường cơ sở mua và giữ tính trên "
            "đúng những phiên và cùng điều kiện với chiến lược, và phương pháp kiểm "
            "định walk-forward trượt theo thời gian. Cuối cùng, trợ lý AI được xây "
            "dựng theo kiến trúc gọi công cụ với mười bảy công cụ, bảo đảm mọi con "
            "số trong câu trả lời đến từ phép tính thật trên kho dữ liệu.",

            "Kết quả thu được trong đồ án được báo cáo nguyên văn, kể cả khi bất lợi. "
            "Trên tập kiểm tra của AAPL, sai số tuyệt đối trung bình của ba mô hình "
            "nằm trong khoảng 2,99 đến 3,28 đơn vị, còn tỷ lệ đúng hướng chỉ quanh "
            "năm mươi phần trăm – gần như không có kỹ năng dự đoán chiều đi thị "
            "trường vượt quá mức ngẫu nhiên ở tần suất ngày. Phép kiểm định walk-"
            "forward đa mã trên 102 mã và 3.722 cửa sổ kiểm tra cho thấy cả hai "
            "chiến lược đều không vượt được đường cơ sở mua và giữ: trung vị chênh "
            "lệch theo cửa sổ là âm 2,45 phần trăm cho chiến lược giao cắt đường "
            "trung bình động và âm 0,56 phần trăm cho chiến lược chỉ số sức mạnh tương "
            "đối. Điều chiến lược thu được là giảm rủi ro, không phải tăng lợi nhuận: "
            "trung vị sụt giảm lớn nhất là âm 4,71 và âm 2,12 phần trăm so với âm "
            "12,14 phần trăm của đường cơ sở. Kết luận này không đổi theo nhóm thị "
            "trường.",

            "Ý nghĩa của đề tài không nằm ở một con số lợi nhuận đẹp, mà ở việc xây "
            "dựng được một nền tảng đo lường đúng: dữ liệu thật và truy vết được, mô "
            "hình được đánh giá trên dữ liệu chưa từng thấy, và hệ thống dám báo cáo "
            "kết quả bất lợi cho chính mình.",
        ]
        keywords = ("Từ khóa: kho dữ liệu, kiến trúc Medallion, dự báo chứng khoán, "
                    "mạng nơ-ron hồi quy LSTM, kiểm thử chiến lược, kiểm định "
                    "walk-forward, trợ lý AI gọi công cụ.")
    else:
        paras = [
            "This thesis builds an end-to-end stock data lakehouse and forecasting "
            "platform that runs on real market data covering more than one thousand "
            "listed tickers across fourteen market groups on five continents. The "
            "starting point is not a new forecasting model but a recognition that "
            "most published forecasting and trading-strategy results are not yet "
            "reliable, because they are measured on data the model or the strategy "
            "had already seen.",

            "Architecturally, the system implements the three-tier Medallion model on "
            "an S3-compatible object store, using the Apache Parquet columnar format "
            "partitioned by ticker, year and month. The raw tier is append-only and "
            "carries the provider name and collection timestamp; the cleaned tier "
            "implements price plausibility filtering, split-adjustment repair, "
            "exchange-specific session normalisation and de-duplication; the "
            "analytical tier computes technical indicators and derived features. A "
            "seven-layer quality gate runs on a rotating schedule across the symbol "
            "universe and answers whether the data currently in the store is clean, "
            "and since when.",

            "For analysis, the system implements three forecasting model families - "
            "linear regression, ARIMA and an LSTM recurrent network - together with "
            "an evaluator on a chronologically split test set and an independent "
            "verification ledger for already-published forecasts. For strategy "
            "testing, the thesis builds an honest backtest framework with next-bar "
            "execution, transaction-cost and slippage simulation, a buy-and-hold "
            "baseline measured on exactly the same sessions under the same costs, "
            "and a time-sliding walk-forward validation method. Finally, an AI "
            "assistant is built on a tool-calling architecture with seventeen tools, "
            "so that every figure in an answer comes from a real computation over the "
            "lakehouse.",

            "All results are reported verbatim, including the unfavourable ones. On "
            "the AAPL test set, the mean absolute error of the three models falls "
            "between 2.99 and 3.28 units, while directional accuracy stays near fifty "
            "percent, indicating almost no ability to beat random guessing on daily "
            "data. A multi-symbol walk-forward validation over 102 symbols and 3,722 "
            "paired test windows shows that neither strategy beats the buy-and-hold "
            "baseline: the median paired window excess return is minus 2.45 percent "
            "for the moving-average crossover and minus 0.56 percent for the "
            "relative-strength strategy. What the strategies do deliver is reduced "
            "risk rather than higher return: median maximum drawdown is minus 4.71 "
            "and minus 2.12 percent, against minus 12.14 percent for the baseline. "
            "This conclusion holds across market groups.",

            "The contribution of the thesis is therefore not a headline profit figure "
            "but a measurement infrastructure that is honest by construction: real "
            "traceable data, models evaluated on data they have never seen, and a "
            "system willing to report results that are unfavourable to itself.",
        ]
        keywords = ("Keywords: data lakehouse, Medallion architecture, stock price "
                    "forecasting, LSTM recurrent network, strategy backtesting, "
                    "walk-forward validation, AI tool calling.")
    return paras, keywords


def build_abstract():
    """Trang TOM TAT (tieng Viet) + ABSTRACT (English) + tu khoa."""
    for lang, title in (("vi", "TÓM TẮT"), ("en", "ABSTRACT")):
        T.page_break()
        center(title, size=14, bold=True)
        blank(1)
        paras, keywords = _abstract_body(lang)
        for para in paras:
            T.p(para)
        blank(1)
        T.p(keywords, indent=0.0, bold=True)
