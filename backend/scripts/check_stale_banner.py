"""Prove the stale-data banner actually renders, with the real browser.

WHY THIS SCRIPT EXISTS
----------------------
The banner on the System Status page only appears when the backend says
the lakehouse is a stale snapshot. MinIO is healthy most of the time, so
the real endpoint never returns that warning - and a component that is
never exercised is a component that breaks silently.

HOW TO RUN IT
-------------
The backend must genuinely be in local-fallback mode, otherwise the
banner is correctly absent and this script FAILS. To put it there
without touching the real MinIO data:

    # 1. start a backend whose MinIO endpoint points at a closed port
    cd backend
    $env:WARM_LAYER_COUNTS_ON_START="false"
    $env:AUTO_REFRESH_ENABLED="false"
    $env:MINIO_ENDPOINT="127.0.0.1:19999"
    .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

    # 2. run this script from the project root
    python backend/scripts/check_stale_banner.py

    # 3. restart the backend normally afterwards
    Remove-Item Env:\\MINIO_ENDPOINT
    .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

WHAT IT PROVES
--------------
The response comes from the production code path - the real fallback,
not a mock - and the browser is a real Chrome. The backend's own wording
must reach the screen verbatim, because this project never invents a
reason and must not paraphrase one either.

Run from the project root:

    python backend/scripts/check_stale_banner.py
"""

# Mở giao diện và kiểm tra cảnh báo rằng dữ liệu thị trường đã cũ thực sự xuất hiện.
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

FRONTEND = "http://127.0.0.1:5173/system"

failures: list[str] = []


# Trong thân hàm có lời gọi print trong khối xử lý.
def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name:44} {detail}")
    if not ok:
        failures.append(name)


# Vòng for lấy lần lượt từng phần tử trong candidates và gán vào path để xử lý.
def find_chrome() -> Path | None:
    candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


# Trong thân hàm có lời gọi print('all checks passed').
def main() -> int:
    chrome = find_chrome()
    if chrome is None:
        print("  no Chrome/Edge found")
        return 1
    try:
        import websocket
    except ImportError:
        print("  websocket-client is not installed; run:")
        print("    .\\backend\\.venv\\Scripts\\python.exe -m pip install websocket-client")
        return 1

    # Fail early with an actionable message when the backend is healthy.
    # The banner is correctly ABSENT in that case, and reporting five
    # vague failures would hide the real cause.
    try:
        status = json.loads(
            urllib.request.urlopen(
                "http://127.0.0.1:8000/api/v1/system/status", timeout=120
            ).read()
        )
    except Exception as exc:  # noqa: BLE001
        print(f"  could not reach the backend: {exc}")
        return 1

    if not status.get("data", {}).get("data_freshness_warning"):
        print("  the backend is NOT in local-fallback mode, so the banner is")
        print("  correctly absent. See the docstring for how to put it there.")
        print(f"  storage_backend = {status.get('data', {}).get('storage_backend')}")
        return 1

    port = 9511
    profile = Path.home() / ".cursor" / "tmp" / "stale-banner-profile"
    profile.mkdir(parents=True, exist_ok=True)

    proc = subprocess.Popen(
        [
            str(chrome),
            "--headless=new",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile}",
            "--no-first-run",
            "--disable-gpu",
            "--window-size=1600,1400",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(5)

    try:
        targets = json.loads(
            urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10).read()
        )
        page = next(t for t in targets if t.get("type") == "page")
        ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30)

        msg_id = 0

        # Trong thân hàm có lời gọi ws.send trong khối xử lý.
        def send(method: str, params: dict | None = None) -> dict:
            nonlocal msg_id
            msg_id += 1
            ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
            while True:
                reply = json.loads(ws.recv())
                if reply.get("id") == msg_id:
                    return reply.get("result", {})

        # Tra khóa 'value' trong result.get('result', {}).
        # Gửi biểu thức JavaScript đến Chrome, chờ kết quả rồi lấy giá trị trả về.
        def evaluate(expression: str, await_promise: bool = False):
            result = send(
                "Runtime.evaluate",
                {
                    "expression": expression,
                    "awaitPromise": await_promise,
                    "returnByValue": True,
                },
            )
            return result.get("result", {}).get("value")

        send("Page.enable")
        send("Runtime.enable")
        send("Page.navigate", {"url": FRONTEND})
        time.sleep(20)

        text = evaluate("document.body.innerText") or ""
        dom = evaluate("document.documentElement.outerHTML") or ""

        # The backend's own wording must reach the screen verbatim.
        check(
            "the backend's warning text is on screen",
            "Start MinIO to serve current data" in text,
        )
        check(
            "the warning explains the data is a snapshot",
            "snapshot" in text.lower(),
        )
        check(
            "a heading marks the banner",
            "out of date" in text.lower() or "Dữ liệu có thể đã cũ" in text,
        )
        check(
            "the banner has role=alert for screen readers",
            'role="alert"' in dom,
        )
        check(
            "the warning icon is rendered",
            # Lucide renamed AlertTriangle to TriangleAlert in newer
            # releases, so both class names are accepted here.
            "lucide-alert-triangle" in dom.lower()
            or "lucide-triangle-alert" in dom.lower(),
        )
        check(
            "the banner uses the negative colour",
            "text-negative" in dom,
        )
        check(
            "no error boundary was hit",
            "Something went wrong" not in text,
        )

        # The regression this whole change is about: `local_storage_mode`
        # must NOT count as a healthy status any more.
        source = Path("frontend/src/pages/SystemStatus.tsx").read_text(encoding="utf-8")
        check(
            "'local_storage_mode' is not a healthy status",
            '"local_storage_mode",' not in source and "'local_storage_mode'," not in source,
        )
        check(
            "the banner is wired to the backend field",
            "data_freshness_warning" in source,
        )

        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    print()
    if failures:
        print(f"{len(failures)} check(s) FAILED: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
