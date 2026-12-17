"""Verified-publication metrics use all eligible model/session pairs, not chart limits."""

from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.database.models.prediction import Prediction
from app.services import verified_publications as verification


# Trong thân hàm có lời gọi engine.dispose().
@pytest.fixture
def ledger(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Prediction.__table__.create(engine)
    frame = pd.DataFrame()
    frame.attrs["data_version"] = "verified-gold"
    reads = []

    # Biến frame giữ kết quả được chuyển về nơi gọi.
    def read_window(*args):
        reads.append(args)
        return frame

    monkeypatch.setattr(verification, "get_session_factory", lambda: sessionmaker(engine))
    monkeypatch.setattr(verification, "GoldLayer", lambda: SimpleNamespace(read_window=read_window))
    monkeypatch.setattr(verification, "has_settled_reference", lambda row: row.data_version == "settled-input")

    with Session(engine) as db:
        # Biến row giữ kết quả được chuyển về nơi gọi.
        def add(model, day, predicted=105., reference=100., **changes):
            row = Prediction(**{
                "symbol": "AAPL", "model_name": model, "target_session": day,
                "predicted_close": predicted, "reference_close": reference,
                "source": "manual_api", "horizon": 1,
                "created_at": datetime.combine(day - timedelta(days=1), datetime.min.time()),
                "target_open_at": datetime.combine(day, datetime.min.time()).replace(hour=14, minute=30),
                "input_data_end": datetime(2026, 1, 2, 14, 30),
                "data_version": "settled-input", "model_version": "frozen-model-v1",
                # Persisted scores are deliberately wrong: reconciliation must use Gold.
                "actual_close": 50., "direction_correct": 0,
                **changes,
            })
            db.add(row)
            db.commit()
            return row

        # Thêm một dòng giá thử của AAPL, có cả thời điểm của phiên và thời điểm nguồn nhận được giá.
        def observe(day, close):
            frame.loc[len(frame), ["symbol", "timestamp", "close", "source", "ingestion_time"]] = [
                "AAPL", f"{day}T14:30Z", close, "yahoo_http", f"{day}T21:20Z",
            ]

        yield SimpleNamespace(add=add, observe=observe, frame=frame, reads=reads, db=db)
    engine.dispose()


# Bài kiểm thử yêu cầu list(ledger.db.scalars(select(Prediction.actual_close))) bằng [50.0].
@pytest.mark.parametrize("predicted,expected_skill", [(108., .8), (125., -.5), (110., 1.), (100., 0.)])
def test_persistence_skill_better_worse_perfect_and_equal(ledger, predicted, expected_skill):
    day = date(2026, 1, 5)
    ledger.add("model", day, predicted)
    ledger.observe(day, 110.)

    result = verification.verified_publications("AAPL", 180)
    summary = result["summary"]
    assert summary["mae"] == abs(predicted - 110.)
    assert summary["baseline_mae"] == 10.
    assert summary["mae_skill"] == pytest.approx(expected_skill)
    assert result["per_model"] == [{"model_name": "model", **summary}]
    assert result["series"][0]["baseline_abs_error"] == 10.
    assert "baseline_directional_accuracy" not in summary
    assert list(ledger.db.scalars(select(Prediction.actual_close))) == [50.]


# Bài kiểm thử yêu cầu result['per_model'] bằng [{'model_name': 'model', **summary}].
@pytest.mark.parametrize("predicted,expected_mae", [(100., 0.), (105., 5.)])
def test_zero_baseline_has_no_skill_or_direction_sample(ledger, predicted, expected_mae):
    day = date(2026, 1, 5)
    ledger.add("model", day, predicted)
    ledger.observe(day, 100.)

    result = verification.verified_publications("AAPL", 180)
    summary = result["summary"]
    assert summary["mae"] == expected_mae
    assert summary["baseline_mae"] == 0.
    assert summary["mae_skill"] is None
    assert summary["verified"] == summary["session_count"] == 1
    assert summary["direction_hits"] == summary["direction_count"] == summary["always_up_hits"] == 0
    assert summary["directional_accuracy"] is None
    assert summary["always_up_directional_accuracy"] is None
    assert result["series"][0]["direction_correct"] is None
    assert result["per_model"] == [{"model_name": "model", **summary}]


# assert yêu cầu điều kiện beta['first_session'] == beta['last_session'] == last đúng để phép kiểm tra này
# đạt.
def test_model_groups_and_independent_sessions_are_computed_before_detail_limit(ledger):
    first, last = date(2026, 1, 5), date(2026, 1, 6)
    ledger.add("alpha", first, predicted=108.)
    ledger.add("alpha", last, predicted=120.)
    ledger.add("beta", last, predicted=120., reference=115.)
    ledger.observe(first, 110.)
    ledger.observe(last, 120.)

    full = verification.verified_publications("AAPL", 180)
    limited = verification.verified_publications("AAPL", 1)
    assert limited["summary"] == full["summary"]
    assert limited["per_model"] == full["per_model"]
    assert len(limited["series"]) == 1
    assert limited["series"][0]["model_name"] == "beta"
    assert limited["summary"] == {
        "verified": 3, "session_count": 2, "direction_sessions": 2, "first_session": first, "last_session": last,
        "mae": pytest.approx(2 / 3), "baseline_mae": pytest.approx(35 / 3),
        "mae_skill": pytest.approx(1 - 2 / 35), "direction_hits": 3, "direction_count": 3,
        "directional_accuracy": 1., "always_up_hits": 3, "always_up_directional_accuracy": 1.,
        "median_error_pct": 0.,
    }
    alpha, beta = limited["per_model"]
    assert alpha == {
        "model_name": "alpha", "verified": 2, "session_count": 2, "direction_sessions": 2,
        "first_session": first, "last_session": last,
        "mae": 1., "baseline_mae": 15., "mae_skill": pytest.approx(1 - 1 / 15),
        "direction_hits": 2, "direction_count": 2, "directional_accuracy": 1.,
        "always_up_hits": 2, "always_up_directional_accuracy": 1., "median_error_pct": .01,
    }
    assert beta["model_name"] == "beta"
    assert beta["verified"] == beta["session_count"] == 1
    assert beta["first_session"] == beta["last_session"] == last
    # Beta's persistence is its own reference, never Alpha's dates or reference.
    assert beta["mae"] == 0. and beta["baseline_mae"] == 5. and beta["mae_skill"] == 1.


# Bài kiểm thử yêu cầu result['per_model'] bằng [{'model_name': 'model', **summary}].
def test_always_up_benchmark_and_neutral_direction_semantics(ledger):
    # Three up sessions, one down, one flat. A neutral prediction on a moving
    # session remains a miss, but a flat actual session is not a direction trial.
    for i, (actual, predicted) in enumerate([(110., 105.), (110., 105.), (110., 100.),
                                              (90., 95.), (100., 105.)]):
        day = date(2026, 1, 5) + timedelta(days=i)
        ledger.add("model", day, predicted)
        ledger.observe(day, actual)

    result = verification.verified_publications("AAPL", 180)
    summary = result["summary"]
    assert summary["verified"] == summary["session_count"] == 5
    assert summary["direction_hits"] == 3 and summary["direction_count"] == 4
    assert summary["directional_accuracy"] == .75
    assert summary["always_up_hits"] == 3
    assert summary["always_up_directional_accuracy"] == .75
    assert [row["direction_correct"] for row in result["series"]] == [1, 1, 0, 1, None]
    assert result["per_model"] == [{"model_name": "model", **summary}]


# assert yêu cầu điều kiện ledger.reads == [] and result['gold_version'] is None đúng để phép kiểm tra này
# đạt.
@pytest.mark.parametrize("mode", ["no_publications", "no_settled_actual", "unversioned_gold", "excluded"])
def test_empty_verified_contract(ledger, mode):
    day = date(2026, 1, 5)
    if mode != "no_publications":
        # Python xét mode == 'excluded' rồi chỉ tính nhánh được chọn để gán cho changes.
        changes = {"data_version": "unverified-input"} if mode == "excluded" else {}
        ledger.add("model", day, **changes)
    if mode == "unversioned_gold":
        ledger.observe(day, 110.)
        ledger.frame.attrs.clear()

    result = verification.verified_publications("AAPL", 1)
    assert result["summary"] == {
        "verified": 0, "session_count": 0, "direction_sessions": 0, "first_session": None, "last_session": None,
        "mae": None, "baseline_mae": None, "mae_skill": None,
        "direction_hits": 0, "direction_count": 0, "directional_accuracy": None,
        "always_up_hits": 0, "always_up_directional_accuracy": None, "median_error_pct": None,
    }
    assert result["series"] == result["per_model"] == []
    assert result["forecast_scope"] == "next_session"
    assert result["excluded"]["no_settled_close"] == int(mode in ("no_settled_actual", "unversioned_gold"))
    assert result["excluded"]["reference"] == int(mode == "excluded")
    if mode in ("no_publications", "excluded"):
        assert ledger.reads == [] and result["gold_version"] is None


# Bài kiểm thử yêu cầu [row['model_version'] for row in result['series']] bằng ['frozen-0', 'frozen-1',
# 'frozen-2'].
def test_stored_requested_horizons_are_not_target_distances_and_lineage_is_preserved(ledger):
    day = date(2026, 1, 5)
    # Local manual publication persists next_point()[0], even for a longer
    # requested forecast path. Null is legacy/unknown, not an inferred distance.
    for i, horizon in enumerate([1, 5, None]):
        record = ledger.add(str(i), day, horizon=horizon, model_version=f"frozen-{i}")
        if horizon is None:
            record.horizon = None
            ledger.db.commit()
    ledger.observe(day, 110.)

    result = verification.verified_publications("AAPL", 180)
    assert result["forecast_scope"] == "next_session"
    assert result["summary"]["verified"] == 3
    assert result["summary"]["session_count"] == 1
    assert [row["horizon"] for row in result["series"]] == [1, 5, None]
    assert [row["model_version"] for row in result["series"]] == ["frozen-0", "frozen-1", "frozen-2"]
    assert all(row["input_gold_version"] == "settled-input" for row in result["series"])
    assert all(row["actual_received_at"] == "2026-01-05T21:20:00+00:00" for row in result["series"])


# assert yêu cầu điều kiện result['per_model'] == [{'model_name': 'eligible', **result['summary']}] đúng
# để phép kiểm tra này đạt.
def test_only_eligible_forward_publications_enter_any_summary(ledger):
    day = date(2026, 1, 5)
    ledger.add("eligible", day, predicted=108.)
    ledger.add("late", day, created_at=datetime(2026, 1, 5, 14, 30))
    ledger.add("bad_reference", day, data_version="unsettled-input")
    ledger.add("bad_price", day, predicted=0.)
    ledger.add("backfill", day, source="backfill_walk_forward")
    ledger.add("not_settled", date(2026, 1, 6))
    ledger.observe(day, 110.)

    result = verification.verified_publications("AAPL", 180)
    assert result["excluded"] == {"timing": 1, "price": 1, "no_settled_close": 1, "issuer": 0, "reference": 1}
    assert result["summary"]["verified"] == result["summary"]["session_count"] == 1
    assert result["summary"]["first_session"] == result["summary"]["last_session"] == day
    assert result["summary"]["mae"] == 2. and result["summary"]["baseline_mae"] == 10.
    assert [row["model_name"] for row in result["per_model"]] == ["eligible"]
    assert result["per_model"] == [{"model_name": "eligible", **result["summary"]}]


def test_direction_dates_count_moving_dates_once_across_models(ledger):
    for day, close in [(date(2026, 1, 5), 105.), (date(2026, 1, 6), 100.)]:
        ledger.add("a", day)
        ledger.add("b", day)
        ledger.observe(day, close)
    result = verification.verified_publications("AAPL", 1)
    assert result["summary"]["direction_sessions"] == 1
    assert result["summary"]["direction_count"] == 2
    assert result["summary"]["session_count"] == 2


def test_revised_reference_is_not_scored_as_a_price_crash(ledger):
    ledger.add("a", date(2026, 1, 5), reference=100.)
    ledger.observe(date(2026, 1, 2), 50.)
    ledger.observe(date(2026, 1, 5), 51.)
    result = verification.verified_publications("AAPL", 180)
    assert result["excluded"]["revised_reference"] == 1
    assert result["summary"]["verified"] == 0
