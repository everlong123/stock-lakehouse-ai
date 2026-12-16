"""Data ingestion service for all data sources (stocks, fundamental, macro)."""

# Trì hoãn đánh giá chú thích kiểu khi nạp mô-đun.
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

from app.core.logging_config import get_logger
from app.core.constants import GLOBAL_SYMBOLS
from app.data_sources import (
    FundamentalDataProvider,
    MacroDataProvider,
    get_data_provider,
)
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.fundamentals_silver import FundamentalsSilverLayer

# Tên mô-đun giúp xác định nguồn thông báo trong nhật ký.
logger = get_logger(__name__)


# Lớp DataIngestionService gom các thao tác như ingest_us_stocks, ingest_all_stocks, ingest_fundamental
# vào cùng một kiểu đối tượng.
class DataIngestionService:
    """Centralized service for ingesting data from all sources."""

    # Khởi tạo các nguồn dữ liệu và tầng lưu trữ dùng chung.
    def __init__(self):
        self.stock_provider = get_data_provider()
        self.fundamental_provider = FundamentalDataProvider()
        self.macro_provider = MacroDataProvider()
        self.bronze = BronzeLayer()
        self.fundamentals_silver = FundamentalsSilverLayer()

    # =====================
    # US Stock Data (OHLCV)
    # =====================
    
    # Điều phối lấy và lưu chuỗi giá cho nhóm mã cổ phiếu Mỹ.
    def ingest_us_stocks(self, symbols: list[str] | None = None) -> dict[str, int]:
        """Ingest US stock data for given symbols or default symbols."""
        # Chỉ dùng mã mặc định khi không truyền symbols; danh sách rỗng vẫn hợp lệ.
        if symbols is None:
            symbols = GLOBAL_SYMBOLS
        
        # Xử lý từng mã độc lập để lỗi của một mã không dừng các mã còn lại.
        results = {}
        for symbol in symbols:
            try:
                # OHLCV gồm giá mở cửa, cao nhất, thấp nhất, đóng cửa và khối lượng.
                frame = self.stock_provider.get_historical_data(symbol)
                if not frame.empty:
                    # Bronze lưu dữ liệu cùng thông tin nguồn để truy vết.
                    self.bronze.append(frame, lineage={
                        "source": "us_stock",
                        "symbol": symbol,
                        "type": "ohlcv"
                    })
                    # Kết quả là số dòng; 0 biểu thị không có dữ liệu, -1 biểu thị lỗi.
                    results[symbol] = len(frame)
                    logger.info(f"Ingested {len(frame)} rows for {symbol}")
                else:
                    results[symbol] = 0
            except Exception as e:
                logger.error(f"Failed to ingest {symbol}: {e}")
                results[symbol] = -1
        
        return results
    
    # Chuyển kết quả của self.ingest_us_stocks về nơi gọi hàm.
    def ingest_all_stocks(self) -> dict[str, int]:
        """Ingest all supported US stocks."""
        # Tái sử dụng quy trình theo mã với toàn bộ danh sách cấu hình.
        return self.ingest_us_stocks(GLOBAL_SYMBOLS)
    
    # =====================
    # Fundamental Data
    # =====================
    
    # Lấy các chỉ số tài chính doanh nghiệp rồi chuyển vào luồng lưu trữ.
    def ingest_fundamental(self, symbols: list[str]) -> dict[str, Any]:
        """Ingest fundamental data for symbols.

        WHY THIS USES THE SILVER LAYER, NOT BRONZE (đo ngày 21/11/2026)
        -------------------------------------------------------------------
        The original implementation called
        ``fundamental_provider.get_financial_summary(symbol)`` - a method
        that does not exist on the provider - so every symbol ended up as
        ``{"status": "error"}`` and the ``silver_fundamentals`` layer stayed
        permanently empty (0 objects in MinIO, 0 files locally). It also
        wrote the rows into Bronze, which is the wrong layer: Bronze holds
        raw OHLCV bars, and fundamentals are already-normalised metrics.

        The metrics now go through the dedicated
        :class:`FundamentalsSilverLayer`, which is exactly what that layer
        exists for, and the provider call is the real one:
        ``get_comprehensive_metrics``.
        """
        # Lưu trạng thái và số bản ghi theo từng mã gốc.
        results: dict[str, Any] = {}

        # The three statements are fetched through the same provider, and
        # each one is stored in its own dataset folder of the Silver layer.
        # Mỗi cặp gồm tên bộ dữ liệu Silver và hàm lấy báo cáo tương ứng.
        # Ba báo cáo gồm kết quả kinh doanh, bảng cân đối và lưu chuyển tiền tệ.
        statements = (
            ("income", self.fundamental_provider.get_income_statement),
            ("balance", self.fundamental_provider.get_balance_sheet),
            ("cashflow", self.fundamental_provider.get_cash_flow),
        )

        for symbol in symbols:
            try:
                # Chuẩn hóa mã thành chữ hoa trước khi gọi nguồn dữ liệu.
                metrics = self.fundamental_provider.get_comprehensive_metrics(symbol.upper())
                # Không có chỉ số tổng hợp thì bỏ qua các báo cáo của mã này.
                if metrics is None:
                    results[symbol] = {"status": "no_data"}
                    continue

                # Chuyển chỉ số thành từ điển rồi ghi vào Silver kèm thông tin truy vết.
                payload = self.fundamental_provider.metrics_to_dict(metrics)
                metadata = self.fundamentals_silver.append_metrics(
                    payload,
                    lineage={
                        "source": "fundamental_enhanced",
                        "symbol": symbol.upper(),
                        "type": "financial_summary",
                    },
                )
                # Dùng 0 khi siêu dữ liệu không chứa số bản ghi đã ghi.
                written = {"metrics": metadata.get("records_written", 0)}

                # Lấy từng báo cáo độc lập sau khi đã lưu chỉ số tổng hợp.
                for dataset, fetch in statements:
                    try:
                        frame = fetch(symbol.upper())
                    except Exception as exc:  # noqa: BLE001
                        # A missing statement must not lose the metrics that
                        # were already stored.
                        logger.warning(
                            "Fundamental %s fetch failed for %s: %s", dataset, symbol, exc
                        )
                        written[dataset] = 0
                        continue
                    # Báo cáo vắng mặt hoặc bảng rỗng không tạo lần ghi Silver.
                    if frame is None or frame.empty:
                        written[dataset] = 0
                        continue
                    # dataset chọn bộ dữ liệu; lineage lưu nguồn, mã và loại báo cáo.
                    statement_metadata = self.fundamentals_silver.append(
                        frame,
                        lineage={
                            "source": "fundamental_enhanced",
                            "symbol": symbol.upper(),
                            "type": dataset,
                        },
                        dataset=dataset,
                    )
                    # Tra 'records_written' trong statement_metadata. Nếu thiếu khóa, written[dataset]
                    # nhận 0.
                    written[dataset] = statement_metadata.get("records_written", 0)

                # records_written đếm chỉ số; written phân tách từng bộ dữ liệu.
                results[symbol] = {
                    "status": "success",
                    "records_written": metadata.get("records_written", 0),
                    "written": written,
                }
                logger.info("Ingested fundamental data for %s", symbol)

            # Ghi lỗi theo mã và tiếp tục vòng lặp với mã tiếp theo.
            except Exception as exc:  # noqa: BLE001
                logger.error("Failed fundamental for %s: %s", symbol, exc)
                results[symbol] = {"status": "error", "error": str(exc)}

        return results
    
    # =====================
    # Macro Data
    # =====================
    
    # Các hàm vĩ mô chỉ ghi Bronze khi có dòng và trả bảng rỗng khi lỗi.
    # lineage phân biệt nguồn macro và loại chỉ số để truy vết dữ liệu.
    def ingest_exchange_rates(self) -> pd.DataFrame:
        """Ingest USD/VND and other exchange rates."""
        try:
            frame = self.macro_provider.get_exchange_rate()
            if not frame.empty:
                self.bronze.append(frame, lineage={
                    "source": "macro",
                    "type": "exchange_rates"
                })
                logger.info(f"Ingested {len(frame)} exchange rate records")
            return frame
        except Exception as e:
            logger.error(f"Exchange rate ingest failed: {e}")
            return pd.DataFrame()
    
    # Giá vàng được lưu với loại gold_prices.
    def ingest_gold_prices(self) -> pd.DataFrame:
        """Ingest gold prices."""
        try:
            frame = self.macro_provider.get_gold_price()
            if not frame.empty:
                self.bronze.append(frame, lineage={
                    "source": "macro",
                    "type": "gold_prices"
                })
                logger.info(f"Ingested {len(frame)} gold price records")
            return frame
        except Exception as e:
            logger.error(f"Gold price ingest failed: {e}")
            return pd.DataFrame()
    
    # Giá dầu được lưu với loại oil_prices.
    def ingest_oil_prices(self) -> pd.DataFrame:
        """Ingest oil prices (WTI, Brent)."""
        try:
            frame = self.macro_provider.get_oil_price()
            if not frame.empty:
                self.bronze.append(frame, lineage={
                    "source": "macro",
                    "type": "oil_prices"
                })
                logger.info(f"Ingested {len(frame)} oil price records")
            return frame
        except Exception as e:
            logger.error(f"Oil price ingest failed: {e}")
            return pd.DataFrame()
    
    # Lãi suất được lưu với loại interest_rates.
    def ingest_interest_rates(self) -> pd.DataFrame:
        """Ingest interest rates."""
        try:
            frame = self.macro_provider.get_interest_rates()
            if not frame.empty:
                self.bronze.append(frame, lineage={
                    "source": "macro",
                    "type": "interest_rates"
                })
                logger.info(f"Ingested {len(frame)} interest rate records")
            return frame
        except Exception as e:
            logger.error(f"Interest rate ingest failed: {e}")
            return pd.DataFrame()
    
    # CPI là chỉ số giá tiêu dùng, được lưu với loại cpi.
    def ingest_cpi(self) -> pd.DataFrame:
        """Ingest CPI data."""
        try:
            frame = self.macro_provider.get_cpi()
            if not frame.empty:
                self.bronze.append(frame, lineage={
                    "source": "macro",
                    "type": "cpi"
                })
                logger.info(f"Ingested {len(frame)} CPI records")
            return frame
        except Exception as e:
            logger.error(f"CPI ingest failed: {e}")
            return pd.DataFrame()
    
    # Chạy các nguồn vĩ mô được hỗ trợ và gom trạng thái của từng nguồn.
    def ingest_all_macro(self) -> dict[str, Any]:
        """Ingest all macro indicators."""
        # Tổng hợp số dòng trả về từ từng chỉ số thay vì trả toàn bộ bảng.
        results = {
            "exchange_rates": 0,
            "gold": 0,
            "oil": 0,
            "interest_rates": 0,
            "cpi": 0,
        }
        
        # Bảng rỗng có độ dài 0, bao gồm trường hợp hàm con đã bắt lỗi.
        fx = self.ingest_exchange_rates()
        results["exchange_rates"] = len(fx)
        
        gold = self.ingest_gold_prices()
        results["gold"] = len(gold)
        
        oil = self.ingest_oil_prices()
        results["oil"] = len(oil)
        
        rates = self.ingest_interest_rates()
        results["interest_rates"] = len(rates)
        
        cpi = self.ingest_cpi()
        results["cpi"] = len(cpi)
        
        return results
    
    # =====================
    # Full Pipeline
    # =====================
    
    # Biến summary giữ kết quả được chuyển về nơi gọi.
    def ingest_all(self) -> dict[str, Any]:
        """Run full data ingestion for all sources."""
        logger.info("Starting full data ingestion...")
        
        # Lưu kết quả theo nguồn và danh sách lỗi ở cấp từng bước của pipeline.
        summary = {
            "us_stocks": {},
            "fundamental": {},
            "macro": {},
            "errors": [],
        }
        
        # Mỗi bước bắt lỗi riêng để các bước sau vẫn được thực hiện.
        # 1. US Stocks
        try:
            summary["us_stocks"] = self.ingest_all_stocks()
        except Exception as e:
            summary["errors"].append(f"US Stocks: {e}")
        
        # 2. Fundamental
        try:
            # Chỉ lấy tối đa 10 mã đầu cho dữ liệu cơ bản trong lần chạy tổng.
            symbols = list(GLOBAL_SYMBOLS[:10])  # First 10 for demo
            summary["fundamental"] = self.ingest_fundamental(symbols)
        except Exception as e:
            summary["errors"].append(f"Fundamental: {e}")
        
        # 3. Macro
        try:
            summary["macro"] = self.ingest_all_macro()
        except Exception as e:
            summary["errors"].append(f"Macro: {e}")
        
        # Ghi thời điểm kết thúc theo UTC dạng ISO 8601, kể cả khi có lỗi.
        summary["completed_at"] = datetime.now(timezone.utc).isoformat()
        logger.info(f"Full ingestion completed. Errors: {len(summary['errors'])}")
        
        return summary


# Singleton instance
# Biến cấp mô-đun giữ phiên bản dịch vụ để các lần gọi sau dùng lại.
_ingestion_service: DataIngestionService | None = None


# Biến _ingestion_service giữ kết quả được chuyển về nơi gọi.
def get_ingestion_service() -> DataIngestionService:
    """Get or create the ingestion service singleton."""
    # Khởi tạo khi gọi lần đầu; global cho phép gán lại biến cấp mô-đun.
    global _ingestion_service
    if _ingestion_service is None:
        _ingestion_service = DataIngestionService()
    return _ingestion_service
