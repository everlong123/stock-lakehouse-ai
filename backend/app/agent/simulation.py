"""Read explicit simulation inputs and describe the engine's actual output."""
import math
import re
from datetime import date

from app.agent.finance_guide import number_vi
from app.core.constants import currency_for_symbol

SIMULATION = re.compile(r"\b(?:mô phỏng|mo phong|back[- ]?test(?:ing)?|giả lập giao dịch|gia lap giao dich)\b", re.I)
_AMOUNT = re.compile(
    r"(?<![\w.,])(?P<prefix>\$|usd\s*)?\s*(?P<number>[+-]?\d+(?:[.,]\d+)*)"
    r"\s*(?P<scale>k|nghìn|ngàn|trieu|triệu|tr|tỷ)?\s*"
    r"(?P<currency>usd|đô(?: la)?|dollars?|vnd|đồng|đ|₫|do)?(?!\w)", re.I)


# Điều kiện matches quyết định nhánh nào cung cấp giá trị trả về.
def capital_for(text, symbol):
    matches = []
    for match in _AMOUNT.finditer(text):
        prefix, raw, scale, unit = match.groups()
        if not (prefix or unit or scale or re.search(r"(vốn|von|với|voi|with|capital)\s*(?:là|la)?\s*$", text[:match.start()], re.I)):
            continue
        code = currency_for_symbol(symbol)
        given = "VND" if unit and unit.lower() in ("vnd", "đồng", "đ", "₫") else "USD" if prefix or unit else code
        if given != code or (prefix and given != "USD"):
            raise ValueError(f"{symbol} được định giá bằng {code}. Hãy nhập vốn bằng {code} vì mô phỏng chưa hỗ trợ đổi tiền.")
        if re.fullmatch(r"[+-]?\d{1,3}([.,])\d{3}(?:\1\d{3})*", raw):
            raw = re.sub("[.,]", "", raw)
        if not re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", raw):
            raise ValueError("Hãy ghi rõ số vốn, ví dụ 1000 USD.")
        factor = {"k": 1000, "nghìn": 1000, "ngàn": 1000, "triệu": 10**6,
                  "trieu": 10**6, "tr": 10**6, "tỷ": 10**9}.get((scale or "").lower(), 1)
        capital = float(raw.replace(",", ".")) * factor
        if not math.isfinite(capital) or not 0 < capital <= 1e9:
            raise ValueError("Vốn mô phỏng phải lớn hơn 0 và không vượt quá 1 tỷ đơn vị tiền tệ.")
        matches.append(capital)
    if len(matches) > 1:
        raise ValueError("Mỗi lần mô phỏng cần một mức vốn. Bạn muốn dùng số tiền nào?")
    if not matches and re.search(r"\b(vốn|von|usd|vnd|đô|đồng|capital)\b|\$", text, re.I):
        raise ValueError(f"Bạn muốn dùng bao nhiêu {currency_for_symbol(symbol)} làm vốn ban đầu?")
    return matches[0] if matches else None


# Chuyển kết quả của join về nơi gọi hàm.
def describe_simulation(question, result):
    symbol = result["symbol"]
    code = currency_for_symbol(symbol)

    # Định dạng số tiền theo mã tiền tệ. Với VND dùng số nguyên, các đơn vị còn lại giữ hai chữ số
    # thập phân.
    def money(value):
        amount = f"{value:,.0f}" if code == "VND" else f"{value:,.2f}"
        return amount.translate(str.maketrans(",.", ".,")) + " " + code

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
        if not re.search(r"\d", question):
            lines.append("Bạn chưa nhập vốn nên mình dùng mức mặc định của công cụ.")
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
        lines.append(f"Nếu mua và giữ {symbol} cùng kỳ, tỷ suất sinh lời là {number_vi(result['benchmark_return'], True)}.")
    if result.get("transaction_fee") is not None and result.get("slippage") is not None:
        lines.append(f"Giả định phí {number_vi(result['transaction_fee'], True)} và trượt giá "
                     f"{number_vi(result['slippage'], True)} mỗi lần mua hoặc bán. Cho phép mua một phần cổ phiếu.")
    lines.append(result.get("disclaimer") or "Kết quả quá khứ không bảo đảm lợi nhuận tương lai.")
    return "\n\n".join(lines)
