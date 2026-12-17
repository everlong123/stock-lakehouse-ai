"""Read explicit simulation inputs and describe the engine's actual output."""
import math
import re
from datetime import date
from decimal import Decimal
from difflib import SequenceMatcher

from app.agent.backtest_context import comparison
from app.agent.backtest_context import money as format_money
from app.agent.finance_guide import fold_text, number_vi
from app.core.constants import ALL_SYMBOLS, currency_for_symbol

SIMULATION = re.compile(r"\b(?:mô phỏng|mo phong|back[- ]?test(?:ing)?|giả lập giao dịch|gia lap giao dich)\b", re.I)
_QUESTION = r"(?:khong|ko|kh|k|hong|hok|khum|hem)"
_SCALE = {"k": 1000, "nghin": 1000, "ngan": 1000, "trieu": 10**6, "tr": 10**6,
          "ty": 10**9, "ti": 10**9, "million": 10**6, "thousand": 1000}
_AMOUNT = re.compile(
    r"(?<![\w.,+-])(?P<prefix>\$|usd|vnd|₫)?\s*(?P<number>[+-]?\d+(?:[.,]\d+)*)"
    r"(?:\s*(?P<scale>" + "|".join(_SCALE) + r"))?"
    r"(?:\s*(?P<currency>usd|do(?: la)?|dollars?|vnd|dong|d|₫|\$|hkd|twd|eur|krw|jpy|gbp))?(?!\w)")


_STRATEGY = r"rsi|ma crossover|giao cat (?:duong )?trung binh(?: dong)?"
_CHANGE_STRATEGY = re.compile(
    r"(?:(?:chay )?(?:mo phong|back[- ]?test(?:ing)?|thu|chay)(?: lai)?|(?:doi|chuyen|thay)(?: chien luoc)?)"
    r"(?: (?:voi|sang|theo|bang|dung))?(?: chien luoc)? (?P<strategy>" + _STRATEGY + r")"
    r"(?: (?:voi (?:von )?|von )(?P<amount>(?:usd |vnd |[$₫])?[+-]?\d[\d., a-z$₫]*))?"
    r"(?: di| nhe| nha)?"
)


_SWITCH_SYMBOL = re.compile(
    r"(?:(?:giu (?:nguyen )?von|giu nguyen chien luoc),? )?"
    r"(?:con|the|(?:thu|chuyen|doi|thay)(?: ma)? (?:qua|sang|thanh|bang)) "
    r"(?:ma )?([a-z0-9.=-]{1,15})(?: thi sao| nua| di| nhe)?"
)
_CHANGE_AMOUNT = re.compile(
    r"(?:(?:neu|vay|the|cho minh|cho toi) )?"
    r"(?:(?:tang|giam|nang|ha|doi|chinh|thay)(?: (?:so )?von)? (?:len|xuong|thanh|con|sang)|"
    r"(?:chay|thu|mo phong|backtest)(?: lai)?(?: voi)?(?: (?:so )?von)?) "
    r"(?P<amount>(?:usd |vnd |[$₫])?[+-]?\d[\d., a-z$₫]*?)(?: thi sao| nhe| nha| di)?"
)


_SCALE_CAPITAL = re.compile(
    r"(?:(?:vay|the|thu|cho minh|cho toi) )?(?:tang |nang |nhan )?"
    r"(?:(?:so )?von (?:len )?gap (?P<after>doi|ba|\d{1,3}(?:[.,]\d{1,2})?)(?: lan)?|"
    r"gap (?P<before>doi|ba|\d{1,3}(?:[.,]\d{1,2})?)(?: lan)? (?:so )?von)"
    r"(?: di| nhe| nha| thi sao)?"
)


def _capital_text(value):
    # Tránh ký hiệu khoa học và dấu chấm có đúng ba chữ số sau nó vì bộ đọc
    # vốn hiểu “1.000” là một nghìn. Giữ nguyên giá trị thập phân đã tính.
    amount = format(value, "f")
    return amount + "0" if len(amount.partition(".")[2]) == 3 else amount


def _amount_only(amount, symbol, strategy):
    """Chỉ ghép vốn vào lệnh cũ khi đọc được trọn cụm tiền, không bỏ qua phần còn lại."""
    cleaned = re.sub(r" (?:di|nhe|nha|thoi|giup minh)$", "", amount.strip())
    if not _AMOUNT.fullmatch(cleaned):
        unit = currency_for_symbol(symbol)
        return {"assistant_message": f"Mình chưa đọc rõ số vốn. Bạn nhập lại một số tiền cho {symbol}, "
                f"ví dụ 1000 {unit}, nhé.", "tools": [], "tool_count": 0, "answer_source": "local",
                "suggested_questions": [], "clarification": True,
                "pending": {"slot": "capital", "symbol": symbol,
                            "strategy": "rsi_strategy" if strategy == "RSI" else "ma_crossover"}}
    return f"Backtest {strategy} {symbol} với vốn {cleaned}"


def _continue_backtest(message, text, context):
    """Chỉ đổi các thông tin được nêu rõ trong câu nối tiếp của lượt mô phỏng."""
    # Nếu người dùng ghi cả mã, vốn và chiến lược, dùng thông tin mới từ đầu.
    # Tách từng trường. Chỉ bỏ dấu phẩy ở ranh giới cụm từ, giữ dấu phẩy
    # thập phân trong số vốn. Không ghép các từ chưa nhận diện vào tên mã.
    explicit = re.fullmatch(
        r"(?:(?:(?:chuyen|doi) )?(?:qua|sang) )?(?:ma )?(?P<target>[a-z0-9.=-]{1,15}),? "
        r"(?:voi )?(?:von )?(?P<amount>(?:usd |vnd |[$₫])?[+-]?\d[\d., a-z$₫]*?),? "
        r"(?:van )?(?:dung |theo |voi )?(?P<strategy>" + _STRATEGY + r")(?: nha| nhe| di)?", text)
    if explicit:
        target = explicit["target"].upper()
        if target in ALL_SYMBOLS and (len(target) >= 3 or target in message.replace(",", " ").split()):
            strategy = "RSI" if explicit["strategy"] == "rsi" else "MA crossover"
            return _amount_only(explicit["amount"], target, strategy)

    # fullmatch buộc toàn bộ câu khớp mẫu. Mã lạ, câu hỏi và lời phủ định không được
    # tự biến thành lệnh dùng lại mã cũ hoặc mã trên thanh tìm kiếm.
    change = _CHANGE_STRATEGY.fullmatch(text)
    symbol = context.get("symbol")
    if symbol not in ALL_SYMBOLS:
        return None
    strategy = "RSI" if context.get("strategy") == "rsi_strategy" else "MA crossover"
    amount = None
    capital = context.get("initial_capital")
    if change:
        strategy = "RSI" if change["strategy"] == "rsi" else "MA crossover"
        amount = change["amount"]
    elif update := _CHANGE_AMOUNT.fullmatch(text):
        amount = update["amount"]
    elif scale := _SCALE_CAPITAL.fullmatch(text):
        # Chỉ nhân vốn đã xác minh của cùng mã khi có từ "vốn" và hệ số rõ ràng.
        # Chuyển qua Decimal để 0,1 nhân 3 không sinh phần lẻ do số thực nhị phân.
        if not isinstance(capital, int | float) or not 0 < capital <= 1e9:
            return None
        factor = scale["before"] or scale["after"]
        multiplier = Decimal({"doi": "2", "ba": "3"}.get(factor, factor.replace(",", ".")))
        amount = _capital_text(Decimal(str(capital)) * multiplier)
    elif switch := _SWITCH_SYMBOL.fullmatch(text):
        target = switch[1].upper()
        if target not in ALL_SYMBOLS or (len(target) < 3 and target not in message.split()):
            return None
        currency = currency_for_symbol(target)
        if currency_for_symbol(symbol) != currency:
            return {"assistant_message": f"{target} dùng {currency}. Bạn muốn mô phỏng {strategy} "
                    f"với bao nhiêu {currency}? Mình chưa quy đổi số vốn cũ.",
                    "answer_source": "local", "tools": [], "tool_count": 0, "clarification": True,
                    "suggested_questions": [], "pending": {"slot": "capital", "symbol": target,
                                                            "strategy": context.get("strategy", "ma_crossover")}}
        symbol = target
    else:
        return None
    if amount is None and isinstance(capital, int | float) and 0 < capital <= 1e9:
        amount = _capital_text(Decimal(str(capital)))
    # Đi qua cùng bộ kiểm tra tiền tệ và giới hạn vốn như lệnh đầy đủ.
    return _amount_only(amount, symbol, strategy) if amount else f"Backtest {strategy} {symbol}"


def prepare_simulation(message, memory, selected):
    """Phân biệt hỏi khả năng, sửa cách viết và ra lệnh trước khi tìm mã hoặc gọi Gemini."""
    last = memory[0] if memory else {}
    pending = last.get("pending")
    text = " ".join(fold_text(message).strip(" .?!").split())
    if pending == "backtest":
        reply = re.fullmatch(r"([a-z0-9.=-]{1,15})(?:\s+(?:(?:voi |von |rsi |ma )*[$₫]?\d.*|di|rsi))?", text)
        if reply and reply[1].upper() in ALL_SYMBOLS and (len(reply[1]) >= 3 or message.split()[0].isupper()):
            return f"Backtest {message}"
    # Câu sửa vốn không cần lặp lại mã và chiến lược. Không lấy số tiền từ lời AI.
    if isinstance(pending, dict) and pending.get("slot") == "capital":
        context = pending
    elif last.get("tools") == ["run_backtest"]:
        # Với dữ liệu lấy từ kho, chỉ nối tiếp lần chạy đã đối chiếu thành công.
        context = last.get("args", {}) if last.get("snapshot", True) else {}
        if last.get("snapshot"):
            context = {**context, "initial_capital": last["snapshot"]["initial_capital"]}
        continuation = _continue_backtest(message, text, context)
        if continuation:
            return continuation
        # Một phép nhân mơ hồ sau lần chạy có thể là mục tiêu lợi nhuận.
        # Không mặc định đó là vốn hoặc lợi nhuận doanh nghiệp trên thanh tìm kiếm.
        if re.search(r"\bgap (?:doi|ba|\d+)\b", text):
            from app.agent.dialogue import instruments
            if not instruments(message):
                return {"assistant_message": "Bạn muốn thay đổi vốn mô phỏng hay hỏi về lợi nhuận? "
                        "Nếu muốn chạy lại, hãy ghi rõ mã và vốn. Mình không thể bảo đảm mức lãi.",
                        "answer_source": "local", "tools": [], "tool_count": 0,
                        "suggested_questions": [], "clarification": True}
    else:
        context = {}
    # Khi đang chờ vốn, tách lời dẫn và cụm tiền. Kiểm tra toàn bộ phần
    # còn lại để không vô tình bỏ qua đơn vị lạ hoặc mức vốn thứ hai.
    amount_reply = re.fullmatch(
        r"(?:(?:vay|the|ok|the thi|vay thi) )?"
        r"(?:(?:y (?:minh |toi )?la|doi (?:thanh|sang)|von(?: la)?|voi) )?"
        r"(?P<amount>(?:usd |vnd |[$₫])?[+-]?\d[\d., ]*(?:[a-z$₫ ]*))", text)
    if (context.get("symbol") and amount_reply
            and (pending or re.search(r"\b(?:von|doi|usd|vnd|dong|do)\b|[$₫]|\d\s*(?:k|tr|trieu|ngan|nghin)\b", text))):
        strategy = "RSI" if context.get("strategy") == "rsi_strategy" else "MA crossover"
        return _amount_only(amount_reply["amount"], context["symbol"], strategy)

    # Gõ đảo hai ký tự trong tên thao tác. Không sửa gần đúng mã cổ phiếu hay đơn vị tiền.
    def normalize(match):
        word = match[0].lower()
        return "backtest" if SequenceMatcher(None, word, "backtest").ratio() >= .87 else match[0]

    message = re.sub(r"\bback[a-z]{3,5}\b", normalize, message, flags=re.I)
    if not SIMULATION.search(message):
        return message
    text = fold_text(message).strip(" .?!")
    correction = re.fullmatch(r"(?:y (?:minh |toi )?la |minh hoi )?(?:back[- ]?test(?:ing)?|mo phong)(?: a| ma| do)?", text)
    question = (re.search(rf"\b(?:duoc|dc|hay) {_QUESTION}\b", text)
                or re.search(rf"\b{_QUESTION}(?: (?:ban|a|nhi))?$", text)
                and not re.search(r"(?:\bKO|\b(?:mã|ma|cổ phiếu) ko|\d\s+[kK])[?!. ]*$", message)
                or re.search(r"\b(?:can you|do you support|co ho tro|co the|biet cach|lam sao|huong dan|cach dung|"
                             r"lam the nao|nhu the nao|nhu nao|the nao|la gi|nghia la gi|giai thich)\b", text))
    negative = re.search(rf"\b(?:{_QUESTION}(?: can| muon)?) (?:chay )?(?:back[- ]?test|mo phong)\b", text) or re.search(
        r"\bđừng\b", message, re.I)
    if not (question or correction or negative):
        return message
    example = selected or "AAPL"
    if negative:
        answer = "Mình chưa chạy mô phỏng."
    elif correction and (pending == "backtest" or last.get("tools") == ["run_backtest"]):
        answer = ("Đúng rồi, mình có thể chạy backtest. Bạn chỉ cần gửi mã và vốn, "
                  "ví dụ “FPT với 10 triệu đồng”.")
    else:
        intro = "Có. " if question and not re.search(r"\b(?:la gi|giai thich|huong dan)\b", text) else ""
        answer = (intro + "Backtest là thử một quy tắc mua bán trên giá trong quá khứ để xem lãi, lỗ và rủi ro. "
                  "Mình hỗ trợ RSI và giao cắt đường trung bình. Bạn muốn thử mã nào, với bao nhiêu vốn?")
    return {"assistant_message": answer,
        "answer_source": "local", "conversation": True, "tools": [], "tool_count": 0,
        "pending": None if negative else "backtest",
        "suggested_questions": [] if negative else [f"Backtest {example}", "Backtest RSI FPT với 10 triệu đồng"]}


def capital_for(text, symbol):
    """Đọc cả số, bậc nhân và đồng tiền. Nếu chưa hiểu thì không dùng vốn mặc định."""
    text = fold_text(text)
    matches = []
    code = currency_for_symbol(symbol)
    unclear = f"Mình chưa đọc rõ số vốn hoặc đơn vị. Bạn nhập lại số tiền, ví dụ 1000 {code}, nhé."
    for match in _AMOUNT.finditer(text):
        prefix, raw, scale, unit = match.groups()
        if not (prefix or unit or scale or re.search(
            r"\b(?:von(?: ban dau)?|voi|with|capital)\s*(?:la|:|=)?\s*$", text[:match.start()]
        )):
            # Chữ số của mã niêm yết, số phiên và tham số RSI không phải số vốn.
            if (re.match(r"\.[a-z]+\b|\s*(?:phien|ngay|nam|thang|tuan)\b", text[match.end():])
                    or re.search(r"\b(?:rsi|ma|tu|den|nam|from|since|until)\s*$", text[:match.start()])):
                continue
            raise ValueError(unclear)
        # Không chấp nhận một phần số tiền như "1" trong "1 ngàng đồng" hoặc "1 000".
        tail = text[match.end():].strip(" .?!,")
        if tail and not re.match(r"^(?:di|nhe|nha|thoi|giup|cho|theo|voi|dung|tu|den|hay|va|rsi|ma|please)\b", tail):
            raise ValueError(unclear)
        currencies = {"VND" if value in ("vnd", "dong", "d", "₫") else
                      "USD" if value in ("usd", "$", "do", "do la", "dollar", "dollars") else value.upper()
                      for value in (prefix, unit) if value}
        if currencies - {code}:
            raise ValueError(f"{symbol} được định giá bằng {code}. Hãy nhập vốn bằng {code} vì mô phỏng chưa hỗ trợ đổi tiền.")
        if re.fullmatch(r"[+-]?\d{1,3}([.,])\d{3}(?:\1\d{3})*", raw):
            raw = re.sub("[.,]", "", raw)
        if not re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", raw):
            raise ValueError("Hãy ghi rõ số vốn, ví dụ 1000 USD.")
        factor = _SCALE.get(scale, 1)
        capital = float(raw.replace(",", ".")) * factor
        if not math.isfinite(capital) or not 0 < capital <= 1e9:
            raise ValueError("Vốn mô phỏng phải lớn hơn 0 và không vượt quá 1 tỷ đơn vị tiền tệ.")
        matches.append(capital)
    if len(matches) > 1:
        raise ValueError("Mỗi lần mô phỏng cần một mức vốn. Bạn muốn dùng số tiền nào?")
    if not matches and re.search(r"\b(von|usd|vnd|do|dong|capital|nghin|ngan|trieu)\b|[$₫]|\b(?:voi|with) \d|\b\d+[a-z]", text):
        raise ValueError(unclear)
    return matches[0] if matches else None


# Chuyển kết quả của join về nơi gọi hàm.
def describe_simulation(question, result):
    symbol = result["symbol"]
    code = currency_for_symbol(symbol)

    # Định dạng số tiền theo mã tiền tệ. Với VND dùng số nguyên, các đơn vị còn lại giữ hai chữ số
    # thập phân.
    def money(value):
        return format_money(value, code)

    # Chuyển kết quả của strftime về nơi gọi hàm.
    def day(value):
        return date.fromisoformat(str(value)[:10]).strftime("%d/%m/%Y")

    rsi = result["strategy"] == "rsi_strategy"
    # Python xét rsi rồi chỉ tính nhánh được chọn để gán cho strategy.
    strategy = "RSI" if rsi else "giao cắt đường trung bình"
    rule = ("RSI đo sức mạnh của các biến động giá trong 14 phiên. Tín hiệu mua xuất hiện khi RSI dưới 30, tín hiệu bán khi RSI trên 70." if rsi else
            "Tín hiệu mua xuất hiện khi giá trung bình 20 phiên cắt lên đường trung bình 50 phiên, tín hiệu bán khi cắt xuống.")
    default = not re.search(r"\b(rsi|ma|crossover|giao cắt|trung bình)\b", question, re.I)
    lines = [f"**Mô phỏng {symbol} · {strategy}{' (mặc định)' if default else ''}**"]
    if re.search(r"\bappl\b", question, re.I) and symbol == "AAPL":
        lines.append("Mình hiểu “appl” là AAPL (Apple), mã bạn đang chọn.")
    if result.get("start_date") and result.get("end_date"):
        lines.append(f"Từ {day(result['start_date'])} đến {day(result['end_date'])}. {rule} Lệnh được thực hiện vào phiên kế tiếp.")
    initial, final = result.get("initial_capital"), result.get("final_capital")
    if initial and final is not None:
        if not re.search(r"\d", question.replace(symbol, "")):
            lines.append("Bạn chưa nhập vốn nên mình dùng vốn mô phỏng mặc định của trợ lý.")
        if code == "VND" and initial < 100_000:
            lines.append("Mô phỏng cho phép mua một phần cổ phiếu. Với số vốn nhỏ này, bạn có thể không mua được một cổ phiếu thật.")
        lines.append(f"Vốn ban đầu **{money(initial)}** → cuối kỳ **{money(final)}**.")
        lines.append(f"{'Lãi' if final >= initial else 'Lỗ'} {money(abs(final-initial))} "
                     f"({number_vi(result['total_return'], True)} trong cả giai đoạn).")
    else:
        lines.append(f"Tỷ suất sinh lời cả kỳ {number_vi(result.get('total_return'), True)}.")
    trades = result.get("number_of_trades")
    if trades:
        lines.append(f"Trong {trades} giao dịch đã đóng, {number_vi(result.get('win_rate'), True)} có lãi.")
    else:
        lines.append("Chưa có giao dịch đã đóng để tính tỷ lệ có lãi.")
    if result.get("maximum_drawdown") is not None:
        lines.append(f"Giá trị danh mục từng giảm {number_vi(abs(result['maximum_drawdown']), True)} "
                     "so với đỉnh trước đó, kể cả khi chưa bán.")
    if trades and result.get("sharpe_ratio") is not None:
        lines.append(f"Hệ số Sharpe là {number_vi(result['sharpe_ratio'])}. "
                     "Chỉ số này cho biết lợi nhuận thu được so với mức biến động của danh mục.")
    if result.get("benchmark_return") is not None:
        lines.append(comparison(result))
    if result.get("transaction_fee") is not None and result.get("slippage") is not None:
        lines.append(f"Giả định phí {number_vi(result['transaction_fee'], True)} và trượt giá "
                     f"{number_vi(result['slippage'], True)} mỗi lần mua hoặc bán. Cho phép mua một phần cổ phiếu.")
    lines.append(result.get("disclaimer") or "Kết quả quá khứ không bảo đảm lợi nhuận tương lai.")
    return "\n\n".join(lines)
