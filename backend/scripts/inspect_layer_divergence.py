"""Compare the closes of one symbol across Bronze, Silver and Gold.

WHY THIS SCRIPT EXISTS
----------------------
The quality gate reported `layer_agreement: failed` for 25 symbols
(mostly German `.DE` listings plus the two crypto pairs). That check
means the three layers disagree on a close for the same session.

A disagreement has two very different causes, and the fix is different
for each:

1. Bronze holds the provider's SETTLED close while Silver/Gold hold an
   older or mid-session value. The fix is a forced rebuild.
2. One of the layers has simply never been built for that symbol, or
   holds a different WINDOW of history. The fix is to ingest it.

This script prints the three closes side by side, with the session
dates, so the cause is visible instead of guessed at.

Usage:
    python backend/scripts/inspect_layer_divergence.py ADS.DE BTC-USD AAPL
"""

# Đặt giá đóng của cùng mã và phiên ở ba tầng cạnh nhau để thấy điểm lệch.
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from app.core.quality_gate import _layer_closes, _three_indexes  # noqa: E402
from app.lakehouse.storage_factory import get_storage_backend  # noqa: E402


# Vòng for lấy lần lượt từng phần tử trong symbols và gán vào symbol để xử lý.
def main(symbols: list[str]) -> int:
    storage = get_storage_backend()
    bronze_index, silver_index, gold_index = _three_indexes(storage, None)

    for symbol in symbols:
        print(f"\n{'=' * 70}\n{symbol}\n{'=' * 70}")

        layers: dict[str, dict[str, float]] = {}
        for name, index in (
            ("bronze", bronze_index),
            ("silver", silver_index),
            ("gold", gold_index),
        ):
            try:
                layers[name] = _layer_closes(storage, name, index, symbol, 30)
            except Exception as exc:  # noqa: BLE001
                print(f"  {name:7} ERROR {type(exc).__name__}: {exc}")
                layers[name] = {}

        # items() lấy từng cặp khóa và giá trị của layers để gán vào (name, closes).
        for name, closes in layers.items():
            print(f"  {name:7} {len(closes):3} session(s)")

        # The sessions all three layers share, so a divergence is visible.
        shared = set(layers.get("bronze", {})) & set(layers.get("silver", {})) & set(
            layers.get("gold", {})
        )
        if not shared:
            print("  no session is shared by all three layers")
            continue

        print(f"\n  {'session':12} {'bronze':>12} {'silver':>12} {'gold':>12}   verdict")
        for session in sorted(shared)[-8:]:
            b = layers["bronze"][session]
            s = layers["silver"][session]
            g = layers["gold"][session]
            same = abs(b - s) < 1e-6 and abs(b - g) < 1e-6
            print(
                f"  {session:12} {b:>12.4f} {s:>12.4f} {g:>12.4f}   "
                f"{'agree' if same else 'DISAGREE'}"
            )

        # Which layer is the odd one out on the newest shared session?
        newest = max(shared)
        b, s, g = (layers["bronze"][newest], layers["silver"][newest], layers["gold"][newest])
        if abs(b - s) < 1e-6 and abs(b - g) < 1e-6:
            print(f"\n  newest shared session {newest}: all three layers agree")
        else:
            odd = []
            if abs(b - s) >= 1e-6:
                odd.append("silver")
            if abs(b - g) >= 1e-6:
                odd.append("gold")
            print(
                f"\n  newest shared session {newest}: bronze={b:.4f} "
                f"silver={s:.4f} gold={g:.4f}"
            )
            print(f"  -> {', '.join(odd)} disagree(s) with bronze")
            if abs(s - g) < 1e-6:
                print("  -> silver and gold agree with EACH OTHER, so bronze is the outlier")
                print("  -> fix: rebuild silver and gold from bronze")
            else:
                print("  -> all three differ; fix: rebuild the whole chain for this symbol")

    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    args = sys.argv[1:] or ["ADS.DE", "BTC-USD", "AAPL"]
    sys.exit(main(args))
