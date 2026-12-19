# 01 — DAG, dependency, retry và DockerOperator

> **Mục tiêu:** đọc được DAG `lakehouse_daily`, hiểu task dependency/trigger rule/retry và biết Airflow thực sự chạy code ở đâu.

## 1. Tóm tắt 30 giây và bài toán thực tế

Airflow DAG là đồ thị điều phối, không phải toàn bộ business logic. `lakehouse_daily.py` tạo task bằng `DockerOperator`; mỗi task chạy `scripts/run_scheduled_job.py` trong container backend. Mũi tên `>>` quy định task nào được phép chạy sau task nào; `trigger_rule` quy định upstream phải thành công đến mức nào; retry chỉ chạy lại task thất bại theo policy.

```text
DAG parse
  → task graph
  → scheduler chọn task đủ điều kiện
  → DockerOperator tạo batch container
  → run_scheduled_job.py
  → exit code 0/1
  → Airflow success/failed/retry
```

## 2. Mental model và luồng dữ liệu

### 2.1. DAG là graph, task là node

```mermaid
flowchart TD
    I["initialize"] --> VN["ingest_vn"]
    I --> US["ingest_us"]
    I --> INT["ingest_international"]
    I --> CR["ingest_crypto"]
    VN --> S["silver"]
    US --> S
    INT --> S
    CR --> S
    S --> R["reconcile"] --> F["freeze"] --> G["gold"]
    G --> Q["quality_gate"] --> C["commit_snapshot"]
    C --> U["consumers"]
```

`initialize` phải xong trước các nhóm ingest. Bốn ingest hội tụ về `silver`; từ Silver trở đi là chuỗi tuần tự đến commit. Consumer không chạy trực tiếp sau Gold mà sau `commit_snapshot`.

### 2.2. `all_success` và điều kiện chạy

Trong DAG hiện tại, `_job()` mặc định `trigger_rule="all_success"`. Vì vậy:

- upstream fail → downstream bị skip/not run theo Airflow semantics;
- upstream retry vẫn còn cơ hội success → downstream chờ;
- upstream success nhưng kết quả nghiệp vụ partial có thể vẫn success nếu job trả exit code 0 theo policy;
- task code phải trả non-zero khi trạng thái không đạt để Airflow biết fail.

Đây là lý do phải phân biệt data decision với process exit status.

### 2.3. Retry và retry boundary

DAG default:

```text
retries = 1
retry_delay = 10 minutes
exponential backoff = true
max_retry_delay = 30 minutes
```

Retry hữu ích cho network/temporary container failure. Retry không tự sửa:

- schema/contract bug;
- dữ liệu provider sai nhưng trả HTTP 200;
- logic Gold deterministic bị lỗi;
- MySQL transaction conflict nếu luôn lặp cùng input/stale parent.

Mỗi retry cần run/task logs, attempt count và side-effect policy. Bronze/object writes có thể đã xảy ra trước crash; job phải idempotent/versioned để retry không làm dữ liệu không thể audit.

### 2.4. DockerOperator chạy ở đâu?

`DockerOperator` chạy command:

```text
python scripts/run_scheduled_job.py <job/stage> ...
```

trong container `stock-lakehouse-backend:latest`, nối vào network cấu hình và mount models/logs/app/scripts. Airflow scheduler không trực tiếp import `GoldLayer` để thực hiện Gold; container job mới làm việc.

BATCH_ENV đặt:

- MySQL host/container port;
- MinIO endpoint/storage backend;
- `ANCHOR_CATALOG=1`;
- `AUTO_PREDICT_ENABLED=false`;
- `ORCHESTRATOR=airflow`.

### 2.5. `ANCHOR_PIN_RUN`

Consumer sau commit nhận:

```text
ANCHOR_PIN_RUN = {{ run_id }}
```

Catalog chuyển run id thành batch key và pin symbol→version mapping. Nhờ đó forecast/settle/serving/walk-forward của một DAG run không tùy tiện đọc head mới do một process khác công bố.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Daily DAG | [`orchestration/dags/lakehouse_daily.py`](../../orchestration/dags/lakehouse_daily.py) |
| Job entrypoint/exit code | [`backend/scripts/run_scheduled_job.py`](../../backend/scripts/run_scheduled_job.py) |
| Stage orchestration | [`backend/app/services/batch_flow.py`](../../backend/app/services/batch_flow.py) |
| Catalog pin/batch | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) |
| DAG graph test | [`backend/tests/test_airflow_dag_graph.py`](../../backend/tests/test_airflow_dag_graph.py) |

### Pattern cần hiểu

- `with DAG(...) as dag`: task được đăng ký vào context.
- `a >> b`: dependency, không phải gọi hàm ngay.
- `DockerOperator`: process/container boundary.
- `run_scheduled_job.main()` trả `0` nếu job `ok`, `1` nếu exception/invalid result.
- `all_success` là gate ở scheduler; job-level `ok` là gate ở Python.

## 4. Tư duy thiết kế và trade-off

### Vì sao chạy job trong DockerOperator?

Tách scheduler khỏi process nặng, cô lập dependency/runtime và làm log/task state rõ hơn. Đổi lại cần image, mounts, network, MySQL/MinIO config và xử lý container startup.

### Vì sao `parallelism=1`/một active DAG?

Kiểm soát RAM và tránh nhiều batch cùng ghi/publication. Đổi lại throughput thấp hơn; song song hóa trong task vẫn có thể tồn tại nhưng cần memory budget.

### Vì sao dependency tách stage?

Cho phép retry/re-run stage, quan sát từng boundary và không để forecast đọc candidate chưa quality. Đổi lại DAG dài hơn và cần contract giữa các stage.

### Khi nào DAG hiện tại không đủ?

Cần thay đổi nếu có nhiều writer/consumer động, streaming event, task hàng nghìn symbol độc lập cần scheduling granular, hoặc cần transaction xuyên object/SQL. Không giải quyết bằng cách thêm mũi tên tùy ý.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Airflow xanh | Chỉ job exit 0; cần xem quality/report/data freshness. |
| Retry | Lặp task, không tự sửa dữ liệu/logic/idempotency. |
| `all_success` | Downstream chỉ chạy khi upstream success theo scheduler. |
| `max_active_runs=1` | Chỉ giới hạn DAG runs, không phải global lock. |
| DockerOperator | Chạy command trong container, không phải scheduler làm data processing. |
| Task partial | Python phải quy định partial có exit 0 hay 1 theo policy. |
| Consumer pin | Dùng `ANCHOR_PIN_RUN` để đọc cùng snapshot. |

**Câu hỏi gài:** “Có cần Airflow nếu các task chạy tuần tự?”

> Có giá trị ở dependency, retry, log, lịch, task state và khả năng rerun/quan sát; `parallelism=1` là giới hạn RAM hiện tại, không phải bản chất Airflow.

## 6. Quiz tự kiểm tra

### Câu 1 — DAG là gì?

A. Database.
B. Đồ thị task/dependency.
C. Parquet file.
D. Model ML.

**Đáp án: B.**

**Giải thích đúng:** DAG mô tả thứ tự/điều kiện chạy.

**Vì sao lựa chọn khác sai:** A/C/D thuộc thành phần khác.

### Câu 2 — `a >> b` nghĩa gì?

A. Gọi b ngay.
B. a là upstream dependency của b.
C. Copy data.
D. Retry a.

**Đáp án: B.**

**Giải thích đúng:** Scheduler dùng graph để quyết định b.

**Vì sao lựa chọn khác sai:** A/C/D sai semantics.

### Câu 3 — DockerOperator làm gì?

A. Vẽ chart.
B. Chạy command trong container.
C. Tạo model.
D. Lưu MySQL transaction.

**Đáp án: B.**

**Giải thích đúng:** Nó tạo process/container task.

**Vì sao lựa chọn khác sai:** A/C/D không phải role chính.

### Câu 4 — Retry hữu ích nhất khi nào?

A. Network/container transient failure.
B. Schema bug cố định.
C. Giá provider sai.
D. Wrong code logic.

**Đáp án: A.**

**Giải thích đúng:** Retry không chữa deterministic logic/data issue.

**Vì sao lựa chọn khác sai:** B/C/D cần sửa nguyên nhân.

### Câu 5 — `all_success` nghĩa gì?

A. Một upstream thành công là đủ.
B. Upstream phải success theo rule.
C. Luôn chạy dù upstream fail.
D. Retry vô hạn.

**Đáp án: B.**

**Giải thích đúng:** Đây là trigger rule chặt.

**Vì sao lựa chọn khác sai:** A/C/D sai.

### Câu 6 — Gold fail thì task sau thế nào?

A. Commit vẫn luôn chạy.
B. Quality/commit không được chạy theo dependency all_success.
C. React tự commit.
D. Head tự đổi.

**Đáp án: B.**

**Giải thích đúng:** Gold failure trả non-zero và chain bị chặn.

**Vì sao lựa chọn khác sai:** A/C/D trái graph/publication.

### Câu 7 — `ANCHOR_PIN_RUN` dùng làm gì?

A. Pin consumer vào batch.
B. Đặt password.
C. Chọn CSS.
D. Tắt retry.

**Đáp án: A.**

**Giải thích đúng:** Catalog resolve run→snapshot/version.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 8 — `max_active_runs=1` bảo đảm gì?

A. Không có lệnh thủ công nào chạy.
B. Tối đa một run của DAG active.
C. Không có retry.
D. MinIO ACID.

**Đáp án: B.**

**Giải thích đúng:** Scope chỉ ở DAG run.

**Vì sao lựa chọn khác sai:** A/C/D phóng đại guarantee.

### Câu 9 — Python entrypoint báo lỗi bằng gì?

A. Luôn return 0.
B. Return 1 khi exception/invalid result.
C. Đổi CSS.
D. Ghi Gold bất kể.

**Đáp án: B.**

**Giải thích đúng:** Airflow dùng exit status để biết task fail.

**Vì sao lựa chọn khác sai:** A che lỗi; C/D không phải status.

### Câu 10 — Retry sau object write cần gì?

A. Idempotency/version/side-effect policy.
B. Xóa log.
C. Random path.
D. Bỏ catalog.

**Đáp án: A.**

**Giải thích đúng:** Crash có thể xảy ra sau side effect.

**Vì sao lựa chọn khác sai:** B/C/D làm audit tệ hơn.

### Câu 11 — Consumer nằm sau commit vì sao?

A. Tránh đọc candidate chưa approve.
B. Để chart đẹp.
C. Để train nhanh.
D. Vì React yêu cầu.

**Đáp án: A.**

**Giải thích đúng:** Publication boundary phải hoàn tất trước serving/forecast.

**Vì sao lựa chọn khác sai:** B/C/D không phải lý do.

### Câu 12 — `parallelism=1` là gì?

A. Không thể song song ở mọi code.
B. Giới hạn task execution để kiểm soát resource.
C. Tắt Airflow.
D. Tạo snapshot.

**Đáp án: B.**

**Giải thích đúng:** Internal worker parallelism vẫn là vấn đề riêng.

**Vì sao lựa chọn khác sai:** A/C/D sai.

### Câu 13 — Airflow success chứng minh gì?

A. Task process thành công theo exit code.
B. Giá luôn đúng.
C. Model sinh lời.
D. Provider không sửa.

**Đáp án: A.**

**Giải thích đúng:** Data/model quality cần kiểm riêng.

**Vì sao lựa chọn khác sai:** B/C/D vượt bằng chứng.

### Câu 14 — DAG schedule `30 8,21 * * *` nghĩa gì?

A. Hai mốc 08:30 và 21:30 UTC mỗi ngày theo lịch cron.
B. Mỗi 30 ngày.
C. Chỉ thứ Bảy.
D. Khi UI mở.

**Đáp án: A.**

**Giải thích đúng:** Đọc theo cron expression.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Khi debug task không chạy, kiểm gì trước?

A. Dependency, trigger rule, upstream state, retry và logs.
B. CSS.
C. Forecast metric.
D. Xóa database.

**Đáp án: A.**

**Giải thích đúng:** Đây là scheduler/task path.

**Vì sao lựa chọn khác sai:** B/C/D không an toàn/không liên quan.

## Ghi nhớ trước khi thuyết trình

> “Airflow điều phối graph; DockerOperator chạy job trong container; `all_success` chặn task sau khi upstream fail; retry chỉ xử lý lỗi tạm thời. Consumer nhận `ANCHOR_PIN_RUN` sau commit. Airflow success chỉ nói process exit 0, không tự chứng minh data/model đúng.”
