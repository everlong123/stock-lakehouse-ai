# 03 — Walk-forward validation và Data Leakage

> **Mục tiêu:** hiểu vì sao time series không được shuffle, walk-forward mô phỏng triển khai thật ra sao và cách phát hiện dữ liệu tương lai lọt vào train/feature/metric.

## 1. Tóm tắt 30 giây và bài toán thực tế

Một split train/test duy nhất chỉ cho biết model làm gì sau một mốc cắt cụ thể. Walk-forward lặp nhiều cửa sổ: train/reference ở quá khứ → test ở tương lai → trượt cửa sổ về phía trước. Mỗi test window phải chưa được dùng để chọn/fit model theo cách nhìn tương lai, và baseline buy-and-hold phải đo trên cùng test bars.

Data leakage là khi thông tin chỉ biết sau thời điểm dự báo lọt vào feature, scaler, target processing, model state, benchmark hoặc selection. Leakage thường làm metric đẹp hơn nhưng không đại diện triển khai thật.

## 2. Mental model và luồng dữ liệu

### 2.1. Chronological split

```text
thời gian tăng dần →
[ train ] [ validation ] [ test ]
```

`chronological_split()` sắp theo timestamp rồi cắt liên tiếp; không shuffle. Train dùng fit, validation dùng early stopping/tuning, test giữ làm hold-out.

### 2.2. Walk-forward windows

```mermaid
flowchart LR
    D["Gold chronological data"] --> W1["Window 1\ntrain → test"]
    D --> W2["Window 2\ntrain shifted → test shifted"]
    D --> W3["Window 3\n..."]
    W1 --> A["Aggregate test metrics"]
    W2 --> A
    W3 --> A
    B["Buy-and-hold same test bars"] --> A
```

Mỗi window có:

- `train_start/train_end`;
- `test_start/test_end`;
- strategy/model return và metric test;
- benchmark return trên đúng test window;
- excess return = strategy − benchmark;
- trạng thái pass/error.

### 2.3. Các dạng leakage

| Dạng | Ví dụ | Vì sao sai |
|---|---|---|
| Target leakage | `target_close_next` lọt vào X | Input chứa đáp án tương lai. |
| Scaler leakage | Fit scaler trên train+test | Test phân phối ảnh hưởng transform train. |
| Temporal shuffle | Random split rows | Tương lai lọt train. |
| Benchmark leakage | Dùng index close nhận sau cutoff | Feature không tồn tại tại thời điểm dự báo. |
| Restatement leakage | Dùng dữ liệu đã sửa sau này để đánh giá forecast cũ | Không tái tạo thông tin lúc forecast. |
| State leakage | ARIMA update bằng actual test trước khi dự báo row đó | Model biết giá cần dự báo. |
| Selection leakage | Chọn model/hyperparameter bằng test nhiều lần | Test không còn unseen. |
| Calendar leakage | Tạo target cho ngày không phải session | Ledger không thể score đúng. |
| Universe/survivorship leakage | Chỉ giữ mã còn tồn tại/đạt dữ liệu | Kết quả lạc quan vì loại failures/delisted. |

### 2.4. Leakage audit theo thời gian

Với một forecast tại cutoff `T`:

```text
được phép:
  Gold/Silver đã available_at <= T
  feature nhìn rows <= T
  model/scaler fit trên quá khứ
  calendar/session biết hợp lệ tại T

không được phép:
  actual của target session
  provider restatement chỉ xuất hiện sau T
  benchmark receipt sau T
  normalization fit trên test/future
  chọn model dựa trên kết quả test đang báo
```

`shift(-1)` chỉ tạo nhãn. Leakage audit phải xét toàn bộ pipeline từ ingest đến scoring.

### 2.5. Walk-forward không phải backtest hoàn hảo

Walk-forward là phương pháp đánh giá tốt hơn split đơn, nhưng vẫn có giới hạn:

- dữ liệu lịch sử có thể đã được điều chỉnh;
- provider/source timing quá khứ không tái dựng đầy đủ;
- corporate actions/calendar có thể thiếu;
- nhiều windows/mã có phụ thuộc, không phải mọi quan sát độc lập;
- nếu chọn chiến lược sau khi xem nhiều window, vẫn có selection bias.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Chronological split | [`backend/app/forecasting/preprocessing.py`](../../backend/app/forecasting/preprocessing.py) |
| Training/evaluation | [`backend/app/forecasting/trainer.py`](../../backend/app/forecasting/trainer.py) |
| Walk-forward engine | [`backend/app/backtesting/walk_forward.py`](../../backend/app/backtesting/walk_forward.py) |
| Buy-and-hold benchmark | [`backend/app/backtesting/benchmark.py`](../../backend/app/backtesting/benchmark.py) |
| Backtest report | [`backend/app/services/walk_forward_report_service.py`](../../backend/app/services/walk_forward_report_service.py) |
| Target/contract audit | [`backend/app/lakehouse/contracts.py`](../../backend/app/lakehouse/contracts.py) |
| Forecast audit report | [`docs/audits/forecast_upgrade_2026-12-17/README.md`](../audits/forecast_upgrade_2026-12-17/README.md) |

### Pattern cần hiểu

- `TimeSeriesSplit` giữ thứ tự, không shuffle.
- `WalkForwardWindow` lưu mốc train/test và metric riêng.
- `windows_compared` khác `total_windows`: window lỗi/thiếu không được giả thành zero.
- Paired benchmark dùng cùng test bars.
- `end_date` trong trainer truncate Gold trước khi tạo target để rolling refit không nhìn qua boundary.

## 4. Tư duy thiết kế và trade-off

### Vì sao cần walk-forward?

Thị trường đổi regime; một split duy nhất có thể vô tình rơi vào giai đoạn thuận lợi. Walk-forward cho nhiều đoạn ngoài mẫu, đo consistency/overfitting và mô phỏng retrain theo thời gian.

**Đánh đổi:** tốn CPU, nhiều kết quả cần tổng hợp và các windows có thể tương quan. Không biến nhiều windows thành “n mẫu độc lập” một cách máy móc.

### Vì sao paired baseline?

Strategy/model và buy-and-hold cần chịu cùng phiên, cùng cost và cùng input để excess return có ý nghĩa. So hai giai đoạn khác nhau rồi trừ nhau là so sánh không công bằng.

### Leakage và dữ liệu điều chỉnh

Giá lịch sử có thể được provider restate/split-adjust sau ngày forecast. Nếu không giữ snapshot point-in-time, đánh giá có thể dùng dữ liệu tương lai lịch sử. Phải nói rõ giới hạn này khi trình bày.

### Khi nào walk-forward chưa đủ?

Cần thêm evaluation theo market/symbol, unseen holdout mới, sensitivity, statistical uncertainty, transaction cost, delisted/survivorship treatment và audit data cutoff. Walk-forward không tự chữa dữ liệu sai.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Shuffle rows | Làm tương lai lọt train, metric lạc quan. |
| Fit scaler toàn dataset | Test distribution ảnh hưởng train, leakage. |
| `shift(-1)` | Chỉ tạo target, chưa đủ chứng minh no leakage. |
| ARIMA update order | Phải predict trước rồi feed actual sau. |
| Window lỗi | Ghi failed/error, không biến thành return zero. |
| Baseline khác test bars | Excess return không còn paired công bằng. |
| Chọn model sau nhiều test | Test bị dùng như validation, mất unbiased estimate. |
| Restated history | Có thể không tái dựng dữ liệu biết tại cutoff. |

**Câu hỏi gài:** “Em dùng chronological split rồi, có thể kết luận không leakage chưa?”

> Chưa. Split theo thời gian giảm một nguồn leakage, nhưng vẫn phải kiểm target, scaler, benchmark availability, restatement, model state, calendar và selection process.

## 6. Quiz tự kiểm tra

### Câu 1 — Vì sao time series không shuffle?

A. Tránh tương lai lọt vào train.
B. Để chart đẹp.
C. Để giảm số feature.
D. Vì Pandas cấm.

**Đáp án: A.**

**Giải thích đúng:** Thứ tự thời gian là information boundary.

**Vì sao lựa chọn khác sai:** B/C/D không phải lý do.

### Câu 2 — Walk-forward gồm gì?

A. Nhiều cửa sổ train quá khứ → test tương lai, trượt dần.
B. Một random split.
C. Chỉ train.
D. Chỉ validation.

**Đáp án: A.**

**Giải thích đúng:** Mô phỏng evaluation/retrain theo thời gian.

**Vì sao lựa chọn khác sai:** B/C/D thiếu cấu trúc.

### Câu 3 — Fit scaler trên toàn bộ data là gì?

A. Leakage.
B. Baseline.
C. Walk-forward.
D. Forecast horizon.

**Đáp án: A.**

**Giải thích đúng:** Test statistics lọt vào preprocessing.

**Vì sao lựa chọn khác sai:** B/C/D sai khái niệm.

### Câu 4 — ARIMA walk-forward phải làm gì trước?

A. Dự báo rồi feed actual.
B. Feed actual rồi dự báo cùng row.
C. Shuffle.
D. Xóa state.

**Đáp án: A.**

**Giải thích đúng:** Mô phỏng thông tin có trước phiên.

**Vì sao lựa chọn khác sai:** B là leakage; C/D sai.

### Câu 5 — `shift(-1)` chứng minh gì?

A. Tạo target next-session.
B. Hết leakage.
C. Model tốt.
D. Snapshot pass.

**Đáp án: A.**

**Giải thích đúng:** Cần audit các bước khác.

**Vì sao lựa chọn khác sai:** B/C/D vượt bằng chứng.

### Câu 6 — Vì sao benchmark cùng test bars?

A. Paired comparison công bằng.
B. Để benchmark luôn thắng.
C. Để bỏ phí.
D. Để giảm data.

**Đáp án: A.**

**Giải thích đúng:** Cùng market window mới tính excess return đúng.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Window failed nên aggregate thế nào?

A. Return zero và coi success.
B. Ghi failed window, tách khỏi windows_compared.
C. Xóa log.
D. Copy window trước.

**Đáp án: B.**

**Giải thích đúng:** Không tạo kết quả giả.

**Vì sao lựa chọn khác sai:** A/C/D che failure.

### Câu 8 — Benchmark available sau cutoff là gì?

A. Leakage nếu dùng.
B. Luôn hợp lệ.
C. Baseline.
D. Metric.

**Đáp án: A.**

**Giải thích đúng:** Model không thể biết nó tại forecast time.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Restatement lịch sử gây rủi ro gì?

A. Đánh giá dùng data chưa biết tại thời điểm cũ.
B. Tăng CSS.
C. Giảm số horizon.
D. Không ảnh hưởng.

**Đáp án: A.**

**Giải thích đúng:** Point-in-time reproducibility bị ảnh hưởng.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 10 — Selection leakage là gì?

A. Dùng test nhiều lần để chọn model/parameter rồi báo cùng test.
B. Dùng train split.
C. Dùng baseline.
D. Dùng window.

**Đáp án: A.**

**Giải thích đúng:** Test không còn unseen.

**Vì sao lựa chọn khác sai:** B/C/D có thể hợp lệ.

### Câu 11 — `end_date` truncate trước target builder để làm gì?

A. Tránh target lấy qua boundary tương lai.
B. Tăng số rows.
C. Chọn CSS.
D. Tạo baseline.

**Đáp án: A.**

**Giải thích đúng:** Rolling refit phải point-in-time.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Walk-forward chứng minh điều gì tốt hơn split đơn?

A. Stability qua nhiều cửa sổ thời gian.
B. Provider luôn đúng.
C. Lợi nhuận chắc chắn.
D. Không cần baseline.

**Đáp án: A.**

**Giải thích đúng:** Nó vẫn có giới hạn.

**Vì sao lựa chọn khác sai:** B/C/D vượt quá.

### Câu 13 — Nhiều windows có phải nhiều mẫu độc lập không?

A. Không nhất thiết; windows/mã có thể tương quan.
B. Có luôn.
C. Chỉ cần seed.
D. Vì Airflow.

**Đáp án: A.**

**Giải thích đúng:** Statistical inference cần xét dependence.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Leakage có thể đến từ calendar không?

A. Có, nếu target/session sai hoặc dự báo ngày thị trường đóng.
B. Không.
C. Chỉ từ LSTM.
D. Chỉ từ MySQL.

**Đáp án: A.**

**Giải thích đúng:** Temporal target validity là một phần methodology.

**Vì sao lựa chọn khác sai:** B/C/D quá hẹp.

### Câu 15 — Câu kết luận đúng về walk-forward?

A. Tốt hơn split đơn nhưng không tự chứng minh không leakage/model sinh lời.
B. Luôn đủ để công bố model tốt.
C. Không cần actual.
D. Có thể shuffle trong mỗi window.

**Đáp án: A.**

**Giải thích đúng:** Phải kết hợp cutoff/audit/baseline/cost.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Walk-forward train ở quá khứ, test ở tương lai và trượt cửa sổ; benchmark phải nằm trên cùng test bars. Chronological split chỉ giải quyết một phần leakage. Em còn phải kiểm scaler, target, available_at, ARIMA state, restatement, calendar và selection bias.”
