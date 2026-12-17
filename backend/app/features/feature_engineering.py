"""Gold-layer feature engineering orchestrator."""

from __future__ import annotations

import pandas as pd

from app.core.exceptions import DataValidationError
from app.features.advanced_features import (
    add_advanced_indicators,
    add_candlestick_features,
    add_volume_profile_features,
    add_composite_signals,
)
from app.features.macro_features import (
    MacroFeatureBuilder,
    add_market_asof_features,
    add_market_regime_features,
)
from app.features.price_features import add_price_features
from app.features.target_features import add_target_features
from app.features.technical_features import add_technical_features

# Columns that are *not* derived features - everything else is considered a
# prior derived feature and is dropped before we re-derive them.  This makes
# build_gold_features idempotent and tolerant of contaminated Silver inputs
# (e.g. parquet files that already contain prior Gold features).
# Dùng danh sách cột gốc để mỗi lần xây lại Gold đều tính đặc trưng trên cùng loại đầu vào.
_BASE_INPUT_COLUMNS = (
    "symbol",
    "timestamp",
    "available_at",
    "open",
    "high",
    "low",
    "close",
    "adj_close",
    "volume",
    "source",
    "ingestion_time",
    "year",
    "month",
)


# Lấy phần (:, ~result.columns.duplicated()) từ result.loc làm kết quả.
def build_gold_features(
    frame: pd.DataFrame,
    include_macro: bool = True,
    market_index: pd.DataFrame | None = None,
    *, previous=None, state=None,
) -> pd.DataFrame:
    """
    Build Gold features per symbol, sorted by timestamp, with no future leakage.

    Args:
        frame: DataFrame with OHLCV columns
        include_macro: Whether to include macro features (slower but more context for ML)

    Returns:
        DataFrame with all features
    """
    # Kiểm tra mã, thời gian và dữ liệu OHLCV trước khi chạy các phép tính theo phiên.
    required = {"symbol", "timestamp", "open", "high", "low", "close", "volume"}
    missing = required - set(frame.columns)
    if missing:
        raise DataValidationError(f"Feature engineering missing columns: {sorted(missing)}")

    # Strip any pre-existing derived columns so the pipeline is idempotent.
    # Chỉ lấy cột có sẵn. Một số cột bổ sung như giá điều chỉnh hoặc nguồn dữ liệu có thể vắng mặt.
    keep = [c for c in _BASE_INPUT_COLUMNS if c in frame.columns]
    working_input = frame.loc[:, keep].copy()

    parts: list[pd.DataFrame] = []
    # Chỉ tạo bộ xử lý vĩ mô khi cần thêm thông tin bên ngoài chuỗi giá của mã.
    macro_builder = MacroFeatureBuilder() if include_macro else None

    # Tách từng mã trước khi sắp theo thời gian để phép tính cửa sổ không trộn dữ liệu giữa các mã.
    for symbol, group in working_input.groupby("symbol", sort=True):
        ordered = group.sort_values("timestamp").copy().reset_index(drop=True)

        # Core features (basic technical indicators)
        if state is not None and working_input.symbol.nunique() != 1:
            raise ValueError("Indicator checkpoints are per symbol")
        ordered = add_technical_features(ordered, previous=previous, state=state)
        ordered = add_price_features(ordered)
        ordered = add_market_asof_features(ordered, market_index)
        # Tạo nhãn dự báo riêng từ giá phiên sau. Khi huấn luyện, nhãn là đầu ra cần học.
        ordered = add_target_features(ordered)

        # Advanced indicators (momentum, volatility, trend strength)
        ordered = add_advanced_indicators(ordered)

        # Candlestick patterns
        ordered = add_candlestick_features(ordered)

        # Volume profile features
        ordered = add_volume_profile_features(ordered)

        # Composite signals
        ordered = add_composite_signals(ordered)

        # Market regime features
        ordered = add_market_regime_features(ordered)

        # Macro features (optional - adds context but slower)
        # Chỉ bổ sung dữ liệu vĩ mô khi được bật và mã có trên 50 dòng. Lỗi nguồn vĩ mô vẫn cho phép giữ đặc trưng giá.
        if macro_builder is not None and len(ordered) > 50:
            try:
                ordered = macro_builder.build(ordered)
            except Exception:
                pass  # Skip macro if provider fails

        # Gắn lại mã cho mỗi bảng đã xử lý trước khi gom các mã vào một bảng.
        ordered["symbol"] = symbol
        parts.append(ordered)

    # Đánh lại chỉ mục sau khi nối các nhóm theo chiều dọc rồi giữ cột đầu tiên nếu tên bị trùng.
    result = pd.concat(parts, ignore_index=True)
    return result.loc[:, ~result.columns.duplicated()]


# Chuyển kết quả của build_gold_features về nơi gọi hàm.
def build_gold_features_simple(frame: pd.DataFrame) -> pd.DataFrame:
    """Build Gold features without macro features (faster for simple use cases)."""
    # Dùng cùng quy trình tạo đặc trưng với phần vĩ mô tắt.
    return build_gold_features(frame, include_macro=False)


# Chuyển kết quả của reset_index về nơi gọi hàm.
def drop_warmup_rows(frame: pd.DataFrame, feature_columns: list[str]) -> pd.DataFrame:
    """Drop rows with NaN features. Target NaNs on the last row are expected."""
    # Lọc theo cột đầu vào đã chọn. Nhãn phiên cuối có thể thiếu vì chưa có giá thực tế phiên tiếp theo.
    return frame.dropna(subset=feature_columns).reset_index(drop=True)
