"""Run the Bronze → Silver → Gold pipeline for one or more symbols."""

# Nhận mã từ dòng lệnh và điều phối các bước Bronze, Silver và Gold.
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.constants import SUPPORTED_SYMBOLS
from app.core.logging_config import get_logger
from app.pipelines import run_symbol_pipeline

logger = get_logger(__name__)


# Vòng for lấy lần lượt từng phần tử trong symbols và gán vào symbol để xử lý.
def main() -> None:
    parser = argparse.ArgumentParser(description="Run the stock lakehouse pipeline.")
    parser.add_argument("--symbol", default="ALL", help="Ticker or ALL")
    parser.add_argument("--interval", default="1d")
    parser.add_argument("--source", default=None, help="Real-data provider: yfinance, yfinance_direct, finnhub, alpha_vantage, web_scraper, multi_source")
    args = parser.parse_args()
    # Python xét args.symbol.upper() == 'ALL' rồi chỉ tính nhánh được chọn để gán cho symbols.
    symbols = SUPPORTED_SYMBOLS if args.symbol.upper() == "ALL" else [args.symbol.upper()]
    for symbol in symbols:
        result = run_symbol_pipeline(symbol=symbol, interval=args.interval, source_name=args.source)
        logger.info("Finished %s status=%s records=%s", symbol, result["status"], result["records_processed"])


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
