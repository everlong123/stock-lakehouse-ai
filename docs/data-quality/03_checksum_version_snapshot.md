# 03 — Checksum, Version và Snapshot

> **Mục tiêu:** hiểu checksum chứng minh điều gì, version khác snapshot/head ra sao, và cách tái hiện đúng một Gold row hoặc forecast mà không đọc nhầm dữ liệu hiện hành.

## 1. Tóm tắt 30 giây và bài toán thực tế

Checksum là dấu vân tay của dữ liệu/contract để phát hiện thay đổi; version là ID của artifact/Gold manifest; snapshot là tập các version được catalog approve; `head` là con trỏ snapshot đang phục vụ. Chúng liên quan nhưng không đồng nghĩa.

```text
Gold rows
  → digest(columns + logical row values)
  → data_version / manifest
  → Quality Gate
  → Catalog members(snapshot → symbol → version)
  → lake_head
  → API/forecast/trace đọc đúng version
```

## 2. Mental model và luồng dữ liệu

### 2.1. Bốn tầng định danh

| Khái niệm | Trả lời câu hỏi |
|---|---|
| Checksum/digest | Nội dung frame có đổi so với reference không? |
| Data version | Artifact/manifest Gold nào chứa rows này? |
| Snapshot | Tập symbol-version nào được approve cùng publication? |
| Head | Snapshot nào đang là current serving pointer? |

Một version có thể được dùng trong nhiều snapshot; một snapshot có nhiều symbol version; head chỉ trỏ một snapshot current.

### 2.2. Tái hiện một forecast

```mermaid
flowchart LR
    P["Prediction row"] --> V["data_version + model_version"]
    V --> M["Gold manifest/version"]
    M --> R["Gold rows + contract + input ranges"]
    R --> C["checksum/digest verify"]
    C --> T["session trace / scoring replay"]
```

Không dùng current head thay cho `prediction.data_version` khi mục tiêu là tái hiện forecast cũ. Current Gold có thể đã restated hoặc được rebuild.

### 2.3. Digest trong contracts

`contracts.digest(frame)` chuẩn hóa index/timestamp và hash tên columns cùng logical row hashes. Mục tiêu là ổn định qua Parquet round-trip và phát hiện payload/column order/row value thay đổi.

Checksum không trả lời:

- provider ban đầu có đúng không;
- phiên có phải giao dịch thật không;
- source có đúng issuer không;
- model có dự báo tốt không.

Nó chỉ là evidence integrity/reproducibility trong pipeline.

### 2.4. Snapshot publication

Catalog lưu:

```text
lake_batches: batch, parent, status, committed
lake_members: snapshot, symbol, version, decision, details
lake_head: current snapshot id
```

`resolve()` chỉ trả version của batch đã committed và member PASS/WARNING. `pin()` dùng `ANCHOR_PIN_RUN` hoặc current head. Nếu member FAIL, version không được đưa vào approved mapping.

### 2.5. Version history và retention

`session_trace.history()` có thể liệt kê versions được tham chiếu bởi snapshot, prediction hoặc current published path. Một version cũ chỉ replay được khi:

- catalog/forecast còn reference;
- manifest còn tồn tại;
- partition object còn tồn tại;
- input lineage/contract đủ để đọc.

Không xóa file cũ chỉ vì không phải head mới nhất. Retention audit cần kiểm references, head, members, prediction evidence và writer state.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Digest/contracts | [`backend/app/lakehouse/contracts.py`](../../backend/app/lakehouse/contracts.py) |
| Version ID/input ranges | [`backend/app/lakehouse/versioning.py`](../../backend/app/lakehouse/versioning.py) |
| Gold manifest/version | [`backend/app/lakehouse/gold.py`](../../backend/app/lakehouse/gold.py) |
| Catalog snapshot | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) |
| Prediction data_version | [`backend/app/database/models/prediction.py`](../../backend/app/database/models/prediction.py) |
| Snapshot management | [`backend/scripts/manage_snapshot.py`](../../backend/scripts/manage_snapshot.py) |
| Retention audit | [`backend/scripts/audit_retention.py`](../../backend/scripts/audit_retention.py) |

### Pattern cần hiểu

- `digest()` hash logical values, không hash mtime đơn thuần.
- `data_version` được lưu trong forecast/prediction để liên kết input.
- Snapshot member mapping là immutable publication record; version có thể được reuse.
- Compare-and-swap bảo vệ head nhưng không rollback object store tự động.
- Checksum mismatch là signal phải dừng/review, không tự overwrite bằng current data.

## 4. Tư duy thiết kế và trade-off

### Vì sao cần cả checksum lẫn version?

Version nói “đọc artifact nào”; checksum nói “artifact có còn đúng nội dung expected không”. Chỉ version không phát hiện object bị đổi; chỉ checksum không nói membership/publication.

### Vì sao snapshot không chỉ là một timestamp?

Các symbol có thể có version khác nhau nhưng cùng batch publication; membership table ghi chính xác symbol→version và decision. Timestamp đơn lẻ không đủ để tái hiện universe.

### Trade-off

Thêm checksum/version/catalog tăng metadata và chi phí kiểm tra, đồng thời cần retention cẩn thận. Đổi lại, có thể audit/replay/rollback có căn cứ hơn việc đọc “latest”.

### Khi nào chưa đủ?

Không có transaction chung giữa object store và MySQL; crash giữa write và commit vẫn có orphan/candidate objects. Checksum cũng không đảm bảo dữ liệu provider đúng. Cần source verification và operational audit bổ sung.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Checksum khớp | Chỉ chứng minh integrity so với reference, không chứng minh provider đúng. |
| Current head khác forecast version | Dùng version forecast để replay, không dùng head hiện tại. |
| Version còn trong DB nhưng object mất | Không replay được; retention/audit đã vi phạm. |
| Snapshot commit rollback | SQL head/members có thể rollback; object cleanup cần quy trình riêng. |
| Version reuse nhiều snapshot | Bình thường nếu nội dung cùng artifact; phải xem snapshot context/decision. |
| Mtime mới hơn | Không đủ để serving; candidate có thể mới nhưng chưa approved. |

**Câu hỏi gài:** “Có checksum rồi, tại sao còn cần lineage?”

> Checksum biết nội dung có đổi, lineage biết nội dung đến từ input/version/source nào. Một cái là integrity, một cái là provenance; cần cả hai để tái hiện.

## 6. Quiz tự kiểm tra

### Câu 1 — Checksum chủ yếu chứng minh gì?

A. Model sinh lời.
B. Payload/contract khớp reference và phát hiện thay đổi.
C. Provider luôn đúng.
D. Snapshot đã commit.

**Đáp án: B.**

**Giải thích đúng:** Checksum là integrity evidence.

**Vì sao lựa chọn khác sai:** A/C/D thuộc đánh giá khác.

### Câu 2 — `data_version` dùng để làm gì?

A. Liên kết forecast/Gold row với artifact input cụ thể.
B. Đổi theme.
C. Đếm user.
D. Chọn HTTP method.

**Đáp án: A.**

**Giải thích đúng:** Version là khóa replay.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 3 — Snapshot là gì?

A. Một row OHLCV.
B. Tập symbol-version được catalog approve.
C. Một API timeout.
D. Một provider.

**Đáp án: B.**

**Giải thích đúng:** Snapshot là publication membership.

**Vì sao lựa chọn khác sai:** A/C/D sai tầng.

### Câu 4 — Head là gì?

A. Current snapshot pointer.
B. Close price.
C. Model head layer.
D. Cache key.

**Đáp án: A.**

**Giải thích đúng:** Reader dùng head để resolve current publication.

**Vì sao lựa chọn khác sai:** B/C/D nhầm khái niệm.

### Câu 5 — Tái hiện forecast cũ nên đọc gì trước?

A. Current Gold latest.
B. Prediction `data_version`/model version và manifest tương ứng.
C. Frontend cache.
D. Provider random.

**Đáp án: B.**

**Giải thích đúng:** Replay cần đúng historical input.

**Vì sao lựa chọn khác sai:** A có thể đã restated; C/D không đủ.

### Câu 6 — Checksum mismatch nên làm gì?

A. Bỏ qua.
B. Dừng/review và tìm nguyên nhân transport/version/storage.
C. Đổi checksum cho khớp.
D. Dùng giá trung bình.

**Đáp án: B.**

**Giải thích đúng:** Mismatch là signal integrity failure.

**Vì sao lựa chọn khác sai:** A/C/D che lỗi hoặc tạo dữ liệu.

### Câu 7 — Vì sao snapshot cần members table?

A. Để mapping symbol→version→decision.
B. Để lưu CSS.
C. Để train model.
D. Để giữ provider API key.

**Đáp án: A.**

**Giải thích đúng:** Timestamp/head không đủ tái hiện membership.

**Vì sao lựa chọn khác sai:** B/C/D sai mục đích.

### Câu 8 — Version cũ có thể replay khi nào?

A. Chỉ cần row DB còn.
B. Còn reference, manifest, object và metadata cần thiết.
C. Chỉ cần mtime.
D. Khi Gemini nhớ.

**Đáp án: B.**

**Giải thích đúng:** Replay cần artifact tồn tại đầy đủ.

**Vì sao lựa chọn khác sai:** A/C/D không đủ.

### Câu 9 — Snapshot commit có rollback MinIO tự động không?

A. Có.
B. Không; SQL publication và object lifecycle tách nhau.
C. Có nếu Parquet.
D. Có nếu checksum.

**Đáp án: B.**

**Giải thích đúng:** Không có transaction chung.

**Vì sao lựa chọn khác sai:** C/D không tạo rollback protocol.

### Câu 10 — Version reuse trong nhiều snapshot có luôn là lỗi không?

A. Không; có thể cùng artifact được approve ở nhiều snapshot.
B. Có luôn.
C. Chỉ lỗi khi API 200.
D. Chỉ lỗi khi có MySQL.

**Đáp án: A.**

**Giải thích đúng:** Cần xem context/membership, không chỉ ID reuse.

**Vì sao lựa chọn khác sai:** B/C/D quá mức.

### Câu 11 — Checksum có thay source verification không?

A. Có.
B. Không; checksum không chứng minh provider đúng.
C. Có nếu SHA-256.
D. Có nếu audit full.

**Đáp án: B.**

**Giải thích đúng:** Integrity khác external correctness.

**Vì sao lựa chọn khác sai:** A/C/D nhầm phạm vi.

### Câu 12 — Vì sao không chọn object mtime mới nhất?

A. Vì có thể là candidate/orphan chưa approved.
B. Vì mtime luôn sai.
C. Vì Parquet không có mtime.
D. Vì React cấm.

**Đáp án: A.**

**Giải thích đúng:** Publication truth là catalog.

**Vì sao lựa chọn khác sai:** B/C/D không đúng.

### Câu 13 — Lineage bổ sung gì cho checksum?

A. Provenance/source/input dependency.
B. UI color.
C. Fee.
D. Model accuracy.

**Đáp án: A.**

**Giải thích đúng:** Lineage trả lời dữ liệu đến từ đâu.

**Vì sao lựa chọn khác sai:** B/C/D khác mục tiêu.

### Câu 14 — Nếu current head đổi sau forecast, scoring nên làm gì?

A. Dùng head mới nhất bất kể.
B. Giữ forecast input version để tái hiện và scoring theo evidence phù hợp.
C. Xóa forecast.
D. Đổi predicted value.

**Đáp án: B.**

**Giải thích đúng:** Không sửa historical evidence theo current data.

**Vì sao lựa chọn khác sai:** A/C/D phá reproducibility.

### Câu 15 — Retention audit phải kiểm gì?

A. Chỉ file cũ hơn 30 ngày.
B. References từ head/member/prediction/manifest trước khi quarantine.
C. Chỉ dung lượng.
D. Chỉ số dòng.

**Đáp án: B.**

**Giải thích đúng:** File không phải head vẫn có thể được tham chiếu replay.

**Vì sao lựa chọn khác sai:** A/C/D thiếu dependency.

## Ghi nhớ trước khi thuyết trình

> “Checksum là integrity, version là artifact identity, snapshot là approved membership và head là current pointer. Tái hiện forecast phải dùng data_version của prediction, không đọc Gold hiện tại tùy ý. Checksum không chứng minh provider đúng và catalog transaction không rollback object store tự động; retention phải kiểm reference trước khi quarantine.”
