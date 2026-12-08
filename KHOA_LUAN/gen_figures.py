# -*- coding: utf-8 -*-
"""Sinh hinh minh hoa cho khoa luan tot nghiep HCMUTE - He thong Stock Lakehouse AI.

Phong cach: sang, thoang, chu doc, dung cho in A4 1 kem (anh rong 16 cm).
Nguyen tac:
  - Moi khung co tieu de ro rang, khong de chu chong nhau
  - Mui ten co nhan, khong cat qua khung
  - Chuc nhan chi tiet dua xuong chu thich ben duoi
"""
# Tạo sơ đồ minh họa kiến trúc, luồng xử lý và các cơ chế được mô tả trong khóa luận.
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.family"] = "Arial"
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "custom"

# ---- Bang mau
C_TEXT = "#1A2E44"
C_MUTED = "#5A6B7C"
C_BORDER = "#C7D2DC"
C_BG = "#F8FAFC"
C_WHITE = "#FFFFFF"

C_BLUE = "#2C5F8D"
C_GREEN = "#3E7C4B"
C_ORANGE = "#B7791F"
C_PURPLE = "#6B46C1"
C_RED = "#C53030"
C_TEAL = "#0F766E"


# ---------------------------------------------------------------- helpers
def box(ax, x, y, w, h, text="", fc=C_WHITE, ec=C_BORDER, fs=9, bold=False,
        tc=C_TEXT, lw=1.25, rounding=0.02, zorder=2, ls="-"):
    p = FancyBboxPatch((x, y), w, h,
                       boxstyle=f"round,pad=0.010,rounding_size={rounding}",
                       linewidth=lw, edgecolor=ec, facecolor=fc,
                       zorder=zorder, linestyle=ls)
    ax.add_patch(p)
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color=tc, zorder=zorder + 1,
                linespacing=1.4)
    return (x, y, w, h)


def arrow(ax, p1, p2, color="#7A8CA0", lw=1.25, rad=0.0, ls="-", zorder=1,
          head=12):
    a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=head,
                        linewidth=lw, color=color,
                        connectionstyle=f"arc3,rad={rad}",
                        linestyle=ls, zorder=zorder, shrinkA=1, shrinkB=1)
    ax.add_patch(a)
    return a


def label(ax, x, y, text, fs=7.6, color=C_MUTED, ha="center", va="center",
          bold=False, rot=0, zorder=5, style="normal"):
    ax.text(x, y, text, ha=ha, va=va, fontsize=fs, color=color, rotation=rot,
            fontweight="bold" if bold else "normal", zorder=zorder,
            linespacing=1.35, style=style)


def newfig(w=12, h=7.2):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    return fig, ax


def title(ax, text, y=95, fs=13.5, sub=None):
    ax.text(50, y, text, ha="center", va="center", fontsize=fs,
            fontweight="bold", color=C_TEXT, zorder=6)
    if sub:
        ax.text(50, y - 5.4, sub, ha="center", va="center", fontsize=8.6,
                color=C_MUTED, zorder=6)


def caption(ax, text, y=3.4, fs=8.2, color=C_MUTED):
    ax.text(50, y, text, ha="center", va="center", fontsize=fs, color=color,
            zorder=6, style="italic")


def save(fig, name, dpi=220):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white",
                pad_inches=0.12)
    plt.close(fig)
    print("saved", os.path.basename(path))


def band(ax, x, y, w, h, text, color, sub=None):
    """Khung nhom: vien mau dac, dai chu nho mau ben trong."""
    box(ax, x, y, w, h, "", fc=C_BG, ec=color, lw=1.5)
    ax.add_patch(Rectangle((x, y + h - 1.4), w, 1.4, color=color, zorder=3))
    label(ax, x + 1.6, y + h - 3.2, text, fs=9.6, bold=True, color=color,
          ha="left")


# ================================================================ Hinh 1
# Kien truc tong the - 4 khoi, tach ro rang
def fig_architecture():
    fig, ax = newfig(13.4, 7.4)
    title(ax, "Kiến trúc tổng thể của hệ thống Stock Lakehouse AI",
          sub="Kiến trúc phân tầng: trình duyệt  ·  máy chủ ứng dụng  ·  nơi lưu trữ  ·  nguồn dữ liệu")

    # ================= TRINH DUYET =================
    band(ax, 2.5, 20, 21, 68, "TRÌNH DUYỆT", C_BLUE)
    box(ax, 4.5, 68, 17, 15.5,
        "React 18 + Vite 5\nTypeScript · TailwindCSS\nTanStack Query · Recharts",
        fc=C_WHITE, ec=C_BLUE, fs=7.8)
    label(ax, 13, 65, "7 trang người dùng", fs=7.8, bold=True, color=C_BLUE)

    pages = ["Tổng quan", "Dữ liệu thị trường", "Phân tích kỹ thuật",
             "Huấn luyện & so sánh mô hình", "Đánh giá chiến lược",
             "Trợ lý AI", "Trạng thái hệ thống"]
    box(ax, 4.5, 24, 17, 39, "", fc=C_WHITE, ec=C_BORDER)
    label(ax, 13, 60.5, "Danh sách trang", fs=7.4, bold=True, color=C_MUTED)
    for i, pg in enumerate(pages):
        yy = 56.5 - i * 4.3
        ax.add_patch(Rectangle((5.6, yy - 1.5), 1.1, 1.1, color=C_BLUE,
                               zorder=4, alpha=0.75))
        label(ax, 14.2, yy - 1.0, pg, fs=7.3, ha="left", color=C_TEXT)

    # ================= MAY CHU UNG DUNG =================
    band(ax, 26, 8, 42, 80, "MÁY CHỦ ỨNG DỤNG · PYTHON 3.11", C_GREEN)

    box(ax, 27.5, 72.5, 12.5, 11, "FastAPI\n77 route\n12 nhóm API",
        fc="#E8F5E9", ec=C_GREEN, fs=7.8, bold=True)
    box(ax, 41.5, 72.5, 12.5, 11, "Lớp nghiệp vụ\n12 module\nservice",
        fc="#E8F5E9", ec=C_GREEN, fs=7.8)
    box(ax, 55.5, 72.5, 11, 11, "AI Agent\n17 tool\n4 nhóm",
        fc="#FFF4E5", ec=C_ORANGE, fs=7.6, bold=True)

    # 3 nhom chuc nang
    fn = [
        (27.5, "Dự báo", "Linear Regression\nARIMA (5,1,0)\nLSTM (PyTorch)", C_BLUE),
        (41.5, "Backtest", "MA Crossover (20,50)\nRSI Strategy (14)\nWalk-forward đa mã", C_PURPLE),
        (55.5, "Chỉ báo", "SMA · EMA · RSI\nMACD · Bollinger\nATR · ADX", C_TEAL),
    ]
    for x0, t, s, c in fn:
        box(ax, x0, 57, 12.5, 12, "", fc=C_WHITE, ec=c, lw=1.3)
        label(ax, x0 + 6.25, 66.3, t, fs=8.2, bold=True, color=c)
        label(ax, x0 + 6.25, 61.6, s, fs=7.1, color=C_TEXT)

    box(ax, 27.5, 42, 39, 11.5,
        "Lakehouse Medallion  ·  Bronze → Silver → Gold   |   "
        "Cổng chất lượng 7 lớp",
        fc="#F3E9FB", ec=C_PURPLE, fs=7.9, bold=True)

    box(ax, 27.5, 28, 39, 10.5,
        "Hàng đợi nền & điều phối\nCron scheduler · Request Gate · Process Pool · Cache LRU",
        fc="#FFF8E1", ec=C_ORANGE, fs=7.6)

    # ================= NOI LUU TRU =================
    band(ax, 71, 34, 26.5, 54, "NƠI LƯU TRỮ", "#0277BD")
    box(ax, 73, 66, 22.5, 17,
        "MinIO  (S3-compatible)\nBucket: bronze / silver / gold\nĐịnh dạng Parquet",
        fc="#E1F5FE", ec="#0277BD", fs=7.8)
    box(ax, 73, 50, 22.5, 12,
        "MySQL 8\nMetadata · sổ dự báo\nSổ kiểm chứng",
        fc="#E1F5FE", ec="#0277BD", fs=7.8)
    label(ax, 84.2, 43.5, "Sổ kiểm chứng dự báo: mỗi dự báo\nđều được chấm điểm bằng giá đóng cửa thật",
          fs=7.0, color=C_MUTED)

    # ================= NGUON DU LIEU =================
    band(ax, 71, 8, 26.5, 22, "NGUỒN DỮ LIỆU", C_ORANGE)
    box(ax, 73, 11.5, 22.5, 14.5,
        "8 nhà cung cấp\nYahoo (2) · Finnhub · Alpha Vantage\nStooq · SSI iBoard · web · multi",
        fc="#FFF4E5", ec=C_ORANGE, fs=7.5)

    # ================= MUI TEN =================
    # trinh duyet <-> may chu
    arrow(ax, (23.5, 62), (27.5, 74), color=C_BLUE)
    label(ax, 25.4, 71.5, "REST", fs=6.8, color=C_BLUE, bold=True)
    arrow(ax, (27.5, 70), (23.5, 55), color="#9AAABD")
    label(ax, 25.4, 58.5, "JSON", fs=6.8, color=C_MUTED)

    # may chu <-> noi luu
    arrow(ax, (66.5, 76), (73, 76), color=C_BLUE)
    label(ax, 69.7, 78.6, "ghi Parquet", fs=6.6, color=C_MUTED)
    arrow(ax, (73, 62), (66.5, 70), color=C_BLUE)
    label(ax, 69.7, 68.0, "ghi metadata", fs=6.6, color=C_MUTED)
    arrow(ax, (73, 53), (66.5, 61), color="#9AAABD")
    label(ax, 69.7, 58.6, "đọc", fs=6.6, color=C_MUTED)

    # noi luu <-> nguon du lieu
    arrow(ax, (84.2, 26), (84.2, 34), color=C_ORANGE)
    label(ax, 87.5, 30, "nạp EOD", fs=6.8, color=C_ORANGE, ha="left")

    # trong may chu: xuong
    arrow(ax, (33.7, 72.5), (33.7, 69.5), color="#9AAABD")
    arrow(ax, (47.7, 72.5), (47.7, 69.5), color="#9AAABD")
    arrow(ax, (61.0, 72.5), (61.0, 69.5), color="#9AAABD")
    arrow(ax, (47.0, 57), (47.0, 53.5), color="#9AAABD")
    arrow(ax, (47.0, 42), (47.0, 38.5), color="#9AAABD")
    arrow(ax, (47.0, 28), (47.0, 24.5), color="#9AAABD")
    arrow(ax, (40.0, 47.8), (52.0, 47.8), color=C_PURPLE)
    label(ax, 46.0, 49.6, "chấm chất lượng", fs=6.6, color=C_PURPLE)

    caption(ax, "Mũi tên xám: luồng nội bộ trong máy chủ  ·  Mũi tên màu: giao tiếp giữa các khối",
            y=3.0)
    save(fig, "fig01_kien_truc_tong_the.png")


# ================================================================ Hinh 1b (moi)
# Kien truc phan tang - dung cho chuong 4 (thay cho Hinh 6 trung)
def fig_deployment():
    fig, ax = newfig(13.4, 7.2)
    title(ax, "Kiến trúc triển khai trên môi trường vận hành",
          sub="Sơ đồ thành phần hạ tầng và luồng xử lý theo chu kỳ ngày")

    # Hang 1: ha tang
    band(ax, 2.5, 62, 95, 26, "TẦNG HẠ TẦNG", "#0277BD")
    infra = [
        (4.5,  "Máy chủ ứng dụng", "FastAPI + Uvicorn\nPython 3.11", C_GREEN),
        (28.5, "Kho đối tượng", "MinIO\nS3-compatible", "#0277BD"),
        (52.5, "Cơ sở dữ liệu", "MySQL 8\nMetadata + dự báo", "#0277BD"),
        (76.5, "Bộ nhớ đệm", "Cache LRU\ntrong bộ nhớ", C_ORANGE),
    ]
    for x0, t, s, c in infra:
        box(ax, x0, 65.5, 21, 19, "", fc=C_WHITE, ec=c, lw=1.3)
        label(ax, x0 + 10.5, 81.5, t, fs=9.0, bold=True, color=c)
        label(ax, x0 + 10.5, 71.5, s, fs=7.8, color=C_TEXT)

    # Hang 2: xu ly
    band(ax, 2.5, 28, 95, 30, "TẦNG XỬ LÝ", C_PURPLE)
    steps = [
        ("1 · Nạp dữ liệu", "Batch EOD\n2 lần/ngày"),
        ("2 · Làm sạch", "Bronze → Silver\n→ Gold"),
        ("3 · Chấm chất lượng", "7 lớp kiểm tra\nghi vào _quality.json"),
        ("4 · Dự báo", "3 mô hình\ncho phiên kế tiếp"),
        ("5 · Kiểm chứng", "Chấm điểm bằng\ngiá đóng cửa thật"),
    ]
    w = 17.2
    for i, (t, s) in enumerate(steps):
        x0 = 5.5 + i * (w + 2.2)
        box(ax, x0, 32, w, 21, "", fc=C_WHITE, ec=C_PURPLE, lw=1.3)
        ax.add_patch(Rectangle((x0, 32), w, 1.3, color=C_PURPLE, zorder=4))
        label(ax, x0 + w / 2, 49.5, t, fs=8.4, bold=True, color=C_PURPLE)
        label(ax, x0 + w / 2, 39.5, s, fs=7.5, color=C_TEXT)
        if i < len(steps) - 1:
            arrow(ax, (x0 + w + 0.2, 42.5), (x0 + w + 2.0, 42.5), color=C_PURPLE)

    # Hang 3: dich vu ngoai
    band(ax, 2.5, 8, 95, 16, "DỊCH VỤ NGOÀI & GIAO DIỆN", C_ORANGE)
    box(ax, 5.5, 11, 27, 10, "8 nhà cung cấp dữ liệu EOD",
        fc="#FFF4E5", ec=C_ORANGE, fs=7.8)
    box(ax, 36.5, 11, 27, 10, "Gemini API (tool calling)\n+ đường dự phòng cục bộ",
        fc="#FFF4E5", ec=C_ORANGE, fs=7.8)
    box(ax, 67.5, 11, 27, 10, "Giao diện React 18\n7 trang · Tiếng Việt & English",
        fc="#E8F5E9", ec=C_GREEN, fs=7.8)

    arrow(ax, (32, 16), (36.5, 16), color=C_ORANGE)
    arrow(ax, (63.5, 16), (67.5, 16), color=C_ORANGE)

    caption(ax, "Mỗi vòng chạy đều ghi log có mốc thời gian UTC vào backend/logs/scheduled_jobs.log",
            y=3.6)
    save(fig, "fig15_kien_truc_trien_khai.png")


# ================================================================ Hinh 2
# Luong du lieu 3 tang
def fig_dataflow():
    fig, ax = newfig(13.6, 7.4)
    title(ax, "Luồng dữ liệu ba tầng theo kiến trúc Medallion",
          sub="Mỗi tầng có một trách nhiệm riêng: ghi thô  ·  làm sạch  ·  dựng đặc trưng")

    # Nguon
    box(ax, 1.5, 40, 13, 24,
        "11 NHÀ CUNG CẤP\nYahoo · Finnhub\nAlpha Vantage\nSSI iBoard · CafeF",
        fc="#FFF4E5", ec=C_ORANGE, fs=7.3, bold=True)

    tiers = [
        (17.5, 21, "TẦNG BRONZE", "Ghi thô · bất biến (append-only)", C_BLUE, [
            ("Kiểm tra hợp lý", "plausibility guard\n2 mốc tham chiếu"),
            ("Ghi Parquet", "partition:\nsymbol=/year=/month="),
            ("Dedupe phiên", "loại giao dịch\ntrùng trong ngày"),
            ("Lineage", "_lineage.json\nnguồn + thời điểm"),
        ]),
        (42.0, 21, "TẦNG SILVER", "Làm sạch · chuẩn hoá", C_GREEN, [
            ("Loại dòng hỏng", "OHLC sai · vol ≤ 0"),
            ("Chuẩn hoá múi giờ", "UTC + session\ntheo sàn giao dịch"),
            ("Scale repair", "sửa giá do\nchia tách cổ phiếu"),
            ("Ghi _errors/", "bản ghi lỗi\nđược giữ lại"),
        ]),
        (66.5, 23, "TẦNG GOLD", "Phân tích · sẵn sàng dùng", C_PURPLE, [
            ("Chỉ báo kỹ thuật", "SMA EMA RSI MACD\nBollinger"),
            ("Đặc trưng giá & nâng cao", "ATR ADX momentum\nVPVR nến"),
            ("Đặc trưng macro", "USD/VND · vàng · dầu\nphân loại regime"),
            ("Target an toàn", "target_close_next\n= close.shift(-1)"),
        ]),
    ]

    for x0, w, name, sub, col, items in tiers:
        band(ax, x0, 12, w, 74, name, col)
        label(ax, x0 + w / 2, 81.5, sub, fs=7.6, color=C_MUTED)
        for i, (t, s) in enumerate(items):
            y = 68 - i * 14.5
            fc = "#FDE7E9" if "Target" in t else C_WHITE
            ec = C_RED if "Target" in t else C_BORDER
            box(ax, x0 + 2, y, w - 4, 11.5, "", fc=fc, ec=ec, lw=1.2)
            label(ax, x0 + w / 2, y + 8.4, t, fs=7.8,
                  bold=True, color=C_RED if "Target" in t else C_TEXT)
            label(ax, x0 + w / 2, y + 3.6, s, fs=6.9, color=C_MUTED)

    # Mu i ten giua cac tang
    arrow(ax, (14.5, 52), (17.5, 52), color=C_ORANGE)
    label(ax, 16, 55, "nạp", fs=7.0, color=C_ORANGE, bold=True)
    arrow(ax, (38.5, 52), (42.0, 52), color=C_BLUE)
    label(ax, 40.2, 55, "làm\nsạch", fs=6.6, color=C_BLUE, bold=True)
    arrow(ax, (63.0, 52), (66.5, 52), color=C_GREEN)
    label(ax, 64.7, 55, "đặc\ntrưng", fs=6.6, color=C_GREEN, bold=True)

    # Vong quay truy vet nguoc
    arrow(ax, (78, 12), (28, 12), color=C_ORANGE, rad=0.16)
    label(ax, 53, 6.0,
          "Truy vết ngược: từ một dòng dữ liệu ở tầng Gold về đúng bản ghi ở tầng Bronze đã tạo ra nó",
          fs=8.0, color="#8A5A10", bold=True)

    save(fig, "fig02_luong_du_lieu_3_tang.png")


# ================================================================ Hinh 3
# So do use case
def fig_usecase():
    fig, ax = newfig(13.0, 7.4)
    title(ax, "Sơ đồ Use Case tổng quát của hệ thống",
          sub="Mối quan hệ giữa bốn tác nhân bên ngoài và các nhóm chức năng bên trong")

    # ---- Tac nhan
    actors = [
        (2.5, 70, "NGƯỜI DÙNG", "Khách hàng", C_ORANGE),
        (2.5, 48, "QUẢN TRỊ VIÊN", "Admin", C_ORANGE),
        (2.5, 26, "BỘ ĐẾM THỜI GIAN", "Cron scheduler", C_BLUE),
        (2.5, 8, "TRỢ LÝ AI", "Gemini + tool calling", C_PURPLE),
    ]
    for x0, y0, t, s, c in actors:
        box(ax, x0, y0, 15, 16, "", fc="#FFF4E5" if c == C_ORANGE else
            ("#EAF2FB" if c == C_BLUE else "#F3E9FB"), ec=c, lw=1.4)
        label(ax, x0 + 7.5, y0 + 11.5, t, fs=8.2, bold=True, color=c)
        label(ax, x0 + 7.5, y0 + 5.5, s, fs=7.4, color=C_MUTED)

    # ---- He thong
    box(ax, 26, 4, 71, 90, "", fc="#FBFCFD", ec="#4A6B8A", lw=1.6)
    label(ax, 61.5, 89.5, "HỆ THỐNG STOCK LAKEHOUSE AI", fs=11.5, bold=True, color=C_TEXT)

    # ---- Nhom chuc nang
    groups = [
        (30, 60, 31, 25, "CHỨC NĂNG NGƯỜI DÙNG", C_BLUE, [
            "Xem bảng giá & dữ liệu thị trường",
            "Phân tích kỹ thuật (SMA/EMA/RSI/MACD)",
            "Huấn luyện & so sánh 3 mô hình dự báo",
            "Chạy backtest & walk-forward",
            "Hỏi đáp qua trợ lý AI (17 công cụ)",
        ]),
        (64, 60, 29, 25, "CHỨC NĂNG QUẢN TRỊ", C_PURPLE, [
            "Quản lý pipeline nạp dữ liệu",
            "Giám sát cổng chất lượng 7 lớp",
            "Theo dõi trạng thái & tài nguyên hệ thống",
        ]),
        (30, 32, 31, 24, "TÁC VỤ TỰ ĐỘNG", C_BLUE, [
            "Nạp dữ liệu EOD 2 lần/ngày",
            "Dự báo phiên kế tiếp → MySQL",
            "Chấm điểm dự báo bằng giá thật",
        ]),
        (64, 32, 29, 24, "TRUY VẾT & KIỂM CHỨNG", C_PURPLE, [
            "Sổ dự báo đã công bố",
            "Sổ kiểm chứng dự báo",
            "Ma trận truy vết yêu cầu",
        ]),
    ]
    for x0, y0, w, h, name, col, items in groups:
        box(ax, x0, y0, w, h, "", fc=C_WHITE, ec=col, lw=1.35)
        ax.add_patch(Rectangle((x0, y0 + h - 1.3), w, 1.3, color=col, zorder=4))
        label(ax, x0 + 1.4, y0 + h - 3.0, name, fs=8.4, bold=True, color=col, ha="left")
        for i, it in enumerate(items):
            yy = y0 + h - 6.2 - i * 4.4
            ax.add_patch(Rectangle((x0 + 1.8, yy - 0.9), 0.9, 0.9, color=col,
                                   zorder=4, alpha=0.7))
            label(ax, x0 + 3.6, yy - 0.5, it, fs=7.2, ha="left", color=C_TEXT)

    # ---- Mu i ten
    arrow(ax, (17.5, 78), (30, 78), color=C_ORANGE)
    arrow(ax, (17.5, 74), (30, 71), color=C_ORANGE)
    arrow(ax, (17.5, 56), (64, 74), color=C_PURPLE, rad=-0.12)
    arrow(ax, (17.5, 34), (30, 46), color=C_BLUE)
    arrow(ax, (17.5, 30), (30, 40), color=C_BLUE)
    arrow(ax, (17.5, 16), (64, 40), color=C_PURPLE, rad=-0.14)
    arrow(ax, (61, 60), (61, 56), color="#9AAABD")
    arrow(ax, (93, 56), (93, 60), color="#9AAABD")

    caption(ax, "Đường nét màu cam: thao tác của con người  ·  màu xanh: tác vụ tự động theo lịch  ·  màu tím: trợ lý AI",
            y=1.4)
    save(fig, "fig03_use_case.png")


# ================================================================ Hinh 4
# Timeline backtest
def fig_backtest_timeline():
    fig, ax = newfig(13.2, 6.6)
    title(ax, "Nguyên tắc thực thi ở bar kế tiếp và cơ chế chống nhìn thấy tương lai",
          sub="Mỗi bar đại diện cho một phiên giao dịch; tín hiệu tạo ở bar t chỉ được khớp lệnh ở bar t+1")

    x0, x1 = 5, 95
    n = 12
    w = (x1 - x0) / n
    for i in range(n):
        x = x0 + i * w
        c = "#EAF2FB" if i < 8 else "#FDE7E9"
        ec = "#5B7FA6" if i < 8 else "#C08A8A"
        box(ax, x + 0.5, 58, w - 1.0, 8.5, f"t{i}", fc=c, ec=ec, fs=8)
    label(ax, 50, 69.5, "Các bar giao dịch — nền xanh: dữ liệu đã biết tại thời điểm ra quyết định",
          fs=8.4, bold=True, color=C_MUTED)

    # Tin hieu
    xs = x0 + 5 * w
    box(ax, xs, 43, w, 8, "tín hiệu\nMUA", fc="#E8F5E9", ec=C_GREEN, fs=7.4, bold=True)
    arrow(ax, (xs + w / 2, 58), (xs + w / 2, 51.5), color=C_GREEN)
    label(ax, xs + w / 2 + 13, 55.5,
          "Tín hiệu sinh ra khi bar t đã đóng cửa\nchỉ biết dữ liệu tới đúng bar t",
          fs=8.0, color=C_GREEN, ha="left", bold=True)

    # Khanh lenh
    xk = x0 + 6 * w
    box(ax, xk, 30, w, 8, "khớp\nlệnh", fc="#FFF4E5", ec=C_ORANGE, fs=7.4, bold=True)
    arrow(ax, (xk + w / 2, 43), (xk + w / 2, 38.5), color=C_ORANGE)
    label(ax, xk + w / 2 + 13, 34.0,
          "Lệnh khớp ở giá MỞ CỬA của bar t+1\nkhi đó giá bar t+1 chưa thể biết",
          fs=8.0, color="#8A5A10", ha="left", bold=True)

    # Cach lam sai
    box(ax, xs - 4, 6, w + 8, 14, "", fc="#FDE7E9", ec=C_RED, lw=1.5)
    label(ax, xs - 4 + (w + 8) / 2, 16.2, "Cách làm sai — look-ahead bias", fs=8.6,
          bold=True, color=C_RED)
    label(ax, xs - 4 + (w + 8) / 2, 11.0,
          "Tín hiệu ở bar t nhưng khớp lệnh vào giá đóng cửa của chính bar t\n"
          "→ đã biết chiều đi thị trường trước khi đưa ra quyết định",
          fs=7.2, color="#9B2C2C")

    caption(ax, "Áp dụng bằng cách dịch tín hiệu đúng một bước: signals.shift(1) trước khi mô phỏng",
            y=2.2)
    save(fig, "fig04_timeline_backtest.png")


# ================================================================ Hinh 5
# Walk-forward
def fig_walkforward():
    fig, ax = newfig(13.2, 6.8)
    title(ax, "Cơ chế kiểm định walk-forward: huấn luyện rồi kiểm tra trên dữ liệu chưa từng thấy",
          sub="Cửa sổ trượt dọc theo trục thời gian; tham số chỉ được chọn trên cửa sổ huấn luyện")

    label(ax, 50, 90, "Cửa sổ trượt dọc theo thời gian", fs=9, bold=True, color=C_MUTED)

    wins = [(3, 20, 24, 11, 0), (30, 20, 51, 11, 1), (57, 20, 78, 11, 2)]
    for k, (tr_x, tr_w, te_x, te_w, idx) in enumerate(wins):
        y = 68 - k * 19
        box(ax, tr_x, y, tr_w, 11.5, "Huấn luyện\n365 ngày",
            fc="#EAF2FB", ec=C_BLUE, fs=7.8)
        box(ax, te_x, y, te_w, 11.5, "Kiểm tra\n90 ngày",
            fc="#E8F5E9", ec=C_GREEN, fs=7.8, bold=True)
        arrow(ax, (tr_x + tr_w + 0.4, y + 5.8), (te_x - 0.4, y + 5.8), color=C_BLUE)
        label(ax, tr_x + tr_w / 2, y - 4.2, f"Cửa sổ {idx}", fs=8, bold=True,
              color=C_MUTED)
        if k < len(wins) - 1:
            arrow(ax, (te_x + te_w + 0.6, y + 5.8),
                  (wins[k + 1][0] + 0.6, y - 13.2), color="#9AAABD", rad=-0.16)

    # Hai the quy tac
    box(ax, 3, 5, 44.5, 16, "", fc=C_WHITE, ec=C_BORDER)
    label(ax, 25.2, 17.6, "Quy tắc bất biến của hệ thống", fs=9, bold=True, color=C_TEXT)
    label(ax, 5.2, 11.8,
          "•  Tham số chiến lược được chọn trên cửa sổ HUẤN LUYỆN\n"
          "•  Cửa sổ KIỂM TRA hoàn toàn chưa từng được nhìn thấy\n"
          "•  Kết quả = trung bình của toàn bộ các cửa sổ kiểm tra",
          fs=7.7, ha="left", color=C_TEXT)

    box(ax, 51.5, 5, 45.5, 16, "", fc="#FFF8E1", ec=C_ORANGE)
    label(ax, 74.2, 17.6, "Đo lường được trên AAPL (cấu hình 365/90)",
          fs=9, bold=True, color="#8A5A10")
    label(ax, 53.7, 11.8,
          "•  37/37 cửa sổ chạy thành công  ·  0 cửa sổ lỗi\n"
          "•  Overfitting ratio = 1,58  ·  Return consistency = 37,8%\n"
          "•  Chiến lược KHÔNG vượt được đường cơ sở mua và giữ",
          fs=7.7, ha="left", color="#8A5A10")

    save(fig, "fig05_walk_forward.png")


# ================================================================ Hinh 6
# Ba lop chong ro ri
def fig_leakage():
    fig, ax = newfig(13.2, 6.8)
    title(ax, "Ba lớp bảo vệ chống rò rỉ dữ liệu (look-ahead bias)",
          sub="Mỗi biện pháp đều kèm theo một bài kiểm thử tương ứng để chứng minh nó thực sự có tác dụng")

    layers = [
        ("LỚP 1 · DỰ BÁO", C_BLUE, [
            "Target luôn shift(-1): đáp án nằm ở tương lai, đầu vào thì không",
            "Chia train/validation/test theo thời gian, tuyệt đối không xáo trộn",
            "Scaler chỉ fit trên train, transform trên validation và test",
            "Early stopping dùng validation; test chỉ dùng để đo lần cuối",
        ], "features/target_features.py  ·  forecasting/preprocessing.py  ·  forecasting/lstm.py"),
        ("LỚP 2 · BACKTEST", C_GREEN, [
            "Tín hiệu ở bar t, lệnh khớp ở bar t+1 (signals.shift(1))",
            "Warmup context lấy từ đuôi cửa sổ train để chỉ báo có đủ lịch sử",
            "Tham số chọn trên train; test dùng để đo, không dùng để tinh chỉnh",
            "Mark-to-market chỉ tại giá đóng cửa của các bar đã qua",
        ], "backtesting/engine.py  ·  backtesting/walk_forward.py  ·  backtesting/simulator.py"),
        ("LỚP 3 · KIỂM CHỨNG", C_PURPLE, [
            "45 test riêng cho kế toán backtest và chấm điểm dự báo",
            "Bất biến: tổng PnL phải bằng vốn cuối trừ vốn đầu",
            "Bất biến: buy & hold dùng cùng chuỗi giá và cùng cấu trúc phí",
            "Test “cửa sổ kiểm tra đơn lẻ không được phép giao dịch”",
        ], "tests/test_backtest_accounting.py  ·  tests/test_backtest_benchmark.py  ·  tests/test_forecast_scoring.py"),
    ]

    for i, (name, col, items, files) in enumerate(layers):
        y = 60 - i * 20
        box(ax, 2.5, y, 95, 17.5, "", fc=C_WHITE, ec=col, lw=1.5)
        box(ax, 4, y + 2.5, 20, 12.5, name, fc=col, ec=col, fs=8.8, bold=True, tc="white")
        for j, it in enumerate(items):
            ax.text(26.5, y + 13.4 - j * 3.5, "▪  " + it, fontsize=7.7,
                    color=C_TEXT, ha="left", va="center", zorder=4)
        ax.text(26.5, y + 1.2, "→  " + files, fontsize=6.9, color=C_MUTED,
                ha="left", va="center", style="italic", zorder=4)

    save(fig, "fig06_ba_lop_chong_ro_ri.png")


# ================================================================ Hinh 12
# Luu do AI agent
def fig_agent():
    fig, ax = newfig(13.2, 7.0)
    title(ax, "Luồng xử lý của trợ lý AI: từ câu hỏi tiếng Việt đến con số truy vết được",
          sub="Mô hình ngôn ngữ không tự sinh ra số liệu — mọi con số đến từ phép tính thật trên backend")

    steps = [
        ("1 · Câu hỏi tiếng Việt", "“Phân tích kỹ thuật\nAAPL 3 tháng gần nhất”", "#F3E9FB", C_PURPLE),
        ("2 · LLM chọn công cụ", "Tool calling dựa trên\nfunction schema + prompt", "#FFF4E5", C_ORANGE),
        ("3 · Backend thực thi", "Đọc MinIO → tầng Gold\nTính toán thật, không bịa", "#EAF2FB", C_BLUE),
        ("4 · Trả kết quả có số liệu", "JSON kèm tool trace\nghi lại từng lệnh gọi", "#E8F5E9", C_GREEN),
        ("5 · Diễn giải thành câu trả lời", "Số liệu do backend tính\nLLM chỉ kể lại", "#F3E9FB", C_PURPLE),
    ]
    w = 17.4
    for i, (t, s, fc, ec) in enumerate(steps):
        bx = 3.5 + i * (w + 1.6)
        box(ax, bx, 54, w, 24, "", fc=fc, ec=ec, lw=1.4)
        label(ax, bx + w / 2, 73.5, t, fs=8.4, bold=True, color=ec)
        label(ax, bx + w / 2, 61.0, s, fs=7.3, color=C_TEXT)
        if i < len(steps) - 1:
            arrow(ax, (bx + w + 0.15, 66), (bx + w + 1.45, 66), color="#7A8CA0")

    # 17 cong cu
    box(ax, 3.5, 18, 93, 30, "", fc=C_BG, ec=C_BORDER, lw=1.4)
    label(ax, 50, 43.5, "17 công cụ (tool) được chia thành 4 nhóm", fs=10.2,
          bold=True, color=C_TEXT)

    groups = [
        ("Dữ liệu thị trường", "query_stock_data\nget_market_summary\nget_market_index · get_orderbook", C_BLUE),
        ("Chỉ báo kỹ thuật", "calculate_indicators\nSMA · EMA · RSI\nMACD · Bollinger", C_GREEN),
        ("Dự báo & backtest", "forecast_stock\ncompare_models · run_backtest\nrun_walk_forward", C_ORANGE),
        ("Báo cáo tài chính", "get_fundamental_metrics\nget_income_statement\nget_balance_sheet", C_PURPLE),
    ]
    gw = 21.6
    for i, (g, tools, c) in enumerate(groups):
        gx = 5.5 + i * (gw + 1.6)
        box(ax, gx, 21, gw, 17, "", fc=C_WHITE, ec=c, lw=1.3)
        label(ax, gx + gw / 2, 34.0, g, fs=8.2, bold=True, color=c)
        label(ax, gx + gw / 2, 26.5, tools, fs=7.0, color=C_TEXT)

    label(ax, 50, 12.5,
          "Nguyên tắc: mọi con số trong câu trả lời đến thẳng từ backend — mô hình ngôn ngữ không tự nghĩ ra số liệu.",
          fs=8.6, color=C_TEXT, bold=True)
    label(ax, 50, 7.5,
          "Khi hết khoá API: chuyển sang bộ định tuyến từ khoá cục bộ → hệ thống vẫn hoạt động để demo offline trước giám khảo.",
          fs=8.0, color=C_MUTED)

    save(fig, "fig12_luu_do_ai_agent.png")


# ================================================================ Hinh 13
# Lich chay tu dong
def fig_scheduler():
    fig, ax = newfig(13.2, 6.6)
    title(ax, "Lịch chạy tự động của hệ thống và vòng lặp đóng kiểm chứng dự báo",
          sub="Mọi điểm chấm dự báo chỉ dùng giá đóng cửa THẬT đọc từ tầng Gold")

    # Timeline
    ax.plot([8, 92], [68, 68], color="#C7D2DC", lw=2.4, zorder=1)
    marks = [
        (14, "21:30 UTC", "Batch EOD\nsàn NYSE"),
        (36, "03:30 UTC", "Batch EOD\nsàn HOSE"),
        (58, "Sau mỗi phiên", "Dự báo phiên kế tiếp\n→ ghi vào MySQL"),
        (80, "Khi phiên đóng", "Chấm điểm bằng\ngiá đóng cửa thật"),
    ]
    for x, t, s in marks:
        ax.plot([x], [68], marker="o", ms=11, color=C_BLUE, zorder=3,
                markeredgecolor="white", markeredgewidth=1.6)
        label(ax, x, 74.5, t, fs=9.0, bold=True, color=C_BLUE)
        label(ax, x, 57.5, s, fs=8.0, color=C_TEXT)

    # Vong lap
    box(ax, 6, 22, 88, 17, "", fc=C_WHITE, ec=C_BORDER, lw=1.4)
    label(ax, 50, 34.5, "Vòng lặp đóng của hệ thống kiểm chứng dự báo", fs=9.6,
          bold=True, color=C_TEXT)

    loop = [
        ("Dự báo được\nghi trước phiên", C_BLUE),
        ("Ghi vào bảng\npredictions", C_GREEN),
        ("Phiên kế tiếp\nđóng cửa", C_ORANGE),
        ("Chấm điểm bằng\ngiá thật từ Gold", C_PURPLE),
        ("Cập nhật độ chính\nxác toàn hệ thống", C_RED),
    ]
    lw_ = 15.6
    for i, (t, c) in enumerate(loop):
        lx = 8.5 + i * (lw_ + 1.0)
        box(ax, lx, 24, lw_, 8, t, fc="#FBFCFD", ec=c, fs=7.2, lw=1.25)
        if i < len(loop) - 1:
            arrow(ax, (lx + lw_ + 0.1, 28), (lx + lw_ + 0.9, 28), color=c)

    label(ax, 50, 16.5,
          "Nguyên tắc: điểm chấm dự báo chỉ dùng giá đóng cửa THẬT đọc từ tầng Gold — không dùng giá dự báo để chấm chính nó.",
          fs=8.4, color=C_TEXT, bold=True)
    label(ax, 50, 11.0,
          "Ngày 15/11/2026 hệ thống phát hiện 200 dòng dự báo bịa trong sổ tay kiểm chứng và đã xoá, ghi nhận cụ thể trong báo cáo QA.",
          fs=7.9, color=C_MUTED)
    label(ax, 50, 6.0,
          "Lịch cron nằm trong file backend/crontab thuộc version control · mỗi lần chạy đều ghi log có mốc thời gian UTC vào backend/logs/scheduled_jobs.log",
          fs=7.6, color=C_MUTED)

    save(fig, "fig13_lich_chay_tu_dong.png")


# ================================================================ Hinh 14
# Cong chat luong du lieu
def fig_quality():
    fig, ax = newfig(13.2, 6.8)
    title(ax, "Cổng chất lượng dữ liệu (Quality Gate): bảy lớp kiểm tra tự động",
          sub="Chạy trước khi dữ liệu được dùng để dự báo; kết quả ghi vào tệp _quality.json")

    checks = [
        ("1 · Phân kỳ tầng", "Đối chiếu số phiên\nBronze / Silver / Gold\n61.656 phiên · 0 phân kỳ", C_GREEN),
        ("2 · Toàn vẹn dữ liệu", "Kiểm tra mã có phải\ndữ liệu thật hay không\n0 vi phạm", C_GREEN),
        ("3 · Thống nhất nguồn", "So sánh nhiều nhà\ncung cấp với nhau\n0 xung đột", C_GREEN),
        ("4 · Hợp lệ giá", "Chặn giá âm và lệch\nbất thường so với trung vị\ntỷ lệ 10:1 đáy – trung vị", C_ORANGE),
        ("5 · Gãy thang giá", "Phát hiện & sửa chia tách\ncổ phiếu (giá nhân 50 lần)", C_ORANGE),
        ("6 · Dòng trùng lặp", "Loại bỏ phiên giao dịch\nbị trùng trong cùng ngày", C_ORANGE),
        ("7 · Bar giữa phiên", "Phân biệt bar chưa chốt\ngiá với xung đột dữ liệu thật", C_BLUE),
    ]
    bw = 22.6
    for i, (t, s, c) in enumerate(checks):
        col = i % 4
        row = i // 4
        bx = 2.5 + col * (bw + 1.6)
        by = 50 - row * 25
        box(ax, bx, by, bw, 21, "", fc=C_WHITE, ec=c, lw=1.35)
        ax.add_patch(Rectangle((bx, by + 19.6), bw, 1.4, color=c, zorder=4))
        label(ax, bx + bw / 2, by + 16.0, t, fs=8.6, bold=True, color=c)
        label(ax, bx + bw / 2, by + 8.0, s, fs=7.0, color=C_TEXT)

    # Ket qua do
    bx = 2.5 + 3 * (bw + 1.6)
    box(ax, bx, 25, bw, 21, "", fc="#EAF2FB", ec=C_BLUE, lw=1.4)
    label(ax, bx + bw / 2, 41.0, "Kết quả đo ngày 16/11/2026", fs=8.8, bold=True, color=C_BLUE)
    label(ax, bx + bw / 2, 33.0,
          "Verdict: warning\n\nLớp 1, 2, 3: passed\nLớp 4 – 7: cảnh báo\n(không chặn dữ liệu hợp lệ)",
          fs=7.4, color=C_TEXT)

    label(ax, 50, 17.0,
          "Nguyên tắc: dữ liệu bị loại bỏ luôn được đếm và ghi lại trong _quality.json — không có dòng nào bị loại âm thầm.",
          fs=8.4, color=C_TEXT, bold=True)
    label(ax, 50, 11.5,
          "Nếu hạ tầng không chạy, hệ thống báo cáo trung thực endpoint nào lỗi và vì sao — không dựng server giả để cho giao diện chạy.",
          fs=7.9, color=C_MUTED)

    save(fig, "fig14_cong_chat_luong_du_lieu.png")


if __name__ == "__main__":
    fig_architecture()
    fig_deployment()
    fig_dataflow()
    fig_usecase()
    fig_backtest_timeline()
    fig_walkforward()
    fig_leakage()
    fig_agent()
    fig_scheduler()
    fig_quality()
    print("OK")
