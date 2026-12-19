# 01 — Nguồn dữ liệu thị trường và Bronze

> **Mục tiêu:** sau khi đọc file này, người mới có thể giải thích provider trả dữ liệu gì, vì sao cần lưu response gốc trước khi lọc, Bronze kiểm tra những gì, partition được tạo ra sao và lineage/version dùng để điều tra thế nào.
>
> **Phạm vi:** nguồn thị trường → chọn provider → lấy OHLCV → Bronze landing → schema/plausibility/dedupe → Parquet partition và metadata. Silver chưa được giải thích chi tiết ở đây.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Nguồn dữ liệu thị trường trả OHLCV theo mã và khoảng thời gian. Factory chọn provider theo `DATA_SOURCE`; `MultiSourceProvider` có thể thử nhiều provider theo thứ tự khi nguồn trước không trả dữ liệu. Trước khi làm sạch, Bronze giữ response gần nguồn trong `_landing`, kèm lineage và thời điểm nhận. Sau đó `BronzeLayer.append()` kiểm tra schema, timestamp, giá/volume plausibility, dedupe và ghi các partition Parquet theo `symbol/year/month`.

```text
DATA_SOURCE / factory
        ↓
provider đơn hoặc MultiSourceProvider
        ↓
DataFrame OHLCV từ nguồn
        ↓
Bronze.land()
  lưu response gốc + lineage vào _landing
        ↓
Bronze.validate_schema()
        ↓
plausibility screen + reference price
        ↓
dedupe / restatement / version
        ↓
stock-bronze:
symbol=AAPL/year=2026/month=09/part-001.parquet
```

### Bài toán thực tế

Provider có thể trả dữ liệu thiếu, sai đơn vị, sai timezone, trùng phiên hoặc sửa giá lịch sử. Nếu chỉ ghi thẳng kết quả đã lọc, khi web hiển thị giá sai sẽ không còn biết:

- provider ban đầu đã trả dòng nào;
- response nhận lúc nào;
- dòng nào bị loại và vì lý do gì;
- đây là bản ghi mới hay restatement của một phiên cũ;
- provider nào thực sự đã cung cấp dữ liệu.

Bronze tồn tại để giữ **bằng chứng đầu vào gần nguồn**, không phải để tuyên bố dữ liệu đã sạch. Dữ liệu Bronze vẫn cần Silver xử lý tiếp.

## 2. Mental model và luồng dữ liệu

### 2.1. Nguồn dữ liệu không phải một database duy nhất

Hệ thống có nhiều adapter thật, ví dụ Yahoo HTTP, `yfinance`, Finnhub, Alpha Vantage, web scraper và SSI iBoard. Factory chọn một adapter theo cấu hình hoặc tên truyền vào. `MultiSourceProvider` tạo fallback chain cho trường hợp provider chính không trả dữ liệu.

```mermaid
flowchart TD
    C["DATA_SOURCE"] --> F["get_data_provider()"]
    F --> Y["Yahoo/yfinance"]
    F --> S["SSI iBoard"]
    F --> M["MultiSourceProvider"]
    M --> P1["provider 1"]
    P1 -->|empty/error phù hợp| P2["provider 2"]
    P2 -->|empty/error phù hợp| P3["provider tiếp theo"]
    Y --> D["OHLCV DataFrame"]
    S --> D
    P3 --> D
    D --> L["Bronze landing"]
    L --> V["schema + plausibility + dedupe"]
    V --> B["Bronze partitions"]
```

**Cách đọc:** provider chỉ chịu trách nhiệm lấy/chuẩn hóa response theo contract adapter. Bronze mới chịu trách nhiệm bảo vệ boundary dữ liệu trước khi ghi vào lakehouse.

### 2.2. Bước đọc/ghi của luồng nguồn → Bronze

| Bước | Thành phần | Đọc | Ghi/kết quả | Câu hỏi kiểm chứng |
|---|---|---|---|---|
| 1 | Config/factory | `DATA_SOURCE`, API key và settings | Provider instance | Đang dùng provider nào thực tế? |
| 2 | Provider | symbol, interval, start/end | DataFrame response | Nguồn trả dữ liệu thật hay lỗi/empty? |
| 3 | `Bronze.land` | DataFrame gốc và lineage | `_landing/{run_id}.parquet` + JSON | Có giữ response trước lọc không? |
| 4 | `validate_schema` | Columns/values đầu vào | Frame đúng cột/kiểu/UTC | Thiếu cột hoặc parse lỗi ở đâu? |
| 5 | Plausibility screen | Frame sạch sơ bộ và giá tham chiếu | Frame hợp lý + rejection report | Dòng nào bị loại vì giá/volume/timestamp bất thường? |
| 6 | Partition/dedupe | Bronze hiện có + batch mới | Combined frame theo partition | Là dòng mới, duplicate hay restatement? |
| 7 | Version/manifest | run id, write id và previous refs | Parquet after + metadata | Có thể truy ngược bản trước/sau không? |
| 8 | Bronze output | Object storage | Dữ liệu để Silver đọc | Bronze có bị nhầm là Silver không? |

### 2.3. Landing khác Bronze partition thế nào?

`land()` lưu response gốc chưa qua validation/lọc vào đường dẫn dạng `_landing/{run_id}`. Đây là bằng chứng sự kiện nhận dữ liệu. Sau đó `append()` mới validate, screen, dedupe và ghi các partition chuẩn.

```text
_landing/<run-id>.parquet
_landing/<run-id>.json
        ≠
symbol=AAPL/year=2026/month=09/part-001.parquet
```

Landing có thể chứa dữ liệu không hợp lệ; điều đó có chủ ý để điều tra incident. Không nên cho API phân tích đọc landing như dữ liệu chính.

### 2.4. Bronze schema và timestamp

Schema Bronze hiện bao gồm các trường cơ bản:

```text
symbol
 timestamp
open, high, low, close, adj_close
volume
source
ingestion_time
```

`validate_schema()`:

- kiểm tra các cột bắt buộc;
- chuyển symbol thành chữ hoa;
- chuyển timestamp và ingestion time về UTC;
- ép giá/volume thành numeric;
- giữ source để truy provenance.

UTC là thời gian vận chuyển/lưu trữ; “ngày phiên” vẫn cần quy tắc thị trường tương ứng. Không được đồng nhất timestamp UTC với ngày giao dịch địa phương trong mọi thị trường.

### 2.5. Plausibility screen: chặn lỗi trước khi thành dữ liệu lâu dài

Bronze dùng `screen_batch()` cùng reference price của chính symbol để phát hiện các trường hợp như:

- giá không thể là số hoặc không dương;
- OHLC/volume bất hợp lý;
- timestamp sai xa lịch sử;
- sai đơn vị, ví dụ giá VND bị chia 1.000 nhưng timestamp vẫn hợp lệ;
- giá mới lệch quá mức so với scale lịch sử của chính mã.

Nếu có rejection, Bronze ghi quality report và mẫu dòng bị loại dưới `_quality/rejected/`; nếu toàn bộ batch bị loại, không ghi partition chính và ném lỗi.

**Trade-off:** reference từ lịch sử giúp tránh hard-code scale cho mọi mã, nhưng một lịch sử đã nhiễm lỗi hoặc vừa trải qua split có thể làm reference khó diễn giải. Vì vậy rejection là tín hiệu cần điều tra, không phải bằng chứng tuyệt đối rằng provider sai.

### 2.6. Partition kiểu Hive

Bronze chia DataFrame theo `symbol/year/month`:

```text
symbol=AAPL/year=2026/month=09/part-001.parquet
symbol=VCB/year=2026/month=09/part-001.parquet
```

`split_by_partition()`:

1. chuyển timestamp về UTC;
2. thêm cột `year` và `month`;
3. group theo symbol/year/month;
4. trả mapping `relative_path → DataFrame`.

Dấu `/` sau prefix symbol là boundary quan trọng. `symbol=M/` không được match `symbol=MA/`, `MCD/` hay `META/`; nếu match nhầm, nhiều mã bị trộn vào một chuỗi và mọi downstream consumer có thể tính sai.

### 2.7. Duplicate, restatement và version

Bronze không chỉ đếm số dòng nhận được. Nó phân biệt:

- **duplicate:** batch lặp lại bản ghi đã có với payload tương đương;
- **new record:** partition thực sự tăng số dòng;
- **restated record:** cùng `(symbol, timestamp)` nhưng giá payload thay đổi;
- **re-stamped same bar:** cùng một phiên được provider ghi bằng timestamp khác nhưng payload cùng bar.

Với duplicate theo symbol/timestamp, dòng mới hơn có thể thay dòng cũ. Sau đó `dedupe_same_bars()` xử lý bản ghi cùng payload nhưng khác timestamp khi có thể nhận diện đó là cùng phiên.

Mỗi lần ghi có `run_id`, `write_id`, manifest và version path. Khi partition cũ có version, Bronze giữ reference trước; khi chưa có reference, có thể ghi bản `before` rồi ghi bản `after`. Metadata cho biết `records_received`, `new_records`, `updated_records`, `duplicate_count`, rejection count và các path liên quan.

### 2.8. Restatement phải kích hoạt downstream rebuild

Một provider có thể sửa giá của phiên đã tồn tại. Nếu pipeline chỉ nhìn `new_records > 0`, restatement có thể được ghi vào Bronze nhưng Silver/Gold vẫn giữ giá cũ. Vì vậy `updated_records` và earliest changed session phải được đưa vào quyết định rebuild.

```text
provider sửa close của ngày cũ
        ↓
Bronze updated/restated
        ↓
Silver phải transform lại vùng ảnh hưởng
        ↓
Gold phải tính lại indicator/target bị ảnh hưởng
        ↓
Quality/Catalog phải đánh giá candidate mới
```

Không phải mọi restatement chỉ ảnh hưởng đúng một dòng Gold: rolling indicator và target của phiên trước có thể thay đổi.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Provider

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Provider factory | [`backend/app/data_sources/factory.py`](../../backend/app/data_sources/factory.py) | `get_data_provider`, tên provider, API key và lỗi config. |
| Failover | [`backend/app/data_sources/multi_source.py`](../../backend/app/data_sources/multi_source.py) | chain, circuit breaker và phân biệt lỗi provider với lỗi một symbol. |
| Provider contract | [`backend/app/data_sources/base.py`](../../backend/app/data_sources/base.py) | Interface chung mà các adapter phải đáp ứng. |
| Provider cụ thể | [`yahoo_http_provider.py`](../../backend/app/data_sources/yahoo_http_provider.py), [`yfinance_python_provider.py`](../../backend/app/data_sources/yfinance_python_provider.py), [`ssi_vn_provider.py`](../../backend/app/data_sources/ssi_vn_provider.py) | Response thực tế và source naming. |

### 3.2. Bronze/storage

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Bronze layer | [`backend/app/lakehouse/bronze.py`](../../backend/app/lakehouse/bronze.py) | `land`, `validate_schema`, `append`, plausibility, dedupe và metadata. |
| Partition | [`backend/app/lakehouse/parquet_manager.py`](../../backend/app/lakehouse/parquet_manager.py) | `partition_relative_path`, `split_by_partition`, prefix/window. |
| Storage contract | [`backend/app/lakehouse/storage_base.py`](../../backend/app/lakehouse/storage_base.py) | `write_parquet`, `read_parquet`, `write_json`, `list_objects`. |
| Storage selection | [`backend/app/lakehouse/storage_factory.py`](../../backend/app/lakehouse/storage_factory.py) | MinIO/local backend, health và fallback. |
| Quality screen | [`backend/app/lakehouse/plausibility.py`](../../backend/app/lakehouse/plausibility.py) | Quy tắc plausibility và rejection report. |
| Dedupe | [`backend/app/lakehouse/dedupe.py`](../../backend/app/lakehouse/dedupe.py) | Xử lý same-bar/re-stamped observations. |
| Version ID | [`backend/app/lakehouse/versioning.py`](../../backend/app/lakehouse/versioning.py) | `new_run_id`, source refs và input ranges. |

### 3.3. Pattern cú pháp cần hiểu

#### a. Factory pattern

```python
provider = get_data_provider()
```

Factory tách code pipeline khỏi class provider cụ thể. Nhưng fallback chain không làm các provider tương đương tuyệt đối: source, coverage, timezone và semantics có thể khác; Bronze phải giữ `source` để biết dữ liệu đến từ đâu.

#### b. Append nhưng có merge/dedupe

Tên `append()` không có nghĩa chỉ nối mù mọi dòng. Code đọc partition hiện có, gộp batch, dedupe, nhận diện restatement và ghi version mới. Khi phản biện, mô tả chính xác là “append flow có merge/dedupe/version”, không nói “raw immutable tuyệt đối”.

#### c. Mapping partition → DataFrame

```python
partitions = split_by_partition(clean)
for relative_path, group in partitions.items():
    storage.write_parquet("bronze", relative_path, group)
```

Dictionary giúp ghi từng partition độc lập và tính `changed_since` ở tầng sau. Cần phân biệt `relative_path` với bucket/container và với manifest metadata.

#### d. Metadata JSON không phải dữ liệu OHLCV

`write_json()` lưu lineage, quality, manifest hoặc version reference. JSON trả lời “bản ghi này đến từ đâu/đã xử lý thế nào”; Parquet chứa rows. Không đọc JSON thay cho việc kiểm tra nội dung rows.

#### e. Error boundary

Provider error có thể được MultiSource thử nguồn khác; validation error ở Bronze phải được ghi evidence và báo lỗi; rejection một phần phải có count/sample. Không catch mọi exception rồi trả DataFrame rỗng vì như vậy biến lỗi nguồn thành “không có giao dịch”.

### 3.4. Cách điều tra một giá Bronze đáng ngờ

1. Xác định symbol và session date theo thị trường.
2. Kiểm tra source và `ingestion_time` trong Bronze partition.
3. Tìm landing path theo run/lineage.
4. Đọc rejection report nếu dòng không vào partition chính.
5. So previous/current version nếu đây là restatement.
6. Kiểm tra Silver đã rebuild từ earliest changed session chưa.
7. Không kết luận từ Gold/API trước khi biết input Bronze nào đã được chấp nhận.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao giữ landing trước validation?

Giữ response gốc giúp điều tra parser/provider và chứng minh hệ thống đã nhận gì. Nếu chỉ giữ dòng hợp lệ, incident bị mất bằng chứng và không phân biệt được “provider không trả” với “pipeline loại”.

**Đánh đổi:** landing tăng dung lượng và có thể chứa dữ liệu xấu/nhạy cảm; cần retention, quyền truy cập và không cho downstream đọc nhầm landing.

### 4.2. Vì sao dùng nhiều provider/failover?

Provider có quota, downtime, coverage và ticker mapping khác nhau. Failover giúp batch tiếp tục khi nguồn chính không khả dụng.

**Đánh đổi:** dữ liệu giữa provider có thể khác adjusted price, timestamp hoặc session. Fallback tăng availability nhưng không tự tăng correctness; source/provenance và quality gate vẫn cần thiết.

### 4.3. Vì sao chặn plausibility trước khi ghi partition chính?

Một lỗi đơn vị có thể làm nhiễm rolling features và target của rất nhiều phiên. Chặn sớm giảm blast radius và lưu rejection để điều tra.

**Đánh đổi:** giá thật có biến động cực lớn, split hoặc lịch sử bất thường có thể bị gắn cờ. Quy tắc nên tạo cảnh báo/evidence và có quy trình xử lý ngoại lệ, không âm thầm sửa giá.

### 4.4. Vì sao partition theo symbol/year/month?

Pattern này phù hợp truy vấn theo mã và cửa sổ thời gian, giúp đọc/ghi một phần thay vì một file toàn universe. Nó cũng khiến path dễ quan sát và hỗ trợ partition pruning đơn giản.

**Đánh đổi:** nhiều file nhỏ, list object tốn thời gian, không tự có table transaction/catalog và phải cẩn thận prefix boundary. Khi scale hoặc concurrency tăng, cần đánh giá table format/catalog.

### 4.5. Khi nào cách làm này sai hoặc không đủ?

- Cần giữ raw bất biến tuyệt đối và time travel đầy đủ.
- Nhiều writer cùng ghi một partition.
- Provider trả tick/event liên tục thay vì batch OHLCV.
- Cần schema contract chặt giữa nhiều engine.
- Cần tự động quarantine/retention có giao dịch và audit mạnh.
- Reference price không đủ để phân biệt split, currency/unit change và market jump.

Khi đó cần bổ sung snapshot/table format, concurrency control, data contract hoặc quy trình corporate-action riêng; không chỉ tăng số provider.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| Provider empty bị coi là không có dữ liệu | Mã thiếu giá nhưng không có lỗi | Đọc provider log, source chain và landing | “Empty cần phân biệt với thị trường không giao dịch; không được tự nội suy.” |
| Fallback khác source semantics | Giá/giờ khác giữa lần chạy | Kiểm `source`, timezone, adjusted/raw | “Failover tăng availability, không bảo đảm các nguồn giống hệt nhau.” |
| Landing bị đọc như Bronze chính | Dữ liệu invalid vào feature | Kiểm prefix đọc của downstream | “Landing là evidence trước lọc, không phải curated input.” |
| Sai đơn vị lọt vào storage | Giá lệch 1000x, feature hỏng | Xem plausibility/rejection/reference | “Chặn trước partition chính và giữ mẫu rejection để điều tra.” |
| Prefix match nhầm symbol | Chuỗi giá trộn nhiều mã | Kiểm trailing slash trong `symbol_prefix` | “Object prefix phải kết thúc bằng boundary `/`.” |
| Duplicate cùng timestamp | Nhiều dòng một phiên | Kiểm business key và dedupe count | “Dedupe theo symbol/timestamp và ghi count, không silently drop.” |
| Re-stamped bar | Hai timestamp cùng một phiên | Kiểm source/session day/payload | “Exact timestamp dedupe chưa đủ; phải xử lý same-bar theo session/payload.” |
| Restatement không rebuild Silver/Gold | Bronze mới nhưng web cũ | So `updated_records`, changed_since và manifest sau | “Restatement phải lan truyền; chỉ đếm new rows là sai.” |
| Landing không có lineage | Không truy ra run/provider | Kiểm landing JSON và run_id | “Mỗi response cần provenance đủ để điều tra.” |
| Partition sai tháng do timezone | Dữ liệu nằm nhầm partition | So UTC timestamp và session local | “Partition dùng timestamp chuẩn hóa; ngày phiên xử lý ở contract/session layer.” |
| Fallback circuit breaker tắt provider quá sớm | Nhiều symbol fail dây chuyền | Đọc fatal pattern và per-symbol error | “Chỉ lỗi quota/config nên đánh breaker; lỗi một ticker không nói provider chết.” |
| Bronze gọi là immutable tuyệt đối | Provider sửa lịch sử nhưng hệ thống không rebuild | Kiểm version trước/sau và restatement | “Bronze giữ bằng chứng/version flow, nhưng bản hiện hành có thể được restate.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “Provider trả dữ liệu rồi, sao không ghi thẳng Gold?”**

Trả lời: Cần giữ raw evidence, kiểm schema/đơn vị/dedupe và chuẩn hóa phiên trước khi feature. Nếu ghi thẳng Gold, khó truy nguyên provider hay rebuild khi giá bị sửa.

**Câu 2 — “Multi-source failover có làm dữ liệu chính xác hơn không?”**

Trả lời: Nó tăng khả năng có dữ liệu khi một nguồn lỗi. Chính xác hay không vẫn cần source provenance, session alignment và quality checks vì provider có thể khác semantics.

**Câu 3 — “Tại sao lưu landing nếu biết dữ liệu có thể sai?”**

Trả lời: Vì landing là bằng chứng response nhận được để điều tra parser/provider. Dữ liệu sai được cách ly khỏi partition chính; không được dùng landing làm input phân tích.

**Câu 4 — “Bronze append-only hay có overwrite?”**

Trả lời: Bronze flow giữ landing/version và xử lý merge/dedupe/restatement. Không nên nói mọi giá trị hiện hành bất biến tuyệt đối; cần phân biệt bằng chứng cũ với bản đọc hiện tại.

**Câu 5 — “Dedupe theo timestamp có đủ không?”**

Trả lời: Không luôn đủ. Hai provider có thể đóng dấu cùng phiên bằng timestamp khác nhau; cần session-day/payload logic để nhận diện re-stamped same bar mà không xóa tick thật.

**Câu 6 — “Giá nhảy mạnh thì có phải dữ liệu lỗi không?”**

Trả lời: Chưa thể kết luận. Có thể là market jump, split, đổi đơn vị hoặc provider error. Plausibility screen tạo evidence/rejection để điều tra, không tự sửa thành giá hợp lý.

**Câu 7 — “Nếu tất cả rows bị reject thì hệ thống nên ghi zero để downstream chạy?”**

Trả lời: Không. Zero là dữ liệu giả. Bronze phải báo lỗi, giữ landing/rejection evidence và ngăn dữ liệu invalid đi tiếp.

**Câu 8 — “Restatement chỉ sửa một close, sao phải rebuild cả Gold?”**

Trả lời: Indicator rolling/EMA và target của các phiên lân cận có thể đổi. Phạm vi rebuild có thể incremental từ earliest changed session, nhưng phải tính đúng dependency và kiểm checksum.

**Câu 9 — “`ingestion_time` có phải ngày giao dịch không?”**

Trả lời: Không. Nó là lúc hệ thống nhận dữ liệu; timestamp/contract/session calendar mới giúp xác định phiên. Với cutoff, cần xem cả `available_at` nếu provider cung cấp.

**Câu 10 — “Partition theo tháng có nghĩa mỗi tháng là một transaction?”**

Trả lời: Không. Partition chỉ là layout file. Transaction/publication boundary cần cơ chế riêng ở catalog hoặc storage contract.

**Câu 11 — “Circuit breaker làm mất dữ liệu khi provider tạm lỗi không?”**

Trả lời: Nó tạm bỏ qua provider sau các lỗi fatal/config/quota liên tiếp để tránh làm chậm cả batch; sau cooldown sẽ probe lại. Lỗi một symbol không nên làm tắt provider khỏe.

**Câu 12 — “Có nhiều provider thì có thể lấy giá nào có lợi nhất không?”**

Trả lời: Không. Provider được chọn theo chain/policy và phải giữ provenance; chọn tùy ý giá đẹp nhất phá tính tái lập và kiểm chứng.

**Câu 13 — “Bronze đã validate schema thì Silver còn cần làm gì?”**

Trả lời: Bronze kiểm contract đầu vào và plausibility cơ bản; Silver còn chuẩn hóa session, dedupe theo nghiệp vụ, kiểm quan hệ OHLC và tạo quality output cho dữ liệu phân tích.

## 6. Quiz tự kiểm tra

### Câu 1 — Vai trò đúng nhất của Bronze là gì?

A. Chứa feature cuối cùng cho ML.
B. Giữ dữ liệu gần nguồn và bằng chứng ingest trước khi Silver chuẩn hóa.
C. Chứa lịch sử chat.
D. Thay thế Airflow.

**Đáp án: B.**

**Giải thích đúng:** Bronze là raw/landing boundary có schema, source, ingestion và lineage; chưa phải dữ liệu phân tích cuối.

**Vì sao các lựa chọn khác sai:** A là Gold; C thuộc MySQL/Agent; D là orchestration.

### Câu 2 — `Bronze.land()` khác `Bronze.append()` thế nào?

A. `land` ghi response gốc; `append` validate, screen, dedupe và ghi partition.
B. `land` tạo Gold; `append` tạo MySQL.
C. Hai hàm luôn giống hệt.
D. `append` chỉ đọc dữ liệu.

**Đáp án: A.**

**Giải thích đúng:** Landing giữ evidence trước lọc; append tạo dữ liệu Bronze có cấu trúc.

**Vì sao các lựa chọn khác sai:** B đảo ngược layer; C bỏ qua boundary; D sai vì append ghi storage.

### Câu 3 — Tình huống provider trả giá VND thấp hơn lịch sử 1.000 lần

Bước nào nên phát hiện trước partition chính?

A. React chart.
B. Plausibility screen với reference price.
C. AI Agent.
D. MySQL feedback.

**Đáp án: B.**

**Giải thích đúng:** Bronze screen có thể phát hiện sai scale trước khi giá nhiễm downstream.

**Vì sao các lựa chọn khác sai:** A/C/D đến sau hoặc không chịu trách nhiệm ingest validation.

### Câu 4 — Đường dẫn nào đúng quy ước partition?

A. `symbol=AAPL/year=2026/month=09/part-001.parquet`
B. `AAPL/Gold/September.sql`
C. `mysql/AAPL/2026`
D. `bronze?symbol=AAPL`

**Đáp án: A.**

**Giải thích đúng:** Bronze dùng Hive-style path theo symbol/year/month và Parquet.

**Vì sao các lựa chọn khác sai:** B/C/D không phải object layout hiện tại.

### Câu 5 — Vì sao `symbol_prefix` cần dấu `/` cuối?

A. Để Parquet nén tốt hơn.
B. Để `symbol=M/` không khớp nhầm `MA`, `MCD` hoặc `META`.
C. Để MySQL tạo index.
D. Để Airflow retry.

**Đáp án: B.**

**Giải thích đúng:** Object storage tìm theo prefix; dấu `/` xác định ranh giới thư mục của một symbol.

**Vì sao các lựa chọn khác sai:** A/C/D không liên quan đến prefix matching.

### Câu 6 — Landing nên được dùng như thế nào?

A. Là nguồn trực tiếp cho ML.
B. Là bằng chứng response gốc để điều tra, không phải curated input.
C. Là bảng prediction.
D. Là cache UI.

**Đáp án: B.**

**Giải thích đúng:** Landing có thể còn dữ liệu chưa validate; Silver/Gold không nên đọc nó như dữ liệu sạch.

**Vì sao các lựa chọn khác sai:** A/C/D nhầm mục đích và có thể đưa dữ liệu invalid vào hệ thống.

### Câu 7 — `new_records` khác `updated_records` ở điểm nào?

A. `new_records` là số partition; `updated_records` là số provider.
B. `new_records` đo tăng trưởng dữ liệu; `updated_records` bao gồm restatement của rows đã tồn tại.
C. Hai trường luôn bằng nhau.
D. Cả hai chỉ là số lỗi.

**Đáp án: B.**

**Giải thích đúng:** Restatement có thể thêm zero row mới nhưng vẫn phải rebuild downstream.

**Vì sao các lựa chọn khác sai:** A/C/D không phản ánh semantics trong Bronze metadata.

### Câu 8 — Tình huống cùng phiên được provider đóng dấu bằng hai timestamp khác nhau

Cần làm gì?

A. Giữ cả hai mà không kiểm tra.
B. Chỉ dedupe exact timestamp.
C. Dùng session/payload logic để nhận diện same-bar, đồng thời không xóa tick thật.
D. Lấy giá cao hơn.

**Đáp án: C.**

**Giải thích đúng:** Exact timestamp không đủ; dedupe phải phân biệt re-stamped bar với các quan sát intraday thực sự khác nhau.

**Vì sao các lựa chọn khác sai:** A/B có thể tạo double session; D bịa quy tắc chọn giá.

### Câu 9 — Nếu mọi dòng đều bị plausibility reject, kết quả đúng là gì?

A. Ghi các dòng thành giá 0.
B. Ghi partition chính để downstream tự sửa.
C. Giữ landing/rejection evidence và báo lỗi, không ghi Bronze chính.
D. Bỏ qua batch không log.

**Đáp án: C.**

**Giải thích đúng:** Dữ liệu không xác nhận được không được biến thành dữ liệu giả.

**Vì sao các lựa chọn khác sai:** A/B tạo corruption; D làm mất khả năng điều tra.

### Câu 10 — `ingestion_time` biểu thị gì?

A. Luôn là ngày giao dịch.
B. Thời điểm hệ thống nhận dữ liệu.
C. Thời điểm người dùng mở chart.
D. Thời điểm model dự báo.

**Đáp án: B.**

**Giải thích đúng:** Ingestion time là provenance vận hành; session date cần timestamp/session calendar riêng.

**Vì sao các lựa chọn khác sai:** A/C/D là các mốc khác trong pipeline.

### Câu 11 — Fallback chain có ý nghĩa gì?

A. Chọn giá đẹp nhất giữa các nguồn.
B. Thử provider theo policy khi nguồn trước empty/fail phù hợp.
C. Xóa source field để các nguồn giống nhau.
D. Tạo dữ liệu nếu mọi provider lỗi.

**Đáp án: B.**

**Giải thích đúng:** Failover cải thiện availability, không phải synthetic fallback hay tùy ý chọn giá.

**Vì sao các lựa chọn khác sai:** A phá tái lập; C mất provenance; D vi phạm nguyên tắc dữ liệu thật.

### Câu 12 — Vì sao Bronze phải giữ `source`?

A. Để đổi màu bảng.
B. Để biết provider nào cung cấp dòng và điều tra khác biệt giữa nguồn.
C. Để tính phí giao dịch.
D. Để thay `symbol`.

**Đáp án: B.**

**Giải thích đúng:** Source là phần provenance và giúp quality/reconcile giải thích dữ liệu.

**Vì sao các lựa chọn khác sai:** A/C/D không liên quan lineage.

### Câu 13 — Restatement của một phiên cũ có thể ảnh hưởng gì?

A. Chỉ metadata Bronze, không gì khác.
B. Silver, rolling features, target và snapshot đang phục vụ.
C. Chỉ CSS.
D. Chỉ lịch sử chat.

**Đáp án: B.**

**Giải thích đúng:** Thay đổi lịch sử có thể lan truyền qua transform và feature dependency.

**Vì sao các lựa chọn khác sai:** A đánh giá thấp propagation; C/D không phải data path.

### Câu 14 — Partition path có phải transaction không?

A. Có, vì path chứa năm/tháng.
B. Không; path chỉ là layout object, transaction/publication cần cơ chế khác.
C. Có, nếu dùng Pandas.
D. Có, nếu React đọc nó.

**Đáp án: B.**

**Giải thích đúng:** Partition giúp tổ chức và đọc có mục tiêu, không cung cấp atomic commit.

**Vì sao các lựa chọn khác sai:** A/C/D nhầm layout với consistency mechanism.

### Câu 15 — Khi debug giá sai, thứ tự nào hợp lý?

A. Sửa chart trước.
B. Kiểm source/landing/schema/rejection/version rồi mới lần sang Silver/Gold.
C. Lấy giá trung bình từ mọi provider.
D. Xóa Bronze.

**Đáp án: B.**

**Giải thích đúng:** Điều tra phải bắt đầu từ boundary gần nguồn và giữ evidence.

**Vì sao các lựa chọn khác sai:** A không sửa dữ liệu; C phá provenance; D hủy bằng chứng.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Bronze không phải dữ liệu sạch; nó là bằng chứng gần nguồn. Factory chọn provider, landing giữ response gốc, rồi Bronze validate schema, kiểm plausibility, dedupe và ghi Parquet theo symbol/year/month kèm lineage/version. Failover chỉ tăng khả năng lấy dữ liệu, không bảo đảm các nguồn giống nhau. Restatement của phiên cũ phải lan truyền xuống Silver và Gold; chỉ đếm số dòng mới là chưa đủ.”
