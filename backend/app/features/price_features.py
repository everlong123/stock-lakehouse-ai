"""Price-derived features computed only from current and past values."""

from __future__ import annotations

import numpy as np
import pandas as pd


# Biến result giữ kết quả được chuyển về nơi gọi.
def add_price_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Add returns, log returns, and price/volume changes."""
    # Tạo bảng riêng để gắn đặc trưng mà không sửa bảng của bên gọi.
    result = frame.copy()
    # Chuẩn hóa giá đóng cửa và khối lượng về số thực để tính tỷ lệ thay đổi.
    close = result["close"].astype(float)
    volume = result["volume"].astype(float)
    # Tính tỷ suất thay đổi và log của tỷ số giữa giá hiện tại và giá phiên trước.
    result["return"] = close.pct_change()
    result["log_return"] = np.log(close / close.shift(1))
    # Lưu chênh lệch tuyệt đối của giá và tỷ lệ thay đổi khối lượng so với phiên trước.
    result["price_change"] = close.diff()
    # A zero-volume session has no defined relative change on the next day.
    result["volume_change"] = volume.div(volume.shift().replace(0.0, np.nan)) - 1.0
    # Dùng 20 quan sát để đo độ biến động của tỷ suất, khoảng giá và khối lượng trung bình.
    result["rolling_std_20"] = result["return"].rolling(window=20, min_periods=20).std()
    result["rolling_min_20"] = close.rolling(window=20, min_periods=20).min()
    result["rolling_max_20"] = close.rolling(window=20, min_periods=20).max()
    result["volume_ma_20"] = volume.rolling(window=20, min_periods=20).mean()
    # Đưa giá, tỷ suất và khối lượng của các phiên trước lên dòng hiện tại để mô hình dùng lịch sử.
    result["close_lag_1"] = close.shift(1)
    result["close_lag_2"] = close.shift(2)
    result["return_lag_1"] = result["return"].shift(1)
    result["volume_lag_1"] = volume.shift(1)
    return result
