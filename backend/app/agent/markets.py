"""Phân biệt thị trường, chỉ số và mã trước khi lập kế hoạch tra cứu."""

import math
import re
from datetime import date

from app.agent.conversation import quote_time, time_correction, without_time_reference
from app.agent.finance_guide import fold_text
from app.core.constants import ALL_SYMBOLS, MARKET_INDEXES
from app.lakehouse.market_hours import market_for_symbol
from app.services.global_screen import gold_screen

# Dùng cùng cách phân nhóm với bảng Gold, kể cả các mã không có hậu tố như BID và MSFT.
GROUPS: dict[str, list[str]] = {}
for symbol in ALL_SYMBOLS:
    market = market_for_symbol(symbol)
    if market and symbol not in MARKET_INDEXES:
        GROUPS.setdefault(market, []).append(symbol)

NAMES = {"VN": "Việt Nam", "US": "Mỹ", "HK": "Hồng Kông", "TW": "Đài Loan", "KS": "Hàn Quốc",
         "T": "Nhật Bản", "AX": "Úc", "NZ": "New Zealand", "TO": "Canada", "L": "Anh",
         "DE": "Đức", "PA": "Pháp", "AS": "Hà Lan", "MI": "Ý", "SW": "Thụy Sĩ", "MC": "Tây Ban Nha",
         "CRYPTO": "tiền mã hóa"}
ALIASES = {fold_text(name): key for key, name in NAMES.items()}
ALIASES.update({"vietnam": "VN", "usa": "US", "hoa ky": "US", "hongkong": "HK", "united states": "US"})
ALIASES.update({"jp": "T", "kr": "KS", "au": "AX", "uk": "L", "gb": "L", "ca": "TO",
                "fr": "PA", "it": "MI", "nl": "AS", "ch": "SW", "es": "MC"})
INDEXES = {"^GSPC": ("S&P 500", r"s\s*&\s*p\s*500|sp500|\^?gspc"),
           "^DJI": ("Dow Jones", r"dow jones|djia|\^?dji"),
           "^IXIC": ("Nasdaq Composite", r"nasdaq(?: composite)?|\^?ixic")}
UNAVAILABLE = {"VN": "VN-Index", "HK": "Hang Seng"}


def named_indexes(message):
    """Chỉ chấp nhận chỉ số xuất hiện độc lập trong câu người dùng."""
    return [code for code, (_, pattern) in INDEXES.items()
            if re.search(rf"(?<![\w.])(?:{pattern})(?![\w.])", message, re.I)]


def _without_date(message):
    # Với dạng 'ngày 2026-12-14', bộ đọc ngày ISO chỉ lấy phần số, cần bỏ cả từ 'ngày' còn lại.
    text = " ".join(fold_text(without_time_reference(message)).strip(" ?!.,").split())
    return re.sub(r"(?:^| )(?:(?:vao )?ngay|vao|on)(?: |$)", " ", text).strip()


def parse_market(message):
    """Đọc câu ngắn trọn vẹn để không tách HK ra khỏi 0700.HK hay ghi đè mã cụ thể."""
    text = _without_date(message)
    text = re.sub(r"^(?:(?:cho minh xem|cho toi xem|xem|con|the|gia|cua|price|of|o) )+", "", text)
    text = re.sub(r"(?: (?:hom nay|thi sao|gia bao nhieu|gia|nhu the nao|nhu nao|ra sao|the nao|bao nhieu|a))+$", "", text)
    if re.fullmatch(r"(?:chi so )?(?:vn[ -]?index|\^?vni)", text):
        return "VN", "index"
    if re.fullmatch(r"(?:chi so )?(?:hang seng|\^?hsi)", text):
        return "HK", "index"
    prefix = re.match(r"^(?:(?:tong quan|ca|toan|thi truong|market|chi so|chung khoan) )+", text)
    name = text[prefix.end():] if prefix else text
    key = ALIASES.get(name, name.upper())
    if key not in GROUPS:
        return None
    # TW và một số mã ngắn còn là cổ phiếu độc lập. Giữ cách tra cổ phiếu khi không nói thị trường.
    if not prefix and name.upper() in ALL_SYMBOLS:
        return None
    return key, ("index" if prefix and "chi so" in prefix[0] else "overview" if prefix else "ask")


def _reply(answer, suggestions, tools=None):
    return {"assistant_message": answer, "suggested_questions": suggestions, "tools": tools or [],
            "tool_count": len(tools or []), "answer_source": "local", "clarification": not tools}


def ask_index(suffix=""):
    return _reply("Bạn muốn xem chỉ số nào? Anchor có các chỉ số sau của Mỹ.",
                  [label + suffix for label, _ in INDEXES.values()])


def index_quote(message, execute):
    """Dùng chung dữ liệu đóng cửa với cổ phiếu nhưng hiển thị chỉ số bằng điểm."""
    names = named_indexes(message)
    if len(names) != 1:
        return None
    code = names[0]
    label, pattern = INDEXES[code]
    text = _without_date(message)
    if not re.fullmatch(rf"(?:(?:gia|chi so|xem|cua) )*(?:{pattern})(?: hom nay)?", text):
        return None
    try:
        when = quote_time(message) or {}
    except ValueError as exc:
        return _reply(str(exc), [])
    tool = "query_historical_price" if when else "get_market_summary"
    args = {"symbol": code, **(when or {"price_only": True})}
    result = execute(tool, args)
    close = result.get("last_close" if when else "close")
    day = result.get("latest_session")
    error = result.get("error")
    if not error and (result.get("symbol") != code or not day or not isinstance(close, int | float)
                      or not math.isfinite(close) or close <= 0 or (when and day > when["as_of"])):
        error = f"Chưa xác nhận được giá đóng cửa của {label}."
    answer = error or f"**{label}** đóng cửa ở {close:,.2f} điểm trong phiên {day}."
    trace = {"tool_name": tool, "tool_arguments": args, "tool_result": result, "error": error}
    return _reply(answer, [name for name, _ in INDEXES.values() if name != label], [trace])


def _count_changes(key, snapshot):
    # Chỉ đếm một lần cho mỗi mã có biến động hợp lệ trong đúng phiên đã công bố.
    session = snapshot.get("session")
    changes = {}
    for row in snapshot["rows"]:
        value = row.get("return_1")
        if (row.get("market") == key and row.get("symbol") in GROUPS[key]
                and str(row.get("session"))[:10] == session and isinstance(value, int | float)
                and math.isfinite(value)):
            changes[row["symbol"]] = value
    if not session or not changes:
        return None
    return {"session": session, "market": key, "count": len(changes), "source": snapshot.get("manifest"),
            "up": sum(v > 0 for v in changes.values()), "down": sum(v < 0 for v in changes.values())}


def _breadth(key, day):
    # Khác múi giờ và lịch nghỉ nên bảng mới nhất có thể mới có các thị trường châu Á.
    limit = len(ALL_SYMBOLS) * 2
    snapshot = gold_screen(session=date.fromisoformat(day) if day else None, limit=limit)
    name = NAMES.get(key, key)
    if day and snapshot.get("session") != day:
        return {"error": f"Chưa có bảng dữ liệu ngày {day} cho {name}."}
    result = _count_changes(key, snapshot)
    if day:
        return result or {"error": f"Chưa có dữ liệu biến động của {name} ngày {day}."}
    # Giới hạn số lần đọc MinIO. Không trộn số liệu của các phiên với nhau.
    for earlier in snapshot.get("sessions", [])[:7]:
        if result:
            break
        if earlier < snapshot["session"]:
            result = _count_changes(key, gold_screen(session=date.fromisoformat(earlier), limit=limit))
    return result or {"error": f"Chưa có dữ liệu biến động của {name} trong các phiên gần đây."}


def route_market(message, memory):
    """Trả lời tại chỗ hoặc khôi phục yêu cầu khi người dùng chọn một mã sau câu hỏi làm rõ."""
    target = parse_market(message)
    if not target and memory and memory[0].get("tools") == ["market_breadth"]:
        previous_key = memory[0].get("args", {}).get("market")
        if previous_key in GROUPS and time_correction(message):
            target = previous_key, "overview"
    # Lượt chỉ đổi ngày sau khi tra chỉ số vẫn phải hiển thị đơn vị điểm.
    if not target and memory and memory[0].get("tools") in (["get_market_summary"], ["query_historical_price"]):
        previous_index = memory[0].get("args", {}).get("symbol")
        if previous_index in INDEXES and time_correction(message):
            return f"{previous_index} {time_correction(message)}"
    if not target and memory and not memory[0].get("tools"):
        last = memory[0].get("user_message", "")
        previous = parse_market(last)
        if previous and previous[1] == "ask":
            key = previous[0]
            choice = fold_text(message).strip(" .?!")
            if choice in {"ca thi truong", "thi truong", "toan thi truong", "tong quan", "chi so"}:
                target = key, "index" if choice == "chi so" else "overview"
            elif message.strip().upper() in ALL_SYMBOLS:
                target = key, "stock"
            if target:
                original, message = message, last
    if not target:
        if fold_text(message).strip(" ?!.") in {"thi truong", "ca thi truong", "tong quan thi truong"}:
            return _reply("Bạn muốn xem thị trường nào?", ["Thị trường VN", "Thị trường US", "Thị trường HK"])
        return None
    key, mode = target
    name = NAMES.get(key, key)
    try:
        when = quote_time(message) or {}
    except ValueError as exc:
        return _reply(str(exc), [])
    day = when.get("as_of")
    suffix = f" ngày {day}" if day else ""
    if when.get("sessions_ago"):
        suffix = f" {when['sessions_ago']} phiên trước"
    if mode == "stock":
        return f"Giá {original.strip().upper()}{suffix}"
    examples = {"US": ["MSFT", "NVDA", "AMZN"], "VN": ["FPT", "BID", "VCB"]}.get(key, GROUPS[key][:3])
    if mode == "ask":
        suggestions = [f"Tổng quan thị trường {key}{suffix}", *examples]
        if key == "US":
            suggestions.insert(1, f"Chỉ số Mỹ{suffix}")
        return _reply(f"**{key}** là thị trường {name}. Bạn muốn xem các mã tăng, giảm hay tra giá "
                      f"một mã cụ thể như {', '.join(examples)}?",
                      suggestions)
    if mode == "index":
        if key == "US":
            return ask_index(suffix)
        return _reply(f"Anchor chưa có chỉ số {UNAVAILABLE.get(key, 'cho thị trường ' + name)}. "
                      "Bạn có thể xem số mã tăng, giảm trong danh mục.",
                      [f"Tổng quan thị trường {key}{suffix}"])
    if when.get("sessions_ago"):
        return _reply("Bạn cho mình ngày cụ thể để đếm số mã tăng, giảm nhé.", [])
    try:
        result = _breadth(key, day)
    except Exception:
        result = {"error": "Mình chưa đọc được bảng Lọc cổ phiếu. Bạn thử lại sau nhé."}
    trace = {"tool_name": "market_breadth", "tool_arguments": {"market": key, **when},
             "tool_result": result, "error": result.get("error")}
    answer = result.get("error")
    if not answer:
        flat = result["count"] - result["up"] - result["down"]
        answer = (f"**{name} · {result['session']}**. Trong {result['count']} mã Anchor có dữ liệu biến động, "
                  f"{result['up']} mã tăng, {result['down']} mã giảm và {flat} mã đứng giá.")
    if key in UNAVAILABLE:
        answer += f" Anchor chưa có chỉ số {UNAVAILABLE[key]}."
    return _reply(answer, [f"Giá {s}{suffix}" for s in examples], [trace])
