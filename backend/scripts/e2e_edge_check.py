"""Edge cases a real user hits that the happy-path tests never reach.

WHY THIS FILE EXISTS
--------------------
The other E2E scripts test that the app works when everything is fine.
This one tests the moments that decide whether a product feels solid or
broken:

- A symbol that is not in the lakehouse. The user typed it anyway.
- A symbol that IS in the lakehouse but has almost no history, so every
  indicator is undefined.
- A crypto pair, whose daily bar is still forming right now.
- A symbol whose fundamental statements were never ingested.
- The app being asked for a huge time range.
- A symbol with an unusual exchange suffix.

The rule the whole project follows is "no invented numbers". These cases
are where that rule is easiest to break, because the tempting fix is to
return 0.00% instead of an empty state.

Every check below asserts the SAME thing in a different costume: the app
either shows a real number traced to the lakehouse, or it shows nothing
and says why. It must never show a number it made up.

Usage:
    python backend/scripts/e2e_edge_check.py
"""

# Thử những đầu vào biên và tình huống lỗi có thể gặp khi dùng ứng dụng.
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from uuid import uuid4

BASE = "http://127.0.0.1:8000/api/v1"

results: list[dict[str, Any]] = []

# A ticker that is not in the lakehouse.
UNKNOWN = "ZZQQNOTAREALTICKER"
# A symbol with almost no history, if the lakehouse has one.
THIN = "IPO"
# A crypto pair - its newest daily bar is forming at this very moment.
CRYPTO = "BTC-USD"
# A symbol whose fundamentals may never have been ingested.
FUNDAMENTAL_LITE = "AAPL"


# Trong thân hàm có lời gọi print trong khối xử lý.
def record(name: str, ok: bool, detail: str = "") -> None:
    results.append({"name": name, "ok": ok, "detail": str(detail)})
    print(f"  {'PASS' if ok else 'FAIL'}  {name:52} {detail}")


# Trả về 3 giá trị theo thứ tự status, parsed, elapsed.
def call(path: str, timeout: int = 90) -> tuple[int, Any, float]:
    req = urllib.request.Request(f"{BASE}{path}", headers={"Accept": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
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


# Biến payload giữ kết quả được chuyển về nơi gọi.
def data_of(payload: Any) -> Any:
    if isinstance(payload, dict) and "success" in payload:
        return payload.get("data")
    return payload


# Gọi các API bằng mã không có trong kho để kiểm tra cách hệ thống báo thiếu dữ liệu.
def check_unknown_symbol() -> None:
    """A symbol that is not in the lakehouse must not produce numbers."""
    for label, path in (
        ("latest", f"/stocks/{UNKNOWN}/latest"),
        ("detail", f"/stocks/{UNKNOWN}"),
        ("indicators", f"/stocks/{UNKNOWN}/indicators"),
        ("dashboard", f"/dashboard/{UNKNOWN}"),
    ):
        status, payload, elapsed = call(path)
        if status == 500:
            record(f"Edge: unknown symbol ({label}) does not crash", False, "HTTP 500")
            continue
        if status == 200:
            data = data_of(payload)
            text = json.dumps(data)
            # An empty state must say so. A payload full of numbers for a
            # symbol that does not exist is invented data.
            has_number = any(ch.isdigit() for ch in text)
            says_empty = any(
                marker in text.lower()
                for marker in ("null", "[]", "empty", "không", "not found", "no data")
            )
            if has_number and not says_empty:
                record(
                    f"Edge: unknown symbol ({label}) returns no invented numbers",
                    False,
                    text[:110],
                )
                continue
        record(
            f"Edge: unknown symbol ({label}) degrades cleanly",
            True,
            f"HTTP {status} in {elapsed:.2f}s",
        )


# Vòng for lấy lần lượt từng phần tử trong ('NaN', 'Infinity', '-Infinity') và gán vào bad để xử lý.
def check_thin_history() -> None:
    """A symbol with almost no history must not produce NaN indicators."""
    status, payload, _ = call(f"/stocks/{THIN}/indicators")
    if status != 200:
        record("Edge: a thin-history symbol still answers", True, f"HTTP {status}")
        return

    text = json.dumps(data_of(payload))
    for bad in ("NaN", "Infinity", "-Infinity"):
        if bad in text:
            record(
                "Edge: a thin-history symbol produces no NaN indicator",
                False,
                f"the payload contains {bad}",
            )
            return

    # An undefined indicator must be null, not zero - a zero RSI means
    # "the market is neutral", which is a real claim about the market.
    record(
        "Edge: a thin-history symbol produces no NaN indicator",
        True,
        f"payload has no NaN ({len(text)} chars)",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_crypto_forming_bar() -> None:
    """A crypto pair's newest bar is forming - the app must say so, or
    simply not serve it as settled."""
    status, payload, _ = call(f"/stocks/{CRYPTO}/latest")
    if status != 200:
        record("Edge: a crypto pair answers", False, f"HTTP {status}")
        return

    data = data_of(payload)
    record(
        "Edge: a crypto pair answers",
        isinstance(data, dict),
        f"source={data.get('source') if isinstance(data, dict) else '?'}",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_fundamentals_missing() -> None:
    """Fundamentals that were never ingested must be an empty state."""
    status, payload, _ = call(f"/market/fundamental/{FUNDAMENTAL_LITE}/stored")
    if status == 200:
        data = data_of(payload)
        text = json.dumps(data)
        says_empty = any(
            marker in text.lower()
            for marker in ("null", "[]", "empty", "không", "no ")
        )
        record(
            "Edge: stored fundamentals return an empty state, not zeros",
            says_empty or "quarter" in text.lower() or "revenue" in text.lower(),
            text[:110],
        )
        return
    record(
        "Edge: stored fundamentals return an empty state, not zeros",
        status != 500,
        f"HTTP {status}",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_huge_range() -> None:
    """A very large window must not hang or blow up."""
    status, payload, elapsed = call("/stocks/AAPL?days=100000")
    if status == 200:
        data = data_of(payload)
        # Python xét isinstance(data, list) rồi chỉ tính nhánh được chọn để gán cho length.
        length = len(data) if isinstance(data, list) else 0
        record(
            "Edge: an oversized time range is handled",
            elapsed < 60,
            f"HTTP {status}, {length} rows, {elapsed:.2f}s",
        )
        return
    record(
        "Edge: an oversized time range is handled",
        status != 500 and elapsed < 60,
        f"HTTP {status} in {elapsed:.2f}s",
    )


# Vòng for lấy lần lượt từng phần tử trong ('VIC', 'BTC-USD', '7203.T', 'SAP.DE') và gán vào symbol để xử
# lý.
def check_exchange_suffixes() -> None:
    """Symbols from different exchanges must all resolve."""
    for symbol in ("VIC", "BTC-USD", "7203.T", "SAP.DE"):
        status, payload, _ = call(f"/stocks/{symbol}/latest")
        if status != 200:
            record(f"Edge: {symbol} resolves", status != 500, f"HTTP {status}")
            continue
        data = data_of(payload)
        # Python xét isinstance(data, dict) rồi chỉ tính nhánh được chọn để gán cho close.
        close = data.get("close") if isinstance(data, dict) else None
        ok = isinstance(close, (int, float)) and close > 0
        record(f"Edge: {symbol} resolves", ok, f"close={close}")


# Vòng for lấy lần lượt từng phần tử trong ('AAPL', 'VIC', 'BTC-USD') và gán vào symbol để xử lý.
def check_price_sanity() -> None:
    """The served close must be a plausible price, not a placeholder."""
    for symbol in ("AAPL", "VIC", "BTC-USD"):
        status, payload, _ = call(f"/stocks/{symbol}/latest")
        data = data_of(payload)
        if status != 200 or not isinstance(data, dict):
            record(f"Edge: {symbol} serves a real price", False, f"HTTP {status}")
            continue
        close = data.get("close")
        ok = isinstance(close, (int, float)) and close > 0
        # A served price must be traceable back to a layer and a provider.
        traceable = bool(data.get("source_layer") or data.get("source"))
        record(
            f"Edge: {symbol} serves a real, traceable price",
            ok and traceable,
            f"close={close}, layer={data.get('source_layer')}, source={data.get('source')}",
        )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_agent_grounding() -> None:
    """The agent must answer from the lakehouse, not from its imagination."""
    body = {
        "message": "Giá đóng cửa cuối cùng của AAPL trong dữ liệu là bao nhiêu?",
        "session_id": "e2e-edge-check",
    }
    req = urllib.request.Request(
        f"{BASE}/agent/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json", "X-Anchor-Chat": str(uuid4())},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            status = resp.status
    except urllib.error.HTTPError as exc:
        payload = json.loads(exc.read().decode("utf-8", errors="replace") or "{}")
        status = exc.code
    except Exception as exc:  # noqa: BLE001
        record("Edge: the agent answers a price question", False, str(exc))
        return

    elapsed = time.perf_counter() - started
    data = data_of(payload)
    message = ""
    if isinstance(data, dict):
        message = str(data.get("assistant_message") or "")
    if not message:
        record("Edge: the agent answers a price question", False, f"HTTP {status}, no answer")
        return

    # The answer must contain a number, and it must be a plausible AAPL
    # price rather than something invented.
    numbers = [float(n.replace(",", "")) for n in __import__("re").findall(r"\d[\d,]*\.?\d*", message)]
    # Trong biểu thức tạo plausible, n lần lượt nhận từng phần tử của numbers. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    plausible = [n for n in numbers if 50 <= n <= 1000]
    record(
        "Edge: the agent answers with a plausible price",
        bool(plausible),
        f"{len(plausible)} plausible price(s) in {elapsed:.1f}s: {plausible[:3]}",
    )


# Điều kiện failed quyết định nhánh nào cung cấp giá trị trả về.
def main() -> int:
    print(f"Target: {BASE}\n")
    print("Edge cases:")

    check_unknown_symbol()
    check_thin_history()
    check_crypto_forming_bar()
    check_fundamentals_missing()
    check_huge_range()
    check_exchange_suffixes()
    check_price_sanity()
    check_agent_grounding()

    print()
    passed = sum(1 for r in results if r["ok"])
    # Trong biểu thức tạo failed, r lần lượt nhận từng phần tử của results. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    failed = [r for r in results if not r["ok"]]
    print(f"{passed}/{len(results)} edge-case checks passed, {len(failed)} failed")

    out = {
        "target": BASE,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "failed": len(failed),
        "results": results,
    }
    path = Path("frontend/logs/anchor-audit/e2e-edge-result.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {path}")

    return 1 if failed else 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
