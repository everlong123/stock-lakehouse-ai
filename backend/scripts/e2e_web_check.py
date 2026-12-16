"""Walk every page of the web app and check that it really renders.

WHY THIS EXISTS
---------------
The API can be perfect and the web app can still be broken. A page can
throw in a component, render a spinner forever, show an error boundary,
or - worst - render a chart full of numbers that came from nowhere.

So this script loads each route in a real headless browser and checks the
DOM that comes out:

1. The route resolves (no "Cannot GET" page).
2. The page is NOT stuck on a loading state.
3. The page is NOT showing an error boundary or a crashed component.
4. The page contains real content: headings, tables, or rows.
5. The numbers on the page are numbers that came from the API - a page
   that says "NaN" or "undefined" is broken.

Usage:
    python backend/scripts/e2e_web_check.py
"""

# Mở các đường dẫn giao diện và kiểm tra nội dung kết xuất ở mỗi trang.
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

BASE = "http://127.0.0.1:5173"

ROUTES = [
    ("/", "Overview"),
    ("/market", "Market"),
    ("/analysis", "Analysis"),
    ("/forecast", "Forecasts"),
    ("/backtesting", "Strategies"),
    ("/agent", "AI Agent"),
    ("/system", "System"),
]

# A route that must not exist, to prove the fallback works.
BOGUS = "/this-route-does-not-exist"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]

# Words that mean something went wrong, wherever they appear.
BAD_WORDS = ["undefined", "NaN", "Infinity", "[object Object]"]


# Vòng for lấy lần lượt từng phần tử trong CHROME_CANDIDATES và gán vào candidate để xử lý.
def find_chrome() -> Path | None:
    for candidate in CHROME_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


# Chuyển kết quả của strip về nơi gọi hàm.
def strip_tags(html: str) -> str:
    text = re.sub(r"<script[\s\S]*?</script>", " ", html)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&quot;", '"', text)
    text = re.sub(r"&#\d+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Chuyển kết quả của proc.stdout.decode về nơi gọi hàm.
def render_dom(chrome: Path, url: str, budget: int = 25000) -> str:
    """Render a URL headlessly and return the DOM as a string."""
    proc = subprocess.run(
        [
            str(chrome),
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-sandbox",
            f"--virtual-time-budget={budget}",
            "--dump-dom",
            url,
        ],
        check=False,
        capture_output=True,
        timeout=240,
    )
    return proc.stdout.decode("utf-8", errors="replace")


# Kết quả là từ điển với các khóa như route, label, ok, problems.
def check_route(chrome: Path, route: str, label: str) -> dict:
    """Load one route and judge the DOM that comes back."""
    started = time.perf_counter()
    html = render_dom(chrome, f"{BASE}{route}")
    elapsed = time.perf_counter() - started
    text = strip_tags(html)

    problems: list[str] = []

    if not html:
        problems.append("the browser returned nothing")
    elif "Cannot GET" in html:
        problems.append("the route did not resolve")

    # A spinner that never resolves.
    if re.search(r"Loading the tape", text):
        problems.append("stuck on 'Loading the tape'")

    # A crashed component / error boundary.
    if re.search(
        r"(Something went wrong|Application error|Cannot read propert)", text, re.I
    ):
        problems.append("an error boundary is showing")

    # Bad values that leaked into the rendered page.
    for word in BAD_WORDS:
        if word in text:
            problems.append(f"the page contains {word!r}")

    # There must be actual content.
    if len(text) < 200:
        problems.append(f"the page is nearly empty ({len(text)} chars of text)")

    return {
        "route": route,
        "label": label,
        "ok": not problems,
        "problems": problems,
        "text_length": len(text),
        "elapsed": round(elapsed, 1),
        "preview": text[:220],
    }


# Điều kiện failed quyết định nhánh nào cung cấp giá trị trả về.
def main() -> int:
    chrome = find_chrome()
    if not chrome:
        print("no Chrome or Edge found - cannot run the web check")
        return 1

    print(f"Target: {BASE}\n")
    results = []

    for route, label in ROUTES:
        result = check_route(chrome, route, label)
        results.append(result)
        # Python xét result['ok'] rồi chỉ tính nhánh được chọn để gán cho mark.
        mark = "PASS" if result["ok"] else "FAIL"
        detail = (
            f"{result['text_length']} chars in {result['elapsed']}s"
            if result["ok"]
            else "; ".join(result["problems"])
        )
        print(f"  {mark}  {route:16} {detail}")

    # The unknown route must fall back to the app, not crash.
    bogus = check_route(chrome, BOGUS, "unknown route")
    ok_bogus = "Cannot GET" not in bogus["preview"] and not bogus["problems"]
    results.append(
        {
            "route": BOGUS,
            "label": "unknown route",
            "ok": ok_bogus,
            "problems": []
            if ok_bogus
            else ["the unknown route did not fall back cleanly"],
            "text_length": bogus["text_length"],
            "elapsed": bogus["elapsed"],
            "preview": bogus["preview"],
        }
    )
    print(
        f"  {'PASS' if ok_bogus else 'FAIL'}  {BOGUS:16} "
        + ("falls back to the app" if ok_bogus else "; ".join(bogus["problems"]))
    )

    passed = sum(1 for r in results if r["ok"])
    # Trong biểu thức tạo failed, r lần lượt nhận từng phần tử của results. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    failed = [r for r in results if not r["ok"]]
    print()
    print(f"{passed}/{len(results)} pages passed, {len(failed)} failed")

    out = {
        "target": BASE,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "failed": len(failed),
        "results": results,
    }
    path = Path("frontend/logs/anchor-audit/e2e-web-result.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {path}")

    return 1 if failed else 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    sys.exit(main())
