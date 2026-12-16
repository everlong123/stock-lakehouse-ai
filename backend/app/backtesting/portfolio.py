"""Simple long-only portfolio used by the research backtester."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.backtesting.trade import Trade

# The relative tolerance used when checking whether an order fits inside the
# available cash. See `Portfolio.buy` for why it is needed.
_CASH_TOLERANCE = 1e-9


# Khai báo kiểu dữ liệu Portfolio. Các thuộc tính như initial_capital, cash, position_qty có kiểu ghi sau
# dấu hai chấm.
@dataclass
class Portfolio:
    """Cash plus a single-asset position."""

    # Lưu vốn khởi đầu, tiền mặt, vị thế hiện tại và thông tin mở vị thế.
    initial_capital: float
    cash: float
    position_qty: float = 0.0
    avg_entry_price: float = 0.0
    entry_time: object | None = None
    # The fee charged when the position was opened. Remembered so the
    # closed trade's PnL can include it - see `sell`.
    entry_fees: float = 0.0
    # Mỗi danh mục có danh sách giao dịch và đường vốn riêng, không dùng chung.
    realized_trades: list[Trade] = field(default_factory=list)
    equity_curve: list[dict] = field(default_factory=list)

    # Kiểm tra có nắm giữ tài sản hay không; danh mục không mô phỏng bán khống.
    @property
    def is_long(self) -> bool:
        # Danh mục chỉ hỗ trợ vị thế mua; số lượng dương nghĩa là đang nắm giữ.
        return self.position_qty > 0

    # Ghi một điểm đường vốn theo giá hiện tại và trả về tổng giá trị danh mục.
    def mark_to_market(self, timestamp, price: float) -> float:
        # Vốn hiện tại gồm tiền mặt và giá trị thị trường của số lượng đang giữ.
        equity = self.cash + self.position_qty * price
        # Whether the book was holding the stock at this point.
        #
        # WHY IT IS RECORDED PER BAR: the exposure of the strategy - the
        # share of sessions it actually held the stock - is a fact about
        # the run, and a reader comparing it with buy-and-hold needs it.
        # A strategy that beats the baseline by being flat 80% of the
        # time is a claim about TIMING; one that beats it while fully
        # invested is a claim about ENTRIES. The two must not be read the
        # same way, so the number is computed from the run itself rather
        # than guessed.
        self.equity_curve.append(
            {
                "timestamp": timestamp,
                "equity": equity,
                "price": price,
                "in_market": self.is_long,
            }
        )
        return equity

    # Mở vị thế bằng tiền mặt hiện có, dành sẵn tiền trả phí mua.
    def buy(self, timestamp, price: float, fee_pct: float, slippage_pct: float) -> None:
        # Không mua thêm khi đã có vị thế hoặc không còn tiền mặt.
        if self.is_long or self.cash <= 0:
            return
        # Mua chịu trượt giá tăng; dành một phần tiền để trả phí giao dịch.
        fill_price = price * (1 + slippage_pct)
        spendable = self.cash / (1 + fee_pct)
        quantity = spendable / fill_price
        fees = quantity * fill_price * fee_pct
        cost = quantity * fill_price + fees
        # WHY THE TOLERANCE: in exact arithmetic `cost` is identical to
        # `cash`; `spendable` excludes the entry fee. But floating point makes
        # `cost` land a hair ABOVE `cash` - on AAPL it was
        # 10910.740000000002 against 10910.74, a gap of 1.8e-12.
        #
        # The bare `cost > self.cash` check therefore REJECTED the order,
        # and because the portfolio never held a position again, every
        # later buy was skipped too. The visible symptom was a backtest
        # that reported a single trade for a strategy that fires eleven
        # times over the same history - the strategy looked broken when
        # in fact it was never allowed to trade.
        #
        # The tolerance is relative to the cash so it scales with the size
        # of the account, and it is far below the smallest amount of money
        # that could ever matter.
        # Cho phép sai số số thực rất nhỏ nhưng từ chối lệnh vượt tiền hoặc lượng không dương.
        if cost > self.cash * (1 + _CASH_TOLERANCE) or quantity <= 0:
            return
        # Trừ tiền và ghi thông tin vị thế; chặn số dư âm do sai số làm tròn.
        self.cash = max(self.cash - cost, 0.0)
        self.position_qty = quantity
        self.avg_entry_price = fill_price
        self.entry_time = timestamp
        # The entry fee is remembered so the CLOSED trade's PnL can
        # include it.
        #
        # WHY: the cash is reduced by the entry fee right here, so the
        # equity curve already reflects it. But the trade's PnL used to be
        # computed as `exit proceeds - exit fees - entry notional`, which
        # left the entry fee out of the PnL. The consequences were real:
        #
        #   * sum(trade.pnl) did NOT equal final_capital - initial_capital
        #     (on AAPL over 10 years the gap was 120.32, exactly the
        #     entry fees),
        #   * a trade that lost money could still be reported as a WIN,
        #     because the fee that pushed it underwater was not counted,
        #   * so the win rate and the profit factor were both wrong.
        #
        # Storing the entry fee makes the trade's PnL the true net result
        # of the round trip, so the two numbers agree.
        self.entry_fees = float(fees)

    # Đóng toàn bộ vị thế và trả giao dịch hoàn tất, hoặc None nếu không nắm giữ.
    def sell(self, timestamp, price: float, fee_pct: float, slippage_pct: float) -> Trade | None:
        # Không có vị thế thì không tạo giao dịch bán.
        if not self.is_long:
            return None
        # Bán chịu trượt giá giảm; tiền thu ròng đã trừ phí bán.
        fill_price = price * (1 - slippage_pct)
        proceeds = self.position_qty * fill_price
        fees = proceeds * fee_pct
        net = proceeds - fees
        # The PnL is the NET result of the round trip: the exit proceeds,
        # minus BOTH fees, minus the capital that was committed at entry.
        # Lãi/lỗ ròng trừ cả giá vốn lẫn phí mua; tỷ suất dùng giá vốn gồm phí.
        entry_notional = self.position_qty * self.avg_entry_price
        pnl = net - self.entry_fees - entry_notional
        cost_basis = entry_notional + self.entry_fees
        # Python xét cost_basis rồi chỉ tính nhánh được chọn để gán cho return_pct.
        return_pct = pnl / cost_basis if cost_basis else 0.0
        # Lưu đầy đủ thông tin mở, đóng và tổng phí của giao dịch hoàn tất.
        trade = Trade(
            entry_time=self.entry_time,
            exit_time=timestamp,
            entry_price=float(self.avg_entry_price),
            exit_price=float(fill_price),
            quantity=float(self.position_qty),
            side="long",
            pnl=float(pnl),
            return_pct=float(return_pct),
            # Both fees belong to the trade, not just the exit one.
            fees=float(self.entry_fees + fees),
        )
        # Cộng tiền bán, xóa trạng thái vị thế và lưu giao dịch đã đóng.
        self.cash += net
        self.position_qty = 0.0
        self.avg_entry_price = 0.0
        self.entry_time = None
        self.entry_fees = 0.0
        self.realized_trades.append(trade)
        return trade
