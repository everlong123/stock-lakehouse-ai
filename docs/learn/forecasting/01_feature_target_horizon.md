# 01 — Feature engineering, lookback và horizon

> **Mục tiêu:** hiểu một sample dự báo được tạo ra thế nào từ Gold, phân biệt feature với target, và giải thích T+1/T+5/T+10/T+20 theo phiên giao dịch.

## 1. Tóm tắt 30 giây và bài toán thực tế

Feature engineering biến Silver thành Gold columns mà model có thể dùng: return, lag, rolling indicator, RSI/MACD, volume, macro/regime. Một sample tại phiên `t` dùng thông tin có thể biết ở `t` để dự báo target của phiên tương lai. `lookback window` là số phiên model nhìn lại; `horizon` là số phiên phía trước cần dự báo.

```text
Silver history
   ↓
feature engineering
   ├─ close_lag, return_lag
   ├─ SMA/EMA/RSI/MACD/volatility
   ├─ volume/macro/regime
   └─ target_*_next
   ↓
row t + lookback context
   ↓
forecast horizon h:
T+1 / T+5 / T+10 / T+20 sessions
```

Horizon không phải ngày lịch. T+5 nghĩa phiên giao dịch thứ năm sau phiên gốc của chính symbol/market calendar.

## 2. Mental model và luồng dữ liệu

### 2.1. Feature/target tách nhau

```mermaid
flowchart LR
    H["Gold rows t-k ... t"] --> X["Inference features X_t"]
    H --> Y["Target builder"]
    Y --> Y1["target_close_next"]
    Y --> Y2["target_return_next"]
    Y --> Y3["target_direction_next"]
    X --> M["Model"]
    Y1 --> E["Evaluation only"]
```

Target dùng để train/evaluate, không được đưa vào inference input. `inference_features()` loại các label columns.

### 2.2. Lookback window

Có hai cách dùng lookback:

- **Tabular feature lookback:** rolling/lag columns đã tóm tắt quá khứ, ví dụ `close_lag_1`, `sma_20`, `ema_26`.
- **Sequence lookback:** LSTM nhận một chuỗi liên tiếp `sequence_length` rows; mỗi cửa sổ chứa nhiều phiên.

Nếu lookback quá ngắn, indicator chưa warm-up hoặc không đủ context. Nếu quá dài, sample ít hơn, chi phí tăng và model có thể học regime cũ không còn phù hợp.

### 2.3. Horizon

| Horizon | Câu hỏi | Rủi ro chính |
|---|---|---|
| T+1 | Phiên kế tiếp sẽ thế nào? | Nhạy với noise/settlement timing. |
| T+5 | Khoảng một tuần giao dịch? | Sai số tích lũy hoặc target thưa hơn. |
| T+10 | Khoảng hai tuần giao dịch? | Regime/market events thay đổi. |
| T+20 | Khoảng một tháng giao dịch? | Uncertainty rộng, coverage/label thiếu hơn. |

Khi horizon tăng, không được so MAE giữa horizon như cùng một bài toán mà không nêu đơn vị/target. Audit hiện tại dùng MAE lợi suất đơn theo horizon để so scale dễ hơn.

### 2.4. Feature nhìn về quá khứ

Một feature causal tại phiên `t` chỉ được dùng rows ≤ `t` và các dữ liệu benchmark có `available_at ≤ cutoff`. Các rolling/EMA cần được tính theo thứ tự thời gian. Nếu feature được tính trên toàn frame sau khi biết tương lai, có thể leakage dù tên feature nghe hợp lệ.

### 2.5. Multi-step recursive forecast

Linear Regression/LSTM hiện là model one-step; `multistep.forecast_ahead()` lặp:

```text
features at t → predict t+1
predicted close t+1 → recompute derived features
features at t+1 → predict t+2
...
```

Sai số có thể compound. ARIMA có đường dự báo multi-step riêng, nhưng hold-out evaluation vẫn cần one-step walk-forward để so đúng quantity model nói trước từng phiên.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Gold feature orchestration | [`backend/app/features/feature_engineering.py`](../../backend/app/features/feature_engineering.py) |
| Price features | [`backend/app/features/price_features.py`](../../backend/app/features/price_features.py) |
| Technical features | [`backend/app/features/technical_features.py`](../../backend/app/features/technical_features.py) |
| Target builder | [`backend/app/features/target_features.py`](../../backend/app/features/target_features.py) |
| Advanced/macro features | [`advanced_features.py`](../../backend/app/features/advanced_features.py), [`macro_features.py`](../../backend/app/features/macro_features.py) |
| LSTM dataset/window | [`backend/app/forecasting/dataset.py`](../../backend/app/forecasting/dataset.py) |
| Multi-step | [`backend/app/forecasting/multistep.py`](../../backend/app/forecasting/multistep.py) |
| Sessions/calendar | [`backend/app/forecasting/sessions.py`](../../backend/app/forecasting/sessions.py) |
| Contract/label validation | [`backend/app/lakehouse/contracts.py`](../../backend/app/lakehouse/contracts.py) |

### Pattern cần hiểu

- `shift(-1)` tạo target kế tiếp; không phải một leakage firewall.
- `rolling()`/`ewm()` cần warm-up rows và thứ tự thời gian.
- LSTM `SequenceDataset` giảm số output vì cần đủ `sequence_length` rows.
- `target_*` phải bị loại khỏi inference features.
- Session calendar của symbol quyết định timestamp tương lai.

## 4. Tư duy thiết kế và trade-off

### Vì sao dùng nhiều feature?

Feature bổ sung các góc nhìn trend, momentum, volatility, volume và market regime thay vì chỉ dùng close. Nhưng nhiều feature tăng risk overfitting, collinearity và dependency lên dữ liệu benchmark.

### Vì sao dùng target return/relative mode?

Price level không stationary và khác scale giữa mã. LSTM hiện dùng relative target mặc định khi có close: dự báo ratio `next_close / close`, sau đó khôi phục price level. Điều này giảm vấn đề scale nhưng không bảo đảm model có skill.

### Vì sao horizon dài cần uncertainty lớn hơn?

Nhiều phiên tương lai có nhiều nguồn bất định hơn; recursive forecast compound error. Không nên vẽ T+20 với độ chắc chắn như T+1.

### Khi nào feature pipeline sai?

- feature dùng target/future actual;
- rolling window được tính sau khi concat tương lai;
- benchmark nhận sau cutoff vẫn được ghép;
- horizon dùng calendar days thay session calendar;
- missing rows được fill thành price thật.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Lookback | Số phiên nhìn lại, không phải horizon. |
| T+5 | Phiên giao dịch thứ 5, không phải 5 ngày lịch. |
| Target trong Gold | Có thể lưu để train/evaluate, nhưng loại khỏi inference. |
| Feature warm-up NaN | Bình thường ở đầu rolling window; không được coi là zero. |
| Recursive forecast | Đưa output bước trước vào bước sau; sai số có thể tích lũy. |
| Relative target | Giảm non-stationarity/scale, không chứng minh accuracy. |

**Câu hỏi gài:** “Có `target_close_next` trong Gold thì model đã nhìn thấy tương lai chưa?”

> Không nếu target chỉ dùng cho train/evaluation và bị loại khỏi inference. Nhưng cần audit toàn pipeline: feature, scaler, cutoff và split; chỉ nhìn tên column hoặc `shift(-1)` chưa đủ.

## 6. Quiz tự kiểm tra

### Câu 1 — Feature là gì?

A. Số liệu đầu vào model.
B. Actual tương lai.
C. Snapshot head.
D. Airflow retry.

**Đáp án: A.**

**Giải thích đúng:** Feature mô tả thông tin model được phép dùng.

**Vì sao lựa chọn khác sai:** B là target/outcome; C/D thuộc hệ thống.

### Câu 2 — Target là gì?

A. Nhãn model cần dự báo.
B. CSS.
C. Provider name.
D. Cache key.

**Đáp án: A.**

**Giải thích đúng:** `target_close_next`/return/direction là labels.

**Vì sao lựa chọn khác sai:** B/C/D không phải supervised label.

### Câu 3 — T+5 nghĩa gì?

A. 5 ngày lịch.
B. Phiên giao dịch thứ năm sau phiên gốc.
C. 5 rows bất kỳ.
D. 5 epoch.

**Đáp án: B.**

**Giải thích đúng:** Forecast dùng session calendar.

**Vì sao lựa chọn khác sai:** A bỏ qua weekend/holiday; C/D nhầm khái niệm.

### Câu 4 — Lookback khác horizon thế nào?

A. Lookback nhìn quá khứ; horizon nhìn tương lai cần dự báo.
B. Hai từ giống nhau.
C. Lookback là số model.
D. Horizon là số feature.

**Đáp án: A.**

**Giải thích đúng:** Đây là hai trục thời gian khác nhau.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Vì sao loại target khỏi inference?

A. Tránh đưa đáp án tương lai vào input.
B. Để tăng màu chart.
C. Để giảm MySQL.
D. Vì Airflow yêu cầu.

**Đáp án: A.**

**Giải thích đúng:** Target leakage làm metric giả.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 6 — LSTM sequence length 60 nghĩa gì?

A. Nhìn một cửa sổ 60 rows/phiên cho mỗi sample.
B. Dự báo 60 phiên bắt buộc.
C. 60 epoch.
D. 60 mã.

**Đáp án: A.**

**Giải thích đúng:** Sequence length là input lookback.

**Vì sao lựa chọn khác sai:** B là horizon; C/D khác config.

### Câu 7 — Tại sao rolling đầu history có NaN?

A. Chưa đủ rows warm-up.
B. Provider luôn sai.
C. Model đã fail.
D. Giá bằng zero.

**Đáp án: A.**

**Giải thích đúng:** SMA/RSI/rolling cần đủ cửa sổ.

**Vì sao lựa chọn khác sai:** B/C/D suy diễn.

### Câu 8 — Recursive forecast làm gì?

A. Dùng predicted close bước trước để tạo input bước sau.
B. Dùng actual tương lai trước khi dự báo.
C. Shuffle rows.
D. Xóa target.

**Đáp án: A.**

**Giải thích đúng:** Đây là cách mở rộng one-step model.

**Vì sao lựa chọn khác sai:** B là leakage; C/D sai.

### Câu 9 — Relative target của LSTM là gì?

A. Dự báo ratio next_close/current close rồi khôi phục price.
B. Dự báo currency.
C. Dự báo volume.
D. Dự báo session count.

**Đáp án: A.**

**Giải thích đúng:** Relative mode giảm scale/non-stationarity.

**Vì sao lựa chọn khác sai:** B/C/D không đúng code.

### Câu 10 — Feature benchmark cần cutoff vì sao?

A. Tránh dùng market data chỉ xuất hiện sau thời điểm dự báo.
B. Để đổi horizon.
C. Để giảm số mã.
D. Để render chart.

**Đáp án: A.**

**Giải thích đúng:** Đây là point-in-time leakage control.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 11 — T+20 thường có gì khác T+1?

A. Uncertainty/error thường rộng hơn và cần đủ actual để đánh giá.
B. Luôn chính xác hơn.
C. Không cần target.
D. Là 20 ngày lịch bắt buộc.

**Đáp án: A.**

**Giải thích đúng:** Horizon dài tăng uncertainty.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Có thể fill missing session trước khi feature engineering không?

A. Không tự động; phải có policy/source evidence.
B. Có bằng close trước.
C. Có bằng zero.
D. Có bằng mean.

**Đáp án: A.**

**Giải thích đúng:** Fill giả làm sai rolling/target.

**Vì sao lựa chọn khác sai:** B/C/D không có provenance.

### Câu 13 — `shift(-1)` giải quyết gì?

A. Tạo label next-session.
B. Chặn mọi leakage.
C. Chọn snapshot.
D. Tính MAE.

**Đáp án: A.**

**Giải thích đúng:** Nó chỉ xây target.

**Vì sao lựa chọn khác sai:** B/C/D là việc khác.

### Câu 14 — Vì sao feature nhiều có thể nguy hiểm?

A. Overfitting/collinearity/dependency tăng.
B. Luôn tốt hơn.
C. Không cần test.
D. Giảm uncertainty chắc chắn.

**Đáp án: A.**

**Giải thích đúng:** Complexity cần evidence ngoài mẫu.

**Vì sao lựa chọn khác sai:** B/C/D quá mức.

### Câu 15 — Cách mô tả đúng feature pipeline?

A. Feature dùng dữ liệu quá khứ/as-of; target là outcome tương lai; horizon theo trading sessions.
B. Mọi cột Gold đều được đưa vào model.
C. T+20 là 20 rows gần nhất.
D. Missing luôn fill.

**Đáp án: A.**

**Giải thích đúng:** Đây là nguyên tắc temporal correctness.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Feature là thông tin đã biết tại phiên t, target là kết quả tương lai; lookback là số phiên nhìn lại, horizon là số phiên dự báo. T+1/T+5/T+10/T+20 tính theo session calendar. One-step model có thể mở rộng recursive nhưng sai số compound. `shift(-1)` chỉ tạo nhãn, không tự loại leakage.”
