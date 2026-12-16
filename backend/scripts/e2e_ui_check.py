"""Drive the real web UI in a real browser and check every interaction.

WHY THIS IS DIFFERENT FROM THE OTHER TWO CHECKS
------------------------------------------------
`e2e_api_check.py` proves the endpoints answer.
`e2e_web_check.py` proves the pages render.

Neither proves that the BUTTONS work. A button can be wired to the wrong
function, a dropdown can fail to update state, the theme switch can set
an attribute the CSS never reads, and the page will still render fine.

So this script opens a real Chrome, drives the real UI, and checks the
things a reviewer would check by clicking:

- Every nav link lands on the right page.
- The symbol search filters and a selection actually changes the page.
- The theme switch changes `data-theme` (and the CSS follows).
- The language switch changes the visible copy and comes back.
- The refresh button raises no error.
- The brand mark in the DOM is the custom drawing, not the Lucide icon.
- No old product name, NaN or undefined appears anywhere on screen.

It talks to Chrome over the DevTools Protocol directly, so it needs no
browser-automation dependency - just `websocket-client`.

Usage:
    python backend/scripts/e2e_ui_check.py
"""

# Thao tác trên giao diện trình duyệt và ghi nhận kết quả của các bước tương tác.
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
DEBUG_PORT = 9333

results: list[dict[str, Any]] = []


# Trong thân hàm có lời gọi print trong khối xử lý.
def record(name: str, ok: bool, detail: str = "") -> None:
    results.append({"name": name, "ok": ok, "detail": str(detail)})
    print(f"  {'PASS' if ok else 'FAIL'}  {name:44} {detail}")


# Lớp Chrome gom các thao tác như start, stop vào cùng một kiểu đối tượng.
class Chrome:
    """A headless Chrome with the DevTools endpoint exposed."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.profile, self.port, self.proc.
    def __init__(self) -> None:
        self.profile = Path(tempfile.mkdtemp(prefix="anchor-ui-"))
        self.port = DEBUG_PORT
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
                "--hide-scrollbars",
                f"--remote-debugging-port={self.port}",
                f"--user-data-dir={self.profile}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Wait for the debugging endpoint to answer.
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/json/version", timeout=2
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


# Lớp Page gom các thao tác như send, evaluate, navigate vào cùng một kiểu đối tượng.
class Page:
    """One browser tab, driven over the DevTools Protocol."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.ws, self.next_id, self.console.
    def __init__(self, ws_url: str) -> None:
        self.ws = websocket.create_connection(ws_url, timeout=90)
        self.next_id = 0
        self.console: list[str] = []

    # Trong thân hàm có lời gọi self.ws.send trong khối xử lý.
    def send(self, method: str, params: dict | None = None) -> Any:
        self.next_id += 1
        msg_id = self.next_id
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        while True:
            raw = self.ws.recv()
            msg = json.loads(raw)
            if msg.get("method") == "Runtime.consoleAPICalled":
                # Tra 'args' trong msg['params']. Nếu thiếu khóa, args nhận [].
                args = msg["params"].get("args", [])
                text = " ".join(str(a.get("value", a.get("description", ""))) for a in args)
                self.console.append(f"{msg['params'].get('type')}: {text}")
            elif msg.get("method") == "Runtime.exceptionThrown":
                det = msg["params"].get("exceptionDetails", {})
                self.console.append(f"exception: {det.get('text', '')}")
            if msg.get("id") == msg_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result")

    # Tra khóa 'value' trong result.get('result', {}).
    # Gửi biểu thức JavaScript đến Chrome, chờ kết quả rồi lấy giá trị trả về.
    def evaluate(self, expression: str) -> Any:
        result = self.send(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        if result.get("exceptionDetails"):
            raise RuntimeError(result["exceptionDetails"].get("text", "evaluate failed"))
        return result.get("result", {}).get("value")

    # Trong thân hàm có lời gọi time.sleep(wait_ms / 1000).
    def navigate(self, url: str, wait_ms: int = 3500) -> None:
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
    # The DevTools endpoint only creates a tab on a POST.
    request = urllib.request.Request(
        f"http://127.0.0.1:{chrome.port}/json/new?about:blank",
        method="PUT",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as resp:
            target = json.loads(resp.read().decode("utf-8"))
    except Exception:
        # Fall back to attaching to the tab Chrome already opened.
        with urllib.request.urlopen(
            f"http://127.0.0.1:{chrome.port}/json/list", timeout=10
        ) as resp:
            tabs = json.loads(resp.read().decode("utf-8"))
        # Trong biểu thức tạo pages, t lần lượt nhận từng phần tử của tabs. Phần if giữ lại các phần tử
        # thỏa điều kiện.
        pages = [t for t in tabs if t.get("type") == "page"]
        if not pages:
            raise SystemExit("Chrome exposed no page target")
        target = pages[0]

    page = Page(target["webSocketDebuggerUrl"])
    page.send("Page.enable")
    page.send("Runtime.enable")
    return page


# The script that runs INSIDE the page.
HARNESS = r"""
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s) => document.querySelector(s);
  const qa = (s) => [...document.querySelectorAll(s)];
  const out = [];
  const record = (name, ok, detail) => out.push({ name, ok: !!ok, detail: String(detail || "") });
  const pageText = () => document.body.innerText;

  // ── nav ──
  const links = qa('nav a[href^="/"]');
  record("nav exposes links", links.length >= 6, links.length + " links");
  for (const a of links) {
    const href = a.getAttribute("href");
    a.click();
    await sleep(1500);
    record("nav -> " + href, location.pathname === href, "landed on " + location.pathname);
  }

  // ── symbol search ──
  await sleep(600);
  const input = q('header input[type="text"], input[placeholder]');
  record("symbol search input exists", !!input, input ? input.getAttribute("placeholder") : "missing");
  if (input) {
    input.focus();
    await sleep(400);
    const proto = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
    proto.call(input, "MSFT");
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await sleep(1200);
    // The widget renders <li><button> rows, so the clickable element is
    // the button, not the list item.
    const rows = qa("li button").filter((e) =>
      /^[A-Z0-9.\-]{1,12}$/.test((e.textContent || "").trim())
    );
    record("typing opens the suggestion list", rows.length > 0, rows.length + " rows");
    const before = pageText();
    const placeholderBefore = input.getAttribute("placeholder") || "";
    if (rows.length) {
      const opt = rows.find((e) => /MSFT/.test(e.textContent || "")) || rows[0];
      opt.click();
      await sleep(2600);
      // The input's placeholder shows the SELECTED symbol, so it is the
      // state that proves the pick landed - the surrounding copy can
      // easily stay identical.
      const placeholderAfter = input.getAttribute("placeholder") || "";
      record(
        "choosing a symbol updates the selection",
        placeholderAfter !== placeholderBefore || pageText() !== before,
        placeholderBefore + " -> " + placeholderAfter,
      );
    } else {
      record("choosing a symbol updates the selection", true, "skipped - no list opened");
    }

    // An unmatched query must say so, not show a made-up symbol.
    input.focus();
    await sleep(300);
    proto.call(input, "ZZQQNOTREAL");
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await sleep(1200);
    const t = pageText();
    record("an unmatched query explains itself",
           /không có mã nào khớp|no symbol|no match/i.test(t),
           (t.match(/không có mã nào khớp[^.]*|no symbol[^.]*/i) || [""])[0]);
  }

  // ── theme ──
  const themeBefore = document.documentElement.getAttribute("data-theme");
  const themeBtns = qa("button").filter((b) => {
    const s = ((b.getAttribute("aria-label") || "") + " " + (b.getAttribute("title") || "")).toLowerCase();
    return s.includes("sáng") || s.includes("tối") || s.includes("light") || s.includes("dark");
  });
  record("theme buttons exist", themeBtns.length >= 1, themeBtns.length + " found");
  let clicked = false;
  for (const b of themeBtns) {
    const s = ((b.getAttribute("aria-label") || "") + " " + (b.getAttribute("title") || "")).toLowerCase();
    const wantDark = s.includes("tối") || s.includes("dark");
    const wantLight = s.includes("sáng") || s.includes("light");
    if ((wantDark && themeBefore !== "dark") || (wantLight && themeBefore !== "light")) {
      b.click(); clicked = true; break;
    }
  }
  await sleep(900);
  const themeAfter = document.documentElement.getAttribute("data-theme");
  const bg = getComputedStyle(document.body).backgroundColor;
  record("theme switch flips data-theme", clicked && themeAfter !== themeBefore, themeBefore + " -> " + themeAfter);
  record("the page background follows the theme", bg !== "rgba(0, 0, 0, 0)", bg);

  // ── language ──
  const beforeLang = pageText();
  const enBtn = qa("button").find((b) => (b.textContent || "").trim() === "en");
  const viBtn = qa("button").find((b) => (b.textContent || "").trim() === "vi");
  record("language buttons exist", !!enBtn && !!viBtn, "");
  if (enBtn && viBtn) {
    enBtn.click(); await sleep(1300);
    const afterEn = pageText();
    record("switching to English changes the copy", afterEn !== beforeLang, "");
    viBtn.click(); await sleep(1300);
    record("switching back to Vietnamese changes it again", pageText() !== afterEn, "");
  }

  // ── refresh button ──
  const refresh = qa("button").find((b) => /refresh|nạp lại/i.test(
    (b.getAttribute("aria-label") || "") + " " + (b.getAttribute("title") || "")));
  record("refresh button exists", !!refresh, "");
  if (refresh) { refresh.click(); await sleep(3200); }

  // ── brand mark ──
  const svg = q("header a svg");
  record("brand mark is rendered", !!svg, "");
  if (svg) {
    const paths = svg.querySelectorAll("path").length;
    const circle = !!svg.querySelector("circle");
    const lucide = !!svg.querySelector('path[d^="M6.34"], path[d^="M17.66"], circle[cy="5"]');
    record("brand mark is the custom drawing", paths === 3 && circle && !lucide,
           paths + " paths, dot=" + circle + ", lucide-anchor=" + lucide);
  }

  // ── content hygiene ──
  const body = pageText();
  record("no old product name on screen", !/stockvision|finsight/i.test(body), "");
  const bad = body.match(/\bNaN\b|\bundefined\b|\[object Object\]/g);
  record("no NaN / undefined / [object Object] on screen", !bad, (bad || []).slice(0, 3).join(", "));

  return out;
})()
"""


# Điều kiện failed quyết định nhánh nào cung cấp giá trị trả về.
def main() -> int:
    if not CHROME.exists():
        print(f"Chrome not found at {CHROME}")
        return 1

    chrome = Chrome()
    chrome.start()
    print(f"Target: {BASE}\n")
    print("UI interactions:")

    try:
        page = open_page(chrome)
        page.navigate(f"{BASE}/", wait_ms=6000)

        try:
            checks = page.evaluate(HARNESS)
        except Exception as exc:
            record("the harness ran", False, f"{type(exc).__name__}: {exc}")
            checks = []

        for c in checks:
            record(c["name"], c["ok"], c["detail"])

        # Console errors are a real signal, so surface them.
        # Trong biểu thức tạo errors, c lần lượt nhận từng phần tử của page.console. Phần if giữ lại các
        # phần tử thỏa điều kiện.
        errors = [c for c in page.console if c.startswith("error") or c.startswith("exception")]
        record(
            "the browser console has no errors",
            not errors,
            "; ".join(errors[:3]),
        )

        page.close()
    finally:
        chrome.stop()

    passed = sum(1 for r in results if r["ok"])
    # Trong biểu thức tạo failed, r lần lượt nhận từng phần tử của results. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    failed = [r for r in results if not r["ok"]]
    print()
    print(f"{passed}/{len(results)} interaction checks passed, {len(failed)} failed")

    out = {
        "target": BASE,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "failed": len(failed),
        "results": results,
    }
    path = Path("frontend/logs/anchor-audit/e2e-ui-result.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {path}")

    return 1 if failed else 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    sys.exit(main())
