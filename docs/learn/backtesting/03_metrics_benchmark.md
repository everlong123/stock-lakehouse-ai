# 03 — Metrics và Benchmark

> **Mục tiêu:** hiểu công thức return, maximum drawdown, Sharpe, win rate, profit factor và cách so với buy-and-hold đúng phạm vi.

## 1. Tóm tắt 30 giây và bài toán thực tế

Metrics được tính từ equity curve và realized trades. `total_return` đo vốn cuối so vốn đầu; `maximum_drawdown` đo sụt giảm sâu nhất từ đỉnh; Sharpe dùng mean/std của periodic equity returns annualized với 252 periods; win rate tính trade có PnL dương trên trade đóng; profit factor là gross profit/gross loss.

Không metric nào tự chứng minh lợi nhuận tương lai. Benchmark buy-and-hold trên cùng bars, cùng fee/slippage và execution là mốc bắt buộc.

## 2. Mental model và luồng dữ liệu

```mermaid
flowchart LR
    P["Portfolio equity curve"] --> R["Total return"]
    P --> DD["Running max → drawdown"]
    P --> SH["Periodic returns → Sharpe"]
    T["Closed trades"] --> W["Win rate"]
    T --> PF["Profit factor"]
    P --> B["Buy-and-hold same bars/costs"]
    R --> V["Paired verdict"]
    DD --> V
    SH --> V
    B --> V
```

### Công thức

#### Total return

\[
R = \frac{Equity_{final}}{Capital_{initial}} - 1
\]

#### Drawdown

\[
DD_t = \frac{Equity_t - RunningMax_t}{RunningMax_t}
\]

`maximum_drawdown = min(DD_t)`, thường là số âm. -0,10 nghĩa tài khoản giảm 10% từ đỉnh.

#### Sharpe

\[
Sharpe = \sqrt{252}\times \frac{mean(periodic\ returns)}{std(periodic\ returns)}
\]

Code không trừ risk-free rate; std là sample std theo Pandas. Nếu returns rỗng/std zero, Sharpe trả 0.

#### Win rate

\[
WinRate = \frac{\#(PnL > 0)}{\# closed\ trades}
\]

Trade hòa vốn nằm trong denominator nhưng không phải win/loss.

#### Profit factor

\[
PF = \frac{GrossProfit}{|GrossLoss|}
\]

Nếu không có loss, kết quả `None`, không nên tự biến thành infinity.

### Benchmark verdict

Engine trả `excess_return_vs_benchmark` và `beat_benchmark`. Verdict cũng so total return, Sharpe và drawdown. Drawdown âm: giá trị lớn hơn (ít âm hơn) là tốt hơn.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Metrics | [`backend/app/backtesting/metrics.py`](../../backend/app/backtesting/metrics.py) |
| Engine result/verdict | [`backend/app/backtesting/engine.py`](../../backend/app/backtesting/engine.py) |
| Benchmark | [`backend/app/backtesting/benchmark.py`](../../backend/app/backtesting/benchmark.py) |
| Portfolio equity | [`backend/app/backtesting/portfolio.py`](../../backend/app/backtesting/portfolio.py) |
| Walk-forward paired metrics | [`backend/app/backtesting/walk_forward.py`](../../backend/app/backtesting/walk_forward.py) |
| UI report | [`docs/backtest.md`](../backtest.md) |

### Pattern cần hiểu

- `equity_curve` là nguồn cho return/drawdown/Sharpe.
- `realized_trades` là nguồn cho win rate/profit factor.
- Benchmark gọi cùng `simulate()` nên execution/cost không drift.
- `maximum_drawdown` âm; so sánh raw sign phải cẩn thận.
- `excess_return` là chênh lệch fraction, khi hiển thị cần đổi thành percentage points.

## 4. Tư duy thiết kế và trade-off

### Vì sao không chỉ dùng total return?

Total return không nói volatility/path/risk. Hai strategy cùng return có thể có drawdown/Sharpe hoàn toàn khác.

### Vì sao drawdown tính từ equity curve?

Risk xảy ra theo path, không chỉ entry/exit trade PnL. Equity curve giữ biến động từng bar.

### Vì sao benchmark cùng bars?

Cùng symbol/period/cost giúp kết luận đúng câu hỏi timing. So với market index là câu hỏi khác.

### Giới hạn metric

Sharpe nhạy sample/frequency/distribution, win rate bỏ qua magnitude, profit factor bỏ qua timing/capital path, max drawdown chỉ phản ánh sample. Cần xem tất cả cùng baseline/cost/window.

## 5. Điểm gãy và câu hỏi phản biện

| Metric/điểm | Trả lời ngắn |
|---|---|
| Sharpe | Annualized mean/std periodic return, không risk-free trong code. |
| Drawdown -10% | Equity thấp hơn running peak 10%; ít âm hơn là tốt hơn. |
| Win rate | Tỷ lệ trade đóng có PnL dương, không phải tỷ lệ phiên tăng. |
| Profit factor None | Không có gross loss để tính, không phải vô hạn chắc chắn. |
| Excess return | Strategy return trừ benchmark return trên cùng bars. |
| Return cao | Chưa đủ; xem drawdown/cost/exposure/benchmark. |
| Benchmark | Cùng instrument/friction/execution. |
| Sharpe bằng 0 | Có thể returns rỗng/std zero, không nhất thiết “không có lợi nhuận”. |

**Câu hỏi gài:** “Win rate 70% có nghĩa strategy tốt hơn buy-and-hold không?”

> Không. Win rate chỉ đếm trade thắng; một vài loss lớn có thể xóa nhiều wins. Cần total return, drawdown, Sharpe, profit factor và benchmark trên cùng bars.

## 6. Quiz tự kiểm tra

### Câu 1 — Total return công thức nào đúng?

A. final capital/initial capital - 1.
B. wins/trades.
C. mean/std.
D. peak - trough.

**Đáp án: A.**

**Giải thích đúng:** Đây là tỷ suất toàn kỳ.

**Vì sao lựa chọn khác sai:** B win rate; C Sharpe; D chưa chuẩn hóa drawdown.

### Câu 2 — Maximum drawdown đo gì?

A. Mức giảm sâu nhất từ running peak.
B. Số trade.
C. Fee.
D. RSI.

**Đáp án: A.**

**Giải thích đúng:** Dựa equity path.

**Vì sao lựa chọn khác sai:** B/C/D khác metric.

### Câu 3 — Drawdown -0.10 nghĩa gì?

A. Tăng 10%.
B. Giảm 10% từ đỉnh.
C. Sharpe -0.1.
D. Fee 10%.

**Đáp án: B.**

**Giải thích đúng:** Drawdown được lưu fraction âm.

**Vì sao lựa chọn khác sai:** A/C/D sai.

### Câu 4 — Sharpe code dùng gì?

A. sqrt(252) × mean periodic return/std.
B. wins/trades.
C. return - benchmark.
D. close/open.

**Đáp án: A.**

**Giải thích đúng:** Không trừ risk-free trong implementation.

**Vì sao lựa chọn khác sai:** B/C/D là metric/timing khác.

### Câu 5 — Win rate denominator là gì?

A. Closed trades, kể cả hòa.
B. Số phiên.
C. Vốn.
D. Số indicator.

**Đáp án: A.**

**Giải thích đúng:** `pnl > 0` là win, trade hòa vẫn nằm denominator.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Profit factor là gì?

A. Gross profit / absolute gross loss.
B. Return / fee.
C. Wins / days.
D. Sharpe / drawdown.

**Đáp án: A.**

**Giải thích đúng:** Đo tỷ lệ lãi gộp so lỗ gộp.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Vì sao benchmark cùng fees?

A. Fair comparison.
B. Để strategy luôn thua.
C. Để tăng trades.
D. Vì API.

**Đáp án: A.**

**Giải thích đúng:** Benchmark free fills sẽ làm comparison lệch.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Sharpe cao chứng minh lợi nhuận tương lai?

A. Có.
B. Không, chỉ là historical risk-adjusted metric.
C. Có nếu UI đẹp.
D. Có nếu win rate cao.

**Đáp án: B.**

**Giải thích đúng:** Backtest historical không guarantee future.

**Vì sao lựa chọn khác sai:** A/C/D phóng đại.

### Câu 9 — Excess return là gì?

A. Strategy return - benchmark return same window.
B. Gross profit.
C. Drawdown.
D. Fee.

**Đáp án: A.**

**Giải thích đúng:** Paired comparison.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Drawdown ít âm hơn nghĩa gì?

A. Tốt hơn về mức sụt giảm.
B. Tệ hơn luôn.
C. Không so được.
D. Fee cao hơn.

**Đáp án: A.**

**Giải thích đúng:** -0.03 tốt hơn -0.10.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Win rate cao nhưng profit factor thấp có thể không?

A. Có, vì wins nhỏ/losses lớn.
B. Không thể.
C. Chỉ khi RSI.
D. Chỉ khi capital zero.

**Đáp án: A.**

**Giải thích đúng:** Count wins khác magnitude PnL.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Vì sao equity curve cần forced close?

A. Để final capital net và drawdown/return reconcile với trade.
B. Để tăng signal.
C. Để chọn strategy.
D. Để đổi horizon.

**Đáp án: A.**

**Giải thích đúng:** Open position cuối chưa phản ánh exit cost.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Benchmark buy-and-hold khác market index thế nào?

A. Cùng symbol/period, không phải asset index khác.
B. Luôn dùng SPX.
C. Không có fee.
D. Chỉ là chart.

**Đáp án: A.**

**Giải thích đúng:** Null hypothesis là hold cùng instrument.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Nếu không có losses, profit factor?

A. `None`/không xác định theo code.
B. Luôn 0.
C. Luôn 1.
D. Drawdown.

**Đáp án: A.**

**Giải thích đúng:** Tránh chia cho zero.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận metric đúng?

A. Đọc return cùng drawdown/Sharpe/trade metrics và benchmark.
B. Chỉ nhìn win rate.
C. Chỉ nhìn final capital.
D. Sharpe cao = guarantee.

**Đáp án: A.**

**Giải thích đúng:** Không metric đơn lẻ đủ.

**Vì sao lựa chọn khác sai:** B/C/D thiếu/sai.

## Ghi nhớ trước khi thuyết trình

> “Return đo vốn cuối, drawdown đo đường đi từ đỉnh, Sharpe đo return trên biến động, win rate đếm trade thắng, profit factor so gross profit/loss. Tất cả là historical metrics. Strategy phải so buy-and-hold trên cùng symbol, bars, phí, trượt và execution.”
