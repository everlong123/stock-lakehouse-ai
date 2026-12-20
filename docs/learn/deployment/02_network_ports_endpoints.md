# 02 — Network, port và endpoint

> **Mục tiêu:** phân biệt host port/container port, service DNS, host network của MinIO và endpoint mà Windows/browser/containers dùng.

## 1. Tóm tắt 30 giây và bài toán thực tế

Docker network `app_net` cho container gọi nhau bằng service name như `mysql`, `backend`, `agent-memory`; không dùng localhost giữa containers. MySQL map host `3307→3306`, frontend `8081→80`, Airflow `8088→8088`; backend host `8000→8000`. MinIO dùng `network_mode: host`, nên endpoint/host-gateway khác service network thông thường.

```text
Browser/Windows:
  127.0.0.1:5173 → Vite dev
  127.0.0.1:8000 → FastAPI
  127.0.0.1:8081 → nginx frontend container
  127.0.0.1:8088 → Airflow
  127.0.0.1:3307 → MySQL
  127.0.0.1:9000/9001 → MinIO API/console

Inside Compose:
  backend → mysql:3306
  batch → mysql:3306, minio:9000
  nginx → backend:8000
```

## 2. Mental model và luồng network

### Host vs container port

`ports: "3307:3306"` nghĩa host connect 3307, container network connect service `mysql:3306`. Không dùng host port 3307 giữa containers.

### Docker DNS

`app_net` embedded DNS resolve service name. nginx `proxy_pass http://backend:8000`; Airflow batch network dùng backend image và `MYSQL_HOST=mysql`/`MINIO_ENDPOINT=minio:9000`.

### MinIO host network

MinIO chạy host network để tránh Docker bridge/WSL routing issues. Batch dùng `extra_hosts: minio:host-gateway`; Windows local dùng IP/relay theo launcher/local env. Đừng hardcode WSL 172.x address lâu dài.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Ports/networks | [`docker-compose.yml`](../../docker-compose.yml) |
| nginx proxy | [`frontend/nginx.conf`](../../frontend/nginx.conf) |
| Frontend dev proxy | [`frontend/vite.config.ts`](../../frontend/vite.config.ts) |
| Runtime config | [`backend/app/core/config.py`](../../backend/app/core/config.py) |
| Launcher IP/ports | [`start-all.ps1`](../../start-all.ps1), [`START.md`](../../START.md) |

### Pattern cần hiểu

- `localhost` trong browser là Windows host; `localhost` trong container là chính container.
- Service name là DNS name trong Compose network.
- `proxy_pass http://backend:8000` không dùng WSL fixed IP.
- `VITE_API_BASE_URL=/api/v1` trong nginx build dùng relative API proxy.
- MinIO host network cần gateway/endpoint phù hợp từng runtime.

## 4. Tư duy thiết kế và trade-off

### Vì sao frontend nginx proxy `/api`?

Browser chỉ cần cùng origin frontend; nginx chuyển `/api` đến backend service, giảm CORS/proxy complexity. Đổi lại nginx config phải đúng route/timeout.

### Vì sao host/container port khác?

Tránh conflict trên host và giữ service-to-service network chuẩn. Đổi lại operator phải nhớ port mapping.

### Vì sao MinIO host network?

Giải quyết routing WSL/host đã gặp; đổi lại service không hoàn toàn giống bridge-network service và cần `host-gateway`/relay config.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Backend→MySQL | Dùng `mysql:3306`, không localhost:3307. |
| Browser→MySQL | Host port 3307, nhưng app không cho frontend query trực tiếp. |
| nginx 502 | Kiểm backend service/DNS/health, không đổi WSL IP mù. |
| MinIO connection | Kiểm endpoint/network_mode/host-gateway/relay. |
| Port conflict | 8080 host đã bận nên frontend 8081; Airflow 8088. |
| API base URL | Dev/prod proxy/env phải cùng contract `/api/v1`. |

**Câu hỏi gài:** “Tại sao container backend không kết nối MySQL qua localhost:3307?”

> Vì localhost trong backend là backend container. Trong Compose, service DNS `mysql` trỏ container MySQL và port nội bộ là 3306; 3307 chỉ là host mapping cho bên ngoài.

## 6. Quiz tự kiểm tra

### Câu 1 — Mapping `3307:3306` nghĩa gì?

A. Host 3307 → container 3306.
B. Host 3306 → container 3307.
C. Hai service.
D. HTTP API.

**Đáp án: A.**

**Giải thích đúng:** Docker port mapping host:container.

**Vì sao lựa chọn khác sai:** B đảo; C/D sai.

### Câu 2 — Backend gọi MySQL bằng host nào?

A. `mysql:3306`.
B. `localhost:3307` trong container.
C. `frontend:80`.
D. `minio:9001`.

**Đáp án: A.**

**Giải thích đúng:** Compose DNS/internal port.

**Vì sao lựa chọn khác sai:** B localhost sai scope; C/D sai service.

### Câu 3 — nginx gọi backend bằng gì?

A. `backend:8000`.
B. `127.0.0.1:5173`.
C. `mysql:3307`.
D. `minio:9001`.

**Đáp án: A.**

**Giải thích đúng:** service DNS trong app_net.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Frontend host port hiện tại?

A. 8081.
B. 8000.
C. 3307.
D. 8088.

**Đáp án: A.**

**Giải thích đúng:** `8081:80`.

**Vì sao lựa chọn khác sai:** B backend; C MySQL; D Airflow.

### Câu 5 — Airflow UI port?

A. 8088.
B. 8081.
C. 9000.
D. 3306.

**Đáp án: A.**

**Giải thích đúng:** Compose maps 8088.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — MinIO API/console ports?

A. 9000/9001.
B. 8000/8088.
C. 3307/3306.
D. 5173/80.

**Đáp án: A.**

**Giải thích đúng:** API vs console.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — `localhost` trong container nghĩa gì?

A. Chính container đó.
B. Windows host luôn.
C. MySQL.
D. Airflow.

**Đáp án: A.**

**Giải thích đúng:** Network namespace.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Vì sao nginx không dùng WSL fixed IP?

A. WSL IP có thể đổi; Docker DNS `backend` ổn định hơn.
B. Vì React cấm.
C. Vì MySQL.
D. Vì GZip.

**Đáp án: A.**

**Giải thích đúng:** Runtime DNS.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — `app_net` làm gì?

A. Cho containers resolve/call nhau.
B. Lưu Parquet.
C. Lưu DB.
D. Tạo page.

**Đáp án: A.**

**Giải thích đúng:** Bridge network/DNS.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Browser gọi API production qua gì?

A. Relative `/api/v1` → nginx proxy.
B. MySQL trực tiếp.
C. MinIO bucket.
D. Airflow DB.

**Đáp án: A.**

**Giải thích đúng:** Frontend/nginx boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — MinIO host network trade-off?

A. Routing ổn định hơn theo WSL nhưng endpoint/gateway cần cấu hình riêng.
B. Không có trade-off.
C. Tự tạo healthcheck.
D. Không cần volume.

**Đáp án: A.**

**Giải thích đúng:** Network mode khác bridge.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — 502 nginx debug gì?

A. Backend health/DNS/upstream port.
B. LSTM MAE.
C. RSI.
D. MySQL schema only.

**Đáp án: A.**

**Giải thích đúng:** Reverse proxy upstream.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Port host để làm gì?

A. External host/browser access.
B. Service internal DNS bắt buộc.
C. Tạo snapshot.
D. Tính fee.

**Đáp án: A.**

**Giải thích đúng:** Host mapping boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — `extra_hosts minio:host-gateway` dùng khi nào?

A. Container cần reach host-network MinIO.
B. Frontend route.
C. MySQL migration.
D. React state.

**Đáp án: A.**

**Giải thích đúng:** Gateway DNS mapping.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Phải phân biệt host port, container port, service DNS và host network.
B. Mọi service dùng localhost.
C. Frontend query DB.
D. WSL IP hardcode lâu dài.

**Đáp án: A.**

**Giải thích đúng:** Đây là network mental model.

**Vì sao lựa chọn khác sai:** B/C/D sai.
