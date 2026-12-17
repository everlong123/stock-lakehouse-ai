"""Offline feature acceptance against existing local files. Never publish."""

import json
import sys
from pathlib import Path
from time import perf_counter

import pandas as pd
import pyarrow.parquet as pq

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.features.universe_panel import market_features
from app.lakehouse import contracts

ROOT = Path(__file__).resolve().parents[1]


def load(folder):
    paths = sorted(folder.glob("year=*/month=*/*.parquet"))[-24:]
    return (
        pq.read_table(paths, partitioning=None)
        .to_pandas()
        .sort_values("timestamp")
        .reset_index(drop=True)
    )


def run(data):
    path = sorted(data.glob("global_training/*/panel.parquet"))[-1]
    panel = pd.read_parquet(path)
    base = panel[["symbol", "session", "market", "return_1"]]
    if base.duplicated(["symbol", "session"]).any():
        raise ValueError("Duplicate panel key")
    start = perf_counter()
    rebuilt = market_features(base)
    metrics = dict(
        panel=path.parent.name,
        symbols=int(base.symbol.nunique()),
        rows=len(base),
        seconds=round(perf_counter() - start, 3),
    )
    keys = ["symbol", "session"]
    expected = panel.set_index(keys).sort_index()
    actual = rebuilt.set_index(keys).sort_index()
    metrics["mismatch"] = []
    for col in actual.columns.difference(base.columns):
        try:
            pd.testing.assert_series_equal(
                actual[col], expected[col], check_dtype=False, rtol=1e-8, atol=1e-10
            )
        except AssertionError:
            metrics["mismatch"].append(col)
    start = perf_counter()
    silver = data / "silver"
    market = load(silver / "symbol=AAPL")
    folders = sorted(silver.glob("symbol=*"))
    results = dict(
        scope="Last 24 local Silver partitions, AAPL as proxy benchmark, no publication",
        folders=len(folders),
        append_verified=0,
        rows=0,
        passed=0,
        errors={},
    )
    for i, folder in enumerate(folders):
        try:
            source = load(folder)
            symbol = folder.name.split("=", 1)[1]
            full = contracts.compute(source, market)[0]
            contracts.validate_features(full, symbol)
            if len(source) >= 36:
                prior = contracts.compute(source.iloc[:-1], market)[0]
                appended, kind, _ = contracts.compute(source, market, prior)
                if kind != "append":
                    raise ValueError(f"Unexpected append mode {kind}")
                pd.testing.assert_frame_equal(appended, full, check_exact=True)
                results["append_verified"] += 1
            updated, mode, _ = contracts.compute(source, market.iloc[:-1], full)
            reference = contracts.compute(source, market.iloc[:-1])[0]
            pd.testing.assert_frame_equal(updated, reference, check_exact=True)
            results["rows"] += len(source)
            results["passed"] += 1
        except Exception as exc:
            results["errors"][folder.name] = f"{type(exc).__name__}: {str(exc)[:120]}"
        if i % 50 == 0:
            print(i, results["passed"], list(results["errors"].values())[:1], flush=True)
    results["seconds"] = round(perf_counter() - start, 3)
    return dict(market_features=metrics, silver_gold=results)


if __name__ == "__main__":
    report = run(ROOT / "data")
    (ROOT.parent / "docs/audits/local_replay.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
    print(report["market_features"])
    if report["market_features"]["mismatch"] or report["silver_gold"]["errors"]:
        sys.exit(1)
