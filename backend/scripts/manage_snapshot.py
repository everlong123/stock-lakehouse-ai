"""Verify a snapshot, restore by creating a new commit, or archive a single member."""

import argparse
import json
import sys
from pathlib import Path

import sqlalchemy as sa

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.lakehouse import catalog, contracts
from app.lakehouse.compaction import compact_years
from app.lakehouse.gold import GoldLayer
from app.lakehouse.storage_factory import get_storage_backend
from app.lakehouse.versioning import new_run_id


def manage(engine, storage, target, *, expected_head=None, archive=None, apply=False):
    with engine.connect() as conn:
        head = catalog.current(conn)
        summary = conn.scalar(
            sa.select(catalog.batches.c.summary).where(
                catalog.batches.c.id == target, catalog.batches.c.committed.is_not(None)
            )
        )
        if not summary or not head:
            raise ValueError("Select a committed snapshot")
        rows = [
            dict(row)
            for row in conn.execute(
                sa.select(catalog.members).filter_by(snapshot=target)
            ).mappings()
        ]
    if apply and head != expected_head:
        raise ValueError("Supply the current --expected-head after verification")
    approved = {r["symbol"]: r for r in rows if r["decision"] in {"PASS", "WARNING"}}
    if "^GSPC" not in approved or {r["symbol"] for r in rows} != set(summary["symbols"]):
        raise ValueError("Incomplete snapshot")
    freeze = summary["freeze"]
    if contracts.digest(storage.read_parquet("gold", freeze["path"])) != freeze["digest"]:
        raise ValueError("Benchmark checksum mismatch")
    report = {"head": head, "target": target, "apply": apply, "verified": 0}
    layer = GoldLayer(storage)
    for symbol in [archive] if archive else sorted(approved):
        if symbol not in approved:
            raise ValueError("Symbol is outside the approved snapshot")
        row = approved[symbol]
        frame = layer.read_version(symbol, row["version"])
        contracts.verify_prior(frame, row["details"])
        contracts.validate_features(frame, symbol)
        report["verified"] += 1
        if archive and apply:
            report["archive"], _ = compact_years(storage, symbol, row["version"], frame)
    if apply and not archive:
        key, parent = catalog.begin(engine, "restore-" + new_run_id())
        if parent != head:
            raise RuntimeError("Head changed during verification")
        for row in rows:
            row.pop("snapshot")
        report["status"] = catalog.publish(engine, key, rows, dict(summary, restored_from=target))
        report["new_head"] = key
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot")
    parser.add_argument(
        "--archive", metavar="SYMBOL", help="Create an annual archive instead of restoring"
    )
    parser.add_argument("--expected-head")
    parser.add_argument(
        "--apply", action="store_true", help="Write only after checksum verification"
    )
    args = parser.parse_args()
    if not catalog.enabled():
        parser.error("Set ANCHOR_CATALOG=1 for managed snapshots")
    print(
        json.dumps(
            manage(
                catalog.database(),
                get_storage_backend(),
                args.snapshot,
                expected_head=args.expected_head,
                archive=args.archive,
                apply=args.apply,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
