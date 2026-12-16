"""MACD indicator: fast EMA, slow EMA, and signal line."""

from __future__ import annotations

import pandas as pd

from app.indicators.ema import ema


# Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
def macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """Return a DataFrame with macd, macd_signal, and macd_hist columns."""
    # Đưa giá đóng cửa về dạng số thực trước khi tính các đường trung bình.
    close = series.astype(float)
    # Đường MACD đo khoảng cách giữa EMA ngắn hạn và EMA dài hạn.
    macd_line = ema(close, fast) - ema(close, slow)
    # Làm mượt đường MACD để tạo đường tín hiệu dùng làm mốc so sánh.
    signal_line = ema(macd_line, signal)
    # Histogram cho biết đường MACD nằm trên hay dưới đường tín hiệu và cách bao xa.
    hist = macd_line - signal_line
    # Giữ chỉ mục phiên ban đầu để ba chuỗi có thể ghép lại với bảng giá.
    return pd.DataFrame(
        {
            "macd": macd_line,
            "macd_signal": signal_line,
            "macd_hist": hist,
        },
        index=series.index,
    )
