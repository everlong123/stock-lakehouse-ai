# 02 — API client, React Query và state

> **Mục tiêu:** hiểu Axios base URL/envelope/error, React Query key/cache/retry và state loading/data/error.

## 1. Tóm tắt 30 giây và bài toán thực tế

`frontend/src/api/client.ts` tạo Axios instance với base URL từ `VITE_API_BASE_URL` hoặc `/api/v1`, timeout 90s và `ApiEnvelope<T>`. API modules gọi endpoint typed; hooks dùng TanStack Query để quản lý loading/error/cache/retry. Query key phải chứa mọi input ảnh hưởng response, ví dụ symbol/interval/start.

## 2. Mental model và luồng dữ liệu

```text
Page state (symbol/range)
  → hook useQuery(queryKey, queryFn)
  → API module
  → Axios baseURL + path
  → response envelope
  → data/error/cache
  → component render
```

### Query states

- `isPending/isLoading`: chưa có data.
- `isFetching`: đang refresh nhưng có thể đã có data.
- `data`: response `data.data` sau unwrap API module.
- `isError/error`: timeout/offline/server/validation/domain error.
- `retry`: policy thử lại, không sửa nguyên nhân dữ liệu.

### Query key

```ts
["stocks", symbol, interval, start ?? "all"]
["latest", symbol]
["published-forecasts", symbol]
["system-status"]
```

Thiếu `start` làm range mới dùng cache rows cũ; thiếu symbol làm mã mới dùng data mã trước.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Axios/envelope/errors | [`frontend/src/api/client.ts`](../../frontend/src/api/client.ts) |
| Stock API | [`frontend/src/api/stocks.ts`](../../frontend/src/api/stocks.ts) |
| Forecast API | [`frontend/src/api/forecasting.ts`](../../frontend/src/api/forecasting.ts) |
| Hook | [`frontend/src/hooks/useStocks.ts`](../../frontend/src/hooks/useStocks.ts) |
| Market context | [`frontend/src/hooks/useMarket.tsx`](../../frontend/src/hooks/useMarket.tsx) |
| Query pages | [`frontend/src/pages/MarketData.tsx`](../../frontend/src/pages/MarketData.tsx), [`Forecasting.tsx`](../../frontend/src/pages/Forecasting.tsx) |

### Pattern cần hiểu

- `api.create({baseURL, timeout})` dùng chung cho modules.
- API module unwrap `data.data` và expose typed domain object.
- `ApiEnvelope<T>` mô tả compile-time shape, không runtime schema validation.
- `errorMessage()` phân biệt timeout/offline/server/422/outside snapshot.
- `useQuery` key/queryFn/retry/staleTime/refetchInterval là state policy.

## 4. Tư duy thiết kế và trade-off

### Vì sao API module riêng hook riêng?

API module biết URL/type; hook biết cache/lifecycle; page biết UI state. Tách trách nhiệm dễ reuse nhưng phải lần nhiều file.

### Vì sao timeout client 90s?

Backend có deadline rõ hơn; client để server message thắng trước generic abort. Đổi lại request nặng giữ UI lâu, nên endpoints/report phải cân nhắc async/precomputed.

### Vì sao React Query?

Cache/loading/retry/invalidation chuẩn hóa, tránh tự viết fetch state ở mọi page. Đổi lại cache key/invalidation sai có thể hiển thị data cũ.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Timeout | Request chậm, khác offline/no response. |
| Offline | Không có response, kiểm server/proxy/network. |
| Query key thiếu range | Cache rows cũ. |
| Retry | Chỉ lặp request, không sửa data. |
| Envelope | API module unwrap `data.data`; không lấy response raw nhầm. |
| Refetch interval | System status 15s, không phải mọi page realtime market. |

**Câu hỏi gài:** “React Query cache có phải source of truth không?”

> Không. Nó chỉ cache response HTTP; source truth là backend/publication data. Cache key và stale policy phải phản ánh version/range semantics.

## 6. Quiz tự kiểm tra

### Câu 1 — Base URL mặc định là gì?

A. `VITE_API_BASE_URL` hoặc `/api/v1`.
B. MySQL URL.
C. MinIO bucket.
D. Airflow port.

**Đáp án: A.**

**Giải thích đúng:** Axios client config.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 2 — Query key dùng để gì?

A. Identity cache/query.
B. API secret.
C. SQL transaction.
D. Chart color.

**Đáp án: A.**

**Giải thích đúng:** Key phân biệt response inputs.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Vì sao `start` cần trong key?

A. Response window phụ thuộc start.
B. Để đổi route.
C. Để auth.
D. Để gzip.

**Đáp án: A.**

**Giải thích đúng:** Thiếu sẽ cache sai range.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — `retry: 1` nghĩa gì?

A. Thử lại một lần theo client policy.
B. Sửa Gold.
C. Commit snapshot.
D. Chạy hai model.

**Đáp án: A.**

**Giải thích đúng:** Retry không chữa nguyên nhân.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Axios timeout khác offline?

A. Timeout có request chậm; offline thường không response.
B. Giống nhau.
C. Timeout là 422.
D. Offline là 200.

**Đáp án: A.**

**Giải thích đúng:** Client error mapping.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — `ApiEnvelope<T>` là runtime validator?

A. Không, TypeScript compile-time type.
B. Có luôn.
C. Chỉ MySQL.
D. Chỉ React Router.

**Đáp án: A.**

**Giải thích đúng:** JSON runtime cần contract/test nếu rủi ro.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — `staleTime` ảnh hưởng gì?

A. Khi cache được coi là fresh.
B. API status code.
C. Model horizon.
D. DB commit.

**Đáp án: A.**

**Giải thích đúng:** Query freshness policy.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — `refetchInterval: 15000` ở SystemStatus nghĩa gì?

A. Refetch khoảng 15 giây.
B. Timeout 15ms.
C. 15 forecast points.
D. 15 rows.

**Đáp án: A.**

**Giải thích đúng:** Periodic query refresh.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — API module nên trả gì cho page?

A. Domain data đã unwrap/type.
B. Axios config secret.
C. Raw DB session.
D. Docker volume.

**Đáp án: A.**

**Giải thích đúng:** Giữ page khỏi biết envelope details.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Nếu đổi symbol nhưng data cũ?

A. Kiểm query key có symbol và state/context update.
B. Xóa MySQL.
C. Đổi CSS.
D. Restart Airflow.

**Đáp án: A.**

**Giải thích đúng:** Client cache identity/state.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Loading khác fetching?

A. Pending ban đầu khác refresh khi đã có data.
B. Giống nhau luôn.
C. Loading là HTTP 500.
D. Fetching là database.

**Đáp án: A.**

**Giải thích đúng:** UI có thể giữ data khi background fetch.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — ErrorMessage xử lý 422 thế nào?

A. Trích detail array thành message hữu ích.
B. Đổi thành giá zero.
C. Retry vô hạn.
D. Bỏ error.

**Đáp án: A.**

**Giải thích đúng:** UX validation.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Cache có làm Gold mới hơn không?

A. Không.
B. Có luôn.
C. Chỉ khi gzip.
D. Chỉ khi router.

**Đáp án: A.**

**Giải thích đúng:** Cache chỉ tái dùng response.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Query key thiếu snapshot/version có rủi ro gì?

A. Có thể hiển thị response của publication trước.
B. Tăng LSTM accuracy.
C. Đổi MySQL port.
D. Xóa route.

**Đáp án: A.**

**Giải thích đúng:** Cache identity không đủ.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. API client + Query quản lý transport/cache/state; backend vẫn là source truth.
B. Cache là database.
C. Retry sửa dữ liệu.
D. TypeScript đảm bảo JSON server.

**Đáp án: A.**

**Giải thích đúng:** Frontend contract boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.
