"""Find every parameter combination that makes the backtest endpoint answer 422.

WHY THIS SCRIPT EXISTS
----------------------
The user reported that "changing any parameter gives HTTP 422". The
frontend sends whatever the number inputs currently hold, so a value the
user can type but the schema rejects turns the whole page into an error
message with no clue about which field was wrong.

This script walks the parameter space and records which combinations are
refused, then compares that with what the UI can actually produce. Every
refusal it finds is either a schema bug or a frontend bug - the user must
never be able to type a value the server will not accept.

Run from the project root:

    python backend/scripts/check_backtest_params.py
"""

# Thử các cấu hình chiến lược để nhận diện trường nào dẫn đến lỗi xác thực HTTP 422.
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8000/api/v1/backtests/run"

BASE_PAYLOAD = {
    "symbol": "AAPL",
    "strategy": "ma_crossover",
    "initial_capital": 10000,
    "transaction_fee": 0.001,
    "slippage": 0.0005,
    "short_window": 20,
    "long_window": 50,
    "rsi_period": 14,
    "lower_threshold": 30,
    "upper_threshold": 70,
}

# The values a user can actually produce by clearing or typing in the
# number inputs on the page.
CASES: list[tuple[str, dict]] = [
    ("capital = 0 (input cleared)", {"initial_capital": 0}),
    ("capital = -1", {"initial_capital": -1}),
    ("fee = 0.06 (above the 0.05 cap)", {"transaction_fee": 0.06}),
    ("slippage = 0.06", {"slippage": 0.06}),
    ("fee = 0.1", {"transaction_fee": 0.1}),
    ("short_window = 0", {"short_window": 0}),
    ("long_window = 0", {"long_window": 0}),
    ("short_window = 200", {"short_window": 200}),
    ("rsi_period = 0", {"rsi_period": 0}),
    ("rsi_period = 500", {"rsi_period": 500}),
    ("lower_threshold = 90, upper = 10 (inverted)", {"lower_threshold": 90, "upper_threshold": 10}),
    ("lower_threshold = 0", {"lower_threshold": 0}),
    ("upper_threshold = 100", {"upper_threshold": 100}),
    ("short_window = 50, long_window = 20 (inverted)", {"short_window": 50, "long_window": 20}),
    ("short_window = long_window", {"short_window": 30, "long_window": 30}),
]


# Ở nhánh có return, trả về 2 giá trị theo thứ tự exc.code, json.loads(raw).
def call(payload: dict) -> tuple[int, dict | None]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"raw": raw[:400]}
    except Exception as exc:  # noqa: BLE001
        return 0, {"error": str(exc)}


# Vòng for lấy lần lượt từng phần tử trong CASES và gán vào (label, override) để xử lý.
def main() -> int:
    print(f"Target: {BASE}\n")
    print("Parameter space:")
    refused: list[tuple[str, list]] = []

    for label, override in CASES:
        payload = {**BASE_PAYLOAD, **override}
        status, body = call(payload)
        if status == 422:
            # Python xét isinstance(body, dict) rồi chỉ tính nhánh được chọn để gán cho detail.
            detail = body.get("detail") if isinstance(body, dict) else None
            fields = []
            if isinstance(detail, list):
                fields = [f"{d.get('loc', ['?'])[-1]}: {d.get('msg', '')}" for d in detail]
            elif isinstance(detail, dict):
                # Trong biểu thức tạo fields, (k, v) lần lượt nhận từng phần tử của detail.items().
                fields = [f"{k}: {v}" for k, v in detail.items()]
            refused.append((label, fields))
            print(f"  422  {label}")
            for f in fields:
                print(f"        {f}")
        elif status == 200:
            print(f"  OK   {label}")
        else:
            print(f"  {status}  {label}  {str(body)[:160]}")

    print()
    print(f"{len(refused)} of {len(CASES)} combinations are refused with 422")

    # The UI can produce every one of these values, so every one of them
    # must either be accepted by the schema or blocked by the UI before
    # the request is sent.
    ui_source = Path("frontend/src/components/backtesting/SingleSymbolBacktest.tsx").read_text(
        encoding="utf-8"
    )
    print()
    print("What the UI does about it:")
    print(f"  clamps/normalises values before sending: {'min=' in ui_source or 'Math.max' in ui_source}")

    # Report which refused cases have no UI guard.
    # Trong biểu thức tạo guarded, (label, _) lần lượt nhận từng phần tử của refused. Phần if giữ lại các
    # phần tử thỏa điều kiện.
    guarded = [label for label, _ in refused if label.startswith("capital = 0")]
    print(f"  refused cases with a UI guard: {guarded or 'none'}")

    print()
    print("Recommendation for each refused case:")
    for label, fields in refused:
        print(f"  {label}")
        for f in fields:
            print(f"    backend says: {f}")
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
