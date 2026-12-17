"""Đọc lại kết quả mô phỏng đã kiểm tra, không phân tích số từ lời văn của trợ lý."""
import json
import math
import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agent.conversation import today_vn
from app.agent.finance_guide import fold_text, number_vi
from app.core.constants import ALL_SYMBOLS, currency_for_symbol


class Run(BaseModel):
    """Chỉ giữ các trường cần để so sánh. Tỷ suất được lưu dạng 0,1 tương đương 10%."""
    model_config = ConfigDict(allow_inf_nan=False, strict=True)
    symbol: str
    strategy: Literal["rsi_strategy", "ma_crossover"]
    initial_capital: float = Field(gt=0, le=1e9)
    final_capital: float = Field(ge=0)
    start_date: str
    end_date: str
    total_return: float = Field(ge=-1)
    benchmark_return: float | None = Field(default=None, ge=-1)
    number_of_trades: int = Field(ge=0)
    win_rate: float | None = Field(default=None, ge=0, le=1)
    maximum_drawdown: float | None = Field(default=None, ge=-1, le=0)
    sharpe_ratio: float | None = None


def snapshot(raw, args):
    """Một lượt mô phỏng trong lịch sử phải có đúng một kết quả."""
    try:
        values = json.loads(raw)
    except (ValueError, TypeError):
        return None
    return verified_run(values[0], args) if isinstance(values, list) and len(values) == 1 else None


def verified_run(data, args):
    """Kiểm tra cùng một bộ điều kiện khi vừa chạy và khi đọc lại kết quả."""
    if not isinstance(data, dict) or data.get("error"):
        return None
    try:
        run = Run.model_validate(data)
        # Kho thật trả cả giờ và múi giờ. Lịch sử cũ có thể chỉ ghi ngày.
        # Đọc đầy đủ trước khi lấy ngày để không chấp nhận chuỗi sai ở phần giờ.
        start = datetime.fromisoformat(run.start_date).date()
        end = datetime.fromisoformat(run.end_date).date()
        if (run.symbol not in ALL_SYMBOLS or args.get("symbol") != run.symbol
                or args.get("strategy") != run.strategy
                or args.get("initial_capital", 10_000) != run.initial_capital
                or not start <= end <= today_vn()
                or not math.isclose(run.final_capital, run.initial_capital * (1 + run.total_return),
                                    rel_tol=1e-12, abs_tol=.005)
                or (run.benchmark_return is not None
                    and not math.isfinite(run.initial_capital * (1 + run.benchmark_return)))):
            return None
        # Công cụ tính tỷ lệ từ số lệnh có lãi chia cho số lệnh đã đóng.
        # Ví dụ 50% trên ba lệnh là vô lý vì không thể có 1,5 lệnh thắng.
        if run.win_rate is not None:
            wins = run.number_of_trades * run.win_rate
            if (not run.number_of_trades and run.win_rate) or not math.isclose(wins, round(wins), abs_tol=1e-8):
                return None
        for field in ("total_return", "win_rate", "maximum_drawdown"):
            # Công cụ có thể trả cả tỷ lệ và số phần trăm đã làm tròn để diễn giải.
            if field + "_pct" in data and data[field + "_pct"] != round(data[field] * 100, 2):
                return None
        for field in ("transaction_fee", "slippage"):
            if data.get(field) is not None and not 0 <= data[field] < 1:
                return None
        return {**run.model_dump(), "start_date": start.isoformat(), "end_date": end.isoformat()}
    except (ValueError, TypeError, KeyError, OverflowError):
        return None


def recent_run(memory):
    """Cho phép hỏi xen kẽ thuật ngữ. Dừng ở chủ đề mới, lượt bị chê hoặc kết quả đã xóa."""
    source = None
    for turn in memory[:4]:
        if turn.get("tools") == ["get_public_guide"] and turn.get("args", {}).get("topic") in {
            "drawdown", "hold", "win", "sharpe", "fees", "slippage", "backtest", "rsi", "averages"
        }:
            continue
        if turn.get("review_of"):
            if source and turn["review_of"] != source:
                return None
            source = turn["review_of"]
            continue
        if turn.get("tools") == ["run_backtest"] and (not source or turn.get("run_id") == source):
            return turn
        break
    return None


def money(value, code):
    amount = f"{value:,.0f}" if code == "VND" else f"{value:,.2f}"
    return amount.translate(str.maketrans(",.", ".,")) + " " + code


def comparison(result):
    """Đối chiếu hai tỷ suất trên cùng vốn, kỳ, phí và trượt giá của công cụ."""
    base = result.get("benchmark_return")
    if base is None:
        return "Lần chạy này thiếu kết quả mua và giữ để so sánh."
    delta = (result["total_return"] - base) * 100
    if abs(delta) < .005:
        difference = "Hai kết quả gần như bằng nhau ở mức làm tròn này."
    else:
        direction = "cao hơn" if delta > 0 else "thấp hơn"
        difference = f"Chiến lược {direction} {number_vi(abs(delta))} điểm phần trăm."
    capital = result.get("initial_capital")
    end = f", tương ứng {money(capital * (1 + base), currency_for_symbol(result['symbol']))}" if capital else ""
    return f"Mua và giữ cùng kỳ đạt {number_vi(base, True)}{end}. {difference}"


def review(message, turn, previous=None):
    """Đọc câu hỏi nối tiếp. Không biến câu yêu cầu chạy mới thành lời giải thích."""
    if not turn:
        return None
    text = " ".join(fold_text(message).split())
    if re.search(r"\b(?:la gi|dinh nghia|cach tinh|hom nay|hien tai|moi nhat|du bao|tin tuc|"
                 r"nen mua|nen ban|tu van|khuyen nghi|khong muon|khong can|"
                 r"chay lai|doi sang|thay doi|mua ban|gia cua|von moi|tu ngay|tu nam)\b|\d", text):
        return None
    # Chỉ diễn giải kết quả đang nói đến. Tránh gán số cũ cho một mã khác.
    from app.agent.dialogue import instruments
    # Phân biệt "mã" với liên từ "mà" trước khi bỏ dấu tiếng Việt.
    if instruments(message) or re.search(r"\b(?:mã|ma|đừng)\b", message, re.I) or re.search(
            r"\bco phieu [a-z0-9.]+\b", text):
        return None
    if re.search(r"\b(?:backtest|mo phong)\b", text) and not re.search(
            r"\b(?:ket qua|vua|lan|tren|do|nay|bao nhieu)\b", text):
        return None
    topics = {
        "risk": r"draw[ -]?down|sut giam|giam sau|giam manh nhat|tu dinh|so voi dinh|lo toi da",
        "wins": r"win ?rate|(?:ti|ty) le (?:lenh )?thang|giao dich co lai|thang nhieu|bao nhieu (?:lenh|giao dich)",
        "sharpe": r"sharpe",
        "compare": (r"mua (?:va |roi )?(?:(?:nam )?giu|de (?:nguyen|do)|khong ban)|"
                    r"buy and hold|benchmark|tham chieu|giu nguyen co phieu"),
        "future": (r"(?:chac|dam bao|bao dam).*(?:lai|loi|thang|tuong lai)|"
                   r"(?:tuong lai|chay that|dau tu that|giao dich that).*(?:chac|dam bao|bao dam)"),
        "summary": (r"tom tat|ket qua (?:vua|nay|tren|do)|von cuoi ky|loi nhuan ca ky|"
                    r"(?:lai|lo|loi|loi nhuan|tien lai|thua lo|kiem) (?:rong |duoc |mat )?"
                    r"(?:bao nhieu|may (?:dong|do|trieu|phan tram))"),
    }
    kinds = {name for name, pattern in topics.items() if re.search(rf"\b(?:{pattern})\b", text)}
    # “Chỉ số đó” chỉ có nghĩa rõ khi lượt ngay trước giải thích một chỉ số
    # có trong báo cáo. Không lấy ví dụ số học từ đoạn văn hướng dẫn.
    if (not kinds and previous and previous.get("tools") == ["get_public_guide"]
            and re.search(r"\b(?:chi so|thong so|con so|ty le|he so|muc) (?:do|nay|ay)\b", text)
            and re.search(r"\b(?:bao nhieu|la may|lan chay|vua roi|cua minh|cua toi|ket qua)\b", text)):
        topic = previous.get("args", {}).get("topic")
        kind = {"drawdown": "risk", "win": "wins", "sharpe": "sharpe", "hold": "compare"}.get(topic)
        if kind:
            kinds.add(kind)
    # Chỉ dùng tìm gần nghĩa khi có dấu hiệu hỏi về kết quả. Một lệnh đổi chiến
    # lược cũng chứa chữ "chiến lược" nhưng phải đi tới bộ đọc tham số.
    if (not kinds and re.search(r"\b(?:danh muc|tai khoan|lenh|vua roi|luc nay|chien luoc|co phieu|lan truoc|"
                                r"ket thuc|cuoi cung|cuoi ky)\b", text)
            and re.search(r"\b(?:bao nhieu|may|the nao|ra sao|vi sao|tai sao|nao hon|xem lai|ke lai|hieu qua)\b", text)):
        from app.agent.intent import nearest
        inferred = nearest(message, "review")
        if inferred:
            kinds.add(inferred)
    if not kinds:
        return None
    reply = {"tools": [], "tool_count": 0, "answer_source": "local", "suggested_questions": []}
    if not turn.get("snapshot"):
        return {**reply, "assistant_message": "Mình chưa xác minh được kết quả cũ. Bạn chạy lại mô phỏng nhé."}
    run = Run.model_validate(turn["snapshot"])
    strategy = "RSI" if run.strategy == "rsi_strategy" else "giao cắt đường trung bình"
    code = currency_for_symbol(run.symbol)
    lines = [f"**{run.symbol} · {strategy}** trong lần mô phỏng đã lưu ({run.start_date} – {run.end_date})."]
    if kinds & {"summary", "compare"}:
        lines.append(f"Vốn ban đầu {money(run.initial_capital, code)}, cuối kỳ {money(run.final_capital, code)}.")
        net = run.final_capital - run.initial_capital
        lines.append(f"{'Lãi' if net > 0 else 'Lỗ'} {money(abs(net), code)}." if net else "Hòa vốn.")
        lines.append(f"Tỷ suất cả kỳ là {number_vi(run.total_return, True)}. " + comparison(run.model_dump()))
    if kinds & {"risk", "summary"}:
        if run.maximum_drawdown is None:
            lines.append("Lần chạy này thiếu số liệu về mức giảm từ đỉnh.")
        else:
            lines.append(f"Mức giảm sâu nhất so với đỉnh trước đó là {number_vi(abs(run.maximum_drawdown), True)}. "
                         "Con số này khác với lãi hoặc lỗ cuối kỳ.")
    if "wins" in kinds:
        if run.number_of_trades and run.win_rate is not None:
            wins = round(run.number_of_trades * run.win_rate)
            lines.append(f"Trong {run.number_of_trades} giao dịch đã đóng, {wins} lệnh có lãi "
                         f"({number_vi(run.win_rate, True)}). "
                         "Tỷ lệ thắng chỉ đếm số giao dịch. Tổng lợi nhuận còn phụ thuộc vào mức lãi, "
                         "mức lỗ và thời gian nắm giữ. Cần xem từng lệnh để xác định nguyên nhân cụ thể.")
        else:
            lines.append("Chưa đủ dữ liệu giao dịch đã đóng để tính tỷ lệ thắng.")
    if "sharpe" in kinds:
        lines.append("Lần này chưa có hệ số Sharpe." if run.sharpe_ratio is None else
                     f"Sharpe của lần này là {number_vi(run.sharpe_ratio)}. "
                     "Anchor dùng biến động lợi suất từng kỳ và giả định lãi suất phi rủi ro bằng 0.")
    lines.append("Kết quả quá khứ không bảo đảm lợi nhuận tương lai.")
    # Chỉ lưu tham chiếu. Khi người dùng xóa kết quả gốc, các câu sau không còn dùng được nó.
    if turn.get("run_id"):
        reply["pending"] = {"review_of": turn["run_id"]}
    return {**reply, "assistant_message": "\n\n".join(lines),
            "suggested_questions": ["Đổi sang RSI" if run.strategy != "rsi_strategy" else "Đổi sang MA crossover",
                                    "Drawdown là gì?", "Tỷ lệ thắng là gì?"]}
