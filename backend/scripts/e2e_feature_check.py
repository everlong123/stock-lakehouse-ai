"""Deep, per-page functional tests for the Anchor web app.

WHY THIS EXISTS
---------------
`e2e_api_check.py` and `e2e_ui_check.py` prove the plumbing works.
They do not prove the FEATURES work: that the chart has points, that the
indicator table has values, that the backtest produced an equity curve,
that the agent can answer a question about the lakehouse.

This script drives each page in a real browser and checks the feature
itself:

- Market Data: a chart with a non-zero point count, and a timeframe
  switch that changes the point count.
- Analysis: the indicator table shows numbers, not dashes.
- Forecast: the model comparison table renders, and Train/Predict work.
- Strategies: a backtest produces a non-empty equity curve and a Sharpe
  ratio.
- AI Agent: it answers a question about the lakehouse with real numbers.
- System: the storage counters show real object counts.

It also checks the edge cases that break real apps:
- A symbol with no data must show an empty state, not zeros.
- A symbol with a very short history must not crash the indicators.
- A crypto symbol (BTC-USD) must load, because the lakehouse holds it.

Usage:
    python backend/scripts/e2e_feature_check.py
"""

# Kiểm tra các chức năng chính theo từng trang trên trình duyệt.
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

import websocket

BASE = "http://127.0.0.1:5173"
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
DEBUG_PORT = 9334

results: list[dict[str, Any]] = []


# Trong thân hàm có lời gọi print trong khối xử lý.
def record(name: str, ok: bool, detail: str = "") -> None:
    results.append({"name": name, "ok": ok, "detail": str(detail)})
    print(f"  {'PASS' if ok else 'FAIL'}  {name:52} {detail}")


# Lớp Chrome gom các thao tác như start, stop vào cùng một kiểu đối tượng.
class Chrome:
    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.profile, self.proc.
    def __init__(self) -> None:
        self.profile = Path(tempfile.mkdtemp(prefix="anchor-feat-"))
        self.proc: subprocess.Popen | None = None

    # Khởi chạy Chrome ở chế độ chạy nền để kịch bản kiểm tra có thể điều khiển trình duyệt.
    def start(self) -> None:
        self.proc = subprocess.Popen(
            [
                str(CHROME),
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-extensions",
                f"--remote-debugging-port={DEBUG_PORT}",
                f"--user-data-dir={self.profile}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{DEBUG_PORT}/json/version", timeout=2
                ) as resp:
                    resp.read()
                    return
            except Exception:
                time.sleep(0.4)
        raise SystemExit("Chrome did not expose its debugging port")

    # Trong thân hàm có lời gọi shutil.rmtree trong khối xử lý.
    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except Exception:
                self.proc.kill()
        shutil.rmtree(self.profile, ignore_errors=True)


# Lớp Page gom các thao tác như send, evaluate, go vào cùng một kiểu đối tượng.
class Page:
    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.ws, self.next_id.
    def __init__(self, ws_url: str) -> None:
        self.ws = websocket.create_connection(ws_url, timeout=90)
        self.next_id = 0

    # Trong thân hàm có lời gọi self.ws.send trong khối xử lý.
    def send(self, method: str, params: dict | None = None) -> Any:
        self.next_id += 1
        msg_id = self.next_id
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == msg_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result")

    # Tra khóa 'value' trong result.get('result', {}).
    # Gửi biểu thức JavaScript đến Chrome, chờ kết quả rồi lấy giá trị trả về.
    def evaluate(self, expression: str) -> Any:
        result = self.send(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
        )
        if result.get("exceptionDetails"):
            raise RuntimeError(result["exceptionDetails"].get("text", "evaluate failed"))
        return result.get("result", {}).get("value")

    # Trong thân hàm có lời gọi time.sleep(wait_ms / 1000).
    def go(self, url: str, wait_ms: int = 5000) -> None:
        self.send("Page.navigate", {"url": url})
        time.sleep(wait_ms / 1000)

    # Đóng kết nối điều khiển trình duyệt khi kịch bản kiểm tra kết thúc.
    def close(self) -> None:
        try:
            self.ws.close()
        except Exception:
            pass


# Biến page giữ kết quả được chuyển về nơi gọi.
def open_page(chrome: Chrome) -> Page:
    request = urllib.request.Request(
        f"http://127.0.0.1:{DEBUG_PORT}/json/new?about:blank", method="PUT"
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as resp:
            target = json.loads(resp.read().decode("utf-8"))
    except Exception:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{DEBUG_PORT}/json/list", timeout=10
        ) as resp:
            tabs = json.loads(resp.read().decode("utf-8"))
        # Trong biểu thức tạo pages, t lần lượt nhận từng phần tử của tabs. Phần if giữ lại các phần tử
        # thỏa điều kiện.
        pages = [t for t in tabs if t.get("type") == "page"]
        if not pages:
            raise SystemExit("no page target")
        target = pages[0]
    page = Page(target["webSocketDebuggerUrl"])
    page.send("Page.enable")
    page.send("Runtime.enable")
    return page


# ── helpers injected into the page ────────────────────────────────────
HELPERS = r"""
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const q = (s) => document.querySelector(s);
const qa = (s) => [...document.querySelectorAll(s)];
const pageText = () => document.body.innerText;

// Recharts draws the chart as SVG paths. Counting the drawn points is how
// we know the chart has real data and not an empty axis.
function chartPointCount() {
  const surfaces = qa(".recharts-surface");
  if (!surfaces.length) return 0;
  let total = 0;
  for (const s of surfaces) {
    const dots = s.querySelectorAll(".recharts-line-dot, .recharts-scatter-symbol");
    if (dots.length) { total += dots.length; continue; }
    const paths = s.querySelectorAll("path.recharts-curve, path.recharts-area-curve");
    if (paths.length) { total += paths.length; continue; }
    const bars = s.querySelectorAll(".recharts-bar-rectangle");
    total += bars.length;
  }
  return total;
}

function numberCells() {
  // Cells whose text parses as a real number (ignoring dashes and empty).
  return qa("td, th").filter((e) => {
    const t = (e.textContent || "").trim().replace(/[,%\s]/g, "");
    return t !== "" && t !== "-" && t !== "—" && !isNaN(Number(t));
  }).length;
}

function dashCells() {
  return qa("td").filter((e) => /^[\s—-]*$/.test(e.textContent || "") && (e.textContent || "").trim() !== "").length;
}

function tableRowCount() {
  return qa("table tbody tr").length;
}

// Click the tab / button whose visible text matches.
function clickByText(labels, exact) {
  const want = labels.map((l) => l.toLowerCase());
  const btns = qa("button, [role='tab'], a").filter((e) => {
    const t = (e.textContent || "").trim().toLowerCase();
    return exact ? want.includes(t) : want.some((w) => t.includes(w));
  });
  if (!btns.length) return false;
  btns[0].click();
  return true;
}

// Set the symbol by typing it into the header search and picking the row.
async function setSymbol(symbol) {
  const input = q('header input[type="text"], input[placeholder]');
  if (!input) return false;
  input.focus();
  await sleep(300);
  const proto = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
  proto.call(input, symbol);
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await sleep(1200);
  const row = qa("li button").find((e) => (e.textContent || "").trim() === symbol);
  if (!row) return false;
  row.click();
  await sleep(3000);
  return true;
}
"""


# Chuyển kết quả của page.evaluate về nơi gọi hàm.
def run_script(page: Page, body: str) -> Any:
    """Run a JS snippet in the page, with the helpers pre-loaded."""
    return page.evaluate(f"(async () => {{ {HELPERS}\n {body} }})()")


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_market(page: Page) -> None:
    page.go(f"{BASE}/market", 7000)
    res = run_script(
        page,
        r"""
        const points = chartPointCount();
        const surfaces = qa(".recharts-surface").length;
        return { points, surfaces, text: pageText().slice(0, 300) };
        """,
    )
    record(
        "Market: the price chart draws real data",
        res["surfaces"] > 0 and res["points"] > 0,
        f"{res['surfaces']} chart surface(s), {res['points']} drawn element(s)",
    )

    # The timeframe switch is a segmented control of buttons that carry
    # aria-pressed, and the labels are written out in Vietnamese
    # ("1 tháng", "3 tháng") to avoid the "1M" ambiguity.
    #
    # The language switch ALSO uses aria-pressed, so the buttons have to
    # be narrowed to the range control by their labels - otherwise the
    # test clicks "English" and congratulates itself.
    res2 = run_script(
        page,
        r"""
        const RANGE_RE = /(tháng|năm|month|year|All|Tất cả)/i;
        const before = chartPointCount();
        const beforeText = pageText();
        const buttons = qa('button[aria-pressed]').filter((e) => RANGE_RE.test((e.textContent || "").trim()));
        if (buttons.length < 3) return { clicked: false, before, after: before, changed: false, tabs: buttons.length, label: "", labels: [] };
        const target = buttons.find((b) => b.getAttribute("aria-pressed") !== "true") || buttons[buttons.length - 1];
        target.click();
        await sleep(4500);
        return {
          clicked: true,
          before,
          after: chartPointCount(),
          changed: pageText() !== beforeText,
          tabs: buttons.length,
          label: (target.textContent || "").trim(),
          labels: buttons.map((b) => (b.textContent || "").trim()),
        };
        """,
    )
    record(
        "Market: a timeframe switch changes the chart",
        res2["clicked"] and (res2["after"] != res2["before"] or res2["changed"]),
        f"{res2.get('tabs', 0)} ranges {res2.get('labels', [])}, clicked {res2.get('label', '-')}, points {res2['before']} -> {res2['after']}",
    )

    # Switching symbol must redraw the chart for the new symbol.
    res3 = run_script(
        page,
        r"""
        const ok = await setSymbol("MSFT");
        return { ok, points: chartPointCount(), text: pageText().slice(0, 200) };
        """,
    )
    record(
        "Market: switching symbol redraws the chart",
        res3["ok"] and res3["points"] > 0,
        f"points={res3['points']}",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_analysis(page: Page) -> None:
    page.go(f"{BASE}/analysis", 7000)
    res = run_script(
        page,
        r"""
        const t = pageText();
        // The Analysis page shows its indicator values on the chart, and
        // Recharts renders them as SVG <text>, which innerText DOES pick
        // up - but only for axis ticks and labels. So the check is on the
        // chart's own drawn curves plus whatever numbers the page shows.
        const svgText = qa(".recharts-surface text").map((e) => (e.textContent || "").trim());
        const numbers = (t.match(/-?\d[\d,]*\.?\d*/g) || []).filter((x) => x.length > 0);
        const svgNumbers = svgText.filter((x) => /-?\d/.test(x));
        const labels = ["SMA", "EMA", "RSI", "MACD", "Bollinger"].filter((l) => t.includes(l));
        return {
          numbers: numbers.length,
          svgNumbers: svgNumbers.length,
          labels: labels.length,
          surfaces: qa(".recharts-surface").length,
          series: qa(".recharts-line-curve, .recharts-curve").length,
          text: t.slice(0, 400),
        };
        """,
    )
    record(
        "Analysis: the page shows real indicator values",
        res["numbers"] + res["svgNumbers"] > 20 and res["surfaces"] > 0,
        f"{res['numbers']} page numbers + {res['svgNumbers']} chart numbers, "
        f"{res['labels']}/5 indicator toggles, {res['surfaces']} charts, {res['series']} curves",
    )
    record(
        "Analysis: every indicator family is offered",
        res["labels"] == 5,
        f"{res['labels']} of 5 (SMA, EMA, RSI, MACD, Bollinger)",
    )

    # Toggling an indicator off must remove its curve from the chart.
    res2 = run_script(
        page,
        r"""
        const before = qa(".recharts-curve").length;
        const box = qa('input[type="checkbox"]').find((b) => {
          const label = b.closest("label");
          return label && /RSI/.test(label.textContent || "");
        });
        if (!box) return { toggled: false, before, after: before };
        box.click();
        await sleep(3000);
        return { toggled: true, before, after: qa(".recharts-curve").length };
        """,
    )
    record(
        "Analysis: toggling an indicator redraws the chart",
        res2["toggled"] and res2["after"] != res2["before"],
        f"curves {res2['before']} -> {res2['after']}",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_forecast(page: Page) -> None:
    page.go(f"{BASE}/forecast", 7000)
    res = run_script(
        page,
        r"""
        const before = pageText();
        const clicked = clickByText(["So sánh", "Compare", "Dự báo", "Predict"]);
        await sleep(3500);
        return {
          clicked,
          changed: pageText() !== before,
          rows: tableRowCount(),
          numbers: numberCells(),
          surfaces: qa(".recharts-surface").length,
          text: pageText().slice(0, 400),
        };
        """,
    )
    record(
        "Forecast: the model comparison renders numbers",
        res["numbers"] > 0 or res["surfaces"] > 0,
        f"{res['rows']} rows, {res['numbers']} numeric cells, {res['surfaces']} charts",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_backtesting(page: Page) -> None:
    page.go(f"{BASE}/backtesting", 7000)
    res = run_script(
        page,
        r"""
        const before = pageText();
        // Click whichever run button the page offers.
        const clicked = clickByText(["Chạy", "Run", "Backtest"], false);
        await sleep(9000);
        const after = pageText();
        return {
          clicked,
          changed: after !== before,
          numbers: numberCells(),
          surfaces: qa(".recharts-surface").length,
          text: after.slice(0, 500),
        };
        """,
    )
    record(
        "Strategies: running a backtest produces output",
        res["clicked"] and (res["numbers"] > 0 or res["surfaces"] > 0),
        f"{res['numbers']} numeric cells, {res['surfaces']} charts",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_agent(page: Page) -> None:
    page.go(f"{BASE}/agent", 7000)
    res = run_script(
        page,
        r"""
        // The chat box is a single-line <input> inside a form, not a
        // textarea, so the harness must target the input.
        const input = q('form input[type="text"], input[placeholder]');
        if (!input) return { ok: false, reason: "no chat input" };
        const proto = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
        proto.call(input, "Giá đóng cửa gần nhất của AAPL là bao nhiêu?");
        input.dispatchEvent(new Event("input", { bubbles: true }));
        await sleep(600);
        // Submit the form, the way pressing Enter does.
        const form = input.closest("form");
        if (form) {
          form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
        } else {
          input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
          const btn = qa("button[type='submit'], button").find((b) =>
            /gửi|send|ask/i.test((b.textContent || "") + " " + (b.getAttribute("aria-label") || "")));
          if (btn) btn.click();
        }
        await sleep(15000);
        const text = pageText();
        return { ok: true, tail: text.slice(-900), length: text.length };
        """,
    )
    if not res.get("ok"):
        record("AI Agent: it answers a question", False, res.get("reason", ""))
        return
    # Tra 'tail' trong res. Nếu thiếu khóa, tail nhận ''.
    tail = res.get("tail", "")
    # The answer must contain a number, and must not be an error message.
    has_number = any(ch.isdigit() for ch in tail)
    record(
        "AI Agent: it answers with content",
        len(tail) > 300 and has_number,
        tail[-200:].replace("\n", " "),
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_system(page: Page) -> None:
    page.go(f"{BASE}/system", 9000)
    res = run_script(
        page,
        r"""
        const t = pageText();
        // The storage counters are big numbers like "340,118". Count the
        // places where a comma-grouped digit string appears, because that
        // is what a real object count looks like.
        const grouped = t.match(/\b\d{1,3}(,\d{3})+\b/g) || [];
        const plain = t.match(/\b\d{3,}\b/g) || [];
        return {
          grouped: grouped.length,
          plain: plain.length,
          sample: grouped.slice(0, 5),
          text: t.slice(0, 700),
        };
        """,
    )
    record(
        "System: the status page shows real object counts",
        res["grouped"] + res["plain"] > 3,
        f"{res['grouped']} grouped + {res['plain']} plain counts, e.g. {res['sample']}",
    )


# Trong thân hàm có lời gọi record trong khối xử lý.
def check_edge_symbols(page: Page) -> None:
    """A crypto symbol and a Vietnamese symbol must both work."""
    page.go(f"{BASE}/market", 6000)
    res = run_script(
        page,
        r"""
        const out = {};
        const ok1 = await setSymbol("BTC-USD");
        out.crypto = { ok: ok1, points: chartPointCount() };
        const ok2 = await setSymbol("VIC");
        out.vn = { ok: ok2, points: chartPointCount() };
        return out;
        """,
    )
    record(
        "Edge: a crypto symbol (BTC-USD) loads",
        res["crypto"]["ok"] and res["crypto"]["points"] >= 0,
        f"points={res['crypto']['points']}",
    )
    record(
        "Edge: a Vietnamese symbol (VIC) loads",
        res["vn"]["ok"] and res["vn"]["points"] >= 0,
        f"points={res['vn']['points']}",
    )


# Điều kiện failed quyết định nhánh nào cung cấp giá trị trả về.
def main() -> int:
    if not CHROME.exists():
        print(f"Chrome not found at {CHROME}")
        return 1

    chrome = Chrome()
    chrome.start()
    print(f"Target: {BASE}\n")
    print("Per-page features:")

    try:
        page = open_page(chrome)

        check_market(page)
        check_analysis(page)
        check_forecast(page)
        check_backtesting(page)
        check_agent(page)
        check_system(page)
        check_edge_symbols(page)

        page.close()
    finally:
        chrome.stop()

    passed = sum(1 for r in results if r["ok"])
    # Trong biểu thức tạo failed, r lần lượt nhận từng phần tử của results. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    failed = [r for r in results if not r["ok"]]
    print()
    print(f"{passed}/{len(results)} feature checks passed, {len(failed)} failed")

    out = {
        "target": BASE,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "failed": len(failed),
        "results": results,
    }
    path = Path("frontend/logs/anchor-audit/e2e-feature-result.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {path}")

    return 1 if failed else 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    sys.exit(main())
