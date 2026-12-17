"""Local Parquet round trips at increasing scales. No network or persistent lake writes."""

import json
import tempfile
from pathlib import Path
from time import perf_counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq


def roundtrip(path, count, block=100_000):
    rng = np.random.default_rng(42)
    write = read = size = rows = 0
    for offset in range(0, count, block):
        path = path.with_name(f"{count}-{offset}.parquet")
        ids = np.arange(offset, min(offset + block, count))
        price = rng.integers(100, 100000, len(ids), dtype=np.int32)
        table = pa.table(
            dict(
                symbol_id=(ids % 966).astype("int16"),
                session=ids // 966,
                open=price,
                high=price + 2,
                low=price - 2,
                close=price + 1,
                volume=rng.integers(0, 10000000, len(ids), dtype=np.int32),
            )
        )
        start = perf_counter()
        pq.write_table(table, path, compression="snappy")
        write += perf_counter() - start
        size += path.stat().st_size
        start = perf_counter()
        actual = pq.ParquetFile(path).read()
        read += perf_counter() - start
        if not actual.equals(table):
            raise ValueError(f"Roundtrip mismatch at {offset}")
        rows += actual.num_rows
    return dict(
        rows_verified=rows,
        block=block,
        cumulative_bytes=size,
        write_seconds=round(write, 4),
        read_seconds=round(read, 4),
        write_rows_sec=int(rows / write),
        read_rows_sec=int(rows / read),
    )


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        results = [roundtrip(Path(tmp) / "block.parquet", n * 10**6) for n in (1, 5, 10, 50)]
    report = dict(
        scope="Synthetic OHLCV, local files, warm cache, I/O timings exclude generation and equality",
        pyarrow=pa.__version__,
        runs=results,
    )
    (root / "docs/audits/scale.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(results)
