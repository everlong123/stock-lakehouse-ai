"""End-to-end smoke test over every HTTP endpoint the web app calls.

WHY THIS EXISTS
---------------
The backend unit suite proves each function is correct in isolation.
It does NOT prove the web app works, because the two fail differently:
a route can raise, return a shape the frontend cannot parse, or hang for
30 seconds, and every unit test still passes.

So this script walks the real API the running frontend talks to, and
checks three things for each one:

1. It answers (no 404/500/timeout).
2. It answers with the envelope the frontend expects.
3. It answers with a payload the frontend can actually render - a
   number where a number belongs, a list where a list belongs, and no
   NaN/Infinity, which are not valid JSON and crash FastAPI.

It also checks the failure paths that matter most: an unknown symbol
must produce an empty state with a REASON (never a fake number), and a
malformed request must be rejected cleanly rather than with a 500.

Usage:
    python backend/scripts/e2e_api_check.py
"""

# Gọi các đường dẫn mà trang web sử dụng và kiểm tra trạng thái cùng khả năng đọc JSON của phản hồi.
from __future__ import annotations

import json
import math
import sys
import time
import urllib.error
import urllib.request
from typing import Any
from uuid import uuid4

CHAT_TOKEN = str(uuid4())
BASE = "http://127.0.0.1:8000/api/v1"
TIMEOUT = 90

# A symbol that is in the lakehouse with a long history.
REAL_SYMBOL = "AAPL"
# A symbol that is definitely NOT in the lakehouse.
FAKE_SYMBOL = "ZZQQNOTAREALTICKER"

results: list[tuple[str, str, str]] = []


# Trả về 3 giá trị theo thứ tự status, parsed, elapsed.
def call(path: str, method: str = "GET", body: dict | None = None) -> tuple[int, Any, float]:
    """Call an endpoint. Returns (status, parsed_body, seconds)."""
    url = f"{BASE}{path}"
    data = None
    headers = {"Accept": "application/json"}
    if path.startswith("/agent/"):
        headers["X-Anchor-Chat"] = CHAT_TOKEN
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        status = exc.code
    elapsed = time.perf_counter() - started
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = raw
    return status, parsed, elapsed


# Ở nhánh có return, chuyển kết quả của any về nơi gọi hàm.
def has_non_json_number(value: Any) -> bool:
    """True if NaN or Infinity is hiding anywhere in the payload."""
    if isinstance(value, float):
        return math.isnan(value) or math.isinf(value)
    if isinstance(value, dict):
        return any(has_non_json_number(v) for v in value.values())
    if isinstance(value, list):
        return any(has_non_json_number(v) for v in value)
    return False


# Trong thân hàm có lời gọi results.append trong khối xử lý.
def record(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, "PASS" if ok else "FAIL", detail))


# Trong thân hàm có lời gọi record(name, True, f'{status} in {elapsed:.2f}s').
def check_endpoint(
    name: str,
    path: str,
    method: str = "GET",
    body: dict | None = None,
    expect_keys: list[str] | None = None,
    expect_list: bool = False,
    expected_status: int = 200,
) -> None:
    """Call one endpoint and apply the standard checks."""
    try:
        status, payload, elapsed = call(path, method, body)
    except Exception as exc:  # network error, timeout
        record(name, False, f"{type(exc).__name__}: {exc}")
        return

    if status != expected_status:
        record(name, False, f"HTTP {status} (expected {expected_status})")
        return

    if isinstance(payload, str):
        record(name, False, "response was not JSON")
        return

    if has_non_json_number(payload):
        record(name, False, "payload contains NaN/Infinity (not valid JSON)")
        return

    if expected_status == 422:
        rejected = (
            isinstance(payload, dict)
            and payload.get("success") is False
            and payload.get("code") == "INVALID_REQUEST"
            and payload.get("data") is None
            and any(isinstance(item, dict) and item.get("loc") == ["body", "symbol"]
                    for item in payload.get("detail") or [])
        )
        record(name, rejected, "422 INVALID_REQUEST (symbol)" if rejected else "Unexpected validation error")
        return

    # The envelope: every response in this app has {success, data, message}.
    if isinstance(payload, dict) and "success" in payload:
        if payload["success"] is not True:
            record(name, False, f"envelope success={payload['success']}")
            return
        data = payload.get("data")
    else:
        data = payload

    if expect_list and not isinstance(data, list):
        record(name, False, f"expected a list, got {type(data).__name__}")
        return

    if expect_keys:
        if not isinstance(data, dict):
            record(name, False, f"expected an object, got {type(data).__name__}")
            return
        # Trong biểu thức tạo missing, k lần lượt nhận từng phần tử của expect_keys. Phần if giữ lại các
        # phần tử thỏa điều kiện.
        missing = [k for k in expect_keys if k not in data]
        if missing:
            record(name, False, f"missing keys: {missing}")
            return

    record(name, True, f"{status} in {elapsed:.2f}s")


# Trong thân hàm có lời gọi record(name, True, f'HTTP {status}, empty state').
def check_unknown_symbol(name: str, path: str) -> None:
    """An unknown symbol must degrade to an empty state, never a fake number."""
    try:
        status, payload, _ = call(path)
    except Exception as exc:
        record(name, False, f"{type(exc).__name__}: {exc}")
        return

    if status == 500:
        record(name, False, "HTTP 500 on an unknown symbol")
        return
    if status == 200:
        # A 200 is allowed only if it says "no data" rather than inventing numbers.
        text = json.dumps(payload)
        if "null" not in text and "[]" not in text and "empty" not in text.lower():
            record(name, False, "unknown symbol returned data instead of an empty state")
            return
        if has_non_json_number(payload):
            record(name, False, "unknown symbol produced NaN")
            return
    record(name, True, f"HTTP {status}, empty state")


# Điều kiện failed quyết định nhánh nào cung cấp giá trị trả về.
def main() -> int:
    print(f"Target: {BASE}\n")

    # ── health ─────────────────────────────────────────────────────────
    check_endpoint("health", "/health", expect_keys=["status", "app"])
    check_endpoint("system status", "/system/status")

    # ── stocks ────────────────────────────────────────────────────────
    check_endpoint("symbols", "/stocks/symbols")
    check_endpoint("tape (market tape)", "/stocks/tape")
    check_endpoint("compare", "/stocks/compare?symbols=AAPL,MSFT")
    check_endpoint("stats", f"/stocks/stats/{REAL_SYMBOL}")
    check_endpoint("stock detail", f"/stocks/{REAL_SYMBOL}")
    check_endpoint("stock latest", f"/stocks/{REAL_SYMBOL}/latest")

    # The CSV endpoint returns CSV, not JSON - so it gets its own check.
    try:
        status, raw, elapsed = call(f"/stocks/{REAL_SYMBOL}/csv")
        # Python xét isinstance(raw, str) rồi chỉ tính nhánh được chọn để gán cho text.
        text = raw if isinstance(raw, str) else json.dumps(raw)
        if status != 200:
            record("stock csv", False, f"HTTP {status}")
        elif "," not in text and "date" not in text.lower():
            record("stock csv", False, "the body does not look like CSV")
        else:
            record("stock csv", True, f"{status} in {elapsed:.2f}s")
    except Exception as exc:
        record("stock csv", False, f"{type(exc).__name__}: {exc}")

    # ── indicators ────────────────────────────────────────────────────
    check_endpoint("indicators", f"/stocks/{REAL_SYMBOL}/indicators")

    # ── dashboard ─────────────────────────────────────────────────────
    check_endpoint("dashboard", f"/dashboard/{REAL_SYMBOL}")

    # ── pipeline ──────────────────────────────────────────────────────
    check_endpoint("pipeline layers", f"/pipeline/layers/{REAL_SYMBOL}")
    check_endpoint("pipeline data", f"/pipeline/data/{REAL_SYMBOL}")
    check_endpoint("storage status", "/pipeline/storage/status")
    check_endpoint("supported symbols", "/pipeline/symbols/supported")

    # ── quality gate ──────────────────────────────────────────────────
    check_endpoint("quality gate", "/quality/gate")
    check_endpoint("quality gate history", "/quality/gate/history")

    # ── market ────────────────────────────────────────────────────────
    check_endpoint("market indices", "/market/indices")
    check_endpoint("market index", "/market/indices/SPY")
    check_endpoint("index summary", "/market/indices/SPY/summary")
    # Breadth needs a live tick feed, which this deployment does not have.
    # A 502 with an explanatory message is the CORRECT behaviour here: the
    # endpoint must not invent an advance/decline count. So a 502 counts as
    # a pass as long as it carries a reason and points at an alternative.
    try:
        status, payload, elapsed = call("/market/indices/SPY/breadth")
        if status == 200:
            record("index breadth", True, f"200 in {elapsed:.2f}s")
        elif status == 502:
            message = ""
            if isinstance(payload, dict):
                message = str(payload.get("message") or "")
            if message and "/market/indices/sectors" in message:
                record("index breadth", True, "502 with a reason and an alternative route")
            else:
                record("index breadth", False, "502 without an explanation")
        else:
            record("index breadth", False, f"HTTP {status}")
    except Exception as exc:
        record("index breadth", False, f"{type(exc).__name__}: {exc}")
    check_endpoint("sectors", "/market/indices/sectors")
    check_endpoint("fundamental", f"/market/fundamental/{REAL_SYMBOL}")
    check_endpoint("income statement", f"/market/fundamental/{REAL_SYMBOL}/income-statement")
    check_endpoint("balance sheet", f"/market/fundamental/{REAL_SYMBOL}/balance-sheet")
    check_endpoint("cash flow", f"/market/fundamental/{REAL_SYMBOL}/cash-flow")
    check_endpoint("stored fundamentals", f"/market/fundamental/{REAL_SYMBOL}/stored")

    # ── data (macro) ──────────────────────────────────────────────────
    check_endpoint("macro exchange rate", "/data/macro/exchange-rate")
    check_endpoint("macro gold", "/data/macro/gold")
    check_endpoint("macro oil", "/data/macro/oil")
    check_endpoint("macro rates", "/data/macro/interest-rates")
    check_endpoint("macro cpi", "/data/macro/cpi")
    check_endpoint("macro summary", "/data/macro/summary")

    # ── forecasting ───────────────────────────────────────────────────
    check_endpoint("forecast compare", f"/forecast/compare/{REAL_SYMBOL}")
    check_endpoint("next session", f"/forecast/next-session/{REAL_SYMBOL}")
    check_endpoint("published forecast", f"/forecast/published/{REAL_SYMBOL}")
    check_endpoint("forecast accuracy", "/forecast/accuracy")
    check_endpoint("forecast accuracy symbol", f"/forecast/accuracy/{REAL_SYMBOL}")

    # ── backtesting ───────────────────────────────────────────────────
    check_endpoint("backtest history", "/backtests/history")
    check_endpoint(
        "multi symbol report",
        "/backtests/multi-symbol-report?symbols=AAPL,MSFT&lookback_days=120",
    )

    # ── admin ─────────────────────────────────────────────────────────
    check_endpoint("admin auto-refresh status", "/admin/auto-refresh/status")

    # ── agent ─────────────────────────────────────────────────────────
    check_endpoint("agent sessions", "/agent/sessions")

    # ── failure paths ─────────────────────────────────────────────────
    print("Failure paths:")
    check_unknown_symbol("unknown symbol: stock detail", f"/stocks/{FAKE_SYMBOL}")
    check_unknown_symbol("unknown symbol: latest", f"/stocks/{FAKE_SYMBOL}/latest")
    check_unknown_symbol("unknown symbol: indicators", f"/stocks/{FAKE_SYMBOL}/indicators")
    check_unknown_symbol("unknown symbol: dashboard", f"/dashboard/{FAKE_SYMBOL}")

    # A malformed body must be rejected cleanly, not with a 500.
    check_endpoint(
        "malformed predict body is rejected",
        "/forecast/predict",
        method="POST",
        body={"symbol": "", "model_name": "lstm"},
        expected_status=422,
    )

    # ── report ────────────────────────────────────────────────────────
    print()
    passed = sum(1 for _, status, _ in results if status == "PASS")
    # Trong biểu thức tạo failed, r lần lượt nhận từng phần tử của results. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    failed = [r for r in results if r[1] == "FAIL"]

    for name, status, detail in results:
        if status == "FAIL":
            print(f"  FAIL  {name:38} {detail}")
    print()
    print(f"{passed}/{len(results)} passed, {len(failed)} failed")

    # Save the full result as JSON so it can be inspected later and a
    # future run can be compared against this one.
    out = {
        "target": BASE,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "failed": len(failed),
        "results": [
            {"name": n, "status": s, "detail": d} for n, s, d in results
        ],
    }
    path = "frontend/logs/anchor-audit/e2e-api-result.json"
    try:
        import pathlib

        p = pathlib.Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {path}")
    except Exception as exc:
        print(f"could not write the result file: {exc}")

    return 1 if failed else 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    sys.exit(main())
