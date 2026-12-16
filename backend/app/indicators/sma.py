"""Simple moving average."""

from __future__ import annotations

import pandas as pd


# Chuyển kết quả của mean về nơi gọi hàm.
def sma(series: pd.Series, window: int) -> pd.Series:
    """Return the simple moving average of `series` over `window` periods."""
    # Số phiên phải dương để tạo được một cửa sổ tính trung bình.
    if window <= 0:
        raise ValueError("SMA window must be a positive integer.")
    # Tính trung bình đều cho từng cửa sổ trượt. Nếu chưa đủ số phiên thì kết quả là NaN.
    return series.astype(float).rolling(window=window, min_periods=window).mean()
