"""Uncertainty quantification for price forecasts - the fan chart.

WHY THIS MODULE EXISTS
----------------------
The manual forecast tool produced a straight line for all three models.
Measured on real data, that line is the honest output of a model whose
skill against the naive "tomorrow = today" forecast is near zero: the
price level of a liquid stock is close to a random walk, and the
conditional mean of a random walk is a flat line.

But a flat point forecast is a bad PRODUCT even when it is an honest
MODEL. It answers "where will the price be" with false precision. What
a risk-aware user actually needs is:

    "given this forecast, how wide is the range of outcomes, and how
     likely is each side of it?"

That is an uncertainty statement, and it is computable from the real
residual history of the model on real hold-out rows. No simulation of
"what if the market had been different" is needed, and no synthetic
price path is invented: the band comes from the model's OWN measured
errors.

WHAT IS COMPUTED
----------------
1. **Empirical residual quantiles.** For each horizon step h, collect
   the model's real hold-out errors e_h = actual - predicted at that
   horizon. The band is the empirical quantile of those errors, which
   makes it a genuine prediction interval rather than a Gaussian
   assumption.

2. **Volatility widening with horizon.** Error spread grows with the
   square root of time for a random walk. The measured quantiles are
   rescaled so the band widens correctly, and the widening factor is
   REPORTED so the reader can see it is a modelling choice.

3. **Directional probabilities.** From the same empirical distribution,
   the probability that the price ends above the anchor close.

4. **Skill against the naive baseline.** The band's width is compared
   against the naive forecast's error spread. A model whose band is
   not narrower than the naive band has added nothing.

WHY SQUARED-ERROR RESIDUALS ARE NOT ENOUGH
-------------------------------------------
A single MAE cannot say "the price will be between X and Y", because
the error distribution is not symmetric in general. The empirical
quantile of the real residuals is the honest way to get a range.

WHY THE BAND IS ANCHORED ON THE FORECAST, NOT ON THE LAST CLOSE
----------------------------------------------------------------
The band describes the UNCERTAINTY AROUND THE FORECAST. So its edges
are the point estimate plus the measured residual quantiles:

    low  = predicted + quantile((1 - level) / 2)
    high = predicted + quantile((1 + level) / 2)

Anchoring on the last close instead would draw a band that ignores
the model's own forecast, and a flat model would then show a band
drifting away from its own line - which reads as "the model expects a
trend" when in fact it expects nothing.

The probability of finishing above the anchor close is computed
separately, because that question is about the PRICE, not about the
error: it needs the offset between the anchor close and the point
estimate, which only the caller knows.

Run:
    cd backend && .venv/Scripts/python.exe -c "from app.forecasting.uncertainty import *"
"""

from __future__ import annotations

from typing import Any

import numpy as np

# Quantile levels reported to the client. 50% is the central half of the
# outcomes, 80% is the conventional "most likely" range, 95% is the tail
# range. Each is a CENTRAL interval, so the band is symmetric in
# probability even though the residual distribution is not symmetric in
# shape - which is exactly why the two edges come from their own
# empirical quantiles.
DEFAULT_LEVELS: tuple[float, ...] = (0.50, 0.80, 0.95)

# How far the horizon's error spread is allowed to shrink/grow relative
# to the one-step error, before volatility scaling is applied. This is a
# DOCUMENTED modelling choice, not a measurement - and it is reported
# to the client as `volatility_scaled`.
_MIN_HORIZON_SPREAD = 0.60
_MAX_HORIZON_SPREAD = 3.00

# The smallest number of residuals that makes a quantile worth showing.
# Below this the "band" would be an artefact of two or three outliers.
MIN_RESIDUAL_SAMPLES = 20


# Biến paths giữ kết quả được chuyển về nơi gọi.
def build_scenario_paths(
    history: list[dict[str, Any]],
    future: list[dict[str, Any]],
    path_count: int = 3,
) -> list[dict[str, Any]]:
    """Replay contiguous blocks of one-step relative errors around the mean path."""
    length = len(future)
    if length < 2 or len(history) < max(MIN_RESIDUAL_SAMPLES, length) or path_count < 1:
        return []

    # Preserve serial dependence. A missing hold-out prediction breaks a block.
    blocks = []
    for start in range(len(history) - length + 1):
        block = history[start:start + length]
        actual = np.asarray([p.get("actual") for p in block], dtype=float)
        mean = np.asarray([p.get("predicted") for p in block], dtype=float)
        previous = np.asarray([p.get("reference_close") for p in block[1:]], dtype=float)
        if not np.isfinite([actual, mean]).all() or np.any(actual <= 0) or np.any(mean <= 0):
            continue
        if not np.array_equal(previous, actual[:-1]):
            continue
        blocks.append((block[0]["timestamp"], block[-1]["timestamp"], actual / mean))

    paths = []
    for start in np.linspace(0, len(blocks) - 1, min(path_count, len(blocks)), dtype=int):
        first, last, ratios = blocks[start]
        prices = np.asarray([p["predicted"] for p in future]) * np.cumprod(ratios)
        if not np.isfinite(prices).all() or np.any(prices <= 0):
            continue
        paths.append({
            "name": f"scenario_{len(paths) + 1}",
            "label": f"Sai số từ {str(first)[:10]}",
            "source": "holdout_residual_replay",
            "source_start": first,
            "source_end": last,
            "points": [{"timestamp": p["timestamp"], "predicted": float(price)}
                       for p, price in zip(future, prices)],
        })
    return paths


# Tập hợp chênh lệch giữa dự báo và quan sát dùng để ước lượng độ phân tán.
def collect_residuals(history: list[dict[str, Any]]) -> dict[int, list[float]]:
    """Group the model's real hold-out errors by forecast horizon.

    Args:
        history: Hold-out points. Each point carries `actual`,
            `predicted` and optionally `horizon` (how many sessions
            ahead the prediction was made).

    Returns:
        Mapping of horizon -> list of real residuals. Horizons with no
        observations are simply absent.
    """
    residuals: dict[int, list[float]] = {}
    for point in history:
        actual = point.get("actual")
        predicted = point.get("predicted")
        if actual is None or predicted is None:
            continue
        if not np.isfinite(actual) or not np.isfinite(predicted):
            continue
        horizon = int(point.get("horizon") or 1)
        residuals.setdefault(horizon, []).append(float(actual) - float(predicted))
    return residuals


# Lấy các phân vị của sai số để làm biên của từng mức khoảng dự báo.
def _quantiles(samples: np.ndarray, levels: tuple[float, ...]) -> dict[float, float]:
    """The central interval of each level, from the empirical sample.

    A level L is the CENTRAL L fraction of the distribution, so its
    edges are the (1 - L) / 2 and (1 + L) / 2 quantiles. Taking the
    median alone for L = 0.5 would collapse the band to a line, which
    would defeat the purpose of drawing a band at all.
    """
    if samples.size == 0:
        return {}
    out: dict[float, float] = {}
    for level in levels:
        tail = (1.0 - level) / 2.0
        out[level] = (
            float(np.quantile(samples, tail)),
            float(np.quantile(samples, 1.0 - tail)),
        )
    return out


# Đặt các biên bất định quanh từng điểm dự báo.
def build_band(
    residuals_by_horizon: dict[int, list[float]],
    horizon: int,
    point_estimate: float,
    anchor_close: float | None = None,
    levels: tuple[float, ...] = DEFAULT_LEVELS,
) -> dict[str, Any]:
    """Build the uncertainty band around one forecast point.

    The band is anchored on the model's point estimate for this horizon
    and widened by the measured error quantiles at the matching horizon.

    Args:
        residuals_by_horizon: Real hold-out residuals keyed by horizon.
        horizon: The forecast horizon being described (in sessions).
        point_estimate: The model's forecast for this horizon.
        anchor_close: The last observed close, used to work out how
            likely the price is to end above it. Optional.
        levels: Quantile levels to report.

    Returns:
        A dict describing the band, including the honest note about
        whether any real residual evidence existed.
    """
    one_step = np.asarray(residuals_by_horizon.get(1, []), dtype=float)
    if one_step.size == 0:
        return {
            "available": False,
            "reason": "Không có sai số thực nghiệm nào trên tập hold-out để dựng dải bất định.",
            "levels": {},
        }

    # The horizon's own residuals, when they exist, are used directly.
    own = np.asarray(residuals_by_horizon.get(horizon, []), dtype=float)
    if own.size >= MIN_RESIDUAL_SAMPLES:
        spread_scale = 1.0
        source = f"residual_thuc_nghiem_h{horizon}"
        sample = own
    else:
        # Otherwise scale the one-step spread by the square root of
        # time, which is the random-walk rule, then clamp it.
        target = float(np.sqrt(max(horizon, 1)))
        spread_scale = float(np.clip(target, _MIN_HORIZON_SPREAD, _MAX_HORIZON_SPREAD))
        source = f"residual_h1_quan_bo_voi_sqrt_h{horizon}"
        sample = one_step

    edges = _quantiles(sample, levels)
    if not edges:
        return {
            "available": False,
            "reason": "Sai số thực nghiệm không đủ để tính phân vị.",
            "levels": {},
        }

    band_levels: dict[str, dict[str, float]] = {}
    # items() lấy từng cặp khóa và giá trị của edges để gán vào (level, (lower_q, upper_q)).
    for level, (lower_q, upper_q) in edges.items():
        lower_offset = lower_q * spread_scale
        upper_offset = upper_q * spread_scale
        band_levels[f"p{int(level * 100)}"] = {
            # The offsets are relative to the POINT ESTIMATE, so the
            # client can place the band anywhere the forecast curve goes.
            "lower_offset": round(lower_offset, 6),
            "upper_offset": round(upper_offset, 6),
            "low": round(point_estimate + lower_offset, 4),
            "high": round(point_estimate + upper_offset, 4),
            "center": round(point_estimate, 4),
        }

    # The probability that the price ends ABOVE THE ANCHOR CLOSE.
    #
    # This is a question about the price, not about the error. The
    # residual is measured against the point estimate, so the threshold
    # has to be shifted by the distance between the point estimate and
    # the anchor. When no anchor is supplied, the threshold is zero,
    # which reduces to "is the residual positive".
    if anchor_close is not None and np.isfinite(anchor_close):
        threshold = float(anchor_close) - float(point_estimate)
        # The threshold lives in PRICE space, so the residuals have to be
        # scaled into price space too before they are compared with it.
        above = float(np.mean(sample * spread_scale > threshold))
    else:
        above = float(np.mean(sample > 0))

    # The systematic error: the median residual, scaled into price space.
    #
    # WHY IT IS REPORTED
    # ------------------
    # When the median residual is far from zero, the model is BIASED: it
    # is wrong in the same direction every time, and the band does not
    # even contain its own point estimate. That is a real, measurable
    # defect, and hiding it behind a symmetric-looking band would be
    # dishonest. The flag below tells the UI to say so.
    bias = float(np.median(sample)) * spread_scale
    contains_point = bool(
        band_levels.get("p50", {}).get("low", float("inf"))
        <= point_estimate
        <= band_levels.get("p50", {}).get("high", float("-inf"))
    )

    return {
        "available": True,
        "anchor_close": round(float(anchor_close), 4) if anchor_close is not None else None,
        "horizon": int(horizon),
        "source": source,
        "volatility_scaled": spread_scale != 1.0,
        "spread_scale": round(spread_scale, 4),
        "residual_samples": int(sample.size),
        "levels": band_levels,
        "probability_above_anchor": round(above, 4),
        "bias": round(bias, 4),
        "contains_point_estimate": contains_point,
        "interpretation": (
            "Đây là dải sai số THỰC NGHIỆM của chính mô hình trên tập hold-out, "
            "không phải đường giá mô phỏng. Bề rộng dải là thước đo mức độ bất "
            "định của bản thân mô hình dự báo."
        ),
    }


# Đưa số liệu mô hình và đường cơ sở về cùng cấu trúc so sánh.
def compare_with_baseline(
    model_residuals: dict[int, list[float]],
    baseline_residuals: dict[int, list[float]],
) -> dict[str, Any]:
    """Compare the model's error spread against the naive baseline's.

    A model whose band is not narrower than the naive forecast's band
    has not added information, whatever its chart looks like. This is
    the single most important honesty check in the forecast module.
    """
    model_one = np.asarray(model_residuals.get(1, []), dtype=float)
    baseline_one = np.asarray(baseline_residuals.get(1, []), dtype=float)
    if model_one.size == 0 or baseline_one.size == 0:
        return {
            "available": False,
            "reason": "Thiếu sai số của mô hình hoặc của đường cơ sở mùa để so sánh.",
        }

    model_spread = float(np.std(model_one))
    baseline_spread = float(np.std(baseline_one))
    if baseline_spread <= 1e-12:
        return {
            "available": False,
            "reason": "Sai số của đường cơ sở mùa bằng 0, không so sánh được.",
        }

    ratio = model_spread / baseline_spread
    if ratio < 0.95:
        verdict = "Mô hình hẹp hơn đường cơ sở mùa - có thêm thông tin."
    elif ratio <= 1.05:
        verdict = "Mô hình ngang đường cơ sở mùa - không thêm thông tin đáng kể."
    else:
        verdict = "Mô hình rộng hơn đường cơ sở mùa - tệ hơn cơ sở mùa."

    return {
        "available": True,
        "model_residual_std": round(model_spread, 6),
        "baseline_residual_std": round(baseline_spread, 6),
        "ratio": round(ratio, 4),
        "model_is_narrower": ratio < 0.95,
        "verdict": verdict,
    }
