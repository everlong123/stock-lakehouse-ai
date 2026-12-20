# 04 — Predictor và Light Forecast

> **Mục tiêu:** hiểu chart history khác future forecast thế nào, vì sao one-step model cần recursive path, Light Forecast tối ưu gì và stale input phải bị chặn ra sao.

## 1. Tóm tắt 30 giây và bài toán thực tế

`predict_symbol()` xây cả hai vùng của trang forecast:

- **hold-out history:** mô hình sẽ nói gì trước các phiên đã xảy ra, dùng để đối chiếu metric;
- **future forecast:** horizon phiên tương lai, dùng recursive/light path.

`light_forecast.py` giữ một implementation forward projection duy nhất để nightly batch và chart cho cùng một con số. Nếu Gold stale so với target session, future forecast bị từ chối thay vì đoán trên dữ liệu cũ.

```text
Gold current
  ├─ independent evaluation model → hold-out history
  └─ loaded production model → light_forecast.future_series(horizon)
                                  ↓
                         stale input / impossible price checks
                                  ↓
                         future points hoặc reason không khả dụng
```

## 2. Mental model và luồng dữ liệu

### 2.1. History không phải forecast tương lai

```mermaid
flowchart LR
    G["Gold + registry"] --> H["Hold-out history\nmodel said before actual"]
    G --> F["Future forecast\nT+1...T+h"]
    H --> A["actual + predicted\nmetric/uncertainty"]
    F --> U["actual=None\nfuture chart region"]
```

History được recompute/aligned theo hold-out window; future chưa có actual. Không dùng history chart như bằng chứng forecast production đã công bố.

### 2.2. Predictor flow

1. Validate supported symbol và load registry record.
2. Load independent evaluation model cho history nếu có.
3. Đọc Gold hiện tại.
4. Với ARIMA: walk-forward holdout history rồi future forecast sau khi extend state tới latest Gold.
5. Với LR/LSTM: `holdout_history()` dùng holdout boundaries; `future_series()` dùng recursive forecaster.
6. Tính staleness theo trading sessions.
7. Nếu target đầu đã mở hoặc Gold stale → không trả future points.
8. Trả history + future hoặc fallback stored predictions nếu live path không có điểm.

### 2.3. Light Forecast invariant

Rule quan trọng:

```text
full path forward projection == light path forward projection
```

Light path cắt tail frame phù hợp, dùng model/scaler đã fit và chỉ tính last output cần thiết. Nó không được fit scaler lại trên tail hoặc đổi công thức dự báo. Test `test_light_path_matches_full_path.py` kiểm hai path không lệch.

### 2.4. Stale input

`staleness_days()` đếm **trading sessions** bị thiếu giữa newest Gold bar và target, không đếm calendar days. Friday→Monday không coi là ba ngày trễ vì exchange đóng cửa.

Nếu lag > 0:

```text
forecast_available = false
reason = cập nhật dữ liệu rồi thử lại
```

Không thay bằng giá mới nhất từ provider trong predictor nếu Gold chưa được cập nhật; nếu làm vậy forecast không còn gắn với input ledger/snapshot.

### 2.5. Impossible price guard

`future_series()` kiểm predicted price dương/hợp lý so với reference. Negative/overflow/giá vô lý trả `PredictionError`, không ghi forecast. Đây là data integrity guard, không phải metric.

### 2.6. Horizon và recursive path

Feature-based model one-step:

```text
horizon=1 → one future session
horizon=5 → lặp 5 lần, recompute indicators mỗi bước
horizon=10/20 → tiếp tục lặp, uncertainty/error compound
```

ARIMA có forecast native multi-step nhưng chart/history vẫn cần walk-forward đúng quantity. Không so chart continuous line với actual same-session khi prediction thực ra dành cho next session.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Predictor/chart payload | [`backend/app/forecasting/predictor.py`](../../backend/app/forecasting/predictor.py) |
| Shared forward path | [`backend/app/forecasting/light_forecast.py`](../../backend/app/forecasting/light_forecast.py) |
| Recursive one-step models | [`backend/app/forecasting/multistep.py`](../../backend/app/forecasting/multistep.py) |
| Session staleness/calendar | [`backend/app/forecasting/sessions.py`](../../backend/app/forecasting/sessions.py) |
| ARIMA history/future | [`backend/app/forecasting/arima.py`](../../backend/app/forecasting/arima.py) |
| Registry | [`backend/app/forecasting/model_registry.py`](../../backend/app/forecasting/model_registry.py) |
| Path equality test | [`backend/tests/test_light_path_matches_full_path.py`](../../backend/tests/test_light_path_matches_full_path.py) |

### Pattern cần hiểu

- `predict_symbol()` là chart orchestration, không phải một phép `model.predict` đơn giản.
- `future_series()` là single source of truth cho forward projection.
- `holdout_history()` chỉ dùng evaluation model/window.
- `staleness_days()` dùng symbol trading calendar.
- `StaleForecastInput` chặn forecast khi target đã mở hoặc input trễ.
- Fallback `predictions.parquet` chỉ là fallback khi live Gold path không phục vụ được, không thay source of truth mặc định.

## 4. Tư duy thiết kế và trade-off

### Vì sao tách history và future?

History cần actual để audit/metric; future chưa có actual và cần hiển thị uncertainty. Gộp hai vùng dễ tạo ảo giác model đã dự báo đúng actual hoặc nhầm replay với published forecast.

### Vì sao giữ light path?

Universe nightly có hàng trăm/một nghìn mã; full history ARIMA/LSTM tốn nhiều thời gian. Tail/light path giữ cùng công thức nhưng giảm tính toán thừa.

**Trade-off:** cần test equality và cẩn thận tail context; tối ưu sai sẽ tạo dashboard/batch disagreement.

### Vì sao chặn stale input?

Forecast trên dữ liệu cũ có thể target session đã qua hoặc bỏ sót market movement; trả “không khả dụng, cập nhật dữ liệu” trung thực hơn số dự báo stale.

### Khi nào predictor hiện tại chưa đủ?

- Cần point-in-time Gold/model artifact chính xác hơn.
- Cần streaming inference/online updates.
- Cần forecast distribution được calibrate theo market/regime.
- Cần model-specific multi-step training thay recursive approximation.
- Cần đảm bảo fallback artifact không lệch version hiện hành.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Chart history | Là hold-out “would have said”, không phải future forecast. |
| Future forecast | actual=None cho phiên chưa xảy ra, tạo bằng light/recursive path. |
| Stale input | Chặn forecast, không thay bằng giá mới nhất ngoài Gold. |
| Horizon ignored | Bug nếu feature model không tạo đủ future points; test cần kiểm. |
| Full/light mismatch | Nghiêm trọng vì dashboard và batch dự báo khác nhau. |
| Negative price | Chặn bằng impossible-price guard, không lưu. |
| ARIMA state | Extend qua sessions mới trước future forecast. |
| Fallback parquet | Chỉ fallback khi live path không phục vụ; phải nêu artifact/time. |

**Câu hỏi gài:** “Tại sao chart có đường dự báo lịch sử nhưng không chứng minh hệ thống đã công bố các giá đó?”

> Vì history là mô phỏng hồi cứu trên hold-out evaluation model; nó trả lời model sẽ nói gì trước các phiên đã xảy ra. Published forecast là record được ghi trước target open trong ledger và được score sau đó; hai luồng phải tách.

## 6. Quiz tự kiểm tra

### Câu 1 — `predict_symbol` trả gì?

A. Chỉ một giá.
B. Hold-out history và future forecast regions.
C. Chỉ quality report.
D. Chỉ baseline.

**Đáp án: B.**

**Giải thích đúng:** Predictor xây chart payload hai vùng.

**Vì sao lựa chọn khác sai:** A/C/D thiếu scope.

### Câu 2 — Future point có actual gì?

A. Actual=None vì chưa xảy ra.
B. Actual luôn bằng predicted.
C. Actual từ provider tương lai.
D. Actual từ history cũ.

**Đáp án: A.**

**Giải thích đúng:** Actual chỉ có sau target session và scoring.

**Vì sao lựa chọn khác sai:** B/C/D gây leakage/nhầm vùng.

### Câu 3 — Light path phải giữ invariant nào?

A. Nhanh hơn nhưng có thể khác số.
B. Cùng forward projection với full path.
C. Luôn dùng baseline.
D. Fit scaler lại.

**Đáp án: B.**

**Giải thích đúng:** Dashboard/batch phải đồng nhất.

**Vì sao lựa chọn khác sai:** A/C/D phá contract.

### Câu 4 — Staleness đếm theo gì?

A. Calendar days.
B. Trading sessions của symbol.
C. Số rows UI.
D. Số epochs.

**Đáp án: B.**

**Giải thích đúng:** Friday→Monday không phải ba phiên trễ.

**Vì sao lựa chọn khác sai:** A/C/D sai đơn vị.

### Câu 5 — Nếu Gold lag target một session?

A. Dự báo luôn.
B. Trả stale/unavailable và yêu cầu cập nhật dữ liệu.
C. Dùng close mới nhất từ web.
D. Điền baseline vào model output.

**Đáp án: B.**

**Giải thích đúng:** Không dự báo trên input cũ.

**Vì sao lựa chọn khác sai:** A/C/D che stale/mix sources.

### Câu 6 — Feature model tạo T+5 bằng gì?

A. Recursive forecast từng bước.
B. Một row actual tương lai.
C. Random giá.
D. Chỉ ARIMA.

**Đáp án: A.**

**Giải thích đúng:** One-step model feed predicted close/recomputed features.

**Vì sao lựa chọn khác sai:** B leakage; C sai; D không đúng mọi model.

### Câu 7 — ARIMA cần extend trước future forecast vì sao?

A. Model fit ở training end, có thể stale so latest Gold.
B. Để đổi currency.
C. Để giảm horizon.
D. Để bỏ test.

**Đáp án: A.**

**Giải thích đúng:** State phải ingest sessions đã publish sau train.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 8 — Negative predicted price xử lý thế nào?

A. Lưu để phân tích.
B. Raise PredictionError/không publish.
C. Abs() thành dương.
D. Đổi thành close trước.

**Đáp án: B.**

**Giải thích đúng:** Impossible price là integrity failure.

**Vì sao lựa chọn khác sai:** C/D tạo giá giả; A nguy hiểm.

### Câu 9 — History chart có phải published forecast ledger không?

A. Có luôn.
B. Không; history là hold-out reconstruction.
C. Chỉ khi LSTM.
D. Chỉ khi API 200.

**Đáp án: B.**

**Giải thích đúng:** Hai nguồn/thời điểm khác nhau.

**Vì sao lựa chọn khác sai:** A/C/D sai.

### Câu 10 — Vì sao không chạy full history cho mọi symbol nightly?

A. Chi phí lớn; light path giữ kết quả và giảm tính toán thừa.
B. Vì model không cần data.
C. Vì Airflow cấm.
D. Vì chart không có.

**Đáp án: A.**

**Giải thích đúng:** Đây là performance design.

**Vì sao lựa chọn khác sai:** B/C/D không đúng.

### Câu 11 — Tail LSTM inference phải giữ gì?

A. Đủ sequence window/context cần thiết.
B. Một row bất kỳ.
C. Test actual.
D. Random rows.

**Đáp án: A.**

**Giải thích đúng:** Last output phụ thuộc last sequence.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Target session đã mở trong lúc inference?

A. Vẫn ghi forecast.
B. Chặn stale forecast/refresh Gold.
C. Đổi target về hôm qua.
D. Lấy actual.

**Đáp án: B.**

**Giải thích đúng:** Không phát hành forecast sau target open như thể pre-open.

**Vì sao lựa chọn khác sai:** A/C/D phá timing/evidence.

### Câu 13 — Fallback stored predictions nên hiểu thế nào?

A. Luôn là current truth.
B. Fallback khi live path không có points, cần nêu artifact context.
C. Thay current Gold.
D. Bỏ qua version.

**Đáp án: B.**

**Giải thích đúng:** Fallback có giới hạn freshness/version.

**Vì sao lựa chọn khác sai:** A/C/D quá mức.

### Câu 14 — Vì sao forecast history cần independent evaluation model?

A. Tránh vẽ metric trên model đã fit holdout/production không đúng semantics.
B. Để tăng màu.
C. Để skip target.
D. Để chọn provider.

**Đáp án: A.**

**Giải thích đúng:** History phải phản ánh honest holdout quantity.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 15 — Câu kết luận đúng về Predictor?

A. Một chart line là đủ chứng minh forecast live.
B. Phải tách history/future, kiểm stale/impossible price và version/artifact.
C. Horizon không quan trọng.
D. Actual có thể lấy từ predicted.

**Đáp án: B.**

**Giải thích đúng:** Đây là các boundary correctness.

**Vì sao lựa chọn khác sai:** A/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Predictor có hai vùng: hold-out history là mô phỏng model sẽ nói trước các phiên đã xảy ra; future forecast mới là T+1…T+h chưa có actual. Light Forecast là cùng công thức forward nhưng tối ưu cho nightly batch. Nếu Gold stale, target đã mở hoặc predicted price impossible, hệ thống chặn thay vì đoán.”
