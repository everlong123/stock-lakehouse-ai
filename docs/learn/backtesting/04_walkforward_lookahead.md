# 04 — Walk-forward và Look-ahead Bias

> **Mục tiêu:** hiểu vì sao backtest toàn lịch sử chưa phải đánh giá ngoài mẫu, walk-forward chia train/test thế nào và những nguồn look-ahead bias còn có thể tồn tại.

## 1. Tóm tắt 30 giây và bài toán thực tế

Walk-forward chia dữ liệu thành các cửa sổ lăn: train/reference ở quá khứ, test ở đoạn sau, rồi trượt về phía trước. Strategy được chạy trên test bằng cùng parameters; buy-and-hold được đo trên đúng test bars, cùng phí/trượt/next-bar execution. Mục tiêu là xem kết quả có ổn định ngoài mẫu không, thay vì chọn một giai đoạn đẹp.

Look-ahead bias xảy ra khi quyết định tại `t` dùng thông tin chỉ biết sau `t`: actual tương lai, close cùng bar để khớp, indicator tính bằng future rows, scaler fit trên test, benchmark receipt sau cutoff hoặc chọn strategy sau khi xem test.

## 2. Mental model và luồng dữ liệu

```mermaid
flowchart LR
    D["Gold chronological bars"] --> W["Generate rolling windows"]
    W --> TR["Train/reference\nindicator warmup"]
    W --> TE["Test/out-of-sample"]
    TE --> ST["Strategy with next-bar execution"]
    TE --> BH["Buy-and-hold same bars/costs"]
    ST --> C["Paired excess return"]
    BH --> C
    C --> A["Aggregate consistency/drawdown/errors"]
```

### 2.1. Window anatomy

Một `WalkForwardWindow` giữ:

- train start/end;
- test start/end;
- train return;
- test return/Sharpe/drawdown/win rate/trades;
- benchmark test return/Sharpe/drawdown;
- excess return;
- passed/error.

Các cửa sổ bị thiếu số phiên tối thiểu được đánh dấu fail, không biến thành return zero hợp lệ.

### 2.2. Calendar days và trading bars

Form có thể nhập train/test/step bằng **ngày lịch**, nhưng frame thực tế chỉ có phiên giao dịch. Engine quy đổi min bars theo khoảng calendar để tránh lỗi “60 ngày nhưng đòi 60 trading bars”, vốn làm chart trống mọi window.

Cần nói rõ:

```text
train_period_days = ngày lịch của cửa sổ
min_train_bars = số phiên thực tế tối thiểu
```

### 2.3. Look-ahead checklist

| Tầng | Câu hỏi |
|---|---|
| Signal | Signal dùng close t, fill t+1 hay dùng same-close? |
| Indicator | MA/RSI chỉ dùng rows đến t chưa? |
| Window | Test nằm sau train/reference chưa? |
| Cost | Phí/trượt áp tại execution time chưa? |
| Benchmark | Buy-and-hold cùng test bars chưa? |
| Data | Gold/provider data có restatement sau cutoff không? |
| Selection | Test có bị dùng để chọn parameters/model không? |
| Calendar | Test/target là phiên thực hay calendar date? |

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Walk-forward engine | [`backend/app/backtesting/walk_forward.py`](../../backend/app/backtesting/walk_forward.py) |
| Window/API service | [`backend/app/services/walk_forward_report_service.py`](../../backend/app/services/walk_forward_report_service.py) |
| Benchmark | [`backend/app/backtesting/benchmark.py`](../../backend/app/backtesting/benchmark.py) |
| Shared simulator | [`backend/app/backtesting/simulator.py`](../../backend/app/backtesting/simulator.py) |
| Strategy catalog | [`backend/app/backtesting/strategy_catalog.py`](../../backend/app/backtesting/strategy_catalog.py) |
| Tests/docs | [`backend/tests/test_backtest_walk_forward.py`](../../backend/tests/test_backtest_walk_forward.py), [`docs/backtest.md`](../backtest.md) |

### Pattern cần hiểu

- `train_data` làm reference/warmup; `test_data` là đoạn chấm sau.
- Test được nối warmup context để SMA50/RSI có giá trị ở đầu test nhưng metric chỉ lấy đúng test execution.
- `windows_compared` chỉ đếm window có benchmark/result đủ.
- `avg_excess_return` là mean strategy−benchmark trên paired windows.
- `return_consistency` là tỷ lệ window test dương, không phải xác suất lợi nhuận tương lai.

## 4. Tư duy thiết kế và trade-off

### Vì sao test window cần warmup context?

Indicator như SMA50 cần history trước test để có giá trị ở phiên đầu. Warmup context chỉ phục vụ tính indicator; không được tính return/trade của warmup vào test metrics.

### Vì sao không tối ưu parameters trong test?

Nếu chọn MA/RSI bằng test rồi báo chính test, kết quả bị selection leakage. Parameters phải cố định trước test hoặc chọn trong train/validation, sau đó test chỉ dùng một lần như out-of-sample.

### Vì sao paired benchmark?

Cùng test bars/costs/execution loại bỏ khác biệt do thị trường ở hai giai đoạn. Excess return trả lời đúng câu hỏi strategy có thêm timing value không.

### Khi nào walk-forward chưa đủ?

Cần thêm unseen final holdout, stress test costs/slippage, delisted/survivorship treatment, multiple-testing correction, source point-in-time và kiểm định theo market/regime. Nhiều windows không tự biến kết quả thành proof.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Test dùng train context | Chỉ warmup indicator; trades/metrics vẫn giới hạn test. |
| Signal same-close | Look-ahead; engine phải shift next bar. |
| Test chọn parameters | Selection leakage, mất out-of-sample. |
| Window thiếu bars | Mark failed/error, không coi zero return. |
| Benchmark khác bars | Excess return không paired công bằng. |
| Return consistency | Tỷ lệ window dương, không phải probability. |
| Walk-forward pass | Đánh giá robustness trong sample windows, không guarantee future. |

**Câu hỏi gài:** “Train data xuất hiện trong test frame để warmup, vậy có leakage không?”

> Không nếu chỉ dùng train tail để tính indicator context và không tính các lệnh/returns của train vào test metrics. Leakage xảy ra nếu actual/test outcome hoặc parameter selection từ test lọt vào quyết định test.

## 6. Quiz tự kiểm tra

### Câu 1 — Walk-forward test là gì?

A. Đo trên các cửa sổ test tương lai liên tiếp.
B. Shuffle toàn bộ data.
C. Chỉ train.
D. Chỉ chạy chart.

**Đáp án: A.**

**Giải thích đúng:** Đây là rolling out-of-sample evaluation.

**Vì sao lựa chọn khác sai:** B gây leakage; C/D thiếu evaluation.

### Câu 2 — Warmup context dùng để gì?

A. Tính indicator ở đầu test.
B. Tính profit của train vào test.
C. Chọn model sau test.
D. Tăng vốn.

**Đáp án: A.**

**Giải thích đúng:** Context không được tính vào test returns.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Window thiếu min bars nên làm gì?

A. Mark failed/error.
B. Fill return zero và pass.
C. Xóa log.
D. Copy window trước.

**Đáp án: A.**

**Giải thích đúng:** Không che coverage.

**Vì sao lựa chọn khác sai:** B/C/D tạo metric giả.

### Câu 4 — Vì sao test không chọn MA parameters?

A. Tránh selection leakage.
B. Vì MA không dùng.
C. Vì Airflow.
D. Vì vốn.

**Đáp án: A.**

**Giải thích đúng:** Test phải unseen.

**Vì sao lựa chọn khác sai:** B/C/D không đúng.

### Câu 5 — Excess return tính gì?

A. Strategy test return − benchmark test return cùng window.
B. Strategy return − fee.
C. Win rate − Sharpe.
D. Train − test rows.

**Đáp án: A.**

**Giải thích đúng:** Paired comparison.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Signal same-close có vấn đề gì?

A. Look-ahead/unrealistic execution.
B. Giảm CPU.
C. Tăng baseline.
D. Không có vấn đề.

**Đáp án: A.**

**Giải thích đúng:** Dùng close ra quyết định rồi khớp cùng close.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Calendar days vs trading bars?

A. 60 calendar days không nhất thiết 60 bars.
B. Luôn bằng nhau.
C. Bars chỉ có cuối tuần.
D. Không cần kiểm.

**Đáp án: A.**

**Giải thích đúng:** Weekend/holiday làm giảm phiên.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Return consistency là gì?

A. Tỷ lệ test windows có return dương.
B. Xác suất tương lai.
C. Win rate trade.
D. Sharpe.

**Đáp án: A.**

**Giải thích đúng:** Window-level stability metric.

**Vì sao lựa chọn khác sai:** B/C/D khác metric.

### Câu 9 — Walk-forward tốt hơn một split ở điểm nào?

A. Xem behavior qua nhiều giai đoạn.
B. Chứng minh provider.
C. Loại mọi leakage.
D. Đảm bảo lãi.

**Đáp án: A.**

**Giải thích đúng:** Nó vẫn có giới hạn.

**Vì sao lựa chọn khác sai:** B/C/D phóng đại.

### Câu 10 — Vì sao benchmark cùng test window?

A. Fair comparison.
B. Để benchmark miễn phí.
C. Để tăng số trade.
D. Để bỏ fees.

**Đáp án: A.**

**Giải thích đúng:** Cùng market path/cost/execution.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Test parameter tuning nhiều lần gây gì?

A. Selection leakage.
B. Better proof.
C. Chỉ đổi CSS.
D. Không gì.

**Đáp án: A.**

**Giải thích đúng:** Test không còn unseen.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Look-ahead có thể đến từ data restatement không?

A. Có, nếu dùng sửa lịch sử chỉ biết sau cutoff.
B. Không.
C. Chỉ từ RSI.
D. Chỉ từ UI.

**Đáp án: A.**

**Giải thích đúng:** Point-in-time data quan trọng.

**Vì sao lựa chọn khác sai:** B/C/D quá hẹp.

### Câu 13 — Nếu test window có 0 trades?

A. Kiểm warmup/threshold/data; không tự coi strategy tốt/xấu.
B. Luôn thắng.
C. Luôn thua.
D. Fill một trade giả.

**Đáp án: A.**

**Giải thích đúng:** 0 trade có nhiều nguyên nhân.

**Vì sao lựa chọn khác sai:** B/C/D suy diễn.

### Câu 14 — `failed_windows` có nên tính vào mean return zero?

A. Không, tách khỏi valid comparison và báo lỗi.
B. Có luôn.
C. Chỉ nếu fee zero.
D. Chỉ nếu RSI.

**Đáp án: A.**

**Giải thích đúng:** Tránh metric giả.

**Vì sao lựa chọn khác sai:** B/C/D không hợp lý.

### Câu 15 — Câu kết luận đúng về walk-forward?

A. Là kiểm tra ngoài mẫu tốt hơn split đơn nhưng vẫn cần baseline/leakage audit/cost.
B. Chứng minh lợi nhuận tương lai.
C. Không cần test actual.
D. Cho phép same-close.

**Đáp án: A.**

**Giải thích đúng:** Đây là scope trung thực.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Walk-forward dùng train/reference ở quá khứ và test ở tương lai, có warmup context cho indicator nhưng chỉ tính metrics trên test. Benchmark nằm trên cùng test bars. Nếu chọn parameters bằng test, khớp same-close hoặc dùng dữ liệu restated sau cutoff, kết quả bị look-ahead/selection leakage.”
