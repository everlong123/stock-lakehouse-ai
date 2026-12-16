# -*- coding: utf-8 -*-
"""Cac hinh bo sung cho phan trien khai va trong luong AI agent - dung san cho
cac vi tri trung hinh (Hinh 6, Hinh 10, Hinh 11).

Tach rieng gen_figures.py de giu file do gon nhung.
"""
# Tạo các hình bổ sung về triển khai, luồng Agent và so sánh mô hình với đường cơ sở.
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.family"] = "Arial"
plt.rcParams["axes.unicode_minus"] = False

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
C_SKY = "#0277BD"


# Trả về 4 giá trị theo thứ tự x, y, w, h.
def box(ax, x, y, w, h, text="", fc=C_WHITE, ec=C_BORDER, fs=9, bold=False,
        tc=C_TEXT, lw=1.25, zorder=2, ls="-"):
    p = plt.matplotlib.patches.FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.010,rounding_size=0.02",
        linewidth=lw, edgecolor=ec, facecolor=fc, zorder=zorder, linestyle=ls)
    ax.add_patch(p)
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color=tc,
                zorder=zorder + 1, linespacing=1.4)
    return (x, y, w, h)


# Biến a giữ kết quả được chuyển về nơi gọi.
def arrow(ax, p1, p2, color="#7A8CA0", lw=1.25, rad=0.0, ls="-", zorder=1, head=12):
    a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=head,
                        linewidth=lw, color=color,
                        connectionstyle=f"arc3,rad={rad}", linestyle=ls,
                        zorder=zorder, shrinkA=1, shrinkB=1)
    ax.add_patch(a)
    return a


# Trong thân hàm có lời gọi ax.text trong khối xử lý.
def label(ax, x, y, text, fs=7.6, color=C_MUTED, ha="center", va="center",
          bold=False, rot=0, zorder=5, style="normal"):
    ax.text(x, y, text, ha=ha, va=va, fontsize=fs, color=color, rotation=rot,
            fontweight="bold" if bold else "normal", zorder=zorder,
            linespacing=1.35, style=style)


# Trả về 2 giá trị theo thứ tự fig, ax.
def newfig(w=12, h=7.2):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    return fig, ax


# Trong thân hàm có lời gọi ax.text trong khối xử lý.
def title(ax, text, y=95, fs=13.5, sub=None):
    ax.text(50, y, text, ha="center", va="center", fontsize=fs,
            fontweight="bold", color=C_TEXT, zorder=6)
    if sub:
        ax.text(50, y - 5.4, sub, ha="center", va="center", fontsize=8.6,
                color=C_MUTED, zorder=6)


# Trong thân hàm có lời gọi label trong khối xử lý.
def band(ax, x, y, w, h, text, color, sub=None):
    box(ax, x, y, w, h, "", fc=C_BG, ec=color, lw=1.5)
    ax.add_patch(Rectangle((x, y + h - 1.4), w, 1.4, color=color, zorder=3))
    label(ax, x + 1.6, y + h - 3.2, text, fs=9.6, bold=True, color=color, ha="left")


# Trong thân hàm có lời gọi print('saved', os.path.basename(path)).
def save(fig, name, dpi=220):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white", pad_inches=0.12)
    plt.close(fig)
    print("saved", os.path.basename(path))


# ================================================================
# Hinh thay the cho Hinh 6 - kien truc trien khai
# Vòng for lấy lần lượt từng phần tử trong infra và gán vào (x0, t, s, c) để xử lý.
def fig_deployment():
    fig, ax = newfig(13.4, 7.2)
    title(ax, "Kiến trúc triển khai trên môi trường vận hành",
          sub="Launcher: MySQL và MinIO trong WSL; FastAPI và Vite trên Windows")

    # Ha tang
    band(ax, 2.5, 60, 95, 28, "TẦNG HẠ TẦNG", C_SKY)
    infra = [
        (4.5, "Máy chủ ứng dụng", "FastAPI + Uvicorn\nPython 3.11", C_GREEN),
        (28.5, "Kho đối tượng", "MinIO\nS3-compatible", C_SKY),
        (52.5, "Cơ sở dữ liệu", "MySQL 8\nMetadata + dự báo", C_SKY),
        (76.5, "Bộ nhớ đệm", "Cache LRU\ntrong bộ nhớ", C_ORANGE),
    ]
    for x0, t, s, c in infra:
        box(ax, x0, 63.5, 21, 20, "", fc=C_WHITE, ec=c, lw=1.3)
        label(ax, x0 + 10.5, 79.5, t, fs=9.0, bold=True, color=c)
        label(ax, x0 + 10.5, 69.5, s, fs=7.8, color=C_TEXT)

    # Xu ly
    band(ax, 2.5, 26, 95, 30, "TẦNG XỬ LÝ", C_PURPLE)
    steps = [
        ("1 · Nạp dữ liệu", "Refresh theo\ncấu hình"),
        ("2 · Làm sạch", "Bronze → Silver\n→ Gold"),
        ("3 · Chấm chất lượng", "7 lớp kiểm tra\nghi vào _quality.json"),
        ("4 · Dự báo", "3 mô hình\ncho phiên kế tiếp"),
        ("5 · Kiểm chứng", "Chấm điểm bằng\ngiá đóng cửa thật"),
    ]
    w = 17.2
    for i, (t, s) in enumerate(steps):
        x0 = 5.5 + i * (w + 2.2)
        box(ax, x0, 29.5, w, 22, "", fc=C_WHITE, ec=C_PURPLE, lw=1.3)
        ax.add_patch(Rectangle((x0, 50.2), w, 1.3, color=C_PURPLE, zorder=4))
        label(ax, x0 + w / 2, 47.0, t, fs=8.4, bold=True, color=C_PURPLE)
        label(ax, x0 + w / 2, 36.5, s, fs=7.5, color=C_TEXT)
        if i < len(steps) - 1:
            arrow(ax, (x0 + w + 0.2, 40.5), (x0 + w + 2.0, 40.5), color=C_PURPLE)

    # Dich vu ngoai
    band(ax, 2.5, 6, 95, 16, "DỊCH VỤ NGOÀI & GIAO DIỆN", C_ORANGE)
    box(ax, 5.5, 9, 27, 10, "8 nhà cung cấp dữ liệu EOD",
        fc="#FFF4E5", ec=C_ORANGE, fs=7.8)
    box(ax, 36.5, 9, 27, 10, "Gemini API (tool calling)\n+ đường dự phòng cục bộ",
        fc="#FFF4E5", ec=C_ORANGE, fs=7.8)
    box(ax, 67.5, 9, 27, 10, "Giao diện React 18\n7 trang · Tiếng Việt & English",
        fc="#E8F5E9", ec=C_GREEN, fs=7.8)
    arrow(ax, (32.5, 14), (36.5, 14), color=C_ORANGE)
    arrow(ax, (63.5, 14), (67.5, 14), color=C_ORANGE)

    label(ax, 50, 2.6,
          "Launcher dừng scheduler container; cron là phương án tùy chọn, không tự áp dụng",
          fs=7.8, color=C_MUTED)
    save(fig, "fig15_kien_truc_trien_khai.png")


# ================================================================
# Hinh thay the cho Hinh 10 - trong luong chi tiet cua AI agent
# Vòng for lấy lần lượt từng phần tử trong enumerate(loop) và gán vào (i, (t, s, c)) để xử lý.
def fig_agent_detail():
    fig, ax = newfig(13.4, 7.2)
    title(ax, "Cơ chế gọi công cụ của trợ lý AI và vòng lặp truy vết kết quả",
          sub="Mỗi con số trả về đều kèm dấu vết của lệnh gọi công cụ tương ứng")

    # Hang 1: vong lap goi
    loop = [
        ("Câu hỏi", "tiếng Việt", C_PURPLE),
        ("Chọn công cụ", "theo function schema", C_ORANGE),
        ("Thực thi", "trên dữ liệu thật", C_BLUE),
        ("Kết quả JSON", "kèm tool trace", C_GREEN),
        ("Trả lời", "có số liệu truy vết", C_PURPLE),
    ]
    w = 17.4
    for i, (t, s, c) in enumerate(loop):
        x0 = 3.5 + i * (w + 1.6)
        box(ax, x0, 58, w, 22, "", fc=C_WHITE, ec=c, lw=1.4)
        ax.add_patch(Rectangle((x0, 78.6), w, 1.4, color=c, zorder=4))
        label(ax, x0 + w / 2, 74.0, t, fs=8.8, bold=True, color=c)
        label(ax, x0 + w / 2, 64.0, s, fs=7.4, color=C_TEXT)
        if i < len(loop) - 1:
            arrow(ax, (x0 + w + 0.15, 69), (x0 + w + 1.45, 69), color="#7A8CA0")
    # vong quay nguoc
    arrow(ax, (89, 58), (11, 58), color=C_PURPLE, rad=0.14)
    label(ax, 50, 53.0,
          "Nếu kết quả chưa đủ, mô hình tiếp tục gọi công cụ khác — tối đa 5 vòng lặp cho mỗi câu hỏi",
          fs=8.4, color=C_PURPLE, bold=True)

    # Hang 2: phan loai 17 cong cu
    band(ax, 2.5, 18, 95, 31, "17 CÔNG CỤ THEO BỐN NHÓM", C_BLUE)
    groups = [
        ("Dữ liệu thị trường", "query_stock_data\nget_market_summary\nget_market_index · get_orderbook", C_BLUE),
        ("Chỉ báo kỹ thuật", "calculate_indicators\nSMA · EMA · RSI\nMACD · Bollinger", C_GREEN),
        ("Dự báo & backtest", "forecast_stock\ncompare_models · run_backtest\nrun_walk_forward", C_ORANGE),
        ("Báo cáo tài chính", "get_fundamental_metrics\nget_income_statement\nget_balance_sheet", C_PURPLE),
    ]
    gw = 21.6
    for i, (g, tools, c) in enumerate(groups):
        gx = 4.5 + i * (gw + 1.8)
        box(ax, gx, 20.5, gw, 19, "", fc=C_WHITE, ec=c, lw=1.3)
        label(ax, gx + gw / 2, 35.5, g, fs=8.4, bold=True, color=c)
        label(ax, gx + gw / 2, 26.5, tools, fs=7.2, color=C_TEXT)

    # Hang 3: duong du phong + truy vet
    box(ax, 2.5, 6, 47, 10, "", fc="#FFF8E1", ec=C_ORANGE, lw=1.3)
    label(ax, 4.6, 12.6, "Đường dự phòng khi hết khoá API", fs=8.6, bold=True,
          color="#8A5A10", ha="left")
    label(ax, 4.6, 8.8,
          "Bộ định tuyến từ khoá cục bộ chuyển câu hỏi sang công cụ phù hợp → hệ thống vẫn chạy được offline.",
          fs=7.4, color=C_TEXT, ha="left")

    box(ax, 51.5, 6, 46, 10, "", fc="#EAF2FB", ec=C_BLUE, lw=1.3)
    label(ax, 53.6, 12.6, "Truy vết kết quả", fs=8.6, bold=True, color=C_BLUE, ha="left")
    label(ax, 53.6, 8.8,
          "Nhật ký lưu từng lệnh gọi công cụ, tham số và kết quả trả về → có thể kiểm chứng lại con số.",
          fs=7.4, color=C_TEXT, ha="left")

    save(fig, "fig16_chi_tiet_goi_cong_cu.png")


# ================================================================
# Hinh thay the cho Hinh 11 - doi chieu 3 mo hinh voi duong co so
# Vòng for lấy lần lượt từng phần tử trong zip(bars, maes, rows) và gán vào (b, v, r) để xử lý.
def fig_models_vs_baseline():
    fig, ax = newfig(13.4, 6.4)
    title(ax, "Đối chiếu kết quả ba mô hình dự báo với đường cơ sở ngẫu nhiên",
          sub="Ba mô hình đều cho sai số nhỏ và tỷ lệ đúng hướng xấp xỉ 50% — dấu hiệu của bài toán dự báo giá ở tần suất ngày")

    rows = [
        ("Linear Regression", 2.994, 4.251, 1.096, 53.48, 374, C_BLUE),
        ("ARIMA (5,1,0)", 3.006, 4.293, 1.108, 50.79, 381, C_GREEN),
        ("LSTM", 3.294, 4.628, 1.161, 46.86, 318, C_PURPLE),
    ]

    # Bang so sanh dang bieu do
    fig2, axes = plt.subplots(1, 2, figsize=(13.4, 6.4))
    fig2.subplots_adjust(top=0.78, bottom=0.16, left=0.075, right=0.975, wspace=0.30)

    # (a) MAE voi moc 50% quy doi
    ax = axes[0]
    # Trong biểu thức tạo names, r lần lượt nhận từng phần tử của rows.
    names = [r[0] for r in rows]
    maes = [r[1] for r in rows]
    bars = ax.bar(names, maes, color=[r[6] for r in rows], width=0.52,
                  edgecolor="white", linewidth=1.6)
    for b, v, r in zip(bars, maes, rows):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.07, f"{v:.3f}",
                ha="center", fontsize=10.2, fontweight="bold", color=C_TEXT)
    ax.set_ylabel("MAE (đơn vị giá)", fontsize=9.8, color=C_TEXT)
    ax.set_title("(a) Sai số tuyệt đối trung bình — thấp là tốt", fontsize=10.6,
                 fontweight="bold", color=C_TEXT, pad=10)
    ax.set_ylim(0, 4.0)
    ax.tick_params(axis="x", labelsize=9.2)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(True, axis="y", alpha=0.55, linewidth=0.6, color="#DCE3EA")
    ax.set_axisbelow(True)

    # (b) Ty le dung huong voi moc 50%
    ax = axes[1]
    # Trong biểu thức tạo das, r lần lượt nhận từng phần tử của rows.
    das = [r[4] for r in rows]
    bars = ax.bar(names, das, color=[r[6] for r in rows], width=0.52,
                  edgecolor="white", linewidth=1.6)
    for b, v in zip(bars, das):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.0, f"{v:.2f}%", ha="center",
                fontsize=10.2, fontweight="bold", color=C_TEXT)
    ax.axhline(50, color=C_RED, lw=1.6, ls="--", zorder=1)
    ax.text(2.46, 51.0, "50% = ngẫu nhiên", fontsize=9.0, color=C_RED, ha="right")
    ax.fill_between([-0.6, 2.6], 45, 55, color=C_RED, alpha=0.07, zorder=0)
    ax.set_ylabel("Tỷ lệ đúng hướng (%)", fontsize=9.8, color=C_TEXT)
    ax.set_title("(b) Tỷ lệ đúng hướng — cao là tốt", fontsize=10.6,
                 fontweight="bold", color=C_TEXT, pad=10)
    ax.set_ylim(0, 66)
    ax.set_xlim(-0.6, 2.6)
    ax.tick_params(axis="x", labelsize=9.2)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(True, axis="y", alpha=0.55, linewidth=0.6, color="#DCE3EA")
    ax.set_axisbelow(True)

    fig2.suptitle("Đối chiếu kết quả ba mô hình dự báo với đường cơ sở ngẫu nhiên",
                  fontsize=12.4, fontweight="bold", color=C_TEXT, y=0.965)
    fig2.text(0.5, 0.885,
              "Ba mô hình đều cho sai số nhỏ và tỷ lệ đúng hướng xấp xỉ 50% — dấu hiệu đặc trưng của bài toán dự báo giá ở tần suất ngày",
              ha="center", fontsize=9.2, color=C_MUTED)
    fig2.text(0.5, 0.022,
              "Cùng một tập kiểm tra (hold-out) của AAPL · đo ngày 06/11/2026 · "
              "số điểm kiểm tra: Linear Regression 374 · ARIMA 381 · LSTM 318",
              ha="center", fontsize=8.6, color=C_MUTED)
    path = os.path.join(OUT, "fig17_doi_chieu_mo_hinh_duong_co_so.png")
    fig2.savefig(path, dpi=220, bbox_inches="tight", facecolor="white", pad_inches=0.12)
    plt.close(fig2)
    print("saved", os.path.basename(path))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    fig_agent_detail()
    fig_models_vs_baseline()
    print("OK")
