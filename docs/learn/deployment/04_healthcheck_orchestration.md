# 04 — Healthcheck và orchestration

> **Mục tiêu:** phân biệt container health, service readiness, Airflow scheduler status và data quality; hiểu DockerOperator/cron mode.

## 1. Tóm tắt 30 giây và bài toán thực tế

Compose healthchecks: MySQL dùng `mysqladmin ping`, backend gọi `/api/v1/health`, frontend gọi nginx root. Airflow depends on MySQL/MinIO/init/batch-init; scheduler dùng LocalExecutor parallelism 1 và DockerOperator tạo batch container. `airflow-status` đọc metadata mỗi 15s và ghi JSON cho API. Healthcheck process không thay quality gate/data freshness.

## 2. Mental model và luồng dữ liệu

```text
Container health
  → depends_on/startup order
  → Airflow scheduler heartbeat
  → DAG task state/exit code
  → quality gate/catalog state
  → System Status UI
```

### Health layers

| Layer | Câu hỏi |
|---|---|
| Container health | Process/HTTP probe có trả lời không? |
| Dependency readiness | Service đủ sẵn để dependent start chưa? |
| Airflow status | Scheduler heartbeat/DAG/task state thế nào? |
| Data quality | Giá/layer/coverage/checks có pass không? |
| Publication | Head/member snapshot nào serving? |

Không được lấy green backend để kết luận data quality pass.

### Orchestrator modes

- Compose app/all: `ORCHESTRATOR=airflow`, `AUTO_REFRESH_ENABLED=false`; Airflow sở hữu batch.
- Cron profile: scheduler legacy chạy `backend/crontab`, không cùng Airflow.
- In-process/local riêng: chỉ môi trường được cấu hình riêng, không trộn với production catalog flow.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Compose healthchecks | [`docker-compose.yml`](../../docker-compose.yml) |
| Airflow DAG/status | [`orchestration/dags/lakehouse_daily.py`](../../orchestration/dags/lakehouse_daily.py), [`orchestration/status.py`](../../orchestration/status.py) |
| Health API | [`backend/app/api/v1/endpoints/health.py`](../../backend/app/api/v1/endpoints/health.py) |
| System UI | [`frontend/src/pages/SystemStatus.tsx`](../../frontend/src/pages/SystemStatus.tsx) |
| Job exit status | [`backend/scripts/run_scheduled_job.py`](../../backend/scripts/run_scheduled_job.py) |
| Cron profile | [`backend/crontab`](../../backend/crontab) |

### Pattern cần hiểu

- `healthcheck` container probe ≠ `/quality/gate`.
- `depends_on.condition` startup ordering ≠ data ready.
- Airflow `wait -n` runs scheduler/webserver and exits if either dies.
- `airflow-status` atomic temp-file replace avoids partial JSON.
- `AUTO_REFRESH_ENABLED=false` prevents duplicate in-process refresh.

## 4. Tư duy thiết kế và trade-off

### Vì sao có nhiều health layers?

Process can be up while data stale/corrupt; separating health/data quality/publication gives truthful status. Đổi lại UI/operator phải đọc nhiều signals.

### Vì sao Airflow parallelism 1?

Kiểm soát RAM/WLS và heartbeat trong môi trường demo. Đổi lại DAG throughput thấp; không phải thiết kế scale-out.

### Vì sao cron không chạy cùng Airflow?

Hai scheduler cùng ingest/ghi sẽ duplicate/race. Profiles cho phép chọn mode rõ.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| MySQL healthy | Connection ready, không data quality. |
| Backend healthy | HTTP app trả lời, không Gold freshness. |
| Airflow heartbeat stale | Scheduler unhealthy, task state có thể cũ. |
| Quality failed | Data/publication problem dù containers green. |
| Cron + Airflow | Không chạy cùng để tránh duplicate. |
| Frontend health | nginx root serving, không backend data truth. |

**Câu hỏi gài:** “Tất cả container healthy thì có thể demo dữ liệu không?”

> Chưa đủ. Cần kiểm quality gate, snapshot/head, freshness và API/data version. Container health chỉ là lớp hạ tầng.

## 6. Quiz tự kiểm tra

### Câu 1 — MySQL healthcheck dùng gì?

A. `mysqladmin ping`.
B. Gold checksum.
C. React query.
D. Airflow DAG.

**Đáp án: A.**

**Giải thích đúng:** Container probe.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 2 — Backend healthcheck gọi gì?

A. `/api/v1/health`.
B. `/api/v1/backtests/run`.
C. MinIO console.
D. MySQL CLI.

**Đáp án: A.**

**Giải thích đúng:** Compose HTTP probe.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Health green có nghĩa data pass?

A. Không.
B. Có luôn.
C. Chỉ khi frontend.
D. Chỉ khi Airflow.

**Đáp án: A.**

**Giải thích đúng:** Data quality separate.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — `airflow-status` làm gì?

A. Đọc Airflow metadata và ghi status JSON.
B. Tạo Gold.
C. Serve nginx.
D. Train model.

**Đáp án: A.**

**Giải thích đúng:** Observability bridge.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Vì sao temp file replace?

A. Tránh API đọc JSON nửa chừng.
B. Đổi port.
C. Cache React.
D. Tính Sharpe.

**Đáp án: A.**

**Giải thích đúng:** Atomic-ish status update.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Airflow parallelism 1 trade-off?

A. RAM/heartbeat tốt hơn, throughput thấp hơn.
B. Không có trade-off.
C. Tắt Docker.
D. Tăng API port.

**Đáp án: A.**

**Giải thích đúng:** Resource control.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Cron profile chạy cùng Airflow?

A. Không.
B. Có luôn.
C. Chỉ khi backend healthy.
D. Chỉ trên frontend.

**Đáp án: A.**

**Giải thích đúng:** Tránh duplicate writer.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — `AUTO_REFRESH_ENABLED=false` trong app/all để gì?

A. Airflow là owner batch, tránh in-process duplicate.
B. Tắt API.
C. Tắt MinIO.
D. Tắt React.

**Đáp án: A.**

**Giải thích đúng:** Orchestration ownership.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Quality failed có thể cùng backend healthy không?

A. Có.
B. Không.
C. Chỉ nếu nginx.
D. Chỉ nếu MySQL.

**Đáp án: A.**

**Giải thích đúng:** Process/data claims tách.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Airflow scheduler status dựa vào gì?

A. Heartbeat/DAG/task state.
B. RSI.
C. MinIO row.
D. React state.

**Đáp án: A.**

**Giải thích đúng:** Scheduler metadata.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Frontend healthcheck kiểm gì?

A. nginx root response.
B. Gold quality.
C. MySQL transaction.
D. Provider data.

**Đáp án: A.**

**Giải thích đúng:** Static web availability.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — DockerOperator failure thấy ở đâu?

A. Task/container exit/logs/Airflow state.
B. CSS only.
C. MySQL row only.
D. React title.

**Đáp án: A.**

**Giải thích đúng:** Batch orchestration observability.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — `depends_on` có đợi Gold quality không?

A. Không, chỉ startup/service condition.
B. Có luôn.
C. Chỉ frontend.
D. Chỉ MinIO.

**Đáp án: A.**

**Giải thích đúng:** Quality là DAG/application stage.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — System page nên hiển thị quality riêng vì sao?

A. User không nhầm service online với data correct.
B. Để tăng CSS.
C. Để train model.
D. Để đổi port.

**Đáp án: A.**

**Giải thích đúng:** Truthful status.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Health, orchestration state, data quality và publication là các lớp khác nhau.
B. Health green = tất cả pass.
C. Cron/Airflow cùng tốt.
D. Polling status = realtime market.

**Đáp án: A.**

**Giải thích đúng:** Deployment mental model.

**Vì sao lựa chọn khác sai:** B/C/D sai.
