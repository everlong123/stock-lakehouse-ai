"""Offline experiment with generated inputs, isolated files and no external services."""

import argparse
import json
import platform
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.features.universe_panel import market_features
from app.lakehouse import contracts
from app.lakehouse.compaction import compact_years
from app.lakehouse.local_storage import LocalStorageBackend
from tests.conftest import make_ohlcv


def timed(work, repeats=3):
    times = []
    for _ in range(repeats):
        start = perf_counter()
        value = work()
        times.append(round(1000 * (perf_counter() - start), 3))
    return value, {"ms": times, "median_ms": median(times)}


def predict(frame):
    data = contracts.inference_features(frame)[["close", "sma_20", "sma_50"]]
    valid = data.notna().all(axis=1) & frame.target_close_next.notna()
    model = LinearRegression().fit(data[valid], frame.loc[valid, "target_close_next"])
    return float(model.predict(data.tail(1))[0])


def run():
    receipt = pd.Timestamp("2026-11-01", tz="UTC")
    data = make_ohlcv(600).assign(ingestion_time=receipt)
    market = make_ohlcv(600, seed=17).assign(symbol="^GSPC", ingestion_time=receipt)
    full, first = timed(lambda: contracts.compute(data, market)[0])
    repeated, replay = timed(lambda: contracts.compute(data, market, full), 5)
    assert repeated[1] == "reuse"
    changed = market.copy()
    changed.loc[555, "close"] *= 1.001
    incremental, update = timed(lambda: contracts.compute(data, changed, full))
    complete, baseline = timed(lambda: contracts.compute(data, changed)[0])
    assert incremental[1] == "market_only"
    pd.testing.assert_frame_equal(complete, incremental[0], check_exact=True)
    revised = data.copy()
    revised.loc[321, "close"] *= 1.001
    correction, price = timed(lambda: contracts.compute(revised, changed, complete))
    assert correction[2] == data.timestamp.iloc[320].date()
    assert contracts.digest(correction[0]) == contracts.digest(
        contracts.compute(revised, changed)[0]
    )
    with tempfile.TemporaryDirectory(prefix="anchor-benchmark-") as folder:
        store = LocalStorageBackend(Path(folder))
        months = []
        for month, block in full.groupby(full.timestamp.dt.strftime("%Y-%m")):
            key = f"monthly/{month}.parquet"
            store.write_parquet("gold", key, block.reset_index(drop=True))
            months.append(key)
        _, archive = compact_years(store, "AAPL", "generated", full)
        years = [p["key"] for p in archive["parts"]]
        storage = {}
        for label, keys in (("monthly", months), ("annual", years)):
            copy, read = timed(lambda: store.read_partitions("gold", keys))
            assert contracts.digest(copy) == contracts.digest(full)
            storage[label] = {
                "objects": len(keys),
                "read": read,
                "bytes": sum(store._path("gold", k).stat().st_size for k in keys),
            }
        prediction = predict(full)
        restored = predict(copy)
        assert np.isclose(prediction, restored, atol=1e-10, rtol=0)
    scale = {}
    for size in (100, 300, 600, 966):
        panel = pd.DataFrame(
            {
                "symbol": np.repeat([f"S{i}" for i in range(size)], 60),
                "session": np.tile(np.arange(60), size),
                "market": "US",
                "return_1": np.random.default_rng(42).normal(0, 0.01, size * 60),
            }
        )
        result, scale[size] = timed(lambda: market_features(panel))
        assert len(result) == size * 60 and result.market_count.eq(size).all()
    return {
        "runtime": {
            "python": platform.python_version(),
            "os": platform.system(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "scope": "Generated 600 bars. Panel benchmark uses 60 sessions per symbol. Local files only.",
        "initial": first,
        "unchanged": replay,
        "index_full": baseline,
        "index_only": update,
        "index_equal": True,
        "price_revision": price,
        "changed_since": str(correction[2]),
        "storage": storage,
        "market_features": scale,
        "linear_prediction": prediction,
        "restored_prediction": restored,
        "digest": contracts.digest(full),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(run(), indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    print(payload)
