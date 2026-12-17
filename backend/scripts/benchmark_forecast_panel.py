"""Paired expanding-window research audit. Never publishes or activates models."""
import argparse
import hashlib
import json
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.forecasting.global_lstm import HORIZONS, Samples, forecast, train


def split_fold(samples, start, stop, validation_days=42):
    """Both boundaries purge labels, including the full 20-session forward path."""
    split = start - timedelta(days=validation_days)
    prior = samples.meta.loc[samples.meta.label_end < start]
    fit = prior.loc[prior.label_end < split]
    validation = prior.loc[prior.origin >= split]
    test = samples.origins.loc[samples.origins.origin.between(start, stop, inclusive="left")]
    if any(frame.empty for frame in (fit, validation, test)):
        raise ValueError(f"Insufficient history or outcomes for fold starting {start}")
    return prior, fit, validation, test


def evaluate_fold(samples, start, stop, epochs):
    prior, fit, validation, test = split_fold(samples, start, stop)
    # Select epoch count on a strictly earlier block, then refit with all matured labels.
    selection = train(samples, fit.end.to_numpy(), epochs, balanced=True,
                      validation=validation.end.to_numpy())
    ends = prior.end.to_numpy()
    models = {"control": train(samples, ends, 4),
              "candidate": train(samples, ends, selection.best_epoch, balanced=True)}
    ridge = make_pipeline(StandardScaler(), Ridge(alpha=100.0))
    ridge.fit(samples.x[ends].numpy(), 100 * np.expm1(samples.y[ends, :, 0].numpy() / 100))
    chunks = []
    for pos in range(0, len(test), 512):
        rows = test.iloc[pos:pos + 512]
        x, y = samples.batch(rows.end.to_numpy())
        actual = 100 * np.expm1(y[:, :, 0].numpy() / 100)
        base = rows.close.to_numpy()
        outputs = {name: forecast(net, x, base) for name, net in models.items()}
        linear = ridge.predict(x[:, -1].numpy())
        for j, h in enumerate(HORIZONS):
            frame = rows[["symbol", "market", "origin"]].copy()
            frame["horizon"] = h
            frame["actual"] = actual[:, j]
            frame["ridge"] = linear[:, j]
            for name, output in outputs.items():
                frame[name] = output["return_pct"][:, j]
                for key in ("p10", "p90"):
                    frame[name + "_" + key] = 100 * (output[key][:, j] / base - 1)
            if not np.isfinite(frame.iloc[:, 5:].to_numpy()).all():
                raise ValueError("Invalid model output")
            chunks.append(frame)
    records = pd.concat(chunks, ignore_index=True)
    records["fold"] = start
    detail = {"start": str(start), "stop_exclusive": str(stop), "train": len(prior),
              "last_train_label": str(prior.label_end.max()), "validation": len(validation),
              "last_fit_label": str(fit.label_end.max()), "validation_start": str(validation.origin.min()),
              "selected_epochs": selection.best_epoch, "validation_loss": selection.history}
    return records, detail


def run(panel_path, output, folds=8, days=28, epochs=6):
    if min(folds, days, epochs) < 1:
        raise ValueError("Positive fold count, calendar days and epochs required")
    torch.set_num_threads(2)
    panel = pd.read_parquet(panel_path)
    samples = Samples(panel)
    stop = samples.meta.origin.max() + timedelta(days=1)
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"kind": "retrospective_reconstruction", "seed": 42,
                "sha256": hashlib.sha256(panel_path.read_bytes()).hexdigest(),
                "rows": len(panel), "symbols": panel.symbol.nunique(), "epochs_max": epochs,
                "fold_days": days, "folds": []}
    for index in range(folds):
        start = stop - timedelta(days=(folds - index) * days)
        data, detail = evaluate_fold(samples, start, start + timedelta(days=days), epochs)
        data.to_parquet(output / f"fold_{index:02d}.parquet", index=False)
        manifest["folds"].append(detail)
        print(detail, flush=True)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel_path", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--folds", type=int, default=8)
    parser.add_argument("--days", type=int, default=28)
    parser.add_argument("--epochs", type=int, default=6)
    run(**vars(parser.parse_args()))
