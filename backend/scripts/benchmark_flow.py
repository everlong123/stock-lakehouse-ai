"""Bounded local multi-process benchmark of the daily data path, without providers."""

import argparse
import json
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.features.universe_panel import bar_features
from app.lakehouse import contracts
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.local_storage import LocalStorageBackend
from app.lakehouse.silver import SilverLayer

ROOT = Path(__file__).resolve().parents[2]


def worker(args):
    root, i, size = args
    store = LocalStorageBackend(Path(root) / str(os.getpid()))
    rng = np.random.default_rng(i)
    prices = rng.uniform(95, 105, size)
    stamp = pd.date_range(end="2026-10-31", periods=size, tz="UTC")
    raw = pd.DataFrame(
        dict(
            symbol="BTC-USD",
            timestamp=stamp,
            open=prices,
            close=prices + 0.1,
            high=prices + 1,
            low=prices - 1,
            adj_close=prices + 0.1,
            volume=rng.integers(1, 1000000, size),
            ingestion_time=stamp + pd.Timedelta(days=2),
            source="yfinance_eod",
        )
    )
    benchmark = pd.DataFrame(dict(timestamp=stamp, close=rng.uniform(200, 205, size)))
    sizes = []

    def persist(layer, frame):
        key = f"{i}.parquet"
        file = Path(store.write_parquet(layer, key, frame))
        sizes.append(file.stat().st_size)
        restored = store.read_parquet(layer, key)
        file.unlink()
        if len(restored) != size:
            raise ValueError("Lost records")
        return restored

    raw = persist("bronze", BronzeLayer(store).validate_schema(raw))
    silver, quality = SilverLayer(store).transform(raw)
    if quality["error_count"]:
        raise ValueError("Rejected bars")
    silver = persist("silver", silver)
    gold = contracts.compute(silver, benchmark)[0]
    contracts.validate_features(gold, "BTC-USD")
    check = persist("gold", gold)
    if contracts.digest(gold) != contracts.digest(check):
        raise ValueError("Gold mismatch")
    check.index = stamp.date
    features = bar_features("BTC-USD", check)
    persist("gold", features)
    return sum(sizes)


def run(n, workers):
    size = 25000
    start = perf_counter()
    with (
        tempfile.TemporaryDirectory(dir=ROOT) as tmp,
        ProcessPoolExecutor(max_workers=workers) as pool,
    ):
        total = 0
        for i, b in enumerate(pool.map(worker, ((tmp, i, size) for i in range(n))), 1):
            total += b
            if i % 100 == 0:
                print(i, i * size, round(perf_counter() - start, 2), flush=True)
    elapsed = perf_counter() - start
    return dict(
        scope="Independent synthetic daily paths, Bronze schema, Silver transform, Gold features, validation, checksum, per-symbol serving features. Local Parquet, no DAG or catalog.",
        rows=n * size,
        workers=workers,
        paths=n,
        rows_per_path=size,
        seconds=round(elapsed, 3),
        cumulative_bytes=total,
        rows_per_second=int(n * size / elapsed),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paths", type=int, default=2000)
    parser.add_argument("--workers", type=int, default=5)
    options = parser.parse_args()
    result = run(options.paths, options.workers)
    print(result)
    (ROOT / f"docs/audits/flow_{result['rows']}.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
