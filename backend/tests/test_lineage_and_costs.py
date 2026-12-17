import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.backtesting.engine import BacktestEngine
from app.main import app


def test_round_trip_slippage_and_terminal_fill(monkeypatch):
    dates = pd.date_range("2025-01-01", periods=80, tz="UTC")
    frame = pd.DataFrame({"timestamp": dates, "close": range(101, 181), "open": range(100, 180)})
    engine = BacktestEngine()
    monkeypatch.setattr(engine, "_load_ohlcv", lambda *_: frame)
    result = engine.run("AAPL", "ma_crossover", slippage=0.001, transaction_fee=0.002)
    (trade,) = result["trades"]
    assert pd.Timestamp(trade["entry_signal"]) < pd.Timestamp(trade["entry_time"])
    assert trade["exit_signal"] is None and trade["exit_reason"] == "end_of_period"
    assert trade["exit_price"] == pytest.approx(180 * 0.999)
    assert result["gross_return"] > result["total_return"]
    assert result["total_fees"] == trade["fees"]
    assert result["cost_impact"] == pytest.approx(
        result["initial_capital"] * (result["gross_return"] - result["total_return"])
    )
    no_cost = engine.run("AAPL", "ma_crossover", slippage=0, transaction_fee=0)
    assert no_cost["total_return"] == pytest.approx(result["gross_return"])
    assert no_cost["cost_impact"] == 0


def test_invalid_version_and_request_trace():
    client = TestClient(app)
    ids = set()
    for params in [
        {"symbol": "../FPT"},
        {"symbol": "FPT", "version": "../v"},
        {"symbol": "FPT", "session": "2026-02-30"},
    ]:
        response = client.get("/api/v1/quality/session", params=params)
        assert response.status_code == 422
        assert response.json()["code"] == "INVALID_REQUEST"
        assert response.headers["X-Request-ID"] == response.json()["request_id"]
        assert response.headers["Server-Timing"].startswith("app;dur=")
        ids.add(response.headers["X-Request-ID"])
    assert len(ids) == 3


def test_unavailable_reason():
    from app.services.forecast_availability import publication_reason

    assert publication_reason("FPT", []) == "no_model"
    assert (
        publication_reason("FPT", [{"model_version": "abc", "status": "blocked"}])
        == "invalid_model"
    )


def test_published_inputs_require_exact_version():
    from types import SimpleNamespace

    from app.services.forecast_availability import published_inputs

    row = SimpleNamespace(model_name="lstm", model_version="old", input_data_end=None)
    registry = [
        dict(
            model_name="lstm",
            model_version="new",
            features=["close"],
            parameters={"sequence_length": 60},
        )
    ]
    assert published_inputs(row, registry)["input_features"] is None
    row.model_version = "new"
    assert published_inputs(row, registry) == {
        "input_features": ["close"],
        "input_data_end": None,
        "input_window": 60,
    }
