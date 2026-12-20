# 05 — Uncertainty interval và Forecasting Audit

> **Mục tiêu:** hiểu P10–P90/P50–P95 được dựng từ residual hold-out thế nào, đọc đúng coverage/độ rộng và trình bày audit hiện tại mà không biến khoảng thực nghiệm thành lời hứa xác suất.

## 1. Tóm tắt 30 giây và bài toán thực tế

Point forecast trả lời “giá kỳ vọng là bao nhiêu?” nhưng không nói mức không chắc chắn. Module uncertainty lấy residual thực tế của chính model trên hold-out:

\[
e_h = actual_h - predicted_h
\]

Sau đó lấy empirical quantiles, đặt biên quanh point estimate và mở rộng theo horizon nếu chưa đủ residual riêng cho horizon. P10–P90 trong giao diện thường được hiểu là central 80% interval (quantile 10% đến 90%), không phải bảo đảm tương lai sẽ nằm trong đó 80%.

```text
hold-out predictions + actuals
        ↓
residuals by horizon
        ↓
empirical quantiles
        ↓
P50/P80/P95 bands around point estimate
        ↓
coverage + width audit
        ↓
compare band/error spread with naive baseline
```

## 2. Mental model và luồng dữ liệu

### 2.1. Band quanh point estimate, không quanh last close

```mermaid
flowchart LR
    H["Real hold-out history"] --> R["Residual actual - predicted"]
    R --> Q["Empirical quantiles"]
    F["Future point estimate"] --> B["Band = point + residual offsets"]
    Q --> B
    B --> C["Observed coverage / width"]
    N["Naive baseline residuals"] --> K["Compare spread"]
    Q --> K
```

Nếu band neo vào last close thay vì point estimate, band có thể không mô tả uncertainty quanh chính forecast. Code đặt:

\[
low = \hat{y} + q_{lower},\quad high = \hat{y} + q_{upper}
\]

### 2.2. P10–P90 nghĩa gì?

Tên P10/P90 thường là hai quantile của residual distribution:

- P10: residual thấp hơn 10% sample;
- P90: residual thấp hơn 90% sample;
- khoảng từ P10 đến P90 chứa central 80% residual sample theo empirical distribution.

Module cũng có `DEFAULT_LEVELS = (0.50, 0.80, 0.95)` để tạo P25–P75, P10–P90 và P2.5–P97.5 central intervals. Không nên gọi P10 là “xác suất giá giảm 10%”; đây là quantile của error offset.

### 2.3. Horizon-specific residual và sqrt scaling

Nếu horizon `h` có ít hơn `MIN_RESIDUAL_SAMPLES = 20`, code dùng residual H1 và scale spread theo:

\[
scale_h = clip(\sqrt{h}, 0.60, 3.00)
\]

Đây là modeling choice dựa trên random-walk spread, không phải phép đo trực tiếp của mọi market/model. Response phải ghi `source`, `spread_scale`, `residual_samples` và `volatility_scaled` để người dùng biết.

Nếu có ≥20 residual thực nghiệm riêng cho horizon, dùng own-horizon residual trực tiếp.

### 2.4. Bias và probability above anchor

- `bias`: median residual sau scaling; bias xa zero nghĩa model có sai lệch có hệ thống.
- `probability_above_anchor`: tỷ lệ residual/price outcomes cho thấy giá kết thúc trên `anchor_close`, không phải xác suất model “đúng” và không phải khuyến nghị mua.
- `contains_point_estimate`: kiểm tra interval có chứa point estimate theo cách biên đã dựng; không phải calibration guarantee.

### 2.5. So với baseline

`compare_with_baseline()` so standard deviation residual H1 của model với naive baseline:

```text
ratio = model_residual_std / baseline_residual_std
ratio < 0.95 → band hẹp hơn đáng kể theo rule hiện tại
0.95–1.05  → ngang baseline
> 1.05     → rộng hơn baseline
```

Đây là heuristic comparison về error spread, không thay MAE/coverage/out-of-sample test. Một model band hẹp nhưng biased/under-covered không tự động tốt.

### 2.6. Số liệu audit hiện tại

Audit ngày 17/12/2026 ghi nhận trên published ledger:

- T+1 có 974 kết quả trên 2 ngày đích;
- model MAE: `1,6046` điểm phần trăm;
- baseline giữ nguyên giá: `1,5900`;
- 869/974 giá close nằm trong P10–P90;
- độ rộng trung bình P10–P90 bằng 5,84% giá gốc;
- T+5/T+10/T+20 chưa có actual đủ để đối chiếu trong live ledger.

Trong kiểm định lịch sử:

| Horizon | LSTM cũ P10–P90 coverage |
|---|---:|
| T+1 | 78,36% |
| T+5 | 78,53% |
| T+10 | 78,82% |
| T+20 | 77,42% |

Mục tiêu central 80% gần đó nhưng coverage chưa đúng 80% tuyệt đối; cần nói là observed sample coverage. Đây không phải calibration guarantee cho tương lai.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Residual/interval | [`backend/app/forecasting/uncertainty.py`](../../backend/app/forecasting/uncertainty.py) |
| Predictor integration | [`backend/app/forecasting/predictor.py`](../../backend/app/forecasting/predictor.py) |
| Audit report | [`docs/audits/forecast_upgrade_2026-12-17/README.md`](../audits/forecast_upgrade_2026-12-17/README.md) |
| Panel benchmark | [`backend/scripts/benchmark_forecast_panel.py`](../../backend/scripts/benchmark_forecast_panel.py) |
| Report generation | [`backend/scripts/report_forecast_panel.py`](../../backend/scripts/report_forecast_panel.py) |
| Forecast scoring | [`backend/app/services/forecast_scoring.py`](../../backend/app/services/forecast_scoring.py) |

### Pattern cần hiểu

- `collect_residuals()` group errors theo horizon.
- `_quantiles()` trả central interval edges từ empirical samples.
- `build_band()` dùng own horizon nếu đủ sample, nếu không fallback H1 + sqrt scale.
- `compare_with_baseline()` so residual spread, không kết luận overall skill một mình.
- P10/P90 là offsets quanh point estimate; không phải quantile của raw price độc lập.

## 4. Tư duy thiết kế và trade-off

### Vì sao dùng empirical residual thay Gaussian assumption?

Residual thực tế có thể lệch, heavy-tail và không đối xứng. Quantiles hold-out giữ hình dạng phân phối quan sát tốt hơn giả định Gaussian.

**Đánh đổi:** cần đủ residual representative; nếu hold-out nhỏ/regime khác, interval vẫn miscalibrated.

### Vì sao fallback sqrt horizon?

Horizon dài thường có spread tăng gần sqrt(time) trong random-walk approximation; fallback cho phép tạo band khi thiếu H5/H10/H20 samples. Nhưng đây là quy tắc mô hình hóa có clamp, không phải evidence riêng cho từng market.

### Vì sao so band với baseline?

Nếu model uncertainty không hẹp hơn naive baseline, model có thể chưa thêm thông tin. Tuy nhiên band hẹp không đủ; cần coverage, bias, MAE, direction và trading result.

### Khi nào interval hiện tại chưa đủ?

- Residual không stationarity theo regime/market;
- calibration theo symbol/horizon còn gộp;
- sample live quá ít;
- corporate action/outlier làm residual distribution đổi;
- chưa đánh giá coverage trên truly unseen future.

Cần calibration set, conformal/rolling calibration hoặc phân tích theo nhóm nếu yêu cầu nghiêm ngặt hơn.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| P10–P90 | Central 80% empirical residual interval, không phải bảo đảm 80%. |
| Band neo đâu? | Neo quanh point estimate, không phải last close. |
| Ít residual H20 | Dùng H1 residual + sqrt(h) clamp và ghi source/scaling. |
| Coverage 78% | Observed sample coverage gần mục tiêu, không calibration guarantee. |
| Band rộng | Model uncertainty cao; không tự nói model sai tuyệt đối. |
| Band hẹp | Không tự chứng minh skill; kiểm bias/coverage/baseline. |
| probability above anchor | Xác suất thực nghiệm kết thúc trên anchor theo sample, không lời khuyên. |
| Live T+5/T+20 thiếu actual | Chưa được score; không dùng để kết luận model. |

**Câu hỏi gài:** “P10–P90 bao phủ 80%, vậy em cam kết 80% tương lai đúng không?”

> Không. 80% là central interval theo residual sample hold-out; coverage audit quan sát được 78,36–78,82% tùy horizon. Nó không phải bảo đảm xác suất tương lai và cần calibration/out-of-sample evidence.

## 6. Quiz tự kiểm tra

### Câu 1 — Residual là gì?

A. `actual - predicted`.
B. `predicted / volume`.
C. `close_lag`.
D. `horizon * epoch`.

**Đáp án: A.**

**Giải thích đúng:** Residual là sai số signed dùng dựng quantile.

**Vì sao lựa chọn khác sai:** B/C/D không phải uncertainty residual.

### Câu 2 — P10–P90 biểu thị gì?

A. 10%/90% probability giá raw.
B. Central 80% empirical residual interval edges.
C. 10 đến 90 phiên.
D. Accuracy.

**Đáp án: B.**

**Giải thích đúng:** Quantiles được đặt quanh point estimate.

**Vì sao lựa chọn khác sai:** A nhầm price probability; C/D sai.

### Câu 3 — Band được neo ở đâu?

A. Last close.
B. Point estimate + residual offsets.
C. Volume.
D. Baseline only.

**Đáp án: B.**

**Giải thích đúng:** Band mô tả uncertainty quanh forecast.

**Vì sao lựa chọn khác sai:** A có thể gây diễn giải sai trend; C/D không đúng code.

### Câu 4 — Nếu horizon không có 20 residual?

A. Band unavailable luôn.
B. Dùng H1 residual và sqrt(h) scaling clamp.
C. Dùng actual tương lai.
D. Dùng zero.

**Đáp án: B.**

**Giải thích đúng:** Đây là fallback documented.

**Vì sao lựa chọn khác sai:** A/B? A sai vì code có fallback; C/D tạo dữ liệu.

### Câu 5 — `spread_scale` là gì?

A. Modeling choice để mở rộng residual theo horizon.
B. Accuracy.
C. Close price.
D. Number of models.

**Đáp án: A.**

**Giải thích đúng:** Scale được report cùng interval.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Coverage 78% nghĩa gì?

A. Observed share actuals nằm trong interval trên sample.
B. Model đúng 78% mọi tương lai.
C. Direction accuracy.
D. Profit.

**Đáp án: A.**

**Giải thích đúng:** Coverage sample không phải guarantee.

**Vì sao lựa chọn khác sai:** B/C/D nhầm metric.

### Câu 7 — `bias` residual median xa zero nghĩa gì?

A. Có systematic error.
B. Model chắc chắn tốt.
C. API offline.
D. Horizon bằng zero.

**Đáp án: A.**

**Giải thích đúng:** Median signed residual chỉ bias hướng.

**Vì sao lựa chọn khác sai:** B/C/D không suy ra.

### Câu 8 — Probability above anchor là gì?

A. Tỷ lệ empirical outcomes vượt anchor close.
B. Khuyến nghị mua.
C. Accuracy tuyệt đối.
D. Coverage P90.

**Đáp án: A.**

**Giải thích đúng:** Nó trả lời price-vs-anchor trong residual sample.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — So band với baseline để làm gì?

A. Kiểm model có error spread hẹp hơn naive không.
B. Để chọn màu.
C. Để thay MAE.
D. Để tạo target.

**Đáp án: A.**

**Giải thích đúng:** Baseline band là honesty check.

**Vì sao lựa chọn khác sai:** B/C/D không đúng.

### Câu 10 — Model band hẹp hơn baseline có đủ kết luận không?

A. Có luôn.
B. Không; kiểm bias, coverage, MAE, direction và cost.
C. Có nếu LSTM.
D. Có nếu P90.

**Đáp án: B.**

**Giải thích đúng:** Một metric spread không đủ.

**Vì sao lựa chọn khác sai:** A/C/D phóng đại.

### Câu 11 — Vì sao không giả định Gaussian ngay?

A. Residual có thể lệch/heavy-tail/non-symmetric.
B. Vì Pandas cấm.
C. Vì Airflow.
D. Vì UI.

**Đáp án: A.**

**Giải thích đúng:** Empirical quantile giữ phân phối quan sát.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 12 — Live T+5 chưa có actual đủ nghĩa gì?

A. Chưa score/không dùng kết luận model.
B. Model chắc chắn fail.
C. Fill baseline.
D. P90=100%.

**Đáp án: A.**

**Giải thích đúng:** Actual target chưa xảy ra/đủ evidence.

**Vì sao lựa chọn khác sai:** B/C/D suy diễn/tạo dữ liệu.

### Câu 13 — Audit coverage 78,36%–78,82% cho mục tiêu 80% nói gì?

A. Gần mục tiêu nhưng chưa guarantee/calibrated tuyệt đối.
B. Chính xác 80%.
C. Model thắng baseline.
D. Direction 78%.

**Đáp án: A.**

**Giải thích đúng:** Đọc đúng scope sample.

**Vì sao lựa chọn khác sai:** B/C/D nhầm.

### Câu 14 — P10/P90 có phải giá thấp/cao nhất không?

A. Không, là quantile residual central interval.
B. Có luôn.
C. Là volume.
D. Là horizon.

**Đáp án: A.**

**Giải thích đúng:** Quantile không phải min/max raw price.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng nhất về uncertainty hiện tại?

A. Dải được dựng từ residual hold-out thật, có coverage audit nhưng chưa là bảo đảm tương lai.
B. P10–P90 cam kết xác suất.
C. Band chứng minh LSTM thắng baseline.
D. Không cần baseline.

**Đáp án: A.**

**Giải thích đúng:** Đây là cách nói trung thực và kỹ thuật.

**Vì sao lựa chọn khác sai:** B/C/D phóng đại/thiếu kiểm chứng.

## Ghi nhớ trước khi thuyết trình

> “P10–P90 được dựng từ empirical residual của chính model trên hold-out và đặt quanh point estimate. Coverage audit quan sát được khoảng 78% trong các horizon lịch sử, gần mục tiêu 80% nhưng không phải bảo đảm xác suất tương lai. Nếu thiếu residual riêng cho horizon, code dùng H1 residual với sqrt(h) scaling có clamp và ghi rõ đó là lựa chọn mô hình hóa.”
