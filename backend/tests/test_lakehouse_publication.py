"""Integration regressions for immutable inputs and per-symbol publication."""
from datetime import date
from unittest.mock import Mock

import pandas as pd
import pytest
from minio.error import S3Error
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.exceptions import DataValidationError, StorageError
from app.database.models.prediction import Prediction
from app.database.models.prediction_revision import PredictionRevision
from app.features.macro_features import add_market_asof_features
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.gold import GoldLayer
from app.lakehouse.local_storage import LocalStorageBackend
from app.lakehouse.minio_storage import MinioStorageBackend
from app.lakehouse.silver import SilverLayer
from app.services.auto_refresh import _silver_diverged_from_bronze
from app.services.publication_quality import validate_publication_input
from tests.conftest import make_ohlcv


# Chuyển kết quả của LocalStorageBackend về nơi gọi hàm.
@pytest.fixture
def storage(tmp_path):
    return LocalStorageBackend(tmp_path)


# Trong thân hàm có lời gọi silver.write(rows, quality, changed_since).
def rebuild(storage, symbol, changed_since=None):
    silver = SilverLayer(storage)
    rows, quality = silver.transform(BronzeLayer(storage).read(symbol))
    silver.write(rows, quality, changed_since)
    gold = GoldLayer(storage)
    return gold.write(gold.transform(silver.read(symbol)), changed_since)["data_version"]


def test_publication_checks_receipts_before_resolving_duplicate_session_stamps():
    cutoff = pd.Timestamp("2026-12-18T08:38Z")
    gold = make_ohlcv(3).assign(
        symbol="SAP.DE", source="yahoo_http", ingestion_time=cutoff,
        timestamp=pd.to_datetime(["2026-12-15T08:00Z", "2026-12-16T08:00Z", "2026-12-17T23:00Z"]),
    )
    gold.attrs["data_version"] = "published"
    early = gold.tail(1).assign(timestamp=pd.Timestamp("2026-12-17T08:00Z"),
                                ingestion_time=pd.Timestamp("2026-12-17T09:00Z"))
    bronze = pd.concat([gold, early], ignore_index=True)
    storage = Mock()
    storage.read_prefix_window.side_effect = lambda layer, *a, **kw: bronze if layer == "bronze" else gold
    validate_publication_input("SAP.DE", gold, storage, cutoff=cutoff)
    bronze.loc[2, "volume"] += 1
    with pytest.raises(DataValidationError, match="volume differs"):
        validate_publication_input("SAP.DE", gold, storage, cutoff=cutoff)
    bronze.loc[2, "ingestion_time"] = cutoff + pd.Timedelta(seconds=1)
    with pytest.raises(DataValidationError, match="session coverage differs"):
        validate_publication_input("SAP.DE", gold, storage, cutoff=cutoff)


def test_crypto_gold_only_publishes_settled_sessions(storage):
    today = pd.Timestamp.now(tz="UTC").normalize()
    bars = make_ohlcv(80)
    bars["symbol"] = "BTC-USD"
    bars["timestamp"] = pd.date_range(end=today, periods=len(bars))
    BronzeLayer(storage).append(bars)
    rebuild(storage, "BTC-USD")
    gold = GoldLayer(storage).read("BTC-USD")
    assert gold.timestamp.max() == today - pd.Timedelta(days=1)
    validate_publication_input("BTC-USD", gold, storage)


# Bài kiểm thử yêu cầu gold.timestamp.max() bằng close.
def test_coin_keeps_current_equity_session(storage):
    close = pd.Timestamp.now(tz="UTC").normalize()
    bars = make_ohlcv(80).assign(symbol="COIN")
    bars["timestamp"] = pd.date_range(end=close, periods=len(bars))
    BronzeLayer(storage).append(bars)
    rebuild(storage, "COIN")
    gold = GoldLayer(storage).read("COIN")
    assert gold.timestamp.max() == close
    validate_publication_input("COIN", gold, storage)


# Trong thân hàm có lời gọi run.assert_called_once_with trong khối xử lý.
def test_scheduled_inference_uses_eod_symbols(monkeypatch):
    from argparse import Namespace
    from app.services import universe_forecast
    from scripts import run_scheduled_job as scheduled

    monkeypatch.setenv("AUTO_REFRESH_SYMBOLS", " aapl, msft ")
    monkeypatch.setattr(scheduled, "_log_line", lambda line: None)
    run = Mock(return_value=universe_forecast.UniverseForecastSummary())
    monkeypatch.setattr(universe_forecast, "run_universe_forecast", run)
    scheduled.run_universe_forecast(Namespace(model="arima", no_train=True))
    run.assert_called_once_with(symbols=["AAPL", "MSFT"], model_name="arima", train=False)


# assert yêu cầu điều kiện not remote.exists('bronze', 'key') đúng để phép kiểm tra này đạt.
def test_minio_stat_and_partial_read_fail_closed(storage, monkeypatch):
    bronze = BronzeLayer(storage)
    bars = make_ohlcv(20)
    bronze.append(bars)
    manifests = storage.list_objects("bronze", "_manifests/")
    remote = MinioStorageBackend.__new__(MinioStorageBackend)
    remote.client = Mock()
    remote.client.stat_object.side_effect = TimeoutError("timed out")
    monkeypatch.setattr(storage, "exists", remote.exists)
    # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh StorageError.
    with pytest.raises(StorageError):
        bronze.append(bars.tail(5))
    assert storage.list_objects("bronze", "_manifests/") == manifests
    pd.testing.assert_series_equal(bronze.read("AAPL").close, bars.close)

    for code in ("NoSuchKey", "AccessDenied"):
        remote.client.stat_object.side_effect = S3Error(code, code, "key", "id", "host", None)
        if code == "NoSuchKey":
            assert not remote.exists("bronze", "key")
        else:
            with pytest.raises(StorageError):
                remote.exists("bronze", "key")

    # Biến bars giữ kết quả được chuyển về nơi gọi.
    def read(layer, key):
        if key == "lost":
            raise TimeoutError()
        return bars

    monkeypatch.setattr(remote, "read_parquet", read)
    with pytest.raises(StorageError, match="lost"):
        remote.read_partitions("gold", ["ok", "lost"])


# assert yêu cầu điều kiện add_market_asof_features(stock, bench).index_close.iloc[2] == 110.0 đúng để
# phép kiểm tra này đạt.
def test_benchmark_respects_market_hours_dst_and_explicit_release():
    stamps = pd.to_datetime(["2026-03-09", "2026-03-05", "2026-03-06"], utc=True)
    bench = pd.DataFrame({"timestamp": stamps, "close": [130., 100., 110.]})
    stock = pd.DataFrame({
        "symbol": ["FPT", "AAPL", "FPT", "FPT"],
        "timestamp": pd.to_datetime(["2026-03-09 08:00", "2026-03-06 00:00",
                                     "2026-03-09 08:00", "2026-03-05 03:00"], utc=True),
        "available_at": pd.to_datetime([None, None, "2026-03-09 20:00", None], utc=True),
        "return": 0.25,
    })
    result = add_market_asof_features(stock, bench)
    assert list(result.index_close[:3]) == [110., 110., 130.]
    assert pd.isna(result.index_close.iloc[-1])
    assert result.excess_return.iloc[0] == pytest.approx(.15)
    bench["available_at"] = pd.to_datetime(["2026-03-09 21:00", None, None], utc=True)
    assert add_market_asof_features(stock, bench).index_close.iloc[2] == 110.


# Bài kiểm thử yêu cầu result.index_close.iloc[1] bằng 130.0.
@pytest.mark.parametrize("stock_unit,bench_unit", [("us", "ns"), ("ns", "us")])
def test_market_asof_mixed_parquet_precision(stock_unit, bench_unit):
    release = pd.Timestamp("2026-03-09 20:00", tz="UTC")
    stock = pd.DataFrame({
        "timestamp": pd.DatetimeIndex([release - pd.Timedelta(microseconds=1), release]).as_unit(stock_unit),
    })
    bench = pd.DataFrame({
        "timestamp": pd.DatetimeIndex([release]).as_unit(bench_unit),
        "close": [130.0],
    })
    result = add_market_asof_features(stock, bench)
    assert pd.isna(result.index_close.iloc[0])
    assert result.index_close.iloc[1] == 130.0


# Bài kiểm thử yêu cầu _count_restated_rows(raw, raw.assign(volume=8336346)) bằng 1.
def test_recovery_compares_volume_on_exchange_day():
    from app.lakehouse.bronze import _count_restated_rows
    from app.lakehouse.session import canonicalize_daily_sessions

    raw = make_ohlcv(1).assign(
        symbol="BHP.AX", volume=8336347, timestamp=pd.Timestamp("2026-12-10 23:00Z")
    )
    daily, _ = canonicalize_daily_sessions(raw)
    assert daily.timestamp.iloc[0] == raw.timestamp.iloc[0]
    bronze, silver = Mock(), Mock()
    bronze.read_newest.return_value = raw
    silver.read_newest.return_value = raw.assign(timestamp=pd.Timestamp("2026-12-11 05:15Z"))
    assert not _silver_diverged_from_bronze("BHP.AX", bronze, silver)
    silver.read_newest.return_value["volume"] -= 1
    assert _silver_diverged_from_bronze("BHP.AX", bronze, silver)
    assert _count_restated_rows(raw, raw.assign(volume=8336346)) == 1


# Bài kiểm thử yêu cầu registry.load_registry_record('FPT', model)['status'] bằng 'ready'.
def test_legacy_market_features_require_retraining_outside_us(tmp_path, monkeypatch):
    from app.forecasting import model_registry as registry

    monkeypatch.setattr(registry, "model_directory", lambda symbol, model: tmp_path / symbol / model)
    model = "linear_regression"
    for symbol in ("FPT", "AAPL"):
        registry.save_registry_record(symbol, model, {"status": "ready", "features": ["market_return"]})
    assert registry.load_registry_record("AAPL", model)["status"] == "ready"
    assert registry.load_registry_record("FPT", model)["status"] == "blocked"
    registry.save_registry_record("FPT", model, {"status": "ready", "features": ["close", "volume"]})
    assert registry.load_registry_record("FPT", model)["status"] == "ready"


# assert yêu cầu điều kiện not _silver_diverged_from_bronze('AAPL', bronze, silver) đúng để phép kiểm tra
# này đạt.
def test_replay_and_failed_publication_across_month_boundary(storage, monkeypatch):
    bronze = BronzeLayer(storage)
    bars = make_ohlcv(23)
    january = bars[bars.timestamp.dt.month == 1]
    february = bars[bars.timestamp.dt.month == 2]
    first = bronze.append(january)
    assert first["run_id"] in first["manifest"]
    version = rebuild(storage, "AAPL")
    gold = GoldLayer(storage)
    original = gold.read("AAPL")
    assert original.attrs["data_version"] == version
    assert pd.isna(original.target_close_next.iloc[-1])

    feb = bronze.append(february, lineage={"run_id": "same-run"})
    other = bronze.append(february.assign(symbol="MSFT"), lineage={"run_id": "same-run"})
    assert feb["manifest"] != other["manifest"]
    for metadata in (first, feb, other):
        manifest = storage.read_json("bronze", metadata["manifest"])
        assert manifest["run_id"] == metadata["run_id"]
        assert len(manifest["partition_versions"]) == 1

    since = february.timestamp.min().date()
    with monkeypatch.context() as patch:
        write_json = storage.write_json

        # Chuyển kết quả của write_json về nơi gọi hàm.
        def fail_pointer(layer, key, data):
            if layer == "gold" and key.endswith("_published.json"):
                raise StorageError("failed pointer")
            return write_json(layer, key, data)

        patch.setattr(storage, "write_json", fail_pointer)
        with pytest.raises(StorageError, match="failed pointer"):
            rebuild(storage, "AAPL", since)
    assert gold.silver_changed("AAPL")
    assert gold.latest_timestamp("AAPL") == january.timestamp.max()
    assert gold.read_window("AAPL", since=since).empty
    pd.testing.assert_frame_equal(gold.read("AAPL"), original)

    current = rebuild(storage, "AAPL", since)
    assert not gold.silver_changed("AAPL")
    rebuilt = gold.read("AAPL")
    assert rebuilt.attrs["data_version"] == current != version
    assert rebuilt.target_close_next.iloc[len(january) - 1] == february.close.iloc[0]
    pd.testing.assert_frame_equal(gold.read_version("AAPL", version), original)
    inputs = storage.read_json("gold", f"_manifests/{current}/AAPL.json")["silver_inputs"]
    assert inputs["legacy_rows"] == 0
    sources = set()
    for key in inputs["versions"]:
        refs = storage.read_json("silver", key)["bronze_inputs"]
        assert refs["legacy_rows"] == 0
        sources.update(refs["versions"])
    archived = pd.concat([storage.read_parquet("bronze", key) for key in sources])
    pd.testing.assert_series_equal(archived.sort_values("timestamp").close.reset_index(drop=True), bars.close)

    corrected = february.copy()
    corrected["volume"] *= 2
    restated = bronze.append(corrected)
    assert restated["updated_records"] == len(february)
    partition = next(iter(restated["partition_versions"].values()))
    old_rows = storage.read_parquet("bronze", partition["previous"])
    assert old_rows.volume.iloc[-1] == february.volume.iloc[-1]
    assert gold.read_version("AAPL", current).volume.iloc[-1] == old_rows.volume.iloc[-1]
    silver = SilverLayer(storage)
    assert _silver_diverged_from_bronze("AAPL", bronze, silver)
    rebuild(storage, "AAPL")
    assert not _silver_diverged_from_bronze("AAPL", bronze, silver)
    validate_publication_input("AAPL", gold.read("AAPL"), storage)


# Bài kiểm thử yêu cầu summary.stored bằng 1.
def test_quality_blocks_bad_symbol_and_publishes_healthy_version(storage, monkeypatch, tmp_path):
    from app.database import session as database
    from app.forecasting import light_forecast
    from app.lakehouse import gold as gold_module
    from app.services import forecast_scoring, next_session_forecast as manual, universe_forecast as universe

    bars = make_ohlcv(20)
    bronze = BronzeLayer(storage)
    bronze.append(bars)
    rebuild(storage, "AAPL")
    bronze.append(bars.assign(symbol="MSFT"))
    healthy_version = rebuild(storage, "MSFT")

    key = storage.list_objects("silver", "symbol=AAPL/year=")[0]
    silver = storage.read_parquet("silver", key)
    silver.loc[0, "volume"] *= 2
    storage.write_parquet("silver", key, silver)
    gold = GoldLayer(storage)
    monkeypatch.setattr(gold_module, "GoldLayer", lambda: gold)
    monkeypatch.setattr(universe, "GoldLayer", lambda: gold)
    monkeypatch.setattr(manual, "has_trained_model", lambda *_: True)
    monkeypatch.setattr(universe, "_has_model", lambda *_: True)
    point = Mock(return_value={"available": True, "target_session": date(2099, 1, 5),
                               "predicted_close": 111., "reference_close": 110.,
                               "data_staleness_days": 0})
    monkeypatch.setattr(light_forecast, "next_point", point)
    monkeypatch.setattr(forecast_scoring, "score_all", lambda: {"scored": 0})
    engine = create_engine("sqlite:///" + (tmp_path / "ledger.sqlite").as_posix())
    Prediction.__table__.create(engine)
    PredictionRevision.__table__.create(engine)
    factory = sessionmaker(engine)
    for module in (manual, database):
        monkeypatch.setattr(module, "check_database_connection", lambda: True)
        monkeypatch.setattr(module, "get_session_factory", lambda: factory)
    blocked = manual.predict_and_store("AAPL", "arima")
    assert blocked["failed"] and not blocked["stored"] and "volume" in blocked["reason"]
    point.assert_not_called()
    assert manual.predict_and_store("MSFT", "arima")["stored"]
    summary = universe.run_universe_forecast(["AAPL", "MSFT"], model_name="linear_regression")
    assert len(summary.errors) == 1 and "volume" in summary.errors[0]
    assert summary.stored == 1
    with factory() as db:
        rows = db.scalars(select(Prediction)).all()
        assert {(r.model_name, r.symbol, r.data_version) for r in rows} == {
            ("arima", "MSFT", healthy_version), ("linear_regression", "MSFT", healthy_version)}
    engine.dispose()

    frame = gold.read("MSFT").copy()
    frame.loc[0, "high"] = 0
    # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh DataValidationError.
    with pytest.raises(DataValidationError, match="invalid gold OHLCV"):
        validate_publication_input("MSFT", frame, storage)
    frame = gold.read("MSFT").iloc[1:].copy()
    with pytest.raises(DataValidationError, match="session coverage"):
        validate_publication_input("MSFT", frame, storage)


# Bài kiểm thử yêu cầu scheduled.main([job]) bằng code.
@pytest.mark.parametrize(("job", "result", "code"), [
    ("quality-gate", {"verdict": "failed"}, 1),
    ("quality-gate", {"verdict": "unavailable"}, 1),
    ("quality-gate", {"verdict": "warning"}, 0),
    ("quality-gate", {"verdict": "passed"}, 0),
    ("eod", {"errors": ["storing MSFT failed"]}, 1),
    ("universe-forecast", {"forecast_failed": 2, "stored": 1, "errors": []}, 0),
    ("universe-forecast", {"forecast_failed": 2, "stored": 0, "errors": []}, 1),
    ("eod", {"skipped": True}, 1),
    ("walk-forward", {"reports": [{"errors": 1, "paired_windows": 1}]}, 1),
    ("walk-forward", {"reports": [{"errors": 0, "paired_windows": 0}]}, 1),
    ("walk-forward", {"reports": [{"errors": 0, "paired_windows": 8}]}, 0),
])
def test_scheduler_returns_actionable_exit_code(job, result, code, monkeypatch):
    from scripts import run_scheduled_job as scheduled

    monkeypatch.setattr("app.core.config.settings.storage_backend", "local")
    monkeypatch.setitem(scheduled.JOBS, job, lambda args: result)
    monkeypatch.setattr(scheduled, "setup_logging", lambda: None)
    monkeypatch.setattr(scheduled, "_log_line", lambda line: None)
    assert scheduled.main([job]) == code
