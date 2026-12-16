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

# Palette draw.io (mxGraph mặc định)
C_TEXT = "#000000"
C_MUTED = "#666666"
C_BORDER = "#6C8EBF"
C_BG = "#FFFFFF"
C_WHITE = "#FFFFFF"
C_BLUE = "#6C8EBF"
C_GREEN = "#82B366"
C_ORANGE = "#D79B00"
C_PURPLE = "#9673A6"
C_RED = "#B85450"
C_TEAL = "#6C8EBF"
F_BLUE = "#DAE8FC"
F_GREEN = "#D5E8D4"
F_ORANGE = "#FFE6CC"
F_PURPLE = "#E1D5E7"
F_YELLOW = "#FFF2CC"
F_RED = "#F8CECC"
F_GRAY = "#F5F5F5"


# ---------------------------------------------------------------- helpers
# Trả về 4 giá trị theo thứ tự x, y, w, h.
def box(ax, x, y, w, h, text="", fc=C_WHITE, ec=C_BORDER, fs=9, bold=False,
        tc=C_TEXT, lw=1.0, rounding=0.008, zorder=2, ls="-"):
    p = FancyBboxPatch((x, y), w, h,
                       boxstyle=f"square,pad=0.006",
                       linewidth=lw, edgecolor=ec, facecolor=fc,
                       zorder=zorder, linestyle=ls)
    ax.add_patch(p)
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color=tc, zorder=zorder + 1,
                linespacing=1.25)
    return (x, y, w, h)


# Biến a giữ kết quả được chuyển về nơi gọi.
def arrow(ax, p1, p2, color="#6C8EBF", lw=1.0, rad=0.0, ls="-", zorder=1,
          head=10):
    a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=head,
                        linewidth=lw, color=color,
                        connectionstyle=f"arc3,rad={rad}",
                        linestyle=ls, zorder=zorder, shrinkA=2, shrinkB=2)
    ax.add_patch(a)
    return a


# Trong thân hàm có lời gọi ax.text trong khối xử lý.
def label(ax, x, y, text, fs=8, color=C_MUTED, ha="center", va="center",
          bold=False, rot=0, zorder=5, style="normal"):
    ax.text(x, y, text, ha=ha, va=va, fontsize=fs, color=color, rotation=rot,
            fontweight="bold" if bold else "normal", zorder=zorder,
            linespacing=1.25, style=style)


# Trả về 2 giá trị theo thứ tự fig, ax.
def newfig(w=10.5, h=5.6):
    fig, ax = plt.subplots(figsize=(w, h), facecolor="white")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_aspect("auto")
    ax.axis("off")
    return fig, ax


# Trong thân hàm có lời gọi ax.text trong khối xử lý.
def title(ax, text, y=96, fs=12, sub=None):
    ax.text(50, y, text, ha="center", va="center", fontsize=fs,
            fontweight="bold", color=C_TEXT, zorder=6)
    if sub:
        ax.text(50, y - 4.2, sub, ha="center", va="center", fontsize=8,
                color=C_MUTED, zorder=6)


# Trong thân hàm có lời gọi ax.text trong khối xử lý.
def caption(ax, text, y=3.4, fs=8.2, color=C_MUTED):
    ax.text(50, y, text, ha="center", va="center", fontsize=fs, color=color,
            zorder=6, style="italic")


# Trong thân hàm có lời gọi print('saved', os.path.basename(path)).
def save(fig, name, dpi=220):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white",
                pad_inches=0.12)
    plt.close(fig)
    print("saved", os.path.basename(path))


# Trong thân hàm có lời gọi label trong khối xử lý.
def band(ax, x, y, w, h, text, color, sub=None, strip=4.0):
    """Khung nhom: tieu de nam TREN dai mau, noi dung ben trong khong de len dai."""
    box(ax, x, y, w, h, "", fc=C_BG, ec=color, lw=1.5)
    ax.add_patch(Rectangle((x, y + h - strip), w, strip, color=color, zorder=3))
    label(ax, x + w / 2, y + h - strip / 2, text, fs=8.8, bold=True,
          color="white", ha="center")


# ================================================================ Hinh 1
# Kien truc tong the - 4 khoi, tach ro rang
# Trong thân hàm có lời gọi save(fig, 'fig01_kien_truc_tong_the.png').
def fig_architecture():
    fig, ax = newfig(10.8, 5.4)
    title(ax, "Kiến trúc tổng thể hệ thống Anchor")

    # 4 cột căn lưới (draw.io)
    box(ax, 2, 18, 22, 70, "", fc=F_BLUE, ec="#6C8EBF", lw=1.1)
    label(ax, 13, 82, "Trình duyệt", fs=10, bold=True, color="#1A365D")
    box(ax, 4, 52, 18, 24, "React 18 + Vite\nTypeScript\n7 trang web",
        fc=C_WHITE, ec="#6C8EBF", fs=8)
    box(ax, 4, 24, 18, 22, "Tổng quan\nThị trường\nDự báo / Backtest\nTrợ lý AI",
        fc=C_WHITE, ec="#6C8EBF", fs=8)

    box(ax, 30, 18, 38, 70, "", fc=F_GREEN, ec="#82B366", lw=1.1)
    label(ax, 49, 82, "Máy chủ  ·  FastAPI", fs=10, bold=True, color="#27632A")
    box(ax, 32, 62, 16, 14, "API\nđọc Gold", fc=C_WHITE, ec="#82B366", fs=8)
    box(ax, 50, 62, 16, 14, "Trợ lý\ncông cụ kho", fc=F_ORANGE, ec="#D79B00", fs=8)
    box(ax, 32, 44, 16, 14, "Thử mô hình\nLR · ARIMA · LSTM", fc=C_WHITE, ec="#82B366", fs=8)
    box(ax, 50, 44, 16, 14, "Chiến lược\nSMA · RSI", fc=C_WHITE, ec="#82B366", fs=8)
    box(ax, 32, 24, 34, 16, "Lakehouse  Bronze → Silver → Gold\nCổng chất lượng",
        fc=C_WHITE, ec="#82B366", fs=8)

    box(ax, 74, 48, 24, 40, "", fc=F_BLUE, ec="#6C8EBF", lw=1.1)
    label(ax, 86, 82, "Lưu trữ", fs=10, bold=True, color="#1A365D")
    box(ax, 76, 64, 20, 14, "MinIO / Parquet\nbronze · silver · gold",
        fc=C_WHITE, ec="#6C8EBF", fs=8)
    box(ax, 76, 50, 20, 12, "MySQL 8\nmetadata · sổ dự báo",
        fc=C_WHITE, ec="#6C8EBF", fs=8)

    box(ax, 74, 18, 24, 26, "", fc=F_ORANGE, ec="#D79B00", lw=1.1)
    label(ax, 86, 38, "Nguồn EOD", fs=10, bold=True, color="#7A4F00")
    box(ax, 76, 21, 20, 13, "Yahoo · Finnhub\nSSI · CafeF …",
        fc=C_WHITE, ec="#D79B00", fs=8)

    arrow(ax, (24, 50), (30, 50))
    label(ax, 27, 54, "REST", fs=7, color="#6C8EBF", bold=True)
    arrow(ax, (68, 70), (74, 70))
    label(ax, 71, 74, "ghi", fs=7, color="#6C8EBF")
    arrow(ax, (74, 56), (68, 50))
    label(ax, 71, 52, "đọc", fs=7, color="#6C8EBF")
    arrow(ax, (86, 44), (86, 48), color="#D79B00")

    caption(ax, "Nguồn nạp vào Bronze; máy chủ đọc Gold và MySQL; trình duyệt chỉ gọi REST.", y=6)
    save(fig, "fig01_kien_truc_tong_the.png")


# ================================================================ Hinh 1b (moi)
# Kien truc phan tang - dung cho chuong 4 (thay cho Hinh 6 trung)
# Vòng for lấy lần lượt từng phần tử trong enumerate(steps) và gán vào (i, t) để xử lý.
def fig_deployment():
    fig, ax = newfig(10.8, 5.0)
    title(ax, "Kiến trúc triển khai")
    box(ax, 2, 62, 22, 24, "FastAPI\nWindows", fc=F_GREEN, ec="#82B366", fs=9, bold=True)
    box(ax, 28, 62, 22, 24, "Vite / React\nWindows", fc=F_BLUE, ec="#6C8EBF", fs=9, bold=True)
    box(ax, 54, 62, 22, 24, "MySQL 8\nWSL / Docker", fc=F_YELLOW, ec="#D6B656", fs=9, bold=True)
    box(ax, 80, 62, 18, 24, "MinIO\nWSL / Docker", fc=F_YELLOW, ec="#D6B656", fs=9, bold=True)
    arrow(ax, (24, 74), (28, 74))
    arrow(ax, (39, 62), (39, 50))
    arrow(ax, (65, 62), (65, 50))
    arrow(ax, (89, 62), (89, 50))
    box(ax, 2, 22, 96, 28, "", fc=F_GRAY, ec="#666666")
    label(ax, 50, 44, "Luồng xử lý (backend)", fs=9, bold=True, color=C_TEXT)
    steps = ["Nạp EOD", "Bronze→Gold", "Chất lượng", "Dự báo", "Chấm điểm"]
    for i, t in enumerate(steps):
        x = 6 + i * 18.5
        box(ax, x, 26, 16, 12, t, fc=C_WHITE, ec="#9673A6", fs=8)
        if i < 4:
            arrow(ax, (x + 16, 32), (x + 18.5, 32), color="#9673A6")
    caption(ax, "start-all.ps1: MySQL + MinIO trong WSL; API và giao diện trên Windows.", y=8)
    save(fig, "fig15_kien_truc_trien_khai.png")


# ================================================================ Hinh 2
# Luong du lieu 3 tang
# Vòng for lấy lần lượt từng phần tử trong cols và gán vào (x, fc, ec, name, body) để xử lý.
def fig_dataflow():
    fig, ax = newfig(10.8, 5.2)
    title(ax, "Luồng dữ liệu ba tầng Medallion")

    box(ax, 2, 38, 14, 28, "Nguồn EOD\nYahoo\nFinnhub\nSSI …",
        fc=F_ORANGE, ec="#D79B00", fs=8, bold=True)
    arrow(ax, (16, 52), (20, 52), color="#D79B00")

    cols = [
        (20, F_BLUE, "#6C8EBF", "Bronze", "Ghi thô\nParquet\n_lineage.json"),
        (46, F_GREEN, "#82B366", "Silver", "Lọc OHLC\nMúi giờ\nSửa chia tách"),
        (72, F_PURPLE, "#9673A6", "Gold", "SMA RSI MACD\nTarget = shift(-1)"),
    ]
    for x, fc, ec, name, body in cols:
        box(ax, x, 18, 22, 64, "", fc=fc, ec=ec, lw=1.1)
        label(ax, x + 11, 74, name, fs=11, bold=True, color=C_TEXT)
        box(ax, x + 2, 26, 18, 40, body, fc=C_WHITE, ec=ec, fs=8)
    arrow(ax, (42, 52), (46, 52), color="#6C8EBF")
    arrow(ax, (68, 52), (72, 52), color="#82B366")
    caption(ax, "Từ Gold có thể lần ngược về tệp Bronze gốc.", y=8)

    save(fig, "fig02_luong_du_lieu_3_tang.png")


# ================================================================ Hinh 3
# So do use case
def _stick(ax, x, y, name, sub=""):
    """Hình người UML (actor) — đầu, thân, tay, chân."""
    head = plt.Circle((x, y + 9.2), 1.35, fill=False, ec=C_TEXT, lw=1.4, zorder=5)
    ax.add_patch(head)
    ax.plot([x, x], [y + 7.85, y + 3.4], color=C_TEXT, lw=1.4, zorder=5)
    ax.plot([x - 2.2, x + 2.2], [y + 6.4, y + 6.4], color=C_TEXT, lw=1.4, zorder=5)
    ax.plot([x, x - 1.8], [y + 3.4, y + 0.6], color=C_TEXT, lw=1.4, zorder=5)
    ax.plot([x, x + 1.8], [y + 3.4, y + 0.6], color=C_TEXT, lw=1.4, zorder=5)
    label(ax, x, y - 1.6, name, fs=7.6, bold=True, color=C_TEXT)
    if sub:
        label(ax, x, y - 4.0, sub, fs=6.4, color=C_MUTED)


# Trả về 2 giá trị theo thứ tự x, y.
def _oval(ax, x, y, w, h, text):
    from matplotlib.patches import Ellipse
    e = Ellipse((x, y), w, h, facecolor=F_BLUE, edgecolor="#6C8EBF", lw=1.0, zorder=3)
    ax.add_patch(e)
    label(ax, x, y, text, fs=6.8, color=C_TEXT, bold=True)
    return (x, y)


def fig_usecase():
    """UML 2: actor hình người, use case elip, association nét liền,
    «include»/«extend» nét đứt mũi tên hở."""
    from matplotlib.patches import FancyArrowPatch
    fig, ax = newfig(11.0, 6.4)
    title(ax, "Sơ đồ use case hệ thống Anchor")

    box(ax, 22, 10, 56, 78, "", fc="#FFFBEB", ec="#6C8EBF", lw=1.1)
    label(ax, 50, 84, "Hệ thống Anchor", fs=10, bold=True, color=C_TEXT)

    _stick(ax, 9, 62, "Người dùng")
    _stick(ax, 9, 22, "Quản trị viên")
    _stick(ax, 91, 48, "Bộ lịch")

    # elip: (cx, cy, w, h, name)
    ovals = {
        "gia": (38, 72, 20, 9, "Xem bảng giá"),
        "kt": (62, 72, 22, 9, "Phân tích KT"),
        "train": (38, 56, 22, 9, "Huấn luyện MH"),
        "bt": (62, 56, 20, 9, "Chạy backtest"),
        "ai": (50, 40, 22, 9, "Hỏi trợ lý AI"),
        "pipe": (38, 24, 22, 9, "Quản lý pipeline"),
        "qa": (62, 24, 22, 9, "Giám sát CL"),
        "ref": (38, 12, 22, 8, "Làm mới dữ liệu"),
        "score": (62, 12, 22, 8, "Chấm điểm DB"),
    }
    pos = {}
    # items() lấy từng cặp khóa và giá trị của ovals để gán vào (k, (x, y, w, h, t)).
    for k, (x, y, w, h, t) in ovals.items():
        _oval(ax, x, y, w, h, t)
        pos[k] = (x, y)

    # Trong thân hàm có lời gọi ax.plot trong khối xử lý.
    def assoc(a, b):
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#000000", lw=0.9, zorder=1)

    # Trong thân hàm có lời gọi label trong khối xử lý.
    def stereo(p1, p2, text, color="#000000"):
        a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=9,
                            linewidth=0.9, color=color, linestyle=(0, (4, 2.5)),
                            zorder=2, shrinkA=6, shrinkB=8)
        ax.add_patch(a)
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 2.2
        label(ax, mx, my, text, fs=6.4, color="#27632A", bold=True)

    # Association (nét liền, không mũi tên) — UML 2
    assoc((12.5, 68), pos["gia"])
    assoc((12.5, 68), pos["kt"])
    assoc((12.5, 68), pos["train"])
    assoc((12.5, 68), pos["bt"])
    assoc((12.5, 68), pos["ai"])
    assoc((12.5, 26), pos["pipe"])
    assoc((12.5, 26), pos["qa"])
    assoc((87.5, 50), pos["ref"])
    assoc((87.5, 50), pos["score"])

    # «include»: nét đứt, mũi tên từ use case gốc → use case được include
    stereo(pos["kt"], pos["gia"], "«include»")
    stereo(pos["bt"], pos["gia"], "«include»")
    stereo(pos["ai"], pos["gia"], "«include»")
    # «extend»: nét đứt, mũi tên từ use case mở rộng → use case gốc
    stereo(pos["score"], pos["ref"], "«extend»")

    caption(ax,
            "Nét liền: association.  Nét đứt «include»: bắt buộc gọi use case kia.  "
            "Nét đứt «extend»: bổ sung tùy điều kiện.",
            y=3.2)
    save(fig, "fig03_use_case.png")


# ================================================================ Hinh 4
# Timeline backtest
# Vòng for lấy lần lượt từng phần tử trong range(n) và gán vào i để xử lý.
def fig_backtest_timeline():
    fig, ax = newfig(13.2, 6.6)
    title(ax, "Nguyên tắc thực thi ở bar kế tiếp và cơ chế chống nhìn thấy tương lai",
          sub="Mỗi bar đại diện cho một phiên giao dịch; tín hiệu tạo ở bar t chỉ được khớp lệnh ở bar t+1")

    x0, x1 = 5, 95
    n = 12
    w = (x1 - x0) / n
    for i in range(n):
        x = x0 + i * w
        # Python xét i < 8 rồi chỉ tính nhánh được chọn để gán cho c.
        c = "#EAF2FB" if i < 8 else "#FDE7E9"
        ec = "#5B7FA6" if i < 8 else "#C08A8A"
        box(ax, x + 0.5, 58, w - 1.0, 8.5, f"t{i}", fc=c, ec=ec, fs=8)
    label(ax, 50, 69.5, "Các bar giao dịch — nền xanh: dữ liệu đã biết tại thời điểm ra quyết định",
          fs=8.4, bold=True, color=C_MUTED)

    # Tin hieu
    xs = x0 + 5 * w
    box(ax, xs, 43, w, 8, "tín hiệu\nMUA", fc="#E8F5E9", ec=C_GREEN, fs=7.4, bold=True)
    arrow(ax, (xs + w / 2, 58), (xs + w / 2, 51.5), color=C_GREEN)
    label(ax, 72, 51.5,
          "Tín hiệu sinh ra khi bar t đã đóng cửa;\nchỉ biết dữ liệu tới đúng bar t",
          fs=8.0, color=C_GREEN, ha="left", bold=True)

    # Khanh lenh
    xk = x0 + 6 * w
    box(ax, xk, 30, w, 8, "khớp\nlệnh", fc="#FFF4E5", ec=C_ORANGE, fs=7.4, bold=True)
    arrow(ax, (xk + w / 2, 43), (xk + w / 2, 38.5), color=C_ORANGE)
    label(ax, xk + w / 2 + 13, 34.0,
          "Lệnh khớp ở giá MỞ CỬA của bar t+1\nkhi đó giá bar t+1 chưa thể biết",
          fs=8.0, color="#8A5A10", ha="left", bold=True)

    box(ax, 8, 6, 84, 16, "", fc="#FDE7E9", ec=C_RED, lw=1.5)
    label(ax, 50, 17.8, "Cách làm sai — look-ahead bias", fs=9.0,
          bold=True, color=C_RED)
    label(ax, 50, 11.5,
          "Tín hiệu ở bar t nhưng khớp lệnh vào giá đóng cửa của chính bar t\n"
          "→ đã biết chiều đi thị trường trước khi đưa ra quyết định",
          fs=8.0, color="#9B2C2C")

    caption(ax, "Áp dụng bằng cách dịch tín hiệu đúng một bước: signals.shift(1) trước khi mô phỏng",
            y=2.2)
    save(fig, "fig04_timeline_backtest.png")


# ================================================================ Hinh 5
# Walk-forward
# Trong thân hàm có lời gọi save(fig, 'fig05_walk_forward.png').
def fig_walkforward():
    fig, ax = newfig(13.2, 6.8)
    title(ax, "Cơ chế kiểm định walk-forward: huấn luyện rồi kiểm tra trên dữ liệu chưa từng thấy",
          sub="Cửa sổ trượt dọc theo trục thời gian; tham số chỉ được chọn trên cửa sổ huấn luyện")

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
# Vòng for lấy lần lượt từng phần tử trong enumerate(layers) và gán vào (i, (name, col, items, files)) để
# xử lý.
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
# Vòng for lấy lần lượt từng phần tử trong enumerate(steps) và gán vào (i, (t, s, fc, ec)) để xử lý.
def fig_agent():
    fig, ax = newfig(13.2, 7.0)
    title(ax, "Trợ lý: câu hỏi → công cụ kho → câu trả lời",
          sub="Ưu tiên bộ định tuyến local; LLM chỉ chọn công cụ. Mọi số đến từ Gold/API, không do mô hình ngôn ngữ bịa.")

    steps = [
        ("1 · Câu hỏi", "“Giá AAPL hôm nay?”", "#F3E9FB", C_PURPLE),
        ("2 · Chọn công cụ", "Local trước;\nLLM tùy chọn", "#FFF4E5", C_ORANGE),
        ("3 · Đọc kho", "MinIO Gold\nMySQL metadata", "#EAF2FB", C_BLUE),
        ("4 · Số thật", "JSON từ backend\nkhông bịa giá", "#E8F5E9", C_GREEN),
        ("5 · Trả lời", "Kể lại số kho\nđã lấy được", "#F3E9FB", C_PURPLE),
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
          "Không có khóa API vẫn hỏi được giá và chỉ báo — bộ định tuyến local gọi cùng công cụ.",
          fs=8.6, color=C_TEXT, bold=True)
    label(ax, 50, 7.5,
          "LLM không bắt buộc. Tắt khóa: trợ lý vẫn đọc Gold.",
          fs=8.0, color=C_MUTED)

    save(fig, "fig12_luu_do_ai_agent.png")


# ================================================================ Hinh 13
# Lich chay tu dong
# Vòng for lấy lần lượt từng phần tử trong marks và gán vào (x, t, s) để xử lý.
def fig_scheduler():
    fig, ax = newfig(13.2, 6.6)
    title(ax, "Lịch cron tùy chọn và vòng lặp đóng kiểm chứng dự báo",
          sub="Lịch này không tự áp dụng khi chạy start-all.ps1")

    # Timeline
    ax.plot([8, 92], [68, 68], color="#C7D2DC", lw=2.4, zorder=1)
    marks = [
        (14, "21:30 UTC", "Batch EOD\nsàn NYSE"),
        (36, "08:30 UTC", "Batch EOD\nsàn HOSE"),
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
          "Lịch tùy chọn trong backend/crontab · scheduler container bị dừng bởi start-all.ps1",
          fs=7.6, color=C_MUTED)

    save(fig, "fig13_lich_chay_tu_dong.png")


# ================================================================ Hinh 14
# Cong chat luong du lieu
# Vòng for lấy lần lượt từng phần tử trong enumerate(checks) và gán vào (i, (t, s, c)) để xử lý.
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


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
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
