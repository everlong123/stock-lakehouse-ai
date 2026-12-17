"""Relative Strength Index using Wilder's smoothing."""

from __future__ import annotations

import numpy as np
import pandas as pd


# Chuyển kết quả của result.astype về nơi gọi hàm.
def rsi(series: pd.Series, period: int = 14, *, state=None) -> pd.Series:
    """Return RSI values in [0, 100] for the given close series."""
    # Chu kỳ phải dương vì công thức làm mượt dùng hệ số 1 / period.
    if period <= 0:
        raise ValueError("RSI period must be a positive integer.")
    # Đổi giá sang số thực và lấy chênh lệch giữa hai phiên liên tiếp.
    close = series.astype(float)
    delta = close.diff()
    # Tách chênh lệch thành mức tăng và mức giảm. Cả hai chuỗi đều dùng độ lớn không âm.
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    # Làm mượt mức tăng và giảm theo hệ số Wilder. Các phiên chưa đủ lịch sử cho NaN.
    if state:
        # The first row of the resumed segment is the previous close.
        gain.iloc[0], loss.iloc[0] = state["gain"], state["loss"]
    warmup = 1 if state else period
    avg_gain = gain.ewm(alpha=1 / period, min_periods=warmup, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=warmup, adjust=False).mean()
    # Tránh chia cho 0 khi chưa có mức giảm. Công thức sau đó đưa tỷ lệ RS về thang 0–100.
    if state is not None and len(close) and pd.notna(avg_gain.iloc[-1]):
        state.update(gain=float(avg_gain.iloc[-1]), loss=float(avg_loss.iloc[-1]))
    rs = avg_gain / avg_loss.replace(0, np.nan)
    result = 100 - (100 / (1 + rs))
    # Gán 100 khi chuỗi chỉ có tăng và 0 khi chỉ có giảm. Chuỗi đi ngang hoàn toàn giữ NaN.
    result = result.mask(avg_loss.eq(0) & avg_gain.gt(0), 100.0)
    result = result.mask(avg_gain.eq(0) & avg_loss.gt(0), 0.0)
    # Giữ kiểu số thực để biểu diễn cả giá trị RSI lẫn các vị trí chưa xác định.
    return result.astype(float)
