# 02 — Vốn, phí, trượt giá và lệnh cuối kỳ

> **Mục tiêu:** tính được cách vốn chuyển thành vị thế, cách phí/trượt làm thay đổi fill price và vì sao final capital phải bao gồm forced close cuối chuỗi.

## 1. Tóm tắt 30 giây và bài toán thực tế

Portfolio hiện tại là long-only, một vị thế, all-in và cho phép cổ phiếu lẻ. Khi mua, toàn bộ cash khả dụng được dùng để mua sau khi dành phí; giá mua chịu slippage tăng. Khi bán, giá bán chịu slippage giảm và trừ phí bán. Entry fee được lưu lại để PnL round-trip bao gồm cả hai loại phí.

```text
cash
  ↓ buy at open[t+1] × (1 + slippage)
position_qty + entry_fee
  ↓ mark-to-market each close
sell at open[t+1] × (1 - slippage)
  ↓ exit_fee + entry_fee
cash/final capital + realized trade PnL
```

## 2. Mental model và luồng dữ liệu

### 2.1. Mua all-in

Với cash `C`, fill price `P_buy × (1+s)` và fee `f`:

\[
spendable = \frac{C}{1+f}
\]
\[
quantity = \frac{spendable}{P_{buy}(1+s)}
\]
\[
entry\_fee = quantity \times fill\_price \times f
\]

Sau lệnh, cash gần bằng zero, position quantity dương. Floating-point tolerance nhỏ được dùng để không reject lệnh chỉ vì cost vượt cash vài phần rất nhỏ.

### 2.2. Bán và PnL

Với fill sell `P_sell × (1-s)`:

\[
proceeds = quantity \times fill\_price
\]
\[
exit\_fee = proceeds \times f
\]
\[
PnL = proceeds - exit\_fee - entry\_fee - entry\_notional
\]

`return_pct = PnL / (entry_notional + entry_fee)`. Trade `fees` bao gồm entry và exit fee.

### 2.3. Vốn ban đầu

Nếu giữ cùng signal/fee/slippage:

- tăng initial capital 10 lần → final dollar/PnL/quantity gần 10 lần;
- total return %, Sharpe, drawdown %, số signal/trade không đổi;
- phí dollar tăng theo notional.

Đó là lý do UI phân biệt thông số vốn với thông số làm đổi chiến lược/execution.

### 2.4. Phí và trượt

| Tham số | Mua | Bán | Đổi số signal? | Đổi return? |
|---|---|---|---|---|
| Transaction fee | Trừ trên buy notional | Trừ trên sell proceeds | Không | Có |
| Slippage | Fill price tăng | Fill price giảm | Không | Có |
| MA/RSI parameters | Signal đổi | Signal đổi | Có | Có |
| Initial capital | Dollar scale | Dollar scale | Không | % thường không |

Phí 5% mỗi lần khớp có thể làm strategy nhiều trade thua mạnh, trong khi buy-and-hold ít lần khớp hơn.

### 2.5. Mark-to-market và forced close

Mỗi bar, equity được ghi:

\[
equity_t = cash_t + position_t \times close_t
\]

Nếu còn vị thế sau bar cuối, simulator bán tại close cuối với sell slippage/fee và thay equity cuối bằng cash sau forced close. Không làm bước này sẽ báo final capital cao hơn số tiền thực tế sau chi phí đóng.

### 2.6. Mua-và-giữ benchmark

Buy-and-hold dùng cùng frame, cùng fee/slippage và cùng next-bar convention. Nó không được miễn phí để làm strategy trông tốt hơn. Benchmark mặc định phát buy ở bar đầu rồi execution shift khiến entry ở bar thứ hai, trừ walk-forward có `prior_decision=True` để biểu diễn đã có quyết định trước test window.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Portfolio/cash/position | [`backend/app/backtesting/portfolio.py`](../../backend/app/backtesting/portfolio.py) |
| Shared simulation loop | [`backend/app/backtesting/simulator.py`](../../backend/app/backtesting/simulator.py) |
| Trade record | [`backend/app/backtesting/trade.py`](../../backend/app/backtesting/trade.py) |
| Engine parameters | [`backend/app/backtesting/engine.py`](../../backend/app/backtesting/engine.py) |
| Buy-and-hold | [`backend/app/backtesting/benchmark.py`](../../backend/app/backtesting/benchmark.py) |
| UI explanation | [`docs/backtest.md`](../backtest.md) |

### Pattern cần hiểu

- `Portfolio.buy()` tính fill/fee/quantity và giữ `entry_fees`.
- `Portfolio.sell()` tính net proceeds, round-trip PnL và append realized trade.
- `simulate()` mark-to-market từng close và forced close cuối.
- `slippage` là fraction, không phải percentage-point nhập dạng 5 thay vì 0.05.
- `transaction_fee=0.001` nghĩa 0,1% mỗi lần khớp.

## 4. Tư duy thiết kế và trade-off

### Vì sao all-in một vị thế?

Đơn giản hóa nghiên cứu timing và làm UI dễ giải thích. Đổi lại chưa mô phỏng portfolio đa tài sản, position sizing/risk limit, short selling hay partial fills.

### Vì sao cho phép fractional shares?

Giữ tỷ lệ vốn không bị ảnh hưởng bởi giá cổ phiếu nhỏ/vốn nhỏ. Đổi lại không phản ánh mọi broker/exchange constraint ngoài đời.

### Vì sao benchmark trả cùng chi phí?

Nếu strategy trả phí nhưng benchmark không trả, excess return bị thổi phồng. Cùng execution convention giúp câu hỏi “timing có tốt hơn giữ không?” công bằng hơn.

### Khi nào simulator chưa đủ?

Cần mở rộng nếu nghiên cứu thanh khoản, bid/ask spread, volume cap, order queue, stop order, overnight gap, borrow fee, shorting, dividend/corporate action hoặc market impact.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Phí mua bị quên | `entry_fees` được lưu và đưa vào PnL round-trip. |
| Slippage mua/bán | Mua tăng giá, bán giảm giá theo fraction. |
| Vốn đổi nhưng return đổi? | Tỷ lệ thường không đổi; dollar/PnL/quantity đổi. |
| Lệnh cuối kỳ | Forced close tại close cuối, vẫn phí/trượt. |
| Benchmark | Cùng bars/fee/slippage/execution với strategy. |
| Cash tolerance | Chống reject do floating-point rất nhỏ, không cho phép vượt cash thật. |
| All-in | Một vị thế long-only; chưa phải portfolio thực tế đầy đủ. |

**Câu hỏi gài:** “Tăng vốn từ 1.000 lên 10.000 thì strategy tốt hơn không?”

> Không về tỷ suất, số signal hay ngày giao dịch nếu các tỷ lệ giữ nguyên; chỉ final dollar, PnL dollar, quantity và phí dollar tăng theo quy mô vốn.

## 6. Quiz tự kiểm tra

### Câu 1 — Slippage khi mua làm gì?

A. Fill price tăng.
B. Fill price giảm.
C. Không ảnh hưởng.
D. Đổi signal.

**Đáp án: A.**

**Giải thích đúng:** `buy fill = price × (1 + slippage)`.

**Vì sao lựa chọn khác sai:** B là bán; C/D sai.

### Câu 2 — Slippage khi bán làm gì?

A. Fill price tăng.
B. Fill price giảm.
C. Tăng vốn.
D. Đổi RSI.

**Đáp án: B.**

**Giải thích đúng:** `sell fill = price × (1 - slippage)`.

**Vì sao lựa chọn khác sai:** A ngược; C/D không liên quan.

### Câu 3 — Phí được tính khi nào?

A. Chỉ buy.
B. Cả buy và sell.
C. Chỉ forced close.
D. Chỉ benchmark.

**Đáp án: B.**

**Giải thích đúng:** Trade fees gồm entry và exit.

**Vì sao lựa chọn khác sai:** A/C/D thiếu.

### Câu 4 — All-in nghĩa gì?

A. Dùng toàn bộ cash khả dụng cho một vị thế mua.
B. Mua mọi mã.
C. Short toàn vốn.
D. Không dùng phí.

**Đáp án: A.**

**Giải thích đúng:** Portfolio long-only một vị thế.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Tăng vốn 10 lần, signal có đổi không?

A. Có.
B. Không nếu strategy/fee/slippage giữ nguyên.
C. Chỉ RSI đổi.
D. Chỉ MA đổi.

**Đáp án: B.**

**Giải thích đúng:** Vốn scale dollar, không đổi indicator signal.

**Vì sao lựa chọn khác sai:** C/D không liên quan.

### Câu 6 — Vì sao giữ entry fee trong Portfolio?

A. Để PnL round-trip gồm cả phí mua.
B. Để tăng số trade.
C. Để đổi signal.
D. Để tạo benchmark.

**Đáp án: A.**

**Giải thích đúng:** Cash đã trừ entry fee nên PnL phải phản ánh nó.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Forced close dùng giá nào?

A. Close bar cuối.
B. Open bar đầu.
C. Giá tương lai.
D. Average price.

**Đáp án: A.**

**Giải thích đúng:** Không có next bar để execute, nên đóng tại close cuối theo rule.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Nếu bỏ forced close thì sao?

A. Final capital có thể cao hơn thực tế vì chưa trừ chi phí đóng.
B. Không ảnh hưởng.
C. Số signal đổi.
D. Sharpe luôn đúng hơn.

**Đáp án: A.**

**Giải thích đúng:** Equity cuối còn mark vị thế mở.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Fee 0.001 nghĩa gì?

A. 0,001%.
B. 0,1%.
C. 1%.
D. 10%.

**Đáp án: B.**

**Giải thích đúng:** Fraction ×100 = 0,1%.

**Vì sao lựa chọn khác sai:** A/C/D sai đơn vị.

### Câu 10 — Buy-and-hold benchmark có trả fee không?

A. Không.
B. Có, cùng policy strategy.
C. Chỉ fee bán.
D. Chỉ khi lỗ.

**Đáp án: B.**

**Giải thích đúng:** Fair paired comparison.

**Vì sao lựa chọn khác sai:** A/C/D làm benchmark không công bằng.

### Câu 11 — Cash tolerance dùng để gì?

A. Chấp nhận sai số float rất nhỏ khi tính cost.
B. Cho phép mua vượt tiền lớn.
C. Tăng slippage.
D. Bỏ fee.

**Đáp án: A.**

**Giải thích đúng:** Tolerance relative nhỏ, vẫn chặn vượt cash thật.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — All-in model chưa mô phỏng gì?

A. Nhiều vị thế/portfolio allocation/short/partial fill.
B. Phí.
C. Slippage.
D. Cash.

**Đáp án: A.**

**Giải thích đúng:** Đây là giới hạn scope.

**Vì sao lựa chọn khác sai:** B/C/D đã có.

### Câu 13 — Nếu phí tăng nhưng MA/RSI giữ nguyên?

A. Signal/trade dates giữ, return/ending cash đổi.
B. Signal luôn đổi.
C. Không gì đổi.
D. Horizon đổi.

**Đáp án: A.**

**Giải thích đúng:** Cost ảnh hưởng execution economics, không indicator.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Vì sao benchmark cùng symbol?

A. So timing trên cùng asset/bar, không trộn index/currency.
B. Để benchmark luôn thắng.
C. Vì UI chỉ có một symbol.
D. Vì RSI.

**Đáp án: A.**

**Giải thích đúng:** Buy-and-hold cùng instrument là null hypothesis chặt.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng về portfolio?

A. Final capital net cả phí/trượt và forced close; backtest vẫn là mô phỏng lịch sử.
B. Final capital là gross luôn.
C. Phí chỉ để hiển thị.
D. Forced close không cần.

**Đáp án: A.**

**Giải thích đúng:** Đây là semantics simulator/portfolio.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Portfolio long-only, một vị thế, all-in. Mua tại open phiên thực thi cộng slippage và phí; bán tại open trừ slippage và phí. PnL gồm cả entry/exit fee. Vị thế còn mở cuối chuỗi bị force-close tại close cuối. Vốn đổi quy mô dollar, không tự đổi tỷ suất hay số signal.”
