# 01 — Docker Compose và các service

> **Mục tiêu:** hiểu service nào chạy ở đâu, profile nào bật service nào, `depends_on` chỉ bảo đảm điều gì và vì sao Airflow/batch tách khỏi FastAPI API process.

## 1. Tóm tắt 30 giây và bài toán thực tế

`docker-compose.yml` chia hệ thống thành infrastructure, application và orchestration. MySQL lưu metadata, MinIO lưu object, backend cung cấp FastAPI, frontend là React build/nginx, Airflow chạy DAG và DockerOperator khởi chạy batch container. Compose profiles quyết định tập service; không nên bật cron legacy cùng Airflow.

```text
infra/minimal:
  MySQL + MinIO (+ Redis tùy profile)

app/all:
  MySQL + MinIO + backend + frontend + Airflow + status

orchestration:
  MySQL + MinIO + Airflow + batch-init + airflow-init/status

cron:
  scheduler legacy, không chạy cùng Airflow
```

## 2. Mental model và luồng service

```mermaid
flowchart LR
    DB["mysql"] --> BE["backend"]
    ST["minio"] --> BE
    BE --> FE["frontend/nginx"]
    DB --> AF["airflow metadata"]
    ST --> AF
    AF -->|DockerOperator| JOB["backend batch image"]
    JOB --> DB
    JOB --> ST
    AF --> AS["airflow-status"]
    AS --> API["status JSON"]
```

### Service chính

| Service | Vai trò | Port host |
|---|---|---:|
| `mysql` | MySQL 8.4 metadata | 3307→3306 |
| `minio` | S3-compatible object storage | 9000 API, 9001 console |
| `backend` | FastAPI/Uvicorn | 8000 |
| `frontend` | Vite build served by nginx | 8081→80 |
| `airflow` | Scheduler/webserver/DAG | 8088 |
| `airflow-status` | Đọc Airflow metadata và ghi status file | internal |
| `agent-memory` | Redis context cache | internal |
| `scheduler` | Cron legacy, profile cron only | internal |

### Profiles

- `infra`: MySQL/MinIO.
- `app`: app stack và dependencies.
- `all`: demo đầy đủ.
- `orchestration`: Airflow/batch stack.
- `cron`: legacy scheduler, không dùng cùng Airflow.
- `restore`: one-shot MinIO data restore.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Compose services/profiles | [`docker-compose.yml`](../../docker-compose.yml) |
| Backend image | [`backend/Dockerfile`](../../backend/Dockerfile) |
| Frontend image | [`frontend/Dockerfile`](../../frontend/Dockerfile) |
| Airflow image | [`orchestration/Dockerfile`](../../orchestration/Dockerfile) |
| Quick start | [`START.md`](../../START.md), [`README.md`](../../README.md) |
| Launcher | [`start-all.ps1`](../../start-all.ps1), [`start-all.bat`](../../start-all.bat) |

### Pattern cần hiểu

- `profiles` không phải environment variable; phải chọn bằng `docker compose --profile ...`.
- `depends_on.condition` điều khiển startup dependency, không chứng minh application data ready.
- `restart: unless-stopped` giúp service process quay lại, không sửa data corruption.
- Backend image dùng cho API và DockerOperator batch với command khác nhau.
- `airflow` mount Docker socket để tạo batch containers.

## 4. Tư duy thiết kế và trade-off

### Vì sao tách service?

Tách API, storage, DB, scheduler giúp scale/debug/restart riêng và phản ánh responsibility boundary. Đổi lại nhiều container/network/volume cần vận hành.

### Vì sao Airflow không chạy trong backend?

Scheduler có lifecycle/log/retry riêng; batch nặng không chiếm process API. Đổi lại phải build batch image/mount Docker socket và chia config host/container.

### Vì sao giữ cron profile?

Cron là fallback/legacy cho môi trường riêng, nhưng chạy đồng thời Airflow sẽ tạo duplicate writes. Profile rõ giúp operator chọn một orchestrator.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| `depends_on` | Thứ tự/start condition, không phải full readiness/quality. |
| Backend healthy | HTTP health, không bảo đảm data quality. |
| Airflow container | Scheduler điều phối, job chạy backend image qua DockerOperator. |
| Cron + Airflow | Không chạy cùng, có thể duplicate batch. |
| Restart service | Không tự rollback/correct data. |
| Profile all | Bật nhiều service cho demo, không phải production SLA. |

**Câu hỏi gài:** “Tại sao không chạy tất cả trong một container?”

> Vì database, object storage, API, frontend và scheduler có lifecycle/resource/failure khác nhau. Một container đơn giản hơn lúc đầu nhưng làm coupling, restart blast radius và observability tệ hơn.

## 6. Quiz tự kiểm tra

### Câu 1 — MySQL giữ gì?

A. Metadata/transactional records.
B. React bundle.
C. Parquet chính.
D. CSS.

**Đáp án: A.**

**Giải thích đúng:** MySQL là metadata DB.

**Vì sao lựa chọn khác sai:** B/C/D sai storage role.

### Câu 2 — MinIO giữ gì?

A. Parquet/manifests/object data.
B. Browser state.
C. Airflow code only.
D. CSS only.

**Đáp án: A.**

**Giải thích đúng:** Object storage layer.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Backend port host là gì?

A. 8000.
B. 3307.
C. 8081.
D. 9001.

**Đáp án: A.**

**Giải thích đúng:** FastAPI expose 8000.

**Vì sao lựa chọn khác sai:** B MySQL; C frontend; D MinIO console.

### Câu 4 — Frontend container làm gì?

A. nginx phục vụ Vite static bundle/proxy API.
B. Train LSTM.
C. Lưu MySQL.
D. Chạy DAG.

**Đáp án: A.**

**Giải thích đúng:** Runtime frontend image.

**Vì sao lựa chọn khác sai:** B/C/D sai service.

### Câu 5 — `cron` profile nên chạy cùng Airflow?

A. Không.
B. Có luôn.
C. Chỉ khi MinIO down.
D. Chỉ trên Windows.

**Đáp án: A.**

**Giải thích đúng:** Tránh duplicate orchestration/writes.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — `depends_on: service_healthy` nghĩa gì?

A. Dependency healthcheck pass trước startup dependent.
B. Data quality pass.
C. API auth pass.
D. Model pass.

**Đáp án: A.**

**Giải thích đúng:** Startup condition scope.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Airflow Docker socket dùng để gì?

A. DockerOperator tạo batch containers.
B. Frontend route.
C. MySQL query.
D. MinIO bucket.

**Đáp án: A.**

**Giải thích đúng:** Airflow launches jobs.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — `restart: unless-stopped` bảo đảm gì?

A. Process restart theo runtime policy.
B. Data correctness.
C. Snapshot commit.
D. Model quality.

**Đáp án: A.**

**Giải thích đúng:** Process availability only.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Profile `restore` dùng cho gì?

A. One-shot copy/restore MinIO data.
B. Daily API.
C. Forecast chart.
D. Agent chat.

**Đáp án: A.**

**Giải thích đúng:** Dedicated restore service.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Redis service là gì?

A. Agent memory cache.
B. Gold store.
C. Airflow metadata.
D. Frontend server.

**Đáp án: A.**

**Giải thích đúng:** `agent-memory` Redis.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Profiles có phải network không?

A. Không, là service selection groups.
B. Có.
C. Là volume.
D. Là port.

**Đáp án: A.**

**Giải thích đúng:** Compose profile semantics.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Batch và API dùng cùng backend image có nghĩa gì?

A. Cùng source/dependencies, command/runtime khác.
B. Cùng process.
C. Cùng port bắt buộc.
D. Cùng database transaction.

**Đáp án: A.**

**Giải thích đúng:** Image reuse, process isolation.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Service restart có chữa orphan object không?

A. Không.
B. Có luôn.
C. Chỉ nếu GZip.
D. Chỉ nếu React.

**Đáp án: A.**

**Giải thích đúng:** Cần retention/audit.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Vì sao tách Airflow status service?

A. Đọc metadata/log state và cung cấp status file cho API.
B. Train model.
C. Lưu Bronze.
D. Serve React.

**Đáp án: A.**

**Giải thích đúng:** Observability bridge.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Compose nối service/runtime; health/restart/profile không tự chứng minh data correctness.
B. Container green = snapshot pass.
C. All profile = production SLA.
D. Cron/Airflow chạy chung.

**Đáp án: A.**

**Giải thích đúng:** Phân biệt infra/process/data quality.

**Vì sao lựa chọn khác sai:** B/C/D sai.
