# 02 — Gold thất bại và publication snapshot

> **Mục tiêu:** trả lời chắc chắn câu hỏi: “Nếu Gold thất bại thì snapshot có được công bố không?” và phân biệt Gold task failure với một vài symbol bị cách ly trong batch.

## 1. Tóm tắt 30 giây và bài toán thực tế

**Nếu task Gold thất bại ở DAG hằng ngày, snapshot mới không được công bố.** Chuỗi dependency là `gold → quality_gate → commit_snapshot`, tất cả dùng `all_success`. `run_scheduled_job.py` trả exit code 1 khi stage exception hoặc status `FAILED`; Airflow đánh dấu task failed, quality/commit không chạy. `lake_head` vẫn trỏ snapshot cũ.

Có một trường hợp khác: Gold stage hoàn thành process nhưng một số symbol bị lỗi/cách ly trong kết quả per-symbol. Khi batch vẫn tạo được candidate và Quality Gate trả decisions PASS/WARNING/FAIL đầy đủ, Catalog có thể commit `PARTIAL_SUCCESS` với phần approved. Đây không phải “Gold task thất bại”; đó là partial data decision theo policy.

```text
Gold task exception/status FAILED
   → exit 1
   → quality_gate không chạy
   → commit_snapshot không chạy
   → head cũ giữ nguyên

Gold task success + per-symbol failures được ghi rõ
   → quality gate có report đầy đủ
   → catalog có thể PARTIAL_SUCCESS
   → chỉ PASS/WARNING members được publish
```

## 2. Mental model và luồng dữ liệu

### 2.1. Hai loại failure

```mermaid
flowchart TD
    G["Gold stage"] --> X{"Gold process result"}
    X -->|exception / status FAILED| F["Task failed"]
    F --> N["No quality task"] --> H["No commit; keep old head"]
    X -->|success + per-symbol outcomes| Q["Quality Gate"]
    Q --> D{"Decision"}
    D -->|unavailable/incomplete| N
    D -->|approved + failed members| P["PARTIAL_SUCCESS"] --> H2["New head with approved members"]
    D -->|all approved| S["SUCCESS"] --> H2
```

Điểm mấu chốt là **stage-level failure** và **member-level failure** không cùng semantics.

### 2.2. Trường hợp Gold stage thất bại

| Sự kiện | Kết quả |
|---|---|
| `Batch.gold()` raise exception | `run_scheduled_job stage` bắt exception, return 1. |
| Airflow `gold` task | Failed sau retry policy. |
| `quality_gate` | Không được scheduler chạy vì upstream không success. |
| `commit_snapshot` | Không được chạy. |
| `lake_head` | Vẫn snapshot cũ. |
| Candidate objects | Có thể còn object đã ghi trước crash; chưa được serving. |
| Retry | Chạy lại task/job sau khi sửa nguyên nhân; cần kiểm side effects. |

Không được nói “snapshot fail nên head bị xóa”. Thiết kế bảo vệ head cũ; failure không tự làm mất publication đang phục vụ.

### 2.3. Trường hợp một số symbol Gold lỗi

`batch_flow.Batch.gold()` chạy per-symbol trong `parallel()`, bắt exception thành result có `error`. Nếu stage có thể hoàn tất và `quality_gate` nhận đủ report/membership, các symbol lỗi được đưa vào decision FAIL, còn symbol hợp lệ PASS/WARNING.

Catalog `publish()`:

- yêu cầu rows đủ danh sách symbols;
- chỉ PASS/WARNING cần có Gold version;
- FAIL vẫn được ghi member/details nhưng không vào approved mapping;
- status là `PARTIAL_SUCCESS` nếu có approved và có fail;
- head đổi sang snapshot mới chứa phần approved.

Nếu report quality thiếu check, có unreadable partition hoặc offender list không đầy đủ, `public_errors()` raise và commit bị chặn. Partial chỉ hợp lệ khi failure đã được **gán, ghi và kiểm soát**.

### 2.4. Câu trả lời ngắn tại hội đồng

> “Nếu task Gold thất bại ở cấp stage, không: quality gate và commit snapshot không chạy vì dependency `all_success`, nên head cũ được giữ. Nếu chỉ một số mã lỗi nhưng Gold stage hoàn tất và Quality Gate có đầy đủ decisions, batch có thể `PARTIAL_SUCCESS`; chỉ mã PASS/WARNING được đưa vào snapshot mới. Hai trường hợp khác nhau ở việc failure có làm mất tính đầy đủ của publication hay đã được mô tả như member-level decision.”

### 2.5. Candidate object sau Gold crash

Gold có thể ghi versioned object/manifest trước khi lỗi ở symbol khác hoặc trước khi catalog commit. Object tồn tại không làm nó visible:

```text
object exists
  ≠ manifest approved
  ≠ lake_members committed
  ≠ lake_head current
```

Candidate/orphan cần được giữ để điều tra hoặc đưa vào retention review. Không xóa thủ công khi chưa dừng writer và kiểm tra references.

### 2.6. Retry Gold và snapshot cũ

Khi retry:

1. đọc batch/run id và parent hiện tại;
2. xác định stage đã ghi gì;
3. kiểm tra candidate/version/checksum/lineage;
4. chạy lại Gold/quality/commit theo cùng run nếu policy cho phép;
5. nếu head đã đổi, batch có thể stale và cần rebase/new run;
6. verify member/head sau commit.

`max_active_runs=1` giảm nguy cơ hai DAG run đồng thời nhưng không thay thế CAS/catalog lock cho process ngoài Airflow.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| DAG chain | [`orchestration/dags/lakehouse_daily.py`](../../orchestration/dags/lakehouse_daily.py) |
| Stage execution | [`backend/app/services/batch_flow.py`](../../backend/app/services/batch_flow.py) |
| Gold stage | [`backend/app/lakehouse/gold.py`](../../backend/app/lakehouse/gold.py) |
| Job exit status | [`backend/scripts/run_scheduled_job.py`](../../backend/scripts/run_scheduled_job.py) |
| Quality validation | [`batch_flow.public_errors`](../../backend/app/services/batch_flow.py) |
| Publication | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) |
| Tests | [`backend/tests/test_managed_pipeline.py`](../../backend/tests/test_managed_pipeline.py), [`test_airflow_dag_graph.py`](../../backend/tests/test_airflow_dag_graph.py) |

### Pattern cần hiểu

- Per-symbol `parallel()` bắt exception thành kết quả có `error`, không tự biến thành success publication.
- `stage` job chỉ `ok` khi `result.status != "FAILED"`; code phân biệt stage failure với symbol errors.
- Quality `ok` chỉ khi verdict `passed` hoặc `warning`; `failed/unavailable` trả exit 1.
- Catalog `publish()` là publication boundary, không gọi từ Gold transform tự động.
- `catalog.pin()` giữ old head nếu chưa có commit mới.

## 4. Tư duy thiết kế và trade-off

### Vì sao giữ head cũ khi Gold fail?

Head cũ là dữ liệu đã được publish/approve. Đổi head sang candidate không hoàn chỉnh sẽ làm mọi reader thấy nửa batch hoặc dữ liệu không có contract.

**Trade-off:** dữ liệu serving có thể stale hơn một batch; nhưng stale snapshot có provenance tốt hơn snapshot mới hỏng.

### Vì sao cho phép partial success?

Một mã lỗi không nhất thiết làm mất khả năng phục vụ mọi mã. Partial publication tăng availability nhưng phải hiển thị coverage/failed members và không tuyên bố toàn universe success.

### Khi nào không nên partial?

- benchmark `^GSPC` bị cách ly;
- quality check unavailable/incomplete;
- membership không đủ;
- lỗi ảnh hưởng toàn bộ schema/contract;
- snapshot yêu cầu atomic full universe.

### Trade-off của candidate leftovers

Không commit candidate giúp an toàn; nhưng object thừa tăng storage và cần retention/quarantine. Xóa để “dọn đẹp” ngay sau failure có thể phá forensic evidence.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Câu trả lời ngắn |
|---|---|
| Gold fail, snapshot mới có commit không? | Không trong DAG chain hiện tại; commit bị chặn, head cũ giữ nguyên. |
| Một symbol fail thì sao? | Có thể partial nếu stage hoàn tất, decisions đầy đủ và policy cho phép. |
| Quality unavailable | Không commit, vì “chưa biết” không phải pass. |
| Candidate đã ghi | Chưa visible; chỉ catalog approved head/member mới serving. |
| Retry sau Gold fail | Sửa nguyên nhân, kiểm side effects/version/parent rồi rerun. |
| Head cũ có bị xóa? | Không tự động; failure bảo vệ publication cũ. |
| API có thể đọc Gold candidate? | Không theo catalog reader; candidate không phải approved version. |

**Câu hỏi gài:** “Nếu 99% mã Gold thành công nhưng 1% fail, tại sao không commit luôn toàn bộ?”

> Vì commit toàn bộ sẽ phải quyết định 1% đó là gì. Thiết kế chỉ cho partial khi mỗi symbol có decision và snapshot membership đầy đủ; không được giả vờ 1% lỗi là dữ liệu cũ/mới đúng nếu policy chưa cho phép. Nếu partial được phép, chỉ 99% approved được commit và phải công bố coverage.

## 6. Quiz tự kiểm tra

### Câu 1 — Gold task raise exception thì sao?

A. Commit luôn.
B. Task fail; quality/commit sau không chạy theo all_success.
C. Head xóa.
D. React tự rebuild.

**Đáp án: B.**

**Giải thích đúng:** Exit 1 + dependency chặn publication.

**Vì sao lựa chọn khác sai:** A/C/D trái flow.

### Câu 2 — Head sau Gold failure là gì?

A. Candidate mới.
B. Snapshot cũ đang serving.
C. Null.
D. File mtime mới.

**Đáp án: B.**

**Giải thích đúng:** Không có commit mới thì head không đổi.

**Vì sao lựa chọn khác sai:** A/D không phải publication; C không cần thiết.

### Câu 3 — Partial success khác Gold task fail thế nào?

A. Không khác.
B. Partial là stage hoàn tất với member decisions; task fail là process/stage không hoàn tất.
C. Partial luôn xóa head.
D. Gold fail luôn commit approved members.

**Đáp án: B.**

**Giải thích đúng:** Failure scope khác nhau.

**Vì sao lựa chọn khác sai:** A/C/D sai semantics.

### Câu 4 — `quality_gate` có chạy nếu Gold task fail không?

A. Có luôn.
B. Không theo dependency `all_success`.
C. Chỉ khi React mở.
D. Chỉ khi MySQL down.

**Đáp án: B.**

**Giải thích đúng:** Scheduler chặn downstream.

**Vì sao lựa chọn khác sai:** C/D không liên quan.

### Câu 5 — Candidate object tồn tại nghĩa gì?

A. Đã serving.
B. Có artifact nhưng chưa chắc approved/committed.
C. Chắc chắn đúng.
D. Head đã đổi.

**Đáp án: B.**

**Giải thích đúng:** Object và publication khác boundary.

**Vì sao lựa chọn khác sai:** A/C/D vượt bằng chứng.

### Câu 6 — Khi nào PARTIAL_SUCCESS có thể commit?

A. Khi report thiếu check.
B. Khi approved/failed members đầy đủ và policy cho phép.
C. Khi Gold exception.
D. Khi không có symbol list.

**Đáp án: B.**

**Giải thích đúng:** Catalog cần membership completeness/decision attribution.

**Vì sao lựa chọn khác sai:** A/C/D phải block.

### Câu 7 — `quality_gate` verdict `unavailable` thì exit?

A. 0.
B. 1/không commit.
C. Commit warning tự động.
D. Xóa batch.

**Đáp án: B.**

**Giải thích đúng:** Chưa biết không được coi pass.

**Vì sao lựa chọn khác sai:** A/C che thiếu evidence; D quá mức.

### Câu 8 — Vì sao giữ head cũ?

A. Bảo vệ snapshot đã approved khỏi candidate hỏng.
B. Để không cần retry.
C. Để xóa logs.
D. Để UI nhanh.

**Đáp án: A.**

**Giải thích đúng:** Safety over freshness.

**Vì sao lựa chọn khác sai:** B/C/D không phải mục tiêu chính.

### Câu 9 — Retry Gold cần kiểm gì?

A. Chỉ bấm retry.
B. Nguyên nhân, side effects, version, parent/head và artifact.
C. CSS.
D. Xóa MinIO.

**Đáp án: B.**

**Giải thích đúng:** Retry có thể lặp object writes/stale parent.

**Vì sao lựa chọn khác sai:** A quá đơn giản; C/D nguy hiểm.

### Câu 10 — Nếu benchmark fail thì partial có nên commit không?

A. Có luôn.
B. Theo policy thường chặn vì benchmark ảnh hưởng nhiều mã/publication.
C. Lấy benchmark cũ không ghi chú.
D. Bỏ benchmark.

**Đáp án: B.**

**Giải thích đúng:** Benchmark là dependency chung và lỗi làm giảm tính nhất quán.

**Vì sao lựa chọn khác sai:** A/C/D che lỗi.

### Câu 11 — `max_active_runs=1` thay thế CAS không?

A. Có.
B. Không; nó chỉ giới hạn DAG run, CAS bảo vệ catalog parent/head.
C. Chỉ khi local.
D. Chỉ khi React.

**Đáp án: B.**

**Giải thích đúng:** Hai concurrency boundary khác nhau.

**Vì sao lựa chọn khác sai:** A/C/D sai.

### Câu 12 — API có được đọc candidate sau Gold success nhưng trước commit không?

A. Có nếu mtime mới.
B. Không theo catalog serving boundary.
C. Có nếu frontend cache.
D. Có nếu warning.

**Đáp án: B.**

**Giải thích đúng:** Candidate chưa approved.

**Vì sao lựa chọn khác sai:** A/C/D bypass publication.

### Câu 13 — Stage-level Gold fail có nghĩa mọi symbol fail không?

A. Có về publication stage, nhưng không nhất thiết mọi row/symbol sai.
B. Có về dữ liệu.
C. Không có log.
D. Chắc chắn provider sai.

**Đáp án: A.**

**Giải thích đúng:** Process failure không phân loại toàn bộ data rows.

**Vì sao lựa chọn khác sai:** B/D suy diễn; C sai vì logs.

### Câu 14 — Partial snapshot cần công bố gì?

A. Chỉ số approved.
B. Coverage, failed symbols, warning/details và snapshot scope.
C. Không gì.
D. Chỉ chart.

**Đáp án: B.**

**Giải thích đúng:** Người dùng phải biết phạm vi publication.

**Vì sao lựa chọn khác sai:** A thiếu failure context; C/D không đủ.

### Câu 15 — Câu trả lời ngắn đúng nhất?

A. Gold fail vẫn commit để không stale.
B. Gold fail chặn commit và giữ head cũ; partial chỉ được commit khi failure per-symbol được ghi/approve theo policy.
C. Airflow tự sửa Gold.
D. Candidate = snapshot.

**Đáp án: B.**

**Giải thích đúng:** Đây là distinction cốt lõi.

**Vì sao lựa chọn khác sai:** A ưu tiên freshness sai; C/D nhầm trách nhiệm.

## Ghi nhớ trước khi thuyết trình

> “Gold thất bại ở cấp task thì snapshot mới không được công bố: exit code 1, quality/commit bị chặn bởi all_success, head cũ giữ nguyên. Chỉ khi Gold stage hoàn tất và các lỗi được biểu diễn thành per-symbol decisions đầy đủ thì mới có thể PARTIAL_SUCCESS; khi đó chỉ PASS/WARNING được đưa vào head mới.”
