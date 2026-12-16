"""Backtest performance metrics. Historical only; not a future-profit guarantee."""

# Các chỉ số mô tả kết quả kiểm thử trong quá khứ, không bảo đảm lợi nhuận tương lai.
from __future__ import annotations

import numpy as np
import pandas as pd

from app.backtesting.trade import Trade


# Kết quả là từ điển với các khóa như total_return, final_capital, win_rate, sharpe_ratio.
def compute_metrics(
    equity_curve: list[dict],
    trades: list[Trade],
    initial_capital: float,
    periods_per_year: float = 252.0,
) -> dict[str, float | None]:
    """Compute academic backtest statistics from an equity curve and closed trades."""
    # equity_curve chứa các điểm vốn theo thứ tự thời gian; trades là giao dịch đã đóng.
    # periods_per_year là số kỳ dùng quy đổi Sharpe theo năm, mặc định 252.
    # Không có điểm vốn: trả kết quả mặc định, giữ nguyên vốn ban đầu.
    if not equity_curve:
        return {
            "total_return": 0.0,
            "final_capital": float(initial_capital),
            "win_rate": 0.0,
            "sharpe_ratio": 0.0,
            "maximum_drawdown": 0.0,
            "number_of_trades": 0,
            "profit_factor": None,
        }
    # Tách giá trị tài khoản thành chuỗi số để tính thống kê theo thời gian.
    equity = pd.Series([point["equity"] for point in equity_curve], dtype=float)
    # Công thức giả định vốn ban đầu khác 0; tỷ lệ 0,1 tương ứng tăng 10%.
    # Lợi nhuận tổng là tỷ lệ thay đổi giữa vốn cuối và vốn ban đầu.
    final_capital = float(equity.iloc[-1])
    total_return = (final_capital / initial_capital) - 1.0
    # Tính lợi suất từng kỳ; bỏ giá trị đầu vì không có kỳ trước để so sánh.
    returns = equity.pct_change().dropna()
    # Mặc định Sharpe bằng 0 khi không đủ lợi suất hoặc độ lệch chuẩn không dương.
    sharpe = 0.0
    # Sharpe ở đây không trừ lãi suất phi rủi ro; std dùng mặc định mẫu của pandas.
    # Chỉ tính Sharpe khi có dữ liệu và độ lệch chuẩn khác 0; quy đổi theo năm.
    if not returns.empty and returns.std() > 0:
        sharpe = float(np.sqrt(periods_per_year) * returns.mean() / returns.std())
    # Đỉnh vốn lũy kế là mốc so sánh để tính mức giảm tại mỗi thời điểm.
    running_max = equity.cummax()
    # Tỷ lệ thường không dương; thay đỉnh 0 bằng NaN để tránh phép chia cho 0.
    drawdown = (equity - running_max) / running_max.replace(0, np.nan)
    # Lấy mức giảm âm sâu nhất; trường hợp toàn NaN vẫn có thể trả NaN.
    max_dd = float(drawdown.min()) if not drawdown.empty else 0.0

    # Tách lãi/lỗ của giao dịch đã đóng; giao dịch hòa không thuộc nhóm thắng hay thua.
    pnls = [trade.pnl for trade in trades]
    # Trong biểu thức tạo wins, pnl lần lượt nhận từng phần tử của pnls. Phần if giữ lại các phần tử thỏa
    # điều kiện.
    wins = [pnl for pnl in pnls if pnl > 0]
    losses = [pnl for pnl in pnls if pnl < 0]
    # Tỷ lệ thắng chia cho tất cả giao dịch đã đóng, kể cả giao dịch hòa.
    win_rate = (len(wins) / len(pnls)) if pnls else 0.0
    # Tổng lãi dương chia cho trị tuyệt đối tổng lỗ tạo profit factor.
    gross_profit = float(sum(wins)) if wins else 0.0
    # Python xét losses rồi chỉ tính nhánh được chọn để gán cho gross_loss.
    gross_loss = float(abs(sum(losses))) if losses else 0.0
    # Không có tổng lỗ thì không chia cho 0; None biểu thị không xác định.
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else None
    # Trả chỉ số dưới dạng số Python; số giao dịch là số nguyên, profit factor có thể None.
    return {
        "total_return": float(total_return),
        "final_capital": final_capital,
        "win_rate": float(win_rate),
        "sharpe_ratio": float(sharpe),
        "maximum_drawdown": float(max_dd),
        "number_of_trades": int(len(trades)),
        "profit_factor": profit_factor,
    }


# Duyệt range(len(equity_curve)), lần lượt đặt mỗi phần tử vào i để tạo kết quả.
def drawdown_series(equity_curve: list[dict]) -> list[dict]:
    # Nhận danh sách điểm vốn theo thời gian, trả danh sách timestamp và drawdown
    # tương ứng; drawdown là tỷ lệ so với đỉnh vốn đã đạt đến thời điểm đó.
    # Tạo chuỗi sụt giảm theo từng mốc thời gian để biểu diễn trên biểu đồ.
    # Không có điểm vốn thì không có điểm biểu đồ.
    if not equity_curve:
        return []
    # Tách giá trị tài khoản thành chuỗi số để tính thống kê theo thời gian.
    equity = pd.Series([point["equity"] for point in equity_curve], dtype=float)
    # Đỉnh vốn lũy kế là mốc so sánh để tính mức giảm tại mỗi thời điểm.
    running_max = equity.cummax()
    # Đỉnh bằng 0 được đổi thành NaN để tránh phép chia không hợp lệ.
    dd = (equity - running_max) / running_max.replace(0, np.nan)
    # Khi đỉnh bằng 0, kết quả thiếu được thay bằng 0 trong dữ liệu trả về.
    # Giữ timestamp gốc và thứ tự điểm; giá trị drawdown được chuyển sang float.
    return [
        {
            "timestamp": equity_curve[i]["timestamp"],
            "drawdown": float(dd.iloc[i]) if pd.notna(dd.iloc[i]) else 0.0,
        }
        for i in range(len(equity_curve))
    ]
