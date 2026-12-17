"""Validate retrieved facts before rendering or sending anything to Gemini."""
import json
import math
import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.agent.backtest_context import verified_run
from app.agent.conversation import today_vn
from app.agent.memory import QUOTES

INVALID = "Dữ liệu thiếu, quá cũ hoặc không nhất quán. Mình chưa thể xác nhận kết quả."


# Lấy mười ký tự đầu của ngày dạng ISO rồi chuyển thành đối tượng date để so sánh theo ngày.
def day(value):
    return date.fromisoformat(str(value)[:10])


# Kiểm tra riêng theo công cụ đã gọi. Chẳng hạn, giá phải hữu hạn, đúng mã và đúng mốc thời gian mới được
# dùng trong câu trả lời.
def validate(name, args, data):
    if not isinstance(data, dict):
        return {"error": INVALID}
    if data.get("error"):
        return {"error": data["error"]}
    try:
        json.dumps(data, allow_nan=False, default=str)
        symbol = args.get("symbol")
        if symbol and data.get("symbol", symbol) != symbol:
            raise ValueError
        if name in QUOTES or name == "calculate_indicators":
            session = day(data["latest_session"])
            cutoff = today_vn()
            if name == "query_historical_price":
                cutoff = day(args["as_of"])
                if (cutoff > today_vn() or day(data["as_of"]) != cutoff
                        or data.get("sessions_ago", 0) != args.get("sessions_ago", 0)):
                    raise ValueError
                if args.get("sessions_ago"):
                    anchor = day(data["anchor_session"])
                    if not session < anchor <= cutoff or (cutoff - anchor).days > 10:
                        raise ValueError
                    cutoff = session
            if data["symbol"] != symbol or not 0 <= (cutoff - session).days <= 10:
                raise ValueError
            if name in QUOTES:
                # Tra 'last_close' trong data. Nếu thiếu khóa, close nhận data.get('close').
                close = data.get("last_close", data.get("close"))
                if not math.isfinite(close) or close <= 0 or data["volume"] < 0:
                    raise ValueError
            if name == "calculate_indicators" and all(data.get(k) is None for k in ("rsi", "macd", "sma_20", "sma_50")):
                raise ValueError
            if data.get("rsi") is not None and not 0 <= data["rsi"] <= 100:
                raise ValueError
        elif name == "run_backtest":
            # Chặn kết quả mâu thuẫn trước cả lần trả lời đầu tiên.
            if verified_run(data, args) is None:
                raise ValueError
        elif name == "forecast_stock":
            if not data.get("forecast_available"):
                return {"error": str(data.get("forecast_reason") or "Chưa có dự báo hợp lệ.")}
            if (data["symbol"] != symbol or data["model_name"] != args.get("model_name", "linear_regression")
                    or data["horizon"] != args.get("horizon", 5)
                    or not today_vn() <= day(data["target_timestamp"]) <= today_vn() + timedelta(days=100)
                    or not 0 < data["latest_predicted"] < math.inf
                    or not 0 < data["reference_close"] < math.inf):
                raise ValueError
            if data.get("predicted_return") is not None and not math.isclose(
                data["predicted_return"], data["latest_predicted"] / data["reference_close"] - 1, abs_tol=1e-6
            ):
                raise ValueError
            if data.get("directional_accuracy") is not None and not 0 <= data["directional_accuracy"] <= 1:
                raise ValueError
            low, high = data.get("band_low"), data.get("band_high")
            if (low is not None or high is not None) and not 0 <= low <= high:
                raise ValueError
        elif name == "search_documents":
            if (data["kind"] != args["kind"] or data.get("symbol") != symbol
                    or len(data["documents"]) > args.get("limit", 3)):
                raise ValueError
            for doc in data["documents"]:
                if not doc["source"] or not doc["text"]:
                    raise ValueError
                if data["kind"] == "news":
                    now = datetime.now(UTC)
                    if (not doc["url"].startswith("https://vnexpress.net/")
                            or not now - timedelta(days=7) <= datetime.fromisoformat(doc["published"]) <= now):
                        raise ValueError
                if data["kind"] == "report" and day(doc["period"]) > today_vn():
                    raise ValueError
    except (ValueError, TypeError, KeyError, OverflowError):
        return {"error": INVALID}
    return data


# Đối chiếu các kết quả cho cùng mã và lọc tin theo mốc lịch sử mà người dùng đang hỏi.
def reconcile(traces):
    """Reject conflicting quotes, indicators or forecast anchors for the same instrument."""
    groups = {}
    # Trong biểu thức tạo historical, t lần lượt nhận từng phần tử của traces. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    historical = {t["tool_arguments"]["symbol"]: day(t["tool_result"]["latest_session"]) for t in traces
                  if not t["error"] and t["tool_name"] == "query_historical_price"}
    for trace in traces:
        name = trace["tool_name"]
        if not trace["error"] and name == "search_documents" and trace["tool_result"]["kind"] == "news":
            cutoff = historical.get(trace["tool_arguments"].get("symbol"))
            if cutoff:
                result = trace["tool_result"]
                # Trong biểu thức tạo result['documents'], doc lần lượt nhận từng phần tử của
                # result['documents']. Phần if giữ lại các phần tử thỏa điều kiện.
                result["documents"] = [doc for doc in result["documents"] if datetime.fromisoformat(
                    doc["published"]).astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date() <= cutoff]
        if trace["error"] or name not in QUOTES | {"calculate_indicators", "forecast_stock"}:
            continue
        if name == "query_historical_price":
            continue
        groups.setdefault(trace["tool_arguments"].get("symbol"), []).append(trace)
    for group in groups.values():
        dates, prices = set(), set()
        for trace in group:
            row = trace["tool_result"]
            if row.get("latest_session"):
                dates.add(row["latest_session"])
            for field in ("last_close", "close", "reference_close"):
                if row.get(field) is not None:
                    prices.add(round(row[field], 4))
        if len(dates) > 1 or len(prices) > 1:
            for trace in group:
                trace.update(error=INVALID, tool_result={"error": INVALID})


# Kiểm tra phần diễn giải do mô hình viết trước khi đưa vào câu trả lời.
def checked_summary(text, sources):
    """Gemini may explain, never replace verified figures or add untraceable sources."""
    text = text.strip()
    refs = re.findall(r"\[E(\d+)\]", text)
    if not text or len(text) > 1200 or not refs or any(f"E{i}" not in sources for i in refs):
        return None
    prose = re.sub(r"\[E\d+\]", "", text)
    if re.search(r"\d|https?://|www\.|<|>|chắc chắn|đảm bảo lợi nhuận|(?:nên|hãy|cần) (?:mua|bán)"
                 r"|(?:tăng|giảm) (?:do|vì|bởi)|nguyên nhân (?:là|chính là)", prose, re.I):
        return None
    movements = set(re.findall(r"Thay đổi so với phiên trước ([+-])", " ".join(sources.values())))
    if (movements == {"-"} and re.search(r"\bgiá (?:đã )?tăng\b", prose, re.I)) or (
        movements == {"+"} and re.search(r"\bgiá (?:đã )?giảm\b", prose, re.I)
    ):
        return None
    return text
