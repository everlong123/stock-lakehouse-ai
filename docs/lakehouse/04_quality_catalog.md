# 04 — Quality Gate và Catalog

> **Mục tiêu:** sau khi đọc file này, người mới có thể giải thích Quality Gate kiểm tra gì, phân biệt PASS/WARNING/FAIL với publication, hiểu batch/head/member trong Catalog và trả lời vì sao commit snapshot có compare-and-swap nhưng không phải transaction ACID cho toàn hệ thống.
>
> **Luồng trung tâm:** Gold candidate → Quality Gate → quyết định theo symbol → Catalog ghi batch/membership → commit snapshot → đổi `lake_head` nếu parent còn đúng.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Quality Gate là cổng đánh giá candidate Gold và bằng chứng liên quan: tính hợp lý, khớp giữa các tầng, toàn vẹn, độ mới, source agreement, forming-session và đối chiếu provider theo mẫu. Mỗi symbol có quyết định `PASS`, `WARNING` hoặc `FAIL`. Catalog lưu batch, task attempts, member decisions và current head trong MySQL. Chỉ rows PASS/WARNING mới được đưa vào snapshot đọc; commit dùng transaction SQL và compare-and-swap để không ghi đè một head đã thay đổi.

```text
Gold candidate
      ↓
Quality Gate
  ├─ kiểm tra 1..7
  ├─ PASS / WARNING / FAIL theo symbol
  └─ summary + evidence
      ↓
Catalog.publish()
  ├─ lake_batches
  ├─ lake_members
  ├─ batch status
  └─ lake_head = batch mới nếu parent còn đúng
      ↓
Reader resolve/pin approved versions
```

### Bài toán thực tế

Có ba câu hỏi thường bị gộp nhầm:

1. Candidate có dữ liệu không?
2. Candidate có đạt quality policy không?
3. Snapshot nào đang được API cho phép đọc?

Một batch có thể có 900 mã PASS/WARNING và vài mã FAIL; đó là `PARTIAL_SUCCESS`, không phải toàn universe sạch. Một quality report có thể được tạo nhưng chưa commit; đó không phải head hiện tại. Catalog tồn tại để biến quyết định quality thành một publication boundary có thể truy lại.

## 2. Mental model và luồng dữ liệu

### 2.1. Quality Gate và Catalog là hai lớp khác nhau

```mermaid
flowchart LR
    G["Gold candidate"] --> C1["Quality checks"]
    C1 --> D["Per-symbol decision"]
    D --> R["Quality report"]
    R --> P["Catalog.publish"]
    P --> B["lake_batches"]
    P --> M["lake_members"]
    P --> H["lake_head"]
    H --> S["Approved snapshot"]
```

- Quality Gate trả lời “candidate có đủ điều kiện theo policy không?”.
- Catalog trả lời “bản nào được công bố và reader phải pin bản nào?”.
- `lake_head` là con trỏ publication hiện tại, không phải file Gold và không phải trạng thái Airflow duy nhất.

### 2.2. Bảy nhóm kiểm tra

Theo tài liệu pipeline hiện tại, Quality Gate bao phủ các nhóm:

1. plausibility/tính hợp lý của dữ liệu;
2. khớp giữa Bronze/Silver/Gold;
3. toàn vẹn/schema/contract/checksum;
4. freshness/độ mới theo lịch;
5. source agreement/đối chiếu nguồn;
6. forming session/nến chưa chốt;
7. sampled provider comparison.

Nếu không xác định đủ mã lỗi, partition không đọc được, benchmark bị cách ly hoặc kiểm tra bắt buộc không thực hiện được, không nên công bố như batch hoàn chỉnh.

### 2.3. Bước đọc/ghi của Quality và Catalog

| Bước | Thành phần | Đọc | Ghi/kết quả | Câu hỏi kiểm chứng |
|---|---|---|---|---|
| 1 | Quality input | Gold candidate, Bronze/Silver evidence, provider sample | Check detail | Candidate có đủ input không? |
| 2 | Per-symbol decision | check results | PASS/WARNING/FAIL + details | Mã nào fail, vì sao? |
| 3 | Batch summary | toàn bộ decisions | symbols, counts, status | Có đủ membership không? |
| 4 | Catalog begin | current `lake_head`, run id | `lake_batches` PROCESSING | Parent batch là gì? |
| 5 | Catalog members | approved/failed rows | `lake_members` | Version nào được phép đọc? |
| 6 | Commit transaction | parent/head/batch | status + committed time | CAS có còn đúng không? |
| 7 | Reader resolve | head hoặc pinned batch | symbol → Gold version | API có đọc approved member không? |

### 2.4. Các trạng thái publication

- `PASS`: mã đạt kiểm tra.
- `WARNING`: mã có cảnh báo nhưng policy cho phép đọc.
- `FAIL`: mã bị loại khỏi snapshot mới.
- `SUCCESS`: tất cả rows được approve.
- `PARTIAL_SUCCESS`: có rows approve và có rows fail.
- `FAILED`: không có approved member hoặc publication không đủ điều kiện.

Một batch `PARTIAL_SUCCESS` có thể là kết quả hợp lệ của policy phục vụ từng mã, nhưng dashboard/system status phải hiển thị coverage và failure details. Không thay mã FAIL bằng Gold cũ trong cùng snapshot nếu policy nói không làm vậy.

### 2.5. Catalog tables và ý nghĩa

| Bảng | Ý nghĩa |
|---|---|
| `lake_head` | Một dòng current snapshot pointer. |
| `lake_batches` | batch id, run id, parent, started/committed, status, summary. |
| `lake_members` | snapshot + symbol + instrument + version + decision + details. |
| `lake_tasks` | stage/attempt/status/duration/metrics của batch. |
| `lake_prediction_evidence` | Liên kết prediction với snapshot/version/evidence kind. |

Catalog không chứa toàn bộ rows OHLCV/feature. Nó là SQL publication/control plane cho object data.

### 2.6. `publish()` và compare-and-swap

Logic publication khái quát:

```text
begin(run_id)
  → khóa/đọc current parent
  → tạo batch PROCESSING

publish(key, rows, summary)
  → chỉ chấp nhận decision PASS/WARNING/FAIL
  → kiểm membership đủ đúng danh sách symbols
  → kiểm approved row có Gold version
  → transaction:
       ghi members
       cập nhật batch status/committed
       đổi head nếu head hiện tại vẫn == parent
```

Nếu hai batch cùng parent cùng publish, batch đầu đổi head trước; batch sau thấy parent không còn current và bị từ chối/stale. Đây là compare-and-swap giúp tránh last-writer-wins âm thầm.

### 2.7. Idempotency và retry

`batch_id(run_id)` tạo ID ổn định từ run ID. Nếu cùng run gọi commit lại sau khi đã committed, code có thể trả status hiện có thay vì tạo snapshot thứ hai. Đây là idempotency theo run, không phải bảo đảm mọi side effect bên ngoài catalog idempotent.

Airflow retry task vẫn có thể chạy lại provider/object write; từng stage cần run ID, version và cleanup/retention policy phù hợp. Không suy ra “Airflow retry an toàn” chỉ từ việc catalog commit idempotent.

### 2.8. Resolve/pin snapshot

Reader có thể:

- đọc current head nếu không truyền key/cutoff;
- pin theo `ANCHOR_PIN_RUN` để các consumer trong một DAG run cùng đọc batch;
- resolve historical batch theo cutoff nếu batch đã committed;
- chỉ lấy members có decision PASS/WARNING.

Nếu không có approved snapshot hoặc member mapping rỗng, reader phải báo lỗi thay vì đọc candidate tùy ý.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Catalog

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Catalog tables/functions | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) | `begin`, `publish`, `resolve`, `pin`, `record_evidence`. |
| Catalog schema | [`backend/alembic/versions/`](../../backend/alembic/versions/) | Migration cho `lake_head`, batches, members, tasks, evidence. |
| Run ID | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) | `batch_id(run_id)` và parent relation. |
| Snapshot tools | [`backend/scripts/manage_snapshot.py`](../../backend/scripts/manage_snapshot.py) | inspect/apply/rollback theo head/checksum. |
| Retention audit | [`backend/scripts/audit_retention.py`](../../backend/scripts/audit_retention.py) | tham chiếu manifest/head và orphan review. |

### 3.2. Quality

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Rules | [`backend/app/core/quality_gate.py`](../../backend/app/core/quality_gate.py) | kiểm tra, statuses và evidence. |
| Service/report | [`backend/app/services/quality_gate_service.py`](../../backend/app/services/quality_gate_service.py) | lưu history/cursor/report. |
| Publication quality | [`backend/app/services/publication_quality.py`](../../backend/app/services/publication_quality.py) | session/source/freshness checks. |
| DAG stage | [`orchestration/dags/lakehouse_daily.py`](../../orchestration/dags/lakehouse_daily.py) | thứ tự quality → commit → consumers. |
| Tests | [`backend/tests/test_managed_pipeline.py`](../../backend/tests/test_managed_pipeline.py), [`test_lakehouse_publication.py`](../../backend/tests/test_lakehouse_publication.py) | failure/commit/head behavior. |

### 3.3. Pattern cú pháp cần hiểu

#### a. SQLAlchemy Core table + transaction

`sa.Table(...)` mô tả catalog control tables; `with engine.begin() as conn:` tạo transaction cho các insert/update publication. Đây là transaction SQL, không bao trùm object writes đã xảy ra ngoài MySQL.

#### b. `with_for_update()`

`current(conn, lock=True)` khóa row `lake_head` trong transaction. Lock giúp đọc parent ổn định khi begin/publish; compare-and-swap ở update vẫn là lớp kiểm cuối.

#### c. Membership completeness

`publish()` kiểm `len(rows)` và tập symbols khớp `summary["symbols"]`. Đây là invariant chống commit batch thiếu thành viên nhưng giả vờ là snapshot đầy đủ.

#### d. Approved filter

`resolve()` chỉ dựng mapping từ members decision PASS/WARNING và batch committed. Reader không nên tự filter candidate bằng cách list object; catalog là source of truth cho publication.

#### e. Compare-and-swap predicate

Update head có điều kiện `head.id == 1` và head hiện tại vẫn bằng parent. `rowcount != 1` nghĩa concurrent publication/stale batch, không nên retry mù mà không rebase/đọc head mới.

### 3.4. Cách điều tra “API đang đọc snapshot nào?”

1. Lấy `ANCHOR_PIN_RUN`/request context nếu có.
2. Tính/đọc batch key tương ứng.
3. Resolve batch và xem `lake_batches.status/committed`.
4. Xem `lake_members` của symbol: decision, version, details.
5. Mở Gold manifest/version tương ứng trong MinIO.
6. So `checked_at`, `head` và API response timestamp.
7. Không chỉ list object mới nhất rồi kết luận.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao cần Catalog sau Quality Gate?

Quality report là kết quả kiểm tra; Catalog là publication contract. Tách hai lớp cho phép giữ candidate/report để audit nhưng chỉ đổi head khi membership đầy đủ và approved.

**Đánh đổi:** thêm SQL schema, transaction, migrations và quản trị head. Nhưng nếu không có catalog, reader phải đoán từ filenames/timestamp và dễ đọc nửa batch.

### 4.2. Vì sao cho phép PARTIAL_SUCCESS?

Universe lớn và provider có thể lỗi theo symbol. Cho phép các mã PASS/WARNING phục vụ tiếp tục tăng availability, trong khi mã FAIL bị cách ly.

**Đánh đổi:** snapshot không đại diện đầy đủ toàn universe; UI/report phải công bố coverage và không dùng số mã approved để nói toàn thị trường đã cập nhật.

### 4.3. Vì sao compare-and-swap thay vì last writer wins?

Hai batch có thể chạy từ cùng parent nhưng dữ liệu khác. Last writer wins làm batch đến sau âm thầm thay head dù chưa rebase trên snapshot mới. CAS buộc batch stale dừng để người vận hành xử lý.

**Đánh đổi:** cần retry/rebase rõ ràng và có thể làm batch fail dù quality tốt. Đây là cái giá của publication consistency.

### 4.4. Vì sao Catalog không bao trùm mọi object write?

Object store và MySQL không có transaction chung trong thiết kế hiện tại. Catalog chỉ tạo publication boundary: object version phải được ghi và kiểm tra trước; SQL commit quyết định version nào được tham chiếu.

**Đánh đổi:** có thể có orphan/candidate object khi lỗi giữa các bước; cần audit retention/quarantine, không xóa mù.

### 4.5. Khi nào Catalog hiện tại không đủ?

- Cần atomic commit giữa nhiều bucket/object và SQL.
- Cần snapshot toàn bộ hệ thống, gồm Bronze/Silver/Gold/ML/API output.
- Nhiều writer/consumer cần transaction table-level mạnh hơn.
- Cần time travel/query theo transaction timestamp ở cấp bảng.
- Cần authorization/approval workflow nhiều người ở publication.

Khi đó cần mở rộng transaction protocol/table format/approval system; không chỉ thêm cột status.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| Quality report nhưng head không đổi | UI vẫn đọc snapshot cũ | So report batch với `lake_head` | “Quality và publication là hai bước; report chưa commit thì chưa serving.” |
| Candidate bị reader đọc | Dữ liệu chưa approved xuất hiện | Kiểm `resolve/pin` và member decisions | “Reader chỉ dùng committed PASS/WARNING members.” |
| Snapshot thiếu symbol | Coverage giả cao | Kiểm membership completeness | “Publish phải kiểm đủ danh sách symbols, không commit partial membership im lặng.” |
| Hai batch cùng parent | Head bị ghi đè | Kiểm parent/CAS/rowcount | “Batch stale phải rebase, không last-writer-wins.” |
| Batch status SUCCESS nhưng member fail | Semantics status sai | Kiểm approved count/status mapping | “Có member fail thì phải PARTIAL_SUCCESS hoặc FAILED theo policy.” |
| Object write lỗi sau SQL commit | Head trỏ object thiếu | Kiểm thứ tự write/commit/checksum | “Object và SQL không có transaction chung; cần pre-commit verification và audit.” |
| `ANCHOR_PIN_RUN` sai | Consumer đọc batch khác | Kiểm run id → batch id → version | “Pin phải nhất quán trong một DAG run; biến sai là lỗi vận hành.” |
| Retry tạo nhiều version | Storage phình/orphan | Kiểm run_id/write_id/catalog refs | “Idempotency commit không tự dọn mọi object retry.” |
| Resolve historical cutoff sai | Đọc batch chưa committed | Kiểm `committed <= cutoff` và approved members | “Chỉ resolve batch đã commit trước cutoff.” |
| Xóa orphan khi còn writer | Mất dữ liệu đang được tham chiếu | Dừng writer + audit retention trước | “Quarantine/xóa phải theo plan và kiểm lại head/member refs.” |
| WARNING bị hiển thị như full pass | Người dùng hiểu sai coverage | Kiểm details/status UI | “WARNING đọc được nhưng cần hiển thị cảnh báo.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “Quality Gate pass thì head tự đổi đúng không?”**

Trả lời: Không nhất thiết. Quality tạo decision/report; Catalog commit mới ghi members và đổi head nếu batch đầy đủ, parent còn đúng và publication transaction thành công.

**Câu 2 — “Catalog có lưu toàn bộ dữ liệu Gold không?”**

Trả lời: Không. Catalog lưu control metadata/membership/version mapping trong MySQL; rows Gold vẫn ở object storage.

**Câu 3 — “`PARTIAL_SUCCESS` có phải pipeline thất bại không?”**

Trả lời: Đó là trạng thái có mã được approve và mã bị loại theo policy. Nó có thể được serving cho phần approved, nhưng không được tuyên bố toàn universe thành công.

**Câu 4 — “Tại sao không cho batch sau ghi đè head batch trước?”**

Trả lời: Vì batch sau có thể xây từ parent cũ; last-writer-wins phá tính nhất quán. Compare-and-swap buộc rebase khi parent đã đổi.

**Câu 5 — “Transaction Catalog có rollback được MinIO không?”**

Trả lời: Không tự động. SQL head/members có thể rollback trong transaction; object đã ghi cần retention/quarantine/version lifecycle riêng.

**Câu 6 — “Nếu member FAIL thì có giữ Gold cũ cho mã đó không?”**

Trả lời: Theo policy hiện tại, FAIL bị loại khỏi snapshot mới, không tự thay bằng giá cũ. Reader phải nêu thiếu/failed thay vì che lỗi.

**Câu 7 — “Head là bản mới nhất theo thời gian phải không?”**

Trả lời: Head là publication pointer được commit, không phải object có mtime mới nhất. Candidate/file mồ côi có thể mới hơn nhưng không được đọc.

**Câu 8 — “Idempotent run nghĩa retry không có side effect nào?”**

Trả lời: Không. Catalog commit cùng run có thể không tạo snapshot thứ hai, nhưng provider/object writes/logs vẫn cần policy idempotency/retention.

**Câu 9 — “Có thể đọc historical snapshot theo cutoff không?”**

Trả lời: Có nếu batch đã committed trước cutoff và còn members/version/object được giữ; không phải mọi lịch sử cũ đều có bằng chứng đầy đủ.

**Câu 10 — “Vì sao phải lưu `lake_tasks`?”**

Trả lời: Để biết stage/attempt/status/duration/metrics của batch, giúp phân biệt quality failure, timeout, retry và thiếu coverage khi audit.

## 6. Quiz tự kiểm tra

### Câu 1 — Quality Gate khác Catalog ở đâu?

A. Quality đánh giá candidate; Catalog công bố mapping/head.
B. Hai cái đều là Parquet.
C. Catalog tính RSI.
D. Quality lưu chat.

**Đáp án: A.**

**Giải thích đúng:** Một lớp tạo decision/evidence, lớp kia tạo publication control plane.

**Vì sao các lựa chọn khác sai:** B/C/D nhầm trách nhiệm.

### Câu 2 — `PASS`, `WARNING`, `FAIL` là gì?

A. Model names.
B. Per-symbol quality decisions.
C. HTTP methods.
D. Partition months.

**Đáp án: B.**

**Giải thích đúng:** Decisions xác định member nào được approve/loại.

**Vì sao các lựa chọn khác sai:** Không thuộc model/API/layout.

### Câu 3 — Snapshot `PARTIAL_SUCCESS` nghĩa gì?

A. Mọi symbol pass.
B. Có approved symbols và failed symbols.
C. Không có dữ liệu.
D. Airflow chưa chạy.

**Đáp án: B.**

**Giải thích đúng:** Partial publication phục vụ phần đạt nhưng phải công bố coverage.

**Vì sao các lựa chọn khác sai:** A là SUCCESS; C/D không suy ra.

### Câu 4 — `lake_head` là gì?

A. File OHLCV mới nhất.
B. Publication pointer đến snapshot hiện hành.
C. Model head layer.
D. UI route.

**Đáp án: B.**

**Giải thích đúng:** Reader dùng head để resolve approved member/version.

**Vì sao các lựa chọn khác sai:** A/C/D không phải semantics catalog.

### Câu 5 — Vì sao `publish()` kiểm membership completeness?

A. Để tránh commit batch thiếu symbol nhưng giả là đầy đủ.
B. Để tăng số Parquet.
C. Để train LSTM.
D. Để cache frontend.

**Đáp án: A.**

**Giải thích đúng:** Summary symbols và rows phải khớp trước publication.

**Vì sao các lựa chọn khác sai:** B/C/D không liên quan invariant.

### Câu 6 — Compare-and-swap bảo vệ điều gì?

A. Màu chart.
B. Không cho batch stale ghi đè head đã đổi.
C. Không cho provider retry.
D. Không cho Silver validate.

**Đáp án: B.**

**Giải thích đúng:** Head update chỉ thành công nếu parent vẫn là current.

**Vì sao các lựa chọn khác sai:** A/C/D khác lớp.

### Câu 7 — Tình huống hai batch cùng parent

Batch thứ hai nên làm gì khi head đã đổi?

A. Ghi đè head.
B. Báo stale/rebase từ head mới.
C. Xóa batch đầu.
D. Đọc candidate của batch đầu như committed.

**Đáp án: B.**

**Giải thích đúng:** CAS ngăn last-writer-wins và yêu cầu xử lý concurrency rõ.

**Vì sao các lựa chọn khác sai:** A/C phá consistency; D nhầm candidate/publication.

### Câu 8 — Catalog có transaction với MinIO không?

A. Có mặc định.
B. Không; transaction SQL chỉ bao trùm catalog records/head, object writes cần protocol riêng.
C. Có nếu file là Parquet.
D. Có nếu React refresh.

**Đáp án: B.**

**Giải thích đúng:** Hai hệ thống storage không có transaction chung trong thiết kế hiện tại.

**Vì sao các lựa chọn khác sai:** A/C/D không tạo distributed transaction.

### Câu 9 — Reader nên lấy member nào?

A. Mọi object list mới nhất.
B. Members của committed batch có decision PASS/WARNING.
C. Candidate bất kỳ.
D. Rows có mtime lớn nhất.

**Đáp án: B.**

**Giải thích đúng:** Catalog là publication source of truth.

**Vì sao các lựa chọn khác sai:** A/C/D có thể đọc object chưa approve/stale.

### Câu 10 — `ANCHOR_PIN_RUN` dùng làm gì?

A. Pin consumer vào batch/run cụ thể.
B. Chọn CSS theme.
C. Tạo user UUID.
D. Đổi provider.

**Đáp án: A.**

**Giải thích đúng:** Consumer sau commit cùng DAG run cần đọc cùng snapshot.

**Vì sao các lựa chọn khác sai:** B/C/D là config khác.

### Câu 11 — Commit idempotent theo `run_id` nghĩa gì?

A. Mọi object retry biến mất.
B. Commit cùng batch đã committed không tạo publication thứ hai.
C. Quality luôn pass.
D. Provider không bao giờ timeout.

**Đáp án: B.**

**Giải thích đúng:** Idempotency scope là catalog publication của run, không phải mọi side effect.

**Vì sao các lựa chọn khác sai:** A/C/D phóng đại guarantee.

### Câu 12 — Nếu report quality có nhưng `head` cũ, điều gì đúng?

A. API phải đọc report như data.
B. Candidate/report chưa được commit hoặc commit thất bại; serving vẫn ở head cũ.
C. Catalog không cần.
D. Xóa head.

**Đáp án: B.**

**Giải thích đúng:** Quality và publication là các bước riêng.

**Vì sao các lựa chọn khác sai:** A nhầm report với data; C/D sai vận hành.

### Câu 13 — Historical resolve cần điều kiện nào?

A. Object có mtime cũ.
B. Batch committed trước cutoff và member/version approved còn tồn tại.
C. React có cache.
D. Gemini chọn version.

**Đáp án: B.**

**Giải thích đúng:** Historical read cần publication evidence và artifact retention.

**Vì sao các lựa chọn khác sai:** A/C/D không đủ bằng chứng.

### Câu 14 — Vì sao lưu `lake_tasks`?

A. Theo dõi stage/attempt/status/duration/metrics.
B. Lưu giá close.
C. Chọn model forecast.
D. Vẽ candlestick.

**Đáp án: A.**

**Giải thích đúng:** Task audit giúp phân tích retry/failure/latency.

**Vì sao các lựa chọn khác sai:** B/C/D thuộc layer khác.

### Câu 15 — Cách kiểm tra API đang dùng version nào?

A. Xem màu chart.
B. Resolve head/pinned batch → lake_members symbol → Gold manifest/version.
C. Chọn file lớn nhất.
D. Hỏi Agent.

**Đáp án: B.**

**Giải thích đúng:** Phải lần theo publication pointer và member mapping.

**Vì sao các lựa chọn khác sai:** A/C/D không phải source of truth.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Quality Gate đánh giá Gold candidate và tạo PASS/WARNING/FAIL; Catalog mới ghi batch, member, committed status và đổi head bằng compare-and-swap. Reader chỉ dùng member PASS/WARNING của batch đã commit, không đọc file mới nhất theo mtime. Publication có thể PARTIAL_SUCCESS, và transaction SQL của Catalog không phải transaction ACID chung với MinIO.”
