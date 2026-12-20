# 05 — Serving, API và Frontend đọc snapshot

> **Mục tiêu:** sau khi đọc file này, người mới có thể lần theo dữ liệu từ snapshot/head đã công bố qua Gold reader/service/FastAPI đến React, phân biệt candidate với serving data và debug trường hợp API hoạt động nhưng dữ liệu cũ hoặc thiếu.
>
> **Luồng trung tâm:** Catalog pin/resolve → Gold/Silver reader → application service → FastAPI endpoint → React query/chart/table.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Serving không nên tự chọn object Parquet mới nhất. Khi catalog bật, consumer pin batch bằng `ANCHOR_PIN_RUN` hoặc đọc current head; GoldLayer dùng approved symbol→version mapping để đọc đúng manifest/version. Service chuyển rows và metadata thành response; FastAPI bọc contract/API envelope; React gọi endpoint, cache theo tham số và hiển thị rows/status/error.

```text
Catalog head / ANCHOR_PIN_RUN
        ↓
resolve approved snapshot
        ↓
symbol → Gold data_version → manifest → Parquet partitions
        ↓
service (market/global screen/forecast/status)
        ↓
FastAPI endpoint
        ↓
React API module → hook/query → table/chart/status
```

### Bài toán thực tế

Người dùng thấy HTTP 200 nhưng vẫn có thể gặp:

- ngày giá cũ vì snapshot chưa commit mới;
- symbol hợp lệ nhưng ngoài approved snapshot;
- rows thiếu do member FAIL;
- API đọc Gold hiện hành khác version forecast đã lưu;
- frontend cache giữ response của cửa sổ trước;
- system status phản ánh quality report khác head đang serving.

Serving phải trả lời được “đang đọc batch/version nào”, không chỉ “endpoint có phản hồi không”.

## 2. Mental model và luồng dữ liệu

### 2.1. Serving đọc theo publication, không theo file mtime

```mermaid
sequenceDiagram
    actor U as User
    participant R as React
    participant A as FastAPI
    participant S as Service
    participant C as Catalog
    participant G as GoldLayer
    participant O as MinIO/Parquet

    U->>R: Chọn symbol/ngày/window
    R->>A: GET API request
    A->>S: Endpoint + dependency
    S->>C: pin/resolve head or run
    C-->>S: approved symbol → data_version
    S->>G: read(symbol/version/window)
    G->>O: đọc manifest/partitions
    O-->>G: Gold rows
    G-->>S: frame + metadata
    S-->>A: envelope data + snapshot/version fields
    A-->>R: JSON/NDJSON
    R-->>U: table/chart/status
```

### 2.2. Bước đọc/ghi của serving

| Bước | Thành phần | Đọc | Ghi/kết quả | Câu hỏi kiểm chứng |
|---|---|---|---|---|
| 1 | React page/hook | symbol, range, session | request/cache key | Query key có đủ input không? |
| 2 | API endpoint | path/query/header | gọi service | Endpoint có nhận pin/snapshot context không? |
| 3 | Service | catalog/settings/storage | frame + metadata | Đọc approved version hay current file? |
| 4 | Catalog resolve | head/pinned batch/member | symbol→version | Member có PASS/WARNING và batch committed không? |
| 5 | Gold reader | manifest/version/window | DataFrame | Partition có đúng version/range không? |
| 6 | FastAPI serialize | frame/status/error | JSON envelope | Có giữ data_version/checked_at không? |
| 7 | React Query | response | cache/UI state | Cache có stale hoặc key thiếu range không? |

### 2.3. Approved snapshot và fallback legacy

Catalog mode có boundary nghiêm hơn:

```text
ANCHOR_CATALOG=1
  + snapshot/head/member available
  → đọc approved version

legacy/no catalog
  → có thể đọc Gold published path tương thích cũ
  → phải nêu rõ thiếu publication evidence nếu có
```

Không nên trộn hai mode khi thuyết trình. Một máy có Gold legacy đọc được không đồng nghĩa catalog snapshot đã được commit đầy đủ.

### 2.4. Gold reader và data version

`GoldLayer` có thể pin snapshot/catalog trong constructor. Khi snapshot được pin, `_published(symbol)` tra version approved; nếu symbol ngoài snapshot, reader báo lỗi thay vì lấy file hiện hành tùy ý. `read_version(symbol, version)` phục vụ tái hiện theo version cụ thể nếu manifest/object còn tồn tại.

Reader cần trả hoặc lưu metadata để downstream biết:

- `data_version`;
- snapshot/batch id nếu catalog mode;
- input ranges/contract khi cần audit;
- last updated/session timestamp;
- source layer/provenance.

### 2.5. API endpoint và service boundary

FastAPI endpoint nên làm các việc:

- nhận path/query/body;
- validate input;
- lấy dependency/service;
- gọi service/reader;
- bọc response/error.

Service mới quyết định đọc Gold/Silver/MySQL và áp dụng nghiệp vụ. Frontend không được tự ghép MinIO bucket/path hoặc tự chọn version.

Ví dụ các luồng đã đối chiếu:

- `stocks.py` đọc market history/latest/tape;
- `global_forecasts.py` gọi `gold_screen` cho dữ liệu theo phiên;
- quality endpoints trả gate/batch/lineage status;
- health/system endpoint trả trạng thái runtime và báo cáo.

### 2.6. Frontend cache và snapshot identity

React Query key phải bao gồm mọi tham số ảnh hưởng response:

```text
["stocks", symbol, interval, start]
["quality", batch]
["forecast", symbol, model, horizon, snapshot]
```

Snapshot/version cũng là input nếu API cho phép pin hoặc response có thể thay đổi theo head. Cache không nên che `data_version`/`last_updated`; UI cần hiển thị timestamp và warning để người dùng phân biệt dữ liệu cũ hợp lệ với dữ liệu mới.

### 2.7. Serving thiếu symbol hoặc dữ liệu cũ

Các trường hợp phải phân biệt:

| Hiện tượng | Nguyên nhân có thể |
|---|---|
| Symbol ngoài snapshot | Symbol FAIL/không là member/approved snapshot chưa có. |
| API 200, ngày cũ | Head chưa đổi, provider chưa có phiên mới hoặc session nghỉ. |
| API 422 outside snapshot | Request hợp lệ về format nhưng symbol không thuộc approved scope. |
| Forecast có version khác current Gold | Forecast giữ input version lịch sử để scoring/replay. |
| System status report mới nhưng API rows cũ | Report thuộc batch chưa commit hoặc endpoint đọc head khác. |
| Chart cũ sau đổi window | React Query key thiếu start/range hoặc state chưa invalidate. |

Không nên sửa timestamp ở frontend để làm dữ liệu trông mới hơn.

### 2.8. API và frontend không thay Quality Gate

API có thể trả dữ liệu approved nhưng không chứng minh model đúng; frontend có thể hiển thị warning/status nhưng không tự kiểm tra toàn bộ Bronze/Silver/Gold. Serving layer phải hiển thị nguồn/version/status để người dùng biết giới hạn, còn quality/catalog là nơi quyết định publication.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Catalog/Gold reader

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Pin/resolve | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) | `pin`, `resolve`, approved member filtering. |
| Gold read/write | [`backend/app/lakehouse/gold.py`](../../backend/app/lakehouse/gold.py) | `_published`, `read_version`, window read, cache invalidation. |
| Storage read | [`backend/app/lakehouse/storage_base.py`](../../backend/app/lakehouse/storage_base.py), [`minio_storage.py`](../../backend/app/lakehouse/minio_storage.py) | partition/list/read semantics. |
| Snapshot API/status | [`backend/app/api/v1/endpoints/quality.py`](../../backend/app/api/v1/endpoints/quality.py), [`health.py`](../../backend/app/api/v1/endpoints/health.py) | batch/head/lineage/status response. |

### 3.2. Services/endpoints

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Market read | [`backend/app/services/market_service.py`](../../backend/app/services/market_service.py) | latest/history/tape and no synthetic fallback. |
| Gold screen | [`backend/app/services/global_screen.py`](../../backend/app/services/global_screen.py) | session rows/count/snapshot context. |
| Global forecast endpoint | [`backend/app/api/v1/endpoints/global_forecasts.py`](../../backend/app/api/v1/endpoints/global_forecasts.py) | `/context` and service call. |
| Stocks endpoint | [`backend/app/api/v1/endpoints/stocks.py`](../../backend/app/api/v1/endpoints/stocks.py) | `/symbols`, `/tape`, history and dependencies. |
| App/router | [`backend/app/main.py`](../../backend/app/main.py), [`backend/app/api/v1/router.py`](../../backend/app/api/v1/router.py) | prefix, middleware, error envelope and route mounting. |

### 3.3. Frontend

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| API client | [`frontend/src/api/client.ts`](../../frontend/src/api/client.ts) | baseURL, envelope, timeout/error mapping. |
| Stock API | [`frontend/src/api/stocks.ts`](../../frontend/src/api/stocks.ts) | typed fetch/history/latest/tape. |
| Hooks | [`frontend/src/hooks/useStocks.ts`](../../frontend/src/hooks/useStocks.ts), [`useMarket.tsx`](../../frontend/src/hooks/useMarket.tsx) | query key, cache and selected symbol. |
| Market page | [`frontend/src/pages/MarketData.tsx`](../../frontend/src/pages/MarketData.tsx) | window anchor, query, table/chart. |
| Screener | [`frontend/src/pages/StockScreener.tsx`](../../frontend/src/pages/StockScreener.tsx) | session rows/count/filter and missing symbols. |
| System status | [`frontend/src/pages/SystemStatus.tsx`](../../frontend/src/pages/SystemStatus.tsx), [`components/quality/SnapshotPanel.tsx`](../../frontend/src/components/quality/SnapshotPanel.tsx) | head/batch/quality/lineage display. |

### 3.4. Pattern cú pháp cần hiểu

#### a. Dependency injection trong endpoint

`Depends(...)` cung cấp service/storage/db cho request. Endpoint không nên tự tạo một Gold reader khác với configured snapshot, vì như vậy cùng request có thể đọc sai publication context.

#### b. `ApiEnvelope` và metadata

Response `success/data/message` cần giữ metadata như snapshot/version/status trong `data` hoặc header rõ ràng. Nếu chỉ trả rows, frontend không thể giải thích dữ liệu đang đọc từ đâu.

#### c. Query key identity

Mọi input làm response khác phải nằm trong query key: symbol, interval, start/end, model, horizon, snapshot/batch. Query cache là optimization; nó không được che thay đổi publication.

#### d. Windowed read

Service có thể truyền `since/until` xuống storage để chỉ đọc partition liên quan. Windowed read tối ưu I/O, nhưng không được dùng để thay đổi semantics của full history hoặc bỏ tháng biên.

#### e. Error mapping

`outside approved snapshot`, missing session, timeout và backend offline là các lỗi khác nhau. Frontend nên hiển thị message hành động được, không biến mọi lỗi thành “không có dữ liệu”.

### 3.5. Cách điều tra “web hiển thị giá cũ”

1. Kiểm response `timestamp`, `last_updated`, `data_version`, snapshot/batch.
2. Kiểm current head và report batch: report có commit chưa?
3. Kiểm symbol member decision trong `lake_members`.
4. Mở Gold manifest/version và rows mới nhất.
5. Kiểm provider/settled session: phiên mới đã có evidence chưa?
6. Kiểm service có dùng snapshot pin hay legacy published path.
7. Kiểm frontend query key/start/cache invalidation.
8. Không sửa UI để che stale data; sửa boundary hoặc hiển thị status đúng.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao API không đọc file mới nhất theo mtime?

Mtime không nói file đã quality/pass/commit chưa. Catalog head/member/version là publication truth; dùng mtime có thể đọc candidate, orphan hoặc version không nhất quán giữa symbols.

**Đánh đổi:** thêm catalog lookup và metadata; nhưng đảm bảo reader có ý nghĩa audit/replay.

### 4.2. Vì sao frontend không chọn snapshot?

Snapshot là quyết định server-side gắn với quality/catalog và quyền serving. Client chỉ gửi request/context được phép; nếu client tự chọn object path, có thể bypass fail member hoặc đọc dữ liệu chưa approve.

**Đánh đổi:** UI cần gọi endpoint status/lineage để giải thích; đổi lại storage boundary không bị lộ.

### 4.3. Vì sao cần hiển thị version/status?

Người dùng dễ nhầm HTTP 200 với dữ liệu mới/đúng. Hiển thị `checked_at`, batch/head, last updated, warning và source giúp phân biệt availability/freshness/correctness.

**Đánh đổi:** giao diện nhiều metadata hơn và có thể gây khó hiểu; cần giải thích bằng ngôn ngữ người mới.

### 4.4. Vì sao không fallback giá cũ khi symbol FAIL?

Fallback âm thầm che failure và làm người dùng tưởng dữ liệu vừa được cập nhật. Nếu policy cho phép dùng snapshot cũ, phải ghi rõ version/age và lý do; không thay vào snapshot mới mà không có evidence.

### 4.5. Khi nào Serving/API hiện tại không đủ?

- Cần realtime subscription/event ordering.
- Cần per-user authorization trên snapshot/data scope.
- Cần API query toàn bảng/SQL ad hoc lớn.
- Cần strong consistency xuyên MinIO/MySQL/API cache.
- Cần client contract/version negotiation phức tạp.
- Cần audit mọi response theo snapshot/row-level evidence.

Khi đó cần mở rộng auth, API contract, cache invalidation, streaming và observability; không chỉ thêm polling frontend.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| API đọc candidate | Rows chưa quality xuất hiện | Kiểm catalog pin/resolve | “Serving chỉ đọc committed approved members.” |
| HTTP 200 nhưng giá cũ | User hiểu API mới | So timestamp/head/provider session | “Availability khác freshness/correctness.” |
| Symbol ngoài snapshot | 422/NotFound | Kiểm member decision/scope | “Symbol có thể hợp lệ trong universe nhưng ngoài snapshot được approve.” |
| Forecast/current Gold lệch version | Score khó tái hiện | So prediction.data_version/manifest | “Forecast giữ version input lịch sử; current Gold có thể khác.” |
| Head/report không trùng | Status gây hiểu nhầm | So checked_at, batch committed, head | “Report chưa commit không phải dữ liệu đang serving.” |
| Frontend cache stale | Đổi range vẫn rows cũ | Kiểm query key/invalidation | “Cache key phải chứa mọi input response.” |
| Window read sai tháng biên | Thiếu session đầu/cuối | Kiểm filter_keys_by_window | “Giữ các partition overlap window.” |
| API fallback local khác worker | Mỗi request thấy data khác | Kiểm storage backend/config | “Fallback local không tự tạo shared persistence.” |
| Frontend tự fill missing | Chart có giá giả | Đọc `stockScreen`/render logic | “Missing phải hiển thị null/unknown, không nội suy.” |
| Error mapping quá chung | Người dùng không biết sửa gì | Kiểm response code/message | “Snapshot scope, timeout, offline và validation cần message khác nhau.” |
| Status page đọc report cũ | UI báo pass nhưng head cũ | Kiểm report batch/head | “Phải hiển thị mốc kiểm tra và publication state riêng.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “API trả 200 thì dữ liệu chắc chắn mới đúng không?”**

Trả lời: Không. 200 chỉ chứng minh request xử lý được. Cần xem session timestamp, last_updated, head/batch, quality status và provider freshness.

**Câu 2 — “Tại sao không cho frontend đọc MinIO trực tiếp?”**

Trả lời: Frontend không nên bypass catalog/version/quality và không nên biết credential/object layout. Backend giữ publication boundary và response contract.

**Câu 3 — “File Gold mới nhất có phải bản API dùng không?”**

Trả lời: Không nhất thiết. API phải resolve approved member/version từ head hoặc pinned run; candidate/orphan có thể mới hơn nhưng chưa serving.

**Câu 4 — “Một symbol hợp lệ nhưng API báo ngoài snapshot, có phải bug không?”**

Trả lời: Không nhất thiết. Symbol có thể nằm trong configured universe nhưng bị FAIL/thiếu member ở snapshot hiện tại; cần xem decision/details.

**Câu 5 — “Tại sao forecast trong MySQL khác giá Gold hiện tại?”**

Trả lời: Forecast được tạo từ `data_version`/model version tại thời điểm công bố; Gold hiện tại có thể đã rebuild/restated. Tái hiện phải đọc version forecast tham chiếu.

**Câu 6 — “Frontend có thể fill null bằng close phiên trước không?”**

Trả lời: Không nếu muốn trung thực dữ liệu. Close phiên trước không chứng minh phiên hiện tại; UI phải hiển thị thiếu/null và status.

**Câu 7 — “Windowed API có làm mất dữ liệu full history không?”**

Trả lời: Không nếu service/storage giữ đúng semantics: chỉ đọc partition overlap window và không ghi partial frame vào full-history cache.

**Câu 8 — “Tại sao status page cần cả head và quality report?”**

Trả lời: Quality report có thể thuộc candidate/chưa commit; head mới là publication đang serving. Hai mốc có thể khác nhau.

**Câu 9 — “Nếu MinIO lỗi, API fallback local có đảm bảo mọi client cùng thấy dữ liệu không?”**

Trả lời: Không. Local filesystem có thể khác process/container và không có shared persistence; cần kiểm backend/config/runtime.

**Câu 10 — “API có thể tự chạy ingest khi thiếu giá không?”**

Trả lời: Không nên mặc định. Ingest là batch có side effect/latency; request đọc cần phân biệt missing data với job update và dùng pipeline được kiểm soát.

## 6. Quiz tự kiểm tra

### Câu 1 — Serving nên lấy version từ đâu?

A. File có mtime mới nhất.
B. Catalog head/pinned batch và approved member mapping.
C. React random.
D. Gemini.

**Đáp án: B.**

**Giải thích đúng:** Publication boundary quyết định version được phép đọc.

**Vì sao các lựa chọn khác sai:** A có thể chọn candidate/orphan; C/D không phải source of truth.

### Câu 2 — Tình huống HTTP 200 nhưng ngày giá cũ

Kết luận đúng nhất là gì?

A. API chắc chắn mới.
B. Kiểm freshness/head/provider session; HTTP success không chứng minh dữ liệu mới.
C. Sửa timestamp frontend.
D. Xóa MinIO.

**Đáp án: B.**

**Giải thích đúng:** Availability, freshness và correctness khác nhau.

**Vì sao các lựa chọn khác sai:** A quá mạnh; C tạo vẻ mới giả; D phá evidence.

### Câu 3 — Symbol ngoài approved snapshot nên được xử lý thế nào?

A. Lấy Gold file mới nhất.
B. Báo ngoài snapshot/không được phục vụ theo policy.
C. Điền giá 0.
D. Đổi sang symbol gần giống.

**Đáp án: B.**

**Giải thích đúng:** Configured universe và approved snapshot là hai phạm vi khác nhau.

**Vì sao các lựa chọn khác sai:** A bypass catalog; C/D tạo dữ liệu sai.

### Câu 4 — Query key cần chứa gì?

A. Chỉ tên component.
B. Mọi tham số làm response thay đổi như symbol, interval, start, model, snapshot.
C. Chỉ timestamp browser.
D. Chỉ URL gốc.

**Đáp án: B.**

**Giải thích đúng:** Cache identity phải khớp input semantics.

**Vì sao các lựa chọn khác sai:** A/C/D thiếu hoặc phá cache correctness.

### Câu 5 — Forecast `data_version` khác current Gold có thể vì sao?

A. Chắc chắn database hỏng.
B. Forecast tham chiếu input version cũ để replay/scoring, trong khi Gold hiện tại đã rebuild/restated.
C. React đổi màu.
D. API tự random.

**Đáp án: B.**

**Giải thích đúng:** Historical reproducibility cần giữ version forecast đã dùng.

**Vì sao các lựa chọn khác sai:** A/C/D không phản ánh version semantics.

### Câu 6 — Frontend có nên đọc `stock-gold` trực tiếp không?

A. Có để giảm một hop.
B. Không; backend giữ catalog, credential, validation và service contract.
C. Có nếu dùng React Query.
D. Có nếu file là Parquet.

**Đáp án: B.**

**Giải thích đúng:** Client không được bypass publication/security boundary.

**Vì sao các lựa chọn khác sai:** C/D không giải quyết quyền/consistency; A đánh đổi correctness lấy hop.

### Câu 7 — Tình huống report quality mới nhưng head cũ

UI nên nói gì?

A. Dữ liệu mới chắc chắn đang serving.
B. Phân biệt report checked với published head; kiểm tra commit status.
C. Xóa report.
D. Đọc candidate trực tiếp.

**Đáp án: B.**

**Giải thích đúng:** Quality và publication là hai trạng thái.

**Vì sao các lựa chọn khác sai:** A nhầm report với serving; C/D che/bypass audit.

### Câu 8 — Windowed read có tác dụng gì?

A. Chỉ đọc partition có thể chứa khoảng ngày yêu cầu.
B. Xóa lịch sử cũ.
C. Đổi giá null thành zero.
D. Commit snapshot.

**Đáp án: A.**

**Giải thích đúng:** Đây là optimization I/O, không thay publication/transform.

**Vì sao các lựa chọn khác sai:** B/C phá correctness; D thuộc catalog.

### Câu 9 — Vì sao giữ metadata `data_version` trong response/ledger?

A. Để biết input artifact nào đã được dùng.
B. Để tăng UI animation.
C. Để thay symbol.
D. Để retry browser.

**Đáp án: A.**

**Giải thích đúng:** Version là chìa khóa replay/audit.

**Vì sao các lựa chọn khác sai:** B/C/D không phải mục tiêu version.

### Câu 10 — Nếu local fallback được chọn trong một container, điều gì chưa được bảo đảm?

A. Mọi worker/client thấy cùng dữ liệu bền vững.
B. Process đó có thể đọc/ghi local theo backend.
C. Code có thể tiếp tục trong điều kiện cho phép.
D. Có thể log backend name.

**Đáp án: A.**

**Giải thích đúng:** Local filesystem không tự là shared persistent store.

**Vì sao các lựa chọn khác sai:** B/C/D có thể đúng nhưng không phải rủi ro chính.

### Câu 11 — Missing row trên chart nên hiển thị thế nào?

A. Close phiên trước như giá hiện tại.
B. Null/unknown kèm status phù hợp.
C. Zero.
D. Giá trung bình provider.

**Đáp án: B.**

**Giải thích đúng:** UI không được nội suy thành sự thật dữ liệu.

**Vì sao các lựa chọn khác sai:** A/C/D đều tạo số không có evidence.

### Câu 12 — Endpoint nên chứa trách nhiệm nào?

A. Ghép mọi logic feature và đọc object trực tiếp.
B. Nhận/validate request, gọi service và serialize response.
C. Tự chọn file mtime mới nhất.
D. Tự sửa quality report.

**Đáp án: B.**

**Giải thích đúng:** Service/reader/catalog giữ nghiệp vụ và publication semantics.

**Vì sao các lựa chọn khác sai:** A/C/D làm mờ boundary và bypass control plane.

### Câu 13 — Cách debug API đọc sai version?

A. Chỉ reload browser.
B. Trace head/pin → member decision/version → manifest → object → response metadata.
C. Đổi màu chart.
D. Xóa query cache trước khi xem server.

**Đáp án: B.**

**Giải thích đúng:** Phải kiểm publication path end-to-end.

**Vì sao các lựa chọn khác sai:** A/D có thể che triệu chứng; C không liên quan.

### Câu 14 — Vì sao hiển thị `checked_at`/`last_updated` quan trọng?

A. Giúp phân biệt trạng thái API, freshness và publication time.
B. Chỉ để làm đẹp.
C. Để thay checksum.
D. Để chọn model.

**Đáp án: A.**

**Giải thích đúng:** Người dùng cần biết dữ liệu được kiểm/nhận/phục vụ lúc nào.

**Vì sao các lựa chọn khác sai:** B/C/D sai mục đích.

### Câu 15 — Serving snapshot có chứng minh model tốt không?

A. Có.
B. Không; snapshot chứng minh phạm vi/version publication, model cần đánh giá riêng.
C. Có nếu API 200.
D. Có nếu frontend chart đẹp.

**Đáp án: B.**

**Giải thích đúng:** Data publication correctness khác predictive/trading performance.

**Vì sao các lựa chọn khác sai:** A/C/D đánh đồng các lớp kiểm chứng.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Serving không đọc file mới nhất theo mtime; nó resolve head hoặc pinned run, lấy member PASS/WARNING, rồi đọc đúng Gold manifest/version qua service/API. HTTP 200 không chứng minh dữ liệu mới. Frontend cache phải chứa đủ symbol/window/snapshot trong query key, và UI phải hiển thị timestamp, version, warning thay vì tự fill giá thiếu. Candidate, report, head và current API data là bốn trạng thái cần phân biệt.”

## Hoàn tất bộ tài liệu phần 2

Phần 2 được tách thành các file Markdown độc lập:

1. [`00_index.md`](00_index.md) — mục lục và thứ tự luồng.
2. [`01_source_bronze.md`](01_source_bronze.md) — provider, landing và Bronze.
3. [`02_silver_reconcile.md`](02_silver_reconcile.md) — Silver và đối soát phiên.
4. [`03_freeze_gold.md`](03_freeze_gold.md) — freeze, benchmark và Gold.
5. [`04_quality_catalog.md`](04_quality_catalog.md) — Quality Gate và Catalog.
6. [`05_serving_api.md`](05_serving_api.md) — snapshot đến API/frontend.
