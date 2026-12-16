"""Function-calling tool registry shared by every LLM provider.

The schemas are written in the OpenAI function-calling JSON shape because that
format is the lingua franca: Gemini's converter in
:mod:`app.agent.llm_client` translates them into the equivalent Gemini
``function_declarations`` payload, so a single schema definition works for
both the live Gemini client and the keyword router fallback.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.agent.retrieval import SearchInput, search_documents

# Nhập hàm thực thi cùng model kiểm tra đầu vào theo từng nhóm công cụ.
from app.agent.tools.fundamental_tools import (
    BalanceSheetInput,
    CashFlowInput,
    FundamentalMetricsInput,
    IncomeStatementInput,
    MarketIndexInput,
    OrderBookInput,
    get_balance_sheet,
    get_cash_flow,
    get_fundamental_metrics,
    get_income_statement,
    get_market_index,
    get_orderbook,
)
from app.agent.tools.global_tools import GLOBAL_TOOLS
from app.agent.tools.stock_tools import (
    BacktestInput,
    CompareInput,
    ForecastInput,
    HistoricalQuoteInput,
    IndicatorInput,
    MarketSummaryInput,
    StockQueryInput,
    calculate_indicators,
    compare_five_session_paths,
    compare_models,
    forecast_stock,
    get_market_summary,
    query_historical_price,
    query_stock_data,
    run_backtest,
)
from app.agent.tools.system_tools import (
    PublicGuideInput,
    StorageStatsInput,
    SymbolsInfoInput,
    SystemArchitectureInput,
    TrainedModelsInput,
    get_public_guide,
    get_storage_stats,
    get_symbols_info,
    get_system_architecture,
    get_trained_models,
)
from app.agent.tools.walkforward_tools import WalkForwardInput, run_walk_forward
from app.core.constants import ALL_SYMBOLS
from app.core.logging_config import get_logger
from app.services.symbol_catalog import stored_symbols

# Ánh xạ tên công cụ do mô hình chọn sang hàm Python thực tế.
TOOL_FUNCTIONS: dict[str, Callable[..., dict[str, Any]]] = {
    "search_documents": search_documents,
    "get_public_guide": get_public_guide,
    # Stock data
    "query_stock_data": query_stock_data,
    "query_historical_price": query_historical_price,
    "get_market_summary": get_market_summary,
    # Technical indicators
    "calculate_indicators": calculate_indicators,
    # Forecasting
    "forecast_stock": forecast_stock,
    "compare_five_session_paths": compare_five_session_paths,
    "compare_models": compare_models,
    # Backtesting
    "run_backtest": run_backtest,
    "run_walk_forward": run_walk_forward,
    # Fundamental
    "get_fundamental_metrics": get_fundamental_metrics,
    "get_income_statement": get_income_statement,
    "get_balance_sheet": get_balance_sheet,
    "get_cash_flow": get_cash_flow,
    # Market data
    "get_market_index": get_market_index,
    "get_orderbook": get_orderbook,
    # System / project metadata (NEW)
    "get_symbols_info": get_symbols_info,
    "get_trained_models": get_trained_models,
    "get_system_architecture": get_system_architecture,
    "get_storage_stats": get_storage_stats,
}

# Ánh xạ cùng tên sang model dùng để kiểm tra và chuẩn hóa đối số.
TOOL_MODELS = {
    "get_public_guide": PublicGuideInput,
    "query_stock_data": StockQueryInput,
    "search_documents": SearchInput,
    "query_historical_price": HistoricalQuoteInput,
    "get_market_summary": MarketSummaryInput,
    "calculate_indicators": IndicatorInput,
    "forecast_stock": ForecastInput,
    "compare_five_session_paths": CompareInput,
    "compare_models": CompareInput,
    "run_backtest": BacktestInput,
    "run_walk_forward": WalkForwardInput,
    "get_fundamental_metrics": FundamentalMetricsInput,
    "get_income_statement": IncomeStatementInput,
    "get_balance_sheet": BalanceSheetInput,
    "get_cash_flow": CashFlowInput,
    "get_market_index": MarketIndexInput,
    "get_orderbook": OrderBookInput,
    # System tools (NEW)
    "get_symbols_info": SymbolsInfoInput,
    "get_trained_models": TrainedModelsInput,
    "get_system_architecture": SystemArchitectureInput,
    "get_storage_stats": StorageStatsInput,
}

# Mô tả chức năng được đưa vào schema để mô hình chọn công cụ phù hợp.
TOOL_DESCRIPTIONS = {
    "get_public_guide": "Kiến thức đã duyệt về lưu trữ, quyền truy cập, dự báo, chỉ báo, đánh giá mô hình và khả năng của Anchor. Dùng cho câu hỏi khái niệm hoặc hướng dẫn.",
    "query_stock_data": "Lấy dữ liệu OHLCV thật từ lakehouse, không được bịa giá.",
    "search_documents": "Tìm kiếm kết hợp từ khóa và vector. kind=news cho tin tức, report cho báo cáo, guide cho kiến thức. Dùng symbol khi hỏi doanh nghiệp.",
    "query_historical_price": "Tra giá đóng cửa tại hoặc trước ngày được hỏi. Chỉ dùng sessions_ago khi đếm lùi theo phiên.",
    "get_market_summary": "Tóm tắt giá, biến động và RSI hiện tại từ dữ liệu lakehouse.",
    "calculate_indicators": "Tính SMA, EMA, RSI, MACD, Bollinger từ dữ liệu thật.",
    "forecast_stock": "Chạy dự báo mean close bằng mô hình đã train. Trả giá kỳ vọng, lệch so với đóng cửa mốc, khoảng không bất ngờ, đúng chiều. Không phải lệnh mua. Báo lỗi nếu chưa train.",
    "compare_five_session_paths": "Đánh giá hồi cứu 5 phiên trên Gold. So hồi quy trực tiếp, đệ quy, ARIMA, LSTM khả dụng và giữ nguyên giá, lấy MAE T+1..5, đúng chiều từng bước và ngày sai nhiều nhất.",
    "compare_models": "So sánh MAE/RMSE/MAPE/Directional Accuracy của các mô hình đã train.",
    "run_backtest": "Chạy backtest lịch sử MA Crossover hoặc RSI. Không phải giao dịch thật.",
    "run_walk_forward": "Chạy walk-forward validation - phương pháp backtest nghiêm ngặt, đánh giá trên nhiều windows để tránh overfitting.",
    "get_fundamental_metrics": "Lấy metrics tài chính (P/E, P/B, ROE, ROA, v.v.) cho một mã.",
    "get_income_statement": "Lấy báo cáo thu nhập (doanh thu, lợi nhuận) qua các năm.",
    "get_balance_sheet": "Lấy bảng cân đối kế toán (tài sản, nợ, vốn chủ sở hữu).",
    "get_cash_flow": "Lấy báo cáo lưu chuyển tiền tệ (dòng tiền hoạt động, đầu tư, tài chính).",
    "get_market_index": "Lấy dữ liệu chỉ số thị trường US (^GSPC: S&P 500, ^DJI: Dow Jones, ^IXIC: NASDAQ).",
    "get_orderbook": "Lấy sổ lệnh (bid/ask) hiện tại cho một mã.",
    # System / project metadata tools (NEW)
    "get_symbols_info": "Trả về thống kê số mã hệ thống hỗ trợ (US, global, VN, crypto, indexes) kèm danh sách data providers. Dùng khi user hỏi 'có bao nhiêu mã?', 'track những mã nào?', 'có mã Việt Nam không?'.",
    "get_trained_models": "Liệt kê các mô hình ML đã train trong hệ thống (linear_regression, arima, lstm) kèm MAE/RMSE/MAPE/DA. Lọc theo symbol nếu cần. Dùng khi user hỏi 'đã train model nào?', 'model nào đã train cho VCB?'.",
    "get_system_architecture": "Mô tả kiến trúc runtime của hệ thống: Bronze/Silver/Gold, providers, tech stack (FastAPI/MinIO/MySQL), auto-refresh, danh sách công cụ. Dùng khi user hỏi 'kiến trúc?', 'stack gì?', 'hệ thống gồm gì?'.",
    "get_storage_stats": "Thống kê số object + dung lượng từng bucket MinIO (bronze/silver/gold/models/backtests/fundamentals) + số symbol có dữ liệu thật ở mỗi layer. Dùng khi user hỏi 'MinIO có bao nhiêu file?', 'Bronze có dữ liệu chưa?'.",
}


# Đóng gói tên, mô tả và schema đầu vào để mô hình biết cách chọn công cụ.
for name, (schema, function, description) in GLOBAL_TOOLS.items():
    TOOL_MODELS[name] = schema
    TOOL_FUNCTIONS[name] = function
    TOOL_DESCRIPTIONS[name] = description


# Biến specs giữ kết quả được chuyển về nơi gọi.
def openai_tools() -> list[dict[str, Any]]:
    """Return JSON schemas for OpenAI function calling."""
    # Duyệt mô tả theo thứ tự đăng ký và lấy JSON Schema từ model tương ứng.
    specs = []
    # items() lấy từng cặp khóa và giá trị của TOOL_DESCRIPTIONS để gán vào (name, description).
    for name, description in TOOL_DESCRIPTIONS.items():
        model = TOOL_MODELS.get(name)
        schema = {"type": "object", "properties": {}, "required": []}
        if model is not None:
            schema = model.model_json_schema()

        # Đóng gói tên, mô tả và tham số theo định dạng function calling.
        specs.append({
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": schema,
            },
        })
    return specs


# Tìm công cụ theo tên, kiểm tra tham số theo schema và gọi hàm tương ứng.
def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    # Từ chối tên chưa đăng ký trước khi kiểm tra đối số hoặc thực thi.
    if name not in TOOL_FUNCTIONS or name not in TOOL_MODELS:
        return {"error": "Công cụ này chưa được cấp cho agent."}
    model = TOOL_MODELS[name]
    if not isinstance(arguments, dict) or arguments.keys() - model.model_fields.keys():
        return {"error": "Tham số nằm ngoài phạm vi của công cụ."}
    try:
        kwargs = model.model_validate(arguments).model_dump()
    except ValidationError:
        return {"error": "Tham số công cụ không hợp lệ."}
    symbol = kwargs.get("symbol")
    if symbol is not None:
        symbol = symbol.strip().upper()
        if not re.fullmatch(r"\^?[A-Z0-9]+(?:[.=\-][A-Z0-9]+)*", symbol, flags=re.ASCII):
            return {"error": "Mã chứng khoán không hợp lệ."}
        if symbol not in ALL_SYMBOLS and symbol not in stored_symbols():
            return {"error": "Mã này chưa có trong danh mục Anchor."}
        kwargs["symbol"] = symbol
    try:
        return TOOL_FUNCTIONS[name](**kwargs)
    except Exception as exc:
        get_logger(__name__).warning("Agent tool %s failed (%s)", name, type(exc).__name__)
        return {"error": "Công cụ chưa lấy được kết quả cho yêu cầu này."}
