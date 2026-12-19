"""Read-only diagnostics for an empty publication list."""

from datetime import UTC, datetime

from app.core.exceptions import DataValidationError
from app.core.logging_config import get_logger
from app.forecasting.sessions import build_calendar
from app.lakehouse.exchange_timezone import session_day_of
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import session_bounds
from app.services.forecast_scoring import settled_closes
from app.services.publication_quality import validate_publication_input

logger = get_logger(__name__)


def model_window(record):
    parameters = record.get("parameters") or {}
    return parameters.get("sequence_length") or parameters.get("lookback")


def published_inputs(row, registry):
    """An active model can replace the one that generated a historical prediction."""
    matching = next(
        (
            m
            for m in registry
            if row.model_version
            and m.get("model_name") == row.model_name
            and m.get("model_version") == row.model_version
        ),
        None,
    )
    session = session_day_of(row.input_data_end, getattr(row, "symbol", None))
    return {
        **({"input_session": session.isoformat()} if session else {}),
        "input_data_end": row.input_data_end.isoformat() if row.input_data_end else None,
        "input_features": matching.get("features") if matching else None,
        "input_window": model_window(matching) if matching else None,
    }


def publication_reason(symbol, registry):
    if not registry:
        return "no_model"
    usable = [m for m in registry if m.get("model_version") and m.get("status") != "blocked"]
    if not usable:
        return "invalid_model"
    try:
        layer = GoldLayer()
        gold = layer.read(symbol)
        if gold.empty:
            return "missing_gold"
        closes = settled_closes(gold.tail(1), symbol)
        if not closes:
            return "unconfirmed_close"
        if not gold.attrs.get("snapshot_id"):
            validate_publication_input(symbol, gold, layer.storage)
        compatible = [m for m in usable if set(m.get("features") or []) <= set(gold.columns)]
        if not compatible:
            return "invalid_model"
        if all(len(gold) < max(2, int(model_window(m) or 1)) for m in compatible):
            return "short_history"
        day = max(closes)
        targets = build_calendar(gold).next_sessions(day, 1)
        bounds = session_bounds(symbol, targets[0]) if targets else None
        if not bounds:
            return "unknown_freshness"
        now = datetime.now(UTC)
        if bounds[1] <= now:
            return "stale_input"
        return "target_open" if bounds[0] <= now else "pending"
    except DataValidationError:
        return "quality_failed"
    except Exception:
        logger.exception("Publication diagnostics unavailable for %s", symbol)
        return "service_unavailable"
