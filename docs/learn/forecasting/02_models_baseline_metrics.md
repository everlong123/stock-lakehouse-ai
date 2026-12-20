# 02 — Model, baseline và metric

> **Mục tiêu:** hiểu bản chất của baseline giữ nguyên giá, Linear Regression, ARIMA, LSTM và cách đọc MAE/directional accuracy; trình bày đúng rằng LSTM chưa vượt baseline hiện tại.

## 1. Tóm tắt 30 giây và bài toán thực tế

Hệ thống có nhiều model vì mỗi model giả định dữ liệu khác nhau:

- **Naive/persistence baseline:** giá tương lai bằng close gần nhất.
- **Linear Regression/Ridge:** kết hợp tuyến tính các feature Gold.
- **ARIMA:** mô hình chuỗi đơn biến trên close, cập nhật state tuần tự.
- **LSTM:** mạng sequence học mẫu trong cửa sổ lookback.

Model phức tạp chỉ có ý nghĩa nếu đánh giá trên cùng sample/horizon/time split và tốt hơn baseline. Audit ngày 17/12/2026 cho thấy MAE baseline thấp hơn LSTM ở cả bốn horizon lịch sử.

## 2. Mental model và luồng dữ liệu

### 2.1. Baseline là câu hỏi bắt buộc

```mermaid
flowchart LR
    G["Gold at t"] --> N["Naive: y_hat(t+h)=close_t"]
    G --> LR["Linear Regression/Ridge"]
    G --> AR["ARIMA close history"]
    G --> LS["LSTM sequence"]
    N --> E["Same actuals + same horizons"]
    LR --> E
    AR --> E
    LS --> E
    E --> C["Compare metric + uncertainty + coverage"]
```

Baseline trả lời: “Nếu không học pattern phức tạp và chỉ giữ nguyên giá, kết quả thế nào?”. Nếu model không vượt baseline, model chưa chứng minh thêm thông tin.

### 2.2. Linear Regression

Mô hình có dạng:

\[
\hat{y}_{t+1} = b + w_1 x_{1,t} + w_2 x_{2,t} + \dots + w_p x_{p,t}
\]

Code chuẩn hóa feature bằng `StandardScaler` fit trên train rồi fit ordinary least squares trên scaled features. Khi predict, dùng lại scaler, không fit lại trên test.

**Giả định/thực tế:** quan hệ tuyến tính và feature đủ biểu diễn tín hiệu; dễ giải thích, nhanh, làm baseline mạnh nhưng không mô hình hóa sequence state sâu.

### 2.3. ARIMA

ARIMA mô hình hóa chuỗi close đơn biến với order `(p,d,q)`:

- `p`: số lag autoregressive;
- `d`: differencing để xử lý non-stationarity;
- `q`: moving-average error terms.

Code dùng `statsmodels`, fit trên train. Khi đánh giá hold-out, `walk_forward()` dự báo một bước rồi feed actual của phiên vừa chấm vào state cho bước kế tiếp. Không được gọi một forecast dài từ cuối train rồi so với từng test row như thể đó là one-step.

### 2.4. LSTM

LSTM nhận sequence features dài `sequence_length`, qua mạng recurrent nhiều layer, dùng MSE loss và early stopping trên validation. Code hiện dùng relative target khi có close:

\[
r_{t+1} = \frac{close_{t+1}}{close_t}
\]

Sau đó inverse scaler và nhân ratio với base close để trở về price level.

**Ưu điểm:** học nonlinear sequence dependencies, có thể dùng nhiều feature. **Rủi ro:** nhiều hyperparameter, tốn CPU, dễ overfit, sensitivity seed/window/scale và không tự thắng random-walk-like baseline.

### 2.5. Metric

#### MAE

\[
MAE = \frac{1}{n}\sum_{i=1}^{n}|y_i-\hat{y}_i|
\]

Dễ diễn giải, ít phạt outlier hơn RMSE. Audit dùng MAE trên điểm phần trăm lợi suất đơn trong bảng so sánh toàn panel.

#### RMSE

\[
RMSE = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat{y}_i)^2}
\]

Phạt lỗi lớn mạnh hơn MAE.

#### MAPE

\[
MAPE = \frac{100}{n}\sum_i \left|\frac{y_i-\hat{y}_i}{y_i}\right|
\]

Dễ so theo %, nhưng không ổn khi actual gần zero; code đặt denominator floor.

#### Directional accuracy

Với `previous_close`:

\[
actual\_dir = sign(y_i-previous_i),\quad
pred\_dir = sign(\hat{y}_i-previous_i)
\]

Chỉ tính rows actual thay đổi. Direction đúng không nói model dự báo đúng biên độ hay có lợi nhuận sau phí.

### 2.6. Số liệu audit phải thuộc lòng

Kiểm định lịch sử ngày 17/12/2026:

| Horizon | Giữ nguyên giá | LSTM cũ | LSTM thử nghiệm | Ridge |
|---|---:|---:|---:|---:|
| T+1 | **1,7521** | 1,7558 | 1,7579 | 1,7639 |
| T+5 | **3,9651** | 3,9971 | 3,9956 | 3,9962 |
| T+10 | **5,5183** | 5,5872 | 5,5947 | 5,5903 |
| T+20 | **8,0193** | 8,1009 | 8,1310 | 8,1955 |

Đơn vị là điểm phần trăm MAE của lợi suất đơn trong kiểm định lịch sử, không phải % accuracy. Kết luận đúng: **chưa có bằng chứng LSTM tốt hơn baseline**.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Model contract | [`backend/app/forecasting/base.py`](../../backend/app/forecasting/base.py) |
| Linear Regression | [`linear_regression.py`](../../backend/app/forecasting/linear_regression.py) |
| ARIMA | [`arima.py`](../../backend/app/forecasting/arima.py) |
| LSTM | [`lstm.py`](../../backend/app/forecasting/lstm.py), [`lstm_network.py`](../../backend/app/forecasting/lstm_network.py) |
| Training | [`trainer.py`](../../backend/app/forecasting/trainer.py) |
| Metrics | [`evaluator.py`](../../backend/app/forecasting/evaluator.py) |
| Baseline/backtest | [`backend/app/backtesting/benchmark.py`](../../backend/app/backtesting/benchmark.py) |
| Audit report | [`docs/audits/forecast_upgrade_2026-12-17/README.md`](../audits/forecast_upgrade_2026-12-17/README.md) |

### Pattern cần hiểu

- Mọi model tuân `fit/predict/evaluate/save/load`.
- Scaler fit train-only và reuse inference.
- ARIMA hold-out phải walk-forward state update.
- LSTM sequence output có offset `sequence_length - 1`.
- Metric phải dùng cùng rows/actuals/horizon khi so model.

## 4. Tư duy thiết kế và trade-off

### Vì sao baseline bắt buộc?

Giá tài sản có tính random-walk-like; giữ close gần nhất có thể rất mạnh. Baseline là falsification test: nếu model không thắng, không có lý do tuyên bố feature/model phức tạp hữu ích.

### Vì sao giữ nhiều model?

Linear Regression dễ giải thích/nhanh; ARIMA chuyên chuỗi close; LSTM nonlinear sequence. So sánh nhiều model cho biết complexity có tạo giá trị không.

### Vì sao LSTM chưa được tuyên bố tốt hơn?

Audit gộp nhiều mã/horizon cho thấy MAE baseline thấp hơn. Còn cần đánh giá theo market/symbol, nhiều rolling periods, uncertainty/coverage, statistical confidence và transaction outcome. Không chọn model chỉ vì tên “deep learning”.

### Khi nào model hiện tại không đủ?

- corporate actions chưa point-in-time adjusted;
- cross-market calendar/available_at không đầy đủ;
- training data thay đổi sau cutoff;
- model registry/data_version không khớp;
- metric gộp che failure theo market/symbol;
- chưa đo lợi nhuận sau cost.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| LSTM phức tạp hơn có chắc tốt hơn? | Không; audit hiện tại LSTM thua baseline MAE ở bốn horizon. |
| MAE thấp nghĩa có lãi? | Không; cần backtest/execution/cost/drawdown. |
| Direction accuracy cao | Chỉ đúng hướng, không nói biên độ/cost. |
| ARIMA evaluate | One-step walk-forward, feed actual sau mỗi dự báo. |
| LSTM target relative | Ratio next/current, khôi phục price; giảm scale không đảm bảo skill. |
| Baseline giữ nguyên giá | `y_hat` bằng close gần nhất, mốc bắt buộc so sánh. |
| MAPE với penny stock | Có thể méo khi denominator nhỏ; đọc cùng MAE/coverage. |
| Audit gộp | Nêu rõ mẫu/horizon/market; không ngoại suy mọi mã. |

**Câu hỏi gài:** “Em chọn LSTM vì nó hiện đại hơn đúng không?”

> Không. Model được giữ như một phương án thực nghiệm; số liệu hiện tại chưa chứng minh nó vượt baseline. Quyết định model phải dựa trên cùng tập ngoài mẫu, theo horizon/thị trường, có bất định và cost-aware evaluation.

## 6. Quiz tự kiểm tra

### Câu 1 — Baseline giữ nguyên giá là gì?

A. `y_hat` bằng close gần nhất.
B. LSTM không train.
C. ARIMA order.
D. Mean volume.

**Đáp án: A.**

**Giải thích đúng:** Đây là naive persistence benchmark.

**Vì sao lựa chọn khác sai:** B/C/D không phải baseline definition.

### Câu 2 — MAE đo gì?

A. Trung bình sai số tuyệt đối.
B. Tỷ lệ đúng hướng.
C. Số epoch.
D. Độ rộng chart.

**Đáp án: A.**

**Giải thích đúng:** Công thức là mean absolute error.

**Vì sao lựa chọn khác sai:** B là directional accuracy; C/D không liên quan.

### Câu 3 — Direction accuracy cần previous close để làm gì?

A. Xác định dấu tăng/giảm của actual và prediction.
B. Fit scaler.
C. Chọn horizon.
D. Tính volume.

**Đáp án: A.**

**Giải thích đúng:** So sánh sign với mốc trước.

**Vì sao lựa chọn khác sai:** B/C/D khác chức năng.

### Câu 4 — Linear Regression scaler fit ở đâu?

A. Toàn bộ dataset.
B. Train only.
C. Test only.
D. Frontend.

**Đáp án: B.**

**Giải thích đúng:** Tránh leakage từ test statistics.

**Vì sao lựa chọn khác sai:** A leakage; C sai; D không phải ML.

### Câu 5 — ARIMA walk-forward làm gì?

A. Dự báo một bước rồi feed actual vào state.
B. Shuffle test.
C. Dự báo mọi bước từ cuối train một lần để score từng row.
D. Bỏ test.

**Đáp án: A.**

**Giải thích đúng:** Metric phải phản ánh model nói trước từng phiên.

**Vì sao lựa chọn khác sai:** C là lỗi methodology; B/D sai.

### Câu 6 — LSTM relative target là gì?

A. `next_close / current_close`.
B. `volume / close`.
C. `MAE / price`.
D. `horizon / 100`.

**Đáp án: A.**

**Giải thích đúng:** Ratio được scale và khôi phục price level.

**Vì sao lựa chọn khác sai:** B/C/D không phải target mode.

### Câu 7 — Audit hiện tại kết luận gì về LSTM?

A. LSTM chắc chắn tốt nhất.
B. Chưa chứng minh LSTM vượt baseline; baseline có MAE thấp hơn ở T+1/T+5/T+10/T+20.
C. LSTM bị xóa.
D. Không có số liệu.

**Đáp án: B.**

**Giải thích đúng:** Đây là kết luận phải trình bày.

**Vì sao lựa chọn khác sai:** A/C/D trái audit.

### Câu 8 — T+20 MAE không nên so trực tiếp với T+1 vì sao?

A. Target/horizon và error scale khác.
B. Vì model khác tên.
C. Vì Airflow.
D. Vì UI.

**Đáp án: A.**

**Giải thích đúng:** Horizon dài có uncertainty/error khác.

**Vì sao lựa chọn khác sai:** B/C/D không phải nguyên nhân.

### Câu 9 — MAPE có rủi ro gì?

A. Méo khi actual gần zero.
B. Không dùng số.
C. Luôn bằng MAE.
D. Chỉ dùng cho Airflow.

**Đáp án: A.**

**Giải thích đúng:** Denominator nhỏ làm tỷ lệ phóng đại.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Vì sao model phải so cùng actual rows?

A. Đảm bảo comparison công bằng.
B. Để chọn chart.
C. Để giảm code.
D. Để đổi provider.

**Đáp án: A.**

**Giải thích đúng:** Sample khác làm MAE không comparable.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 11 — Direction accuracy 50% nghĩa gì?

A. Model có thể gần random về hướng trong sample.
B. MAE bằng zero.
C. Lợi nhuận 50%.
D. Coverage 50%.

**Đáp án: A.**

**Giải thích đúng:** Direction metric không phải return/MAE.

**Vì sao lựa chọn khác sai:** B/C/D nhầm metric.

### Câu 12 — LSTM có thể fail vì gì ngoài architecture?

A. Scale/nonstationary, leakage, window, target, data regime.
B. Chỉ vì CPU.
C. Chỉ vì React.
D. Không thể fail.

**Đáp án: A.**

**Giải thích đúng:** Model outcome phụ thuộc toàn pipeline.

**Vì sao lựa chọn khác sai:** B/C/D quá hẹp/sai.

### Câu 13 — Baseline thắng model nghĩa gì?

A. Model chưa chứng minh thêm information trong sample.
B. Code model chắc chắn bug.
C. Baseline luôn đúng.
D. Không cần đánh giá nữa.

**Đáp án: A.**

**Giải thích đúng:** Thắng baseline là evidence cần xem xét, không tự chẩn đoán bug.

**Vì sao lựa chọn khác sai:** B/C/D quá mức.

### Câu 14 — ARIMA là model gì?

A. Univariate time-series model trên close với state update.
B. CNN image model.
C. Rule-based baseline.
D. Database.

**Đáp án: A.**

**Giải thích đúng:** Code dùng statsmodels ARIMA.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận bảo vệ đúng nhất?

A. LSTM tốt hơn vì deep learning.
B. Kết quả hiện tại chưa chứng minh LSTM vượt naive baseline; cần thêm đánh giá ngoài mẫu/nhóm/cost.
C. MAE thấp là lợi nhuận.
D. T+20 đã được xác nhận live đầy đủ.

**Đáp án: B.**

**Giải thích đúng:** Phù hợp audit và giới hạn dữ liệu hiện tại.

**Vì sao lựa chọn khác sai:** A là appeal to complexity; C nhầm metric; D chưa đủ actual.

## Ghi nhớ trước khi thuyết trình

> “Em luôn so với baseline giữ nguyên giá. Audit ngày 17/12 cho thấy baseline có MAE thấp hơn LSTM ở T+1, T+5, T+10 và T+20. Vì vậy em chưa kết luận LSTM tốt hơn; cần thêm đánh giá theo market/mã, nhiều rolling windows, uncertainty và lợi nhuận sau chi phí.”
