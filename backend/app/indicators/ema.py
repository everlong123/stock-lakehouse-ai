"""Exponential moving average."""

from __future__ import annotations

import pandas as pd


# Chuyển kết quả của mean về nơi gọi hàm.
def ema(series: pd.Series, window: int) -> pd.Series:
    """Return the exponential moving average of `series` using span=`window`."""
    # EMA cần số phiên dương để xác định trọng số của dữ liệu mới.
    if window <= 0:
        raise ValueError("EMA window must be a positive integer.")
    # Tính EMA theo công thức đệ quy, trong đó giá gần đây có trọng số cao hơn.
    # Chỉ xuất kết quả sau khi thu đủ số phiên yêu cầu.
    return series.astype(float).ewm(span=window, adjust=False, min_periods=window).mean()
