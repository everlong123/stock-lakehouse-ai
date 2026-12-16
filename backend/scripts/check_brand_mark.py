"""Check that the Anchor brand mark is legible and consistent.

Two things can go wrong with a mark this small, and neither is caught by
a type-checker:

1. The favicon and the React component can drift apart - someone edits
   one and forgets the other. The reader then sees one mark in the tab
   and a different one in the header.
2. The mark can become illegible at 20px. It is a line, a dot and a
   curve; at that size a stray overlap turns the whole thing into a
   scribble.

This script parses both real files, checks the geometry, and renders the
favicon at the sizes that matter so the result can be looked at.

Usage:
    python backend/scripts/check_brand_mark.py
"""

# Đọc các thành phần hiển thị thương hiệu và so tính nhất quán ở những vị trí sử dụng.
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPONENT = ROOT / "frontend" / "src" / "components" / "common" / "BrandMark.tsx"
FAVICON = ROOT / "frontend" / "public" / "favicon.svg"
OUT_DIR = ROOT / "frontend" / "logs" / "anchor-audit"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]

# The path data of each shape, in the order they appear in the component.
# The dot is a <circle>, not a <path>, so it is handled separately.
SHAPE_ORDER = ["price line", "stem", "baseline"]


# Vòng for lấy lần lượt từng phần tử trong CHROME_CANDIDATES và gán vào candidate để xử lý.
def find_chrome() -> Path | None:
    for candidate in CHROME_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


# Chuyển kết quả của re.findall về nơi gọi hàm.
def component_paths() -> list[str]:
    """The `d="..."` of every path in the React component, in order."""
    source = COMPONENT.read_text(encoding="utf-8")
    return re.findall(r'<path d="([^"]+)"', source)


# Trả về 3 giá trị theo thứ tự float(match.group(1)), float(match.group(2)), float(match.group(3)).
def component_dot() -> tuple[float, float, float]:
    """The (cx, cy, r) of the filled circle in the React component."""
    source = COMPONENT.read_text(encoding="utf-8")
    match = re.search(
        r'<circle cx="([\d.]+)" cy="([\d.]+)" r="([\d.]+)"', source
    )
    if not match:
        raise SystemExit(f"could not find the anchor dot in {COMPONENT}")
    return (float(match.group(1)), float(match.group(2)), float(match.group(3)))


# Chuyển kết quả của re.findall về nơi gọi hàm.
def favicon_paths() -> list[str]:
    """The `d="..."` of every path in the favicon, in order."""
    source = FAVICON.read_text(encoding="utf-8")
    return re.findall(r'<path d="([^"]+)"', source)


# Biến points giữ kết quả được chuyển về nơi gọi.
def normalise(path: str, scale: float, dx: float = 0.0, dy: float = 0.0) -> list[tuple[float, float]]:
    """Turn a path `d` into points, scaled and translated into one space."""
    numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", path)]
    points: list[tuple[float, float]] = []
    for index in range(0, len(numbers) - 1, 2):
        points.append(
            ((numbers[index] + dx) * scale, (numbers[index + 1] + dy) * scale)
        )
    return points


# Biến problems giữ kết quả được chuyển về nơi gọi.
def check_geometry() -> list[str]:
    """Return a list of problems. Empty means the mark is fine."""
    problems: list[str] = []

    comp = component_paths()
    fav = favicon_paths()
    if len(comp) != 3:
        problems.append(
            f"expected 3 paths in the component (line, stem, baseline), found {len(comp)}"
        )
    if len(fav) != 3:
        problems.append(f"expected 3 paths in the favicon, found {len(fav)}")

    if len(comp) == 3 and len(fav) == 3:
        # The favicon is the component's 24-unit box scaled by 32/24.
        scale = 32 / 24
        for name, comp_path, fav_path in zip(SHAPE_ORDER, comp, fav):
            # The order in the component is line, shank, arms; in the favicon
            # it is the same. Scale the component into favicon space and
            # compare the point sets.
            scaled = normalise(comp_path, scale)
            target = normalise(fav_path, 1.0)
            if len(scaled) != len(target):
                problems.append(
                    f"{name}: component has {len(scaled)} points, favicon has {len(target)}"
                )
                continue
            worst = max(
                (abs(a[0] - b[0]) + abs(a[1] - b[1])) for a, b in zip(scaled, target)
            )
            if worst > 0.35:
                problems.append(
                    f"{name}: component and favicon differ by {worst:.2f} units - they have drifted"
                )

    cx, cy, r = component_dot()
    # The dot must sit above the shank, not on it, or the two merge.
    if r < 2.0:
        problems.append(f"the anchor dot is too small (r={r}); it disappears at 20px")
    if cy < 6.0:
        problems.append(f"the anchor dot is too high (cy={cy}); it clips the frame")
    if cy - r > 11.0:
        problems.append(
            f"the anchor dot sits too low (cy={cy}); the price line will collide with it"
        )
    return problems


# Biến out giữ kết quả được chuyển về nơi gọi.
def render_favicon(chrome: Path) -> Path:
    """Screenshot the favicon at 32px and 256px, the two sizes that matter."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    html = OUT_DIR / "_favicon_check.html"
    html.write_text(
        "<!doctype html><meta charset=utf-8>"
        "<style>body{margin:0;padding:16px;background:#f1f3f8;display:flex;gap:24px}"
        "img{display:block}</style>"
        f'<img src="../../public/favicon.svg" width="32" height="32">'
        f'<img src="../../public/favicon.svg" width="256" height="256">',
        encoding="utf-8",
    )
    out = OUT_DIR / "favicon-check.png"
    subprocess.run(
        [
            str(chrome),
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--screenshot={out}",
            "--window-size=360,300",
            html.resolve().as_uri(),
        ],
        check=True,
        capture_output=True,
    )
    return out


# Vòng for lấy lần lượt từng phần tử trong zip(SHAPE_ORDER, component_paths()) và gán vào (name, path) để
# xử lý.
def main() -> int:
    problems = check_geometry()

    print("component paths:")
    for name, path in zip(SHAPE_ORDER, component_paths()):
        print(f"  {name:12} {path}")
    cx, cy, r = component_dot()
    print(f"  {'dot':12} cx={cx} cy={cy} r={r}")
    print()

    print("favicon paths:")
    for name, path in zip(SHAPE_ORDER, favicon_paths()):
        print(f"  {name:12} {path}")
    print()

    chrome = find_chrome()
    if chrome:
        shot = render_favicon(chrome)
        print(f"rendered {shot.relative_to(ROOT)}")
        print("look at it - if the mark is not readable at 32px, it is too busy")
    else:
        print("no Chrome or Edge found; skipped the visual render")

    print()
    if problems:
        print("PROBLEMS:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("OK: the favicon and the component agree, and the geometry is sane")
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    sys.exit(main())
