"""Reconcile forward publications for one ticker against one committed Gold snapshot."""

from datetime import timedelta
from statistics import median

from sqlalchemy import select

from app.core.data_integrity import is_impossible_price
from app.database.models.prediction import Prediction
from app.database.repositories.prediction_repository import PredictionRepository
from app.database.session import get_session_factory
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import session_bounds
from app.services.forecast_scoring import (
    has_settled_reference, has_valid_issuer, published_before_open, score_forecast, settled_closes,
)


def latest_publications(repository: PredictionRepository, symbol: str) -> list[Prediction]:
    target = repository.latest_session_for_symbol(symbol, published_only=True)
    if target is None:
        return []
    rows = repository.for_symbol_and_session(symbol, target, published_only=True)
    return [
        row for row in rows
        if published_before_open(row) and has_valid_issuer(row) and has_settled_reference(row)
    ]


def verified_publications(symbol: str, limit: int) -> dict:
    with get_session_factory()() as db:
        rows = db.scalars(select(Prediction).where(
            Prediction.symbol == symbol,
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

    closes = {}
    version = None
    if candidates:
        frame = GoldLayer().read_window(
            symbol, candidates[0].target_session - timedelta(days=1),
            candidates[-1].target_session + timedelta(days=1),
        )
        version = frame.attrs.get("data_version")
        if version:
            closes = settled_closes(frame, symbol)

    series = []
    for row in candidates:
        actual = closes.get(row.target_session)
        if actual is None:
            excluded["no_settled_close"] += 1
            continue
        score = score_forecast(row, actual)
        series.append({
            "symbol": symbol, "model_name": row.model_name, "target_session": row.target_session,
            "created_at": row.created_at.isoformat() + "Z", "recorded_open_at": row.target_open_at.isoformat() + "Z",
            "target_open_at": session_bounds(symbol, row.target_session)[0].isoformat(),
            "source": row.source, "predicted_close": row.predicted_close, "reference_close": row.reference_close,
            "prediction_id": row.id, "input_gold_version": row.data_version,
            "input_data_end": row.input_data_end.isoformat() + "Z",
            "actual_close": actual, "abs_error": score["abs_error"], "error_pct": score["error_pct"],
            "direction_correct": score["direction_correct"],
        })

    directions = [r["direction_correct"] for r in series if r["direction_correct"] is not None]
    return {
        "symbol": symbol, "gold_version": version, "excluded": excluded, "series": series[-limit:],
        "summary": {
            "verified": len(series), "direction_hits": sum(directions), "direction_count": len(directions),
            "directional_accuracy": sum(directions) / len(directions) if directions else None,
            "median_error_pct": median(abs(r["error_pct"]) for r in series) if series else None,
        },
    }
