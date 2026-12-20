# 04 — Phục hồi sau lỗi MySQL và MinIO

> **Mục tiêu:** hiểu dữ liệu nào được bảo vệ khi MySQL/MinIO lỗi, cách retry và kiểm tra phục hồi, và vì sao hai kho không có transaction chung.

## 1. Tóm tắt 30 giây và bài toán thực tế

MySQL giữ catalog/publication metadata; MinIO giữ Parquet/manifest/object data. Khi MySQL tạm mất, reader/commit có thể lỗi nhưng snapshot head đã commit trước đó không nên tự biến mất. Khi MinIO lỗi, không đọc/ghi được candidate/Gold; batch phải fail hoặc retry, không fallback local tùy tiện trong scheduled worker yêu cầu MinIO. Sau phục hồi cần kiểm head, checksum, member/version và rerun task an toàn.

```text
MySQL outage
  → catalog read/write lỗi
  → current committed head vẫn tồn tại khi DB phục hồi
  → retry/read recovery

MinIO outage
  → object read/write lỗi
  → scheduled worker không được âm thầm dùng local
  → task fail/retry
  → kiểm object/version/checksum trước commit lại
```

## 2. Mental model và luồng phục hồi

### 2.1. Hai failure plane

```mermaid
flowchart TD
    W["Scheduled worker"] --> M["MySQL catalog"]
    W --> O["MinIO object store"]
    M -->|outage| MR["catalog read/write error"]
    O -->|outage| OR["Parquet/manifest error"]
    MR --> H["old committed head remains after DB recovery"]
    OR --> R["task retry/fail; no new publication"]
    H --> V["verify head/members"]
    R --> V
    V --> C["rerun stage or restore snapshot"]
```

MySQL và MinIO có failure semantics khác nhau. Không được nói “snapshot transaction rollback cả hai” vì không có distributed transaction chung.

### 2.2. MySQL outage

Nếu MySQL dừng trong lúc reader poll:

- catalog `current/resolve/publish` ném connection/operational error;
- old snapshot object vẫn nằm trong MinIO, nhưng API có thể không resolve nếu cần SQL;
- batch đang PROCESSING chưa chắc commit được;
- sau DB phục hồi, kiểm `lake_head`, batch status và member count;
- retry publish cùng batch chỉ khi parent/head/checksums còn đúng.

`rehearse_outage.py` kiểm tra trong môi trường disposable: snapshot ban đầu còn nguyên, reads fail trong outage, batch pending có thể retry sau recovery và publish lặp idempotent.

### 2.3. MinIO outage

MinIO failure có thể xảy ra lúc:

- đọc Silver/Gold input;
- ghi Bronze/Silver/Gold candidate;
- đọc manifest/checksum trong quality/serving;
- replay/retention audit.

`run_scheduled_job.py` kiểm tra nếu cấu hình yêu cầu MinIO nhưng factory chọn local; worker báo lỗi thay vì ghi vào filesystem ephemeral rồi container kết thúc. Đây là bảo vệ tránh “job xanh nhưng dữ liệu biến mất”.

### 2.4. Retry sau phục hồi

Quy trình tổng quát:

```text
1. Dừng/đợi writer cạnh tranh nếu cần
2. Xác nhận MySQL/MinIO health
3. Đọc current head trước sự cố
4. Kiểm batch/task state và candidate manifests
5. Kiểm checksum/contract/input refs
6. Retry stage phù hợp hoặc tạo run mới
7. Quality Gate lại
8. Commit bằng CAS
9. Pin/serve và kiểm API
```

Không retry mù toàn DAG nếu chỉ một consumer sau commit fail; cũng không retry commit nếu head đã đổi mà không rebase.

### 2.5. Restore snapshot

`manage_snapshot.py`:

1. chọn target snapshot đã committed;
2. verify target/head và summary;
3. kiểm benchmark checksum;
4. đọc từng approved Gold version;
5. `contracts.verify_prior()` và `validate_features()`;
6. `--apply` yêu cầu `--expected-head` khớp current head;
7. tạo snapshot mới tham chiếu các versions của target.

Restore không downgrade/xóa catalog cũ. Nếu head đổi giữa verify và apply, lệnh dừng để tránh restore nhầm context.

### 2.6. Phục hồi MinIO object/version

Object đã ghi nhưng chưa commit có thể là candidate/orphan. Sau outage:

- không tự xóa candidate;
- chạy `audit_retention.py` read-only để kiểm references;
- dừng writer trước quarantine/apply;
- với local, quarantine di chuyển file reversible;
- với MinIO, cần bucket versioning/version ID và delete marker policy;
- kiểm lifecycle để tránh mất version cũ trước khi phục hồi.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Scheduled worker guard/exit | [`backend/scripts/run_scheduled_job.py`](../../backend/scripts/run_scheduled_job.py) |
| Storage factory/health | [`backend/app/lakehouse/storage_factory.py`](../../backend/app/lakehouse/storage_factory.py) |
| Catalog transaction | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) |
| Restore/archive | [`backend/scripts/manage_snapshot.py`](../../backend/scripts/manage_snapshot.py) |
| Retention/quarantine audit | [`backend/scripts/audit_retention.py`](../../backend/scripts/audit_retention.py) |
| Outage probe | [`backend/scripts/rehearse_outage.py`](../../backend/scripts/rehearse_outage.py) |
| Recovery docs | [`docs/UPGRADE_PIPELINE_2026.md`](../UPGRADE_PIPELINE_2026.md) |

### Pattern cần hiểu

- `pool_pre_ping=True` giúp phát hiện connection chết nhưng không khôi phục business transaction.
- `catalog.publish()` dùng transaction SQL/CAS; object writes nằm ngoài.
- `expected_head` là optimistic concurrency guard cho restore.
- `verify_prior()` kiểm checksum/schema/state trước khi apply.
- MinIO-required guard ngăn ephemeral local fallback trong scheduled job.

## 4. Tư duy thiết kế và trade-off

### Vì sao giữ head cũ khi DB outage?

Head cũ là publication đã commit; mất kết nối tạm thời không nên làm hệ thống công bố một batch chưa hoàn chỉnh hoặc xóa lịch sử. Đổi lại, API có thể tạm không resolve được dù object cũ còn đó.

### Vì sao không fallback local khi MinIO lỗi?

Scheduled worker/container local có thể không shared/persistent; job “thành công” nhưng data mất sau container exit còn nguy hiểm hơn fail rõ. Local phù hợp dev/replay theo config riêng.

### Vì sao restore tạo snapshot mới?

Giữ lịch sử và audit trail, không mutate head cũ/xóa catalog. CAS bảo vệ khỏi restore nhầm khi có publication mới.

### Giới hạn

Không có distributed transaction MinIO+MySQL; crash giữa object write và SQL commit tạo orphan/candidate. Phục hồi cần audit, checksum, retention và operator discipline.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| MySQL down | Không commit/resolve mới; head cũ không tự mất. |
| MinIO down | Scheduled task fail/retry, không ghi local ephemeral. |
| Retry sau outage | Kiểm state/head/checksum trước, không retry mù. |
| Restore | Verify trước, apply với expected-head, tạo snapshot mới. |
| Orphan object | Giữ/audit/quarantine sau khi dừng writer, không xóa vội. |
| Pool pre-ping | Phát hiện connection stale, không thay thế transaction recovery. |
| MySQL transaction | Không rollback object writes tự động. |

**Câu hỏi gài:** “MySQL rollback thì Gold object cũng rollback phải không?”

> Không. Catalog SQL và object storage không có transaction chung. SQL head/members có thể rollback/giữ cũ, nhưng object đã ghi cần retention/quarantine/restore protocol riêng.

## 6. Quiz tự kiểm tra

### Câu 1 — MySQL chủ yếu giữ gì?

A. Toàn bộ Parquet.
B. Catalog/metadata/publication và nghiệp vụ.
C. CSS.
D. Provider HTTP.

**Đáp án: B.**

**Giải thích đúng:** MySQL là control/metadata plane.

**Vì sao lựa chọn khác sai:** A là MinIO; C/D sai.

### Câu 2 — MinIO outage khi scheduled worker yêu cầu MinIO nên làm gì?

A. Âm thầm ghi local.
B. Báo lỗi/fail để tránh dữ liệu ephemeral.
C. Ghi zero.
D. Đổi head.

**Đáp án: B.**

**Giải thích đúng:** Fail rõ an toàn hơn mất dữ liệu.

**Vì sao lựa chọn khác sai:** A tạo false success; C/D phá data/publication.

### Câu 3 — MySQL outage có xóa head cũ không?

A. Có.
B. Không tự động; snapshot cũ còn khi DB phục hồi, dù đọc catalog tạm lỗi.
C. Có nếu MinIO khỏe.
D. Có nếu React reload.

**Đáp án: B.**

**Giải thích đúng:** Head là record đã commit, không bị xóa bởi connection failure.

**Vì sao lựa chọn khác sai:** A/C/D sai semantics.

### Câu 4 — Vì sao dùng `expected-head` khi restore?

A. Bảo đảm head chưa đổi từ lúc verify đến apply.
B. Chọn provider.
C. Đổi model.
D. Tắt Airflow.

**Đáp án: A.**

**Giải thích đúng:** Đây là optimistic concurrency guard.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 5 — Restore có xóa snapshot cũ không?

A. Có luôn.
B. Không; tạo snapshot mới tham chiếu target.
C. Chỉ xóa MinIO.
D. Xóa forecast.

**Đáp án: B.**

**Giải thích đúng:** Giữ audit/history.

**Vì sao lựa chọn khác sai:** A/C/D gây mất bằng chứng.

### Câu 6 — `verify_prior()` kiểm gì?

A. Checksum/contract/state trước khi dùng lại version.
B. CSS.
C. Network speed.
D. User password.

**Đáp án: A.**

**Giải thích đúng:** Restore/reuse cần integrity.

**Vì sao lựa chọn khác sai:** B/C/D khác scope.

### Câu 7 — Object candidate sau crash nên làm gì?

A. Xóa ngay.
B. Giữ và audit references trước quarantine.
C. Đổi thành head.
D. Gửi frontend.

**Đáp án: B.**

**Giải thích đúng:** Candidate có thể là evidence/reference.

**Vì sao lựa chọn khác sai:** A mất forensic; C bypass commit; D sai serving.

### Câu 8 — `pool_pre_ping` bảo đảm gì?

A. Phát hiện connection stale trước query.
B. Rollback MinIO.
C. Commit snapshot.
D. Sửa schema.

**Đáp án: A.**

**Giải thích đúng:** Nó là connection health helper, không phải distributed recovery.

**Vì sao lựa chọn khác sai:** B/C/D vượt trách nhiệm.

### Câu 9 — Vì sao không retry mù commit?

A. Head/parent có thể đã đổi, batch stale.
B. Airflow cấm.
C. React không thích.
D. Parquet không đọc được.

**Đáp án: A.**

**Giải thích đúng:** Cần CAS/rebase.

**Vì sao lựa chọn khác sai:** B/C/D không phải nguyên nhân.

### Câu 10 — MySQL transaction có bao object writes không?

A. Có.
B. Không, hai kho không có transaction chung.
C. Có nếu dùng SHA-256.
D. Có nếu retry.

**Đáp án: B.**

**Giải thích đúng:** Cần protocol riêng cho object lifecycle.

**Vì sao lựa chọn khác sai:** C/D không tạo distributed transaction.

### Câu 11 — Khi nào local fallback phù hợp?

A. Scheduled production MinIO outage bất kỳ.
B. Dev/replay hoặc mode cấu hình rõ shared persistence.
C. Để che lỗi.
D. Khi cần commit nhanh.

**Đáp án: B.**

**Giải thích đúng:** Runtime scope quyết định an toàn.

**Vì sao lựa chọn khác sai:** A/C/D nguy hiểm.

### Câu 12 — Sau DB recovery nên kiểm gì?

A. Head, batch status, members, checksums và pending batch.
B. Chỉ HTTP 200.
C. Chỉ disk free.
D. Chỉ frontend.

**Đáp án: A.**

**Giải thích đúng:** Recovery cần publication integrity.

**Vì sao lựa chọn khác sai:** B/C/D thiếu.

### Câu 13 — Quarantine nên chạy khi nào?

A. Còn writer đang chạy.
B. Dừng writer, audit plan, verify references rồi apply.
C. Ngay sau lỗi.
D. Trước khi biết head.

**Đáp án: B.**

**Giải thích đúng:** Tránh race/mất object đang tham chiếu.

**Vì sao lựa chọn khác sai:** A/C/D không an toàn.

### Câu 14 — Outage probe disposable chứng minh gì?

A. Behavior trong scope MySQL test/outage cụ thể.
B. RTO toàn production.
C. Provider correctness.
D. Model accuracy.

**Đáp án: A.**

**Giải thích đúng:** Phải nêu scope test.

**Vì sao lựa chọn khác sai:** B/C/D vượt bằng chứng.

### Câu 15 — Câu trả lời đúng về phục hồi?

A. Retry là đủ.
B. Giữ head cũ, kiểm state/checksum/reference, retry/recover có kiểm soát.
C. Xóa toàn bộ data.
D. Dùng latest file.

**Đáp án: B.**

**Giải thích đúng:** Recovery phải ưu tiên auditability/safety.

**Vì sao lựa chọn khác sai:** A/D quá đơn giản; C phá dữ liệu.

## Ghi nhớ trước khi thuyết trình

> “MySQL giữ catalog, MinIO giữ object; lỗi một kho không có transaction chung với kho kia. MySQL outage không tự xóa head cũ; MinIO outage không được âm thầm fallback local trong worker production. Phục hồi phải kiểm head, batch, checksum, references và expected-head; restore tạo snapshot mới, không xóa lịch sử.”
