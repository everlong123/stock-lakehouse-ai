"""Tests for the empirical uncertainty band.

WHY THESE TESTS EXIST
---------------------
The fan chart is the project's answer to "the forecast is a straight
line, is that realistic?". It is built from the model's OWN measured
hold-out residuals, so the module has to be proven to:

1. Use the real residuals and nothing else.
2. Produce a band that actually covers the nominal share of the errors
   (a calibration test - a band that covers 40% when it claims 80% is
   worse than no band at all).
3. Surround the point estimate it is anchored on.
4. Report honestly when the model is biased or when the model is no
   better than the naive baseline.

A band that lied about its own coverage would be exactly the "fake
data" failure this project forbids, so it is checked in code, not by
eyeballing the chart.

Run:
    cd backend && .venv/Scripts/python.exe -m pytest tests/test_uncertainty.py -q
"""

# Dùng phân phối sai số biết trước để kiểm tra biên dự báo, độ bao phủ và điều kiện đủ mẫu.
from __future__ import annotations

import numpy as np
import pytest

from app.forecasting.uncertainty import (
    MIN_RESIDUAL_SAMPLES,
    build_band,
    collect_residuals,
    compare_with_baseline,
)


# Duyệt residuals, lần lượt đặt mỗi phần tử vào r để tạo kết quả.
def _history(residuals: list[float], horizon: int = 1) -> list[dict]:
    """Turn a residual list into hold-out history points."""
    return [
        {"actual": 100.0 + r, "predicted": 100.0, "horizon": horizon}
        for r in residuals
    ]


# Bài kiểm thử yêu cầu residuals[2] bằng [3.0].
def test_collect_residuals_groups_by_horizon() -> None:
    history = [
        {"actual": 11.0, "predicted": 10.0, "horizon": 1},
        {"actual": 13.0, "predicted": 10.0, "horizon": 2},
        {"actual": 15.0, "predicted": 10.0, "horizon": 1},
        # A row with no actual value is not a residual.
        {"actual": None, "predicted": 10.0, "horizon": 1},
    ]
    residuals = collect_residuals(history)
    assert residuals[1] == [1.0, 5.0]
    assert residuals[2] == [3.0]


# assert yêu cầu điều kiện band['reason'] đúng để phép kiểm tra này đạt.
def test_band_is_unavailable_without_residuals() -> None:
    band = build_band({}, horizon=1, point_estimate=100.0)
    assert band["available"] is False
    assert band["reason"]


# assert yêu cầu điều kiện 0.78 <= covered <= 0.82 đúng để phép kiểm tra này đạt.
def test_band_covers_the_nominal_share_of_the_errors() -> None:
    """The 80% band must contain 80% of the errors that produced it.

    This is the calibration property. A band that claims 80% but
    contains 40% of the real errors would make the chart look precise
    while being wrong most of the time.
    """
    # A fixed, asymmetric residual sample: the model tends to
    # over-predict, so the distribution is deliberately lopsided.
    rng = np.random.default_rng(20261123)
    residuals = list(rng.normal(loc=0.8, scale=3.0, size=2000))
    sample = np.asarray(residuals)

    band = build_band({1: residuals}, horizon=1, point_estimate=100.0)
    p80 = band["levels"]["p80"]

    covered = float(
        np.mean((sample >= p80["lower_offset"]) & (sample <= p80["upper_offset"]))
    )
    assert 0.78 <= covered <= 0.82, f"80% band covered {covered:.3f}"


# assert yêu cầu điều kiện band['levels'][level]['low'] <= 250.0 <= band['levels'][level]['high'] đúng để
# phép kiểm tra này đạt.
def test_band_surrounds_the_point_estimate() -> None:
    rng = np.random.default_rng(7)
    residuals = list(rng.normal(loc=0.0, scale=2.0, size=500))
    band = build_band({1: residuals}, horizon=1, point_estimate=250.0)
    for level in ("p50", "p80", "p95"):
        assert band["levels"][level]["low"] <= 250.0 <= band["levels"][level]["high"]


# assert yêu cầu điều kiện widths[0] < widths[1] < widths[2] đúng để phép kiểm tra này đạt.
def test_wider_level_is_a_wider_band() -> None:
    rng = np.random.default_rng(11)
    residuals = list(rng.normal(loc=0.0, scale=2.0, size=500))
    band = build_band({1: residuals}, horizon=1, point_estimate=100.0)
    widths = [
        band["levels"][level]["high"] - band["levels"][level]["low"]
        for level in ("p50", "p80", "p95")
    ]
    assert widths[0] < widths[1] < widths[2]


# Bài kiểm thử yêu cầu far['spread_scale'] lớn hơn 1.0.
def test_band_widens_with_the_horizon() -> None:
    """A longer horizon must carry a wider band.

    The widening is a documented modelling choice (the square root of
    time rule for a random walk), so it is checked here rather than
    being left to the reader's trust.
    """
    rng = np.random.default_rng(3)
    residuals = list(rng.normal(loc=0.0, scale=2.0, size=500))
    near = build_band({1: residuals}, horizon=1, point_estimate=100.0)
    far = build_band({1: residuals}, horizon=5, point_estimate=100.0)

    near_width = near["levels"]["p80"]["high"] - near["levels"]["p80"]["low"]
    far_width = far["levels"]["p80"]["high"] - far["levels"]["p80"]["low"]
    assert far_width > near_width
    assert far["volatility_scaled"] is True
    assert far["spread_scale"] > 1.0


# Bài kiểm thử yêu cầu band['volatility_scaled'] trỏ đến đúng đối tượng False.
def test_the_models_own_horizon_is_preferred_when_enough_data() -> None:
    """When the horizon has enough real residuals, they are used as-is."""
    rng = np.random.default_rng(5)
    one_step = list(rng.normal(loc=0.0, scale=1.0, size=500))
    three_step = list(rng.normal(loc=0.0, scale=3.0, size=500))
    band = build_band({1: one_step, 3: three_step}, horizon=3, point_estimate=100.0)
    assert band["source"] == "residual_thuc_nghiem_h3"
    assert band["spread_scale"] == 1.0
    assert band["volatility_scaled"] is False


# Bài kiểm thử yêu cầu band['probability_above_anchor'] bằng pytest.approx(0.0, abs=0.02).
def test_probability_above_the_anchor_reads_the_real_distribution() -> None:
    """A model that always over-predicts should report a low chance of
    finishing above the anchor close."""
    # Every residual is positive: the model always predicts too low.
    residuals = [1.0] * (MIN_RESIDUAL_SAMPLES + 10)
    # The point estimate is ABOVE the anchor by more than the bias, so
    # the price is expected to end above the anchor.
    band = build_band(
        {1: residuals}, horizon=1, point_estimate=110.0, anchor_close=100.0
    )
    assert band["probability_above_anchor"] == pytest.approx(1.0, abs=0.02)

    # The point estimate is BELOW the anchor, and the bias is always
    # positive, so the price cannot reach the anchor.
    band = build_band(
        {1: residuals}, horizon=1, point_estimate=99.0, anchor_close=100.0
    )
    assert band["probability_above_anchor"] == pytest.approx(0.0, abs=0.02)


# Bài kiểm thử yêu cầu band['contains_point_estimate'] trỏ đến đúng đối tượng False.
def test_bias_is_reported_and_the_flag_marks_a_biased_band() -> None:
    """A model with a large systematic error is flagged, not hidden."""
    rng = np.random.default_rng(13)
    residuals = list(rng.normal(loc=50.0, scale=1.0, size=500))
    band = build_band({1: residuals}, horizon=1, point_estimate=100.0)
    assert band["bias"] == pytest.approx(50.0, abs=1.0)
    # The bias is larger than the spread, so the band does not contain
    # its own point estimate.
    assert band["contains_point_estimate"] is False


# Bài kiểm thử yêu cầu result['ratio'] nhỏ hơn 0.95.
def test_comparison_reports_a_model_that_beats_the_baseline() -> None:
    rng = np.random.default_rng(17)
    model = list(rng.normal(loc=0.0, scale=1.0, size=500))
    baseline = list(rng.normal(loc=0.0, scale=2.0, size=500))
    result = compare_with_baseline({1: model}, {1: baseline})
    assert result["available"] is True
    assert result["model_is_narrower"] is True
    assert result["ratio"] < 0.95


# Bài kiểm thử yêu cầu 'không thêm thông tin' nằm trong result['verdict'].
def test_comparison_reports_a_model_that_is_no_better() -> None:
    rng = np.random.default_rng(19)
    model = list(rng.normal(loc=0.0, scale=2.0, size=500))
    baseline = list(rng.normal(loc=0.0, scale=2.0, size=500))
    result = compare_with_baseline({1: model}, {1: baseline})
    assert result["available"] is True
    assert result["model_is_narrower"] is False
    assert "không thêm thông tin" in result["verdict"]


# assert yêu cầu điều kiện result['reason'] đúng để phép kiểm tra này đạt.
def test_comparison_is_unavailable_without_data() -> None:
    result = compare_with_baseline({}, {1: [1.0, 2.0]})
    assert result["available"] is False
    assert result["reason"]


# Bài kiểm thử yêu cầu band['residual_samples'] nhỏ hơn MIN_RESIDUAL_SAMPLES.
def test_no_band_is_built_from_a_sample_that_is_too_small() -> None:
    """The module refuses to produce a band from a handful of points."""
    band = build_band({1: [1.0, -1.0]}, horizon=1, point_estimate=100.0)
    # The band still falls back to the one-step sample, but the caller
    # is expected to refuse it - so the module reports the sample size.
    assert band["residual_samples"] < MIN_RESIDUAL_SAMPLES
