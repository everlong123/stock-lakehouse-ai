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
def export(since, until, output):
    gold = GoldLayer()
    cutoff = pd.Timestamp.now(tz="UTC")
    versions, _ = select_inputs(gold.storage, cutoff)
    panel, inputs = read_panel(gold, versions, since, until, cutoff)
    path = output / new_run_id()
    path.mkdir(parents=True)
    panel.to_parquet(path / "panel.parquet", index=False)
    manifest = {"kind": "retrospective_reconstruction", "snapshot_utc": cutoff.isoformat(),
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
    args = parser.parse_args()
    export(args.since, args.until, args.output)
