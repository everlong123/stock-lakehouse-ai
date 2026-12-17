"""Freeze a reconstructed historical panel and its sources for offline benchmarks."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.features.universe_snapshot import read_panel, select_inputs
from app.lakehouse.gold import GoldLayer
from app.lakehouse.versioning import new_run_id


# Biến path giữ kết quả được chuyển về nơi gọi.
def snapshot_cutoff(as_of=None):
    now = pd.Timestamp.now(tz="UTC")
    if as_of is None:
        return now
    cutoff = pd.Timestamp(as_of)
    if pd.isna(cutoff) or cutoff.tzinfo is None or cutoff > now:
        raise ValueError("Use a timezone-aware cutoff no later than the present")
    return cutoff.tz_convert("UTC")


def export(since, until, output, *, as_of=None):
    cutoff = snapshot_cutoff(as_of)
    if since > until:
        raise ValueError("Invalid session range")
    gold = GoldLayer()
    versions, _ = select_inputs(gold.storage, cutoff, reader=gold)
    panel, inputs = read_panel(gold, versions, since, until, cutoff)
    if as_of is not None and not panel.close.notna().any():
        raise ValueError("No confirmed prices available at this cutoff")
    path = output / new_run_id()
    path.mkdir(parents=True)
    panel.to_parquet(path / "panel.parquet", index=False)
    manifest = {"kind": "retrospective_reconstruction", "snapshot_utc": cutoff.isoformat(),
                "snapshot_id": gold.snapshot, "explicit_cutoff": as_of is not None,
                "since": str(since), "until": str(until), "inputs": inputs,
                "rows": len(panel), "symbols": panel.symbol.nunique()}
    (path / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(path, manifest["rows"], manifest["symbols"], flush=True)
    return path


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("since", type=date.fromisoformat)
    parser.add_argument("until", type=date.fromisoformat)
    parser.add_argument("output", type=Path)
    parser.add_argument("--as-of", help="Single snapshot cutoff including UTC offset, e.g. 2026-12-15T22:00:00Z")
    args = parser.parse_args()
    export(args.since, args.until, args.output, as_of=args.as_of)
