# Anchor — Local Development Guide

> **Launcher Windows: backend/frontend local, MySQL/MinIO trong Docker của WSL.**

`start-all` chạy backend/frontend trên Windows và MySQL/MinIO trong Docker
Engine của WSL. Mọi sửa code ứng dụng không cần rebuild image. Chạy thủ công
với storage local vẫn được hỗ trợ; cấu hình đó không áp dụng cho `start-all`.

---

## TL;DR — Chạy trong 1 lệnh

```powershell
# Từ D:\School\kltn\stock-lakehouse-ai
powershell -ExecutionPolicy Bypass -File .\start-all.ps1
```

Web tự mở khi API, MySQL, MinIO và frontend/proxy sẵn sàng:
**http://127.0.0.1:5173**. Log dịch vụ: `backend/logs/dev-*.log`.
Launcher tự lấy IP WSL, dùng MySQL :3307 và MinIO :9000, thay các cổng relay cũ
và `STORAGE_BACKEND=local` trong `.env.local` khi chạy toàn bộ stack.

> **Launcher LUÔN chạy MinIO, không bao giờ chạy local.** Nó truyền biến
> `STOCK_LH_WSL_IP`, và `app/core/config.py` khi thấy biến đó sẽ ép
> `storage_backend=minio` rồi trỏ thẳng vào `${WSL_IP}:9000`. Launcher còn
> kiểm tra `GET /api/v1/pipeline/storage/status` và **dừng ngay** nếu backend
> rơi về local — để không bao giờ âm thầm hiển thị bản dữ liệu cũ hơn.
>
> Lý do phải cảnh báo (đo ngày 21/11/2026): tầng `local` và tầng MinIO **không
> cùng dữ liệu**. MinIO có 1.005 mã ở `gold` với giá đã chốt; local có 368 mã
> với giá *tạm* của phiên (AAPL 350.53 so với 342.56 ngày 20/11/2026).
> Cả hai đều là dữ liệu thật, nhưng chỉ MinIO là con số cuối cùng.

Dừng:
```powershell
powershell -ExecutionPolicy Bypass -File .\stop-all.ps1
```

Không cần `-All`: mặc định dừng backend, frontend, workers, tác vụ cập nhật,
Docker containers và WSL, giữ nguyên dữ liệu. `-DevOnly` chỉ dừng ứng dụng/tác vụ
và giữ Docker/WSL. `start-all` bật lại các tác vụ đã tắt ở lần dừng trước.

---

## Cấu trúc repo

```
stock-lakehouse-ai/
├── backend/                 # FastAPI (Python 3.11+)
│   ├── .env                 # Canonical config (Docker hostnames)
│   ├── .env.local           # TỰ TẠO, override cho local (gitignore)
│   ├── .env.local.example   # Template để copy
│   ├── .venv/               # Python virtualenv
│   └── app/
│       ├── api/             # REST routes
│       ├── core/            # config, logging, db
│       ├── lakehouse/       # Bronze/Silver/Gold storage
│       └── ...
├── frontend/                # Vite + React + TypeScript
│   ├── .env                 # Vite env
│   └── src/
├── docker-compose.yml       # Dùng SAU, khi code đã ổn
├── start-all.{ps1,bat}      # Launcher local
└── stop-all.{ps1,bat}       # Killer local
```

---

## Setup lần đầu (chỉ làm 1 lần)

### 1. Tạo file `.env.local`

Backend đọc `.env` (canonical) trước, sau đó override bằng `.env.local`
(nếu có). File này chứa config **của máy bạn**, không commit lên git.

```powershell
cd backend
Copy-Item .env.local.example .env.local
# Sửa .env.local nếu cần (port MySQL/MinIO khác mặc định, có API key, ...)
```

Mặc định `.env.local.example` đã chuẩn cho local dev:
- MySQL: `127.0.0.1:3306`
- Storage: `local` (không cần MinIO)
- Pollers (EOD/crawler/WS): **tắt** cho đỡ tốn CPU

> **Trên máy này, `.env.local` đang đặt `STORAGE_BACKEND=minio`** (đo ngày
> 21/11/2026) vì đường relay đã ổn định và — quan trọng hơn — vì tầng local
> còn đang giữ giá *tạm* của phiên giao dịch, không phải giá đã chốt. Xem
> mục 10.15.4 của `docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md`.

> **Không còn Kafka.** Apache Kafka bị gỡ khỏi dự án ngày 10/11/2026:
> batch pipeline đọc thẳng từ provider, không cần message broker. Biến
> `USE_KAFKA` / `KAFKA_BOOTSTRAP_SERVERS` đã bị xoá khỏi `app/core/config.py`.

### 2. Khởi động các dịch vụ CẦN THIẾT

#### MySQL (bắt buộc cho backend lưu metadata)

Option A — đã cài local:
```powershell
# Service phải đang chạy, port 3306, user root/123456
# Tạo schema:
mysql -u root -p123456 -e "CREATE DATABASE IF NOT EXISTS stock_lakehouse;"
```

Option B — dùng Docker cho MỖI MySQL riêng (vẫn là "local dev", chỉ 1 container):
```powershell
docker run -d --name local-mysql -p 3306:3306 `
  -e MYSQL_ROOT_PASSWORD=123456 `
  -e MYSQL_DATABASE=stock_lakehouse `
  mirror.gcr.io/library/mysql:8.4
```

#### MinIO (chỉ cần nếu bật `STORAGE_BACKEND=minio`)

```powershell
docker run -d --name local-minio -p 9000:9000 -p 9001:9001 `
  -e MINIO_ROOT_USER=minioadmin `
  -e MINIO_ROOT_PASSWORD=minioadmin `
  minio/minio server /data --console-address ":9001"
```

> **Không còn Kafka.** Apache Kafka bị gỡ khỏi dự án ngày 10/11/2026.
> Batch pipeline đọc thẳng từ provider (Yahoo / yfinance / Finnhub /
> SSI iBoard), nên không cần message broker nào cả.
>
> **Không còn realtime/tick.** Toàn bộ đường dẫn real-time (cache trong RAM
> phục vụ SSE, hai client WebSocket Finnhub + SSI iBoard) bị gỡ ngày
> 11/11/2026. Dữ liệu duy nhất là **bar NGÀY** do cron nạp vào Bronze.
> Mọi giá hiển thị trên web đều là giá đóng cửa đã lưu trong lakehouse.

### Dữ liệu cơ bản (fundamentals) — nạp thủ công

Tầng `silver_fundamentals` (bucket MinIO `stock-silver-fundamentals`) chứa
chỉ số tài chính và ba báo cáo tài chính. Nó **không** được nạp tự động —
phải nạp thủ công vì mỗi mã cần một lượt gọi riêng tới nhà cung cấp:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/v1/data/fundamental/ingest" `
  -H "Content-Type: application/json" `
  -d "[\"AAPL\",\"VCB\",\"FPT\"]"
```

Kiểm tra kết quả (đọc từ lakehouse, có `source` + `ingestion_time`):

```powershell
curl.exe "http://127.0.0.1:8000/api/v1/market/fundamental/AAPL/stored"
```

Mã Việt Nam dùng hậu tố `.VN` khi tra Yahoo, nên `VCB` sẽ trả về dữ liệu
thật. Tầng rỗng thì endpoint trả `available: false` kèm lý do — không trả số 0.

> **Lưu ý (đo ngày 21/11/2026):** provider fundamentals dùng `yfinance`
> làm đường chính vì endpoint `quoteSummary` của Yahoo đã trả HTTP 401
> ("Invalid Crumb"). Chi tiết đầy đủ ở mục 10.16 của
> `docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md`.

---

## Chạy hàng ngày

### Script tự động (khuyến nghị)

```powershell
# Từ thư mục gốc project
.\start-all.bat
```

Backend (FastAPI :8000) và frontend (Vite :5173) chạy nền; web tự mở khi sẵn sàng.
Xem log tại `backend/logs/dev-backend.log` và `backend/logs/dev-frontend.log`.
Chạy `.\stop-all.bat` để dừng toàn bộ stack, gồm Docker và WSL.

### Chạy thủ công (2 PowerShell riêng)

```powershell
# Terminal 1 - Backend
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
# Terminal 2 - Frontend
cd frontend
npm run dev
```

---

## URL map (local)

| Service       | URL                              |
|---------------|----------------------------------|
| Frontend SPA  | http://127.0.0.1:5173            |
| Agent UI      | http://127.0.0.1:5173/agent      |
| Backend API   | http://127.0.0.1:8000            |
| API docs      | http://127.0.0.1:8000/docs       |
| Health check  | http://127.0.0.1:8000/api/v1/health |

---

## Từ local sang Docker (khi code đã ổn)

Khi đã chạy local ổn ≥ 1 ngày không regress:

```powershell
# Bật Docker daemon (lightweight, không cần Desktop UI)
powershell -ExecutionPolicy Bypass -File .\start-docker-daemon.ps1

# Build + start toàn bộ stack
.\make.ps1 up-all
# hoặc: docker compose --profile all up -d --build

# Verify (~90s sau khi build xong)
.\make.ps1 health
```

Xem `docker-cheatsheet.md` để biết thêm lệnh Docker hữu ích.

---

## Troubleshooting

### App "tự tắt" giữa chừng — trang trắng, không có lỗi (đo 24/11/2026)

**Triệu chứng:** bấm "Chạy backtest" (hoặc bất kỳ tác vụ nặng) xong backend và
frontend **biến mất không dấu vết** — không traceback, không lỗi trong log, trình
duyệt chuyển sang `chrome-error://chromewebdata/`. Người dùng tưởng app hỏng.

**Đây KHÔNG phải bug code.** Windows giết process vì hết bộ nhớ ảo. Kiểm chứng:

```powershell
# Sự kiện 2004 = "low virtual memory condition" -> Windows kill process
Get-WinEvent -FilterHashtable @{LogName='System'; Id=2004} -MaxEvents 5 |
    Select-Object TimeCreated, Message | Format-List

# Commit limit hiện tại (không có chỗ dự phòng -> không swap được)
Get-CimInstance Win32_OperatingSystem |
    Select-Object @{n='CommitLimitGB';e={[math]::Round($_.TotalVirtualMemorySize/1MB,1)}}
Get-CimInstance Win32_PageFileSetting | Select-Object Name, InitialSize, MaximumSize
```

**Nguyên nhân trên máy này (đo 24/11/2026):** pagefile chỉ 2 GB và
`AutomaticManagedPagefile = False` ⇒ commit limit 33.8 GB, gần bằng RAM thật
31.8 GB. `AUTO_REFRESH_ENABLED=true` quét ~1000 mã và rebuild Silver/Gold trong
worker process (~1.5 GB mỗi worker) **song song** với uvicorn (~1.5 GB), cộng
WSL (Docker + MySQL + MinIO) 8.6 GB và Cursor ⇒ vượt trần ⇒ Windows kill thẳng.

**Đã fix trong `backend/.env.local`:**

| Biến | Giá trị | Vì sao |
|---|---|---|
| `AUTO_REFRESH_ENABLED` | `false` | Refresh vẫn chạy đúng lịch qua cron 06:00 và `backend/daily_refresh.py`; tắt ở đây chỉ để không tranh RAM khi người dùng đang bấm nút |
| `HEAVY_BACKGROUND_POOL_SIZE` | `2` | Mỗi worker giữ ~700 MB |

**Fix bổ sung (cần Administrator, một lần):**

```powershell
.\fix-pagefile.bat        # đặt pagefile system-managed trên D:
```

Cần **khởi động lại máy** để commit limit mới có hiệu lực. Ổ `C:` chỉ còn ~20 GB
nên pagefile đặt trên `D:` (còn ~72 GB).

**Kiểm tra sau khi sửa:**

```powershell
Select-String -Path backend\logs\dev-backend.log -Pattern "AutoRefreshService disabled"
```

### Backend không start, lỗi "Can't connect to MySQL"
- Kiểm tra MySQL đang chạy: `netstat -ano | findstr :3306`
- Nếu port khác 3306, sửa `MYSQL_PORT` trong `backend/.env.local`
- Test thử: `python -c "import pymysql; pymysql.connect(host='127.0.0.1', port=3306, user='root', password='123456')"`

### Docker trong WSL2 — hạ tầng "tự chết" giữa chừng

Nếu MySQL/MinIO trong WSL2 không truy cập được (`WinError 10061`), hoặc
`docker ps` luôn hiện `"Up 3 seconds"`, hoặc backend log ghi
`Falling back to local storage` — hãy làm theo thứ tự:

**Bước 1 — Bật lại Scheduled Task giữ WSL sống.**

WSL2 tắt VM khi client `wsl.exe` cuối cùng thoát, kéo theo Docker dừng. Task
`WSL-Distro-Keepalive` giữ một session mở, nhưng nó có thể bị `Disabled`:

```powershell
Get-ScheduledTask -TaskName "WSL-Distro-Keepalive" | Select TaskName, State
# Bị:  State = Disabled   -> cần bật
Enable-ScheduledTask -TaskName "WSL-Distro-Keepalive"
Start-ScheduledTask -TaskName "WSL-Distro-Keepalive"
Get-ScheduledTask -TaskName "WSL-Distro-Keepalive" | Select State   # -> Running
```

Sau đó kiểm tra có client WSL nào attach không (phải ≥ 1):

```powershell
(Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" | Measure-Object).Count
```

**Bước 2 — Bật Docker daemon và container.**

```powershell
wsl -d Ubuntu-24.04 -u root -e bash -c "systemctl start docker"
wsl -d Ubuntu-24.04 -u root -e bash -c \
  "cd /mnt/d/School/kltn/stock-lakehouse-ai && docker compose up -d mysql minio"
```

**Bước 3 — Bật relay và lấy IP WSL hiện tại.**

```powershell
wsl -d Ubuntu-24.04 -u root -e bash -c \
  "systemctl start stock-relay; python3 backend/scripts/start_relay.py --no-spawn"
wsl -d Ubuntu-24.04 -u root -e bash -c "cat /tmp/relay_endpoints.txt"
```

**Bước 4 — Trỏ `backend/.env.local` vào IP vừa lấy.**

```properties
MYSQL_HOST=<ip-vua-wsl>
MINIO_ENDPOINT=<ip-vua-wsl>:19000
DATABASE_URL=mysql+pymysql://root:123456@<ip-vua-wsl>:13307/stock_lakehouse
```

> **Vì sao dùng IP WSL chứ không `127.0.0.1`?** Đo ngày 17/11/2026: gọi
> `127.0.0.1:13307` từ Windows bị từ chối, còn gọi theo IP của VM thì thông.
> Đổi lại IP **đổi mỗi lần `wsl --shutdown`**, nên phải làm lại Bước 3–4 sau
> mỗi lần restart WSL.

**Bước 5 — Khởi động lại backend** (nó đã cache trạng thái fallback local):

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Kiểm tra đã đúng chưa:

```powershell
Select-String -Path backend\logs\*.err -Pattern "storage backend"
# Đúng: "Using MinIO storage backend"
# Sai:  "Falling back to local storage"
```

> **Cảnh báo quan trọng:** khi backend fallback sang local storage, nó **vẫn trả
> HTTP 200** nhưng với dữ liệu *rỗng*. `GET /api/v1/stocks/AAPL/latest` sẽ trả
> 404 dù dữ liệu có thật trong MinIO. Kiểm tra dữ liệu thật thẳng:
>
> ```powershell
> cd backend; .\.venv\Scripts\python.exe -c "from minio import Minio; c=Minio('<ip>:19000',access_key='minioadmin',secret_key='minioadmin',secure=False); print([b.name for b in c.list_buckets()])"
> ```

### Frontend không load được API
- Mở DevTools (F12) → tab Network
- Nếu thấy 404 với `/api/v1/...`, kiểm tra `frontend/.env` có `VITE_API_BASE_URL=http://localhost:8000/api/v1` (default đã đúng)
- Restart Vite sau khi sửa `.env` (Vite không hot-reload env)

### `.env.local` không có tác dụng
- Đảm bảo file nằm đúng chỗ: `backend/.env.local` (không phải `frontend/`)
- Restart backend sau khi sửa
- Test: `cd backend; python -c "from app.core.config import settings; print(settings.mysql_host)"` phải in ra `127.0.0.1`

### Port bị chiếm
- Backend (8000): `Get-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess | Stop-Process -Force`
- Frontend (5173): tương tự với port 5173

---

## Kiểm tra và nạp bù giá cho trang Lọc cổ phiếu

Số mã thuộc danh sách theo dõi toàn hệ thống có thể lớn hơn số mã có giá
đóng cửa vào một ngày cụ thể. Các thị trường có lịch nghỉ và giờ đóng cửa
riêng. Một mã có thể chưa có giao dịch hoặc nguồn giá cập nhật muộn.

Sau mỗi lượt cập nhật cuối ngày, Airflow kiểm tra lại 7 ngày gần nhất theo
ngày của từng thị trường. Khi cả thị trường thiếu một ngày trong tuần,
hệ thống thử tối đa hai mã để tìm bằng chứng có giao dịch. Nếu vẫn chưa
xác nhận được, ngày đó xuất hiện trong `unconfirmed_market_dates`. Có thể
xem danh sách mã và ngày còn thiếu trong `unresolved` và lỗi nguồn trong
`source_errors` ở kết quả tác vụ `eod`. Bước `global_forecast` cập nhật
lại bảng lọc sau khi qua kiểm tra chất lượng.

Để rà soát một khoảng cũ hơn, chạy PowerShell ở thư mục gốc khi MinIO của
dự án đang hoạt động và tác vụ `eod` đã kết thúc. Ví dụ cho một tuần đã qua

```powershell
Set-Location backend
$env:STOCK_LH_WSL_IP = ((wsl.exe -d Ubuntu-24.04 -- hostname -I).Trim() -split '\s+')[0]
$env:STORAGE_BACKEND = "minio"
.\.venv\Scripts\python.exe scripts/repair_sessions.py 2026-12-07 2026-12-13
```

Mặc định chỉ đọc và đối chiếu. Kiểm tra dòng `Storage: minio` và mục
`available` trước khi chạy lại lệnh với `--apply` để lưu các giá đã xác
nhận, tính lại Silver và Gold rồi tạo phiên bản mới của bảng lọc. Có thể
dùng riêng `--screens-only` để cập nhật bảng lọc từ Gold. Hai chế độ này
giữ nguyên dự báo đã công bố. Khi sửa một phiên cũ, nên chọn ngày kết thúc
bao gồm cả các phiên sau đó cần tính lại mức thay đổi giá.

## Khi nào dùng gì?

| Tình huống                          | Dùng     |
|-------------------------------------|----------|
| Sửa code Python/TS, test nhanh      | **Local** |
| Train model, backtest, demo API     | **Local** |
| Chạy 1-2 service riêng (vd: MinIO)  | **Local** |
| Demo cho GV, cần stack ổn định      | Docker   |
| CI/CD, môi trường production       | Docker   |
| Test failover / multi-instance      | Docker   |
