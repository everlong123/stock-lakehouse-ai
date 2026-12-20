# 03 — Volume, persistence và environment variables

> **Mục tiêu:** hiểu dữ liệu sống ở đâu sau khi container restart, bind mount/volume khác nhau thế nào và environment variable cấu hình runtime ra sao.

## 1. Tóm tắt 30 giây và bài toán thực tế

Container filesystem không nên được coi là persistent data. Compose bind-mount MySQL data vào `/var/lib/docker-data/mysql`, MinIO vào `/var/lib/docker-data/minio`, Airflow logs/config vào WSL paths/volumes, models/logs vào backend bind mounts. Environment variables chỉ định DB/MinIO/provider/orchestrator/API keys; secrets không nên đưa vào frontend/build output.

```text
MySQL data → WSL bind mount
MinIO data → WSL bind mount
Airflow metadata/config/logs → named/bind volumes
Model artifacts → HOST_MODELS_DIR bind mount
Backend logs → HOST_LOGS_DIR/logs bind mount
Frontend assets → image layer (rebuild để đổi)
```

## 2. Mental model và luồng dữ liệu

### Persistence

- `mysql` writes `/var/lib/mysql` → host bind mount giữ DB qua container restart.
- `minio` writes `/data` → host bind mount giữ buckets/Parquet.
- `frontend` static bundle nằm image nginx; source change cần rebuild image.
- Airflow config/reader/logs cần volume để scheduler state/log status tồn tại.
- Batch container mount models/logs/app/scripts từ Airflow host paths.

### Environment domains

| Domain | Ví dụ |
|---|---|
| DB | `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `DATABASE_URL` |
| Storage | `STORAGE_BACKEND`, `MINIO_ENDPOINT`, access/secret |
| Source | `DATA_SOURCE`, provider API keys |
| Orchestration | `ORCHESTRATOR`, `ANCHOR_CATALOG`, `AUTO_REFRESH_ENABLED` |
| Model | `MODEL_DIR`, `HOST_MODELS_DIR` |
| Frontend build | `VITE_API_BASE_URL` |
| Agent | `LLM_PROVIDER`, `GEMINI_API_KEY`, `AGENT_REDIS_URL` |

Frontend `VITE_*` được bake lúc build; backend runtime env đọc khi container/process khởi động.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Volumes/env | [`docker-compose.yml`](../../docker-compose.yml) |
| Backend config | [`backend/app/core/config.py`](../../backend/app/core/config.py) |
| Frontend build arg | [`frontend/Dockerfile`](../../frontend/Dockerfile) |
| MinIO storage | [`backend/app/lakehouse/minio_storage.py`](../../backend/app/lakehouse/minio_storage.py) |
| Local storage | [`backend/app/lakehouse/local_storage.py`](../../backend/app/lakehouse/local_storage.py) |
| Quick start/env | [`README.md`](../../README.md), [`START.md`](../../START.md) |

### Pattern cần hiểu

- Bind mount: host path ↔ container path, phù hợp persistence/inspect.
- Named volume: Docker quản lý lifecycle, phù hợp Airflow config/reader.
- `env_file` bổ sung/đọc backend env; explicit Compose environment có precedence tùy config/load order.
- `${VAR:-default}` cho phép runtime override với default.
- `VITE_API_BASE_URL` build-time, không phải secret.

## 4. Tư duy thiết kế và trade-off

### Vì sao WSL ext4 thay `/mnt/d` cho data lớn?

Parquet I/O qua NTFS/9P chậm hơn ext4; bind mounts trên WSL ext4 cải thiện throughput. Đổi lại Windows không thấy path như thư mục bình thường, phải dùng `\\wsl$`/WSL tooling và backup volume cẩn thận.

### Vì sao models mount riêng?

Airflow batch và backend API cần cùng model artifacts; mount chung tránh mỗi image có registry khác. Đổi lại thay model trên shared path cần kiểm version/activation.

### Environment trade-off

Env linh hoạt local/Compose nhưng dễ drift giữa Windows backend, Docker backend và Airflow batch. Cần ghi rõ effective config/runtime, không chỉ đọc `.env` một nơi.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Container recreate | Data còn nếu volume/bind mount đúng. |
| Frontend source đổi | Cần rebuild image/static bundle. |
| Backend env mismatch | Có thể đọc DB/MinIO khác; kiểm effective config. |
| Model mount thiếu | Batch không thấy registry/artifact, forecast skip/fail. |
| Secret frontend | Không đưa API key vào VITE/client bundle. |
| `/mnt/d` data lớn | I/O chậm hơn WSL ext4, ảnh hưởng batch. |

**Câu hỏi gài:** “Container bị xóa thì dữ liệu có mất không?”

> Tùy loại dữ liệu và mount. MySQL/MinIO/Airflow data nằm bind/named volume nên được giữ nếu mount còn; dữ liệu chỉ trong writable layer container có thể mất. Phải kiểm compose volume thực tế.

## 6. Quiz tự kiểm tra

### Câu 1 — MySQL persistence nằm ở đâu?

A. WSL bind mount `/var/lib/docker-data/mysql` → `/var/lib/mysql`.
B. React localStorage.
C. Image layer only.
D. Airflow DAG.

**Đáp án: A.**

**Giải thích đúng:** Compose mount data directory.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 2 — MinIO `/data` là gì?

A. Object data mount.
B. Backend API code.
C. Frontend route.
D. MySQL schema.

**Đáp án: A.**

**Giải thích đúng:** Bucket data persists there.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — `VITE_API_BASE_URL` thời điểm nào?

A. Build-time frontend.
B. MySQL transaction.
C. Airflow retry.
D. Gold commit.

**Đáp án: A.**

**Giải thích đúng:** Dockerfile ARG/ENV during npm build.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Secret Gemini nên ở đâu?

A. Backend runtime env/secret.
B. `VITE_GEMINI_KEY` frontend.
C. Chart props.
D. Public URL.

**Đáp án: A.**

**Giải thích đúng:** Client bundle public.

**Vì sao lựa chọn khác sai:** B/C/D leak.

### Câu 5 — Model mount dùng để gì?

A. Chia sẻ artifacts giữa API/batch.
B. Lưu CSS.
C. Lưu MySQL.
D. Tạo network.

**Đáp án: A.**

**Giải thích đúng:** `HOST_MODELS_DIR`/data models.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Bind mount khác image layer?

A. Bind mount nằm ngoài image và persist theo host; image layer thuộc image.
B. Không khác.
C. Bind mount chỉ CSS.
D. Image layer luôn backup.

**Đáp án: A.**

**Giải thích đúng:** Persistence semantics.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Vì sao WSL ext4?

A. I/O Parquet nhanh hơn `/mnt/d` bridge.
B. Vì React.
C. Vì port 8088.
D. Vì MySQL schema.

**Đáp án: A.**

**Giải thích đúng:** Storage performance.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — `env_file` giải quyết gì?

A. Nạp biến môi trường cho service.
B. Tạo volume.
C. Build React route.
D. Commit snapshot.

**Đáp án: A.**

**Giải thích đúng:** Runtime config.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Nếu model mount thiếu?

A. Batch có thể không thấy model/forecast skip.
B. MinIO tự train.
C. React tự sửa.
D. MySQL tự tạo model.

**Đáp án: A.**

**Giải thích đúng:** Artifacts cần shared path.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Frontend source đổi trong image cần gì?

A. Rebuild frontend image.
B. Restart MySQL.
C. Retry Airflow.
D. SQL migration.

**Đáp án: A.**

**Giải thích đúng:** Static bundle baked in build.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Runtime env drift nguy hiểm vì sao?

A. Processes có thể đọc khác DB/MinIO/orchestrator.
B. CSS đổi.
C. Chart đổi màu.
D. Tăng Sharpe.

**Đáp án: A.**

**Giải thích đúng:** Config boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Container writable layer có persistent không?

A. Không nên coi là persistent.
B. Luôn backup.
C. Là MySQL.
D. Là named volume.

**Đáp án: A.**

**Giải thích đúng:** Chỉ mount/volume được thiết kế persistence.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — `HOST_LOGS_DIR` dùng làm gì?

A. Mount logs/nguồn cần batch/status.
B. Chọn ticker.
C. Tạo API version.
D. Tính RSI.

**Đáp án: A.**

**Giải thích đúng:** Shared logs/runtime mounts.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Secret trong frontend nguy hiểm vì sao?

A. Build output public cho browser.
B. React mã hóa tự động.
C. Nginx giấu.
D. Airflow bảo vệ.

**Đáp án: A.**

**Giải thích đúng:** Client code inspect được.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Volume giữ data, env định cấu hình, image chứa code/build; phải kiểm mount/runtime cụ thể.
B. Mọi data ở image.
C. Env là database.
D. Frontend giữ Gemini secret.

**Đáp án: A.**

**Giải thích đúng:** Deployment mental model.

**Vì sao lựa chọn khác sai:** B/C/D sai.
