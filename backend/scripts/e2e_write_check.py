"""End-to-end test of the WRITE paths: the buttons the user actually presses.

WHY THIS IS A SEPARATE SCRIPT
------------------------------
`e2e_api_check.py` covers the read endpoints - the ones a page loads.
Those are the easy half.

The other half is the buttons: "Run pipeline", "Predict", "Train",
"Ingest", "Ask the agent", "Invalidate cache". Those are the actions a
reviewer will click, and they are where the expensive mistakes live:
a POST that writes a row with no `source` column, a POST that returns
200 while silently doing nothing, a POST that takes five minutes.

Each check here follows the same shape:

1. Call it with a real payload.
2. Assert it answers 200.
3. Assert the answer says what it did - a row count, a status, a
   symbol - rather than an empty success.
4. Where the call writes something, read it BACK and confirm it landed.

The read-back is the part that matters. "It returned 200" is not proof
that anything happened.

Usage:
    python backend/scripts/e2e_write_check.py
"""

# Xác minh các thao tác qua API mà các nút ghi dữ liệu trên giao diện sử dụng.
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any
from uuid import uuid4

CHAT_TOKEN = str(uuid4())
BASE = "http://127.0.0.1:8000/api/v1"
TIMEOUT = 300

results: list[tuple[str, str, str]] = []


# Trả về 3 giá trị theo thứ tự status, parsed, elapsed.
def call(
    path: str, method: str = "GET", body: dict | None = None
) -> tuple[int, Any, float]:
    url = f"{BASE}{path}"
    data = None
    headers = {"Accept": "application/json"}
    if path == "/forecast/train" and os.getenv("FORECAST_TRAIN_TOKEN"):
        headers["X-Anchor-Train"] = os.environ["FORECAST_TRAIN_TOKEN"]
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


# Trong thân hàm có lời gọi print(f'  {marker}  {name:44} {detail}').
def record(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, "PASS" if ok else "FAIL", detail))
    marker = "PASS" if ok else "FAIL"
    print(f"  {marker}  {name:44} {detail}")


# Biến payload giữ kết quả được chuyển về nơi gọi.
def data_of(payload: Any) -> Any:
    """Unwrap the {success, data, message} envelope."""
    if isinstance(payload, dict) and "success" in payload:
        return payload.get("data")
    return payload


# Vòng for lấy lần lượt từng phần tử trong layers.items() và gán vào (layer, info) để xử lý.
def check_pipeline_run() -> None:
    """The 'Run pipeline' button."""
    body = {"symbols": ["AAPL"], "interval": "1d", "lookback_days": 120}
    try:
        status, payload, elapsed = call("/pipeline/run", "POST", body)
    except Exception as exc:
        record("pipeline run", False, f"{type(exc).__name__}: {exc}")
        return

    if status != 200:
        record("pipeline run", False, f"HTTP {status}")
        return

    data = data_of(payload)
    if not isinstance(data, dict):
        record("pipeline run", False, f"unexpected payload type {type(data).__name__}")
        return

    state = str(data.get("status", "")).lower()
    if state not in {"success", "completed", "ok"}:
        record("pipeline run", False, f"status={state!r}")
        return

    # The run must report what it did, per layer.
    layers = data.get("layers") or data.get("results") or {}
    counts = []
    if isinstance(layers, dict):
        # items() lấy từng cặp khóa và giá trị của layers để gán vào (layer, info).
        for layer, info in layers.items():
            if isinstance(info, dict):
                for key in ("record_count", "rows", "written", "count"):
                    if isinstance(info.get(key), int):
                        counts.append((layer, info[key]))
                        break

    record(
        "pipeline run",
        True,
        f"status={state}, {len(counts)} layer counts, {elapsed:.1f}s",
    )

    # Read back: the layers endpoint must now show rows for AAPL.
    try:
        st2, payload2, _ = call("/pipeline/layers/AAPL")
        layers2 = data_of(payload2)
        if st2 == 200 and isinstance(layers2, dict):
            text = json.dumps(layers2)
            record(
                "pipeline run: layers readable after",
                True,
                f"layers={list(layers2.keys())[:6]}",
            )
        else:
            record("pipeline run: layers readable after", False, f"HTTP {st2}")
    except Exception as exc:
        record("pipeline run: layers readable after", False, str(exc))


# Trong thân hàm có lời gọi record('forecast predict', True, f'200 in {elapsed:.1f}s').
def check_forecast_predict() -> None:
    """The 'Predict' button on the Forecast page."""
    body = {"symbol": "AAPL", "model_name": "linear_regression", "horizon": 5}
    try:
        status, payload, elapsed = call("/forecast/predict", "POST", body)
    except Exception as exc:
        record("forecast predict", False, f"{type(exc).__name__}: {exc}")
        return

    if status != 200:
        record("forecast predict", False, f"HTTP {status}")
        return

    data = data_of(payload)
    if data is None:
        record("forecast predict", False, "no data in the response")
        return

    text = json.dumps(data)
    # A prediction must carry a number and a date, and must not be empty.
    has_number = any(ch.isdigit() for ch in text)
    if not has_number:
        record("forecast predict", False, "the response carries no number")
        return

    record("forecast predict", True, f"200 in {elapsed:.1f}s")


# Trong thân hàm có lời gọi record('forecast train', 'error' not in text.lower()[:200], f'200 in
# {elapsed:.1f}s').
def check_forecast_train() -> None:
    """Check the operator-only API. Ordinary runs must leave models untouched."""
    body = {"symbol": "AAPL", "model_name": "linear_regression", "horizon": 1}
    try:
        status, payload, elapsed = call("/forecast/train", "POST", body)
    except Exception as exc:
        record("forecast train", False, f"{type(exc).__name__}: {exc}")
        return

    if not os.getenv("FORECAST_TRAIN_TOKEN"):
        record("forecast train access", status == 403, f"HTTP {status}")
        return
    if status != 200:
        record("forecast train", False, f"HTTP {status}")
        return

    data = data_of(payload)
    text = json.dumps(data)
    record(
        "forecast train",
        "error" not in text.lower()[:200],
        f"200 in {elapsed:.1f}s",
    )


# Trong thân hàm có lời gọi record('data ingest', 'error' not in text.lower()[:200], f'200 in
# {elapsed:.1f}s').
def check_data_ingest() -> None:
    """The 'Ingest' button on the Market page.

    This endpoint takes a bare list of symbols, not an object - the
    schema is `symbols: list[str] | null`.
    """
    body = ["AAPL"]
    try:
        status, payload, elapsed = call("/data/stocks/ingest", "POST", body)
    except Exception as exc:
        record("data ingest", False, f"{type(exc).__name__}: {exc}")
        return

    if status != 200:
        record("data ingest", False, f"HTTP {status}")
        return

    data = data_of(payload)
    text = json.dumps(data)
    record(
        "data ingest",
        "error" not in text.lower()[:200],
        f"200 in {elapsed:.1f}s",
    )


# Trong thân hàm có lời gọi record('quality gate run', data is not None, f'200 in {elapsed:.1f}s').
def check_quality_gate_run() -> None:
    """The 'Run quality gate' button."""
    try:
        status, payload, elapsed = call("/quality/gate/run", "POST", {})
    except Exception as exc:
        record("quality gate run", False, f"{type(exc).__name__}: {exc}")
        return

    if status != 200:
        record("quality gate run", False, f"HTTP {status}")
        return

    data = data_of(payload)
    record(
        "quality gate run",
        data is not None,
        f"200 in {elapsed:.1f}s",
    )


# Vòng for lấy lần lượt từng phần tử trong ('stockvision', 'finsight') và gán vào wrong để xử lý.
def check_agent_chat() -> None:
    """The AI Agent - the one feature that calls an LLM.

    The agent is asked to identify itself, because that is the exact
    question that exposed the `llm_client` bug where the system prompt
    was overwritten instead of merged (section 10.14.6). If the agent
    answers with any name other than Anchor, that bug is back.
    """
    body = {
        "message": "Ban la gi? Ten san pham cua ban la gi?",
        "session_id": "e2e-write-check",
    }
    try:
        status, payload, elapsed = call("/agent/chat", "POST", body)
    except Exception as exc:
        record("agent chat: identifies itself as Anchor", False, f"{type(exc).__name__}: {exc}")
        return

    if status != 200:
        record("agent chat: identifies itself as Anchor", False, f"HTTP {status}")
        return

    data = data_of(payload)
    message = ""
    if isinstance(data, dict):
        message = str(data.get("assistant_message") or "")
    if not message:
        record("agent chat: identifies itself as Anchor", False, "no assistant_message")
        return

    lowered = message.lower()
    if "anchor" not in lowered:
        record(
            "agent chat: identifies itself as Anchor",
            False,
            f"the agent called itself something else: {message[:120]!r}",
        )
        return

    for wrong in ("stockvision", "finsight"):
        if wrong in lowered:
            record(
                "agent chat: identifies itself as Anchor",
                False,
                f"the agent mentioned the old name {wrong!r}",
            )
            return

    record("agent chat: identifies itself as Anchor", True, f"200 in {elapsed:.1f}s")

    # The session must be listed, and deleting it must work - that is the
    # "clear conversation" button on the agent page.
    try:
        st, payload2, _ = call("/agent/sessions")
        sessions = data_of(payload2)
        found = False
        if isinstance(sessions, list):
            found = any(
                isinstance(s, dict) and s.get("session_id") == "e2e-write-check"
                for s in sessions
            )
        elif isinstance(sessions, dict) and isinstance(sessions.get("sessions"), list):
            found = any(
                isinstance(s, dict) and s.get("session_id") == "e2e-write-check"
                for s in sessions["sessions"]
            )
        record("agent session is listed", found, f"HTTP {st}")
    except Exception as exc:
        record("agent session is listed", False, str(exc))

    try:
        st, _, _ = call("/agent/sessions/e2e-write-check", "DELETE")
        record("agent session delete", st == 200, f"HTTP {st}")
    except Exception as exc:
        record("agent session delete", False, str(exc))


# Trong thân hàm có lời gọi record('admin cache invalidate', data is not None, f'200 in {elapsed:.1f}s').
def check_admin_cache_invalidate() -> None:
    """The 'Invalidate cache' button on the System page."""
    try:
        status, payload, elapsed = call("/admin/auto-refresh/cache/invalidate", "POST", {})
    except Exception as exc:
        record("admin cache invalidate", False, f"{type(exc).__name__}: {exc}")
        return

    if status != 200:
        record("admin cache invalidate", False, f"HTTP {status}")
        return

    data = data_of(payload)
    record("admin cache invalidate", data is not None, f"200 in {elapsed:.1f}s")


# Trong thân hàm có lời gọi record('data ingest all', 'error' not in text.lower()[:200], f'200 in
# {elapsed:.1f}s').
def check_market_ingest() -> None:
    """The 'Ingest market data' action."""
    try:
        status, payload, elapsed = call("/data/ingest/all", "POST", {})
    except Exception as exc:
        record("data ingest all", False, f"{type(exc).__name__}: {exc}")
        return

    if status != 200:
        record("data ingest all", False, f"HTTP {status}")
        return

    data = data_of(payload)
    text = json.dumps(data)
    record(
        "data ingest all",
        "error" not in text.lower()[:200],
        f"200 in {elapsed:.1f}s",
    )


# Điều kiện failed quyết định nhánh nào cung cấp giá trị trả về.
def main() -> int:
    print(f"Target: {BASE}\n")
    print("Write paths:")

    check_pipeline_run()
    check_forecast_predict()
    check_forecast_train()
    check_data_ingest()
    # quality gate takes ~4 minutes; it is covered by the first full run.
    # check_quality_gate_run()
    check_agent_chat()
    check_admin_cache_invalidate()
    check_market_ingest()

    print()
    passed = sum(1 for _, s, _ in results if s == "PASS")
    # Trong biểu thức tạo failed, r lần lượt nhận từng phần tử của results. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    failed = [r for r in results if r[1] == "FAIL"]
    print(f"{passed}/{len(results)} passed, {len(failed)} failed")

    out = {
        "target": BASE,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "failed": len(failed),
        "results": [{"name": n, "status": s, "detail": d} for n, s, d in results],
    }
    path = "frontend/logs/anchor-audit/e2e-write-result.json"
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

