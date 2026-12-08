"""Moving-average crossover strategy."""

from __future__ import annotations

import pandas as pd

from app.backtesting.strategy_base import BaseStrategy
from app.indicators.sma import sma


# Chiến lược phát tín hiệu khi hai đường trung bình động đơn giản giao nhau.
class MACrossoverStrategy(BaseStrategy):
    """Buy when short SMA crosses above long SMA. Sell on the opposite cross."""

    name = "ma_crossover"

    # So sánh đường trung bình ngắn và dài qua hai thanh liên tiếp để nhận ra điểm giao cắt.
    def generate_signals(self, frame: pd.DataFrame) -> pd.Series:
        # Đọc số phiên cho hai đường trung bình, dùng giá trị mặc định nếu thiếu.
        short_window = int(self.parameters.get("short_window", 20))
        long_window = int(self.parameters.get("long_window", 50))
        # Tính SMA ngắn hạn và dài hạn từ chuỗi giá đóng cửa.
        close = frame["close"]
        short_ma = sma(close, short_window)
        long_ma = sma(close, long_window)
        # Chênh lệch giữa các trạng thái liên tiếp cho biết thời điểm giao cắt.
        position = (short_ma > long_ma).astype(int)
        signal = position.diff().fillna(0)
        # Giới hạn tín hiệu: +1 mua, -1 bán và 0 không giao dịch.
        # +1 golden cross, -1 death cross
        return signal.clip(-1, 1)
