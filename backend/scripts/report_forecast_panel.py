"""Compare matched forecasts and estimate uncertainty across blocks of origin dates."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def paired_skill(data, model, baseline, block_days, draws=2000):
    """Resample contiguous dates, preserving all symbols and both errors together."""
    totals = data.groupby("origin", sort=True)[[model, baseline]].sum().to_numpy(dtype=float)
    n = len(totals)
    if n < 3 * block_days:
        return None, None
    rng = np.random.default_rng(42)
    starts = rng.integers(0, n, size=(draws, int(np.ceil(n / block_days))))
    indices = (starts[..., None] + np.arange(block_days)).reshape(draws, -1)[:, :n] % n
    errors, base = totals[indices].sum(axis=1).T
    if (base <= 0).any():
        return None, None
    return tuple(np.quantile(1 - errors / base, [0.025, 0.975]))


def summarize(frame):
    if frame.duplicated(["symbol", "origin", "horizon"]).any():
        raise ValueError("Repeated forecast origin across folds")
    result, breakdown = [], []
    for h, raw in frame.groupby("horizon"):
        data = raw.loc[np.isfinite(raw.actual)].copy()
        if data.empty:
            raise ValueError(f"No outcomes for T+{h}")
        data["actual"] = data.actual.astype(float)
        data["unchanged"] = data.actual.abs()
        moving = data.actual.ne(0)
        up = data.actual[moving].gt(0)
        dates = data.origin.nunique()
        for name in ("control", "candidate", "ridge"):
            data[name + "_error"] = (data[name] - data.actual).abs()
            if not np.isfinite(data[name + "_error"]).all():
                raise ValueError(f"Incomplete predictions for {name}")
        # Use calendar-scale blocks because venues trade on different weekdays.
        block = max(7, int(np.ceil(h * 1.5)))
        for name in ("control", "candidate", "ridge"):
            error = name + "_error"
            baseline = data.unchanged.mean()
            lower, upper = paired_skill(data, error, "unchanged", block)
            row = dict(horizon=h, model=name, symbols=data.symbol.nunique(), dates=dates,
                       eligible=len(raw), scored=len(data), baseline_mae_pct=baseline,
                       mae_pct=data[error].mean(), skill=1 - data[error].mean() / baseline if baseline else None,
                       block_dates=block, skill_low=lower, skill_high=upper)
            # Sign of the point forecast, not the separate three-class probability head.
            signed = np.sign(data.loc[moving, name]) == np.sign(data.loc[moving, "actual"])
            row.update(direction_n=int(moving.sum()), direction_accuracy=signed.mean(),
                       always_up_accuracy=up.mean())
            if name == "candidate":
                low, high = paired_skill(data, error, "control_error", block)
                row.update(vs_control_low=low, vs_control_high=high)
            if name != "ridge":
                lo, hi = data[name + "_p10"], data[name + "_p90"]
                if not (np.isfinite(lo) & np.isfinite(hi) & (lo <= hi)).all():
                    raise ValueError("Missing or inverted quantiles")
                data["coverage"] = data.actual.between(lo, hi)
                row.update(coverage_80=data.coverage.mean(), width_pct=(hi - lo).mean(),
                           interval_score=(hi - lo + 10 * ((lo - data.actual).clip(lower=0)
                                           + (data.actual - hi).clip(lower=0))).mean())
            else:
                data["coverage"] = np.nan
            result.append(row)
            for key in ("fold", "market", "symbol"):
                details = data.groupby(key).agg(n=("actual", "size"), mae_pct=(error, "mean"),
                        baseline_mae_pct=("unchanged", "mean"), coverage_80=("coverage", "mean"))
                details["group"] = key
                details["value"] = details.index.astype(str)
                breakdown.append(details.assign(model=name, horizon=h))
    return pd.DataFrame(result), pd.concat(breakdown, ignore_index=True)


def sensitivity(frame):
    """Post-hoc tail diagnostic only. Never use future outcomes to select trades."""
    rows = []
    for h, raw in frame.groupby("horizon"):
        data = raw.loc[np.isfinite(raw.actual)]
        for threshold in (50, 100):
            kept = data.loc[data.actual.abs() < threshold]
            actual = kept.actual.astype(float)
            baseline = actual.abs().mean()
            for model in ("control", "candidate", "ridge"):
                mae = (kept[model] - actual).abs().mean()
                rows.append(dict(horizon=h, model=model, abs_return_below_pct=threshold,
                                 excluded=len(data) - len(kept), scored=len(kept),
                                 baseline_mae_pct=baseline, mae_pct=mae,
                                 skill=1 - mae / baseline if baseline > 0 else None))
    return pd.DataFrame(rows)


def report(source, output):
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    frames = []
    for i, fold in enumerate(manifest["folds"]):
        frame = pd.read_parquet(source / f"fold_{i:02d}.parquet")
        if not (frame.fold.astype(str) == fold["start"]).all():
            raise ValueError("Fold and manifest mismatch")
        frames.append(frame)
    records = pd.concat(frames, ignore_index=True)
    summary, groups = summarize(records)
    output.mkdir(parents=True, exist_ok=True)
    summary.to_csv(output / "scores.csv", index=False, float_format="%.8f")
    groups.to_csv(output / "breakdown.csv", index=False, float_format="%.8f")
    sensitivity(records).to_csv(output / "sensitivity.csv", index=False, float_format="%.8f")
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(summary.round(5).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    report(**vars(parser.parse_args()))
