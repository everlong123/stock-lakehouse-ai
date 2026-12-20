# 05 — Chạy local, debug và phản biện triển khai

> **Mục tiêu:** biết chạy stack local đúng mode, kiểm port/log/health và trả lời câu hỏi môi trường chạy.

## 1. Tóm tắt 30 giây và bài toán thực tế

Quick start hiện dùng `start-all.bat`/`start-all.ps1`: MySQL/MinIO/Airflow chạy trong WSL2/Docker, FastAPI và Vite chạy trên Windows; frontend mặc định 5173, API 8000, Airflow 8088. Launcher tắt cron cũ, đặt `ORCHESTRATOR=airflow` và hiển thị log. Khi lỗi, phân biệt code/build/env/port/health/data quality thay vì restart mù.

## 2. Mental model và luồng chạy

```text
PowerShell/CMD launcher
  → WSL2 Docker profiles orchestration
      MySQL/MinIO/Airflow/status
  → Windows backend Uvicorn :8000
  → Windows Vite :5173
  → browser 127.0.0.1:5173
  → /api proxy/backend
```

### Local checklist

1. WSL2 Ubuntu-24.04/Docker Engine.
2. `backend/.venv` và dependencies.
3. `frontend/node_modules`.
4. Env DB/MinIO/provider/Agent.
5. Chạy launcher từ repo root.
6. Kiểm log backend/frontend và Airflow health/status JSON.
7. Mở web/API/quality/system.
8. Dừng bằng `stop-all.bat`/PowerShell, giữ data mặc định.

### Docker mode

Dùng Docker khi code ổn định; rebuild batch image khi thay Python code đóng gói. `docker compose --profile infra up -d` chỉ bật infra; `app/all` bật app; `orchestration` bật scheduler/batch. Không chạy cron cùng Airflow.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Quick start | [`START.md`](../../START.md) |
| Launcher | [`start-all.ps1`](../../start-all.ps1), [`stop-all.ps1`](../../stop-all.ps1) |
| Compose | [`docker-compose.yml`](../../docker-compose.yml) |
| Backend logs | `backend/logs/dev-backend.log` |
| Frontend logs | `backend/logs/dev-frontend.log` |
| Airflow status | `backend/logs/monitor/airflow.json` |
| Local env | [`backend/.env`](../../backend/.env), `.env.local` nếu có |
| Health/API docs | `/api/v1/health`, `/docs`, `/redoc` |

### Pattern cần hiểu

- Launcher là source of truth cho local machine mode/WSL IP/ports.
- `-RebuildBatch` rebuilds backend image used by DockerOperator.
- `-DevOnly` stop app but keep infrastructure/WSL.
- `docker compose ps/logs` check process; API `/system` check data/status.
- Pagefile/RAM issues can kill heavy process without Python traceback.

## 4. Tư duy thiết kế và trade-off

### Vì sao local hybrid Windows+WSL?

Giữ dev UX Vite/FastAPI trên Windows và hạ tầng/Parquet/Docker trên WSL. Đổi lại cần IP/port/env relay và dễ drift local/container configs.

### Vì sao có `infra` profile?

Cho phép chạy MySQL/MinIO riêng khi debug backend/frontend. Đổi lại operator phải biết app dependencies chưa chạy.

### Vì sao rebuild batch riêng?

Airflow DockerOperator dùng image backend; source Python thay đổi nhưng image cũ vẫn chạy nếu không rebuild. Đổi lại rebuild tốn thời gian.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| Web port | Local Vite 5173; Docker nginx host 8081. |
| API port | 8000. |
| Airflow | 8088. |
| MySQL external | 3307; internal service 3306. |
| MinIO | API 9000, console 9001. |
| Logs | backend dev logs + monitor airflow JSON. |
| App biến mất | Kiểm pagefile/RAM/WSL và logs, không chỉ traceback. |
| Build đổi code | Rebuild đúng image/profile, đặc biệt batch. |

**Câu hỏi gài:** “Vì sao web mở được nhưng data fail?”

> Web/nginx/Vite có thể healthy độc lập với backend, MySQL, MinIO, provider, snapshot và quality. Kiểm từng layer từ network/API đến data status.

## 6. Quiz tự kiểm tra

### Câu 1 — Quick start command nào?

A. `start-all.bat`/`start-all.ps1` từ root.
B. Chỉ mở index.html.
C. Chỉ start MySQL.
D. Chỉ Airflow.

**Đáp án: A.**

**Giải thích đúng:** Launcher phối hợp hybrid local/WSL.

**Vì sao lựa chọn khác sai:** B/C/D thiếu services.

### Câu 2 — Local web port?

A. 5173.
B. 8000.
C. 8088.
D. 3307.

**Đáp án: A.**

**Giải thích đúng:** Vite dev.

**Vì sao lựa chọn khác sai:** B API; C Airflow; D MySQL.

### Câu 3 — Docker frontend host port?

A. 8081.
B. 5173.
C. 9000.
D. 3306.

**Đáp án: A.**

**Giải thích đúng:** nginx `8081:80`.

**Vì sao lựa chọn khác sai:** B dev Vite; C MinIO; D internal MySQL.

### Câu 4 — FastAPI port?

A. 8000.
B. 8081.
C. 8088.
D. 9001.

**Đáp án: A.**

**Giải thích đúng:** Uvicorn/Compose mapping.

**Vì sao lựa chọn khác sai:** B/C/D sai service.

### Câu 5 — Airflow UI port?

A. 8088.
B. 8000.
C. 5173.
D. 3307.

**Đáp án: A.**

**Giải thích đúng:** Compose webserver port.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Khi đổi Python batch code cần gì?

A. `-RebuildBatch`/rebuild backend image phù hợp.
B. Chỉ refresh browser.
C. Đổi CSS.
D. Xóa MySQL.

**Đáp án: A.**

**Giải thích đúng:** DockerOperator dùng image.

**Vì sao lựa chọn khác sai:** B/C/D không cập nhật image.

### Câu 7 — `-DevOnly` nghĩa gì?

A. Dừng app, giữ infrastructure/WSL.
B. Xóa data.
C. Chạy forecast.
D. Tắt tất cả.

**Đáp án: A.**

**Giải thích đúng:** Stop scope.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Web healthy/data fail vì sao?

A. Process/UI health khác data quality.
B. Không thể.
C. Vì CSS.
D. Vì TypeScript.

**Đáp án: A.**

**Giải thích đúng:** Multiple health layers.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Kiểm API docs ở đâu?

A. `/docs`/`/redoc` backend.
B. MinIO console only.
C. Airflow DAG.
D. MySQL CLI.

**Đáp án: A.**

**Giải thích đúng:** FastAPI docs.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Khi app biến mất không traceback?

A. Kiểm pagefile/RAM/WSL/logs/process.
B. Chắc chắn React.
C. Xóa data.
D. Đổi API version.

**Đáp án: A.**

**Giải thích đúng:** OS/WSL có thể kill process.

**Vì sao lựa chọn khác sai:** B/C/D suy diễn.

### Câu 11 — Docker Compose infra profile làm gì?

A. Bật MySQL/MinIO hạ tầng.
B. Bật tất cả frontend.
C. Chạy Agent.
D. Build LSTM.

**Đáp án: A.**

**Giải thích đúng:** Profile scope.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Logs local chính ở đâu?

A. `backend/logs/dev-backend.log`, `dev-frontend.log`.
B. CSS.
C. MySQL table only.
D. Browser title.

**Đáp án: A.**

**Giải thích đúng:** Quick Start.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Airflow status JSON dùng để gì?

A. API/System page đọc scheduler/run/task status.
B. Lưu OHLC.
C. Lưu CSS.
D. Train model.

**Đáp án: A.**

**Giải thích đúng:** airflow-status bridge.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Không nên chạy gì cùng Airflow?

A. Cron legacy scheduler profile.
B. Frontend.
C. MySQL.
D. MinIO.

**Đáp án: A.**

**Giải thích đúng:** Duplicate orchestrator/writer.

**Vì sao lựa chọn khác sai:** B/C/D là dependencies/clients.

### Câu 15 — Câu kết luận đúng?

A. Triển khai phải kiểm process, network, volume/env, health và data quality riêng.
B. Web mở = toàn hệ thống đúng.
C. Restart là recovery đầy đủ.
D. Port host = port container mọi nơi.

**Đáp án: A.**

**Giải thích đúng:** Deployment mental model đa lớp.

**Vì sao lựa chọn khác sai:** B/C/D sai.
