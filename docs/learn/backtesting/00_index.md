# Mục 6 — Backtesting

> Phần này giải thích chiến lược phát tín hiệu, engine khớp lệnh, portfolio/fees/slippage, metrics và walk-forward. Câu hỏi timing quan trọng nhất được trả lời rõ: **tín hiệu được tính từ giá đóng cửa phiên t, được khớp tại giá mở cửa phiên t+1; nếu open thiếu thì dùng close của phiên t+1.**

## Bộ file

| File | Cụm kiến thức | Kết quả cần đạt |
|---|---|---|
| `01_signal_execution.md` | Signal, MA crossover, RSI và next-bar execution | Nói đúng tín hiệu ở phiên nào và lệnh khớp ở phiên nào. |
| `02_portfolio_costs.md` | Vốn, all-in, phí, trượt giá và forced close | Tính được cash/position/fee/fill price và lệnh cuối kỳ. |
| `03_metrics_benchmark.md` | Return, drawdown, Sharpe, win rate, profit factor, buy-and-hold | Hiểu công thức và giới hạn từng metric. |
| `04_walkforward_lookahead.md` | Walk-forward, out-of-sample và look-ahead bias | Phân biệt backtest toàn lịch sử với đánh giá ngoài mẫu. |
| `05_api_web_report.md` | Backtesting API, 3 tab UI và report đa mã | Biết form nào chạy lại, form nào đọc report có sẵn và không nhầm kết quả demo. |

Mỗi file kiến thức có đủ sáu mục:

1. Tóm tắt 30 giây và bài toán thực tế.
2. Mental model và luồng dữ liệu, có sơ đồ cùng bước đọc/ghi.
3. Bản đồ code và cú pháp/pattern trọng tâm.
4. Tư duy thiết kế và trade-off.
5. Điểm gãy và câu hỏi phản biện.
6. Quiz 12–15 câu, có đáp án và phân tích lựa chọn sai.

## Timing bắt buộc phải thuộc

```text
Bar t close
   ↓ strategy.generate_signals(frame)
signal[t] = +1 / -1 / 0
   ↓ engine: execution_signal = signals.shift(1)
Bar t+1 open
   ↓ simulator
fill price = open × (1 ± slippage)
   ↓
fee + portfolio state + mark-to-market at t+1 close
```

- Buy signal ở close `t` không được khớp ở close `t`.
- Signal được shift sang bar kế tiếp.
- Buy khớp tại open `t+1`, slippage làm giá mua tăng.
- Sell khớp tại open `t+1`, slippage làm giá bán giảm.
- Nếu open thiếu, simulator dùng close của chính bar thực thi.
- Nếu còn vị thế ở cuối frame, simulator force-close tại close cuối kỳ và vẫn tính phí/trượt.

## Quy tắc chống bịa

- Backtest là mô phỏng lịch sử, không phải giao dịch thật.
- Return/Sharpe/drawdown không chứng minh lợi nhuận tương lai.
- Buy-and-hold benchmark dùng cùng symbol, bars, fees, slippage và execution convention.
- Vốn ban đầu đổi dollar/PnL/quantity nhưng không đổi tỷ suất nếu mọi tỷ lệ giữ nguyên.
- Phí và trượt giá có thể đổi kết luận dù số tín hiệu không đổi.
- Walk-forward report đa mã được tạo trước và API đọc report; không phải mỗi lần mở tab đều chạy lại.
