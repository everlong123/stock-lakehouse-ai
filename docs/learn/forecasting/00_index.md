# Mục 5 — Forecasting và Machine Learning

> Phần này giải thích toàn bộ quy trình dự báo: Gold feature → lookback → target/horizon → train → baseline → model → walk-forward/hold-out → uncertainty → forecast publication/score.
>
> **Kết luận cần nhớ khi bảo vệ:** bằng chứng hiện tại **chưa chứng minh LSTM tốt hơn baseline giữ nguyên giá**. Kiểm định lịch sử ngày 17/12/2026 cho thấy baseline giữ nguyên giá có MAE thấp hơn LSTM ở T+1, T+5, T+10 và T+20; dữ liệu live còn thiếu đủ phiên đối chiếu cho nhiều horizon.

## Bộ file

| File | Cụm kiến thức | Kết quả cần đạt |
|---|---|---|
| `01_feature_target_horizon.md` | Feature engineering, lookback, target và T+1/T+5/T+10/T+20 | Hiểu một sample dự báo được tạo từ dữ liệu nào và horizon nghĩa gì. |
| `02_models_baseline_metrics.md` | Naive baseline, Linear Regression, ARIMA, LSTM, MAE và direction accuracy | So sánh đúng bản chất model và không tuyên bố model phức tạp tốt hơn khi chưa có evidence. |
| `03_walkforward_leakage.md` | Chronological split, walk-forward, leakage và evaluation | Biết cách đánh giá ngoài mẫu và nhận diện nhìn trước tương lai. |
| `04_predictor_light_forecast.md` | Predictor, hold-out history, recursive forecast và Light Forecast | Phân biệt chart history với future forecast, hiểu vì sao có fast path và stale input. |
| `05_uncertainty_audit.md` | P10–P90, residual interval và kết quả audit hiện tại | Giải thích dải bất định đúng nghĩa, đọc số liệu và nêu giới hạn thực nghiệm. |

Mỗi file kiến thức có cùng format:

1. Tóm tắt 30 giây và bài toán thực tế.
2. Mental model và luồng dữ liệu, có sơ đồ cùng bước đọc/ghi.
3. Bản đồ code và cú pháp/pattern trọng tâm.
4. Tư duy thiết kế và trade-off.
5. Điểm gãy và câu hỏi phản biện.
6. Quiz 12–15 câu, có đáp án và phân tích lựa chọn sai.

## Quy trình tổng quát

```mermaid
flowchart LR
    G["Gold"] --> F["Feature engineering"]
    F --> T["Target + horizon"]
    T --> S["Chronological split"]
    S --> M["Baseline / LR / ARIMA / LSTM"]
    M --> E["Hold-out metrics"]
    E --> W["Walk-forward / audit"]
    M --> P["Predictor + light forecast"]
    E --> U["Residual uncertainty P10–P90"]
    P --> L["Published forecast ledger"]
    L --> A["Actual close → scoring"]
```

## Số liệu phải trình bày đúng

Theo audit forecast ngày 17/12/2026:

| Horizon | Giữ nguyên giá | LSTM cũ | LSTM thử nghiệm | Ridge |
|---|---:|---:|---:|---:|
| T+1 | 1,7521 | 1,7558 | 1,7579 | 1,7639 |
| T+5 | 3,9651 | 3,9971 | 3,9956 | 3,9962 |
| T+10 | 5,5183 | 5,5872 | 5,5947 | 5,5903 |
| T+20 | 8,0193 | 8,1009 | 8,1310 | 8,1955 |

Đây là MAE trên **điểm phần trăm lợi suất đơn** trong kiểm định lịch sử, không phải MAE giá tuyệt đối và không phải lợi nhuận giao dịch. Kết quả gộp có thể che khác biệt theo mã/thị trường; riêng VN, LSTM cũng thua baseline trong audit đó.

Live published ledger tại thời điểm audit có T+1 nhưng T+5/T+10/T+20 chưa đủ giá đối chiếu. Không dùng số live chưa đủ mẫu để tuyên bố model tốt hơn.

## Quy tắc chống bịa

- Không gọi T+5 là “5 ngày lịch”; đó là 5 phiên giao dịch tương lai.
- Không nói `shift(-1)` tự động loại hết leakage.
- Không gọi P10–P90 là bảo đảm xác suất 80%; đó là coverage thực nghiệm của sample.
- Không dùng replay/history chart thay cho forecast đã công bố trước phiên.
- Không dùng MAE thấp để suy ra lợi nhuận giao dịch.
- Khi thiếu actual hoặc input stale, phải ghi unscored/stale, không thay bằng zero hoặc giá mới nhất.
