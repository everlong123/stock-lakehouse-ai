"""Audit recent Gold sessions and the publication ledger for one target date."""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.constants import configured_universe
from app.core.exceptions import DataValidationError, NotFoundError
from app.database.models.prediction import Prediction
from app.database.session import get_session_factory
from app.forecasting.light_forecast import staleness_days
from app.forecasting.model_registry import load_registry_record
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import session_bounds
from app.services.forecast_scoring import has_settled_reference, has_valid_issuer, published_before_open, settled_bars
from app.services.publication_quality import session_bars


FAMILIES = ("linear_regression", "arima", "lstm")


# Biến result giữ kết quả được chuyển về nơi gọi.
def audit_symbol(symbol, target, rows, gold, now, batch_end):
    frame = gold.read_newest(symbol)
    result = {"symbol": symbol, "target": target, "gold_version": frame.attrs.get("data_version"),
              "recent_rows": len(frame), "checked_utc": now.isoformat()}
    try:
        bars = session_bars(frame, symbol, "gold")
        result.update(first_checked=bars.index.min(), latest=bars.index.max(),
                      missing_values=int(frame[["open", "high", "low", "close", "volume"]].isna().sum().sum()),
                      latest_confirmed=not settled_bars(frame.tail(1), symbol, now).empty)
        ratio = pd.to_numeric(frame.adj_close, errors="coerce") / frame.close
        result["adjustment_factor_changes"] = int((ratio.pct_change(fill_method=None).abs() > 0.001).sum())
        result["adjustment_observations"] = int(ratio.gt(0).sum())
        result["sessions_behind"] = staleness_days(frame, target)
        # Python xét result['latest_confirmed'] rồi chỉ tính nhánh được chọn để gán cho
        # result['data_status'].
        result["data_status"] = "checked" if result["latest_confirmed"] else "unconfirmed_latest_close"
        result["longest_calendar_gap_days"] = max(bars.index.to_series().diff().dt.days.dropna(), default=0)
        result["calendar_known"] = session_bounds(symbol, target) is not None
    except (DataValidationError, ValueError, KeyError, AttributeError, IndexError) as exc:
        result["data_status"] = str(exc)
    for family in FAMILIES:
        row = rows.get(family)
        if row is not None:
            if not has_valid_issuer(row):
                reason = "issuer_mismatch"
            elif not published_before_open(row):
                reason = "publication_timing"
            elif not has_settled_reference(row):
                reason = "unconfirmed_published_reference"
            else:
                reason = "published"
        else:
            try:
                record = load_registry_record(symbol, family)
            except NotFoundError:
                reason = "missing_registry"
            else:
                if record.get("status") == "blocked":
                    reason = record.get("blocked_reason") or "blocked_model"
                elif batch_end and pd.Timestamp(record["created_at"]) > batch_end:
                    reason = "current_model_registered_after_batch"
                elif result.get("sessions_behind"):
                    reason = "stale_gold"
                elif result.get("data_status") != "checked":
                    reason = result["data_status"]
                else:
                    lag = staleness_days(gold.read(symbol), target)
                    result["sessions_behind"] = lag
                    # Python xét lag rồi chỉ tính nhánh được chọn để gán cho reason.
                    reason = "stale_gold" if lag else "no_ledger_row_for_target"
        result[family] = reason
    return result


# Trong thân hàm có lời gọi print trong khối xử lý.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=date.fromisoformat)
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch-end", type=pd.Timestamp, help="Actual end of the publishing task, including UTC offset")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    gold = GoldLayer()
    if gold.storage.backend_name != "minio":
        raise RuntimeError("Select the live MinIO backend for this audit.")
    symbols = sorted(set(configured_universe()))
    grouped = defaultdict(dict)
    with get_session_factory()() as db:
        for row in db.scalars(select(Prediction).where(Prediction.target_session == args.target,
                Prediction.source.in_(("manual_api", "auto_eod_batch")))):
            grouped[row.symbol][row.model_name] = row
    # Chuyển kết quả của audit_symbol về nơi gọi hàm.
    def inspect(symbol):
        return audit_symbol(symbol, args.target, grouped[symbol], gold, pd.Timestamp(now), args.batch_end)
    # Tạo nhóm luồng để xử lý song song. Khi rời khối with, Python chờ các tác vụ của nhóm hoàn tất.
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(inspect, symbols))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for row in results for k in row)))
        writer.writeheader()
        writer.writerows(results)
    temporary.replace(args.output)
    print(json.dumps({field: Counter(row[field] for row in results) for field in ("data_status", *FAMILIES)}))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
