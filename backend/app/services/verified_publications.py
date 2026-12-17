"""Reconcile forward publications for one ticker against one committed Gold snapshot."""

from datetime import timedelta
from math import isclose
from statistics import mean, median

from sqlalchemy import select

from app.core.data_integrity import is_impossible_price
from app.database.models.prediction import Prediction
from app.database.repositories.prediction_repository import PredictionRepository
from app.database.session import get_session_factory
from app.lakehouse.gold import GoldLayer
from app.lakehouse.exchange_timezone import session_day_of
from app.lakehouse.market_hours import session_bounds
from app.services.forecast_scoring import (
    has_settled_reference, has_valid_issuer, published_before_open, score_forecast, settled_bars,
)


# Duyệt rows, lần lượt đặt mỗi phần tử vào row để tạo kết quả.
def latest_publications(repository: PredictionRepository, symbol: str) -> list[Prediction]:
    target = repository.latest_session_for_symbol(symbol, published_only=True)
    if target is None:
        return []
    rows = repository.for_symbol_and_session(symbol, target, published_only=True)
    return [
        row for row in rows
        if published_before_open(row) and has_valid_issuer(row) and has_settled_reference(row)
    ]


# Kết quả là từ điển với các khóa như verified, session_count, first_session, last_session.
def _summary(series: list[dict]) -> dict:
    # Trong biểu thức tạo directions, r lần lượt nhận từng phần tử của series. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    directions = [r["direction_correct"] for r in series if r["direction_correct"] is not None]
    always_up_hits = sum(r["actual_close"] > r["reference_close"] for r in series
                         if r["direction_correct"] is not None)
    sessions = {r["target_session"] for r in series}
    mae = mean(r["abs_error"] for r in series) if series else None
    # Python xét series rồi chỉ tính nhánh được chọn để gán cho baseline_mae.
    baseline_mae = mean(r["baseline_abs_error"] for r in series) if series else None
    return {
        "verified": len(series), "session_count": len(sessions),
        "first_session": min(sessions) if sessions else None,
        "last_session": max(sessions) if sessions else None,
        "mae": mae, "baseline_mae": baseline_mae,
        "mae_skill": 1 - mae / baseline_mae if baseline_mae else None,
        "direction_hits": sum(directions), "direction_count": len(directions),
        "direction_sessions": len({r["target_session"] for r in series if r["direction_correct"] is not None}),
        "directional_accuracy": sum(directions) / len(directions) if directions else None,
        "always_up_hits": always_up_hits,
        "always_up_directional_accuracy": always_up_hits / len(directions) if directions else None,
        "median_error_pct": median(abs(r["error_pct"]) for r in series) if series else None,
    }


# Kết quả là từ điển với các khóa như symbol, forecast_scope, gold_version, excluded.
def verified_publications(symbol: str, limit: int) -> dict:
    """Reconcile published model/session pairs; limit only the detail rows."""
    with get_session_factory()() as db:
        rows = db.scalars(select(Prediction).where(
            Prediction.symbol == symbol,
            # Legacy horizon records requested path length. These two sources
            # store only its first point, including for longer requested paths.
            Prediction.source.in_(("auto_eod_batch", "manual_api")),
        ).order_by(Prediction.target_session, Prediction.model_name)).all()

    candidates = []
    excluded = {"timing": 0, "price": 0, "no_settled_close": 0, "issuer": 0, "reference": 0}
    for row in rows:
        if not has_valid_issuer(row):
            excluded["issuer"] += 1
        elif not published_before_open(row):
            excluded["timing"] += 1
        elif row.reference_close is None or is_impossible_price(row.predicted_close, row.reference_close):
            excluded["price"] += 1
        elif not has_settled_reference(row):
            excluded["reference"] += 1
        else:
            candidates.append(row)

    observations = {}
    version = None
    if candidates:
        origins = [session_day_of(row.input_data_end, symbol) for row in candidates]
        first = min([candidates[0].target_session, *(day for day in origins if day is not None)])
        frame = GoldLayer().read_window(
            symbol, first - timedelta(days=1),
            candidates[-1].target_session + timedelta(days=1),
        )
        version = frame.attrs.get("data_version")
        if version:
            observations = settled_bars(frame, symbol).to_dict(orient="index")

    series = []
    for row in candidates:
        observation = observations.get(row.target_session)
        if observation is None:
            excluded["no_settled_close"] += 1
            continue
        # A revision (e.g. split adjustment) can put the frozen input and today's
        # close on different scales. Preserve the publication but flag the pair.
        origin = observations.get(session_day_of(row.input_data_end, symbol))
        if origin and not isclose(float(origin["close"]), row.reference_close, rel_tol=1e-6):
            excluded["revised_reference"] = excluded.get("revised_reference", 0) + 1
            continue
        actual = float(observation["close"])
        score = score_forecast(row, actual)
        series.append({
            "symbol": symbol, "model_name": row.model_name, "target_session": row.target_session,
            "horizon": row.horizon, "model_version": row.model_version,
            "created_at": row.created_at.isoformat() + "Z", "recorded_open_at": row.target_open_at.isoformat() + "Z",
            "target_open_at": session_bounds(symbol, row.target_session)[0].isoformat(),
            "source": row.source, "predicted_close": row.predicted_close, "reference_close": row.reference_close,
            "prediction_id": row.id, "input_gold_version": row.data_version,
            "input_data_end": row.input_data_end.isoformat() + "Z",
            "actual_received_at": observation["ingestion_time"].isoformat(),
            "actual_cutoff_at": observation["cutoff"].isoformat(),
            "actual_source": observation["source"],
            "actual_close": actual, "abs_error": score["abs_error"], "error_pct": score["error_pct"],
            "baseline_abs_error": abs(row.reference_close - actual),
            "direction_correct": score["direction_correct"],
        })

    per_model = {}
    for row in series:
        per_model.setdefault(row["model_name"], []).append(row)
    return {
        "symbol": symbol, "forecast_scope": "next_session",
        "gold_version": version, "excluded": excluded, "series": series[-limit:],
        "summary": _summary(series),
        "per_model": [{"model_name": name, **_summary(rows)} for name, rows in sorted(per_model.items())],
    }
