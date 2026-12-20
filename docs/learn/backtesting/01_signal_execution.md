# 01 — Signal và next-bar execution

> **Mục tiêu:** hiểu signal mua/bán được tạo ở đâu, MA crossover/RSI phát signal thế nào và chính xác signal ở phiên nào được khớp ở phiên nào.

## 1. Tóm tắt 30 giây và bài toán thực tế

Strategy đọc chuỗi close đến phiên `t` và phát signal tại `t`. Engine không khớp ngay signal đó; nó dịch signal một bar bằng `signals.shift(1)`. Simulator dùng execution signal ở bar `t+1`, khớp open của `t+1` hoặc close `t+1` nếu open thiếu.

```text
close[t] → strategy signal[t]
             +1 buy / -1 sell / 0 hold
                   ↓ shift(1)
open[t+1] → fill order
close[t+1] → mark-to-market
```

Đây là thiết kế chống look-ahead cơ bản: chiến lược chỉ dùng close đã đóng để ra quyết định, lệnh chỉ được khớp ở phiên sau.

## 2. Mental model và luồng dữ liệu

### 2.1. Sequence một giao dịch

```mermaid
sequenceDiagram
    participant B as Bar t
    participant S as Strategy
    participant E as Engine
    participant N as Bar t+1
    participant P as Portfolio

    B->>S: close/high/low/indicator đã biết
    S-->>E: signal[t] = +1 hoặc -1
    E->>E: execution_signal = shift(1)
    E->>N: đọc open[t+1]
    E->>P: buy/sell tại next open + phí/trượt
    N->>P: mark-to-market tại close[t+1]
```

### 2.2. MA crossover

`MACrossoverStrategy`:

1. tính `short_ma = SMA(short_window)`;
2. tính `long_ma = SMA(long_window)`;
3. `position = (short_ma > long_ma).astype(int)`;
4. `position.diff()` tạo crossing;
5. +1 là golden cross/buy, -1 là death cross/sell, 0 là không đổi.

```text
SMA ngắn cắt lên SMA dài tại close t
    → signal[t] = +1
    → buy tại open t+1
```

Không mua lại mỗi bar khi short MA vẫn ở trên long MA; chỉ crossing tạo signal.

### 2.3. RSI strategy

RSI có range 0–100:

- RSI vừa cắt xuống dưới `lower_threshold` (mặc định 30) → buy;
- RSI vừa cắt lên trên `upper_threshold` (mặc định 70) → sell;
- signal lặp khi vẫn nằm dưới/trên ngưỡng bị loại bằng previous non-zero signal logic.

`rsi_period` là số phiên dùng tính RSI, không phải “sau N phiên sẽ mua”.

### 2.4. Execution signal

Engine:

```python
signals = strategy.generate_signals(frame)
execution_signal = signals.shift(1).fillna(0)
```

Nếu `signal[t] = +1`, sau shift `execution_signal[t+1] = +1`. Simulator không shift thêm lần nữa. Đây là điểm dễ nhầm khi đọc code: shift nằm ở engine, không nằm trong strategy/simulator.

### 2.5. Open fallback

Simulator lấy:

```python
exec_price = opens[index]
if open is missing:
    exec_price = closes[index]
```

Bar thực thi vẫn là `t+1`; chỉ fill field đổi từ open sang close của cùng bar. Fallback phải được ghi trong trade/report vì nó làm execution assumption khác open thực tế.

### 2.6. Tín hiệu cuối kỳ và forced close

Signal sell ở bar cuối không có bar kế tiếp để execute. Nếu vị thế còn mở sau vòng lặp, simulator force-close tại close của bar cuối, tính sell slippage/fee, cập nhật final equity và marker `forced=True`.

Đây không phải signal sell mới ở close cuối; là quy tắc kết thúc mô phỏng để final capital là vị thế flat.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Engine/timing | [`backend/app/backtesting/engine.py`](../../backend/app/backtesting/engine.py) |
| Shared simulator | [`backend/app/backtesting/simulator.py`](../../backend/app/backtesting/simulator.py) |
| MA strategy | [`backend/app/backtesting/strategies/ma_crossover.py`](../../backend/app/backtesting/strategies/ma_crossover.py) |
| RSI strategy | [`backend/app/backtesting/strategies/rsi_strategy.py`](../../backend/app/backtesting/strategies/rsi_strategy.py) |
| Strategy contract | [`backend/app/backtesting/strategy_base.py`](../../backend/app/backtesting/strategy_base.py) |
| Trade record | [`backend/app/backtesting/trade.py`](../../backend/app/backtesting/trade.py) |
| UI explanation | [`docs/backtest.md`](../backtest.md) |

### Pattern cần hiểu

- Strategy chỉ tạo signal; không thực hiện order.
- Engine shift signal đúng một bar.
- Simulator nhận execution signal đã align, không shift lại.
- Signal time và execution time được lưu riêng trong markers/trade.
- Forced close có `forced=True` và không phải signal bình thường.

## 4. Tư duy thiết kế và trade-off

### Vì sao không khớp cùng close?

Khớp cùng close sẽ dùng giá đóng cửa mà signal vừa quan sát, thường không thể biết/khớp đúng trong thực tế và tạo look-ahead bias. Next-bar open mô phỏng quyết định sau khi bar đóng.

**Đánh đổi:** bỏ qua biến động giữa close t và open t+1; nhưng assumption rõ và nhất quán.

### Vì sao fallback close khi open thiếu?

Giữ mô phỏng chạy khi dataset thiếu open, nhưng kết quả không còn phản ánh open execution. Cần ghi rõ fallback và không so sánh mù với run có đầy đủ open.

### Khi nào next-bar chưa đủ?

Tick/intraday execution, overnight gap, partial fills, liquidity/volume limit, order queue và latency cần simulator chi tiết hơn. Backtest hiện tại là long-only, một vị thế, all-in, fractional shares.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| Signal ở phiên nào? | Close của bar t. |
| Lệnh khớp ở đâu? | Open bar t+1; thiếu open thì close t+1. |
| Vì sao shift(1)? | Đưa signal t sang execution bar t+1. |
| Signal cuối kỳ | Không có next bar; vị thế force-close close cuối. |
| MA crossover | Chỉ crossing, không lặp buy mỗi bar. |
| RSI period | Số phiên tính RSI, không phải delay order. |
| Same-close execution | Có nguy cơ look-ahead/unrealistic fill. |
| Tín hiệu trong simulator? | Không; simulator nhận execution_signal đã shift. |

**Câu hỏi gài:** “Nếu SMA cắt lên tại close ngày thứ Hai thì mua giá nào?”

> Mua ở phiên kế tiếp, tức giá mở cửa thứ Ba; nếu open thứ Ba thiếu thì fallback close thứ Ba. Không mua tại close thứ Hai.

## 6. Quiz tự kiểm tra

### Câu 1 — Tín hiệu được tính ở đâu?

A. Close bar t.
B. Open bar t+1.
C. Close cuối toàn lịch sử.
D. Frontend.

**Đáp án: A.**

**Giải thích đúng:** Strategy đọc dữ liệu đã đóng của bar t.

**Vì sao lựa chọn khác sai:** B là execution; C/D sai layer.

### Câu 2 — Lệnh mua signal[t] được khớp khi nào?

A. Close t.
B. Open t+1.
C. Open t-1.
D. Khi UI refresh.

**Đáp án: B.**

**Giải thích đúng:** Engine shift signal một bar.

**Vì sao lựa chọn khác sai:** A có look-ahead; C/D sai.

### Câu 3 — `signals.shift(1)` làm gì?

A. Dời signal sang bar thực thi kế tiếp.
B. Tính SMA.
C. Tính phí.
D. Đóng vị thế cuối kỳ.

**Đáp án: A.**

**Giải thích đúng:** Đây là timing boundary.

**Vì sao lựa chọn khác sai:** B/C/D thuộc logic khác.

### Câu 4 — Open thiếu thì fill ở đâu?

A. Open phiên trước.
B. Close của bar thực thi t+1.
C. Giá trung bình.
D. Zero.

**Đáp án: B.**

**Giải thích đúng:** Simulator có fallback cùng bar.

**Vì sao lựa chọn khác sai:** A/C/D không có trong code.

### Câu 5 — MA crossover buy signal nghĩa gì?

A. Short SMA vừa cắt lên long SMA.
B. Short SMA luôn cao hơn long.
C. RSI dưới 30.
D. Volume zero.

**Đáp án: A.**

**Giải thích đúng:** `position.diff()` tạo crossing.

**Vì sao lựa chọn khác sai:** B không tạo signal lặp; C là RSI; D sai.

### Câu 6 — RSI period 14 nghĩa gì?

A. Nhìn 14 phiên để tính RSI.
B. Mua sau 14 phiên.
C. Khớp lệnh sau 14 ngày.
D. Có 14 mã.

**Đáp án: A.**

**Giải thích đúng:** Period là indicator window.

**Vì sao lựa chọn khác sai:** B/C/D nhầm.

### Câu 7 — RSI buy signal thường xảy ra khi nào?

A. Vừa cắt xuống dưới lower threshold.
B. Vẫn dưới 30 mỗi bar.
C. Vừa cắt lên trên 70.
D. Close bằng open.

**Đáp án: A.**

**Giải thích đúng:** Strategy loại tín hiệu lặp.

**Vì sao lựa chọn khác sai:** B lặp order; C là sell; D không liên quan.

### Câu 8 — Vị thế còn mở cuối dữ liệu xử lý thế nào?

A. Bỏ qua.
B. Force-close tại close cuối và tính phí/trượt.
C. Dùng giá tương lai.
D. Giữ vô hạn.

**Đáp án: B.**

**Giải thích đúng:** Final capital phải là flat book.

**Vì sao lựa chọn khác sai:** A làm final capital sai; C look-ahead; D không kết thúc mô phỏng.

### Câu 9 — Simulator có shift signal không?

A. Có hai lần.
B. Không; engine đã shift trước.
C. Chỉ RSI.
D. Chỉ UI.

**Đáp án: B.**

**Giải thích đúng:** Tránh lệch hai bar.

**Vì sao lựa chọn khác sai:** A tạo timing sai; C/D sai.

### Câu 10 — Same-close execution nguy hiểm vì sao?

A. Có thể dùng close để quyết định rồi khớp chính close đó.
B. Vì không có RSI.
C. Vì Sharpe.
D. Vì MySQL.

**Đáp án: A.**

**Giải thích đúng:** Đây là look-ahead/unrealistic assumption.

**Vì sao lựa chọn khác sai:** B/C/D không phải nguyên nhân.

### Câu 11 — Marker entry lưu gì?

A. Execution timestamp/price và signal_time riêng.
B. Chỉ close cuối.
C. Chỉ fee.
D. Chỉ symbol.

**Đáp án: A.**

**Giải thích đúng:** Trace signal→execution cần hai mốc.

**Vì sao lựa chọn khác sai:** B/C/D thiếu.

### Câu 12 — Signal -1 ở bar cuối có chắc tạo sell order không?

A. Có ở bar kế tiếp.
B. Không có next bar; nếu vị thế mở sẽ force-close cuối.
C. Bán ở close bar cuối như signal bình thường.
D. Bán ngày trước.

**Đáp án: B.**

**Giải thích đúng:** Simulator force close riêng.

**Vì sao lựa chọn khác sai:** A không có bar; C nhầm forced close với signal; D sai.

### Câu 13 — Vì sao log signal_time?

A. Phân biệt lúc quyết định với lúc khớp lệnh.
B. Tính màu chart.
C. Chọn model.
D. Tạo volume.

**Đáp án: A.**

**Giải thích đúng:** Audit timing/look-ahead cần hai mốc.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Next-bar execution loại bỏ mọi look-ahead chưa?

A. Chưa; feature/indicator/data selection vẫn phải audit.
B. Có tuyệt đối.
C. Chỉ cần RSI.
D. Chỉ cần phí.

**Đáp án: A.**

**Giải thích đúng:** Timing chỉ là một boundary.

**Vì sao lựa chọn khác sai:** B/C/D quá mức.

### Câu 15 — Câu trả lời timing đúng nhất?

A. Signal close t, fill open t+1/fallback close t+1, forced close cuối nếu còn vị thế.
B. Signal và fill cùng close t.
C. Signal open t+1, fill close t.
D. Signal không cần timestamp.

**Đáp án: A.**

**Giải thích đúng:** Đây là contract engine/simulator.

**Vì sao lựa chọn khác sai:** B/C look-ahead/sai thứ tự; D không audit được.

## Ghi nhớ trước khi thuyết trình

> “Tín hiệu được tính từ close phiên t. Engine dịch tín hiệu sang phiên t+1; simulator khớp ở open t+1, nếu thiếu open thì dùng close t+1. Vị thế còn mở cuối chuỗi bị force-close tại close cuối, vẫn tính phí và trượt. Đây là câu timing quan trọng nhất của backtest.”
