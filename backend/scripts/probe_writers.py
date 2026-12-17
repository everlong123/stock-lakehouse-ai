"""Contend for an isolated catalog head using separate MySQL connections."""

import argparse
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

import sqlalchemy as sa

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.lakehouse import catalog


def contend(engine, workers=8, rounds=10, outage_seconds=120):
    metadata = sa.MetaData()
    prefix = "acceptance_" + uuid4().hex + "_"
    tables = {
        name: getattr(catalog, name).to_metadata(metadata, name=prefix + name)
        for name in ("head", "members", "batches")
    }
    created = []
    try:
        for table in tables.values():
            table.create(engine, checkfirst=False)
            created.append(table)
        with engine.begin() as conn:
            conn.execute(tables["head"].insert().values(id=1))
        with patch.multiple(catalog, **tables):
            return run(engine, workers, rounds, outage_seconds)
    finally:
        for table in reversed(created):
            if table.name.startswith(prefix):
                table.drop(engine, checkfirst=False)


def run(engine, workers, rounds, outage_seconds):
    symbols = [f"S{i}" for i in range(100)]

    def publish(key):
        rows = [
            dict(symbol=s, decision="PASS", instrument="TEST:" + s, version=key, details={})
            for s in symbols
        ]
        return catalog.publish(engine, key, rows, {"symbols": symbols})

    def verify(expected):
        with engine.connect() as conn:
            head = catalog.current(conn)
            rows = conn.execute(
                sa.select(catalog.members.c.symbol, catalog.members.c.version).where(
                    catalog.members.c.snapshot == head
                )
            ).all()
            if head != expected or dict(rows) != dict.fromkeys(symbols, expected):
                raise RuntimeError("Incomplete or mixed snapshot")

    def write(key, barrier):
        barrier.wait(timeout=60)
        try:
            publish(key)
        except RuntimeError as exc:
            if "Stale batch" not in str(exc):
                raise
            return None
        return key

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for n in range(rounds):
            keys = [catalog.begin(engine, f"race-{n}-{i}")[0] for i in range(workers)]
            barrier = Barrier(workers)
            jobs = [pool.submit(write, key, barrier) for key in keys]
            winners = [k for job in jobs if (k := job.result())]
            if len(winners) != 1:
                raise RuntimeError("Expected exactly one commit")
            prior = winners[0]
            verify(prior)
    target, _ = catalog.begin(engine, "after-outage")

    def fail(conn, cursor, statement, *args):
        if statement.startswith("UPDATE " + catalog.head.name + " "):
            raise ConnectionResetError("simulated publication outage")

    start = monotonic()
    attempts = 0
    sa.event.listen(engine, "before_cursor_execute", fail)
    try:
        while monotonic() - start < outage_seconds:
            try:
                publish(target)
            except ConnectionResetError:
                attempts += 1
            else:
                raise RuntimeError("Fault injection bypassed")
            verify(prior)
            with engine.connect() as conn:
                if conn.scalar(
                    sa.select(sa.func.count())
                    .select_from(catalog.members)
                    .filter_by(snapshot=target)
                ):
                    raise RuntimeError("Partial membership leaked")
            sleep(min(5, max(0, outage_seconds - (monotonic() - start))))
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail)
    elapsed = monotonic() - start
    publish(target)
    verify(target)
    return dict(
        scope="Isolated tables, actual writer threads, client fault before head update",
        database=engine.dialect.name,
        workers=workers,
        rounds=rounds,
        commits=rounds,
        stale_rejections=(workers - 1) * rounds,
        members_per_commit=len(symbols),
        failed_attempts=attempts,
        outage_seconds=round(elapsed, 2),
        recovered=True,
    )


def local_run():
    with tempfile.TemporaryDirectory() as root:
        engine = sa.create_engine(
            sa.URL.create("sqlite", database=str(Path(root) / "writers.db")),
            pool_size=10,
            connect_args={"timeout": 60},
        )

        @sa.event.listens_for(engine, "begin")
        def reserve(conn):
            # SQLite ignores FOR UPDATE. Reserve the single writer at transaction start.
            conn.exec_driver_sql("BEGIN IMMEDIATE")

        try:
            return contend(engine, outage_seconds=300)
        finally:
            engine.dispose()


def mysql_run():
    engine = sa.create_engine(
        settings.sqlalchemy_url,
        pool_size=10,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5, "read_timeout": 30, "write_timeout": 30},
    )
    local = engine.url.host in {"localhost", "127.0.0.1"}
    compose = engine.url.port == 3307 and engine.url.host == os.getenv("STOCK_LH_WSL_IP", "")
    if not (local or compose) or engine.dialect.name != "mysql":
        raise SystemExit("Local MySQL only")
    return contend(engine, outage_seconds=300)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sqlite", action="store_true")
    args = parser.parse_args()
    report = local_run() if args.sqlite else mysql_run()
    print(report)
    (
        Path(__file__).resolve().parents[2] / f"docs/audits/writers_{report['database']}.json"
    ).write_text(json.dumps(report, indent=2), encoding="utf8")
