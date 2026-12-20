# 05 — Debug API và phản biện tổng hợp

> **Mục tiêu:** dùng một request thực tế để debug từ frontend đến database/storage, phân biệt lỗi route, validation, dependency, data freshness và database connectivity.

## 1. Tóm tắt 30 giây và bài toán thực tế

Khi người dùng nói “web báo API hoạt động nhưng giá cũ”, không bắt đầu bằng sửa UI. Lần theo: request URL/status/request id → route/schema → service → catalog/version → Gold/MinIO/MySQL → provider/session. Khi người dùng nói “422”, đọc `detail.loc/msg/type`; khi timeout, phân biệt server timeout với backend offline; khi 500, tìm request id trong server log.

```text
Browser Network
  → URL/method/status/request id
  → FastAPI route/schema
  → dependency/session
  → service/repository/storage
  → snapshot/version/timestamp
  → response envelope
```

## 2. Mental model và luồng debug

### 2.1. Decision tree

```mermaid
flowchart TD
    A["UI symptom"] --> B{"HTTP response?"}
    B -->|none| C["offline/CORS/proxy/timeout"]
    B -->|422| D["Pydantic detail loc/msg"]
    B -->|404| E["route/resource/snapshot scope"]
    B -->|500| F["request_id + server log"]
    B -->|200| G["timestamp/version/quality freshness"]
    C --> H["check client baseURL/network"]
    D --> H2["fix request contract"]
    E --> H3["trace router/service/catalog"]
    F --> H4["trace exception/dependency/DB"]
    G --> H5["trace Gold/MinIO/provider/session"]
```

### 2.2. Debug checklist một request

1. Ghi method, full URL, query/body, browser time.
2. Ghi HTTP status, response envelope, `X-Request-ID`, `Server-Timing`.
3. Xác định route trong `api_router` và endpoint decorator.
4. Kiểm Pydantic schema/Depends đã chạy chưa.
5. Kiểm service đọc nguồn nào: MySQL, Gold, Silver, catalog hoặc provider.
6. Kiểm `data_version`, snapshot/head, `last_updated`, session timestamp.
7. Kiểm React Query key/cache nếu response server đúng nhưng UI cũ.
8. Không xóa database/cache/storage để che lỗi trước khi giữ evidence.

### 2.3. Các triệu chứng phổ biến

| Triệu chứng | Nơi bắt đầu |
|---|---|
| 404 | Ghép app/router/endpoint prefix; proxy/baseURL. |
| 422 | `detail` validation; field/path/body. |
| 401/403 | owner/train token/permission dependency. |
| 500 | request id + server logs + exception handler. |
| 503/504 | DB/provider/worker timeout và retry semantics. |
| 200 nhưng stale | head/version/session/provider/quality, không chỉ client. |
| UI cũ sau response mới | React Query key/invalidation/state update. |

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Error handlers/middleware | [`backend/app/main.py`](../../backend/app/main.py) |
| Router | [`backend/app/api/v1/router.py`](../../backend/app/api/v1/router.py) |
| Client error mapping | [`frontend/src/api/client.ts`](../../frontend/src/api/client.ts) |
| Session trace API | [`backend/app/services/session_trace.py`](../../backend/app/services/session_trace.py) |
| Quality endpoints | [`backend/app/api/v1/endpoints/quality.py`](../../backend/app/api/v1/endpoints/quality.py) |
| Health endpoint | [`backend/app/api/v1/endpoints/health.py`](../../backend/app/api/v1/endpoints/health.py) |

### Pattern cần hiểu

- Error response giữ `request_id` để correlate.
- Frontend phân biệt `isTimeout` với `isBackendOffline`.
- `outsideSnapshot` biến domain 422 thành message người dùng hiểu.
- `Server-Timing` đo app duration, không gồm toàn bộ browser/network.
- Session Trace cho phép so A/B version và xem Bronze/Silver/Gold lineage.

## 4. Tư duy thiết kế và trade-off

### Vì sao debug từ boundary gần triệu chứng nhưng đi đến source?

UI là nơi thấy lỗi, nhưng source of truth có thể ở provider/storage/catalog. Đi từng boundary giúp không sửa symptom ở layer sai.

### Vì sao không trả lỗi nội bộ cho client?

Stack trace/path/credential có thể lộ thông tin; request id đủ để operator tìm log. Đổi lại user cần System Status/log operator khi lỗi phức tạp.

### Vì sao Session Trace quan trọng?

Giúp chuyển câu “giá sai” thành row/version/source/session/checksum cụ thể. Đổi lại trace đọc nhiều metadata và không tự sửa dữ liệu.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| API 200 nhưng cũ | Kiểm publication/freshness/session/cache. |
| 422 | Đọc `detail.loc/msg`, sửa request contract. |
| 500 | Dùng request id tìm server exception. |
| Timeout/offline | Timeout có request response path khác no-response offline. |
| Trace | Đọc lineage/version, không tạo giá. |
| Cache | Query key phải chứa mọi input response. |

**Câu hỏi gài:** “Nếu đổi UI để hiện giá mới hơn thì vấn đề đã giải quyết chưa?”

> Chưa. Nếu server/catalog/provider vẫn cũ, thay UI chỉ che vấn đề. Phải xác định phiên, version, quality và source trước khi thay presentation.

## 6. Quiz tự kiểm tra

### Câu 1 — Debug 404 bắt đầu ở đâu?

A. Ghép prefix/router/path/proxy.
B. Xóa MySQL.
C. Train model.
D. Đổi CSS.

**Đáp án: A.**

**Giải thích đúng:** 404 thường là route/resource boundary.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan đầu tiên.

### Câu 2 — Debug 422 đọc gì?

A. `detail.loc/msg/type`.
B. Gold checksum.
C. Airflow DAG.
D. React color.

**Đáp án: A.**

**Giải thích đúng:** Validation handler giữ field/error location.

**Vì sao lựa chọn khác sai:** B/C/D sai tầng.

### Câu 3 — 500 client nên làm gì?

A. Dùng request id tra server log.
B. Đoán giá.
C. Retry vô hạn.
D. Xóa cache.

**Đáp án: A.**

**Giải thích đúng:** Unhandled detail ở server log.

**Vì sao lựa chọn khác sai:** B/C/D che/nguy hiểm.

### Câu 4 — Timeout khác offline?

A. Timeout có request tới server nhưng chậm; offline thường không response.
B. Giống nhau.
C. Timeout là 422.
D. Offline là 200.

**Đáp án: A.**

**Giải thích đúng:** Frontend có hai helper phân loại.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — 200 nhưng `data_version` cũ nên làm gì?

A. Trace head/provider/session/quality/cache.
B. Đổi timestamp UI.
C. Bịa data.
D. Xóa Gold.

**Đáp án: A.**

**Giải thích đúng:** Availability khác freshness.

**Vì sao lựa chọn khác sai:** B/C/D sai/nguy hiểm.

### Câu 6 — `Server-Timing` đo gì?

A. Duration xử lý app.
B. Giá cổ phiếu.
C. Sharpe.
D. DB row count.

**Đáp án: A.**

**Giải thích đúng:** Middleware đo perf server-side.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Session Trace dùng để gì?

A. Nối phiên/row với Bronze/Silver/Gold/version/source.
B. Chạy forecast.
C. Sửa row.
D. Chọn CSS.

**Đáp án: A.**

**Giải thích đúng:** Read-only lineage observability.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Query cache stale xử lý ở đâu?

A. Kiểm query key/invalidation/staleTime.
B. Xóa DB.
C. Đổi API version.
D. Đổi model.

**Đáp án: A.**

**Giải thích đúng:** Client cache identity.

**Vì sao lựa chọn khác sai:** B/C/D không phải first fix.

### Câu 9 — HTTP 200 có chứng minh quality pass?

A. Không.
B. Có luôn.
C. Chỉ khi GZip.
D. Chỉ khi React.

**Đáp án: A.**

**Giải thích đúng:** Quality/catalog separate.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Error handler giữ stack trace ở đâu?

A. Server log.
B. Frontend response công khai.
C. Query key.
D. Browser title.

**Đáp án: A.**

**Giải thích đúng:** Security/diagnostics boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — 401/403 debug gì?

A. Identity/token/permission dependency.
B. Parquet month.
C. RSI.
D. UI chart.

**Đáp án: A.**

**Giải thích đúng:** Auth/authorization boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — 503 có thể liên quan gì?

A. Dependency/database/service unavailable.
B. Chỉ CSS.
C. Chỉ MA crossover.
D. Chỉ query key.

**Đáp án: A.**

**Giải thích đúng:** Resource/service availability.

**Vì sao lựa chọn khác sai:** B/C/D quá hẹp.

### Câu 13 — Khi nào đọc provider?

A. Khi storage/version/session không giải thích freshness hoặc cần external verification.
B. Trước mọi 422.
C. Khi CSS lỗi.
D. Khi user đổi theme.

**Đáp án: A.**

**Giải thích đúng:** Provider là source verification layer.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Debug an toàn không nên làm gì đầu tiên?

A. Xóa DB/cache/storage để hết triệu chứng.
B. Ghi request id/log/status.
C. Kiểm version/timestamp.
D. Đọc error detail.

**Đáp án: A.**

**Giải thích đúng:** Destructive shortcut mất evidence.

**Vì sao lựa chọn khác sai:** B/C/D là bước đúng.

### Câu 15 — Câu kết luận đúng?

A. Debug API là đi từ HTTP symptom qua route/validation/service tới data/version/source.
B. Chỉ nhìn browser.
C. Chỉ nhìn DB.
D. 200 là kết thúc.

**Đáp án: A.**

**Giải thích đúng:** End-to-end tracing.

**Vì sao lựa chọn khác sai:** B/C/D thiếu boundary.
