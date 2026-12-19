# 05 — Runbook vận hành và phục hồi

> **Mục tiêu:** có một quy trình an toàn để theo dõi DAG, xử lý Gold/MySQL/MinIO failure, kiểm tra snapshot và khôi phục mà không xóa bằng chứng hoặc công bố dữ liệu chưa được kiểm tra.

## 1. Tóm tắt 30 giây và bài toán thực tế

Runbook vận hành không bắt đầu bằng “retry tất cả”. Trước hết phải xác định failure nằm ở scheduler, task/container, provider, MinIO, MySQL, quality decision hay publication transaction. Sau đó giữ head cũ, dừng writer cạnh tranh nếu cần, kiểm tra evidence/checksum, rerun đúng stage hoặc restore snapshot bằng expected head.

```text
Phát hiện lỗi
   ↓
Xác định plane: Airflow / provider / MinIO / MySQL / data quality
   ↓
Giữ snapshot head cũ, không đọc candidate tùy ý
   ↓
Đọc logs + task state + batch/member + quality/lineage
   ↓
Sửa nguyên nhân / phục hồi dịch vụ
   ↓
Retry stage hoặc tạo run mới
   ↓
Quality Gate → commit CAS → verify head/API
   ↓
Retention audit/quarantine sau cùng
```

## 2. Mental model và luồng vận hành

### 2.1. Bốn trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
|---|---|
| Scheduler unhealthy | Airflow heartbeat/status không cập nhật; chưa biết task có chạy. |
| Task failed | Job/container trả lỗi hoặc timeout; stage chưa hoàn tất. |
| Quality failed/unavailable | Dữ liệu/candidate có vấn đề hoặc check không chạy được; không nên commit. |
| Publication committed | Catalog đã ghi members/head; snapshot mới có thể serving. |

Airflow UI xanh/đỏ chỉ là một tín hiệu. Cần ghép với `lake_head`, batch status, quality report và storage availability.

### 2.2. Quy trình theo loại sự cố

```mermaid
flowchart TD
    A["Alert/task failed"] --> B{"Failure plane"}
    B -->|scheduler| S["Check heartbeat/DAG state"]
    B -->|provider/data| P["Inspect source/landing/quality"]
    B -->|MinIO| M["Check storage health/object access"]
    B -->|MySQL| DB["Check connection/catalog transaction"]
    B -->|Gold/quality| G["Check stage logs/contract/checksum"]
    S --> R["Restore service / rerun"]
    P --> R
    M --> R
    DB --> R
    G --> R
    R --> V["Verify head/member/version"]
    V --> C{"Publication valid?"}
    C -->|yes| U["Serve + monitor"]
    C -->|no| H["Keep old head / investigate"]
```

### 2.3. Checklist khi DAG task fail

1. Ghi `dag_run_id`, task id, attempt, start/end và exit/error.
2. Xác định task upstream/downstream nào đã chạy; không giả định task sau đã chạy.
3. Kiểm logs container và `scheduled_jobs.log`.
4. Kiểm MinIO/MySQL connectivity riêng.
5. Kiểm batch id/parent/head nếu catalog đã `begin`.
6. Kiểm object/manifest đã ghi trước crash.
7. Không xóa candidate/orphan trước retention audit.
8. Sửa nguyên nhân, retry đúng stage hoặc tạo run mới.
9. Kiểm Quality Gate và commit status.
10. Kiểm API/snapshot/lineage sau publication.

### 2.4. Gold failure runbook

```text
Gold task failed
  → xác nhận quality_gate/commit chưa chạy
  → lấy head cũ làm serving baseline
  → đọc batch stage payload và object manifests
  → kiểm memory/contract/Silver input/benchmark checksum
  → sửa lỗi
  → rerun Gold trong run phù hợp
  → quality_gate
  → commit_snapshot
  → verify head changed + approved members
```

Nếu Gold fail do một symbol, xác định stage có trả per-symbol error hay exception toàn stage. Chỉ trường hợp stage hoàn tất với report đầy đủ mới xem xét PARTIAL_SUCCESS.

### 2.5. MySQL outage runbook

```text
MySQL error
  → xác nhận database/container/connection pool
  → không commit hoặc restore khi chưa ổn
  → đọc head trước sự cố nếu có cache/status
  → phục hồi DB
  → kiểm lake_head/batches/members/tasks
  → kiểm batch PROCESSING/committed
  → retry transaction với CAS/expected head
  → verify no duplicate/incomplete members
```

Không dùng “MySQL đã up” làm bằng chứng publication thành công. Cần query head/status/membership sau recovery.

### 2.6. MinIO outage runbook

```text
MinIO error
  → kiểm endpoint/health/network/bucket/credentials
  → scheduled worker không fallback local âm thầm
  → xem task fail và object writes đã hoàn tất phần nào
  → phục hồi MinIO
  → list/read manifest + checksum
  → retry stage/rebuild nếu cần
  → quality + catalog commit
```

Nếu object tồn tại nhưng manifest thiếu hoặc checksum mismatch, coi là candidate/incomplete cho đến khi được xác minh.

### 2.7. Rollback/restore runbook

1. Chọn một snapshot đã committed làm target.
2. Đọc current head từ API/catalog.
3. Dừng writer/lịch ghi nếu có nguy cơ cạnh tranh.
4. Chạy `manage_snapshot.py target` ở chế độ verify/read-only.
5. Kiểm benchmark checksum, Gold contract, features và approved members.
6. Chạy `--apply --expected-head <head>`.
7. Nếu head đổi, lệnh phải fail; đọc lại head rồi verify lại.
8. Catalog tạo snapshot mới tham chiếu version target.
9. Chạy serving và kiểm API/lineage.
10. Không downgrade hoặc xóa lịch sử để “làm sạch”.

### 2.8. Retention/quarantine

Retention audit mặc định read-only. Chỉ quarantine khi:

- writer đã dừng;
- plan được tạo và kiểm lại;
- object không được head/member/manifest/prediction tham chiếu;
- bucket versioning/lifecycle phù hợp;
- có stdout/log để hoàn tác.

Cách ly chưa đồng nghĩa giải phóng dung lượng vật lý. MinIO delete marker/version ID cần được quản lý riêng.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Airflow status reader | [`orchestration/status.py`](../../orchestration/status.py) |
| Scheduled log/exit | [`backend/scripts/run_scheduled_job.py`](../../backend/scripts/run_scheduled_job.py) |
| Snapshot restore | [`backend/scripts/manage_snapshot.py`](../../backend/scripts/manage_snapshot.py) |
| Retention audit | [`backend/scripts/audit_retention.py`](../../backend/scripts/audit_retention.py) |
| Writer probe | [`backend/scripts/probe_writers.py`](../../backend/scripts/probe_writers.py) |
| Outage probe | [`backend/scripts/rehearse_outage.py`](../../backend/scripts/rehearse_outage.py) |
| Storage factory | [`backend/app/lakehouse/storage_factory.py`](../../backend/app/lakehouse/storage_factory.py) |
| Catalog | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) |
| Operational guide | [`docs/UPGRADE_PIPELINE_2026.md`](../UPGRADE_PIPELINE_2026.md) |

### Pattern cần hiểu

- Status reader ghi file tạm rồi replace để API không đọc JSON nửa chừng.
- `manage_snapshot.py` tách verify và apply bằng flag `--apply`.
- `expected-head` là guard chống restore stale.
- Retention tool mặc định read-only; destructive/quarantine cần writer pause.
- `run_scheduled_job` log exception và trả non-zero; log không được làm job fail thêm.

## 4. Tư duy thiết kế và trade-off

### Vì sao runbook ưu tiên giữ head cũ?

Head cũ là publication đã được kiểm soát; giữ nó giúp user vẫn đọc dữ liệu có provenance thay vì candidate lỗi. Đổi lại freshness tạm thời giảm.

### Vì sao verify/apply tách hai lệnh?

Cho operator xem checksum/version/membership trước khi tạo publication mới. Đổi lại cần thao tác thêm, nhưng giảm nguy cơ restore nhầm snapshot.

### Vì sao retention mặc định read-only?

Orphan/candidate có thể vẫn được reference bởi batch/prediction đang xử lý. Xóa nhầm khó khôi phục, đặc biệt khi object store không transaction với SQL.

### Khi nào runbook này chưa đủ?

- Mất disk/volume hoặc corruption vật lý.
- Credential/permission compromise.
- Nhiều writer ngoài catalog không kiểm soát.
- Cần tự động failover cross-region.
- Cần SLA/RTO/RPO chính thức chưa được đo.

Không biến budget seconds hiện tại thành SLA nếu chưa benchmark production load.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| Airflow status unhealthy | Chưa biết task state mới; kiểm heartbeat/container trước kết luận data failure. |
| Gold fail | Giữ old head, không commit mới; sửa/rerun rồi quality lại. |
| MySQL down | Không publication transaction; head cũ không tự mất. |
| MinIO down | Fail/retry, không local ephemeral fallback trong scheduled worker. |
| Restore | Verify target + expected head trước apply, tạo snapshot mới. |
| Orphan cleanup | Dừng writer, audit references, quarantine có plan/log. |
| Retry | Không retry mù; xem side effect/parent/version. |
| API 200 sau recovery | Vẫn kiểm freshness/head/member/version. |

**Câu hỏi gài:** “Khôi phục xong MySQL/MinIO là hệ thống đã đúng chưa?”

> Chưa. Đó chỉ là hạ tầng đã phản hồi. Cần kiểm batch/head/members, checksum/contract, quality status, rồi mới rerun/commit và xác nhận API đang đọc snapshot mong muốn.

## 6. Quiz tự kiểm tra

### Câu 1 — Bước đầu khi task fail là gì?

A. Retry toàn DAG.
B. Ghi task/run/attempt/error và xác định failure plane.
C. Xóa candidate.
D. Đổi head.

**Đáp án: B.**

**Giải thích đúng:** Chẩn đoán trước hành động không đảo ngược.

**Vì sao lựa chọn khác sai:** A có thể lặp side effect; C/D phá evidence/publication.

### Câu 2 — Gold fail nên giữ gì?

A. Candidate mới làm head.
B. Old head/snapshot đang phục vụ.
C. Không gì.
D. Giá zero.

**Đáp án: B.**

**Giải thích đúng:** Publication cũ an toàn hơn candidate lỗi.

**Vì sao lựa chọn khác sai:** A/C/D sai safety.

### Câu 3 — Verify/apply restore khác nhau thế nào?

A. Verify read-only; apply tạo publication sau kiểm tra.
B. Hai lệnh giống nhau.
C. Apply chỉ đọc.
D. Verify xóa dữ liệu.

**Đáp án: A.**

**Giải thích đúng:** Tách approval boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — `expected-head` dùng để gì?

A. Ngăn apply khi current head đã đổi.
B. Đặt schedule.
C. Chọn provider.
D. Tạo checksum.

**Đáp án: A.**

**Giải thích đúng:** CAS/optimistic concurrency.

**Vì sao lựa chọn khác sai:** B/C/D khác chức năng.

### Câu 5 — Khi MySQL up lại, việc đầu tiên về publication là gì?

A. Xóa batch PROCESSING.
B. Kiểm head/batches/members/tasks.
C. Commit mọi candidate.
D. Đổi mtime.

**Đáp án: B.**

**Giải thích đúng:** Cần biết trạng thái transaction/batch trước sự cố.

**Vì sao lựa chọn khác sai:** A/C/D có thể mất evidence/commit sai.

### Câu 6 — MinIO worker production có được ghi local âm thầm không?

A. Có luôn.
B. Không, phải fail rõ nếu configured store không khả dụng.
C. Có nếu nhanh.
D. Có nếu API 200.

**Đáp án: B.**

**Giải thích đúng:** Local container có thể ephemeral/unshared.

**Vì sao lựa chọn khác sai:** A/C/D tạo false success.

### Câu 7 — Candidate/object orphan nên làm gì?

A. Xóa ngay.
B. Giữ/audit references rồi quarantine có kiểm soát.
C. Đổi thành head.
D. Bỏ log.

**Đáp án: B.**

**Giải thích đúng:** Orphan có thể vẫn cần forensic/replay.

**Vì sao lựa chọn khác sai:** A/C/D phá an toàn.

### Câu 8 — Retention audit mặc định nên là gì?

A. Destructive delete.
B. Read-only inventory/report.
C. Drop database.
D. Compact mọi file.

**Đáp án: B.**

**Giải thích đúng:** Quyết định xóa cần review/references/writer pause.

**Vì sao lựa chọn khác sai:** A/C/D nguy hiểm.

### Câu 9 — Status reader ghi file tạm rồi replace vì sao?

A. Tránh reader thấy JSON nửa chừng.
B. Tăng model accuracy.
C. Chọn snapshot.
D. Xóa logs.

**Đáp án: A.**

**Giải thích đúng:** Atomic-ish file replacement cho status artifact.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Sau recovery API 200 đủ chưa?

A. Đủ.
B. Chưa; kiểm head/freshness/member/version/quality.
C. Chỉ cần frontend.
D. Chỉ cần MinIO.

**Đáp án: B.**

**Giải thích đúng:** HTTP availability khác data correctness.

**Vì sao lựa chọn khác sai:** A/C/D thiếu.

### Câu 11 — Retry stage khi head đã đổi có thể xảy ra gì?

A. Batch stale/CAS fail.
B. Chắc chắn commit.
C. Xóa head.
D. Đổi provider.

**Đáp án: A.**

**Giải thích đúng:** Parent/head guard bảo vệ concurrency.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Vì sao không dùng downgrade Alembic để rollback dữ liệu?

A. Có thể xóa catalog tables/metadata, không phải data restore an toàn.
B. Vì Airflow cấm.
C. Vì React.
D. Vì Parquet không có schema.

**Đáp án: A.**

**Giải thích đúng:** Schema downgrade khác snapshot restore.

**Vì sao lựa chọn khác sai:** B/C/D không đúng.

### Câu 13 — RPO/RTO chính thức đã được chứng minh chỉ từ outage probe chưa?

A. Có luôn.
B. Chưa; probe có scope, polling và môi trường riêng.
C. Có nếu 5 giây poll.
D. Có nếu API 200.

**Đáp án: B.**

**Giải thích đúng:** Test evidence phải nêu giới hạn.

**Vì sao lựa chọn khác sai:** C/D không đủ.

### Câu 14 — Trước quarantine phải làm gì?

A. Dừng writers và kiểm references/plan.
B. Xóa head.
C. Retry mọi task.
D. Đổi symbol.

**Đáp án: A.**

**Giải thích đúng:** Tránh race/mất object đang dùng.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan hoặc nguy hiểm.

### Câu 15 — Quy trình phục hồi đúng nhất?

A. Retry mù → commit → xem log.
B. Chẩn đoán → giữ head → phục hồi hạ tầng → verify state/checksum → rerun/quality/CAS → verify API.
C. Xóa toàn bộ storage.
D. Dùng file mới nhất.

**Đáp án: B.**

**Giải thích đúng:** Đây là flow an toàn, audit được.

**Vì sao lựa chọn khác sai:** A/C/D có thể gây mất dữ liệu/commit sai.

## Ghi nhớ trước khi thuyết trình

> “Runbook không bắt đầu bằng retry toàn bộ. Xác định failure plane, giữ head cũ, kiểm logs/batch/member/checksum, phục hồi MySQL/MinIO, rerun đúng stage và commit bằng CAS. Verify/apply restore tách riêng; retention mặc định read-only và không xóa object khi còn writer/reference.”
