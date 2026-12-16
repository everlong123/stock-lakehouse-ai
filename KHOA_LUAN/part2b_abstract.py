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
# Trả về 2 giá trị theo thứ tự paras, keywords.
def _abstract_body(lang="vi"):
    """Noi dung tom tat. lang='vi' hoac 'en'."""
    if lang == "vi":
        paras = [
            "Khóa luận xây dựng nền tảng kho dữ liệu chứng khoán và công cụ đo "
            "mô hình dự báo, chiến lược giao dịch trên dữ liệu thật. Hệ thống nạp "
            "966 mã thuộc 14 nhóm thị trường. Em không đề xuất mô hình dự báo mới; "
            "mục tiêu là đo đúng: không đánh giá trên dữ liệu mô hình đã thấy.",

            "Kho dữ liệu theo Medallion ba tầng, lưu Parquet trên object storage "
            "tương thích S3, phân vùng theo mã, năm, tháng. Bronze ghi thô kèm "
            "nguồn và thời điểm. Silver lọc giá bất hợp lý, sửa gãy thang do chia "
            "tách, chuẩn múi giờ theo sàn, loại trùng. Gold tính chỉ báo kỹ thuật "
            "và đặc trưng. Cổng chất lượng bảy lớp chạy luân phiên trên tập mã.",

            "Ba mô hình dự báo: hồi quy tuyến tính, ARIMA, LSTM; đánh giá trên tập "
            "tách theo thời gian. Backtest khớp lệnh ở phiên sau, có phí và trượt "
            "giá, so với mua-và-giữ trên cùng phiên. Walk-forward trượt cửa sổ theo "
            "thời gian. Trợ lý AI gọi 17 công cụ; số liệu lấy từ kho, không tự sinh.",

            "Trên tập kiểm tra AAPL, MAE ba mô hình khoảng 2,99–3,28; tỷ lệ đúng "
            "hướng quanh 50%, tức gần mức đoán ngẫu nhiên trên bar ngày. Walk-forward "
            "102 mã, 3.722 cửa sổ: hai chiến lược không vượt mua-và-giữ (trung vị "
            "chênh lệch −2,45% giao cắt SMA và −0,56% RSI). Điểm thu được là giảm "
            "sụt giảm (trung vị MDD −4,71% và −2,12% so với −12,14% của mua-và-giữ). "
            "Kết luận giữ khi tách theo nhóm thị trường.",

            "Đóng góp chính là nền tảng đo: dữ liệu có nguồn, mô hình chỉ đánh giá "
            "ngoài mẫu, kết quả xấu vẫn được ghi trong báo cáo.",
        ]
        keywords = ("Từ khóa: kho dữ liệu, kiến trúc Medallion, dự báo chứng khoán, "
                    "mạng nơ-ron hồi quy LSTM, kiểm thử chiến lược, kiểm định "
                    "walk-forward, trợ lý AI gọi công cụ.")
    else:
        paras = [
            "This thesis builds an end-to-end stock data lakehouse and forecasting "
            "platform that runs on real market data covering 966 "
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


# Vòng for lấy lần lượt từng phần tử trong (('vi', 'TÓM TẮT'), ('en', 'ABSTRACT')) và gán vào (lang,
# title) để xử lý.
def build_abstract():
    """Trang TOM TAT (tieng Viet) + ABSTRACT (English) + tu khoa."""
    for lang, title in (("vi", "TÓM TẮT"), ("en", "ABSTRACT")):
        T.part_title(title)
        paras, keywords = _abstract_body(lang)
        for para in paras:
            T.p(para)
        blank(1)
        T.p(keywords, indent=0.0, bold=True)
