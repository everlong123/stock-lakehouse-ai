import numpy as np
import pytest

from app.features.feature_engineering import build_gold_features
from app.forecasting import path_replay as replay
from app.forecasting.uncertainty import build_scenario_paths
from tests.conftest import make_ohlcv


# Bài kiểm thử yêu cầu revised['actual'] khác first['actual'].
def test_replay_uses_only_matured_labels_and_scores_each_step(monkeypatch):
    gold = build_gold_features(make_ohlcv(240))
    gold.attrs["data_version"] = "snapshot-id"
    monkeypatch.setattr(replay.GoldLayer, "read_version", lambda self, symbol, version: gold)
    monkeypatch.setattr(replay, "_add_saved_paths", lambda *args: ({}, {}))
    monkeypatch.setattr(replay, "MAX_WINDOWS", 2)
    report = replay.path_replay("AAPL", "snapshot-id")
    first, second = report["windows"]
    assert first["dates"][-1] == second["origin"]
    assert report["data_version"] == "snapshot-id"
    assert report["latest"]["dates"][0][:10] > report["latest"]["origin"][:10]
    assert report["latest"]["dates"][0][:4] == "2024"
    assert len(first["paths"]["direct"]) == 5
    # Trong biểu thức tạo errors, w lần lượt nhận từng phần tử của (first, second).
    errors = [abs(w["actual"][-1] - w["paths"]["direct"][-1]) for w in (first, second)]
    assert report["scores"][0]["mae_by_step"][-1] == pytest.approx(np.mean(errors))

    # Revise closes strictly after the first origin. Only its realised outcomes can move.
    gold.loc[gold.index[-10:], "close"] *= 1.02
    revised = replay.path_replay("AAPL", "snapshot-id")["windows"][0]
    assert revised["paths"] == first["paths"]
    assert revised["actual"] != first["actual"]


# Bài kiểm thử yêu cầu build_scenario_paths(history, future) bằng [].
def test_scenarios_replay_consecutive_errors_without_changing_forecast():
    # Trong biểu thức tạo history, i lần lượt nhận từng phần tử của range(20).
    history = [{"timestamp": str(i), "reference_close": 100 + i, "actual": 101 + i,
                "predicted": 100 + i} for i in range(20)]
    future = [{"timestamp": str(i), "predicted": 120.0} for i in range(20, 25)]
    paths = build_scenario_paths(history, future)
    assert len(paths) == 3
    assert paths[0]["points"][-1]["predicted"] == pytest.approx(120 * 105 / 100)
    assert all(point["predicted"] == 120 for point in future)
    for point in history:
        point["reference_close"] = None
    assert build_scenario_paths(history, future) == []
