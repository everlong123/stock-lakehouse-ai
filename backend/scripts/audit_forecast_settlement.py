"""Reconcile every selectable ticker and archived ledger ticker with current Gold."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import csv
import math
from pathlib import Path
import sys

import pandas as pd
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.constants import configured_universe
from app.database.models.prediction import Prediction
from app.database.session import get_session_factory
from app.forecasting.model_registry import list_trained_models
from app.lakehouse.exchange_timezone import session_day_of
from app.lakehouse.gold import GoldLayer
from app.services.publication_quality import validate_publication_input
from app.services.forecast_scoring import (
    _closes_by_session, observation_cutoff, score_forecast, settled_closes,
)


MEASURES = (
    "rows", "pending", "pending_with_settled_gold", "scored", "gold_missing",
    "gold_price_differs", "gold_not_confirmed", "settled_price_differs",
    "direction_changed", "direction_became_defined_or_flat", "before_cutoff",
    "publication_unknown", "publication_late",
)
DETAIL = ("id", "symbol", "source", "model", "target", "scored_at_utc", "stored_price",
          "current_gold", "settled_gold", "stored_direction", "settled_direction", "flags")


# Trả về 2 giá trị theo thứ tự summary, details.
def audit_one(symbol, rows, configured, gold, now):
    since = min((r.target_session for r in rows), default=now.date())
    until = max((r.target_session for r in rows), default=now.date())
    error = ""
    try:
        frame = gold.read_window(symbol, since - timedelta(days=1), until + timedelta(days=1))
        # Python xét 'symbol' in frame rồi chỉ tính nhánh được chọn để gán cho current.
        current = _closes_by_session(frame.loc[frame.symbol.eq(symbol)]) if "symbol" in frame else {}
        confirmed = settled_closes(frame, symbol, now)
        version = frame.attrs.get("data_version", "legacy" if current else "")
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        current, confirmed, version = {}, {}, ""
    latest_day, latest_settled, layer_result = None, None, ""
    try:
        newest = gold.read_newest(symbol)
        if not newest.empty:
            latest_day = session_day_of(newest.timestamp.max(), symbol)
            latest_settled = max(settled_closes(newest, symbol, now), default=None)
        validate_publication_input(symbol, newest, gold.storage)
        layer_result = "pass"
    except Exception as exc:
        layer_result = f"{type(exc).__name__}: {exc}"
    counts = Counter()
    details = []
    for r in rows:
        # Python xét r.source == 'backfill_walk_forward' rồi chỉ tính nhánh được chọn để gán cho group.
        group = "backfill" if r.source == "backfill_walk_forward" else "live"
        # Khi gọi count, giá trị truyền vào được gắn với key theo chữ ký hàm.
        def count(key):
            counts[f"{group}_{key}"] += 1
        count("rows")
        day = r.target_session
        actual, price = current.get(day), confirmed.get(day)
        if r.actual_close is None:
            count("pending")
            if price is not None:
                count("pending_with_settled_gold")
            continue
        count("scored")
        flags = []
        if actual is None:
            flags.append("gold_missing")
        elif not math.isclose(actual, r.actual_close, rel_tol=1e-6, abs_tol=1e-8):
            flags.append("gold_price_differs")
        new_direction = None
        if price is None:
            flags.append("gold_not_confirmed")
        else:
            if not math.isclose(price, r.actual_close, rel_tol=1e-6, abs_tol=1e-8):
                flags.append("settled_price_differs")
            new_direction = score_forecast(r, price)["direction_correct"]
            if new_direction != r.direction_correct:
                flags.append("direction_became_defined_or_flat" if None in
                             (new_direction, r.direction_correct) else "direction_changed")
        cutoff = observation_cutoff(symbol, day)
        if cutoff is not None and r.scored_at and pd.Timestamp(r.scored_at, tz="UTC") < cutoff:
            flags.append("before_cutoff")
        if group == "live":
            if r.target_open_at is None:
                flags.append("publication_unknown")
            elif r.created_at >= r.target_open_at:
                flags.append("publication_late")
        for flag in flags:
            count(flag)
        if flags:
            details.append((r.id, symbol, r.source, r.model_name, day, r.scored_at,
                            r.actual_close, actual, price, r.direction_correct,
                            new_direction, "|".join(flags)))
    summary = {"symbol": symbol, "selectable": int(symbol in configured),
               "gold_version": version, "read_error": error,
               "recent_layer_check": layer_result, "latest_gold_session": latest_day,
               "latest_eligible_session_in_recent_gold": latest_settled,
               "latest_live_target": max((r.target_session for r in rows
                                          if r.source != "backfill_walk_forward"), default=None),
               "registered_models": "|".join(sorted(m["model_name"] for m in list_trained_models(symbol))),
               "live_models": "|".join(sorted({r.model_name for r in rows
                                               if r.source != "backfill_walk_forward"}))}
    for group in ("live", "backfill"):
        for key in MEASURES:
            column = f"{group}_{key}"
            summary[column] = counts[column]
    return summary, details


# Vòng for lấy lần lượt từng phần tử trong enumerate(tasks) và gán vào (index, (summary, details)) để xử
# lý.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    now = pd.Timestamp.now(tz="UTC")
    gold = GoldLayer()
    if gold.storage.backend_name != "minio":
        raise RuntimeError("Select the live MinIO instance before auditing.")
    grouped = defaultdict(list)
    with get_session_factory()() as session:
        for r in session.scalars(select(Prediction).order_by(Prediction.id)):
            grouped[r.symbol].append(r)
    configured = set(configured_universe())
    bronze = {p.object_name.removeprefix("symbol=").rstrip("/") for p in
              gold.storage.client.list_objects(gold.storage._bucket("bronze"),
                                               prefix="symbol=", recursive=False) if p.is_dir}
    symbols = sorted(configured | grouped.keys() | bronze)
    args.output.mkdir(parents=True, exist_ok=True)
    # with quản lý tài nguyên vừa mở và đóng lại khi rời khối, kể cả khi có lỗi.
    with (args.output / "symbols.csv").open("w", encoding="utf-8-sig", newline="") as matrix, (
        args.output / "observations.csv"
    ).open("w", encoding="utf-8-sig", newline="") as obs, ThreadPoolExecutor(max_workers=4) as pool:
        detail_writer = csv.writer(obs)
        detail_writer.writerow(DETAIL)
        tasks = pool.map(lambda s: audit_one(s, grouped[s], configured, gold, now), symbols)
        for index, (summary, details) in enumerate(tasks):
            if index == 0:
                writer = csv.DictWriter(matrix, fieldnames=["snapshot_utc", *summary])
                writer.writeheader()
            writer.writerow({"snapshot_utc": now.isoformat(), **summary})
            detail_writer.writerows(details)
            if (index + 1) % 100 == 0:
                print(index + 1, "of", len(symbols), flush=True)
    print(f"{len(configured)} selectable, {len(symbols)} total", flush=True)


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
