"""Data ingestion service for all data sources (stocks, fundamental, macro)."""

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

logger = get_logger(__name__)


class DataIngestionService:
    """Centralized service for ingesting data from all sources."""

    def __init__(self):
        self.stock_provider = get_data_provider()
        self.fundamental_provider = FundamentalDataProvider()
        self.macro_provider = MacroDataProvider()
        self.bronze = BronzeLayer()
        self.fundamentals_silver = FundamentalsSilverLayer()

    # =====================
    # US Stock Data (OHLCV)
    # =====================
    
    def ingest_us_stocks(self, symbols: list[str] | None = None) -> dict[str, int]:
        """Ingest US stock data for given symbols or default symbols."""
        if symbols is None:
            symbols = GLOBAL_SYMBOLS
        
        results = {}
        for symbol in symbols:
            try:
                frame = self.stock_provider.get_historical_data(symbol)
                if not frame.empty:
                    self.bronze.append(frame, lineage={
                        "source": "us_stock",
                        "symbol": symbol,
                        "type": "ohlcv"
                    })
                    results[symbol] = len(frame)
                    logger.info(f"Ingested {len(frame)} rows for {symbol}")
                else:
                    results[symbol] = 0
            except Exception as e:
                logger.error(f"Failed to ingest {symbol}: {e}")
                results[symbol] = -1
        
        return results
    
    def ingest_all_stocks(self) -> dict[str, int]:
        """Ingest all supported US stocks."""
        return self.ingest_us_stocks(GLOBAL_SYMBOLS)
    
    # =====================
    # Fundamental Data
    # =====================
    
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
        results: dict[str, Any] = {}

        # The three statements are fetched through the same provider, and
        # each one is stored in its own dataset folder of the Silver layer.
        statements = (
            ("income", self.fundamental_provider.get_income_statement),
            ("balance", self.fundamental_provider.get_balance_sheet),
            ("cashflow", self.fundamental_provider.get_cash_flow),
        )

        for symbol in symbols:
            try:
                metrics = self.fundamental_provider.get_comprehensive_metrics(symbol.upper())
                if metrics is None:
                    results[symbol] = {"status": "no_data"}
                    continue

                payload = self.fundamental_provider.metrics_to_dict(metrics)
                metadata = self.fundamentals_silver.append_metrics(
                    payload,
                    lineage={
                        "source": "fundamental_enhanced",
                        "symbol": symbol.upper(),
                        "type": "financial_summary",
                    },
                )
                written = {"metrics": metadata.get("records_written", 0)}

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
                    if frame is None or frame.empty:
                        written[dataset] = 0
                        continue
                    statement_metadata = self.fundamentals_silver.append(
                        frame,
                        lineage={
                            "source": "fundamental_enhanced",
                            "symbol": symbol.upper(),
                            "type": dataset,
                        },
                        dataset=dataset,
                    )
                    written[dataset] = statement_metadata.get("records_written", 0)

                results[symbol] = {
                    "status": "success",
                    "records_written": metadata.get("records_written", 0),
                    "written": written,
                }
                logger.info("Ingested fundamental data for %s", symbol)

            except Exception as exc:  # noqa: BLE001
                logger.error("Failed fundamental for %s: %s", symbol, exc)
                results[symbol] = {"status": "error", "error": str(exc)}

        return results
    
    # =====================
    # Macro Data
    # =====================
    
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
    
    def ingest_all_macro(self) -> dict[str, Any]:
        """Ingest all macro indicators."""
        results = {
            "exchange_rates": 0,
            "gold": 0,
            "oil": 0,
            "interest_rates": 0,
            "cpi": 0,
        }
        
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
    
    def ingest_all(self) -> dict[str, Any]:
        """Run full data ingestion for all sources."""
        logger.info("Starting full data ingestion...")
        
        summary = {
            "us_stocks": {},
            "fundamental": {},
            "macro": {},
            "errors": [],
        }
        
        # 1. US Stocks
        try:
            summary["us_stocks"] = self.ingest_all_stocks()
        except Exception as e:
            summary["errors"].append(f"US Stocks: {e}")
        
        # 2. Fundamental
        try:
            symbols = list(GLOBAL_SYMBOLS[:10])  # First 10 for demo
            summary["fundamental"] = self.ingest_fundamental(symbols)
        except Exception as e:
            summary["errors"].append(f"Fundamental: {e}")
        
        # 3. Macro
        try:
            summary["macro"] = self.ingest_all_macro()
        except Exception as e:
            summary["errors"].append(f"Macro: {e}")
        
        summary["completed_at"] = datetime.now(timezone.utc).isoformat()
        logger.info(f"Full ingestion completed. Errors: {len(summary['errors'])}")
        
        return summary


# Singleton instance
_ingestion_service: DataIngestionService | None = None


def get_ingestion_service() -> DataIngestionService:
    """Get or create the ingestion service singleton."""
    global _ingestion_service
    if _ingestion_service is None:
        _ingestion_service = DataIngestionService()
    return _ingestion_service
