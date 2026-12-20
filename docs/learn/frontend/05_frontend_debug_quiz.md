# 05 — Frontend debug và phản biện

> **Mục tiêu:** debug UI từ route/query/state/API đến source data và trả lời các câu hỏi về loading, error, chart, status và trace.

## 1. Tóm tắt 30 giây và bài toán thực tế

Frontend chỉ là client/render layer nhưng có nhiều trạng thái cần phân biệt: route loading, query loading, background fetching, empty data, validation/server error, offline/timeout và stale snapshot. Debug đúng là kiểm Network/API response trước, sau đó query key/state/component render; không sửa CSS để che data bug.

## 2. Mental model và luồng debug

```text
URL/page
  → hook/query state
  → API client/network
  → HTTP envelope/status
  → server data/version
  → component props
  → chart/table/status
```

### Symptoms

| Symptom | Check trước |
|---|---|
| Blank page | Router/lazy chunk/Suspense/error boundary. |
| Spinner mãi | Network/query pending/timeout/backend. |
| Data cũ | Query key/cache/server timestamp/version. |
| Chart lệch | Payload/axis/session alignment, không chỉ chart code. |
| 422 | Request body/query validation detail. |
| Offline/timeout | Axios error classification. |
| Status green nhưng quality fail | `HEALTHY_STATUSES`, data quality row/payload. |
| Trace missing | Symbol/date/version/lineage response. |

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| App/router | [`frontend/src/App.tsx`](../../frontend/src/App.tsx) |
| Client/errors | [`frontend/src/api/client.ts`](../../frontend/src/api/client.ts) |
| Query hook | [`frontend/src/hooks/useStocks.ts`](../../frontend/src/hooks/useStocks.ts) |
| Forecast page | [`frontend/src/pages/Forecasting.tsx`](../../frontend/src/pages/Forecasting.tsx) |
| System page | [`frontend/src/pages/SystemStatus.tsx`](../../frontend/src/pages/SystemStatus.tsx) |
| Trace | [`frontend/src/components/quality/SessionTrace.tsx`](../../frontend/src/components/quality/SessionTrace.tsx) |
| Common states | [`frontend/src/components/common/`](../../frontend/src/components/common/) |

### Pattern cần hiểu

- Component state khác query/cache state.
- Query key là data identity, không phải chỉ optimization.
- `ErrorState` retry phải gọi refetch, không tự bịa fallback data.
- `Loading`/skeleton khác empty state.
- Status UI map status set; không tự suy ra health từ HTTP 200.

## 4. Tư duy thiết kế và trade-off

### Vì sao hiển thị error thay vì blank?

Blank không phân biệt loading/error/no data; ErrorState/actionable message giúp user/operator chẩn đoán. Đổi lại UI nhiều nhánh state hơn.

### Vì sao status có warning banner?

Local storage snapshot có thể cũ dù services online; user cần biết freshness. Đổi lại status page phức tạp hơn service checklist.

### Vì sao trace không auto repair?

UI audit phải read-only; repair có side effects cần operator/pipeline command riêng.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| Blank page | Kiểm route/lazy/network/error boundary. |
| Spinner | Kiểm query/network/backend timeout. |
| Chart data cũ | Kiểm query key + server version/timestamp. |
| HTTP 422 | Hiển thị field validation detail. |
| Status green/quality fail | Hai trạng thái khác; quality row phải nói thật. |
| Trace missing | Nêu version/lineage thiếu, không fill. |

**Câu hỏi gài:** “Nếu frontend hiển thị số đẹp, có thể bỏ qua API/debug không?”

> Không. Frontend có thể render đúng payload nhưng payload có thể stale/sai version; phải trace API/source/version và quality.

## 6. Quiz tự kiểm tra

### Câu 1 — Blank page debug gì trước?

A. Router/lazy chunk/Suspense/console.
B. MySQL drop.
C. Model train.
D. Fee.

**Đáp án: A.**

**Giải thích đúng:** UI loading/runtime boundary.

**Vì sao lựa chọn khác sai:** B/C/D không phải first check.

### Câu 2 — Spinner mãi có thể do gì?

A. Network/query pending/timeout/backend.
B. Chỉ CSS.
C. Chỉ RSI.
D. Chỉ snapshot.

**Đáp án: A.**

**Giải thích đúng:** Cần inspect request state.

**Vì sao lựa chọn khác sai:** B/C/D quá hẹp.

### Câu 3 — Data cũ check gì?

A. Query key/cache và server timestamp/version.
B. Font.
C. Logo.
D. Airflow DAG syntax only.

**Đáp án: A.**

**Giải thích đúng:** Có thể stale client hoặc stale publication.

**Vì sao lựa chọn khác sai:** B/C/D không đủ.

### Câu 4 — ErrorState nên làm gì?

A. Hiển thị message + retry action.
B. Fill zero.
C. Hide.
D. Đổi symbol tự động.

**Đáp án: A.**

**Giải thích đúng:** Actionable UX.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Loading khác empty?

A. Loading chưa có response; empty đã response nhưng không có rows.
B. Giống nhau.
C. Empty là 500.
D. Loading là 404.

**Đáp án: A.**

**Giải thích đúng:** UI state semantics.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Chart sai nên làm gì?

A. Kiểm payload/session alignment/version trước.
B. Đổi màu.
C. Xóa chart.
D. Tắt quality.

**Đáp án: A.**

**Giải thích đúng:** Presentation có thể phản ánh input sai.

**Vì sao lựa chọn khác sai:** B/C/D che lỗi.

### Câu 7 — System quality row khác backend row thế nào?

A. Service online khác data verified.
B. Giống nhau.
C. Quality là CSS.
D. Backend row là model.

**Đáp án: A.**

**Giải thích đúng:** Health vs data quality.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Trace missing có nên fill?

A. Không; hiển thị missing/unavailable.
B. Có bằng close trước.
C. Có bằng median.
D. Có bằng LLM.

**Đáp án: A.**

**Giải thích đúng:** Read-only evidence.

**Vì sao lựa chọn khác sai:** B/C/D tạo dữ liệu.

### Câu 9 — Query key thiếu range gây gì?

A. Hiển thị rows cửa sổ cũ.
B. Tăng Sharpe.
C. Đổi port.
D. Commit Gold.

**Đáp án: A.**

**Giải thích đúng:** Cache identity sai.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Timeout message nên khác offline vì sao?

A. Request tới server nhưng chậm vs không có response.
B. Vì CSS.
C. Vì model.
D. Vì MinIO luôn.

**Đáp án: A.**

**Giải thích đúng:** Actionable diagnosis.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — React state khác server data thế nào?

A. State là client UI; server data cần API/source/version.
B. Giống nhau.
C. State là MySQL.
D. Server data là CSS.

**Đáp án: A.**

**Giải thích đúng:** Boundary rõ.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Status polling 15s có nghĩa giá tick realtime?

A. Không.
B. Có.
C. Chỉ nếu chart.
D. Chỉ nếu Vite.

**Đáp án: A.**

**Giải thích đúng:** Polling status không đổi batch semantics.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Frontend tự đổi 422 thành success có nên không?

A. Không; hiển thị validation/actionable error.
B. Có để UX đẹp.
C. Có nếu AAPL.
D. Có nếu retry.

**Đáp án: A.**

**Giải thích đúng:** Không che request contract failure.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Session Trace A/B hiển thị gì?

A. Fields/version A, B và delta.
B. Chạy repair.
C. Train model.
D. Đặt lệnh.

**Đáp án: A.**

**Giải thích đúng:** Comparison/read-only.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Frontend debug phải theo cả UI state, HTTP contract, server version và data quality.
B. Chỉ screenshot.
C. HTTP 200 đủ.
D. Cache luôn đúng.

**Đáp án: A.**

**Giải thích đúng:** End-to-end frontend correctness.

**Vì sao lựa chọn khác sai:** B/C/D sai.
