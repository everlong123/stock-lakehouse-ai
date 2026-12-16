"""Fundamental data tools for AI agent."""

# Cung cấp schema và hàm lấy báo cáo tài chính, chỉ số thị trường và sổ lệnh cho Agent.
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.data_sources.enhanced_fundamental_provider import EnhancedFundamentalProvider


# Các mô hình đầu vào xác định mã và giới hạn tham số cho từng công cụ.
# Field kiểm tra số năm từ 1 đến 10 và độ sâu sổ lệnh từ 1 đến 50.
class FundamentalMetricsInput(BaseModel):
    symbol: str = Field(description="Ticker symbol, e.g. VCB, AAPL")


# Khai báo kiểu dữ liệu IncomeStatementInput. Các thuộc tính như symbol, years có kiểu ghi sau dấu hai
# chấm.
class IncomeStatementInput(BaseModel):
    symbol: str = Field(description="Ticker symbol")
    years: int = Field(default=4, ge=1, le=10, description="Số năm dữ liệu")


# Khai báo kiểu dữ liệu BalanceSheetInput. Các thuộc tính như symbol, years có kiểu ghi sau dấu hai chấm.
class BalanceSheetInput(BaseModel):
    symbol: str = Field(description="Ticker symbol")
    years: int = Field(default=4, ge=1, le=10, description="Số năm dữ liệu")


# Khai báo kiểu dữ liệu CashFlowInput. Các thuộc tính như symbol, years có kiểu ghi sau dấu hai chấm.
class CashFlowInput(BaseModel):
    symbol: str = Field(description="Ticker symbol")
    years: int = Field(default=4, ge=1, le=10, description="Số năm dữ liệu")


# Giá trị mặc định của mô hình đầu vào chỉ số khác mặc định của hàm bên dưới.
class MarketIndexInput(BaseModel):
    symbol: Literal["^GSPC", "^DJI", "^IXIC"] = "^GSPC"


# Khai báo kiểu dữ liệu OrderBookInput. Các thuộc tính như symbol, depth có kiểu ghi sau dấu hai chấm.
class OrderBookInput(BaseModel):
    symbol: str = Field(description="Ticker symbol")
    depth: int = Field(default=10, ge=1, le=50, description="Số mức giá")


# Đưa các chỉ số tài chính của mã về kết quả công cụ có cấu trúc.
def get_fundamental_metrics(symbol: str) -> dict[str, Any]:
    """Lấy metrics tài chính tổng hợp cho một mã."""
    provider = EnhancedFundamentalProvider()
    # Chuẩn hóa mã thành chữ hoa, lấy chỉ số tổng hợp rồi chuyển sang từ điển.
    metrics = provider.get_comprehensive_metrics(symbol.upper())
    return provider.metrics_to_dict(metrics)


def get_income_statement(symbol: str, years: int = 4) -> dict[str, Any]:
    """Lấy báo cáo thu nhập."""
    provider = EnhancedFundamentalProvider()
    # Lấy bảng báo cáo thu nhập theo mã và số năm yêu cầu.
    df = provider.get_income_statement(symbol.upper(), years=years)

    # Bảng rỗng vẫn trả cùng cấu trúc với danh sách rỗng và số dòng bằng 0.
    if df.empty:
        return {"symbol": symbol.upper(), "data": [], "count": 0}

    return {
        "symbol": symbol.upper(),
        # Mỗi dòng DataFrame trở thành một từ điển trong danh sách kết quả.
        "data": df.to_dict("records"),
        "count": len(df),
    }


def get_balance_sheet(symbol: str, years: int = 4) -> dict[str, Any]:
    """Lấy bảng cân đối kế toán."""
    provider = EnhancedFundamentalProvider()
    # Lấy bảng cân đối kế toán theo mã và số năm yêu cầu.
    df = provider.get_balance_sheet(symbol.upper(), years=years)

    # Bảng rỗng vẫn trả cùng cấu trúc với danh sách rỗng và số dòng bằng 0.
    if df.empty:
        return {"symbol": symbol.upper(), "data": [], "count": 0}

    return {
        "symbol": symbol.upper(),
        # Mỗi dòng DataFrame trở thành một từ điển trong danh sách kết quả.
        "data": df.to_dict("records"),
        "count": len(df),
    }


def get_cash_flow(symbol: str, years: int = 4) -> dict[str, Any]:
    """Lấy báo cáo lưu chuyển tiền tệ."""
    provider = EnhancedFundamentalProvider()
    # Lấy bảng lưu chuyển tiền tệ theo mã và số năm yêu cầu.
    df = provider.get_cash_flow(symbol.upper(), years=years)

    # Bảng rỗng vẫn trả cùng cấu trúc với danh sách rỗng và số dòng bằng 0.
    if df.empty:
        return {"symbol": symbol.upper(), "data": [], "count": 0}

    return {
        "symbol": symbol.upper(),
        # Mỗi dòng DataFrame trở thành một từ điển trong danh sách kết quả.
        "data": df.to_dict("records"),
        "count": len(df),
    }


def get_market_index(symbol: str = "^GSPC") -> dict[str, Any]:
    """Lấy dữ liệu chỉ số thị trường."""
    # Nạp nguồn dữ liệu chỉ số tại thời điểm gọi công cụ, sau đó lấy bản tóm tắt.
    from app.data_sources.market_index_provider import MarketIndexProvider

    provider = MarketIndexProvider()
    summary = provider.get_index_summary(symbol.upper())

    return {
        "index": symbol.upper(),
        "data": summary,
    }


# Chuyển thông tin giá và lượng chờ mua bán thành phản hồi cho Agent.
def get_orderbook(symbol: str, depth: int = 10) -> dict[str, Any]:
    """Lấy sổ lệnh hiện tại."""
    # Nạp nguồn sổ lệnh tại thời điểm gọi và yêu cầu số mức giá theo depth.
    from app.data_sources.orderbook_provider import OrderBookProvider

    provider = OrderBookProvider()
    orderbook = provider.get_order_book(symbol.upper(), depth=depth)

    # Phân biệt sổ lệnh không khả dụng với sổ lệnh có dữ liệu để trả lỗi rõ ràng.
    if orderbook is None:
        return {
            "symbol": symbol.upper(),
            "error": "Order book không khả dụng cho mã này.",
        }

    # Chuyển thời gian sang chuỗi ISO và từng mức mua, bán sang từ điển.
    # Giá tốt nhất, chênh lệch và giá giữa được lấy trực tiếp từ nguồn dữ liệu.
    return {
        "symbol": orderbook.symbol,
        "timestamp": orderbook.timestamp.isoformat(),
        "best_bid": orderbook.best_bid,
        "best_ask": orderbook.best_ask,
        "spread": orderbook.spread,
        "mid_price": orderbook.mid_price,
        "bid_levels": [
            {"price": b.price, "volume": b.volume, "orders": b.orders}
            for b in orderbook.bids
        ],
        "ask_levels": [
            {"price": a.price, "volume": a.volume, "orders": a.orders}
            for a in orderbook.asks
        ],
    }
