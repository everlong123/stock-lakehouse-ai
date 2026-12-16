# -*- coding: utf-8 -*-
"""Bieu do du lieu that cho khoa luan - doc truc tiep tu file ket qua that cua he thong.

Phong cach dong bo voi gen_figures.py: sang, thoang, nhan dien ro, nhan co don vi.
"""
# Đọc số liệu thực nghiệm đã lưu và chuyển thành biểu đồ dùng trong khóa luận.
import os
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter
from matplotlib.patches import Rectangle

ROOT = r"D:\School\kltn\stock-lakehouse-ai"
BT = os.path.join(ROOT, "backend", "data", "backtests")
DD = os.path.join(ROOT, "backend", "data")
MD = os.path.join(ROOT, "backend", "data", "models")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.family"] = "Arial"
plt.rcParams["axes.unicode_minus"] = False

BLUE = "#2C5F8D"
GREEN = "#3E7C4B"
ORANGE = "#B7791F"
RED = "#C53030"
PURPLE = "#6B46C1"
TEAL = "#0F766E"
GRAY = "#5A6B7C"
INK = "#1A2E44"
GRID = "#DCE3EA"


# Trong thân hàm có lời gọi print('saved', os.path.basename(p)).
def save(fig, name, dpi=220):
    p = os.path.join(OUT, name)
    fig.savefig(p, dpi=dpi, bbox_inches="tight", facecolor="white", pad_inches=0.12)
    plt.close(fig)
    print("saved", os.path.basename(p))


# Vòng for lấy lần lượt từng phần tử trong ('top', 'right') và gán vào s để xử lý.
def style_ax(ax, ygrid=True, xgrid=False):
    ax.set_axisbelow(True)
    ax.grid(True, axis="y", alpha=0.55, linestyle="-", linewidth=0.6, color=GRID)
    if xgrid:
        ax.grid(True, axis="x", alpha=0.35, linestyle="-", linewidth=0.6, color=GRID)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#B7C0C9")
        ax.spines[s].set_linewidth(0.9)
    ax.tick_params(colors="#44515C", labelsize=9, length=3, color="#B7C0C9")


# Trong thân hàm có lời gọi ax.yaxis.set_major_formatter trong khối xử lý.
def pct(ax, decimals=0, suffix="%"):
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda v, p: f"{v:.{decimals}f}{suffix}"))


# Trong thân hàm có lời gọi ax.xaxis.set_major_formatter trong khối xử lý.
def pct_x(ax, decimals=0):
    ax.xaxis.set_major_formatter(
        FuncFormatter(lambda v, p: f"{v:.{decimals}f}%"))


# Trong thân hàm có lời gọi fig.suptitle trong khối xử lý.
def supertitle(fig, text, y=0.985, fs=12.5):
    fig.suptitle(text, fontsize=fs, fontweight="bold", color=INK, y=y)


def model_metrics(model_name):
    """Doc so do danh gia that tu sổ đăng ký mô hình trên đĩa."""
    p = os.path.join(MD, "AAPL", model_name, "registry.json")
    r = json.load(open(p, encoding="utf8"))
    return {"mae": r["mae"], "rmse": r["rmse"], "mape": r["mape"],
            "da": r["directional_accuracy"] * 100, "n": r["test_points"]}


# Kết quả là từ điển với các khóa như ma, rsi, cfg, n_symbols.
def wf_summary():
    """Doc ket qua kiem dinh da ma that tu hai tep JSON."""
    ma = json.load(open(os.path.join(DD, "multi_symbol_walkforward.json"), encoding="utf8"))
    rsi = json.load(open(os.path.join(DD, "multi_symbol_walkforward_rsi.json"), encoding="utf8"))
    cfg = ma["config"]
    n_win = sum(int(v.get("total_windows", 0)) for v in ma["per_symbol"]) or None
    return {"ma": ma, "rsi": rsi, "cfg": cfg,
            "n_symbols": len(ma["per_symbol"]),
            "n_groups": len(ma["by_exchange"]),
            "n_windows": n_win}


# Trong thân hàm có lời gọi fig.text trong khối xử lý.
def footnote(fig, text, y=-0.035):
    fig.text(0.5, y, text, ha="center", va="top", fontsize=8.6, color=GRAY,
             wrap=True)


# ============================================================ Hinh 7
# Duong gia tri danh muc + drawdown: MA Crossover vs mua & giu (AAPL)
# Vòng for lấy lần lượt từng phần tử trong enumerate(eq) và gán vào (i, v) để xử lý.
def fig_equity():
    d = json.load(open(os.path.join(BT, "AAPL_ma_crossover_latest.json"), encoding="utf8"))
    ec = d["equity_curve"]
    bench = d["benchmark"]["equity_curve"]
    # Trong biểu thức tạo ts, e lần lượt nhận từng phần tử của ec.
    ts = [e["timestamp"][:10] for e in ec]
    eq = np.array([e["equity"] for e in ec], dtype=float)
    bh = np.array([b["equity"] for b in bench], dtype=float)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.6, 7.4), sharex=True,
                                   gridspec_kw={"height_ratios": [2.15, 1]},
                                   constrained_layout=False)
    fig.subplots_adjust(top=0.84, bottom=0.13, hspace=0.20, left=0.085, right=0.78)

    ax1.plot(ts, eq, color=BLUE, lw=1.9,
             label=f"Chiến lược MA Crossover ({int(d['parameters']['short_window'])}, "
                   f"{int(d['parameters']['long_window'])})",
             solid_capstyle="round")
    ax1.plot(ts, bh, color=ORANGE, lw=1.6, ls="--",
             label="Đường cơ sở mua và giữ (buy & hold)", dash_capstyle="round")
    ax1.fill_between(ts, eq, bh, where=(eq >= bh), color=GREEN, alpha=0.10,
                     interpolate=True)
    ax1.fill_between(ts, eq, bh, where=(eq < bh), color=RED, alpha=0.10,
                     interpolate=True)

    ax1.set_ylabel("Giá trị danh mục (USD)", fontsize=10, color=INK)
    ax1.set_title("Đường giá trị danh mục: chiến lược MA Crossover đối chiếu đường cơ sở mua và giữ\n"
                  f"AAPL · {d['start_date'][:10]} – {d['end_date'][:10]} · vốn khởi đầu "
                  f"{int(d['initial_capital']):,} · phí 0,1% · trượt giá 0,05%",
                  fontsize=11.5, fontweight="bold", color=INK, pad=14, loc="left")
    leg = ax1.legend(loc="upper left", fontsize=9.4, frameon=True, framealpha=0.96,
                     edgecolor="#C7D2DC", borderpad=0.7)
    leg.get_frame().set_linewidth(0.9)

    fig.text(0.795, 0.78,
             f"CHIẾN LƯỢC\n+{d['total_return']*100:.2f}%\n"
             f"Sharpe {d['sharpe_ratio']:.3f}\nMDD {d['maximum_drawdown']*100:.2f}%\n"
             f"{d['number_of_trades']} giao dịch",
             ha="left", va="top", fontsize=8.6, color=BLUE, linespacing=1.45,
             bbox=dict(boxstyle="round,pad=0.5", fc="#EDF3FA", ec=BLUE, lw=1.1))
    fig.text(0.795, 0.54,
             f"MUA VÀ GIỮ\n+{d['benchmark']['total_return']*100:.2f}%\n"
             f"Sharpe {d['benchmark']['sharpe_ratio']:.3f}\n"
             f"MDD {d['benchmark']['maximum_drawdown']*100:.2f}%",
             ha="left", va="top", fontsize=8.6, color="#8A5A10", linespacing=1.45,
             bbox=dict(boxstyle="round,pad=0.5", fc="#FFF6E8", ec=ORANGE, lw=1.1))
    style_ax(ax1)
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:,.0f}"))

    n = len(eq)
    dd = np.zeros(n)
    peak = eq[0]
    for i, v in enumerate(eq):
        peak = max(peak, v)
        dd[i] = (v - peak) / peak
    ax2.fill_between(range(n), dd * 100, 0, color=RED, alpha=0.28)
    ax2.plot(range(n), dd * 100, color=RED, lw=1.0)
    ax2.set_ylabel("Sụt giảm\n(%)", fontsize=9.5, color=INK)
    ax2.set_xlabel("Thời gian (năm giao dịch)", fontsize=9.5, color=INK)
    ax2.text(0.012, 0.86,
             f"Sụt giảm lớn nhất của chiến lược: {d['maximum_drawdown']*100:.2f}%",
             transform=ax2.transAxes, ha="left", va="top", fontsize=8.8, color=RED,
             bbox=dict(boxstyle="round,pad=0.42", fc="#FDECEE", ec=RED, lw=1.0))
    style_ax(ax2)
    pct(ax2, 0)
    step = max(1, n // 12)
    ticks = list(range(0, n, step))
    ax2.set_xticks(ticks)
    ax2.set_xticklabels([ts[i] for i in ticks], rotation=32, ha="right", fontsize=8)

    save(fig, "fig07_duong_gia_tri_danh_muc.png")


# ============================================================ Hinh 8
# Phan bo ket qua da ma: chien luoc vs mua & giu (101 ma / 13 san)
# Vòng for lấy lần lượt từng phần tử trong zip(bars, vals) và gán vào (b, v) để xử lý.
def fig_multisymbol():
    ma = json.load(open(os.path.join(DD, "multi_symbol_walkforward.json"), encoding="utf8"))
    rsi = json.load(open(os.path.join(DD, "multi_symbol_walkforward_rsi.json"), encoding="utf8"))

    fig, axes = plt.subplots(1, 3, figsize=(13.8, 5.4))
    fig.subplots_adjust(top=0.76, bottom=0.20, left=0.055, right=0.985, wspace=0.30)

    labels = ["MA Crossover", "RSI Strategy", "Mua và giữ"]
    cols = [BLUE, PURPLE, ORANGE]

    # (a) median return
    ax = axes[0]
    vals = [ma["strategy_distribution"]["median_avg_test_return"] * 100,
            rsi["strategy_distribution"]["median_avg_test_return"] * 100,
            ma["buy_and_hold_distribution"]["median_avg_return"] * 100]
    bars = ax.bar(labels, vals, color=cols, width=0.58, edgecolor="white", linewidth=1.6)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + (0.055 if v >= 0 else -0.11),
                f"{v:+.2f}%", ha="center", va="bottom" if v >= 0 else "top",
                fontsize=10.2, fontweight="bold", color=INK)
    ax.axhline(0, color="#8895A1", lw=1.1)
    ax.set_title("(a) Lợi nhuận ngoài mẫu trung vị", fontsize=10.6,
                 fontweight="bold", color=INK, pad=10)
    ax.set_ylabel("Lợi nhuận trung vị (%)", fontsize=9.5, color=INK)
    ax.set_ylim(min(vals) - 0.35, max(vals) + 0.40)
    style_ax(ax)
    pct(ax, 2)
    ax.tick_params(axis="x", labelsize=9.2)

    # (b) % symbols profitable
    ax = axes[1]
    vals = [ma["strategy_distribution"]["pct_symbols_profitable"],
            rsi["strategy_distribution"]["pct_symbols_profitable"],
            ma["buy_and_hold_distribution"]["pct_symbols_profitable"]]
    bars = ax.bar(labels, vals, color=cols, width=0.58, edgecolor="white", linewidth=1.6)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.8, f"{v:.1f}%", ha="center",
                fontsize=10.2, fontweight="bold", color=INK)
    ax.axhline(50, color="#9AAABD", lw=1.0, ls="--")
    ax.text(2.45, 51.5, "50% = ngẫu nhiên", fontsize=8.4, color=GRAY, ha="right")
    ax.set_ylim(0, 108)
    ax.set_title("(b) Tỷ lệ mã sinh lời ngoài mẫu", fontsize=10.6,
                 fontweight="bold", color=INK, pad=10)
    ax.set_ylabel("Phần trăm mã có lãi (%)", fontsize=9.5, color=INK)
    style_ax(ax)
    pct(ax, 0)
    ax.tick_params(axis="x", labelsize=9.2)

    # (c) drawdown
    ax = axes[2]
    labels2 = ["MA\nCrossover", "RSI\nStrategy", "Mua và giữ"]
    dd = [ma["strategy_distribution"]["median_avg_test_max_drawdown"] * 100,
          rsi["strategy_distribution"]["median_avg_test_max_drawdown"] * 100,
          ma["buy_and_hold_distribution"]["median_max_drawdown"] * 100]
    bars = ax.bar(labels2, dd, color=cols, width=0.58, edgecolor="white", linewidth=1.6)
    for b, v in zip(bars, dd):
        ax.text(b.get_x() + b.get_width() / 2, v - 0.28, f"{v:.2f}%", ha="center",
                va="top", fontsize=10.2, fontweight="bold", color="white")
    ax.set_title("(c) Sụt giảm lớn nhất trung vị", fontsize=10.6,
                 fontweight="bold", color=INK, pad=10)
    ax.set_ylabel("Sụt giảm lớn nhất trung vị (%)", fontsize=9.5, color=INK)
    ax.set_ylim(min(dd) - 2.4, 0.35)
    style_ax(ax)
    pct(ax, 2)
    ax.tick_params(axis="x", labelsize=9.2)

    supertitle(fig,
               "Kết quả kiểm định walk-forward đa mã: cả hai chiến lược đều không vượt được đường cơ sở mua và giữ",
               y=0.965, fs=12.2)
    s = wf_summary()
    fig.text(0.5, 0.885,
             f"{s['n_symbols']} mã · {s['n_groups']} nhóm thị trường · "
             f"{s['n_windows']:,} cửa sổ kiểm tra · lấy mẫu phân tầng từ tập "
             f"{s['cfg']['universe_size']:,} mã có dữ liệu thật trong lakehouse".replace(",", "."),
             ha="center", fontsize=9.4, color=GRAY)
    footnote(fig,
             "Cấu hình: huấn luyện 365 ngày · kiểm tra 90 ngày · trượt 90 ngày · vốn khởi đầu 10.000 · phí 0,1% · trượt giá 0,05%  |  "
             f"Đo ngày {s['ma']['generated_at'][:10].replace('-', '/')}  |  Ở biểu đồ (c), giá trị gần 0 là tốt",
             y=0.005)
    save(fig, "fig08_ket_qua_da_ma.png")


# ============================================================ Hinh 9
# So sanh 3 mo hinh du bao tren tap hold-out
# Vòng for lấy lần lượt từng phần tử trong (b1, b2) và gán vào bs để xử lý.
def fig_models():
    lr = model_metrics("linear_regression")
    ar = model_metrics("arima")
    ls = model_metrics("lstm")
    models = ["Hồi quy tuyến tính", "ARIMA (5,1,0)", "LSTM"]
    mae = [lr["mae"], ar["mae"], ls["mae"]]
    rmse = [lr["rmse"], ar["rmse"], ls["rmse"]]
    mape = [lr["mape"], ar["mape"], ls["mape"]]
    da = [lr["da"], ar["da"], ls["da"]]
    n = [lr["n"], ar["n"], ls["n"]]

    fig, axes = plt.subplots(1, 3, figsize=(13.8, 5.2))
    fig.subplots_adjust(top=0.75, bottom=0.20, left=0.055, right=0.985, wspace=0.28)

    cols = [BLUE, GREEN, PURPLE]

    ax = axes[0]
    w = 0.36
    xs = np.arange(len(models))
    b1 = ax.bar(xs - w / 2, mae, w, label="MAE", color=BLUE, edgecolor="white", linewidth=1.4)
    b2 = ax.bar(xs + w / 2, rmse, w, label="RMSE", color=GREEN, edgecolor="white", linewidth=1.4)
    for bs in (b1, b2):
        for b in bs:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08,
                    f"{b.get_height():.2f}", ha="center", fontsize=8.8, color=INK)
    ax.set_xticks(xs)
    ax.set_xticklabels(models, fontsize=9.0)
    ax.set_ylabel("Sai số tuyệt đối (đơn vị giá)", fontsize=9.5, color=INK)
    ax.set_title("(a) Sai số tuyệt đối", fontsize=10.6, fontweight="bold", color=INK, pad=10)
    ax.legend(fontsize=9, frameon=True, edgecolor="#C7D2DC", borderpad=0.6)
    style_ax(ax)
    ax.set_ylim(0, 5.6)
    ax.tick_params(axis="x", labelsize=9.0)

    ax = axes[1]
    bars = ax.bar(models, mape, color=cols, width=0.55, edgecolor="white", linewidth=1.6)
    for b, v in zip(bars, mape):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.022, f"{v:.3f}%", ha="center",
                fontsize=10.2, fontweight="bold", color=INK)
    ax.set_xticks(xs)
    ax.set_xticklabels(models, fontsize=9.0)
    ax.set_ylabel("MAPE (%)", fontsize=9.5, color=INK)
    ax.set_title("(b) Sai số phần trăm tương đối", fontsize=10.6, fontweight="bold", color=INK, pad=10)
    ax.set_ylim(0, 1.38)
    style_ax(ax)
    pct(ax, 1)
    ax.tick_params(axis="x", labelsize=9.0)

    ax = axes[2]
    bars = ax.bar(models, da, color=cols, width=0.55, edgecolor="white", linewidth=1.6)
    for b, v in zip(bars, da):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.0, f"{v:.2f}%", ha="center",
                fontsize=10.2, fontweight="bold", color=INK)
    ax.axhline(50, color=RED, lw=1.4, ls="--")
    ax.text(2.45, 51.2, "50% = ngẫu nhiên", fontsize=8.6, color=RED, ha="right")
    ax.set_xticks(xs)
    ax.set_xticklabels(models, fontsize=9.0)
    ax.set_ylabel("Tỷ lệ đúng hướng (%)", fontsize=9.5, color=INK)
    ax.set_title("(c) Tỷ lệ đúng hướng", fontsize=10.6, fontweight="bold", color=INK, pad=10)
    ax.set_ylim(0, 64)
    style_ax(ax)
    pct(ax, 0)
    ax.tick_params(axis="x", labelsize=9.0)

    supertitle(fig,
               "So sánh ba mô hình dự báo trên tập kiểm tra ngoài mẫu của AAPL",
               y=0.965, fs=12.2)
    fig.text(0.5, 0.885, "Số đo đọc trực tiếp từ sổ đăng ký mô hình trên đĩa · sai số càng nhỏ càng tốt, tỷ lệ đúng hướng càng cao càng tốt",
             ha="center", fontsize=9.4, color=GRAY)
    footnote(fig,
             f"Số điểm kiểm tra: Hồi quy tuyến tính {n[0]}  ·  ARIMA {n[1]}  ·  LSTM {n[2]}   |   "
             "Ba mô hình dùng cùng nguyên tắc tách theo thời gian, nhưng khoảng thời gian kiểm tra của mỗi mô hình hơi khác nhau do khác biệt về khoảng dữ liệu khả dụng.",
             y=0.005)
    save(fig, "fig09_so_sanh_3_mo_hinh.png")


# ============================================================ Hinh 10
# Phan bo chi so theo 13 san
# Trong thân hàm có lời gọi save(fig, 'fig10_phan_bo_theo_san.png').
def fig_by_exchange():
    ma = json.load(open(os.path.join(DD, "multi_symbol_walkforward.json"), encoding="utf8"))
    rsi = json.load(open(os.path.join(DD, "multi_symbol_walkforward_rsi.json"), encoding="utf8"))
    ex = sorted(ma["by_exchange"].keys())
    # Trong biểu thức tạo ma_r, e lần lượt nhận từng phần tử của ex.
    ma_r = [ma["by_exchange"][e]["strategy_median_return"] * 100 for e in ex]
    rsi_r = [rsi["by_exchange"][e]["strategy_median_return"] * 100 for e in ex]
    bh_r = [ma["by_exchange"][e]["buy_hold_median_return"] * 100 for e in ex]

    fig, ax = plt.subplots(figsize=(13.4, 6.0))
    fig.subplots_adjust(top=0.80, bottom=0.24, left=0.075, right=0.975)

    xs = np.arange(len(ex))
    w = 0.26
    ax.bar(xs - w, ma_r, w, label="MA Crossover", color=BLUE, edgecolor="white", linewidth=1.0)
    ax.bar(xs, rsi_r, w, label="RSI Strategy", color=PURPLE, edgecolor="white", linewidth=1.0)
    ax.bar(xs + w, bh_r, w, label="Mua và giữ", color=ORANGE, edgecolor="white", linewidth=1.0)
    ax.axhline(0, color="#8895A1", lw=1.1)
    ax.set_xticks(xs)
    ax.set_xticklabels(ex, rotation=38, ha="right", fontsize=9.2)
    ax.set_ylabel("Lợi nhuận ngoài mẫu trung vị (%)", fontsize=10, color=INK)
    ax.set_title(f"Phân bố lợi nhuận ngoài mẫu theo {len(ex)} nhóm thị trường\n"
                 "Ở mọi nhóm, lợi nhuận trung vị của cả hai chiến lược đều thấp hơn đường cơ sở mua và giữ",
                 fontsize=12, fontweight="bold", color=INK, pad=14, loc="left")
    leg = ax.legend(fontsize=9.4, frameon=True, edgecolor="#C7D2DC",
                    loc="upper left", ncol=1, borderpad=0.55, framealpha=0.95)
    leg.get_frame().set_linewidth(0.9)
    style_ax(ax)
    pct(ax, 0)

    s = wf_summary()
    footnote(fig,
             f"Lấy mẫu phân tầng theo nhóm thị trường: {s['n_symbols']} mã trong tập "
             f"{s['cfg']['universe_size']:,} mã có dữ liệu thật trong lakehouse  |  "
             "Đường tham chiếu ngang 0% là mức lợi nhuận trung vị bằng 0.".replace(",", "."),
             y=0.005)
    save(fig, "fig10_phan_bo_theo_san.png")


# ============================================================ Hinh 11
# So sanh backtest 2 chien luoc vs mua & giu + walkforward
# Vòng for lấy lần lượt từng phần tử trong zip(bars, ret, sh) và gán vào (b, v, s) để xử lý.
def fig_strategy_compare():
    ma = json.load(open(os.path.join(BT, "AAPL_ma_crossover_latest.json"), encoding="utf8"))
    rsi = json.load(open(os.path.join(BT, "AAPL_rsi_strategy_latest.json"), encoding="utf8"))
    wf_ma = json.load(open(os.path.join(BT, "AAPL_ma_crossover_walkforward_latest.json"), encoding="utf8"))
    wf_rsi = json.load(open(os.path.join(BT, "AAPL_rsi_strategy_walkforward_latest.json"), encoding="utf8"))

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.6))
    fig.subplots_adjust(top=0.74, bottom=0.14, left=0.055, right=0.985, wspace=0.22)

    # (a) backtest don le
    ax = axes[0]
    labels = [f"MA Crossover\n({int(ma['parameters']['short_window'])}, "
              f"{int(ma['parameters']['long_window'])})", "RSI Strategy\n(14, 30/70)", "Mua và giữ"]
    ret = [ma["total_return"] * 100, rsi["total_return"] * 100,
           ma["benchmark"]["total_return"] * 100]
    sh = [ma["sharpe_ratio"], rsi["sharpe_ratio"], ma["benchmark"]["sharpe_ratio"]]
    bars = ax.bar(labels, ret, color=[BLUE, PURPLE, ORANGE], width=0.54,
                  edgecolor="white", linewidth=1.6)
    for b, v, s in zip(bars, ret, sh):
        ax.text(b.get_x() + b.get_width() / 2, v + 40, f"{v:+.2f}%", ha="center",
                fontsize=10.2, fontweight="bold", color=INK)
        ax.text(b.get_x() + b.get_width() / 2, v / 2, f"Sharpe\n{s:.3f}", ha="center",
                va="center", fontsize=9.2, color="white", fontweight="bold")
    ax.set_ylabel("Tổng lợi nhuận (%)", fontsize=10, color=INK)
    ax.set_title("(a) Backtest đơn lẻ trên toàn bộ lịch sử AAPL\n"
                 f"{ma['start_date'][:10]} – {ma['end_date'][:10]} · vốn khởi đầu {int(ma['initial_capital']):,}",
                 fontsize=10.8, fontweight="bold", color=INK, pad=10, loc="left")
    ax.set_ylim(0, max(ret) * 1.24)
    style_ax(ax)
    pct(ax, 0)
    ax.tick_params(axis="x", labelsize=9.2)

    # (b) walk-forward
    ax = axes[1]
    labels2 = ["MA Crossover", "RSI Strategy", "Mua và giữ\n(đường cơ sở)"]
    ret2 = [wf_ma["summary"]["avg_test_return"] * 100,
            wf_rsi["summary"]["avg_test_return"] * 100,
            wf_ma["summary"]["avg_benchmark_return"] * 100]
    bars = ax.bar(labels2, ret2, color=[BLUE, PURPLE, ORANGE], width=0.54,
                  edgecolor="white", linewidth=1.6)
    for b, v in zip(bars, ret2):
        ax.text(b.get_x() + b.get_width() / 2, v + (0.07 if v >= 0 else -0.16),
                f"{v:+.3f}%", ha="center", fontsize=10.2, fontweight="bold", color=INK)
    ax.axhline(0, color="#8895A1", lw=1.1)
    ax.set_ylabel("Lợi nhuận ngoài mẫu trung bình (%)", fontsize=10, color=INK)
    ax.set_title("(b) Kiểm định walk-forward AAPL (cấu hình 365/90)\n"
                 "Đánh giá ngoài mẫu — con số giảm mạnh so với backtest đơn lẻ",
                 fontsize=10.8, fontweight="bold", color=INK, pad=10, loc="left")
    ax.set_ylim(min(ret2) * 1.7, max(ret2) * 2.2)
    style_ax(ax)
    pct(ax, 2)
    ax.tick_params(axis="x", labelsize=9.2)

    supertitle(fig,
               "Vì sao một backtest đơn lẻ không đủ để kết luận về hiệu quả của một chiến lược",
               y=0.965, fs=12.4)
    fig.text(0.5, 0.885,
             "Cùng một chiến lược, cùng một dữ liệu lịch sử, nhưng hai cách đánh giá cho ra hai kết luận hoàn toàn khác nhau",
             ha="center", fontsize=9.4, color=GRAY)
    save(fig, "fig11_so_sanh_backtest_vs_walkforward.png")


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    fig_equity()
    fig_multisymbol()
    fig_models()
    fig_by_exchange()
    fig_strategy_compare()
    print("OK")
