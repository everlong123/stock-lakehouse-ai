# 01 — Request lifecycle từ Frontend đến dữ liệu

> **Mục tiêu:** lần theo một request thật từ React/Axios qua FastAPI app/router/endpoint/service đến Gold, MySQL hoặc object storage rồi quay về response.

## 1. Tóm tắt 30 giây và bài toán thực tế

Một request không đi thẳng từ browser vào database. Frontend gửi HTTP tới API prefix `/api/v1`; FastAPI middleware gắn request id/timing, router chọn endpoint, endpoint validate input và inject service, service đọc kho/DB rồi trả payload. FastAPI serialize payload thành response envelope; frontend phân biệt loading/data/error.

```text
React page/hook
  → api module → Axios
  → /api/v1 router
  → endpoint + Depends/Pydantic
  → service/repository/storage
  → {success, data, message}
  → React Query/cache → component
```

## 2. Mental model và luồng dữ liệu

### 2.1. Sequence request lịch sử giá

```mermaid
sequenceDiagram
    actor U as User
    participant R as React
    participant X as Axios
    participant F as FastAPI
    participant RT as Router/Endpoint
    participant S as MarketService
    participant D as Gold/MinIO/MySQL

    U->>R: chọn AAPL/range
    R->>X: fetchStock(symbol, interval, start)
    X->>F: GET /api/v1/stocks/AAPL
    F->>F: middleware request_id/timing
    F->>RT: match router + validate
    RT->>S: Depends(get_market_service)
    S->>D: đọc rows/metadata
    D-->>S: frame + latest
    S-->>RT: payload
    RT-->>F: ok(payload)
    F-->>X: JSON envelope
    X-->>R: data/error
    R-->>U: table/chart/error
```

### 2.2. Các layer FastAPI

| Layer | Trách nhiệm |
|---|---|
| `main.py` | Tạo app, lifespan, middleware, exception handlers, include router. |
| `api/v1/router.py` | Gộp sub-router theo nhóm chức năng. |
| Endpoint | Khai báo HTTP method/path, Query/Body/Depends và gọi service. |
| Schema | Pydantic định nghĩa field/type/rule của input/output. |
| Service | Business logic, đọc Gold/MySQL/Provider hoặc chạy nghiệp vụ. |
| Repository/storage | CRUD SQL hoặc Parquet/MinIO operations. |

### 2.3. URL ghép từ prefix

```text
settings.api_prefix = /api/v1
api_router              = v1 aggregate
stocks.router.prefix    = /stocks
endpoint path           = /{symbol}
────────────────────────────────
GET /api/v1/stocks/AAPL
```

Một 404 có thể do sai bất kỳ prefix nào, proxy frontend hoặc route không được include.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| FastAPI app | [`backend/app/main.py`](../../backend/app/main.py) |
| Router aggregate | [`backend/app/api/v1/router.py`](../../backend/app/api/v1/router.py) |
| Stocks endpoint | [`backend/app/api/v1/endpoints/stocks.py`](../../backend/app/api/v1/endpoints/stocks.py) |
| Forecast endpoint | [`backend/app/api/v1/endpoints/forecasting.py`](../../backend/app/api/v1/endpoints/forecasting.py) |
| Dependencies | [`backend/app/api/dependencies.py`](../../backend/app/api/dependencies.py) |
| Market service | [`backend/app/services/market_service.py`](../../backend/app/services/market_service.py) |
| Common envelope | [`backend/app/schemas/common.py`](../../backend/app/schemas/common.py) |
| Frontend client | [`frontend/src/api/client.ts`](../../frontend/src/api/client.ts) |

### Pattern cần hiểu

- `@router.get(...)` đăng ký route; `APIRouter(prefix=...)` thêm URL prefix.
- `Depends(...)` inject service/session, không phải frontend cache.
- Endpoint nên mỏng; service giữ nghiệp vụ.
- Middleware thêm `X-Request-ID` và `Server-Timing` để debug.
- `GZipMiddleware` nén response lớn, không thay đổi data semantics.

## 4. Tư duy thiết kế và trade-off

### Vì sao có service layer?

Tách HTTP concerns khỏi business logic giúp cùng một service dùng được từ endpoint, script, Agent hoặc batch. Đổi lại phải lần qua nhiều file khi debug.

### Vì sao frontend không query DB trực tiếp?

Backend giữ credential, validation, snapshot/version và contract. Thêm HTTP hop nhưng tránh logic/security bị nhân bản ở client.

### Khi nào route layer chưa đủ?

Cần auth/authorization chặt, streaming realtime, API version negotiation hoặc response lớn/async job thì phải mở rộng contract; không nhồi logic vào component/endpoint.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| 404 | Kiểm prefix, router include, proxy và path. |
| 422 | Request không đạt validation; handler có thể chưa chạy. |
| 200 nhưng data cũ | Kiểm timestamp/version/quality, không chỉ HTTP. |
| Endpoint chậm | Xem service/storage/DB và `Server-Timing`. |
| Request id | Nối browser error với server log. |

**Câu hỏi gài:** “FastAPI có tự đọc MinIO khi route match không?”

> Không. Route chỉ nhận request và gọi dependency/service; service/reader mới quyết định đọc Gold/Silver/MinIO/MySQL theo publication context.

## 6. Quiz tự kiểm tra

### Câu 1 — Request bắt đầu ở đâu?

A. React/API client.
B. MySQL.
C. Airflow.
D. MinIO.

**Đáp án: A.**

**Giải thích đúng:** User action tạo HTTP request từ frontend.

**Vì sao lựa chọn khác sai:** B/C/D không phải client request origin.

### Câu 2 — `api_router` làm gì?

A. Gộp sub-router.
B. Đọc Parquet.
C. Cache React.
D. Train model.

**Đáp án: A.**

**Giải thích đúng:** Router aggregate nhóm endpoint.

**Vì sao lựa chọn khác sai:** B/C/D sai layer.

### Câu 3 — `Depends` dùng để gì?

A. Inject service/session.
B. Tạo chart.
C. Tính Sharpe.
D. Nén response.

**Đáp án: A.**

**Giải thích đúng:** FastAPI dependency injection.

**Vì sao lựa chọn khác sai:** B/C/D khác trách nhiệm.

### Câu 4 — Service layer nên chứa gì?

A. Business logic/read orchestration.
B. CSS.
C. Browser localStorage.
D. Airflow DAG syntax.

**Đáp án: A.**

**Giải thích đúng:** Endpoint chỉ wiring boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai layer.

### Câu 5 — Request ID giúp gì?

A. Tra log đúng request.
B. Chọn ticker.
C. Tạo DB schema.
D. Tăng MAE.

**Đáp án: A.**

**Giải thích đúng:** Middleware gắn request ID vào response/log.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — URL `/api/v1/stocks/AAPL` ghép từ gì?

A. App prefix + router prefix + path.
B. Chỉ React route.
C. MySQL table.
D. MinIO bucket.

**Đáp án: A.**

**Giải thích đúng:** Nhiều lớp prefix.

**Vì sao lựa chọn khác sai:** B/C/D không routing HTTP.

### Câu 7 — HTTP 200 chứng minh gì?

A. Request xử lý thành công ở HTTP/application.
B. Giá mới/đúng tuyệt đối.
C. Model tốt.
D. Snapshot mới.

**Đáp án: A.**

**Giải thích đúng:** Cần kiểm freshness/quality/version riêng.

**Vì sao lựa chọn khác sai:** B/C/D vượt bằng chứng.

### Câu 8 — Vì sao không cho frontend gọi DB?

A. Giữ credential/business/publication boundary.
B. Vì React không có HTTP.
C. Vì MySQL không có table.
D. Vì FastAPI cấm.

**Đáp án: A.**

**Giải thích đúng:** Security/consistency.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Middleware xử lý gì?

A. Request lifecycle/timing/error headers.
B. Tạo strategy.
C. Dựng Gold.
D. Chọn provider.

**Đáp án: A.**

**Giải thích đúng:** Middleware bao quanh HTTP request.

**Vì sao lựa chọn khác sai:** B/C/D thuộc module khác.

### Câu 10 — 422 thường là gì?

A. Validation failure.
B. MySQL success.
C. Airflow retry.
D. CSS error.

**Đáp án: A.**

**Giải thích đúng:** FastAPI/Pydantic từ chối input.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — GZip thay đổi gì?

A. Kích thước truyền, không đổi data semantics.
B. Snapshot version.
C. Model.
D. Currency.

**Đáp án: A.**

**Giải thích đúng:** Compression middleware.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Service có thể được gọi từ đâu?

A. Endpoint/script/Agent/batch tùy wiring.
B. Chỉ CSS.
C. Chỉ Browser.
D. Chỉ MySQL.

**Đáp án: A.**

**Giải thích đúng:** Tách khỏi HTTP boundary.

**Vì sao lựa chọn khác sai:** B/C/D hạn chế sai.

### Câu 13 — Debug 500 nên xem gì?

A. Request ID và server logs/exception boundary.
B. Chỉ chart.
C. Chỉ URL frontend.
D. Xóa DB.

**Đáp án: A.**

**Giải thích đúng:** Unhandled handler trả message chung, chi tiết nằm log.

**Vì sao lựa chọn khác sai:** B/C/D không an toàn/đủ.

### Câu 14 — Envelope thành công gồm gì?

A. `success`, `data`, `message`.
B. Chỉ `data`.
C. SQL row.
D. CSS.

**Đáp án: A.**

**Giải thích đúng:** `ok()` tạo standard envelope.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Luồng đúng nhất?

A. React→Axios→middleware/router→endpoint→service→data→envelope→React.
B. React→MySQL trực tiếp.
C. Airflow→CSS.
D. LLM→database không validate.

**Đáp án: A.**

**Giải thích đúng:** Đây là request lifecycle thực tế.

**Vì sao lựa chọn khác sai:** B/C/D phá boundary.

## Ghi nhớ trước khi thuyết trình

> “Một request đi từ React/Axios qua API prefix/router/endpoint, được validate và inject service, rồi service đọc dữ liệu. FastAPI trả envelope hoặc error envelope; request id và Server-Timing giúp debug. HTTP 200 chỉ là availability, không phải bằng chứng dữ liệu mới/đúng.”
