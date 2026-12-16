"""Bollinger Bands."""

from __future__ import annotations

import pandas as pd

from app.indicators.sma import sma


# Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
def bollinger_bands(
    series: pd.Series,
    window: int = 20,
    std_multiplier: float = 2.0,
) -> pd.DataFrame:
    """Return middle, upper, and lower Bollinger Bands."""
    # Đưa chuỗi giá về dạng số thực để tính trung bình và độ lệch chuẩn trên cùng dữ liệu.
    close = series.astype(float)
    # Dải giữa là giá trung bình trong số phiên được chọn.
    middle = sma(close, window)
    # Độ lệch chuẩn trong cùng cửa sổ đo mức phân tán của giá. Thiếu phiên thì giữ NaN.
    rolling_std = close.rolling(window=window, min_periods=window).std()
    # Cộng và trừ cùng một độ rộng quanh dải giữa. Giá biến động mạnh làm hai dải cách xa hơn.
    upper = middle + std_multiplier * rolling_std
    lower = middle - std_multiplier * rolling_std
    # Trả ba dải với chỉ mục gốc để từng giá trị khớp đúng phiên giao dịch.
    return pd.DataFrame(
        {
            "bb_middle": middle,
            "bb_upper": upper,
            "bb_lower": lower,
        },
        index=series.index,
    )
