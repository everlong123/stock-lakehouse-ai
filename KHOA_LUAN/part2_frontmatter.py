# -*- coding: utf-8 -*-
"""Phan 2: De cuong chi tiet + Muc luc + Danh muc hinh/bang/chu viet tat."""

# Sinh đề cương, mục lục, danh mục hình, bảng và danh sách chữ viết tắt.
from shared import (T, doc, center, left, right, blank, field, SV, GVHD, GVPB, BOMON,
                    KHOA, TRUONG, NGANH, DE_TAI, DE_TAI_CACH, THOI_GIAN, NGAY_KY, KHOA_LUAN, CHUYEN_NGANH,
                    FIG, _set_font, _spacing, _no_autospace, add_complex_field,
                    qn, OxmlElement)
from docx.shared import Cm, Pt

# =====================================================================
#  DE CUONG CHI TIET
# =====================================================================
# Trong thân hàm có lời gọi right('(Ký và ghi rõ họ tên)').
def build_outline():
    T.page_break()
    center("ĐỀ CƯƠNG CHI TIẾT KHÓA LUẬN TỐT NGHIỆP", size=14, bold=True)
    blank(1)
    left(f"Họ và tên sinh viên: {SV[0][0]}", size=13)
    left(f"Mã số sinh viên: {SV[0][1]}", size=13)
    left("Thời gian làm khóa luận tốt nghiệp: Học kỳ 1, năm học 2026 – 2027", size=13)
    left(f"Ngành: {NGANH}", size=13)
    left(f"Chuyên ngành: {CHUYEN_NGANH}", size=13)
    left(f"Tên đề tài: {DE_TAI_CACH}", size=13)
    left(f"Giáo viên hướng dẫn: {GVHD}", size=13)

    T.h2("Nhiệm vụ của khóa luận tốt nghiệp", outline=False)
    T.p("Khóa luận tốt nghiệp được thực hiện theo hai phần: lý thuyết và thực hành, "
        "trong đó phần lý thuyết tập trung nghiên cứu nền tảng kho dữ liệu, mô hình "
        "học máy và các phương pháp đánh giá chiến lược giao dịch; phần thực hành "
        "tập trung thiết kế và cài đặt một nền tảng hoàn chỉnh xử lý dữ liệu chứng "
        "khoán, dự báo giá và kiểm định chiến lược giao dịch.")

    T.h3("a) Phần lý thuyết", outline=False)
    for txt in [
        "Kiến trúc kho dữ liệu: mô hình Medallion ba tầng Bronze – Silver – Gold, "
        "định dạng Parquet phân vùng theo mã cổ phiếu, năm và tháng; nguyên tắc "
        "bất biến (append-only) và khả năng truy vết nguồn gốc dữ liệu.",
        "Quản lý chất lượng dữ liệu: bộ lọc hợp lý giá, phát hiện và sửa lỗi gãy "
        "thang giá do chia tách cổ phiếu, chuẩn hoá múi giờ theo phiên giao dịch "
        "từng sàn, loại bỏ bản ghi trùng lặp và cổng chất lượng bảy lớp.",
        "Mô hình dự báo giá: hồi quy tuyến tính, mô hình ARIMA và mạng nơ-ron hồi "
        "quy LSTM; nguyên tắc chia tập dữ liệu theo thứ tự thời gian, chuẩn hoá "
        "đặc trưng không rò rỉ và dự báo đa bước bằng cơ chế đệ quy.",
        "Phương pháp đánh giá chiến lược: khung backtest trung thực với nguyên tắc "
        "thực thi ở bar kế tiếp, mô phỏng phí giao dịch và trượt giá; phương pháp "
        "kiểm định walk-forward ngoài mẫu; đường cơ sở mua và giữ.",
        "Trợ lý AI: kiến trúc dựa trên cơ chế gọi công cụ (tool calling) cho phép "
        "mô hình ngôn ngữ truy xuất số liệu thật từ hệ thống nghiệp vụ.",
    ]:
        T.bullet(txt, level=0)

    T.h3("b) Phần thực hành", outline=False)
    for txt in [
        "Xây dựng backend FastAPI gồm 71 đường dẫn API thuộc 12 nhóm nghiệp vụ, "
        "lớp nghiệp vụ và lớp truy cập dữ liệu trên hệ quản trị MySQL.",
        "Xây dựng pipeline Bronze → Silver → Gold, hỗ trợ cập nhật tự động tùy cấu hình, "
        "kết nối tám nhà cung cấp dữ liệu thật với cơ chế chuyển đổi dự phòng và "
        "mạch bảo vệ khi nhà cung cấp lỗi.",
        "Xây dựng bộ phân tích gồm ba mô hình dự báo, hai chiến lược giao dịch, "
        "khung kiểm định walk-forward đa mã và công cụ chấm điểm dự báo.",
        "Xây dựng trợ lý AI với 17 công cụ chia theo bốn nhóm, có cơ chế dự phòng "
        "offline và giới hạn ngân sách thời gian hai tầng.",
        "Xây dựng giao diện web gồm bảy trang bằng React, TypeScript, TanStack "
        "Query và Recharts; hỗ trợ đa ngôn ngữ Việt – Anh.",
        "Xây dựng bộ kiểm thử tự động với 1.782 kiểm thử bao phủ các bất biến về kế "
        "toán giao dịch, chấm điểm dự báo và chống rò rỉ dữ liệu.",
    ]:
        T.bullet(txt, level=0)

    T.h2("Mục lục đề cương chi tiết", outline=False)
    left("PHẦN MỞ ĐẦU", size=13, bold=True)
    for x in ["Tính cấp thiết của đề tài", "Mục đích của đề tài",
              "Đối tượng và phạm vi nghiên cứu",
              "Phân tích các công trình có liên quan",
              "Phương pháp nghiên cứu", "Kết quả dự kiến đạt được"]:
        left(x, size=13, indent=0.8)
    left("PHẦN NỘI DUNG", size=13, bold=True)
    for x in ["Chương 1: Khảo sát thực trạng và xác định yêu cầu",
              "Chương 2: Cơ sở lý thuyết",
              "Chương 3: Phân tích và thiết kế hệ thống",
              "Chương 4: Cài đặt và xây dựng hệ thống",
              "Chương 5: Xây dựng bộ dự báo, kiểm chứng chiến lược và trợ lý AI",
              "Chương 6: Kiểm thử và đánh giá kết quả"]:
        left(x, size=13, indent=0.8)
    left("PHẦN KẾT LUẬN", size=13, bold=True)
    for x in ["Kết quả đạt được", "Ưu điểm và hạn chế của đề tài",
              "Hướng phát triển"]:
        left(x, size=13, indent=0.8)
    left("TÀI LIỆU THAM KHẢO", size=13, bold=True)
    left("PHỤ LỤC", size=13, bold=True)

    T.h2("Kế hoạch thực hiện", outline=False)
    plan = [
        ["1", "01/09 – 14/09", "Nghiên cứu đề tài, khảo sát nền tảng tương tự "
         "và xác định bộ nguồn dữ liệu thật", ""],
        ["2", "15/09 – 28/09", "Thiết kế kiến trúc Medallion ba tầng và cấu trúc "
         "chương trình; dựng môi trường phát triển", "Báo cáo đợt 15–18/09"],
        ["3", "29/09 – 12/10", "Cài đặt tầng Bronze: kết nối nhà cung cấp, bộ lọc "
         "hợp lý, ghi Parquet phân vùng", "Khó lấy dữ liệu chứng khoán trực tiếp"],
        ["4", "13/10 – 26/10", "Cài đặt tầng Silver: làm sạch, chuẩn hoá múi giờ, "
         "sửa gãy thang giá, loại bản ghi trùng", ""],
        ["5", "27/10 – 09/11", "Cài đặt tầng Gold: chỉ báo kỹ thuật, đặc trưng giá, "
         "đặc trưng macro và cột đáp án không rò rỉ", "Báo cáo đợt 03–07/11"],
        ["6", "10/11 – 16/11", "Xây dựng hệ quản trị metadata MySQL, cơ chế di trú "
         "và bộ kiểm thử tự động", ""],
        ["7", "17/11 – 23/11", "Cài đặt bộ dự báo: hồi quy tuyến tính, ARIMA và LSTM; "
         "đánh giá trên tập hold-out", ""],
        ["8", "24/11 – 30/11", "Cài đặt khung backtest, hai chiến lược giao dịch và "
         "đường cơ sở mua và giữ", ""],
        ["9", "01/12 – 04/12", "Cài đặt kiểm định walk-forward và phép đo đa mã "
         "trên 102 mã thuộc 14 nhóm thị trường", ""],
        ["10", "05/12 – 08/12", "Xây dựng trợ lý AI với 17 công cụ; hoàn thiện "
         "giao diện bảy trang", ""],
        ["11", "09/12 – 11/12", "Kiểm thử toàn hệ thống, đo hiệu năng, rà soát "
         "chất lượng dữ liệu và hoàn thiện báo cáo", "Kết thúc 11/12/2026"],
    ]
    T.table(["STT", "Thời gian", "Công việc", "Ghi chú"], plan,
            "Kế hoạch thực hiện khóa luận tốt nghiệp",
            widths=[1.3, 3.0, 8.6, 3.1], size=12, numbered=False)
    blank(1)
    left(NGAY_KY)
    right("Người viết đề cương")
    blank(1)
    right(SV[0][0])
    blank(1)
    right("Ý kiến của giáo viên hướng dẫn")
    blank(2)
    right("(Ký và ghi rõ họ tên)")


# =====================================================================
#  MUC LUC
# =====================================================================
# Trong thân hàm có lời gọi add_complex_field trong khối xử lý.
def build_toc():
    """Muc luc chuong: chi truong TOC Word theo Heading 1-4 (Mau-5)."""
    T.page_break()
    center("MỤC LỤC", size=14, bold=True)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    add_complex_field(
        p,
        r'TOC \o "1-3" \h \z \u',
        placeholder="Mở Word → cho phép cập nhật trường (F9) để hiện mục lục.",
        size=13,
    )


# =====================================================================
#  DANH MUC HINH / BANG  (sinh tu dong tu noi dung that)
# =====================================================================
# Trong thân hàm có lời gọi add_complex_field trong khối xử lý.
def build_list_of_figures():
    """Tao trang danh muc hinh va bang. Noi dung duoc sinh tu dong.

    Ham nay duoc goi SAU khi da build xong phan noi dung, va cac trang
    danh muc duoc di chuyen (move) ve truoc danh muc tu viet tat.
    """
    T.page_break()
    center("MỤC LỤC HÌNH ẢNH", size=14, bold=True)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    add_complex_field(
        p,
        r'TOC \h \z \t "TenHinh,1"',
        placeholder="Mở Word → F9 để hiện danh mục hình (style TenHinh).",
        size=13,
    )

    T.page_break()
    center("MỤC LỤC BẢNG", size=14, bold=True)
    p = doc.add_paragraph()
    _spacing(p, line=1.5)
    _no_autospace(p)
    add_complex_field(
        p,
        r'TOC \h \z \t "TenBang,1"',
        placeholder="Mở Word → F9 để hiện danh mục bảng (style TenBang).",
        size=13,
    )


# Trong thân hàm có lời gọi _set_font trong khối xử lý.
def _add_pageref(p):
    """Giu lai ham cu cho phong hop dong (khong dung trong ban moi)."""
    r = p.add_run()
    _set_font(r, size=13)


def _add_pageref(p):
    """Thêm truong PAGEREF tro toi muc tuc (fallback khi field chua cap nhat)."""
    r = p.add_run()
    _set_font(r, size=13)


# =====================================================================
#  DANH MUC CHU VIET TAT
# =====================================================================
# Trong thân hàm có lời gọi T.table trong khối xử lý.
def build_abbreviations():
    T.page_break()
    center("DANH MỤC CÁC TỪ VIẾT TẮT", size=14, bold=True)
    rows = [
        ["AI", "Artificial Intelligence", "Trí tuệ nhân tạo"],
        ["API", "Application Programming Interface", "Giao diện lập trình ứng dụng"],
        ["ARIMA", "Autoregressive Integrated Moving Average",
         "Mô hình chuỗi thời gian tự hồi quy"],
        ["ATH", "All-Time High", "Đỉnh giá cao nhất lịch sử"],
        ["ATR", "Average True Range", "Trung bình biên độ thật"],
        ["ADX", "Average Directional Index", "Chỉ số xu hướng trung bình"],
        ["CRUD", "Create, Read, Update, Delete", "Bốn thao tác cơ bản với dữ liệu"],
        ["CRON", "Cron Job", "Cơ chế chạy tác vụ theo lịch thời gian"],
        ["DA", "Directional Accuracy", "Tỷ lệ dự báo đúng chiều biến động"],
        ["DDL", "Data Definition Language", "Ngôn ngữ định nghĩa dữ liệu"],
        ["DML", "Data Manipulation Language", "Ngôn ngữ thao tác dữ liệu"],
        ["EOD", "End of Day", "Tính đến cuối phiên giao dịch"],
        ["GDP", "Gross Domestic Product", "Tổng sản phẩm quốc gia"],
        ["HTTP", "Hypertext Transfer Protocol", "Giao thức truyền siêu văn bản"],
        ["IQR", "Interquartile Range", "Khoảng tứ phân vị"],
        ["JSON", "JavaScript Object Notation", "Định dạng trao đổi dữ liệu"],
        ["LSTM", "Long Short-Term Memory",
         "Mạng nơ-ron hồi quy có trí nhớ dài hạn"],
        ["MAE", "Mean Absolute Error", "Sai số tuyệt đối trung bình"],
        ["MAPE", "Mean Absolute Percentage Error",
         "Sai số phần trăm tuyệt đối trung bình"],
        ["MDD", "Maximum Drawdown", "Mức sụt giảm lớn nhất"],
        ["MSE", "Mean Squared Error", "Sai số bình phương trung bình"],
        ["OHLCV", "Open, High, Low, Close, Volume",
         "Năm trường dữ liệu giá của một phiên giao dịch"],
        ["OLS", "Ordinary Least Squares", "Bình phương nhỏ nhất thông thường"],
        ["P&L / PnL", "Profit and Loss", "Lãi lỗ trên mỗi giao dịch"],
        ["Parquet", "Apache Parquet", "Định dạng lưu trữ dữ liệu dạng cột"],
        ["RL", "Reinforcement Learning", "Học tăng cường"],
        ["RMSE", "Root Mean Squared Error", "Sai số bình phương trung bình căn bậc hai"],
        ["RSI", "Relative Strength Index", "Chỉ số sức mạnh tương đối"],
        ["S3", "Amazon Simple Storage Service",
         "Dịch vụ lưu trữ đối tượng"],
        ["SARIMA", "Seasonal ARIMA", "ARIMA có thành phần mùa vụ"],
        ["SHA", "Secure Hash Algorithm", "Thuật toán băm bảo mật"],
        ["SMA", "Simple Moving Average", "Đường trung bình động đơn giản"],
        ["SQL", "Structured Query Language", "Ngôn ngữ truy vấn có cấu trúc"],
        ["SSE", "Server-Sent Events", "Cơ chế truyền dữ liệu một chiều từ máy chủ"],
        ["TTL", "Time To Live", "Thời gian sống của một mục trong bộ nhớ đệm"],
        ["UTC", "Coordinated Universal Time", "Giờ quốc tế phối hợp"],
        ["VAE", "Variational Auto-Encoder", "Bộ tự động biến phân tán"],
        ["WAPE", "Weighted Absolute Percentage Error",
         "Sai số phần trăm tuyệt đối có trọng số"],
        ["WMSE", "Weighted Mean Squared Error",
         "Sai số bình phương trung bình có trọng số"],
    ]
    T.table(["Từ viết tắt", "Tiếng Anh", "Ý nghĩa"], rows,
            "Danh mục các từ viết tắt", widths=[3.0, 6.2, 6.8], size=12,
            numbered=False)
