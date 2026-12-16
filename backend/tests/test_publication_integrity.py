"""Publication provenance and alignment must survive retries and data gaps."""

# Kiểm tra việc công bố lại, lưu phiên bản, thời gian mục tiêu và cách xử lý lỗ hổng lịch sử.
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.exceptions import PredictionError
from app.database.models.prediction import Prediction
from app.database.models.prediction_revision import PredictionRevision
from app.database.repositories.prediction_repository import PredictionRepository
from app.forecasting.multistep import forecast_ahead, holdout_history
from app.services.forecast_scoring import score_forecast


# Trong thân hàm có lời gọi engine.dispose().
@pytest.fixture
def repository():
    engine = create_engine("sqlite:///:memory:")
    with engine.connect() as connection:
        connection.connection.driver_connection.create_function(
            "greatest", -1, lambda *values: max(values) if all(v is not None for v in values) else None,
        )
    Prediction.__table__.create(engine)
    PredictionRevision.__table__.create(engine)
    with Session(engine) as session:
        yield PredictionRepository(session)
    engine.dispose()


# Kết quả là từ điển với các khóa như symbol, model_name, target_session, reference_close.
def payload(**changes):
    return {"symbol": "AAPL", "model_name": "linear_regression",
            "target_session": date(2099, 1, 5), "reference_close": 100.,
            "predicted_close": 110., "source": "manual_api", **changes}


# Vòng for lấy lần lượt từng phần tử trong enumerate([None, 'legacy', 'mixed', 'repaired']) và gán vào
# (model, version) để xử lý.
def test_publication_uses_original_issuer_even_after_gold_repair(repository, monkeypatch):
    from app.services import forecast_scoring as scoring
    from app.services.verified_publications import latest_publications

    # Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
    def read_version(symbol, version):
        sources = ["ssi_vn"] if version == "repaired" else ["ssi_vn", "yfinance_python"]
        return pd.DataFrame({"symbol": symbol, "source": sources})

    storage = SimpleNamespace(exists=lambda layer, path: "legacy" not in path)
    monkeypatch.setattr(scoring, "GoldLayer", lambda: SimpleNamespace(storage=storage, read_version=read_version))
    monkeypatch.setattr("app.services.verified_publications.has_settled_reference", lambda row: True)
    scoring._pxs_input_is_vietnamese.cache_clear()
    try:
        for model, version in enumerate([None, "legacy", "mixed", "repaired"]):
            repository.upsert(payload(symbol="PXS", model_name=str(model), data_version=version,
                                      target_open_at=datetime(2099, 1, 5, 2)))
        assert [row.data_version for row in latest_publications(repository, "PXS")] == ["repaired"]
    finally:
        scoring._pxs_input_is_vietnamese.cache_clear()


# Bài kiểm thử yêu cầu scoring.has_settled_reference(forecast) bằng expected.
@pytest.mark.parametrize(("received", "published", "price", "expected"), [
    ("2026-12-15T18:00Z", "2026-12-15T22:00Z", 329.3, False),
    ("2026-12-15T21:20Z", "2026-12-15T21:19Z", 329.3, False),
    ("2026-12-15T21:20Z", "2026-12-15T22:00Z", 325, False),
    ("2026-12-15T21:20Z", "2026-12-15T22:00Z", 329.3, True),
])
def test_reference_is_the_close_available_when_published(monkeypatch, received, published, price, expected):
    from app.services import forecast_scoring as scoring
    stamp = pd.Timestamp("2026-12-15T14:30Z")
    bar = pd.DataFrame([dict(symbol="AAPL", timestamp=stamp, close=329.3, source="yahoo_http", ingestion_time=received)])
    storage = SimpleNamespace(exists=lambda *args: True)
    monkeypatch.setattr(scoring, "GoldLayer", lambda: SimpleNamespace(storage=storage, read_version=lambda *a, **kw: bar))
    scoring._input_reference.cache_clear()
    try:
        forecast = SimpleNamespace(symbol="AAPL", data_version="test-version", input_data_end=stamp,
                                   created_at=pd.Timestamp(published), reference_close=price)
        assert scoring.has_settled_reference(forecast) == expected
    finally:
        scoring._input_reference.cache_clear()


# Bài kiểm thử yêu cầu record.created_at bằng datetime(2026, 1, 1).
def test_retry_does_not_rewrite_the_original_publication_time(repository):
    record = repository.upsert(payload())
    record.created_at = datetime(2026, 1, 1)
    repository.session.flush()
    repository.upsert(payload())
    assert record.created_at == datetime(2026, 1, 1)


# assert yêu cầu điều kiện set(repository.session.scalars(select(Prediction.actual_close))) == {90} đúng
# để phép kiểm tra này đạt.
def test_dashboard_reconciles_all_forward_rows_before_limiting_details(repository, monkeypatch):
    from sqlalchemy.orm import sessionmaker
    from app.services import verified_publications as verification

    day = date(2026, 1, 5)
    issued = datetime(2026, 1, 4, 12)
    opened = datetime(2026, 1, 5, 14, 30)
    for model, source, creation, reference in [
        ("correct", "auto_eod_batch", issued, 100), ("wrong", "manual_api", issued, 107),
        ("flat", "manual_api", issued, 105), ("late", "manual_api", opened, 100),
        ("backfill", "backfill_walk_forward", issued, 100),
    ]:
        repository.session.add(Prediction(**payload(model_name=model, target_session=day,
            data_version="input-version", input_data_end=datetime(2026, 1, 2, 14, 30),
            target_open_at=opened, created_at=creation, reference_close=reference, source=source,
            actual_close=90, direction_correct=0)))
    repository.session.commit()
    frame = pd.DataFrame([{"timestamp": opened, "ingestion_time": "2026-01-05T21:20Z",
                           "source": "yahoo_http", "close": 105, "symbol": "AAPL"}])
    frame.attrs["data_version"] = "gold-v1"
    monkeypatch.setattr(verification, "GoldLayer", lambda: SimpleNamespace(read_window=lambda *args: frame))
    monkeypatch.setattr(verification, "get_session_factory", lambda: sessionmaker(repository.session.bind))
    monkeypatch.setattr(verification, "has_settled_reference", lambda row: True)
    result = verification.verified_publications("AAPL", limit=1)
    summary = result["summary"]
    assert (summary["verified"], summary["direction_hits"], summary["direction_count"]) == (3, 1, 2)
    assert summary["directional_accuracy"] == 0.5
    assert result["gold_version"] == "gold-v1" and result["excluded"]["timing"] == 1
    assert len(result["series"]) == 1 and result["series"][0]["actual_close"] == 105
    assert result["series"][0]["actual_received_at"] == "2026-01-05T21:20:00+00:00"
    assert result["series"][0]["actual_cutoff_at"] == "2026-01-05T21:15:00+00:00"
    assert result["series"][0]["actual_source"] == "yahoo_http"
    assert set(repository.session.scalars(select(Prediction.actual_close))) == {90}


# Bài kiểm thử yêu cầu result['summary']['directional_accuracy'] trỏ đến đúng đối tượng None.
def test_asx_close_stamp_cannot_extend_the_publication_deadline(repository, monkeypatch):
    from app.forecasting import sessions
    from app.services import verified_publications as verification
    from sqlalchemy.orm import sessionmaker

    # 16:10 Sydney bar, on a day when the regular session began at 10:00.
    stamps = pd.date_range(end="2026-01-05 05:10Z", periods=40, freq="B")
    frame = pd.DataFrame({"timestamp": stamps, "symbol": "BHP.AX"})
    monkeypatch.setattr(sessions, "_now", lambda: datetime(2026, 1, 6, 1, tzinfo=timezone.utc))
    assert sessions.future_session_timestamps(frame, stamps[-1], 1) == [pd.Timestamp("2026-01-06 23:00Z")]
    repository.session.add(Prediction(**payload(symbol="BHP.AX", target_session=date(2026, 1, 6),
        created_at=datetime(2026, 1, 6, 1), target_open_at=datetime(2026, 1, 6, 5, 10))))
    repository.session.commit()
    monkeypatch.setattr(verification, "get_session_factory", lambda: sessionmaker(repository.session.bind))
    result = verification.verified_publications("BHP.AX", 180)
    monkeypatch.setattr(verification, "has_settled_reference", lambda row: True)
    assert verification.latest_publications(repository, "BHP.AX") == []
    assert result["excluded"]["timing"] == 1
    assert result["summary"]["directional_accuracy"] is None


# Kiểm tra các mã Mỹ dễ nhầm với thị trường khác vẫn dùng giờ mở cửa và chốt phiên tại New York.
@pytest.mark.parametrize("symbol", ["NET", "DBC", "FRT"])
def test_overlapping_us_tickers_use_new_york_for_open_and_settlement(symbol):
    from app.lakehouse.market_hours import session_bounds
    assert session_bounds(symbol, date(2026, 12, 15)) == (
        pd.Timestamp("2026-12-15T14:30Z"), pd.Timestamp("2026-12-15T21:15Z"))


# Bài kiểm thử yêu cầu run()['scored'] bằng 0.
@pytest.mark.parametrize("entry", ["individual", "batch"])
def test_live_scoring_requires_a_post_close_observation(repository, monkeypatch, entry):
    from app.services import forecast_scoring

    target = date(2026, 12, 15)
    row = Prediction(**payload(symbol="FPT", target_session=target,
                                    target_open_at=datetime(2026, 12, 15, 2),
                                    input_data_end=datetime(2026, 12, 14, 2), data_version="fpt-14"))
    row.created_at = datetime(2026, 12, 14, 12)
    repository.session.add(row)
    repository.session.flush()
    bar = pd.DataFrame([{"timestamp": "2026-12-15T02:00Z", "close": 47500.,
                         "symbol": "FPT", "source": "yahoo_http",
                         "ingestion_time": "2026-12-15T04:54Z"}])
    monkeypatch.setattr(forecast_scoring, "GoldLayer", lambda: SimpleNamespace(read=lambda symbol: bar))
    monkeypatch.setattr(forecast_scoring, "_input_reference", lambda *args: (
        pd.Timestamp("2026-12-14T02:00Z"), pd.Timestamp("2026-12-14T09:00Z"), row.reference_close))
    monkeypatch.setattr(forecast_scoring.pd.Timestamp, "now",
                        classmethod(lambda cls, tz=None: cls("2026-12-16", tz=tz)))
    # Chuyển kết quả của forecast_scoring.score_all về nơi gọi hàm.
    def run():
        if entry == "individual":
            return forecast_scoring.score_symbol("FPT", db=repository.session)
        return forecast_scoring.score_all(["FPT"], db=repository.session)

    assert run()["scored"] == 0
    assert row.actual_close is None
    bar.loc[0, ["ingestion_time", "close"]] = ["2026-12-15T09:17Z", 48700.]
    assert run()["scored"] == 1
    assert row.actual_close == 48700.
    assert run()["scored"] == 0


# Bài kiểm thử yêu cầu observation_cutoff('BHP.AX', day) bằng pd.Timestamp('2026-12-15T06:00Z').
def test_cutoffs_cover_the_picker_and_follow_exchange_time():
    from app.core.constants import configured_universe
    from app.services.forecast_scoring import observation_cutoff

    day = date(2026, 12, 15)
    assert all(observation_cutoff(s, day) is not None for s in configured_universe())
    assert observation_cutoff("COIN", day) == pd.Timestamp("2026-12-15T21:15Z")
    assert observation_cutoff("AAPL", date(2026, 7, 1)) == pd.Timestamp("2026-07-01T20:15Z")
    assert observation_cutoff("BTC-USD", day) == pd.Timestamp("2026-12-16T00:00Z")
    assert observation_cutoff("BHP.AX", day) == pd.Timestamp("2026-12-15T06:00Z")


# Bài kiểm thử yêu cầu live.actual_close bằng 105.0.
def test_replay_and_live_queries_and_scores_are_independent(repository):
    original = payload()
    live = repository.upsert(original)
    repository.upsert(payload(source="backfill_walk_forward", model_name="arima"))
    repository.upsert(payload(source="backfill_walk_forward", target_session=date(2099, 1, 6)))
    assert repository.latest_session_for_symbol("AAPL", published_only=True) == live.target_session
    assert repository.for_symbol_and_session("AAPL", live.target_session, published_only=True) == [live]
    repository.score({**original, "actual_close": 105.})
    assert repository.score({**original, "actual_close": 80.}) is None
    assert live.actual_close == 105.


# Bài kiểm thử yêu cầu original.actual_close trỏ đến đúng đối tượng None.
def test_backfill_job_skips_a_colliding_unscored_publication(repository, monkeypatch):
    from app.forecasting import model_registry
    from app.lakehouse import gold as gold_module
    from app.services import forecast_backfill

    original = repository.upsert(payload(target_session=date(2025, 7, 1)))
    monkeypatch.setattr(model_registry, "load_evaluation_model", lambda *args: object())
    monkeypatch.setattr(forecast_backfill, "load_registry_record", lambda *args: {})
    monkeypatch.setattr(gold_module, "GoldLayer", lambda: SimpleNamespace(
        read=lambda s: pd.DataFrame({"symbol": [s]})))
    # Trong biểu thức tạo points, day lần lượt nhận từng phần tử của (1, 2).
    points = [{"timestamp": f"2025-07-0{day}T13:30Z", "actual": 100., "predicted": 103.}
              for day in (1, 2)]
    monkeypatch.setattr(forecast_backfill, "holdout_history", lambda *args, **kwargs: points)
    result = forecast_backfill.backfill_symbol("AAPL", "linear_regression", db=repository.session)
    assert result["stored"] == 1
    assert original.actual_close is None
    replay = repository.for_symbol_and_session("AAPL", date(2025, 7, 2))[0]
    assert replay.actual_close == 100. and replay.source == "backfill_walk_forward"


# Bài kiểm thử yêu cầu revision.payload['model_version'] bằng 'first'.
def test_provenance_change_is_archived_even_if_the_price_is_identical(repository):
    repository.upsert(payload(model_version="first"))
    repository.upsert(payload(model_version="second"))
    revision = repository.session.scalars(select(PredictionRevision)).one()
    assert revision.payload["model_version"] == "first"


# Bài kiểm thử yêu cầu current.data_version bằng 'gold-b'.
def test_gold_version_change_archives_the_previous_input(repository):
    repository.upsert(payload(data_version="gold-a"))
    current = repository.upsert(payload(data_version="gold-b"))
    repository.upsert(payload(data_version="gold-b"))
    revision = repository.session.scalars(select(PredictionRevision)).one()
    assert revision.payload["data_version"] == "gold-a"
    assert current.data_version == "gold-b"


# Bài kiểm thử yêu cầu record.model_version bằng 'first'.
def test_scored_publication_provenance_is_immutable(repository):
    record = repository.upsert(payload(model_version="first"))
    repository.score({"symbol": record.symbol, "model_name": record.model_name,
                      "target_session": record.target_session, "actual_close": 105.})
    with pytest.raises(ValueError, match="immutable"):
        repository.upsert(payload(model_version="second"))
    assert record.model_version == "first"


# Kiểm tra đoạn lệnh trong khối có báo lỗi ValueError như dự kiến.
def test_target_time_is_compared_in_utc(repository):
    # This wall-clock date is tomorrow, but the instant is already past.
    future_zone = timezone(timedelta(hours=14))
    past = (datetime.now(timezone.utc) - timedelta(minutes=2)).astimezone(future_zone)
    with pytest.raises(ValueError, match="passed"):
        repository.upsert(payload(target_open_at=past))


# Bài kiểm thử yêu cầu record.created_at.year lớn hơn hoặc bằng 2026.
def test_forecast_insert_cannot_inject_a_score_or_backdate_publication(repository):
    record = repository.upsert(payload(actual_close=105., abs_error=0.,
                                      created_at=datetime(2000, 1, 1)))
    assert record.actual_close is None
    assert record.abs_error is None
    assert record.created_at.year >= 2026


# Kiểm tra đoạn lệnh trong khối có báo lỗi ValueError như dự kiến.
@pytest.mark.parametrize("actual", [float("nan"), float("inf"), -1., 0.])
def test_invalid_actual_price_cannot_become_a_score(actual):
    forecast = SimpleNamespace(predicted_close=110., reference_close=100.)
    with pytest.raises(ValueError, match="actual"):
        score_forecast(forecast, actual)


# Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
def gap_frame():
    return pd.DataFrame({"symbol": "AAPL", "timestamp": pd.date_range("2026-01-05", periods=5, freq="B", tz="UTC"),
                         "close": [10., 20., 30., 40., 50.], "return": [0., 1., np.nan, 1/3, .25]})


# Lớp NextCloseModel gom các thao tác như predict vào cùng một kiểu đối tượng.
class NextCloseModel:
    # Tính giá trị trả về bằng biểu thức frame.close.to_numpy() + 10.0.
    def predict(self, frame):
        return frame.close.to_numpy() + 10.


# So từng cặp giá dự báo và giá thật để kiểm tra chúng thuộc đúng phiên kế tiếp.
def test_history_predictions_target_the_immediately_following_session():
    points = holdout_history(NextCloseModel(), gap_frame(), "linear_regression")
    assert [(p["actual"], p["predicted"]) for p in points] == [(20., 20.), (30., 30.), (50., 50.)]


# Bài kiểm thử yêu cầu points bằng [].
def test_history_does_not_fall_back_to_training_rows_when_window_disappears():
    points = holdout_history(NextCloseModel(), gap_frame(), "linear_regression",
                             window=(pd.Timestamp("2099-01-01", tz="UTC"), None))
    assert points == []


# Kiểm tra đoạn lệnh trong khối có báo lỗi PredictionError như dự kiến.
def test_forecast_does_not_silently_anchor_on_an_older_complete_feature_row():
    gold = gap_frame()
    gold.loc[gold.index[-1], "return"] = np.nan
    with pytest.raises(PredictionError, match="latest|Latest"):
        forecast_ahead(NextCloseModel(), gold, "linear_regression", 1)


# Kiểm tra đoạn lệnh trong khối có báo lỗi PredictionError như dự kiến.
def test_arima_update_failure_cannot_publish_a_forecast_from_old_state(monkeypatch):
    from app.forecasting import light_forecast

    # Tạo lỗi có chủ đích khi cập nhật trạng thái để kiểm tra cách xử lý lần ghi thất bại.
    def broken_update(values):
        raise RuntimeError("state update failed")
    model = SimpleNamespace(extend=broken_update, predict=lambda rows: np.ones(len(rows)) * 50.)
    monkeypatch.setattr(light_forecast, "load_model", lambda *args: model)
    monkeypatch.setattr(light_forecast, "load_registry_record", lambda *args: {"fitted_through": "2026-01-05"})
    # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh PredictionError.
    with pytest.raises(PredictionError, match="ARIMA"):
        light_forecast.future_series("AAPL", "arima", gap_frame())


# Bài kiểm thử yêu cầu [(p['actual'], p['predicted']) for p in points] bằng [(30.0, 30.0)].
def test_sequence_history_never_joins_windows_across_a_feature_gap():
    # Lớp SequenceModel gom các thao tác như predict vào cùng một kiểu đối tượng.
    class SequenceModel:
        sequence_length = 2
        # assert yêu cầu điều kiện np.all(np.diff(frame.close) == 10.0) đúng để phép kiểm tra này đạt.
        def predict(self, frame):
            assert np.all(np.diff(frame.close) == 10.)
            return frame.close.to_numpy()[1:] + 10.

    points = holdout_history(SequenceModel(), gap_frame(), "lstm")
    assert [(p["actual"], p["predicted"]) for p in points] == [(30., 30.)]


# Bài kiểm thử yêu cầu max(model.sizes) nhỏ hơn hoặc bằng 5 + model.sequence_length.
def test_limited_sequence_history_preserves_predictions_and_bounds_work():
    # Lớp SequenceModel gom các thao tác như predict vào cùng một kiểu đối tượng.
    class SequenceModel:
        sequence_length = 3
        sizes = []
        # Tính giá trị trả về bằng biểu thức frame.close.to_numpy()[2:] + 10.0.
        def predict(self, frame):
            self.sizes.append(len(frame))
            return frame.close.to_numpy()[2:] + 10.

    frame = pd.DataFrame({"symbol": "AAPL",
                          "timestamp": pd.date_range("2026-01-01", periods=200, freq="B", tz="UTC"),
                          "close": np.arange(200, dtype=float) * 10. + 10., "return": 0.})
    model = SequenceModel()
    full = holdout_history(model, frame, "lstm", limit=200)
    model.sizes.clear()
    limited = holdout_history(model, frame, "lstm", limit=5)
    assert limited == full[-5:]
    assert max(model.sizes) <= 5 + model.sequence_length


# Bài kiểm thử yêu cầu _score_history(history)['directional_accuracy'] bằng 0.5.
def test_chart_direction_uses_the_actual_reference_even_for_its_first_point():
    from app.forecasting.predictor import _score_history

    history = [{"actual": 110., "predicted": 90., "reference_close": 100.},
               {"actual": 120., "predicted": 130., "reference_close": 110.}]
    assert _score_history(history)["directional_accuracy"] == .5


# Bài kiểm thử yêu cầu _closes_by_session(frame) bằng {date(2026, 1, 5): 105.0}.
def test_settled_close_selection_is_ordered_and_ignores_invalid_prices():
    from app.services.forecast_scoring import _closes_by_session

    frame = pd.DataFrame({"symbol": "AAPL",
                          "timestamp": pd.to_datetime(["2026-01-05 21:00Z", "2026-01-05 14:30Z", "2026-01-06 21:00Z"]),
                          "close": [105., 100., float("inf")]})
    assert _closes_by_session(frame) == {date(2026, 1, 5): 105.}


# assert yêu cầu điều kiện is_impossible_price(predicted, reference) đúng để phép kiểm tra này đạt.
@pytest.mark.parametrize("predicted,reference", [(1e-300, 1e300), (1e300, 1e-300)])
def test_extreme_finite_price_ratios_are_rejected_without_crashing(predicted, reference):
    from app.core.data_integrity import is_impossible_price

    assert is_impossible_price(predicted, reference)


# Kiểm tra đoạn lệnh trong khối có báo lỗi NotFoundError như dự kiến.
@pytest.mark.parametrize("symbol,model", [("../AAPL", "arima"), ("AAPL", "../../outside"),
                                         ("C:\\outside", "arima"), ("", "lstm")])
def test_model_paths_reject_traversal_and_invalid_keys(symbol, model):
    from app.core.exceptions import NotFoundError
    from app.forecasting.model_registry import model_directory

    with pytest.raises(NotFoundError):
        model_directory(symbol, model)


# Bài kiểm thử yêu cầu len(model_registry.list_trained_models('aapl')) bằng 1.
def test_registry_reads_do_not_create_directories_but_saves_do(monkeypatch, tmp_path):
    from app.core.exceptions import NotFoundError
    from app.forecasting import model_registry

    monkeypatch.setattr(model_registry, "settings", SimpleNamespace(model_dir_path=tmp_path))
    assert model_registry.list_trained_models("aapl") == []
    # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh NotFoundError.
    with pytest.raises(NotFoundError):
        model_registry.load_registry_record("aapl", "arima")
    assert list(tmp_path.iterdir()) == []
    path = model_registry.save_registry_record("aapl", "arima", {"model_name": "arima"})
    assert path.is_file()
    assert model_registry.load_registry_record("AAPL", "arima")["model_name"] == "arima"
    assert len(model_registry.list_trained_models("aapl")) == 1


# Bài kiểm thử yêu cầu repository.median_error_pct() bằng pytest.approx(expected).
@pytest.mark.parametrize("count,expected", [(2, .15), (3, .2)])
def test_repository_median_matches_the_mathematical_median(repository, count, expected):
    for i in range(count):
        publication = payload(target_session=date(2099, 1, 5 + i), predicted_close=110. + 10 * i)
        repository.upsert(publication)
        repository.score({**publication, "actual_close": 100.})
    assert repository.median_error_pct() == pytest.approx(expected)


# Vòng for lấy lần lượt từng phần tử trong range(3) và gán vào i để xử lý.
def test_verification_series_shows_the_latest_records_in_chronological_order(repository):
    for i in range(3):
        publication = payload(target_session=date(2099, 1, 5 + i), target_open_at=datetime(2099, 1, 5 + i))
        repository.upsert(publication)
        repository.score({**publication, "actual_close": 100.})
    expected = [date(2099, 1, 6), date(2099, 1, 7)]
    assert [p.target_session for p in repository.scored_series(limit=2)] == expected
    assert [p.target_session for p in repository.published_scored_series(limit=2)] == expected
