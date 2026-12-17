"""Technical indicator features for the Gold layer."""

from __future__ import annotations

import pandas as pd

from app.indicators.service import IndicatorConfig, add_indicators


# Chuyển kết quả của add_indicators về nơi gọi hàm.
def add_technical_features(frame: pd.DataFrame, config: IndicatorConfig | None = None, *, previous=None, state=None) -> pd.DataFrame:
    """Attach SMA/EMA/RSI/MACD/Bollinger features."""
    # Dùng chung công thức với API chỉ báo để tầng Gold và giao diện đọc cùng cách tính.
    return add_indicators(frame, config=config, previous=previous, state=state)
