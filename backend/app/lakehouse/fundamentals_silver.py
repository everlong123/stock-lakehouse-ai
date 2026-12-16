"""Silver layer for fundamental financial data."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

from app.core.logging_config import get_logger
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse.storage_base import StorageBackend
from app.lakehouse.storage_factory import get_storage_backend

logger = get_logger(__name__)


# Lớp FundamentalsSilverLayer gom các thao tác như append_metrics, append, read_latest vào cùng một kiểu
# đối tượng.
class FundamentalsSilverLayer:
    """Cleaned fundamental financial data zone.

    WHAT LIVES HERE
    ----------------
    Four kinds of data, each in its own sub-folder so a reader can pull
    exactly one of them:

    - ``metrics/``    one row per symbol with the valuation, profitability,
      growth, health and per-share ratios.
    - ``income/``     the income statement, one row per fiscal period.
    - ``balance/``    the balance sheet, one row per fiscal period.
    - ``cashflow/``   the cash flow statement, one row per fiscal period.

    WHY THE SUB-FOLDERS
    -------------------
    The statements have completely different columns from the metrics. A
    single flat folder would either mix the schemas into one wide frame
    full of nulls, or lose columns on write. Separate prefixes keep each
    dataset's schema intact, and `read_prefix` stays scoped.
    """

    layer_name = "silver_fundamentals"

    #: The sub-folder each dataset kind is stored under.
    METRICS_DIR = "metrics"
    INCOME_DIR = "income"
    BALANCE_DIR = "balance"
    CASHFLOW_DIR = "cashflow"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.storage.
    def __init__(self, storage: StorageBackend | None = None) -> None:
        self.storage = storage or get_storage_backend()

    # Chuyển các chỉ số doanh nghiệp nhận được thành bản ghi Silver.
    def append_metrics(self, metrics: dict[str, Any], lineage: dict | None = None) -> dict:
        """Append fundamental metrics for a symbol."""
        # Convert to single-row DataFrame
        record = {
            "symbol": metrics.get("symbol", "").upper(),
            "timestamp": pd.Timestamp.now(tz="UTC"),
            # Valuation
            "market_cap": metrics.get("market_cap"),
            "pe_ratio": metrics.get("pe_ratio"),
            "pb_ratio": metrics.get("pb_ratio"),
            "ps_ratio": metrics.get("ps_ratio"),
            "peg_ratio": metrics.get("peg_ratio"),
            "ev_ebitda": metrics.get("ev_ebitda"),
            "dividend_yield": metrics.get("dividend_yield"),
            # Profitability
            "roe": metrics.get("roe"),
            "roa": metrics.get("roa"),
            "roic": metrics.get("roic"),
            "gross_margin": metrics.get("gross_margin"),
            "operating_margin": metrics.get("operating_margin"),
            "net_margin": metrics.get("net_margin"),
            # Growth
            "revenue_growth_yoy": metrics.get("revenue_growth_yoy"),
            "profit_growth_yoy": metrics.get("profit_growth_yoy"),
            "eps_growth_yoy": metrics.get("eps_growth_yoy"),
            # Financial Health
            "debt_equity": metrics.get("debt_equity"),
            "current_ratio": metrics.get("current_ratio"),
            "quick_ratio": metrics.get("quick_ratio"),
            # Per Share
            "eps": metrics.get("eps"),
            "bvps": metrics.get("bvps"),
            "dps": metrics.get("dps"),
        }

        df = pd.DataFrame([record])
        return self.append(df, lineage, dataset=self.METRICS_DIR)

    # Biến metadata giữ kết quả được chuyển về nơi gọi.
    def append(
        self,
        frame: pd.DataFrame,
        lineage: dict | None = None,
        *,
        dataset: str = METRICS_DIR,
    ) -> dict:
        """Append fundamental data records into one dataset folder."""
        if frame.empty:
            return {"records_written": 0}

        clean = frame.copy()

        # Ensure symbol is uppercase
        if "symbol" in clean.columns:
            clean["symbol"] = clean["symbol"].str.upper()

        # Ensure timestamp
        if "timestamp" not in clean.columns:
            clean["timestamp"] = pd.Timestamp.now(tz="UTC")
        clean["timestamp"] = pd.to_datetime(clean["timestamp"], utc=True)

        # Parse period from income statement data
        if "period" in clean.columns:
            clean["period"] = pd.to_datetime(clean["period"], utc=True)
            clean["year"] = clean["period"].dt.year
            clean["quarter"] = clean["period"].dt.quarter

        # A float column that mixes numbers and missing values is stored as
        # float64, and pandas writes the missing cells back as NaN. NaN is
        # not valid JSON and it also poisons any downstream aggregation, so
        # the frame is converted to object dtype with real ``None`` values.
        clean = clean.astype(object).where(clean.notnull(), None)

        # Write by symbol partition.
        #
        # WHY THE FILE NAME MATTERS
        # ------------------------
        # `read_prefix` only collects keys that end in `.parquet`
        # (see MinioStorageBackend.read_prefix). The previous code wrote the
        # object under the bare key ``symbol=AAPL``, so the layer could be
        # written but never read back - the ingest appeared to succeed and
        # the data was invisible to every reader.
        partition_key = f"{dataset}/symbol={clean['symbol'].iloc[0]}/part-001.parquet"
        path = self.storage.write_parquet(self.layer_name, partition_key, clean)

        metadata = {
            "layer": self.layer_name,
            "dataset": dataset,
            "records_written": int(len(clean)),
            "symbols": clean["symbol"].unique().tolist(),
            "path": path,
            "lineage": lineage or {},
            "ingestion_time": datetime.now(timezone.utc).isoformat(),
        }

        logger.info(
            "Fundamentals Silver append: %d records for %s (%s)",
            len(clean),
            clean["symbol"].iloc[0],
            dataset,
        )
        return metadata

    # Lấy bản ghi tài chính gần nhất đã lưu cho mã.
    def read_latest(self, symbol: str, dataset: str = METRICS_DIR) -> pd.DataFrame:
        """Read latest fundamental data for a symbol."""
        symbol = symbol.upper()
        frame = self.storage.read_prefix(
            self.layer_name, f"{dataset}/{symbol_prefix(symbol)}"
        )

        if frame.empty:
            return frame

        # Get most recent
        return frame.sort_values("timestamp", ascending=False).head(1)

    # Tra cứu các bản ghi tài chính của mã theo lịch sử.
    def read_history(self, symbol: str, years: int = 4, dataset: str = METRICS_DIR) -> pd.DataFrame:
        """Read fundamental history for a symbol."""
        symbol = symbol.upper()
        frame = self.storage.read_prefix(
            self.layer_name, f"{dataset}/{symbol_prefix(symbol)}"
        )

        if frame.empty:
            return frame

        # Filter by years
        cutoff = pd.Timestamp.now(tz="UTC") - pd.DateOffset(years=years)
        frame = frame[frame["timestamp"] >= cutoff]

        return frame.sort_values("timestamp", ascending=False)
