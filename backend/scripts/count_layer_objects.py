"""Count the objects in each lakehouse layer and print them as JSON.

WHY THIS IS A SEPARATE SCRIPT
-----------------------------
Counting the layers walks ~340k object keys in MinIO. The MinIO client
yields them one at a time, and every step of that iteration runs Python
code in the FastAPI process, so the job holds the GIL for as long as it
runs (~19s, and much longer when the auto-refresh pass is hammering the
same MinIO instance).

A GIL-holding job in the API process starves EVERY other endpoint: the
dashboard, the market history, the agent - they all queue behind it. That
is what made a plain browser reload take a minute.

Running the count in its own process removes the contention entirely: the
API process never touches those 340k keys, so it stays responsive while
the count runs. The script prints one JSON object on stdout and nothing
else, so the caller can parse it directly.

Usage:
    python scripts/count_layer_objects.py
"""

# Đếm đối tượng theo tầng và trả số liệu ở dạng JSON để tiến trình gọi có thể đọc.
from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow `python scripts/count_layer_objects.py` from the backend root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.lakehouse.bronze import BronzeLayer  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402
from app.lakehouse.silver import SilverLayer  # noqa: E402


# Trả về 2 giá trị theo thứ tự total, stats.
def inventory(storage, layer):
    from app.core.constants import configured_universe

    supported = set(configured_universe())
    symbols, pointers, versions, current = set(), [], set(), set()
    total = size = partitions = 0
    for obj in storage.client.list_objects(storage._bucket(layer), recursive=True):
        key = obj.object_name
        total += 1
        size += obj.size
        if key.startswith("_versions/"):
            versions.add(key)
        elif key.startswith("symbol="):
            symbol = key.split("/", 1)[0][7:]
            if symbol not in supported:
                continue
            if key.endswith(".parquet"):
                symbols.add(symbol)
                partitions += 1
            elif key.endswith("/_published.json"):
                pointers.append(key)
    stats = {"bytes": size, "symbols": len(symbols), "partitions": partitions}
    if layer == "gold" and pointers:
        from concurrent.futures import ThreadPoolExecutor
        # Tạo nhóm luồng để xử lý song song. Khi rời khối with, Python chờ các tác vụ của nhóm hoàn tất.
        with ThreadPoolExecutor(4) as pool:
            for manifest in pool.map(lambda key: storage.read_json(layer, key), pointers):
                current.update(manifest["partitions"].values())
        stats.update(symbols=len(pointers), partitions=len(current), versions=len(versions),
                     missing=len(current - versions))
    return total, stats


# Vòng for lấy lần lượt từng phần tử trong layers và gán vào (name, cls) để xử lý.
def main() -> int:
    layers = (
        ("bronze", BronzeLayer),
        ("silver", SilverLayer),
        ("gold", GoldLayer),
    )
    counts = {"stats": {}}
    for name, cls in layers:
        try:
            instance = cls()
            if instance.storage.backend_name == "minio":
                counts[name], counts["stats"][name] = inventory(instance.storage, name)
            else:
                counts[name] = int(instance.record_count())
        except Exception as exc:  # noqa: BLE001 - report the failure, keep going
            print(f"record_count failed for {name}: {exc}", file=sys.stderr)
            counts[name] = -1
    # The caller parses the LAST line of stdout, so anything the application
    # logged to stdout earlier cannot break it.
    print(json.dumps(counts))
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
