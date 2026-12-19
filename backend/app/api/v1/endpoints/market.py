"""API endpoints for market indices, order book, and enhanced data.

NOTE ON ``def`` vs ``async def``
--------------------------------
These handlers are plain ``def`` on purpose. Every one of them performs
BLOCKING I/O - an HTTP call to the provider, a pyarrow read from MinIO, a
pandas transform. FastAPI runs a plain ``def`` handler in a worker thread,
so the event loop stays free; an ``async def`` handler would run the same
blocking call ON the event loop and freeze every other request in the
process until it finished (measured: a 30s index download froze ``/health``
for the full 30s).
"""

# Gom truy vấn chỉ số, độ rộng thị trường, sổ lệnh, giao dịch và báo cáo doanh nghiệp theo nhóm đường dẫn.
import json
from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.core.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/market", tags=["market"])


def _market_rows(frame, limit: int | None = None) -> list[dict[str, Any]]:
    """Convert provider frames, including undefined first-day returns, to JSON."""
    if frame.empty:
        return []
    if "timestamp" in frame:
        frame = frame.sort_values("timestamp").drop_duplicates("timestamp", keep="last")
    if limit is not None:
        frame = frame.tail(limit)
    return json.loads(frame.to_json(orient="records", date_format="iso", double_precision=15))


# Liệt kê dữ liệu các chỉ số thị trường.
@router.get("/indices")
def get_all_indices():
    """Get all US market indices (S&P 500, Dow Jones, NASDAQ)."""
    from app.data_sources.market_index_provider import MarketIndexProvider

    provider = MarketIndexProvider()
    return {key: _market_rows(frame) for key, frame in provider.get_all_indices().items()}


# Đọc hiệu suất theo ngành.
@router.get("/indices/sectors")
def get_sector_performance():
    """Get sector performance data."""
    from app.data_sources.market_index_provider import MarketIndexProvider

    provider = MarketIndexProvider()
    df = provider.get_sector_performance()
    return _market_rows(df)


# Đọc dữ liệu của chỉ số theo mã.
@router.get("/indices/{symbol}")
def get_index(
    symbol: str,
    lookback_days: int = Query(30, ge=1, le=365, description="Most recent trading sessions"),
):
    """Get historical data for a specific index."""
    from app.data_sources.market_index_provider import MarketIndexProvider

    provider = MarketIndexProvider()
    return _market_rows(provider.get_index_data(symbol.upper()), lookback_days)


# Đọc thông tin tổng hợp của chỉ số.
@router.get("/indices/{symbol}/summary")
def get_index_summary(symbol: str):
    """Get current summary for an index."""
    from app.data_sources.market_index_provider import MarketIndexProvider

    provider = MarketIndexProvider()
    return provider.get_index_summary(symbol.upper())


# Đọc độ rộng thị trường của chỉ số.
# Đọc số liệu độ rộng để mô tả mức lan tỏa của biến động trong thị trường.
@router.get("/indices/{symbol}/breadth")
def get_market_breadth(symbol: str = "^GSPC"):
    """Get market breadth data for US markets."""
    from app.data_sources.market_index_provider import MarketIndexProvider

    provider = MarketIndexProvider()
    return provider.get_marketBreadth()


# ─── Order Book Endpoints ────────────────────────────────────────────────────────


# Đọc dữ liệu sổ lệnh theo mã.
# Đọc các mức giá và khối lượng chờ mua, chờ bán theo mã.
@router.get("/orderbook/{symbol}")
def get_orderbook(
    symbol: str,
    depth: int = Query(10, ge=1, le=50),
):
    """Get current order book for a symbol."""
    from app.data_sources.orderbook_provider import OrderBookProvider

    provider = OrderBookProvider()
    orderbook = provider.get_order_book(symbol.upper(), depth=depth)

    if orderbook is None:
        return {"error": "Order book unavailable for this symbol"}

    return {
        "symbol": orderbook.symbol,
        "timestamp": orderbook.timestamp.isoformat(),
        "best_bid": orderbook.best_bid,
        "best_ask": orderbook.best_ask,
        "spread": orderbook.spread,
        "mid_price": orderbook.mid_price,
        "bids": [
            {"price": b.price, "volume": b.volume, "orders": b.orders}
            for b in orderbook.bids
        ],
        "asks": [
            {"price": a.price, "volume": a.volume, "orders": a.orders}
            for a in orderbook.asks
        ],
    }


# Đọc các giao dịch gần đây theo mã.
@router.get("/trades/{symbol}")
def get_recent_trades(
    symbol: str,
    limit: int = Query(100, ge=1, le=1000),
):
    """Get recent trades for a symbol."""
    from app.data_sources.orderbook_provider import OrderBookProvider

    provider = OrderBookProvider()
    df = provider.get_recent_trades(symbol.upper(), limit=limit)
    return df.to_dict("records") if not df.empty else []


# Tổng hợp dữ liệu giao dịch theo mã.
@router.get("/trades/{symbol}/summary")
def get_trade_summary(symbol: str):
    """Get trade summary statistics."""
    from app.data_sources.orderbook_provider import OrderBookProvider

    provider = OrderBookProvider()
    return provider.get_trade_summary(symbol.upper())


# ─── Enhanced Fundamental Endpoints ─────────────────────────────────────────────


# Đọc các chỉ số cơ bản theo mã.
@router.get("/fundamental/{symbol}")
def get_fundamental_metrics(symbol: str):
    """Get comprehensive fundamental metrics for a symbol."""
    from app.data_sources.enhanced_fundamental_provider import EnhancedFundamentalProvider

    provider = EnhancedFundamentalProvider()
    metrics = provider.get_comprehensive_metrics(symbol.upper())
    return provider.metrics_to_dict(metrics)


# Đọc báo cáo kết quả kinh doanh.
@router.get("/fundamental/{symbol}/income-statement")
def get_income_statement(
    symbol: str,
    years: int = Query(4, ge=1, le=10),
):
    """Get income statement data."""
    from app.data_sources.enhanced_fundamental_provider import EnhancedFundamentalProvider

    provider = EnhancedFundamentalProvider()
    df = provider.get_income_statement(symbol.upper(), years=years)
    return df.to_dict("records") if not df.empty else []


# Đọc bảng cân đối kế toán.
@router.get("/fundamental/{symbol}/balance-sheet")
def get_balance_sheet(
    symbol: str,
    years: int = Query(4, ge=1, le=10),
):
    """Get balance sheet data."""
    from app.data_sources.enhanced_fundamental_provider import EnhancedFundamentalProvider

    provider = EnhancedFundamentalProvider()
    df = provider.get_balance_sheet(symbol.upper(), years=years)
    return df.to_dict("records") if not df.empty else []


# Đọc báo cáo lưu chuyển tiền tệ.
@router.get("/fundamental/{symbol}/cash-flow")
def get_cash_flow(
    symbol: str,
    years: int = Query(4, ge=1, le=10),
):
    """Get cash flow data."""
    from app.data_sources.enhanced_fundamental_provider import EnhancedFundamentalProvider

    provider = EnhancedFundamentalProvider()
    df = provider.get_cash_flow(symbol.upper(), years=years)
    return df.to_dict("records") if not df.empty else []


# Đọc dữ liệu cơ bản đã lưu.
# Đọc dữ liệu tài chính đã được lưu để phía gọi tra cứu lại.
@router.get("/fundamental/{symbol}/stored")
def get_stored_fundamentals(symbol: str):
    """Read the fundamentals that were INGESTED into the Silver layer.

    WHY THIS ENDPOINT EXISTS
    ------------------------
    The endpoints above call the provider on every request. That is the
    live view - always fresh, but it costs a round-trip to Yahoo and it
    disappears when the provider changes.

    This endpoint reads what the lakehouse actually holds, which is the
    view that can be cited: a stored row has a `source` and an
    `ingestion_time`, so it can be traced back to the provider that
    produced it.

    An empty layer is reported as an empty result with a reason, not as
    a fabricated zero.
    """
    from app.lakehouse.fundamentals_silver import FundamentalsSilverLayer

    layer = FundamentalsSilverLayer()
    symbol = symbol.upper()

    datasets = {
        "metrics": layer.read_history(symbol, years=10, dataset=FundamentalsSilverLayer.METRICS_DIR),
        "income": layer.read_history(symbol, years=10, dataset=FundamentalsSilverLayer.INCOME_DIR),
        "balance": layer.read_history(symbol, years=10, dataset=FundamentalsSilverLayer.BALANCE_DIR),
        "cashflow": layer.read_history(symbol, years=10, dataset=FundamentalsSilverLayer.CASHFLOW_DIR),
    }

    # Trong biểu thức tạo available, (name, frame) lần lượt nhận từng phần tử của datasets.items(). Phần
    # if giữ lại các phần tử thỏa điều kiện.
    available = {name: len(frame) for name, frame in datasets.items() if not frame.empty}
    if not available:
        return {
            "symbol": symbol,
            "available": False,
            "source_layer": "silver_fundamentals",
            "reason": (
                "Chưa có dữ liệu cơ bản được lưu cho mã này. "
                "Lệnh nạp: POST /api/v1/data/fundamental/ingest "
                f'với body ["{symbol}"].'
            ),
        }

    return {
        "symbol": symbol,
        "available": True,
        "source_layer": "silver_fundamentals",
        "datasets": available,
        "data": {
            name: _jsonable(frame.to_dict("records"))
            for name, frame in datasets.items()
            if not frame.empty
        },
    }


# Đưa giá trị nguồn về dạng có thể gửi trong phản hồi JSON.
def _jsonable(records: list[dict]) -> list[dict]:
    """Turn pandas/numpy values into plain JSON types.

    A stored row carries ``pandas.Timestamp`` and ``numpy`` scalars, and
    FastAPI's default encoder rejects both: "Object of type Timestamp is
    not JSON serializable". The values are converted here so the endpoint
    answers with real ISO timestamps and real numbers.
    """
    import math

    from pandas import Timestamp

    # Đổi value sang chuỗi rồi trả về.
    def convert(value: Any) -> Any:
        if isinstance(value, Timestamp):
            return value.isoformat()
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if value is None or isinstance(value, (str, bool, int)):
            return value
        if isinstance(value, float):
            return None if (math.isnan(value) or math.isinf(value)) else value
        # numpy scalars expose .item()
        item = getattr(value, "item", None)
        if callable(item):
            try:
                return convert(item())
            except Exception:  # noqa: BLE001
                pass
        return str(value)

    return [{key: convert(value) for key, value in record.items()} for record in records]

