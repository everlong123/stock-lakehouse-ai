"""Pydantic tool I/O schemas and executable tool functions."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import ALL_SYMBOLS
from app.core.exceptions import NotFoundError
from app.forecasting.predictor import GENERAL_DISCLAIMER
from app.lakehouse.exchange_timezone import session_day_of
from app.services.backtest_service import BacktestService
from app.services.forecasting_service import ForecastingService
from app.services.indicator_service import IndicatorService
from app.services.market_service import MarketService


# Các mô hình Pydantic mô tả đầu vào và đầu ra của từng công cụ.
# Field đặt giá trị mặc định cùng giới hạn kiểm tra khi dữ liệu được xác thực.
class StockQueryInput(BaseModel):
    symbol: str = Field(description="Ticker symbol, e.g. AAPL")
    lookback_bars: int = Field(default=60, ge=5, le=500)


# Khai báo kiểu dữ liệu HistoricalQuoteInput. Các thuộc tính như symbol, as_of, sessions_ago có kiểu ghi
# sau dấu hai chấm.
class HistoricalQuoteInput(BaseModel):
    symbol: str
    as_of: date = Field(description="Ngày giới hạn theo lịch, YYYY-MM-DD")
    sessions_ago: int = Field(default=0, ge=0, le=500)


# Khai báo kiểu dữ liệu StockQueryOutput. Các thuộc tính như symbol, last_close, change_pct có kiểu ghi
# sau dấu hai chấm.
class StockQueryOutput(BaseModel):
    symbol: str
    last_close: float
    change_pct: float | None
    volume: float
    bars: int
    last_timestamp: str
    latest_session: str | None = None


# Chỉ báo sử dụng số phiên tối thiểu lớn hơn truy vấn giá thông thường.
class IndicatorInput(BaseModel):
    symbol: str
    lookback_bars: int = Field(default=60, ge=14, le=500)


# Khai báo kiểu dữ liệu IndicatorOutput. Các thuộc tính như symbol, latest_session, rsi có kiểu ghi sau
# dấu hai chấm.
class IndicatorOutput(BaseModel):
    symbol: str
    latest_session: str | None = None
    rsi: float | None
    macd: float | None
    sma_20: float | None
    sma_50: float | None
    # The structured facts from `describe_indicators`: three groups, each a
    # `code` plus the numbers it rests on. It is NOT prose — the frontend
    # writes the sentence in the reader's language, and so does the agent.
    summary: dict[str, dict[str, Any]]


# Cho phép các trường bắt đầu bằng model_ và giới hạn số phiên dự báo.
class ForecastInput(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    symbol: str
    model_name: Literal["linear_regression", "arima", "lstm"] = "linear_regression"
    horizon: int = Field(default=5, ge=1, le=30)


# Khai báo kiểu dữ liệu ForecastOutput. Các thuộc tính như symbol, model_name, metrics có kiểu ghi sau dấu
# hai chấm.
class ForecastOutput(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    symbol: str
    model_name: str
    metrics: dict[str, Any]
    metrics_horizon: int = 1
    latest_predicted: float | None
    forecast_available: bool
    forecast_reason: str | None = None
    target_timestamp: str | None = None
    horizon: int
    disclaimer: str
    reference_close: float | None = None
    predicted_return: float | None = None
    directional_accuracy: float | None = None
    mae: float | None = None
    band_low: float | None = None
    band_high: float | None = None
    reading_note: str | None = None


# Kết quả so sánh chứa danh sách mô hình và ghi chú từ dịch vụ dự báo.
class CompareInput(BaseModel):
    symbol: str


# Khai báo kiểu dữ liệu CompareOutput. Các thuộc tính như symbol, models, comparison_points có kiểu ghi
# sau dấu hai chấm.
class CompareOutput(BaseModel):
    symbol: str
    models: list[dict[str, Any]]
    comparison_points: int
    baseline_mae: float | None = None
    note: str


# Cấu hình chiến lược và vốn ban đầu cho phép thử nghiệm trên dữ liệu quá khứ.
class BacktestInput(BaseModel):
    symbol: str
    strategy: Literal["ma_crossover", "rsi_strategy"] = "ma_crossover"
    initial_capital: float = Field(default=10000, gt=0, allow_inf_nan=False)


# Khai báo kiểu dữ liệu BacktestOutput. Các thuộc tính như initial_capital, final_capital, start_date có
# kiểu ghi sau dấu hai chấm.
class BacktestOutput(BaseModel):
    initial_capital: float
    final_capital: float | None
    start_date: str | None
    end_date: str | None
    transaction_fee: float | None
    slippage: float | None
    benchmark_return: float | None
    symbol: str
    strategy: str
    total_return: float
    win_rate: float
    sharpe_ratio: float
    maximum_drawdown: float
    number_of_trades: int
    # WHY THE *_pct FIELDS EXIST
    # ---------------------------
    # `total_return` is a FRACTION (3.2005 means +320.05%). The model reads
    # the raw tool payload and writes the number into prose, so it used to
    # write "Total Return: 3.20%" for a +320.05% backtest - off by two
    # orders of magnitude. The fraction stays for the code, and the
    # already-converted percentage is added next to it so the model has a
    # number it can quote without doing the arithmetic itself.
    total_return_pct: float
    win_rate_pct: float
    maximum_drawdown_pct: float
    disclaimer: str


# Bản tóm tắt kết hợp dữ liệu giá mới nhất với chỉ báo RSI.
class MarketSummaryInput(BaseModel):
    symbol: str = Field(default="AAPL")
    price_only: bool = False


# Khai báo kiểu dữ liệu MarketSummaryOutput. Các thuộc tính như symbol, latest_session, close có kiểu ghi
# sau dấu hai chấm.
class MarketSummaryOutput(BaseModel):
    symbol: str
    latest_session: str | None = None
    close: float
    change_pct: float | None
    volume: float
    rsi: float | None


# Chuẩn hóa mã đầu vào trước khi chuyển xuống các dịch vụ dữ liệu.
def _normalize_symbol(symbol: str) -> str:
    """Upper-case the ticker.

    ``ALL_SYMBOLS`` (which includes the Vietnamese tickers, the crypto pairs
    and the market indexes) is the reference universe. The tool still accepts
    a symbol outside it, because the lakehouse may hold data for a ticker
    that was never added to the curated list — the membership check is a
    sanity signal, not a gate.
    """
    # Chuẩn hóa chữ hoa và khoảng trắng; mã ngoài danh sách vẫn được chấp nhận.
    value = symbol.upper().strip()
    if value not in ALL_SYMBOLS:
        # Allow unknown tickers if lakehouse already has data.
        return value
    return value


# Lấy chuỗi giá và tóm tắt dữ liệu để Agent có cơ sở mô tả mã.
def _evidence(result):
    keys = ("source_layer", "source", "data_version", "snapshot_id", "received_at", "input_data_end")
    return {key: result[key] for key in keys if result.get(key)}


def query_stock_data(symbol: str, lookback_bars: int = 60) -> dict[str, Any]:
    # Lấy lịch sử theo số phiên yêu cầu và bản ghi giá mới nhất từ dịch vụ.
    market = MarketService()
    symbol = _normalize_symbol(symbol)
    history = market.get_history(symbol).tail(lookback_bars)
    latest = market.get_latest(symbol)
    # Đóng gói các trường cần trả về; số phiên là độ dài lịch sử thực tế.
    payload = StockQueryOutput(
        symbol=symbol,
        last_close=latest["close"],
        change_pct=latest["change_pct"],
        volume=latest["volume"],
        bars=int(len(history)),
        last_timestamp=latest["timestamp"],
        latest_session=latest.get("latest_session"),
    )
    return {**payload.model_dump(), **_evidence(latest)}


# Kết quả là từ điển với các khóa như symbol, as_of, sessions_ago, anchor_session.
def query_historical_price(symbol: str, as_of: date, sessions_ago: int = 0) -> dict[str, Any]:
    """Keep the requested date distinct from the actual exchange session."""
    market = MarketService()
    end = datetime.combine(as_of, time.max, UTC)
    # Read a small window for calendar dates. Session offsets need the full
    # preceding history because holidays and gaps vary by instrument.
    # Python xét sessions_ago rồi chỉ tính nhánh được chọn để gán cho start.
    start = None if sessions_ago else end - timedelta(days=32)
    missing = {"error": f"Chưa có đủ dữ liệu {symbol} để tra giá đến ngày {as_of.isoformat()}."}
    try:
        history = market.get_history(symbol, start=start, end=end)
    except NotFoundError:
        return missing
    # A bar with a UTC timestamp on the requested day may belong to the
    # following session in Sydney or Auckland.
    days = history["timestamp"].map(lambda stamp: session_day_of(stamp, symbol))
    history = history[days.notna() & (days <= as_of)]
    if len(history) <= sessions_ago:
        return missing
    anchor = session_day_of(history.iloc[-1]["timestamp"], symbol)
    # Match the market service's "stale" threshold, relative to the requested day.
    if (as_of - anchor).days > 10:
        return {"error": f"Kho thiếu dữ liệu {symbol} gần ngày {as_of}. "
                         f"Phiên gần nhất tìm được là {anchor}, cách mốc bạn hỏi hơn 10 ngày."}
    selected = history.iloc[:len(history) - sessions_ago].tail(2)
    quote = market.latest_from_frame(symbol, selected)
    return {
        "symbol": symbol, "as_of": as_of.isoformat(), "sessions_ago": sessions_ago,
        **_evidence(quote),
        "anchor_session": anchor.isoformat(), "latest_session": quote["latest_session"],
        "last_close": quote["close"], "volume": quote["volume"],
        "bars": len(selected), "change_pct": quote["change_pct"] if len(selected) > 1 else None,
    }


# Trả kết quả chỉ báo kỹ thuật theo yêu cầu đã kiểm tra.
def calculate_indicators(symbol: str, lookback_bars: int = 60) -> dict[str, Any]:
    symbol = _normalize_symbol(symbol)
    # Tính chỉ báo qua dịch vụ; lấy giá trị mới nhất và phần tóm tắt có cấu trúc.
    # lookback_bars được nhận trong chữ ký nhưng không được truyền vào dịch vụ.
    data = IndicatorService().calculate(symbol)
    latest = data["latest"]
    series = data.get("series") or []
    # Python xét series rồi chỉ tính nhánh được chọn để gán cho session.
    session = session_day_of(series[-1]["timestamp"], symbol) if series else None
    payload = IndicatorOutput(
        symbol=symbol,
        latest_session=session.isoformat() if session else None,
        rsi=latest.get("rsi_14"),
        macd=latest.get("macd"),
        sma_20=latest.get("sma_20"),
        sma_50=latest.get("sma_50"),
        summary=data["summary"],
    )
    return {**payload.model_dump(), **_evidence(data)}


# Gọi luồng dự báo và trả số liệu mô hình cho câu trả lời.
def forecast_stock(symbol: str, model_name: str = "linear_regression", horizon: int = 5) -> dict[str, Any]:
    symbol = _normalize_symbol(symbol)
    # Gọi mô hình dự báo với mã đã chuẩn hóa và số phiên cần dự báo.
    result = ForecastingService().predict(symbol, model_name, horizon)
    # Historical holdout points share this array with future points.
    # A historical estimate must never stand in for a rejected forecast.
    # Chỉ giữ điểm chưa có giá thực tế và có giá dự báo khi dự báo khả dụng.
    # Điểm cuối cùng trong danh sách là giá trị được đưa vào kết quả.
    future = [
        point for point in result.get("predictions", [])
        if point.get("actual") is None and point.get("predicted") is not None
    ] if result.get("forecast_available") else []
    # Python xét future rồi chỉ tính nhánh được chọn để gán cho latest.
    latest = future[-1] if future else {}
    metrics = result.get("metrics") or {}
    predicted = latest.get("predicted")
    reference = latest.get("reference_close")
    if reference is None:
        uncertainty = result.get("uncertainty") or {}
        reference = uncertainty.get("anchor_close")
    predicted_return = None
    if predicted is not None and reference not in (None, 0):
        try:
            predicted_return = float(predicted) / float(reference) - 1.0
        except (TypeError, ValueError, ZeroDivisionError):
            predicted_return = None
    band_low = band_high = None
    levels = ((result.get("uncertainty") or {}).get("levels") or {})
    band = levels.get("p80") or levels.get("p95") or levels.get("p50") or {}
    if band.get("low") is not None:
        band_low = band.get("low")
        band_high = band.get("high")
    da = metrics.get("directional_accuracy")
    reading_note = (
        "Mỗi điểm là giá đóng cửa ước tính. Để vẽ một nến còn cần giá mở cửa, giá cao nhất và thấp nhất trong phiên."
    )
    payload = ForecastOutput(
        symbol=symbol,
        model_name=model_name,
        metrics=metrics,
        latest_predicted=predicted,
        forecast_available=bool(future),
        forecast_reason=result.get("forecast_reason"),
        target_timestamp=latest.get("timestamp"),
        horizon=horizon,
        disclaimer=result.get("disclaimer", ""),
        reference_close=reference,
        predicted_return=predicted_return,
        directional_accuracy=da,
        mae=metrics.get("mae"),
        band_low=band_low,
        band_high=band_high,
        reading_note=reading_note,
    )
    return {**payload.model_dump(), **_evidence(result)}


# Kết quả là từ điển với các khóa như symbol, horizon, windows, skipped.
def compare_five_session_paths(symbol: str) -> dict[str, Any]:
    from app.forecasting.path_replay import path_replay

    report = path_replay(symbol)
    return {
        "symbol": report["symbol"], "horizon": report["horizon"], "windows": len(report["windows"]),
        "skipped": len(report["skipped"]), "data_version": report["data_version"], "scores": report["scores"],
        "model_versions": report["model_versions"], "unavailable_models": sorted(report["unavailable_models"]),
    }


# Đọc số liệu so sánh để Agent mô tả các mô hình trên cùng mã.
def compare_models(symbol: str) -> dict[str, Any]:
    symbol = _normalize_symbol(symbol)
    result = ForecastingService().compare(symbol)
    # Tra 'comparison_points' trong result. Nếu thiếu khóa, points nhận 0.
    points = result.get("comparison_points", 0)
    baseline = (result.get("baseline") or {}).get("mae")
    if result.get("comparison_scope") != "common_target_sessions" or points < 2 or baseline is None:
        return CompareOutput(
            symbol=symbol, models=[], comparison_points=0,
            note="Chưa đủ dự báo trên cùng các phiên kiểm tra để so sánh với giữ nguyên giá. Chưa thể xếp hạng mô hình.",
        ).model_dump()
    fields = ("model_name", "mae", "rmse", "mape", "directional_accuracy")
    # Trong biểu thức tạo models, row lần lượt nhận từng phần tử của result['models'].
    models = [{k: row.get(k) for k in fields} for row in result["models"]]
    return CompareOutput(symbol=symbol, models=models, comparison_points=points,
                         baseline_mae=baseline, note=result["note"]).model_dump()


# Đưa cấu hình đã kiểm tra vào dịch vụ mô phỏng và trả kết quả tóm tắt.
def run_backtest(symbol: str, strategy: str = "ma_crossover", initial_capital: float = 10000) -> dict[str, Any]:
    symbol = _normalize_symbol(symbol)
    # Chuyển cấu hình giao dịch thành từ điển cho dịch vụ backtest.
    result = BacktestService().run(
        {
            "symbol": symbol,
            "strategy": strategy,
            "initial_capital": initial_capital,
        },
        persist=False,
    )

    params = result.get("parameters") or {}
    payload = BacktestOutput(
        initial_capital=result.get("initial_capital", initial_capital),
        final_capital=result.get("final_capital"),
        start_date=result.get("start_date"),
        end_date=result.get("end_date"),
        transaction_fee=params.get("transaction_fee"),
        slippage=params.get("slippage"),
        benchmark_return=(result.get("benchmark") or {}).get("total_return"),
        symbol=symbol,
        strategy=strategy,
        total_return=result["total_return"],
        win_rate=result["win_rate"],
        sharpe_ratio=result["sharpe_ratio"],
        maximum_drawdown=result["maximum_drawdown"],
        number_of_trades=result["number_of_trades"],
        total_return_pct=round(float(result["total_return"]) * 100, 2),
        win_rate_pct=round(float(result["win_rate"]) * 100, 2),
        maximum_drawdown_pct=round(float(result["maximum_drawdown"]) * 100, 2),
        disclaimer="Mô phỏng trên dữ liệu quá khứ không bảo đảm lợi nhuận tương lai. " + GENERAL_DISCLAIMER,
    )
    return {**payload.model_dump(), **_evidence(result)}


# Chuyển kết quả của payload.model_dump về nơi gọi hàm.
def get_market_summary(symbol: str = "AAPL", price_only: bool = False) -> dict[str, Any]:
    symbol = _normalize_symbol(symbol)
    # Kết hợp giá mới nhất và RSI từ hai dịch vụ riêng trước khi đóng gói.
    latest = MarketService().get_latest(symbol)
    # Python xét price_only rồi chỉ tính nhánh được chọn để gán cho indicators.
    indicators = None if price_only else IndicatorService().calculate(symbol)
    payload = MarketSummaryOutput(
        symbol=symbol,
        close=latest["close"],
        latest_session=latest.get("latest_session"),
        change_pct=latest["change_pct"],
        volume=latest["volume"],
        rsi=indicators["latest"].get("rsi_14") if indicators else None,
    )
    return {**payload.model_dump(), **_evidence(latest)}
