"""Exercise production stages with a read-only replay adapter and private sinks."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import pandas as pd
import sqlalchemy as sa

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data_sources import factory
from app.lakehouse import catalog, storage_factory
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse.local_storage import LocalStorageBackend
from app.lakehouse.minio_storage import MinioStorageBackend
from app.services import batch_flow, session_repair
from scripts.run_scheduled_job import run_serving

ROOT = Path(__file__).resolve().parents[2]


class Replay:
    source_name = "yahoo_http"

    def __init__(self):
        self.source = MinioStorageBackend(ensure_buckets=False)

    @lru_cache(maxsize=1100)
    def load(self, symbol):
        paths = sorted(
            key
            for key in self.source.list_objects("silver", symbol_prefix(symbol))
            if key.endswith(".parquet")
        )[-4:]
        if not paths:
            raise ValueError("Missing source history")
        return pd.concat([self.source.read_parquet("silver", p) for p in paths], ignore_index=True)

    def get_historical_data(self, symbol, *args, **kwargs):
        return self.load(symbol).copy()


def rehearse(root, symbols, report, only=None):
    store = LocalStorageBackend(root)
    engine = sa.create_engine(
        sa.URL.create("sqlite", database=str(root / "catalog.db")), connect_args={"timeout": 60}
    )
    if only in (None, "initialize"):
        catalog.metadata.create_all(engine)
        with engine.begin() as conn:
            if not conn.scalar(sa.select(catalog.head.c.id)):
                conn.execute(catalog.head.insert().values(id=1))
    provider = Replay()
    try:
        with (
            patch.dict(os.environ, ANCHOR_CATALOG="1", ANCHOR_PIN_RUN="", BATCH_RUN_ID="isolated"),
            patch.object(catalog, "database", return_value=engine),
            patch.object(storage_factory, "_cached_backend", store),
            patch.object(batch_flow, "refresh_symbols", return_value=symbols),
            patch.object(batch_flow, "get_data_provider", return_value=provider),
            patch.object(factory, "get_data_provider", return_value=provider),
            patch.object(session_repair, "get_data_provider", return_value=provider),
        ):
            for stage in batch_flow.STAGES:
                if only and stage != only:
                    continue
                start = perf_counter()
                metrics = batch_flow.execute(stage)
                elapsed = round(perf_counter() - start, 3)
                if metrics.get("snapshot"):
                    report["stages"][stage] = metrics
                    continue
                report["stages"][stage] = dict(
                    seconds=elapsed, items=metrics["items"], errors=metrics["errors"]
                )
                print(stage, elapsed, metrics["errors"], flush=True)
            if only and only != "serving":
                return
            key, versions = catalog.pin()
            with engine.connect() as conn:
                rows = (
                    conn.execute(sa.select(catalog.members).filter_by(snapshot=key))
                    .mappings()
                    .all()
                )
                failures = {r["symbol"]: r["details"] for r in rows if r["decision"] == "FAIL"}
                report["issues"] = {s: d.get("issues") for s, d in failures.items()}
                report["diagnostics"] = {
                    s: {
                        "missing_sessions": d.get("missing", []),
                        "coverage_error": d.get("coverage_error"),
                        "rejected_rows": d.get("ingest", {}).get("rejected"),
                    }
                    for s, d in failures.items()
                }
                report["warnings"] = sum(row["decision"] == "WARNING" for row in rows)
                report["approved"] = len(versions)
            os.environ["ANCHOR_PIN_RUN"] = "isolated"
            ident = batch_flow.start_consumer("serving")
            start = perf_counter()
            try:
                served = run_serving(None)
                if not served["sessions"] or {r["symbol"] for r in rows} != set(symbols):
                    raise RuntimeError("Incomplete rehearsal")
            except Exception as exc:
                batch_flow.finish_consumer(
                    ident, False, perf_counter() - start, {"error": type(exc).__name__}
                )
                raise
            elapsed = round(perf_counter() - start, 3)
            batch_flow.finish_consumer(ident, True, elapsed, served)
            report["stages"]["serving"] = dict(seconds=elapsed, **served)
    finally:
        engine.dispose()


if __name__ == "__main__":
    import logging

    logging.disable(logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--output", type=Path, help="New report path for a standalone replay")
    parser.add_argument("--stage", choices=[*batch_flow.STAGES, "serving"])
    args = parser.parse_args()
    if args.output and (args.stage or args.output.exists()):
        parser.error("--output needs a new file and cannot be combined with --stage")
    symbols = (
        ["AAPL", "^GSPC", "FPT", "BTC-USD", "1101.TW"]
        if args.sample
        else sorted(set(batch_flow.refresh_symbols()))
    )
    if args.stage:
        run = os.environ["REPLAY_RUN_ID"]
        if not run or len(symbols) != (5 if args.sample else 966):
            raise SystemExit("Expected a distinct replay run and the complete requested universe")
        base = Path(__file__).resolve().parents[1]
        scope = "lakehouse-samples" if args.sample else "lakehouse-replays"
        relative = Path(scope) / hashlib.sha256(run.encode()).hexdigest()
        root = base / "data" / relative
        reports = base / "logs" / relative
        root.mkdir(parents=True, exist_ok=True)
        reports.mkdir(parents=True, exist_ok=True)
        report = dict(
            scope="Isolated replay task, MinIO Silver as provider",
            run=run,
            symbols=len(symbols),
            stages={},
        )
        rehearse(root, symbols, report, args.stage)
        (reports / f"{args.stage}.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        print(json.dumps(report))
        if args.stage == "serving" and report["approved"] != len(symbols):
            raise SystemExit("Partial snapshot. Check issues before accepting this run.")
        sys.exit(0)
    report = dict(
        scope="Stage functions through serving. Replay last four MinIO Silver partitions as provider, private SQLite and local Parquet. No Airflow scheduler, independent provider or ML branches.",
        symbols=len(symbols),
        stages={},
    )
    with tempfile.TemporaryDirectory() as root:
        rehearse(Path(root), symbols, report)
    print(report["approved"], report["stages"]["serving"])
    output = args.output or ROOT / f"docs/audits/daily_{len(symbols)}.json"
    with output.open("x" if args.output else "w", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
    if report["approved"] != len(symbols):
        raise SystemExit(f"Partial snapshot. Check issues in {output} before accepting this run.")
