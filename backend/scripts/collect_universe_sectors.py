"""Archive dated company classifications independently of the daily price batch."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.constants import configured_universe, yahoo_ticker
from app.core.exceptions import DataSourceError
from app.data_sources.yfinance_python_provider import YFinancePythonProvider
from app.lakehouse.storage_factory import get_storage_backend
from app.lakehouse.versioning import new_run_id


# Kết quả là từ điển với các khóa như symbol, provider_symbol, source, sector.
def fetch(symbol):
    provider = YFinancePythonProvider()
    ticker = yahoo_ticker(symbol)
    try:
        profile = provider.get_company_info(symbol)
    except DataSourceError:
        profile = {}
        status = "provider_error"
    else:
        # Python xét profile.get('sector') rồi chỉ tính nhánh được chọn để gán cho status.
        status = "classified" if profile.get("sector") else "unclassified"
    if profile.get("symbol", ticker).upper() != ticker.upper():
        status = "different_listing"
    return {"symbol": symbol, "provider_symbol": ticker, "source": provider.source_name,
            "sector": profile.get("sector") if status == "classified" else None,
            "industry": profile.get("industry") if status == "classified" else None,
            "observed_at": pd.Timestamp.now(tz="UTC"), "status": status}


# Trong thân hàm có lời gọi print trong khối xử lý.
def collect():
    storage = get_storage_backend()
    with ThreadPoolExecutor(max_workers=3) as pool:
        records = pd.DataFrame(pool.map(fetch, configured_universe()))
    if not records.status.eq("classified").any():
        raise RuntimeError("No sector classifications received")
    key = f"_sectors/{new_run_id()}.parquet"
    storage.write_parquet("silver_fundamentals", key, records)
    print(key, records.status.value_counts().to_dict(), flush=True)


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    collect()
