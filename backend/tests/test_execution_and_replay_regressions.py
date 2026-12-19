"""Regression coverage for execution timing, ARIMA orders, and replay references."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from app.backtesting.benchmark import run_buy_and_hold
from app.backtesting.walk_forward import WalkForwardValidator
from app.services import forecast_backfill, forecasting_service


def price_frame(rows=100):
    close = np.linspace(100., 200., rows)
    return pd.DataFrame({
        "symbol": "AAPL",
        "timestamp": pd.date_range("2025-01-01", periods=rows, freq="B", tz="UTC"),
        "open": close - 1., "close": close,
        "high": close + 1., "low": close - 2., "volume": 1_000_000.,
    })


@pytest.mark.parametrize("prior_decision,entry", [(False, 1), (True, 0)])
def test_benchmark_entry_is_explicit(prior_decision, entry):
    frame = price_frame(3)
    metrics, equity, _ = run_buy_and_hold(
        frame, transaction_fee=0., slippage=0., prior_decision=prior_decision,
    )
    assert metrics["final_capital"] == pytest.approx(
        10_000. * frame.close.iloc[-1] / frame.open.iloc[entry]
    )
    assert len(equity) == len(frame)
    assert metrics["number_of_trades"] == 1
    if not prior_decision:
        assert equity[0]["equity"] == 10_000.
        assert run_buy_and_hold(frame)[0] == run_buy_and_hold(frame, prior_decision=False)[0]


def test_prior_decision_can_trade_a_single_bar():
    frame = price_frame(1)
    assert run_buy_and_hold(frame) == ({}, [], [])
    metrics, equity, _ = run_buy_and_hold(frame, transaction_fee=0., slippage=0., prior_decision=True)
    assert metrics["final_capital"] == pytest.approx(10_000. * 100. / 99.)
    assert len(equity) == 1
    assert run_buy_and_hold(frame.iloc[:0], prior_decision=True) == ({}, [], [])


@pytest.mark.parametrize("fee,slippage", [(0., 0.), (.001, .0005)])
def test_walk_forward_benchmark_matches_warmup_buy_and_hold(monkeypatch, fee, slippage):
    from app.backtesting import walk_forward

    class AlwaysBuy:
        def __init__(self, parameters):
            pass

        def generate_signals(self, frame):
            return pd.Series(1., index=frame.index)

    monkeypatch.setitem(walk_forward.STRATEGY_MAP, "ma_crossover", AlwaysBuy)
    frame = price_frame()
    validator = WalkForwardValidator(
        train_period_days=60, test_period_days=30, step_days=30,
        min_train_bars=20, min_test_bars=10,
    )
    monkeypatch.setattr(validator, "_load_data", lambda *args: frame.copy())
    result = validator.run("AAPL", "ma_crossover", transaction_fee=fee, slippage=slippage)
    compared = [w for w in result["windows"] if w.get("test_excess_return") is not None]
    assert compared
    for window in compared:
        assert window["test_return"] == pytest.approx(window["test_benchmark_return"])
        assert window["test_excess_return"] == pytest.approx(0.)


@pytest.mark.parametrize("orders,expected", [
    ({"arima_p": 0, "arima_d": 0, "arima_q": 0}, (0, 0, 0)),
    ({}, (5, 1, 0)),
    ({"arima_p": None, "arima_d": None, "arima_q": None}, (5, 1, 0)),
    ({"arima_p": 2, "arima_d": 0, "arima_q": 3}, (2, 0, 3)),
    ({"arima_p": 0, "arima_d": None}, (0, 1, 0)),
])
def test_service_preserves_arima_zero_orders(monkeypatch, orders, expected):
    calls = []
    monkeypatch.setattr(forecasting_service, "train_model", lambda *args: calls.append(args) or {})
    result = forecasting_service.ForecastingService().train(
        {"symbol": "AAPL", "model_name": "arima", **orders}
    )
    assert result == {}
    assert calls == [("AAPL", "arima", 1, {"order": expected})]


def capture_backfill(monkeypatch, points):
    from app.forecasting import model_registry
    from app.lakehouse import gold
    from app.database.repositories import prediction_repository

    payloads, scores = [], []
    monkeypatch.setattr(model_registry, "load_evaluation_model", lambda *args: object())
    monkeypatch.setattr(forecast_backfill, "load_registry_record", lambda *args: {})
    monkeypatch.setattr(gold, "GoldLayer", lambda: SimpleNamespace(read=lambda symbol: price_frame()))
    monkeypatch.setattr(forecast_backfill, "holdout_history", lambda *args, **kwargs: points)
    monkeypatch.setattr(prediction_repository, "PredictionRepository", lambda session: SimpleNamespace(
        upsert=lambda payload: payloads.append(payload) or SimpleNamespace(source=forecast_backfill.BACKFILL_SOURCE),
        score=lambda payload: scores.append(payload),
    ))
    result = forecast_backfill.backfill_symbol("AAPL", db=object())
    assert result["stored"] == len(points)
    assert len(scores) == len(points)
    return payloads


def test_backfill_uses_producer_reference_before_filtering(monkeypatch):
    from app.forecasting.multistep import holdout_history

    class NextClose:
        def predict(self, frame):
            return frame.close.to_numpy() + 10.

    gold = pd.DataFrame({
        "symbol": "AAPL",
        "timestamp": pd.date_range("2026-01-05", periods=5, freq="B", tz="UTC"),
        "close": [10., 20., 30., 40., 50.], "return": [0., 1., np.nan, 1/3, .25],
    })
    points = holdout_history(NextClose(), gold, "linear_regression")
    assert [p["actual"] for p in points] == [20., 30., 50.]
    payloads = capture_backfill(monkeypatch, points)
    assert [p["reference_close"] for p in payloads] == [10., 20., 40.]
    assert [p["predicted_return"] for p in payloads] == pytest.approx([1., .5, .25])


@pytest.mark.parametrize("reference", [None, 0., -1., float("nan"), float("inf"), -float("inf"), "invalid", True])
def test_backfill_does_not_invent_missing_or_invalid_references(monkeypatch, reference):
    points = [
        {"timestamp": "2025-07-01T13:30Z", "actual": 100., "predicted": 101., "reference_close": 99.},
        {"timestamp": "2025-07-03T13:30Z", "actual": 105., "predicted": 106., "reference_close": reference},
        {"timestamp": "2025-07-04T13:30Z", "actual": 107., "predicted": 108.},
    ]
    payloads = capture_backfill(monkeypatch, points)
    for payload in payloads[1:]:
        assert payload["reference_close"] is None
        assert payload["predicted_return"] is None
