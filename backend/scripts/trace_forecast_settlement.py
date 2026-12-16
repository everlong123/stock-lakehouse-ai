"""Trace an EOD batch prediction through Airflow, MySQL, MinIO and the web proxy (read-only)."""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

import pandas as pd
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database.models.prediction import Prediction
from app.database.session import get_session_factory
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import session_bounds
from app.services.forecast_scoring import (
    has_settled_reference, has_valid_issuer, published_before_open, score_forecast, settled_bars,
)


# Điều kiện task quyết định nhánh nào cung cấp giá trị trả về.
def task_at(db, instant):
    """Time correlation only. Predictions do not store an Airflow run id."""
    if instant is None:
        return None
    task = db.execute(text("""
        SELECT t.run_id, t.start_date, t.end_date, t.state, d.state AS dag_state
        FROM airflow.task_instance t JOIN airflow.dag_run d USING (dag_id, run_id)
        WHERE t.dag_id = 'lakehouse_daily' AND t.task_id = 'universe_forecast'
          AND t.start_date < :stamp + INTERVAL 1 SECOND
          AND (t.end_date IS NULL OR t.end_date >= :stamp)
    """), {"stamp": instant}).mappings().one_or_none()
    return dict(task) if task else None


# Kết quả là từ điển với khóa status.
def trace(prediction_id, base):
    with get_session_factory()() as db:
        # Tra Prediction trong db. Nếu thiếu khóa, row nhận prediction_id.
        row = db.get(Prediction, prediction_id)
        if row is None or row.source != "auto_eod_batch":
            raise ValueError(f"Expected a batch prediction, got id {prediction_id}")
        publication = task_at(db, row.created_at)
        scoring = task_at(db, row.scored_at)

    if not (published_before_open(row) and has_valid_issuer(row) and has_settled_reference(row)):
        raise ValueError(f"Invalid publication or reference for {row.id}")
    symbol, day = row.symbol, row.target_session
    opened, cutoff = session_bounds(symbol, day)
    gold = GoldLayer()
    anchor = gold.read_version(symbol, row.data_version, last_partition_only=True).tail(1)
    reference = settled_bars(anchor, symbol).iloc[0]
    frame = gold.read_window(symbol, day - timedelta(days=1), day + timedelta(days=1))
    observations = settled_bars(frame, symbol)
    url = f"{base}/forecast/verified/{quote(symbol, safe='')}?limit=1000"
    with urlopen(url, timeout=60) as response:
        data = json.load(response)["data"]
    if data["symbol"] != symbol or not frame.attrs.get("data_version"):
        raise ValueError("Missing Gold version or unexpected dashboard symbol")
    # Trong biểu thức tạo matches, item lần lượt nhận từng phần tử của data['series']. Phần if giữ lại các
    # phần tử thỏa điều kiện.
    matches = [item for item in data["series"] if item["prediction_id"] == row.id]
    result = {
        "checked_utc": datetime.now(timezone.utc), "prediction_id": row.id, "symbol": symbol,
        "model": row.model_name, "target_session": day, "input_gold_version": row.data_version,
        "reference_close": row.reference_close, "reference_cutoff_utc": reference.cutoff,
        "reference_received_utc": reference.ingestion_time, "created_utc": row.created_at,
        "prediction_task_utc": publication, "predicted_close": row.predicted_close,
        "open_utc": opened, "cutoff_utc": cutoff, "gold_version": frame.attrs["data_version"],
        "mysql_scored_utc": row.scored_at, "mysql_close": row.actual_close,
        "mysql_direction": row.direction_correct, "scoring_task_utc": scoring,
        "dashboard_summary": data["summary"], "dashboard_matches_by_id": len(matches),
    }
    if day not in observations.index:
        if matches or row.actual_close is not None or row.scored_at is not None:
            raise ValueError(f"Score exists without a settled Gold observation for {row.id}")
        with urlopen(f"{base}/forecast/published/{quote(symbol, safe='')}", timeout=60) as response:
            latest = json.load(response)["data"]
        if latest.get("target_session") == day.isoformat():
            # Trong biểu thức tạo published, item lần lượt nhận từng phần tử của latest['forecasts']. Phần
            # if giữ lại các phần tử thỏa điều kiện.
            published = [item for item in latest["forecasts"] if item["model_name"] == row.model_name]
            fields = ("predicted_close", "reference_close", "model_version", "data_version", "source")
            if len(published) != 1 or any(published[0][k] != getattr(row, k) for k in fields):
                raise ValueError(f"Published dashboard forecast differs for {row.id}")
            result["published_row"] = published[0]
        return {**result, "status": "waiting_for_close"}

    bar = observations.loc[day]
    if data["gold_version"] != result["gold_version"] or len(matches) != 1:
        raise ValueError(f"Check Gold version and dashboard row for {row.id}")
    web = matches[0]
    expected = score_forecast(row, float(bar.close))
    expected.pop("scored_at")
    fields = {
        **expected, "symbol": symbol, "source": row.source,
        "model_name": row.model_name, "target_session": day.isoformat(),
        "input_gold_version": row.data_version, "reference_close": row.reference_close,
        "predicted_close": row.predicted_close, "actual_source": bar.source,
    }
    # items() lấy từng cặp khóa và giá trị của fields để gán vào (key, value).
    for key, value in fields.items():
        if web[key] != value:
            raise ValueError(f"Dashboard differs for {row.id} on {key}")
    times = {
        "input_data_end": pd.Timestamp(row.input_data_end, tz="UTC"),
        "recorded_open_at": pd.Timestamp(row.target_open_at, tz="UTC"),
        "created_at": pd.Timestamp(row.created_at, tz="UTC"), "actual_received_at": bar.ingestion_time,
        "actual_cutoff_at": cutoff, "target_open_at": opened,
    }
    if any(pd.Timestamp(web[key]) != stamp for key, stamp in times.items()):
        raise ValueError(f"Dashboard timestamp mismatch for {row.id}")
    result.update(gold_received_utc=bar.ingestion_time, gold_source=bar.source,
                  gold_close=float(bar.close), dashboard_row=web)
    if row.scored_at is None and row.actual_close is None:
        return {**result, "status": "waiting_for_score"}
    if row.scored_at is None or pd.Timestamp(row.scored_at, tz="UTC") < bar.ingestion_time:
        raise ValueError(f"Score predates the current Gold receipt for {row.id}")
    if any(getattr(row, key) != value for key, value in expected.items()):
        raise ValueError(f"MySQL score differs from Gold for {row.id}")
    if not scoring or scoring["state"] != "success" or scoring["dag_state"] != "success":
        return {**result, "status": "scoring_run_unconfirmed"}
    return {**result, "status": "matched"}


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prediction_id", type=int, nargs="+")
    parser.add_argument("--base", default="http://127.0.0.1:5173/api/v1")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    traces = [trace(item, args.base) for item in args.prediction_id]
    report = json.dumps(traces, indent=2, default=str)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)
    sys.exit(0 if all(item["status"] == "matched" for item in traces) else 2)
