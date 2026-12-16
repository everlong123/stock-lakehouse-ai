"""Check each selectable ticker through the same HTTP proxy as the dashboard."""

import argparse
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.constants import configured_universe


# Điều kiện assert yêu cầu summary['directional_accuracy'] bằng hits / count if count else None.
def inspect_symbol(symbol, base):
    url = f"{base}/forecast/verified/{quote(symbol, safe='')}?limit=1000"
    with urlopen(url, timeout=60) as response:
        item = json.load(response)["data"]
    assert item["symbol"] == symbol
    rows, summary = item["series"], item["summary"]
    assert len(rows) == min(summary["verified"], 1000)
    for row in rows:
        issued = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        for field in ("recorded_open_at", "target_open_at"):
            assert issued < datetime.fromisoformat(row[field].replace("Z", "+00:00"))
        assert row["source"] in {"manual_api", "auto_eod_batch"} and item["gold_version"]
        assert row["input_gold_version"] and row["input_data_end"] and row["prediction_id"]
        cutoff = datetime.fromisoformat(row["actual_cutoff_at"])
        received = datetime.fromisoformat(row["actual_received_at"])
        assert row["actual_source"] and issued < cutoff <= received <= datetime.now(timezone.utc)
        actual = row["actual_close"] - row["reference_close"]
        predicted = row["predicted_close"] - row["reference_close"]
        assert row["direction_correct"] == (int(actual * predicted > 0) if actual else None)
    # Trong biểu thức tạo directions, r lần lượt nhận từng phần tử của rows. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    directions = [r["direction_correct"] for r in rows if r["direction_correct"] is not None]
    if len(rows) == summary["verified"]:
        assert (sum(directions), len(directions)) == (summary["direction_hits"], summary["direction_count"])
    hits, count = summary["direction_hits"], summary["direction_count"]
    assert summary["directional_accuracy"] == (hits / count if count else None)
    return {"symbol": symbol, "checked_utc": datetime.now(timezone.utc).isoformat(),
            "gold_version": item["gold_version"], **summary, **item["excluded"]}


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--base", default="http://127.0.0.1:5173/api/v1")
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda s: inspect_symbol(s, args.base), sorted(configured_universe())))
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
    print(f"{len(results)} tickers checked")
