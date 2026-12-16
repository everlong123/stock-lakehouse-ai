"""Print the raw stored rows of one symbol for one layer.

WHY THIS SCRIPT EXISTS
----------------------
The quality gate said Bronze, Silver and Gold disagree on BTC-USD for
2026-11-20 and 2026-11-21. `inspect_layer_divergence.py` showed the
three closes side by side but not WHY they differ, because it reads the
layers through the same canonicalisation the pipeline uses.

This script bypasses that: it reads the stored parquet directly and
prints every row, with its timestamp, so the two problems that can
cause a divergence are visible:

1. The layer is MISSING a row that Bronze has. The fix is a rebuild.
2. The layer HAS both rows but keeps the wrong one. The fix is in the
   canonicalisation rule - a rebuild alone would not help.

Usage:
    python backend/scripts/inspect_stored_rows.py BTC-USD bronze
    python backend/scripts/inspect_stored_rows.py BTC-USD silver
"""

# Đọc trực tiếp bản ghi của một mã và một tầng để kiểm tra giá trị đã lưu.
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from app.core.quality_gate import partition_index  # noqa: E402
from app.lakehouse.storage_factory import get_storage_backend  # noqa: E402


# Vòng for lấy lần lượt từng phần tử trong keys và gán vào key để xử lý.
def main(symbol: str, layer: str, months: int = 3) -> int:
    storage = get_storage_backend()
    index = partition_index(storage, layer)
    keys = sorted(index.get(symbol, []), reverse=True)[:months]
    if not keys:
        print(f"{layer}/{symbol}: no partitions")
        return 1

    print(f"\n{layer}/{symbol}: {len(keys)} partition(s)")
    frames = []
    for key in keys:
        try:
            frame = storage.read_parquet(layer, key)
        except Exception as exc:  # noqa: BLE001
            print(f"  {key}: unreadable ({type(exc).__name__}: {exc})")
            continue
        if frame is None or frame.empty:
            continue
        frames.append(frame)
        print(f"  {key}: {len(frame)} row(s)")

    if not frames:
        print("  nothing to show")
        return 1

    combined = pd.concat(frames, ignore_index=True)
    columns = [c for c in ("timestamp", "open", "high", "low", "close", "volume", "source") if c in combined.columns]
    print(f"\n  {'timestamp':28} {'close':>14} {'volume':>18}  source")
    for _, row in combined.sort_values("timestamp").tail(14).iterrows():
        stamp = row.get("timestamp")
        close = row.get("close")
        volume = row.get("volume")
        # Tra 'source' trong row. Nếu thiếu khóa, source nhận ''.
        source = row.get("source", "")
        print(
            f"  {str(stamp):28} {close if close is None else f'{float(close):.4f}':>14} "
            f"{volume if volume is None else f'{float(volume):,.2f}':>18}  {source}"
        )

    # The decisive question: how many rows does this layer hold for the
    # session that disagrees?
    if "timestamp" in combined.columns:
        combined["timestamp"] = pd.to_datetime(combined["timestamp"], utc=True, errors="coerce")
        newest = combined.dropna(subset=["timestamp"]).sort_values("timestamp").tail(4)
        print("\n  newest four rows by timestamp:")
        for _, row in newest.iterrows():
            print(
                f"    {row['timestamp']}  close={row.get('close')}  source={row.get('source', '')}"
            )
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    symbol = sys.argv[1] if len(sys.argv) > 1 else "BTC-USD"
    layer = sys.argv[2] if len(sys.argv) > 2 else "bronze"
    months = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    sys.exit(main(symbol, layer, months))
