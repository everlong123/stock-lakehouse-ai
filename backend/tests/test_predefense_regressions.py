"""Cross-layer regressions for the December pre-defense audit. No live providers."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import get_indicator_service, get_market_service
from app.api.v1.endpoints import indicators, market, stocks
from app.core import quality_gate
from app.core.exceptions import NotFoundError
from app.features.feature_engineering import build_gold_features
from app.forecasting import light_forecast, sessions
from app.forecasting.multistep import forecast_ahead
from app.indicators.rsi import rsi
from app.lakehouse.session import slice_window
from app.services import market_service as prices, session_trace
from app.services.indicator_service import IndicatorService
from tests.conftest import make_ohlcv


@pytest.fixture
def api(monkeypatch):
    app = FastAPI()
    for router in (stocks.router, indicators.router, market.router):
        app.include_router(router)
    history = make_ohlcv(80)
    history["timestamp"] = pd.bdate_range(end="2026-12-16", periods=80, tz="UTC") + pd.Timedelta(hours=14, minutes=30)
    history.attrs["data_version"] = "dec16"
    monkeypatch.setattr(prices, "_load_symbol_frame_window", lambda *a, **kw: (history, "gold"))
    app.dependency_overrides[get_market_service] = prices.MarketService
    app.dependency_overrides[get_indicator_service] = IndicatorService
    with TestClient(app) as client:
        yield client, history


def test_publication_returns_exchange_session_only_when_known():
    from app.services.forecast_availability import published_inputs

    row = SimpleNamespace(model_name="lstm", model_version=None, symbol="AAPL", input_data_end=None)
    assert "input_session" not in published_inputs(row, [])
    row.input_data_end = datetime(2026, 12, 16, 14, 30, tzinfo=UTC)
    assert published_inputs(row, [])["input_session"] == "2026-12-16"


def test_standalone_archive_includes_only_committed_versions_for_symbol(monkeypatch):
    monkeypatch.setattr(session_trace.catalog, "enabled", lambda: False)
    layer = Mock(snapshot=None)
    layer._published.return_value = {"version": "v4"}
    layer.storage.list_objects.return_value = [
        r"D:\gold\_committed\v3\AAPL.json", "_committed/v2/AAPL.json",
        "_committed/v1/MSFT.json", "_manifests/v5/AAPL.json",
    ]
    info = session_trace.history("AAPL", layer)
    assert [v["version"] for v in info["versions"]] == ["v4", "v3", "v2"]


def test_cache_tracks_publication_changes_even_before_expiry(monkeypatch):
    from app.lakehouse import catalog

    pointer = {"version": "dec16"}
    monkeypatch.setattr(catalog, "enabled", lambda: False)
    monkeypatch.setattr(prices, "GoldLayer", lambda: SimpleNamespace(_published=lambda symbol: pointer))
    monkeypatch.setattr(prices, "_cache_store", {})
    frame = make_ohlcv(4)
    frame.attrs["data_version"] = "dec16"
    prices._cache_put("AAPL", frame, "gold")
    assert prices._cache_get("AAPL")[0] is frame
    pointer["version"] = "dec18"
    assert prices._cache_get("AAPL") is None
    prices._cache_put("AAPL", frame, "silver")
    assert prices._cache_get("AAPL") is None


def test_date_boundaries_csv_and_json_agree(api):
    client, history = api
    params = {"start": "2026-12-16", "end": "2026-12-16"}
    data = client.get("/stocks/AAPL", params=params).json()["data"]
    assert data["count"] == 1 and data["latest"]["change_pct"] is None
    assert data["latest"]["data_version"] == "dec16"
    assert len(client.get("/stocks/AAPL/csv", params=params).text.splitlines()) == 2
    window = client.get("/stocks/AAPL?start=2026-12-15&end=2026-12-16").json()["data"]
    assert window["count"] == 2
    assert window["latest"]["change_pct"] == pytest.approx(history.close.pct_change().iloc[-1])
    for path in ("/stocks/AAPL", "/stocks/AAPL/csv"):
        assert client.get(path + "?start=2026-12-16&end=2026-12-15").status_code == 422
        assert client.get(path + "?end=2026-02-30").status_code == 422


@pytest.mark.parametrize("symbol,day,hours,utc_hour", [
    ("AAPL", "2026-03-08", 23, 5), ("AAPL", "2026-11-01", 25, 4),
    ("FPT", "2026-12-16", 24, 17), ("BHP.AX", "2026-12-16", 24, 13),
])
def test_dates_are_exchange_local_but_explicit_midnight_is_exact(symbol, day, hours, utc_hour):
    first, last = stocks._history_bounds(symbol, day, day)
    assert first.hour == utc_hour and (last - first).total_seconds() == pytest.approx(3600 * hours)
    midnight = stocks._history_bounds(symbol, None, day + "T00:00:00Z")[1]
    assert midnight == datetime.fromisoformat(day).replace(tzinfo=UTC)


@pytest.mark.parametrize("prev,expected", [(0, None), (float("nan"), None), (101, 0.0)])
def test_unknown_reference_and_flat_session_are_distinct(prev, expected):
    history = make_ohlcv(2).assign(close=[prev, 101])
    assert prices.MarketService().latest_from_frame("AAPL", history)["change_pct"] == expected


@pytest.mark.parametrize("day,now,missing", [
    ("16", "17 21:14", 0), ("16", "17 21:15", 1), ("16", "19 23:00", 2),
    ("18", "20 23:00", 0), ("24", "27 23:00", 0), ("02", "16 23:00", 10),
])
def test_completed_sessions_respect_holidays_and_cutoffs(day, now, missing):
    frame = make_ohlcv(1).assign(timestamp=pd.Timestamp(f"2026-12-{day} 14:30Z"))
    status = prices.quote_freshness("AAPL", frame, pd.Timestamp(f"2026-12-{now}Z"))
    assert status["missing_sessions"] == missing
    assert status["data_status"] == ("stale" if missing else "recent")


@pytest.mark.parametrize("gold_mode", ["versioned", "legacy", "pinned", "absent"])
def test_range_cannot_choose_a_different_serving_layer(monkeypatch, gold_mode):
    bars = make_ohlcv(3).assign(timestamp=pd.date_range("2026-12-16 14:30Z", periods=3))
    gold = bars.iloc[:0 if gold_mode == "absent" else 1].copy()
    if gold_mode == "versioned":
        gold.attrs["data_version"] = "old"
    def layer(rows, snapshot=None):
        return SimpleNamespace(snapshot=snapshot, read_window=lambda symbol, since, until: slice_window(rows, since, until),
                               read_newest=lambda symbol: rows.tail(1))
    monkeypatch.setattr(prices, "_cache_get", lambda symbol: None)
    monkeypatch.setattr(prices, "GoldLayer", lambda: layer(gold, "pin" if gold_mode == "pinned" else None))
    monkeypatch.setattr(prices, "SilverLayer", lambda: layer(bars))
    monkeypatch.setattr(prices, "BronzeLayer", lambda: layer(bars))
    service = prices.MarketService()
    wide = service.get_history("AAPL", datetime(2026, 12, 16), datetime(2026, 12, 19))
    if gold_mode == "absent":
        narrow = service.get_history("AAPL", datetime(2026, 12, 17), datetime(2026, 12, 19))
        assert narrow.layer.eq("silver").all() and list(narrow.close) == list(wide.close.tail(2))
    else:
        assert len(wide) == 1 and wide.layer.iat[0] == "gold"
        with pytest.raises(NotFoundError):
            service.get_history("AAPL", datetime(2026, 12, 17), datetime(2026, 12, 19))


@pytest.mark.parametrize("period", [1, 7, 14, 21])
def test_indicator_schema_and_values_follow_period(api, period):
    client, history = api
    response = client.get(f"/stocks/AAPL/indicators?rsi_period={period}&bb_window=2")
    data = response.json()["data"]
    assert data["rsi_period"] == period and data["latest_session"] == "2026-12-16"
    for item in (data["latest"], data["series"][-1]):
        assert item[f"rsi_{period}"] == pytest.approx(rsi(history.close, period).iloc[-1])
        assert ("rsi_14" in item) == (period == 14)
        assert item["bb_lower"] <= item["bb_middle"] <= item["bb_upper"]


@pytest.mark.parametrize("param", ["rsi_period=0", "rsi_period=5001", "bb_window=-1", "bb_window=1",
                                   "bb_std=-2", "bb_std=0", "bb_std=nan", "bb_std=inf"])
def test_invalid_periods_do_not_reach_calculation(api, param):
    assert api[0].get("/stocks/AAPL/indicators?" + param).status_code == 422


def test_sector_route_and_index_history(api, monkeypatch):
    provider = Mock()
    frame = pd.DataFrame({"timestamp": pd.bdate_range("2024-01-01", periods=365, tz="UTC"),
                          "close": range(365), "change": float("nan")}).iloc[::-1]
    provider.get_sector_performance.return_value = pd.DataFrame({"sector": ["IT"]})
    provider.get_index_data.return_value = frame
    provider.get_all_indices.return_value = {"Dow": frame}
    provider.get_index_summary.return_value = {"close": 364}
    provider.get_marketBreadth.return_value = {"advances": 1}
    monkeypatch.setattr("app.data_sources.market_index_provider.MarketIndexProvider", lambda: provider)
    client = api[0]
    url = "/market/indices"
    assert client.get(url + "/sectors").json() == [{"sector": "IT"}]
    provider.get_sector_performance.assert_called_once_with()
    provider.get_index_data.assert_not_called()
    one = client.get(url + "/dji?lookback_days=1").json()
    provider.get_index_data.assert_called_once_with("DJI")
    all_rows = client.get(url + "/DJI?lookback_days=365").json()
    assert len(all_rows) == 365 and one == all_rows[-1:] and one[0]["close"] == 364
    assert all_rows[0]["close"] == 0 and all_rows[0]["change"] is None
    assert client.get(url).json()["Dow"] == all_rows
    assert client.get(url + "/DJI/summary").json() == {"close": 364}
    assert client.get(url + "/DJI/breadth").json() == {"advances": 1}
    provider.get_index_data.return_value = pd.DataFrame()
    assert client.get(url + "/DJI").json() == []


@pytest.mark.parametrize("model_name", ["linear_regression", "arima"])
def test_first_target_is_bound_to_observation_and_must_still_be_future(monkeypatch, model_name):
    frame = make_ohlcv(220)
    frame["timestamp"] = pd.bdate_range(end="2026-12-16", periods=220, tz="UTC") + pd.Timedelta(hours=14, minutes=30)
    gold = build_gold_features(frame)
    model = SimpleNamespace(predict=lambda x: [100.] * len(x) if isinstance(x, list) else x.close.to_numpy())
    monkeypatch.setattr(light_forecast, "load_model", lambda *args: model)
    monkeypatch.setattr(light_forecast, "load_registry_record", lambda *args: {})
    monkeypatch.setattr(sessions, "_now", lambda: datetime(2026, 12, 17, 14, 29, tzinfo=UTC))
    points = light_forecast.future_series("AAPL", model_name, gold, 5)
    assert [p["timestamp"][:10] for p in points] == [f"2026-12-{d}" for d in (17, 18, 21, 22, 23)]
    monkeypatch.setattr(sessions, "_now", lambda: datetime(2026, 12, 17, 14, 30, tzinfo=UTC))
    with pytest.raises(light_forecast.StaleForecastInput):
        light_forecast.future_series("AAPL", model_name, gold, 5)
    monkeypatch.setattr(sessions, "_now", lambda: datetime(2026, 12, 19, 23, tzinfo=UTC))
    assert light_forecast.next_point("AAPL", model_name, gold)["reason_code"] == "stale_input"
    assert forecast_ahead(model, gold, "linear_regression", 1)[0]["timestamp"] == points[0]["timestamp"]


def test_mismatch_examples_keep_source_values_and_failures_separate(monkeypatch):
    provider = Mock()
    def daily(symbol, interval):
        if symbol in {"HNG", "IDC"}:
            raise OSError("unavailable")
        return pd.DataFrame({"timestamp": ["2026-12-16T14:30Z"], "symbol": symbol, "close": 31.0})
    provider.get_historical_data.side_effect = daily
    monkeypatch.setattr("app.data_sources.factory.get_data_provider", lambda name: provider)
    monkeypatch.setattr(quality_gate, "_stored_bars", lambda symbol, *args: {
        "2026-12-16": {"close": 32.0 if symbol == "PARA" else 31.0}
    })
    result, _ = quality_gate.check_against_provider(["PARA", "HNG", "IDC", "AAPL"], storage=object())
    assert result.status == "failed"
    assert result.details["unverified_symbols"] == ["HNG", "IDC"]
    assert result.details["mismatched_symbols"] == ["PARA"]
    assert result.details["mismatch_samples"] == [dict(symbol="PARA", session="2026-12-16",
                                                      silver_close=32, provider_close=31, currency="USD")]


def test_legacy_bar_requires_a_matching_receipt_and_manifest():
    store = Mock()
    frame = make_ohlcv(1).assign(silver_manifest="s1", bronze_version="b1")
    row = frame.iloc[0]
    store.read_prefix_window.return_value = frame
    store.read_json.return_value = {"bronze_inputs": {"versions": ["b1"]}}
    store.read_parquet.return_value = frame
    manifest = {"silver_inputs": {"versions": ["s1"]}}
    args = (store, manifest, "AAPL", row.timestamp.date(), row)
    result = session_trace.upstream(*args)
    assert result["matched_legacy"] and result["bronze"]["partition"] == "b1"
    store.read_prefix_window.return_value = frame.assign(ingestion_time=pd.NaT)
    assert session_trace.upstream(*args) == {"lineage_reason": "legacy_input_mismatch"}
    store.read_prefix_window.return_value = frame.iloc[:0]
    assert session_trace.upstream(*args) == {"lineage_reason": "legacy_session_not_unique"}
