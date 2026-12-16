"""Tools backed by the published forecast ledger and dated Gold snapshots."""
from typing import Literal
from urllib.parse import urlparse
from xml.etree import ElementTree
from datetime import datetime, timezone
import httpx

from pydantic import BaseModel, Field

from app.services.global_screen import gold_screen, quality, screen


# Khai báo kiểu dữ liệu UniverseQuery. Các thuộc tính như horizon, limit có kiểu ghi sau dấu hai chấm.
class UniverseQuery(BaseModel):
    horizon: Literal[1, 5, 10, 20] = 5
    limit: int = Field(default=10, ge=1, le=50)


# Khai báo kiểu dữ liệu RelativeQuery. Các thuộc tính như symbol có kiểu ghi sau dấu hai chấm.
class RelativeQuery(BaseModel):
    symbol: str


# Khai báo kiểu dữ liệu VolumeQuery. Các thuộc tính như limit có kiểu ghi sau dấu hai chấm.
class VolumeQuery(BaseModel):
    limit: int = Field(default=10, ge=1, le=50)


# Chuyển kết quả của screen về nơi gọi hàm.
def prospects(horizon, limit):
    return screen(horizon=horizon, limit=limit, low_risk=True)


# Chuyển kết quả của gold_screen về nơi gọi hàm.
def relative(symbol):
    return gold_screen(symbol=symbol)


# Chuyển kết quả của gold_screen về nơi gọi hàm.
def liquidity(limit):
    return gold_screen(abnormal=True, limit=limit)


# Khai báo kiểu dữ liệu NewsQuery. Các thuộc tính như topic, limit có kiểu ghi sau dấu hai chấm.
class NewsQuery(BaseModel):
    topic: str = Field(default="", max_length=80)
    limit: int = Field(default=5, ge=1, le=15)


# Kết quả là từ điển với các khóa như rows, count, source, retrieved_at.
def market_news(topic="", limit=5):
    url = "https://vnexpress.net/rss/kinh-doanh.rss"
    response = httpx.get(url, timeout=6)
    response.raise_for_status()
    feed = ElementTree.fromstring(response.content)
    rows = []
    for item in feed.findall("./channel/item"):
        title = item.findtext("title") or ""
        link = item.findtext("link") or ""
        if urlparse(link).hostname != "vnexpress.net" or topic.casefold() not in title.casefold():
            continue
        rows.append({"title": title, "url": link, "published": item.findtext("pubDate")})
    return {"rows": rows[:limit], "count": len(rows), "source": "VnExpress Kinh doanh",
            "retrieved_at": datetime.now(timezone.utc).isoformat()}


GLOBAL_TOOLS = {
    "market_news": (NewsQuery, market_news, "Đọc tin kinh doanh, có thể lọc tiêu đề theo ngành hoặc doanh nghiệp."),
    "screen_prospects": (UniverseQuery, prospects, "Lọc thử nghiệm theo xác suất tăng trên 0,5% ở kỳ hạn đã chọn, lợi suất dự báo dương và biến động dự báo không quá trung vị."),
    "compare_relative_return": (RelativeQuery, relative, "Đối chiếu lợi suất mã với thị trường và ngành trong cùng phiên."),
    "rank_verified_lstm": (UniverseQuery, quality, "Xếp hạng MAE lợi suất Global LSTM đã chấm trong tối đa 100 phiên đích gần đây."),
    "screen_abnormal_volume": (VolumeQuery, liquidity, "Lọc khối lượng tương đối trên hai lần mức tham chiếu."),
}


# Ở nhánh có return, lấy phần 'error' từ result làm kết quả.
def render_global(name, result):
    if result.get("error"):
        return result["error"]
    rows = result["rows"]
    if name == "market_news":
        if not rows:
            return "Chưa tìm thấy tiêu đề phù hợp trong bản tin VnExpress Kinh doanh."
        return "VnExpress Kinh doanh\n\n" + "\n".join(f"- {r['title']} ({r['published']}) {r['url']}" for r in rows)
    if not rows and result.get("note"):
        return result["note"]
    if not rows:
        return ("Chưa có dự báo Global LSTM đã đến hạn và có giá thực tế để xếp hạng."
                if name == "rank_verified_lstm" else "Chưa có mã phù hợp với điều kiện trong dữ liệu hiện có.")
    if name == "screen_prospects":
        header = f"{result['count']} mã có lợi suất dự kiến dương và biến động dự báo ≤ trung vị {result['volatility_ceiling_pct']:.2f}%. Global LSTM ước tính khả năng tăng trên 0,5% so với phiên gốc. Xác suất thử nghiệm chưa được kiểm định hiệu chỉnh."
        # Trong biểu thức tạo lines, r lần lượt nhận từng phần tử của rows.
        lines = [f"{r['symbol']} (T+{r['horizon']}, phiên gốc {r['origin']}) · xác suất tăng trên 0,5% là {r['p_up']:.1%}, lợi suất dự báo {r['return_pct']:.2f}%, biến động {r['volatility_pct']:.2f}%." for r in rows]
    elif name == "rank_verified_lstm":
        header = "MAE lợi suất thấp nhất trên cùng các ngày đã chấm. Thứ tự lịch sử có thể thay đổi khi có thêm dữ liệu."
        lines = [f"{r['symbol']}: {r['mae_pct']:.2f} điểm phần trăm trên {r['n']} lượt." for r in rows]
    elif name == "screen_abnormal_volume":
        header = f"{result['count']} mã có khối lượng trên 2 lần mức tham chiếu."
        lines = [f"{r['symbol']} ({r['session'][:10]}): {r['relative_volume']:.2f} lần." for r in rows]
    else:
        r = rows[0]
        if r['return_1'] is None or r['market_return'] is None:
            return f"{r['symbol']} thiếu lợi suất đối chiếu cho phiên {r['session'][:10]}."
        gap = 100 * (r['return_1'] - r['market_return'])
        header = f"Phiên {r['session'][:10]}, {r['symbol']} đạt {r['return_1']:.2%}, thị trường {r['market']} đạt {r['market_return']:.2%}. Chênh lệch {gap:+.2f} điểm phần trăm."
        sector = r['sector_return']
        return header + (" Chưa đủ dữ liệu phân ngành để so sánh." if sector is None else f" Ngành {r['sector']} đạt {sector:.2%} trên {int(r['sector_count'])} mã, chênh lệch {100*(r['return_1']-sector):+.2f} điểm phần trăm.")
    return header + "\n\n" + "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))
