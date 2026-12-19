# 02 — Frontend React và Backend FastAPI

> **Mục tiêu:** sau khi đọc file này, người mới có thể lần theo một thao tác từ trình duyệt qua React, Axios/TanStack Query, FastAPI router, endpoint, service và kho dữ liệu; đồng thời phân biệt lỗi ở UI, HTTP, validation, nghiệp vụ và dữ liệu.
>
> **Luồng trung tâm:** tải lịch sử giá của một mã qua `GET /api/v1/stocks/{symbol}`. Các endpoint khác dùng cùng ranh giới tổng quát, nhưng có thể có schema, service và cách trả kết quả khác.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Frontend React là lớp tương tác và hiển thị. Nó giữ lựa chọn như mã, khoảng thời gian và kiểu biểu đồ; gọi API qua Axios; dùng TanStack Query để tải, cache và phản ánh trạng thái loading/error/data. Backend FastAPI là cổng HTTP: khởi tạo ứng dụng, gắn router, nhận tham số, xác thực request, gọi service và trả response theo contract. Backend mới là nơi đọc Gold/MinIO, MySQL hoặc chạy nghiệp vụ; frontend không truy cập trực tiếp các kho đó.

```text
Người dùng
   ↓ click / chọn mã / đổi khoảng thời gian
React page → hook → api module → Axios
   ↓ HTTP GET /api/v1/stocks/{symbol}?interval=1d&start=...
FastAPI app → api_router → stocks endpoint → MarketService
   ↓
Gold/Silver/Bronze hoặc nguồn dữ liệu đã lưu
   ↓
ApiEnvelope { success, data, message }
   ↓
Axios → TanStack Query → React state → bảng / biểu đồ / lỗi
```

### Bài toán thực tế

Khi người dùng đổi từ “3 tháng” sang “1 năm”, frontend phải gửi đúng khoảng thời gian. Backend phải đọc đúng các partition cần thiết, không trả nhầm dữ liệu của mã trước. Khi backend trả `422`, người dùng cần biết trường nào sai; khi backend timeout, màn hình phải phân biệt timeout với backend offline; khi symbol hợp lệ trong danh mục nhưng chưa có trong snapshot Gold, thông báo phải nói đúng phạm vi dữ liệu.

Vì vậy, frontend/backend không chỉ là “một bên vẽ, một bên trả JSON”. Hai bên có **hợp đồng dữ liệu**:

- URL, HTTP method và query/path parameters.
- Hình dạng response và envelope thành công.
- Hình dạng lỗi, status code và thông báo có thể hành động.
- Quy tắc cache và yếu tố nào làm response thay đổi.
- Ranh giới bảo mật, truy cập kho và logic nghiệp vụ.

## 2. Mental model và luồng dữ liệu

### 2.1. Hai chiều của một request

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant P as React Page
    participant H as React Hook
    participant C as Axios API client
    participant F as FastAPI
    participant R as Router/Endpoint
    participant S as Service
    participant D as Gold/MinIO/MySQL

    U->>P: Chọn symbol và khoảng thời gian
    P->>H: useStocks(symbol, interval, start)
    H->>C: fetchStock(...)
    C->>F: GET /api/v1/stocks/{symbol}
    F->>R: Match router + validate params
    R->>S: MarketService đọc dữ liệu
    S->>D: Đọc partition/lịch sử
    D-->>S: Rows + latest + metadata
    S-->>R: Payload nghiệp vụ
    R-->>F: ok(payload)
    F-->>C: JSON envelope hoặc HTTP error
    C-->>H: data / error
    H-->>P: loading, data, error
    P-->>U: Chart, table hoặc thông báo
```

**Cách đọc:** mũi tên đi xuống là request và lời gọi; mũi tên đi lên là dữ liệu hoặc lỗi. React không biết MinIO đọc partition nào. Service không nên biết component nào đang hiển thị kết quả. Contract ở HTTP là ranh giới nối hai phía.

### 2.2. Bước đọc/ghi của luồng lịch sử giá

| Bước | Thành phần | Đọc | Ghi/cập nhật | Điều cần kiểm chứng |
|---|---|---|---|---|
| 1 | `MarketData.tsx` | state mã, range, interval | State khi người dùng đổi control | Có gửi đúng lựa chọn hiện tại không? |
| 2 | `useStocks` | symbol, interval, `start` | Query state/cache | `queryKey` có chứa mọi yếu tố ảnh hưởng response không? |
| 3 | `fetchStock` | tham số TypeScript | HTTP request qua Axios | Path và query có khớp endpoint không? |
| 4 | FastAPI router | URL đã mount | Chọn endpoint | Có đúng prefix `/api/v1` và nhóm `/stocks` không? |
| 5 | `stocks.py` | path/query và dependency service | Payload `ok(...)` | Validation, status code và service call có đúng không? |
| 6 | `MarketService` | storage/lakehouse | Không nhất thiết ghi | Đọc đúng layer, symbol, interval và range không? |
| 7 | Axios/Query | response envelope | Cache và trạng thái component | Lỗi được phân loại đúng không? |
| 8 | Component | `query.data` | Bảng/chart render | Có phân biệt loading, empty, error và dữ liệu thật không? |

### 2.3. Luồng từ mã nguồn đến URL

Backend khởi tạo `FastAPI`, sau đó gọi `app.include_router(api_router, prefix=settings.api_prefix)`. `api_router` gom các router tính năng; router stocks khai báo prefix `/stocks`; endpoint khai báo thêm path như `/symbols`, `/tape` hoặc `/{symbol}`. Vì vậy URL hoàn chỉnh được ghép từ nhiều tầng:

```text
settings.api_prefix      = /api/v1       [giá trị cấu hình cần đối chiếu khi đổi môi trường]
api_router               = router v1
stocks.router.prefix     = /stocks
endpoint                 = /{symbol}
──────────────────────────────────────
GET /api/v1/stocks/AAPL
```

Frontend mặc định dùng `baseURL = import.meta.env.VITE_API_BASE_URL || "/api/v1"`, rồi API module chỉ cần gọi `/stocks/AAPL`. Trong dev, Vite proxy có thể chuyển `/api/v1` đến backend; trong triển khai nginx có reverse proxy tương ứng. Proxy và base URL phải được xem cùng nhau khi debug lỗi “đúng URL trên code nhưng 404 trên trình duyệt”.

### 2.4. Dữ liệu thành công và dữ liệu lỗi

Response thành công có contract tổng quát:

```json
{
  "success": true,
  "data": {
    "rows": [],
    "latest": {},
    "count": 0,
    "last_updated": "...",
    "data_source": "...",
    "currency": "..."
  },
  "message": null
}
```

`ApiEnvelope<T>` ở frontend mô tả `success`, `data`, `message`; `T` thay đổi theo endpoint. Backend dùng helper `ok(...)` để bọc kết quả. Không nên lấy `response` trực tiếp làm dữ liệu màn hình nếu response còn có envelope.

Với lỗi, `main.py` đăng ký các exception handler và trả envelope lỗi có message, code, request id và detail. Một vài loại quan trọng:

| Tình huống | HTTP thường gặp | Ý nghĩa |
|---|---:|---|
| Tham số không hợp lệ theo Pydantic/FastAPI | 422 | Request không đạt contract; không phải lỗi mạng. |
| Tài nguyên/phiên không có | 404 hoặc domain status tương ứng | Backend đã nhận request nhưng không tìm thấy dữ liệu phù hợp. |
| Lỗi domain | Status do `StockLakehouseError` cung cấp | Quy tắc nghiệp vụ hoặc kho dữ liệu báo lỗi. |
| Server xử lý quá lâu | 504 ở đường xử lý liên quan | Request đã tới server nhưng vượt deadline. |
| Không có phản hồi HTTP | Không có `error.response` | Có thể backend offline, proxy lỗi hoặc kết nối bị ngắt. |

Frontend `errorMessage` ưu tiên timeout, offline, lỗi snapshot, message server và chi tiết validation. Đây là ví dụ contract tốt: backend giữ thông tin chẩn đoán; frontend chuyển nó thành thông báo người dùng hiểu được mà không tự bịa nguyên nhân.

### 2.5. Cache không phải nguồn dữ liệu mới

`useStocks` dùng query key:

```text
["stocks", symbol, interval, start ?? "all"]
```

Khoá này đúng vì response phụ thuộc vào cả mã, khung nến và mốc bắt đầu. Nếu bỏ `start`, người dùng đổi khoảng thời gian nhưng Query có thể trả rows của khoảng cũ. Cache chỉ tái sử dụng response đã nhận; nó không làm Gold mới hơn và không thay thế kiểm tra `last_updated`/timestamp.

Trang `MarketData` dùng `latest.timestamp` làm anchor để tính lại `startDate`. Vì request đầu có thể dùng mốc gần hiện tại, request sau mới dùng mốc phiên mới nhất backend trả về. Đây là hai request hợp lệ cho hai bước xác định cửa sổ, không phải “frontend tự tạo giá”.

### 2.6. Luồng chat khác luồng JSON thông thường

Chat Agent có thể dùng `fetch` để đọc response theo dòng từ `POST /api/v1/agent/chat/stream`, thay vì chờ một JSON duy nhất. Mental model vẫn giữ nguyên:

```text
ChatBox → api/agent.ts → agent endpoint → agent_service
                                    → memory / tool registry / tool
                                    ← chunk stream / error
       ← ChatMessage cập nhật dần
```

Streaming thay đổi cách đọc response và trạng thái UI, không thay đổi nguyên tắc: dữ liệu giá phải đến từ tool/backend; câu chữ cuối cùng của Agent không phải nguồn sự thật độc lập.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Backend: từ app đến service

| Tầng | Vị trí đã đối chiếu | Trách nhiệm |
|---|---|---|
| App entrypoint | [`backend/app/main.py`](../backend/app/main.py) | Tạo app, lifespan, middleware, exception handler, include router. |
| Router aggregate | [`backend/app/api/v1/router.py`](../backend/app/api/v1/router.py) | Gộp các sub-router của v1. |
| Endpoint stocks | [`backend/app/api/v1/endpoints/stocks.py`](../backend/app/api/v1/endpoints/stocks.py) | Khai báo route `/stocks/*`, nhận Query/Depends và gọi service. |
| Endpoint khác | [`backend/app/api/v1/endpoints/`](../backend/app/api/v1/endpoints/) | Nhóm health, dashboard, forecast, backtest, agent, quality và pipeline. |
| Dependency | [`backend/app/api/dependencies.py`](../backend/app/api/dependencies.py) | Cung cấp dependency, ví dụ `MarketService`. |
| Schema | [`backend/app/schemas/stock.py`](../backend/app/schemas/stock.py) | Mô tả kiểu dữ liệu request/response liên quan stock. |
| Service | [`backend/app/services/market_service.py`](../backend/app/services/market_service.py) | Logic đọc và tổng hợp dữ liệu thị trường. |
| Storage | [`backend/app/lakehouse/storage_factory.py`](../backend/app/lakehouse/storage_factory.py) | Chọn backend lưu trữ cho service/layer. |

### 3.2. Frontend: từ route đến API

| Tầng | Vị trí đã đối chiếu | Trách nhiệm |
|---|---|---|
| App shell | [`frontend/src/App.tsx`](../frontend/src/App.tsx) | Nối URL frontend với page/layout. |
| API client | [`frontend/src/api/client.ts`](../frontend/src/api/client.ts) | Axios instance, envelope type, phân loại lỗi. |
| API module | [`frontend/src/api/stocks.ts`](../frontend/src/api/stocks.ts) | Hàm typed gọi `/stocks/*`; không chứa JSX. |
| Hook | [`frontend/src/hooks/useStocks.ts`](../frontend/src/hooks/useStocks.ts) | Nối `useQuery` với API module và query key. |
| Page | [`frontend/src/pages/MarketData.tsx`](../frontend/src/pages/MarketData.tsx) | Giữ UI state, điều khiển query, render chart/table. |
| Component | [`frontend/src/components/`](../frontend/src/components/) | Các phần dùng lại như chart, table, loading và error state. |
| Type/utility | [`frontend/src/types/`](../frontend/src/types/), [`frontend/src/utils/`](../frontend/src/utils/) | Hình dạng dữ liệu và format phía trình duyệt. |
| Dev/build routing | [`frontend/vite.config.ts`](../frontend/vite.config.ts), [`frontend/nginx.conf`](../frontend/nginx.conf) | Proxy dev hoặc reverse proxy khi deploy; cần đối chiếu config môi trường thực tế. |

### 3.3. Pattern cú pháp cần hiểu

#### a. Decorator route

```python
@router.get("/symbols")
def get_symbols() -> dict:
    return ok(payload)
```

`@router.get` đăng ký URL và HTTP method; hàm bên dưới là handler. `return` ở đây là response nghiệp vụ, còn FastAPI chịu trách nhiệm serialize. Khi thấy decorator, đọc cả `router = APIRouter(prefix=...)` và `app.include_router(..., prefix=...)` để ghép URL đầy đủ.

#### b. Dependency injection

```python
def get_tape(service: MarketService = Depends(get_market_service)) -> dict:
    return service.get_latest(...)
```

`Depends` nói với FastAPI cách cung cấp dependency cho handler. Endpoint không tự `MarketService()` ở mọi nơi; điều này giúp wiring và kiểm thử rõ hơn. Không được suy ra rằng dependency luôn là singleton hoặc transaction; phải đọc implementation của dependency.

#### c. Pydantic model và validation

```python
class PipelineRunRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)
    interval: str = "1d"
```

Model mô tả contract đầu vào. FastAPI đọc path/query/body rồi validation trước khi gọi handler. Lỗi validation có thể xảy ra trước logic service, nên khi debug 422 cần xem `loc`, `msg`, `type` chứ không chỉ nhìn service.

#### d. Generic TypeScript envelope

```ts
const { data } = await api.get<ApiEnvelope<LatestQuote>>(`/stocks/${symbol}/latest`);
return data.data;
```

`ApiEnvelope<LatestQuote>` nói rằng `data.data` là `LatestQuote`; generic giúp TypeScript kiểm tra cách dùng response. Nó không validate JSON runtime một cách tự động. Nếu backend đổi shape mà không cập nhật contract/test, compile frontend chưa chắc phát hiện dữ liệu server sai.

#### e. React Query key và query function

```ts
return useQuery({
  queryKey: ["stocks", symbol, interval, start ?? "all"],
  queryFn: () => fetchStock(symbol, interval, start),
  retry: 1,
});
```

`queryKey` định danh input của response; `queryFn` thực hiện request; Query quản lý loading/error/cache/retry. Mọi giá trị làm thay đổi response cần xuất hiện trong key. `retry: 1` không có nghĩa lỗi nghiệp vụ sẽ được sửa; nó chỉ thử lại theo chính sách Query.

#### f. `Depends` khác `useQuery`

- `Depends` là dependency injection ở server/request lifecycle.
- `useQuery` là quản lý truy vấn và cache ở client.

Cùng có chữ “query” trong ngữ cảnh rộng nhưng chúng giải quyết hai vấn đề khác nhau. Nhầm hai khái niệm này khiến người mới tưởng frontend cache có thể thay backend service hoặc ngược lại.

### 3.4. Cách lần theo một tính năng mới

Dùng thứ tự sau thay vì tìm ngẫu nhiên:

1. Tìm page hoặc component nơi người dùng thao tác.
2. Tìm hàm trong `frontend/src/api/` được gọi.
3. Kiểm tra query key/hook nếu request có cache.
4. Ghép `baseURL` với path để có URL đầy đủ.
5. Tìm `router` và decorator tương ứng ở `backend/app/api/v1/endpoints/`.
6. Đọc schema/query/dependency của handler.
7. Đi theo service mà handler gọi.
8. Xác định nguồn cuối: Gold/MinIO, MySQL hay phép tính trong backend.
9. Đọc nhánh error và response envelope ở cả hai phía.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao frontend không đọc trực tiếp kho dữ liệu?

FastAPI giữ các trách nhiệm mà trình duyệt không nên giữ:

- xác thực và giới hạn input ở boundary;
- che giấu credential và cấu trúc MinIO/MySQL;
- áp dụng quy tắc symbol, session, snapshot và version;
- kết hợp nhiều nguồn thành response ổn định;
- chuẩn hóa status/error/request id;
- kiểm soát việc nào được phép chạy và việc nào chỉ nên đọc.

**Đánh đổi:** thêm một hop HTTP và thêm code contract. Nhưng đổi lại, logic không bị nhân bản ở nhiều client và storage không bị lộ ra browser.

### 4.2. Vì sao tách API module, hook và page?

- API module biết URL/parameters/response type.
- Hook biết lifecycle, cache và retry.
- Page biết state trình bày và layout.
- Component biết cách vẽ một phần UI.

Tách như vậy giúp đổi endpoint không cần viết lại chart, và nhiều page có thể dùng chung query. **Đánh đổi:** phải lần qua nhiều file để hiểu một tính năng; nếu tách quá mức cho logic dùng một lần, code trở nên khó theo dõi. Ranh giới nên dựa trên trách nhiệm thực tế, không phải tạo abstraction chỉ để có thêm file.

### 4.3. Vì sao tính thống kê ở backend?

Lịch sử đầy đủ nằm ở lakehouse. Backend tính volatility, drawdown và thống kê trên đúng cửa sổ dữ liệu rồi trả payload nhỏ hơn. Điều này giữ định nghĩa tính toán ở một nơi và tránh tải toàn bộ lịch sử xuống browser.

**Đánh đổi:** backend chịu CPU/latency; cần cache hoặc giới hạn input nếu phép tính nặng. Frontend không thể tự tái tạo kết quả nếu chỉ có một phần rows, nên contract phải trả đủ metadata cần hiển thị.

### 4.4. Vì sao cửa sổ thời gian nằm trong query key?

Server áp dụng window trước khi đọc partition. Cùng symbol nhưng `start` khác nhau là hai response khác nhau. Đưa `start` vào key tránh hiển thị dữ liệu cũ sau khi đổi range.

**Đánh đổi:** mỗi cửa sổ có thể tạo cache entry riêng và có request mới. Đây là cái giá đúng để không đánh tráo dữ liệu. Có thể tối ưu stale time/prefetch sau khi đo, nhưng không được bỏ biến đầu vào khỏi key.

### 4.5. Khi nào thiết kế này không còn phù hợp?

Cần đánh giá lại nếu:

- frontend cần cập nhật liên tục từng event thay vì request/response hoặc stream hiện có;
- nhiều client cần schema versioning và backward compatibility phức tạp;
- response lớn đến mức HTTP JSON không còn phù hợp;
- endpoint đồng thời bắt đầu job nặng và làm nghẽn request interactive;
- cần authentication/authorization thực sự nhưng chỉ đang dựa vào CORS hoặc JWT helper dự phòng;
- có nhiều frontend/client khiến contract cần OpenAPI-generated SDK và runtime validation;
- cần subscription realtime với backpressure, reconnect và thứ tự sự kiện.

Không giải quyết các vấn đề này bằng cách đưa thêm logic vào page hoặc cho frontend truy cập database trực tiếp.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Triệu chứng | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| Sai prefix | 404 dù endpoint tồn tại | Ghép `api_prefix` + router prefix + path; kiểm tra Vite/nginx proxy | “URL đầy đủ được tạo từ nhiều prefix; phải kiểm tra cả client và server.” |
| Query key thiếu input | Đổi range nhưng rows cũ | So key với mọi tham số của `queryFn` | “Cache key không mô tả đủ input nên client tái dùng response sai.” |
| Response shape đổi | `data.data` hoặc field undefined | So `ApiEnvelope<T>` với response thật/OpenAPI | “TypeScript generic không tự validate JSON runtime; contract/test phải cập nhật cùng nhau.” |
| 422 khó hiểu | Form chỉ báo request failed | Đọc `detail` array và `loc/msg`; kiểm tra `validationDetail` | “Lỗi validation xảy ra ở boundary trước service; cần hiển thị field/rule sai.” |
| Timeout bị báo offline | Người dùng tưởng backend chết | Phân biệt `error.response` và mã timeout | “Request đã tới server nhưng quá lâu; timeout khác không kết nối được.” |
| Backend trả 200 nhưng dữ liệu cũ | Trang có dữ liệu nhưng sai độ mới | Kiểm tra `timestamp`, `last_updated`, run và snapshot | “HTTP success không chứng minh freshness/correctness.” |
| Frontend lọc sai | Thiếu mã hoặc phân trang sai | So `count`, `rows`, filter và state | “Tách số mã danh mục, số mã có dữ liệu và số dòng hiển thị.” |
| Nhiều request do state | Browser gọi lại liên tục | Xem dependency/effect/query key | “Phải xác định request nào do state thay đổi, request nào do retry/cache miss.” |
| Endpoint làm việc nặng | UI chậm hoặc request timeout | Đọc service và log duration | “Request interactive không nên vô tình trở thành batch job.” |
| CORS/proxy sai | Browser chặn nhưng curl vẫn được | Kiểm tra origin, proxy và network request | “CORS là chính sách browser; 200 từ curl chưa chứng minh browser được phép.” |
| Stream bị cắt | Chat dừng giữa câu | Kiểm tra stream endpoint, proxy timeout và client reader | “Streaming có lifecycle riêng; phải kiểm tra chunk, disconnect và deadline.” |
| Error detail lộ nội bộ | Response chứa path/secret/stack trace | Kiểm tra exception handler và payload | “Lỗi cần đủ chẩn đoán nhưng không được lộ thông tin nhạy cảm.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “Frontend có thể gọi thẳng MinIO để nhanh hơn không?”**

Trả lời: Không nên. Backend giữ credential, ranh giới snapshot/version, validation và cách kết hợp dữ liệu; frontend chỉ nhận contract đã được kiểm soát. Nếu cần nhanh hơn, tối ưu backend/storage hoặc cache có chủ đích.

**Câu 2 — “Có TypeScript type thì backend đổi response sẽ bị phát hiện ngay đúng không?”**

Trả lời: Không hoàn toàn. TypeScript kiểm tra code frontend khi build, không tự kiểm tra JSON runtime từ server. Cần contract test, schema/OpenAPI hoặc runtime validation nếu rủi ro đó quan trọng.

**Câu 3 — “`useQuery` có phải database ở frontend không?”**

Trả lời: Không. Nó là cache/lifecycle manager cho response HTTP trong client; nguồn sự thật vẫn là backend và các kho dữ liệu phía server.

**Câu 4 — “Nếu request trả 422 thì backend đã crash?”**

Trả lời: Không. 422 thường nghĩa request không đạt schema/rule validation; handler có thể chưa được gọi. Phải đọc `detail`, `loc` và `msg`.

**Câu 5 — “HTTP 200 có chứng minh giá đúng và mới không?”**

Trả lời: Không. 200 chỉ nói request được xử lý thành công ở mức HTTP/application. Cần kiểm tra ngày phiên, timestamp, source, snapshot và quality status.

**Câu 6 — “Tại sao `start` phải có trong query key?”**

Trả lời: Vì backend đọc cửa sổ khác nhau theo `start`; nếu thiếu nó, Query có thể hiển thị rows của cửa sổ trước cho request mới.

**Câu 7 — “CORS có phải cơ chế bảo mật API đầy đủ không?”**

Trả lời: Không. CORS chủ yếu kiểm soát browser origin; nó không thay authentication, authorization hay kiểm soát quyền ở backend.

**Câu 8 — “Một endpoint có nên tự ingest nếu thiếu dữ liệu không?”**

Trả lời: Không nên mặc định. Đọc interactive và batch ingest có latency, concurrency và failure semantics khác nhau; nên dùng pipeline/job rõ ràng hoặc endpoint hành động được kiểm soát.

**Câu 9 — “Vì sao backend có middleware thêm request id?”**

Trả lời: Để nối request ở browser với log và error response phía server. Khi debug, request id giúp tìm đúng lần gọi thay vì đoán từ timestamp.

**Câu 10 — “Tại sao frontend không tự tính volatility từ rows đã tải?”**

Trả lời: Backend đang giữ định nghĩa tính toán và có thể đọc đúng cửa sổ lưu trữ mà không tải toàn bộ lịch sử xuống client. Frontend tự tính chỉ hợp lệ nếu contract yêu cầu và có đủ dữ liệu; nếu không dễ lệch định nghĩa.

**Câu 11 — “Retry một lần có làm lỗi dữ liệu biến mất không?”**

Trả lời: Không. Retry chỉ lặp request theo chính sách client; nó không sửa provider, snapshot hay lỗi nghiệp vụ. Retry còn có thể làm tác vụ ghi bị lặp nếu endpoint không idempotent, nên phải xét method và semantics.

**Câu 12 — “Streaming chat có nghĩa backend gửi từng giá theo thời gian thực không?”**

Trả lời: Không. Streaming ở đây mô tả cách trả các mảnh phản hồi chat; dữ liệu giá bên trong vẫn do tool/backend truy xuất theo nguồn và snapshot của hệ thống.

## 6. Quiz tự kiểm tra

### Câu 1 — Đường đi nào đúng cho `GET /api/v1/stocks/AAPL`?

A. React → MinIO → MySQL → chart
B. Page → hook → API module/Axios → FastAPI router/endpoint → service → storage → response
C. Page → Airflow → React → database
D. Browser → SQLAlchemy trực tiếp

**Đáp án: B.**

**Giải thích đúng:** Đây là ranh giới frontend/backend: UI tạo request, endpoint gọi service, service đọc dữ liệu rồi response quay lại UI.

**Vì sao các lựa chọn khác sai:** A bỏ qua backend; C biến thao tác đọc thành lịch pipeline; D làm lộ database và không phải kiến trúc hiện tại.

### Câu 2 — `api_router` có vai trò gì?

A. Vẽ biểu đồ.
B. Gộp các sub-router API v1.
C. Đọc Parquet trực tiếp.
D. Cache query của React.

**Đáp án: B.**

**Giải thích đúng:** `backend/app/api/v1/router.py` include các router như stocks, forecasting, agent và quality.

**Vì sao các lựa chọn khác sai:** A thuộc frontend; C thuộc service/lakehouse; D thuộc TanStack Query phía client.

### Câu 3 — Tại sao URL có thể là `/api/v1/stocks/symbols` dù endpoint chỉ ghi `@router.get("/symbols")`?

A. Browser tự thêm chuỗi.
B. URL được ghép từ app prefix, router prefix và endpoint path.
C. MySQL tạo URL.
D. TypeScript đổi URL khi runtime.

**Đáp án: B.**

**Giải thích đúng:** Prefix được khai báo ở nhiều lớp: `settings.api_prefix`, router v1 và `stocks.router`.

**Vì sao các lựa chọn khác sai:** Browser/TypeScript không tự biết prefix backend; MySQL không tham gia routing HTTP.

### Câu 4 — `ApiEnvelope<T>` diễn tả điều gì?

A. Tự động xác thực mọi JSON runtime.
B. Response có `success`, `data`, `message`, trong đó `data` có kiểu T ở compile time.
C. Chỉ dùng cho lỗi 422.
D. Là schema MySQL.

**Đáp án: B.**

**Giải thích đúng:** Generic giúp API module biết shape mong đợi như `LatestQuote` hoặc danh sách `OHLCVPoint`.

**Vì sao các lựa chọn khác sai:** TypeScript type không tự runtime-validate; envelope dùng cho response nói chung; không liên quan schema MySQL.

### Câu 5 — Tình huống đổi khoảng thời gian nhưng biểu đồ vẫn hiện dữ liệu cũ

Nguyên nhân frontend đáng kiểm tra đầu tiên là gì?

A. Query key thiếu `start` hoặc range.
B. Chắc chắn MinIO bị hỏng.
C. React không hỗ trợ ngày tháng.
D. Phải xóa MySQL.

**Đáp án: A.**

**Giải thích đúng:** Response phụ thuộc cửa sổ; query key phải phân biệt các cửa sổ để không tái dùng cache sai.

**Vì sao các lựa chọn khác sai:** B chưa có bằng chứng; C sai; D không liên quan cache lịch sử giá phía client.

### Câu 6 — `Depends(get_market_service)` giải quyết vấn đề nào?

A. Tạo query key.
B. Cung cấp `MarketService` cho endpoint theo cơ chế dependency injection của FastAPI.
C. Gzip response.
D. Chuyển JSX thành HTML.

**Đáp án: B.**

**Giải thích đúng:** Endpoint khai báo dependency thay vì tự tạo mọi service trong thân hàm.

**Vì sao các lựa chọn khác sai:** A là React Query; C là middleware; D là build/render frontend.

### Câu 7 — HTTP 422 trong luồng này thường có nghĩa gì?

A. Backend chắc chắn mất kết nối database.
B. Request không đạt validation ở boundary.
C. React đã render thành công.
D. Airflow đã chạy xong.

**Đáp án: B.**

**Giải thích đúng:** FastAPI/Pydantic có thể từ chối path/query/body trước khi handler chạy.

**Vì sao các lựa chọn khác sai:** A có thể là một nguyên nhân khác nhưng không phải nghĩa mặc định; C và D không liên quan status request.

### Câu 8 — Cách phân biệt timeout với backend offline ở Axios là gì?

A. Cả hai luôn cùng một lỗi.
B. Timeout có mã timeout; offline thường không có `error.response` và không nhận response HTTP.
C. Nhìn màu biểu đồ.
D. Đọc MySQL.

**Đáp án: B.**

**Giải thích đúng:** Client có các hàm `isTimeout` và `isBackendOffline` để hiển thị thông báo khác nhau.

**Vì sao các lựa chọn khác sai:** A làm mất thông tin chẩn đoán; C/D không xác định được lifecycle HTTP của request.

### Câu 9 — Tình huống endpoint trả 200 nhưng `last_updated` cũ

Kết luận đúng nhất là gì?

A. 200 chứng minh dữ liệu mới.
B. Cần kiểm tra freshness, phiên giao dịch, snapshot và pipeline; status HTTP chỉ chứng minh request xử lý được.
C. Frontend phải tự sửa timestamp.
D. Xóa cache trình duyệt là đủ.

**Đáp án: B.**

**Giải thích đúng:** Availability, freshness và correctness là các thuộc tính khác nhau.

**Vì sao các lựa chọn khác sai:** A nhầm HTTP success với data freshness; C tạo dữ liệu giả; D có thể không liên quan nguồn cũ.

### Câu 10 — Query key nào phù hợp cho `fetchStock(symbol, interval, start)`?

A. `["stocks"]`
B. `[symbol]`
C. `["stocks", symbol, interval, start ?? "all"]`
D. `[Date.now()]`

**Đáp án: C.**

**Giải thích đúng:** Key chứa namespace và mọi input ảnh hưởng response; `Date.now()` phá cache hợp lý và tạo request mới vô hạn.

**Vì sao các lựa chọn khác sai:** A/B thiếu biến đầu vào; D không biểu diễn nội dung query và làm cache không dùng lại được.

### Câu 11 — Tại sao không nên để page chứa toàn bộ Axios, validation và logic storage?

A. Vì JSX không thể gọi hàm.
B. Vì làm mờ trách nhiệm, nhân bản contract và có thể lộ storage/credential; tách API/hook/service rõ hơn.
C. Vì FastAPI bắt buộc mọi code ở một file.
D. Vì MySQL không hỗ trợ React.

**Đáp án: B.**

**Giải thích đúng:** Ranh giới module giúp kiểm thử, tái sử dụng và bảo vệ backend/storage.

**Vì sao các lựa chọn khác sai:** A không đúng; C là quy ước sai; D không phải lý do kiến trúc.

### Câu 12 — `retry: 1` trong `useQuery` bảo đảm điều gì?

A. Dữ liệu chắc chắn đúng sau lần thử thứ hai.
B. Query có thể được thử lại một lần theo chính sách client.
C. Backend tự sửa Gold.
D. Request trở thành idempotent.

**Đáp án: B.**

**Giải thích đúng:** Retry chỉ là hành vi lặp request; không sửa nguyên nhân dữ liệu hay nghiệp vụ.

**Vì sao các lựa chọn khác sai:** A phóng đại retry; C không thuộc React Query; D phụ thuộc semantics endpoint, không do retry tạo ra.

### Câu 13 — TypeScript compile thành công nhưng field backend bị đổi tên. Điều gì vẫn có thể xảy ra?

A. Không thể có lỗi vì type đã bảo vệ.
B. Runtime có thể nhận JSON khác contract và UI đọc `undefined`; cần contract/runtime/integration test.
C. FastAPI tự đổi tên field cho frontend.
D. TanStack Query tự migrate response.

**Đáp án: B.**

**Giải thích đúng:** Generic TypeScript là thông tin compile-time phía client, không kiểm tra server response thật.

**Vì sao các lựa chọn khác sai:** A nhầm static type với runtime validation; C/D không phải hành vi mặc định.

### Câu 14 — Streaming chat khác JSON request/response ở điểm nào?

A. Không có backend.
B. Client đọc nhiều chunk trong vòng đời một request thay vì chờ một JSON hoàn chỉnh.
C. Mọi dữ liệu trở thành realtime market data.
D. Không cần xử lý disconnect.

**Đáp án: B.**

**Giải thích đúng:** Chat stream cần reader, trạng thái chunk, lỗi giữa chừng và timeout/proxy phù hợp.

**Vì sao các lựa chọn khác sai:** A sai vì vẫn có endpoint/service; C nhầm transport với dữ liệu thị trường; D bỏ qua failure mode quan trọng.

### Câu 15 — CORS có thể được xem là authorization đầy đủ không?

A. Có, vì browser chặn origin lạ.
B. Không; CORS là chính sách browser, không thay authentication/authorization ở backend.
C. Có, nếu dùng Axios.
D. Có, nếu response có gzip.

**Đáp án: B.**

**Giải thích đúng:** Client không đáng tin cậy và request không chỉ đến từ browser; quyền truy cập phải được kiểm soát ở server khi yêu cầu nghiệp vụ có auth.

**Vì sao các lựa chọn khác sai:** Axios/gzip không cung cấp quyền; CORS không chứng minh danh tính hay quyền hạn.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “React giữ tương tác và trạng thái hiển thị, gọi API qua Axios và Query; FastAPI nhận request, validate bằng schema, route đến service rồi đọc kho dữ liệu hoặc MySQL. Hai phía nối nhau bằng contract gồm URL, envelope và lỗi. Cache ở frontend không phải nguồn sự thật, HTTP 200 không chứng minh dữ liệu mới, và CORS không thay authentication. Khi debug, lần từ page → hook/API → URL → router/endpoint → service → storage, rồi kiểm tra response, timestamp và request id.”
