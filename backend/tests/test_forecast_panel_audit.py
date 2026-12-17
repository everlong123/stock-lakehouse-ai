from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
import torch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api.v1.endpoints import forecasting
from app.forecasting.global_lstm import FEATURES, Samples, forecast, train
from app.services import global_screen
from app.services.global_publication import score_due
from scripts.benchmark_forecast_panel import split_fold
from scripts.build_global_training_panel import snapshot_cutoff
from scripts.report_forecast_panel import paired_skill, sensitivity, summarize
from scripts.train_global_lstm import metrics


def panel(n=220):
    frame = pd.DataFrame({"session": pd.date_range("2025-01-01", periods=n).date,
                          "market": "US", "symbol": "AAPL", "close": np.arange(n) + 100.})
    frame["high"] = frame.close + 1
    frame["low"] = frame.close - 1
    frame[list(FEATURES)] = 0.
    return frame


def test_future_missing_price_only_excludes_affected_horizons():
    frame = panel()
    frame.loc[40, "close"] = np.nan
    samples = Samples(frame)
    assert 35 in samples.origins.end.values and 35 not in samples.meta.end.values
    assert torch.isfinite(samples.y[35, 0]).all()
    assert torch.isnan(samples.y[35, 1:]).all()
    assert 41 not in samples.origins.end.values
    with pytest.raises(ValueError, match="unique"):
        Samples(pd.concat([frame, frame.tail(1)]))


@pytest.fixture
def single_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


def test_snapshot_cutoff_rejects_ambiguous_and_future_times():
    assert snapshot_cutoff("2025-05-04T07:00:00+07:00") == pd.Timestamp("2025-05-04T00:00Z")
    for invalid in ("2025-05-04", "2099-01-01T00:00Z", "NaT"):
        with pytest.raises(ValueError):
            snapshot_cutoff(invalid)


def test_validation_and_test_are_purged_and_checkpoint_reproducible(single_thread):
    samples = Samples(panel())
    start = date(2025, 6, 22)
    prior, fit, val, test = split_fold(samples, start, start + timedelta(days=15))
    assert fit.label_end.max() < val.origin.min()
    assert prior.label_end.max() < test.origin.min()
    net = train(samples, fit.end.to_numpy(), 3, balanced=True, validation=val.end.to_numpy())
    assert net.best_epoch == 1 + np.argmin(net.history)
    replay = train(samples, fit.end.to_numpy(), net.best_epoch, balanced=True)
    for actual, expected in zip(net.parameters(), replay.parameters(), strict=True):
        torch.testing.assert_close(actual, expected)
    x, _ = samples.batch(test.end.to_numpy())
    out = forecast(net, x, test.close.to_numpy())
    assert (out["p10"] <= out["p50"]).all() and (out["p50"] <= out["p90"]).all()


def test_direction_flat_includes_both_boundaries():
    values = np.array([-.51, -.5, .5, .51])
    probabilities = np.eye(3)[[0, 1, 1, 2]]
    assert metrics(values, values, probabilities)["brier"] == 0.


def test_paired_blocks_preserve_known_relative_skill():
    data = pd.DataFrame({"origin": np.repeat(np.arange(70), 2), "error": [1., 3.] * 70})
    data["baseline"] = data.error * 2
    assert paired_skill(data, "error", "baseline", 10) == (.5, .5)
    assert paired_skill(data.head(4), "error", "baseline", 10) == (None, None)
    with pytest.raises(ValueError, match="Repeated"):
        summarize(data.assign(symbol="FPT", horizon=1))


def test_sensitivity_uses_matched_rows_without_mutating_raw_outcomes():
    frame = pd.DataFrame({"horizon": 1, "actual": [2., -50., 100., 874., np.nan],
                          "control": 0., "candidate": 1., "ridge": 2.})
    result = sensitivity(frame)
    assert result.excluded.tolist() == [3] * 3 + [2] * 3
    assert result.scored.tolist() == [1] * 3 + [2] * 3
    assert result.skill.iloc[:3].tolist() == [0., .5, 1.]
    assert frame.actual.max() == 874.


def test_next_session_routes_reject_wrong_horizon():
    app = FastAPI()
    app.include_router(forecasting.router)
    app.dependency_overrides[forecasting.get_db] = lambda: None
    client = TestClient(app)
    assert client.get("/forecast/next-session/AAPL?horizon=5").status_code == 422
    assert client.post("/forecast/next-session/AAPL/store?horizon=5").status_code == 422


def test_intervals_filter_invalid_rows_before_pagination(monkeypatch):
    engine = create_engine("sqlite://")
    table = global_screen.forecasts
    table.create(engine)
    monkeypatch.setattr(global_screen, "get_engine", lambda: engine)
    with engine.begin() as conn:
        for index, (actual, lo, hi) in enumerate([(98, 98, 102), (110, 95, 105), (100, 102, 90),
                                                   (100, None, None), (None, 95, 105)]):
            conn.execute(table.insert().values(symbol=f"S{index}", actual_close=actual,
                         reference_close=100, horizon=5, target=date(2025, 1, 9),
                         origin=date(2025, 1, 2), model_version="v1", inputs_manifest="m",
                         published_at=datetime(2025, 1, 2),
                         values_json={"market": "US", "price": 101, "p10": lo, "p90": hi}))
    for offset in (0, 2):
        result = global_screen.screen(5, limit=1, verification=True, offset=offset)
        assert result["summary"]["verified"] == 4
        assert result["interval"] == {"verified": 2, "target_dates": 1, "hits": 1,
                                      "coverage": .5, "mean_width_pct": 7.}
    assert global_screen.screen(1, verification=True)["interval"]["coverage"] is None
    engine.dispose()


def test_global_settlement_requires_original_price_scale_and_is_idempotent():
    engine = create_engine("sqlite://")
    table = global_screen.forecasts
    table.create(engine)
    start, end = date(2025, 1, 2), date(2025, 1, 3)
    with engine.begin() as conn:
        conn.execute(table.insert().values(symbol="AAPL", reference_close=100, horizon=1,
                     origin=start, target=end, model_version="v1", inputs_manifest="m",
                     published_at=datetime(2025, 1, 2), values_json={"price": 101}))
    panel = pd.DataFrame({"symbol": "AAPL", "session": [start, end], "close": [50., 51.]})
    args = ({"AAPL": "v2"}, end, pd.Timestamp("2025-01-04", tz="UTC"))
    assert score_due(engine, panel.tail(1), *args) == 0
    assert score_due(engine, panel, *args) == 0
    panel["close"] *= 2
    assert score_due(engine, panel, *args) == 1
    assert score_due(engine, panel, *args) == 0
    engine.dispose()
