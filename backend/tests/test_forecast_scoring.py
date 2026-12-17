"""The scoring loop must never fabricate a score.

WHY THIS TEST EXISTS
--------------------
The verification ledger is the system's evidence that its forecasts mean
something. If that evidence can be produced without a real closing price,
the whole panel is worthless - and worse, it would be worthless in a way
nobody could detect from the UI, because the numbers would look normal.

So the two failure modes are pinned here:

  1. A forecast whose target session has NOT been ingested into Gold must
     stay UNSCORED. It must not receive a zero, a zero-error, or the
     model's own prediction as a stand-in for the truth.

  2. A forecast that is re-run (a retry, a second container, a manual
     re-run) must NOT wipe a score that has already been computed. The
     forecast and its outcome are written at different times, so the
     forecast upsert has to leave the outcome columns alone.

The test uses real data when it is reachable and SKIPS when it is not,
because a test that fails because the infrastructure is down teaches
nothing about the scoring logic.
"""

# Gắn dự báo với giá đóng cửa của đúng phiên rồi kiểm tra sai số, hướng và trạng thái chờ.
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database.session import check_database_connection, get_session_factory  # noqa: E402
from app.services.forecast_scoring import score_forecast  # noqa: E402
from scripts.audit_forecast_direction import _recompute  # noqa: E402


# class tạo kiểu đối tượng _FakeForecast với các thuộc tính và thao tác được khai báo bên dưới.
class _FakeForecast:
    """The minimum surface `score_forecast` reads off a forecast row."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.predicted_close, self.reference_close.
    def __init__(self, predicted_close: float, reference_close: float | None) -> None:
        self.predicted_close = predicted_close
        self.reference_close = reference_close


# Bài kiểm thử yêu cầu result['error_pct'] bằng pytest.approx((110.0 - 105.0) / 100.0).
def test_error_is_computed_from_two_stored_numbers() -> None:
    """The error is the difference between the forecast and the real close."""
    forecast = _FakeForecast(predicted_close=110.0, reference_close=100.0)
    result = score_forecast(forecast, actual_close=105.0)

    assert result["actual_close"] == 105.0
    assert result["abs_error"] == pytest.approx(5.0)
    # The relative error is measured against the REFERENCE close (the close
    # the forecast was anchored on), not against the actual close.
    assert result["error_pct"] == pytest.approx((110.0 - 105.0) / 100.0)


# Bài kiểm thử yêu cầu result['direction_correct'] bằng 1.
def test_direction_is_measured_from_the_reference_close() -> None:
    """A forecast that rose while the market fell is a direction miss."""
    forecast = _FakeForecast(predicted_close=110.0, reference_close=100.0)
    result = score_forecast(forecast, actual_close=95.0)
    assert result["direction_correct"] == 0

    forecast = _FakeForecast(predicted_close=110.0, reference_close=100.0)
    result = score_forecast(forecast, actual_close=108.0)
    assert result["direction_correct"] == 1


# Bài kiểm thử yêu cầu _recompute(100.0, 100.0, 100.0) trỏ đến đúng đối tượng None.
def test_consecutive_chart_moves_are_not_the_direction_verdict() -> None:
    """Chart 10→11 can reverse while each row is still scored vs its own prior close."""
    day10 = score_forecast(_FakeForecast(105.87, 105.49), actual_close=103.18)
    day11 = score_forecast(_FakeForecast(102.94, 102.65), actual_close=104.10)
    assert day10["direction_correct"] == 0
    assert day11["direction_correct"] == 1
    assert (102.94 - 105.87) < 0
    assert (104.10 - 103.18) > 0
    assert _recompute(105.87, 103.18, 105.49) == 0
    assert _recompute(102.94, 104.10, 102.65) == 1
    assert _recompute(100.0, 100.0, 100.0) is None


# Bài kiểm thử yêu cầu result['direction_correct'] trỏ đến đúng đối tượng None.
def test_direction_is_undefined_without_a_reference() -> None:
    """Without a starting price, a move has no direction to compare."""
    forecast = _FakeForecast(predicted_close=110.0, reference_close=None)
    result = score_forecast(forecast, actual_close=105.0)

    assert result["abs_error"] == pytest.approx(5.0)
    assert result["error_pct"] is None
    assert result["direction_correct"] is None


# Bài kiểm thử yêu cầu result['direction_correct'] trỏ đến đúng đối tượng None.
def test_a_flat_session_is_not_counted_as_a_miss() -> None:
    """Neither the forecast nor the market moved, so there is no verdict."""
    forecast = _FakeForecast(predicted_close=100.0, reference_close=100.0)
    result = score_forecast(forecast, actual_close=100.0)
    assert result["direction_correct"] is None


# assert yêu cầu điều kiện row.actual_close is None and row.scored_at is None đúng để phép kiểm tra này
# đạt.
def test_a_forecast_with_a_missing_session_stays_unscored(isolated_repository, monkeypatch) -> None:
    """A target session that is not in Gold must not receive a score."""
    from datetime import date
    from types import SimpleNamespace
    import pandas as pd
    from app.services import forecast_scoring

    row = isolated_repository.upsert(_publication(target_session=date(2025, 7, 2)))
    gold = pd.DataFrame([{"symbol": "AAPL", "timestamp": "2025-07-01T13:30Z",
                          "source": "yahoo_http", "ingestion_time": "2025-07-02T02:00Z",
                          "close": 101.}])
    monkeypatch.setattr(forecast_scoring, "GoldLayer", lambda: SimpleNamespace(read=lambda symbol: gold))
    assert forecast_scoring.score_symbol(row.symbol, db=isolated_repository.session)["scored"] == 0
    assert isolated_repository.unscored(symbol=row.symbol) == [row]
    assert row.actual_close is None and row.scored_at is None


# Bài kiểm thử yêu cầu matching[0].actual_close bằng before.
def test_a_forecast_rerun_keeps_the_score() -> None:
    """Re-running the forecast must not erase a computed outcome."""
    if not check_database_connection():
        pytest.skip("The database is unavailable.")

    from app.database.repositories.prediction_repository import PredictionRepository

    session = get_session_factory()()
    try:
        repository = PredictionRepository(session)
        scored = repository.scored_series(limit=1)
        if not scored:
            pytest.skip("There is no scored forecast to test.")

        row = scored[0]
        before = row.actual_close

        # Re-upsert the SAME forecast, exactly as a retried batch would.
        repository.upsert(
            {
                "symbol": row.symbol,
                "model_name": row.model_name,
                "target_session": row.target_session,
                "reference_close": row.reference_close,
                "predicted_close": row.predicted_close,
                "predicted_return": row.predicted_return,
                "horizon": row.horizon,
                "source": row.source,
                "source_layer": row.source_layer,
            }
        )
        session.commit()

        refreshed = repository.latest_for_symbol(row.symbol)
        # The score belongs to a SPECIFIC (symbol, model, session) row, so
        # it is checked on that row rather than on the symbol's latest one.
        matching = [
            item
            for item in repository.scored_series(symbol=row.symbol, model_name=row.model_name, limit=500)
            if item.target_session == row.target_session
        ]
        assert matching, "the scored row disappeared"
        assert matching[0].actual_close == before
    finally:
        session.close()


# Trong thân hàm có lời gọi engine.dispose().
@pytest.fixture
def isolated_repository():
    """Publication tests must not edit forecasts in the live ledger."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.database.models.prediction import Prediction
    from app.database.models.prediction_revision import PredictionRevision
    from app.database.repositories.prediction_repository import PredictionRepository

    engine = create_engine("sqlite:///:memory:")
    Prediction.__table__.create(engine)
    PredictionRevision.__table__.create(engine)
    with Session(engine) as session:
        yield PredictionRepository(session)
    engine.dispose()


# Kết quả là từ điển với các khóa như symbol, model_name, target_session, reference_close.
def _publication(**changes):
    from datetime import date
    return {"symbol": "AAPL", "model_name": "linear_regression",
            "target_session": date(2099, 1, 5), "reference_close": 100.,
            "predicted_close": 110., "source": "manual_api", **changes}


def test_identical_retry_preserves_outcome_offline(isolated_repository):
    repo = isolated_repository
    payload = _publication()
    row = repo.upsert(payload)
    repo.score({**payload, "actual_close": 105.})
    before = row.scored_at
    repo.session.commit()
    repo.upsert(payload)
    repo.session.commit()
    assert before is not None and row.scored_at == before
    assert row.actual_close == 105.


def test_published_queries_exclude_unrecognized_sources(isolated_repository):
    from datetime import date

    repo = isolated_repository
    official = repo.upsert(_publication())
    repo.upsert(_publication(model_name="offline", source="experiment"))
    repo.upsert(_publication(target_session=date(2099, 1, 6), source="experiment"))
    assert repo.latest_session_for_symbol("AAPL", published_only=True) == official.target_session
    assert repo.for_symbol_and_session("AAPL", official.target_session, published_only=True) == [official]
    assert len(repo.for_symbol_and_session("AAPL", official.target_session)) == 2


# Bài kiểm thử yêu cầu row.actual_close bằng 105.0.
def test_staleness_survives_a_forecast_rerun(isolated_repository) -> None:
    """Scored publication metadata cannot be rewritten by a retried batch."""
    repository = isolated_repository
    row = repository.upsert(_publication(data_staleness_days=0))
    repository.score({"symbol": row.symbol, "model_name": row.model_name,
                      "target_session": row.target_session, "actual_close": 105.})
    # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh ValueError.
    with pytest.raises(ValueError, match="immutable"):
        repository.upsert(_publication(data_staleness_days=3))
    assert row.data_staleness_days == 0
    assert row.actual_close == 105.


# Bài kiểm thử yêu cầu revision.payload['predicted_close'] bằng 110.0.
def test_a_forecast_revision_moves_the_publication_time(isolated_repository) -> None:
    """A changed unscored forecast records a new issue time and archives the old one."""
    from datetime import datetime
    from sqlalchemy import select
    from app.database.models.prediction_revision import PredictionRevision

    repository = isolated_repository
    row = repository.upsert(_publication())
    row.created_at = datetime(2020, 1, 1)
    repository.session.flush()
    repository.upsert(_publication(predicted_close=120.))
    assert row.created_at > datetime(2020, 1, 1)
    revision = repository.session.scalars(select(PredictionRevision)).one()
    assert revision.issued_at == datetime(2020, 1, 1)
    assert revision.payload["predicted_close"] == 110.


# Bài kiểm thử yêu cầu row.data_staleness_days trỏ đến đúng đối tượng None.
def test_staleness_is_none_when_it_was_not_measured(isolated_repository) -> None:
    """Unknown freshness must stay distinct from measured zero lag."""
    row = isolated_repository.upsert(_publication())
    assert row.data_staleness_days is None
