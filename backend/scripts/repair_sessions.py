"""Audit confirmed closes and optionally repair Gold and the daily stock filter.

Run from backend with the same storage configuration as the API.
  python scripts/repair_sessions.py 2026-12-11 2026-12-16
  python scripts/repair_sessions.py 2026-12-11 2026-12-16 --apply
  python scripts/repair_sessions.py 2026-12-11 2026-12-16 --screens-only
No forecasts are trained, published or scored here.
"""
import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.core.constants import configured_universe
from app.features.universe_snapshot import read_panel, refresh_sessions, select_inputs
from app.lakehouse.gold import GoldLayer
from app.services.session_repair import repair_sessions


# Đổi bool(errors) sang số nguyên rồi trả về.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=date.fromisoformat)
    parser.add_argument("last", type=date.fromisoformat)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--screens-only", action="store_true")
    args = parser.parse_args()
    if args.first > args.last or args.last > pd.Timestamp.now(tz="UTC").date():
        parser.error("Expected an elapsed date range in ascending order")
    gold = GoldLayer()
    if gold.storage.backend_name != settings.storage_backend:
        raise RuntimeError("Configured store unavailable")
    print(f"Storage: {gold.storage.backend_name}", flush=True)
    errors = []
    if not args.screens_only:
        report = repair_sessions(configured_universe(), args.first, args.last, apply=args.apply)
        print(json.dumps(report, default=str), flush=True)
        errors = report["errors"]
    if args.screens_only or args.apply:
        cutoff = pd.Timestamp.now(tz="UTC")
        versions, sectors = select_inputs(gold.storage, cutoff, reader=gold)
        start = args.first - timedelta(days=155)
        panel, _ = read_panel(gold, versions, start, args.last, cutoff, monthly=True, use_cache=True)
        counts = refresh_sessions(gold, panel, versions, sectors, cutoff, args.last,
                                  first=args.first, history_days=(args.last - start).days)
        print(json.dumps({"screen_sessions": counts}))
    return int(bool(errors))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
