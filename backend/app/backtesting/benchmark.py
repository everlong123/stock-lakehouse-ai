"""Buy-and-hold benchmark - the null hypothesis every strategy must beat.

WHY A SHARED MODULE
-------------------
The benchmark appears in two places: the per-symbol backtest response
(the UI draws it next to the strategy's equity curve) and the
multi-symbol walk-forward report (the distribution of strategy results
against the distribution of benchmark results). If the two computed it
separately they would drift, and the headline number - "did the strategy
beat buy-and-hold?" - would be a comparison between two different
definitions. So there is one implementation here and both callers use
it.

WHY BUY-AND-HOLD AND NOT A MARKET INDEX
----------------------------------------
An index (SPX, VN-Index) is a different asset with different risk and
different currency. Buy-and-hold of THE SAME symbol on THE SAME bars is
the strictest comparison available: same instrument, same period, same
friction, same execution convention. It answers "was the timing better
than just holding?", which is the only question the strategy actually
claims to answer.

FAIRNESS OF THE COMPARISON
--------------------------
The benchmark pays the SAME costs as the strategy:
  * one entry fee and one exit fee, at the same rates,
  * the same slippage on both the buy and the sell,
  * execution at the next bar's open, exactly like the strategy.

A benchmark that was allowed free fills would flatter the strategy, and
a benchmark that paid no fees would flatter the baseline. Both would be
wrong, so both are charged.
"""

# Mốc so sánh mua và nắm giữ dùng cùng mã, khoảng thời gian, phí và trượt giá
# với chiến lược; kết quả chỉ phản ánh dữ liệu lịch sử.
from __future__ import annotations

import pandas as pd

from app.backtesting.metrics import compute_metrics
from app.backtesting.simulator import simulate


# Biến signals giữ kết quả được chuyển về nơi gọi.
def buy_and_hold_signal(frame: pd.DataFrame) -> pd.Series:
    """Signal series that buys on the first bar and sells on the last.

    The signal is shifted by one bar by the caller, so the entry happens
    on the SECOND bar's open and the exit on the bar after the last
    signal. The forced close at the end of the series is handled by
    ``simulate``, which closes any open position on the final close.
    """
    # Đầu vào là bảng giá; đầu ra là Series số thực cùng index: 1 mua, -1 bán, 0 giữ.
    # Hàm này chỉ tạo tín hiệu, chưa thực hiện giao dịch hay dịch sang phiên sau.
    # Khởi tạo tín hiệu trung tính cho mọi phiên, giữ cùng chỉ mục với dữ liệu giá.
    signals = pd.Series(0.0, index=frame.index, dtype=float)
    # Bảng rỗng không có vị trí đầu/cuối để đặt tín hiệu.
    if len(frame) == 0:
        return signals
    # Phát tín hiệu mua ở phiên đầu và bán ở phiên cuối nếu có hơn một phiên.
    signals.iloc[0] = 1.0
    # Một phiên chỉ có tín hiệu mua; tránh ghi đè bằng tín hiệu bán cùng vị trí.
    if len(frame) > 1:
        signals.iloc[-1] = -1.0
    return signals


# Trả về 3 giá trị theo thứ tự metrics, equity_curve, drawdown.
def run_buy_and_hold(
    frame: pd.DataFrame,
    initial_capital: float = 10_000.0,
    transaction_fee: float = 0.001,
    slippage: float = 0.0005,
    *,
    prior_decision: bool = False,
) -> tuple[dict, list[dict], list[dict]]:
    """Run buy-and-hold over ``frame``.

    ``prior_decision=True`` supplies a buy decision from the preceding bar,
    allowing entry at the first open, as in a warmed-up walk-forward window.
    By default the decision is made on the first bar for second-open entry.

    Returns:
        ``(metrics, equity_curve, drawdown)`` - the same shapes the
        backtest engine returns for the strategy, so the UI can render
        the two curves with one code path.
    """
    # Nhận bảng giá, vốn đầu, tỷ lệ phí và trượt giá; trả bộ ba gồm
    # chỉ số, đường vốn và đường sụt giảm để đối chiếu với chiến lược.
    from app.backtesting.metrics import drawdown_series

    # Without a prior decision, at least two bars are needed for entry.
    if frame.empty or (len(frame) < 2 and not prior_decision):
        return {}, [], []

    # Không thay đổi bảng đầu vào; chỉ mục mới giúp tín hiệu khớp từng dòng giá.
    # Đánh lại chỉ mục để tín hiệu và các dòng giá khớp vị trí.
    working = frame.reset_index(drop=True)
    signals = buy_and_hold_signal(working)
    # Next-bar execution, identical to the strategy path.
    # Dịch tín hiệu một phiên; phiên đầu chưa có tín hiệu từ quá khứ.
    # Tín hiệu bán ở phiên cuối không có phiên kế tiếp để khớp: vị thế còn mở
    # được simulate đóng bắt buộc tại giá đóng cửa cuối, vẫn tính phí và trượt giá.
    execution_signal = signals.shift(1).fillna(0)
    if prior_decision:
        execution_signal.iloc[0] = 1.0

    # Dùng cùng bộ mô phỏng và cùng chi phí như chiến lược để so sánh nhất quán.
    portfolio, _markers = simulate(
        working,
        execution_signal,
        initial_capital,
        transaction_fee,
        slippage,
    )
    # Không có điểm định giá thì không thể tạo chỉ số hoặc hai chuỗi biểu đồ.
    # _markers là điểm đánh dấu giao dịch từ simulator, không thuộc kết quả hàm này.
    if not portfolio.equity_curve:
        return {}, [], []

    # Tính chỉ số từ đường vốn và các giao dịch đã đóng.
    metrics = compute_metrics(
        portfolio.equity_curve, portfolio.realized_trades, initial_capital
    )
    # Mỗi điểm đường vốn gồm thời gian, vốn và giá; ép kiểu để dễ tuần tự hóa.
    # Chuyển timestamp và giá trị số sang dạng thuận tiện cho dữ liệu trả về.
    equity_curve = [
        {
            "timestamp": str(point["timestamp"]),
            "equity": float(point["equity"]),
            "price": float(point["price"]),
        }
        for point in portfolio.equity_curve
    ]
    # drawdown_series tính tỷ lệ giảm so với đỉnh vốn tích lũy tại từng phiên.
    # Tạo thêm chuỗi mức giảm so với đỉnh vốn cho biểu đồ.
    drawdown = [
        {"timestamp": str(point["timestamp"]), "drawdown": float(point["drawdown"])}
        for point in drawdown_series(portfolio.equity_curve)
    ]
    return metrics, equity_curve, drawdown
