from datetime import date, datetime
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api.v1.endpoints import forecasting, global_forecasts
from app.services import global_screen


# Bài kiểm thử yêu cầu len(calls) bằng 1.
def test_training_is_operator_only(monkeypatch):
    app = FastAPI()
    app.include_router(forecasting.router)
    app.dependency_overrides[forecasting.get_db] = lambda: None
    calls = []
    app.dependency_overrides[forecasting.get_forecasting_service] = lambda: SimpleNamespace(
        train=lambda data, db: calls.append(data))
    client = TestClient(app)
    payload = {"symbol": "AAPL", "model_name": "linear_regression", "horizon": 1}
    for secret, header in [("", "test"), ("test", ""), ("test", "wrong"), ("test", "test")]:
        monkeypatch.setattr(forecasting.settings, "forecast_train_token", secret)
        response = client.post("/forecast/train", json=payload, headers={"X-Anchor-Train": header})
        assert response.status_code == (200 if header == secret else 403)
    assert len(calls) == 1


# Bài kiểm thử yêu cầu client.get(url, params={'limit': 5000}).status_code bằng 422.
def test_screen_uses_one_requested_session_and_does_not_fill_gaps(monkeypatch):
    dates = ["2026-12-15", "2026-12-16"]
    # Trong biểu thức tạo keys, day lần lượt nhận từng phần tử của dates.
    keys = [f"_universe/session={day}/v1/manifest.json" for day in dates]
    # Kết quả là từ điển với các khóa như session, features, schema_version, snapshot_utc.
    def manifest(_, key):
        day = dates[keys.index(key)]
        return {"session": day, "features": day, "schema_version": 4, "snapshot_utc": day}
    # Biến frame giữ kết quả được chuyển về nơi gọi.
    def panel(_, day):
        n = 45 if day == dates[0] else 2
        frame = pd.DataFrame({"symbol": [f"S{i}" for i in range(n)], "session": day, "close": 20})
        for field in ("market", "sector", "return_1", "market_return", "sector_return", "sector_count",
                      "relative_volume", "sector_observed_at", "advance_share", "market_count",
                      "relative_return", "chaikin_money_flow_20"):
            frame[field] = None
        return frame
    store = SimpleNamespace(list_objects=lambda *_: keys, read_json=manifest, read_parquet=panel)
    monkeypatch.setattr(global_screen, "get_storage_backend", lambda: store)
    app = FastAPI()
    app.include_router(global_forecasts.router)
    client = TestClient(app)
    url = "/global-forecasts/context"
    current = client.get(url).json()
    assert current["sessions"] == dates[::-1]
    assert current["count"] == 2
    assert client.get(url, params={"symbol": "S42"}).json()["rows"] == []
    older = client.get(url, params={"session": dates[0]}).json()
    assert len(older["rows"]) == 45
    assert all(row["session"] == dates[0] and row["close"] == 20 for row in older["rows"])
    assert client.get(url, params={"session": "2026-12-14"}).json()["rows"] == []
    assert client.get(url, params={"limit": 5000}).status_code == 422


# assert yêu cầu điều kiện all((row['n'] == 2 and row['mae_pct'] == 2 for row in rows)) đúng để phép kiểm
# tra này đạt.
def test_ledger_same_sample_before_pagination(monkeypatch):
    engine = create_engine("sqlite://")
    table = global_screen.forecasts
    table.create(engine)
    monkeypatch.setattr(global_screen, "get_engine", lambda: engine)
    with engine.begin() as conn:
        for symbol, actual, market, ref in [("AAPL", 104, "US", 100), ("MSFT", 98, "US", 100),
                                             ("AMD", None, "US", 100), ("FPT", 140, "VN", 100),
                                             ("X", 150, "US", 0)]:
            conn.execute(table.insert().values(symbol=symbol, actual_close=actual, reference_close=ref,
                         horizon=1, target=date(2024, 1, 3), origin=date(2024, 1, 2),
                         model_version="v1", inputs_manifest="m", published_at=datetime(2024, 1, 2),
                         values_json={"market": market, "price": 101}))
    for offset in (0, 1):
        result = global_screen.screen(1, verification=True, market="US", limit=1, offset=offset)
        assert result["count"] == 4
        assert len(result["rows"]) == 1
        assert result["summary"] == {"verified": 2, "target_dates": 1, "mae_pct": pytest.approx(3),
                                     "baseline_mae_pct": pytest.approx(3)}
    assert global_screen.screen(1, verification=True, symbol="AAPL")["summary"]["baseline_mae_pct"] == 4
    assert global_screen.screen(5, verification=True)["summary"]["mae_pct"] is None
    assert global_screen.quality(1)["rows"] == []
    with engine.begin() as conn:
        for symbol in ("MSFT", "AAPL"):
            conn.execute(table.insert().values(symbol=symbol, actual_close=104, reference_close=100,
                         horizon=1, target=date(2024, 1, 4), origin=date(2024, 1, 3),
                         model_version="v1", inputs_manifest="m", published_at=datetime(2024, 1, 3),
                         values_json={"market": "US", "price": 103}))
    rows = global_screen.quality(1)["rows"]
    assert {row["symbol"] for row in rows} == {"MSFT", "AAPL"}
    assert all(row["n"] == 2 and row["mae_pct"] == 2 for row in rows)


# Bài kiểm thử yêu cầu comparison['comparison_points'] bằng 30.
def test_agent_only_compares_matching_holdouts(monkeypatch):
    from app.agent.tools import stock_tools

    result = {"models": [{"model_name": "arima", "mae": 1.5}], "note": "test",
              "comparison_scope": "individual_splits", "comparison_points": 0}
    monkeypatch.setattr(stock_tools.ForecastingService, "compare", lambda self, symbol: result)
    assert stock_tools.compare_models("AAPL")["models"] == []
    result.update(comparison_scope="common_target_sessions", comparison_points=30, baseline={"mae": 1.3})
    comparison = stock_tools.compare_models("AAPL")
    assert comparison["baseline_mae"] == 1.3
    assert comparison["models"][0]["mae"] == 1.5
    assert comparison["comparison_points"] == 30
