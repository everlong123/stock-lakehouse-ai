"""Tool package."""

# Nhóm công cụ cung cấp dữ liệu cho AI Agent theo từng lĩnh vực.
# Tập hợp tool truy vấn thị trường, dự báo và kiểm thử chiến lược.
from app.agent.tools.stock_tools import (
    calculate_indicators,
    compare_models,
    forecast_stock,
    get_market_summary,
    query_stock_data,
    run_backtest,
)

# Tập hợp tool cung cấp thông tin mã, mô hình, kiến trúc và lưu trữ.
from app.agent.tools.system_tools import (
    get_storage_stats,
    get_symbols_info,
    get_system_architecture,
    get_trained_models,
)

# Xác định các tên được xuất khi import toàn bộ nội dung package.
__all__ = [
    "query_stock_data",
    "calculate_indicators",
    "forecast_stock",
    "compare_models",
    "run_backtest",
    "get_market_summary",
    # System / project metadata (NEW)
    "get_symbols_info",
    "get_trained_models",
    "get_system_architecture",
    "get_storage_stats",
]