# 03 — Forecasting page

> **Mục tiêu:** hiểu Forecasting page gọi API nào, phân biệt published forecast với fresh prediction/path replay và biết loading/error state.

## 1. Tóm tắt 30 giây và bài toán thực tế

Forecasting page lấy symbol từ `useMarket`, query latest close và published forecasts. Nó hiển thị prediction đã batch publish, verification, path replay và khu vực experimental Global LSTM. `fetchPublishedForecasts()` đọc MySQL ledger đã ghi, không tính fresh forecast; `predictModel()`/path replay là các luồng thử nghiệm khác.

## 2. Mental model và luồng dữ liệu

```text
ForecastingPage
  ├─ useMarket symbol
  ├─ useQuery latest/{symbol}
  ├─ useQuery forecast/published/{symbol}
  ├─ PublishedForecastComparison
  ├─ ForecastVerification
  ├─ ForecastPathReplay
  └─ optional GlobalForecasts
```

### Published vs fresh

| Luồng | Ý nghĩa |
|---|---|
| `/forecast/published/{symbol}` | Row nightly/manual đã ghi trước target, sau đó được score. |
| `/forecast/predict` | Fresh computation cho chart/tool, không tự đồng nghĩa published ledger. |
| `/forecast/path-replay/{symbol}` | Hồi cứu nhiều path/horizon. |
| `/forecast/verified` | Published rows có actual/evidence đủ để đối chiếu. |
| `/global-forecasts` | Experimental multi-horizon/global panel. |

### State

- `publishedQuery.isLoading` → skeleton.
- `publishedQuery.isError` → ErrorState + retry.
- `target_closed` đổi heading từ next-session sang archived forecast.
- `showGlobal` state chỉ mount global section khi details mở.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Page | [`frontend/src/pages/Forecasting.tsx`](../../frontend/src/pages/Forecasting.tsx) |
| Forecast API | [`frontend/src/api/forecasting.ts`](../../frontend/src/api/forecasting.ts) |
| Published comparison | [`frontend/src/components/forecasting/PublishedForecastComparison.tsx`](../../frontend/src/components/forecasting/PublishedForecastComparison.tsx) |
| Verification | [`ForecastVerification.tsx`](../../frontend/src/components/forecasting/ForecastVerification.tsx) |
| Path replay | [`ForecastPathReplay.tsx`](../../frontend/src/components/forecasting/ForecastPathReplay.tsx) |
| Backend published endpoint | [`backend/app/api/v1/endpoints/forecasting.py`](../../backend/app/api/v1/endpoints/forecasting.py) |

### Pattern cần hiểu

- `queryKey: ["latest", symbol]` và `["published-forecasts", symbol]`.
- `staleTime=60s`, retry 1.
- Published endpoint đọc ledger, không recompute.
- Fresh predict endpoint riêng, path replay riêng.
- `PriceBasisNotice` hiển thị reference/currency/forecast basis.

## 4. Tư duy thiết kế và trade-off

### Vì sao published tách fresh predict?

Người dùng cần biết hệ thống đã thật sự công bố số nào trước phiên, không trộn với tính toán mới khi mở chart. Đổi lại page có nhiều section/endpoint cần giải thích.

### Vì sao global experimental nằm details?

Global multi-horizon là nghiên cứu riêng, có latency/data coverage khác. Lazy mount giảm request không cần thiết.

### Khi nào page chưa đủ?

Cần đồng bộ snapshot/version rõ hơn trong response, stale warning/target timing và UI phân biệt evaluation history với published forecast. Không dùng heading “AI forecast” để ngụ ý guarantee.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Published empty | Có thể chưa model/ledger/DB; xem reason_code, không bịa. |
| Target closed | Heading archived, actual/scoring context. |
| Fresh vs published | Hai endpoint/ý nghĩa khác nhau. |
| Query cache | Key gồm symbol; invalidate/refetch khi đổi symbol. |
| Global section | Experimental, chỉ mount khi mở. |

**Câu hỏi gài:** “Mở `/forecast` có chạy lại forecast nightly không?”

> Không. Page đọc published rows và các endpoint/chart riêng; mở UI không nên biến thành batch train/publish.

## 6. Quiz tự kiểm tra

### Câu 1 — Published endpoint đọc gì?

A. Ledger rows đã công bố.
B. CSS.
C. Fresh random model.
D. Airflow logs only.

**Đáp án: A.**

**Giải thích đúng:** Cùng rows accuracy report score.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 2 — `/forecast/predict` khác published thế nào?

A. Fresh computation/chart path vs stored publication.
B. Hai cái giống nhau.
C. Chỉ CSS.
D. Chỉ MySQL health.

**Đáp án: A.**

**Giải thích đúng:** Contract/semantics khác.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — `target_closed` đổi gì?

A. Heading archived vs next-session.
B. Model weight.
C. API prefix.
D. Chart color only.

**Đáp án: A.**

**Giải thích đúng:** UI nói đúng trạng thái target.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Query key published gồm gì?

A. `published-forecasts`, symbol.
B. Chỉ date.
C. Chỉ route.
D. API secret.

**Đáp án: A.**

**Giải thích đúng:** Phân biệt forecast từng mã.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Published empty nên làm gì?

A. Hiển thị reason/empty state.
B. Fill LSTM bằng LR.
C. Bịa giá.
D. Lấy chart cũ.

**Đáp án: A.**

**Giải thích đúng:** Không thay model thiếu bằng model khác.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — ForecastVerification dùng cho gì?

A. Xem forecast gần actual đến đâu.
B. Chạy Docker.
C. Tạo DB.
D. Chọn route.

**Đáp án: A.**

**Giải thích đúng:** Verification/scoring display.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — PathReplay là gì?

A. Hồi cứu các đường dự báo/path.
B. API retry.
C. Browser history.
D. DB rollback.

**Đáp án: A.**

**Giải thích đúng:** Nghiên cứu replay khác published.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — `showGlobal` dùng để gì?

A. Chỉ mount GlobalForecasts khi details mở.
B. Đổi model backend.
C. Commit Gold.
D. Đổi currency.

**Đáp án: A.**

**Giải thích đúng:** UI state/lazy content.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Loading state page?

A. Skeleton.
B. Bịa data.
C. Redirect DB.
D. Chạy train.

**Đáp án: A.**

**Giải thích đúng:** User feedback khi query pending.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Error state có gì?

A. `ErrorState` + mapped message + retry.
B. Blank page only.
C. Zero prices.
D. Hide error.

**Đáp án: A.**

**Giải thích đúng:** Error UX/action.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Published forecast có phải recommendation?

A. Không, research/forecast disclaimer.
B. Có luôn.
C. Chỉ nếu T+1.
D. Chỉ nếu LSTM.

**Đáp án: A.**

**Giải thích đúng:** Academic disclaimer.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — `staleTime=60s` nghĩa gì?

A. Cache được coi fresh 60s.
B. Target 60 phiên.
C. Timeout server 60s.
D. Train 60 epoch.

**Đáp án: A.**

**Giải thích đúng:** React Query policy.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Forecast page lấy symbol từ đâu?

A. `useMarket` context.
B. MySQL trực tiếp.
C. Airflow.
D. CSS.

**Đáp án: A.**

**Giải thích đúng:** Global selected symbol.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Vì sao không dùng fresh predict thay published?

A. Để không nhầm số vừa tính với số hệ thống đã commit trước target.
B. Vì endpoint không có.
C. Vì chart cấm.
D. Vì React không có fetch.

**Đáp án: A.**

**Giải thích đúng:** Publication evidence.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Forecast page phân biệt published, verified, replay và experimental sections.
B. Mọi chart là production ledger.
C. Mở page tự train.
D. Empty state nên fill model khác.

**Đáp án: A.**

**Giải thích đúng:** Đây là UI/data boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.
