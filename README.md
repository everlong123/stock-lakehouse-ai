# Anchor

Nền tảng phân tích thị trường, dự báo chứng khoán và đánh giá chiến lược với
trợ lý AI.

## Về tên và logo

Tên sản phẩm là **Anchor** — điểm neo mà mọi tính toán bám vào: bar đóng cửa
gần nhất là mốc, và mọi cửa sổ dự báo, chỉ báo hay backtest đều đo lùi từ đó.
Logo là hình **vẽ riêng**: đường giá → chấm đóng cửa → chân ghim xuống đường
nền phiên. Không dùng icon neo hàng hải. Header và `frontend/public/favicon.svg`
cùng hình (`backend/scripts/check_brand_mark.py`). Mọi nơi tên hiện một mình
đều kèm mô tả ngành nghề.

Kiểm tra logo không bị lệch giữa favicon và header:
`.\backend\.venv\Scripts\python.exe backend\scripts\check_brand_mark.py`

Chi tiết đầy đủ về rủi ro nhãn hiệu: mục 10.17 của
`docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md`.

## Khởi động nhanh trên máy Windows này

Cần WSL2 `Ubuntu-24.04` có Docker Engine, Python virtualenv tại
`backend/.venv` và Node dependencies tại `frontend/node_modules`.
Từ thư mục gốc, chạy `start-all.bat` trong CMD hoặc `.\start-all.ps1` trong
PowerShell. Launcher khởi động MySQL, MinIO, Airflow và dịch vụ xuất trạng thái
trong WSL2 qua profile `orchestration`. FastAPI và Vite chạy trên Windows.
Trang chính ở http://127.0.0.1:5173, Airflow ở http://127.0.0.1:8088.
Launcher lấy IP của WSL, dùng cổng 3307 và 9000, tắt cron cũ và đặt
`ORCHESTRATOR=airflow` để API không tự chạy thêm lịch cập nhật.
Xem log tại `backend/logs/dev-backend.log` và `backend/logs/dev-frontend.log`.
Xem [kiến trúc triển khai](docs/architecture.md) và [giải trình kỹ thuật](docs/LY_DO_KIENTRUC.md).

Khi thay mã Python đóng gói trong image tác vụ, chạy `.\start-all.ps1 -RebuildBatch` để dựng lại image trước khi dùng lịch mới.

Airflow dùng `LocalExecutor` với một slot và schema MySQL `airflow`. Khi nâng cấp từ SQLite, đợi DAG kết thúc rồi chạy `.\start-all.ps1 -RebuildBatch`. Dịch vụ `airflow-init` tạo schema, nhập lịch sử khi bảng `dag_run` còn trống và giữ bản SQLite tại `/var/lib/docker-data/airflow/airflow.db`. Kiểm tra scheduler ở [Airflow Health](http://127.0.0.1:8088/health) và thời điểm `heartbeat` trong `backend/logs/monitor/airflow.json`.

Dừng bằng `stop-all.bat` hoặc `.\stop-all.ps1`: mặc định tắt backend, frontend,
workers, tác vụ cập nhật, containers và WSL để giải phóng RAM, giữ nguyên dữ liệu.
Không cần `-All`; dùng `-DevOnly` nếu muốn giữ Docker/WSL chạy.

Với launcher mặc định, chạy DAG `lakehouse_daily` và xem lô ở `/system`. [Sơ đồ, thực nghiệm và hướng dẫn khôi phục snapshot](docs/UPGRADE_PIPELINE_2026.md).
Trong môi trường riêng tắt catalog, có thể thử `POST /api/v1/pipeline/run` với `{"symbols":["AAPL"],"interval":"1d","lookback_days":120}`.

Trên `/screener`, chọn phiên Gold, lọc mã theo thị trường, ngành, biến động và khối lượng so với 20 phiên trước. Danh sách đánh dấu sao lưu trên trình duyệt. Mỗi phiên chỉ gồm các mã có quan sát trong phiên đó.

Trang `/forecast` hiển thị bản công bố T+1 và kết quả đối chiếu với giữ nguyên giá. Hồi cứu 5 phiên và Global LSTM là các mục nghiên cứu riêng. Sổ `/verification` thống kê Global LSTM theo kỳ hạn, số lượt đã chấm và số ngày đích khác nhau. MAE lợi suất tính bằng điểm phần trăm.

Để nghiên cứu, dùng `POST /api/v1/forecast/predict` với mô hình có sẵn. Huấn luyện qua `backend/scripts/train_models.py` hoặc quy trình định kỳ. Huấn luyện qua HTTP mặc định bị khóa (403). Khi cần, người vận hành cấu hình `FORECAST_TRAIN_TOKEN` ở backend và gửi giá trị trong header `X-Anchor-Train`. Giữ khóa ngoài mã frontend.

Trên trang Dự báo, mở **Xem kết quả theo mô hình và phiên**, rồi chọn mã dự báo
trong cột **Truy vết** để kiểm tra giờ công bố, ngưỡng chốt, nguồn và giờ nhận nến.
Tỷ lệ đúng hướng tính theo lượt mô hình–phiên có đủ bằng chứng về giá tham chiếu
và giá đóng cửa, loại các phiên đứng giá. [Kết quả đối chiếu từng mã và nhật ký Airflow](docs/audits/settlement_2026-12-16/README.md)

Trang `/system` cho biết cảnh báo chất lượng dữ liệu và nguồn cập nhật.

> **Máy này cần pagefile lớn hơn.** Pagefile gốc chỉ 2 GB và
> `AutomaticManagedPagefile = False`, nên khi chạy tác vụ nặng (backtest,
> rebuild Silver/Gold) Windows hết bộ nhớ ảo và **giết thẳng process**
> — app biến mất không dấu vết, không có traceback. Chạy `.\fix-pagefile.bat`
> một lần (cần Administrator, rồi khởi động lại máy) để đặt pagefile
> system-managed trên ổ `D:`. Chi tiết: [`LOCAL_DEV.md`](LOCAL_DEV.md) →
> mục "App tự tắt giữa chừng".

Nền tảng phân tích thị trường, dự báo chứng khoán và đánh giá chiến lược với trợ lý AI, được phát triển trong khuôn khổ khóa luận tốt nghiệp:

**Xây dựng nền tảng Data Lakehouse phân tích và dự báo chứng khoán thời gian thực ứng dụng học sâu và AI Agent.**

OHLCV được nạp từ các nhà cung cấp thị trường (Yahoo Finance, Finnhub, Alpha Vantage, SSI iBoard). Pipeline Bronze - Silver - Gold lưu Parquet trên MinIO (S3-compatible); metadata nghiệp vụ lưu trong MySQL. Iceberg đã được gỡ khỏi triển khai hiện tại. Backend FastAPI phục vụ dữ liệu, mô hình và backtest; frontend React/Vite hiển thị dashboard và AI Agent gọi công cụ backend.

> Prototype medallion hỗ trợ đọc lại từng phiên bản Gold theo mã. Giao dịch ACID toàn bảng nằm ngoài phạm vi triển khai. Khả năng cập nhật và dự báo phụ thuộc vào nguồn dữ liệu của từng mã. Xem [kiến trúc và hướng dẫn nâng cấp](docs/architecture.md) và [báo cáo kiểm tra tháng 11](docs/audits/KET_QUA_SUA_LOI_2026-11-19.md).

---

## Academic Disclaimer

Đây là prototype nghiên cứu học thuật.

- Không giao dịch chứng khoán thật.
- Không tự động đặt lệnh mua/bán.
- Không cam kết lợi nhuận.
- Không khẳng định LSTM là mô hình tốt nhất.
- Backtesting chỉ đánh giá hiệu suất lịch sử giả định, không phải dự đoán tương lai.

---

## Tech Stack (công nghệ nào có trong đồ án)

| Tầng | Công nghệ | Vai trò |
|------|-----------|---------|
| **Backend API** | Python 3.11, FastAPI, Pydantic v2 | REST API (`/api/v1/...`) |
| **ORM / Migration** | SQLAlchemy 2, Alembic | Metadata MySQL + schema version |
| **Metadata DB** | MySQL 8.4 (`stock_lakehouse`) | Lưu `users`, `pipeline_runs`, `model_runs`, `backtest_runs`, `agent_conversations` |
| **Object Storage** | MinIO (S3-compatible) | Bucket `stock-bronze`, `stock-silver`, `stock-gold`, `stock-models`, `stock-backtests` |
| **Định dạng lưu trữ** | Apache Parquet trên MinIO | Phân vùng theo `symbol/year/month`. Manifest Gold cho phép đọc lại từng mã theo `data_version`. |
| **Ingest** | Airflow DAG `lakehouse_daily` (Compose); `auto_refresh` chỉ khi `ORCHESTRATOR=inprocess` | Yahoo HTTP + SSI → Bronze |
| **ML / Forecasting** | scikit-learn, statsmodels (ARIMA), PyTorch (LSTM) | Train/predict LR, ARIMA, LSTM |
| **Backtest** | Engine tự viết (`app/backtesting/`) | MA Crossover, RSI Strategy, baseline mua & giữ, walk-forward |
| **AI Agent** | Gemini Free API (`gemini-2.0-flash-exp`) + tool router | Tool calling vào backend thật |
| **Data sources** | yfinance, Finnhub, Alpha Vantage, SSI iBoard | Multi-provider + failover |
| **Frontend** | React 18, Vite 5, TypeScript, TailwindCSS, TanStack Query, Recharts, Lucide | Dashboard, dữ liệu thị trường, kỹ thuật, dự báo, đánh giá chiến lược, agent (7 trang) |
| **Container** | Docker Compose | mysql, minio, backend, frontend, airflow; cron `scheduler` (profile `cron`) |

---

## Cấu trúc Project

```
stock-lakehouse-ai/
├── backend/
│   ├── app/                    # FastAPI app, lakehouse, forecasting, agent
│   ├── scripts/                # CLI scripts (ingest, bootstrap, train, backtest, agent)
│   ├── alembic/                # Database migrations
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── src/                    # React app
│   ├── .env                    # VITE_API_BASE_URL
│   └── package.json
├── docs/                       # Documentation (architecture, lakehouse, ai agent, ...)
│   └── BAN_DO_MA_NGUON.md      # Bản đồ: mỗi file/thư mục dùng để làm gì
├── scripts/                    # Công cụ bảo trì (docs/ = sửa tài liệu, system/ = máy)
├── docker-compose.yml          # mysql + minio + backend + frontend + airflow
├── orchestration/              # Airflow image + DAG lakehouse_daily
├── .env                        # Backend env (MySQL/MinIO/API keys)
└── README.md
```

> **Muốn biết mỗi file dùng để làm gì?** Đọc [`docs/BAN_DO_MA_NGUON.md`](docs/BAN_DO_MA_NGUON.md).
> Muốn biết script nào dùng khi nào? Đọc [`backend/scripts/README.md`](backend/scripts/README.md).

---

## Khởi động thủ công để phát triển với profile `infra`

### Bước 0 - Yêu cầu môi trường

| Phần mềm | Phiên bản | Ghi chú |
|----------|-----------|---------|
| Docker Engine và Compose | Compose v2 | Có thể dùng Docker Desktop hoặc Docker trong WSL2 |
| Python | 3.11 | Tạo venv trong `backend/.venv` |
| Node.js | 18 hoặc 20 LTS | Cho frontend Vite |
| Git | bất kỳ | Clone repo |

> Các bước dưới đây chỉ bật MySQL và MinIO trong Docker. FastAPI và Vite chạy trên máy chủ.
> Nếu chạy lịch trong API với `ORCHESTRATOR=inprocess`, hãy giữ Airflow và cron ở trạng thái tắt.
> Để chạy theo sơ đồ bảo vệ với Airflow, dùng launcher ở đầu tài liệu.

### Bước 1 - Khởi động Docker Infrastructure

```bash
# tại thư mục gốc stock-lakehouse-ai/
docker compose --profile infra up -d
docker compose --profile infra ps
```

Sau ~20-30 giây, 2 container hạ tầng sau phải ở trạng thái `running`/`healthy`:

| Service | Container | Port (host) | URL quản lý |
|---------|-----------|-------------|-------------|
| MySQL 8 | stock-lakehouse-mysql | 3307 | (không có UI; dùng CLI hoặc MySQL client) |
| MinIO | stock-lakehouse-minio | 9000 (API), 9001 (Console) | http://localhost:9001 (minioadmin / minioadmin) |

Nếu container nào báo `unhealthy`, đợi thêm 15-30s rồi `docker compose ps` lại. Nếu MySQL lâu healthy, kiểm tra log: `docker compose logs -f mysql`.

> **Máy Windows + Docker trong WSL2:** MinIO dùng `network_mode: host` nên Windows
> vào được ổn định qua relay của dự án. Xem [`LOCAL_DEV.md`](LOCAL_DEV.md) để biết
> chạy relay cổng `13307:3307 19000:9000` và trỏ `backend/.env.local` vào đúng cổng.

### Bước 2 - Cấu hình `.env`

File `.env` ở thư mục gốc và `backend/.env` đã có sẵn các giá trị mặc định để chạy local. Các biến quan trọng cần kiểm tra:

```bash
# .env (root) hoặc backend/.env
MYSQL_HOST=localhost
MYSQL_PORT=3307
MYSQL_PASSWORD=123456
DATABASE_URL=mysql+pymysql://root:123456@localhost:3307/stock_lakehouse

STORAGE_BACKEND=minio
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin

# Data source
DATA_SOURCE=multi_source    # yfinance -> finnhub -> alpha_vantage -> web_scraper
FINNHUB_API_KEY=<optional>  # free tại https://finnhub.io/
ALPHA_VANTAGE_API_KEY=<optional>  # free tại https://www.alphavantage.co/support/#api-key

# AI Agent
LLM_PROVIDER=gemini
GEMINI_API_KEY=<free-key-from-aistudio.google.com>
GEMINI_MODEL=gemini-2.0-flash-exp
```

> Cả `.env` ở root và `backend/.env` đều được đọc. `backend/.env` sẽ override các biến tương ứng.

### Bước 3 - Backend (FastAPI)

```powershell
cd backend

# tạo venv lần đầu
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# cài dependencies
pip install -r requirements.txt

# tạo database + chạy Alembic migrations (idempotent)
python scripts\init_database.py

# (tùy chọn) tạo các bucket MinIO
python scripts\bootstrap_infrastructure.py

# (optional) ingest dữ liệu lịch sử thật (5-10 năm)
python scripts\ingest_historical.py --source multi_source --years 10
python scripts\ingest_vn.py --years 10        # cổ phiếu VN qua SSI

# chạy API server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Sau khi server lên, kiểm tra:

- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/v1/health
- OpenAPI schema: http://127.0.0.1:8000/openapi.json

### Bước 4 - Frontend (React + Vite)

```powershell
cd frontend
npm install
# .env đã có sẵn VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
npm run dev
```

Frontend chạy tại: **http://127.0.0.1:5173**.

Vite đã được cấu hình proxy `/api/v1` -> `http://127.0.0.1:8000`, nên có thể gọi API trực tiếp từ browser qua `/api/v1/...` mà không cần CORS.

### Bước 5 - Truy cập nhanh

| Service | URL | Credentials |
|---------|-----|-------------|
| Frontend (web app) | http://127.0.0.1:5173 | - |
| Backend Swagger | http://127.0.0.1:8000/docs | - |
| Backend Health | http://127.0.0.1:8000/api/v1/health | - |
| MinIO Console | http://127.0.0.1:9001 | minioadmin / minioadmin |

---

## Data Lake Architecture (Medallion)

```
Real sources (yfinance / Finnhub / Alpha Vantage / SSI iBoard)
        |
        v
   Bronze (raw OHLCV, append-only, partitioned symbol/year/month)
        |
        v
   Silver (cleaned UTC, OHLC validated, dedupe, _errors/)
        |
        v
   Gold (94 features: technical + advanced + macro + composite + target)
        |
        +--> Technical Analysis (SMA/EMA/RSI/MACD/Bollinger/ATR/ADX/Ichimoku)
        +--> Forecasting (Linear Regression / ARIMA / LSTM)
        +--> Backtesting (MA Crossover, RSI Strategy)
        +--> AI Agent (tool calling) --> Frontend
```

Mỗi layer được giải thích chi tiết trong [`docs/lakehouse.md`](docs/lakehouse.md). Nếu bạn mới đọc dự án, hãy bắt đầu từ [`docs/HUONG_DAN_NGUOI_MOI.md`](docs/HUONG_DAN_NGUOI_MOI.md).

---

## Các lệnh thường dùng

### Docker

```bash
docker compose ps                    # trạng thái container
docker compose logs -f backend       # theo dõi log của backend
docker compose restart minio         # restart 1 service
docker compose down                  # dừng tất cả (giữ volume)
docker compose down -v               # dừng + XÓA data (cẩn thận)
```

### Backend (Python)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1

# Migration MySQL
python scripts\init_database.py

# Tạo các bucket MinIO
python scripts\bootstrap_infrastructure.py

# Ingest dữ liệu thật
python scripts\ingest_historical.py --source yfinance --symbols AAPL,MSFT,GOOGL,NVDA --years 10
python scripts\ingest_vn.py --years 10

# Chạy pipeline Bronze -> Silver -> Gold cho 1 symbol
python scripts\run_pipeline.py --symbol AAPL

# Huấn luyện mô hình dự báo cho AAPL
python scripts\train_models.py --symbol AAPL --models linear_regression,arima,lstm

# Test AI Agent headless
python scripts\run_agent.py --symbol AAPL --question "RSI hiện tại bao nhiêu?"

# API server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Mở trang **Backtest** (`/backtesting`) trên giao diện để chạy mô phỏng MA Crossover hoặc RSI. Trang này cũng hiển thị báo cáo Walk-forward đa mã khi dữ liệu báo cáo đã được tạo.

### Frontend

```powershell
cd frontend
npm install         # lần đầu
npm run dev         # dev server (http://127.0.0.1:5173)
npm run build       # build production (tsc + vite build)
npm run preview     # preview production build
```

---

## API Endpoints chính

| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/api/v1/health` | Health check tổng |
| GET | `/api/v1/system/status` | Trạng thái bronze/silver/gold + providers |
| GET | `/api/v1/stocks/symbols` | Danh sách symbol đã ingest |
| GET | `/api/v1/stocks/{symbol}?interval=1d&limit=500` | Lịch sử OHLCV |
| GET | `/api/v1/stocks/{symbol}/latest` | Bar mới nhất |
| GET | `/api/v1/stocks/{symbol}/indicators` | SMA/EMA/RSI/MACD/Bollinger |
| GET | `/api/v1/dashboard/{symbol}` | Bundle data cho dashboard |
| POST | `/api/v1/forecast/train` | Huấn luyện LR/ARIMA/LSTM, cần quyền vận hành |
| POST | `/api/v1/forecast/predict` | Predict N-day |
| GET | `/api/v1/forecast/compare/{symbol}` | So sánh 3 model |
| GET | `/api/v1/forecast/published/{symbol}` | Dự báo đã công bố cho phiên mục tiêu mới nhất |
| GET | `/api/v1/forecast/verified/{symbol}` | Số lượt đúng hướng, mẫu số, lý do loại và nến Gold dùng để đối chiếu |
| POST | `/api/v1/backtests/run` | Chạy 1 backtest |
| GET | `/api/v1/backtests/history` | Lịch sử backtest |
| POST | `/api/v1/agent/chat` | Chat với AI Agent |
| POST | `/api/v1/pipeline/run` | Chạy riêng khi tắt catalog. Chế độ quản lý trả 409 |

Đầy đủ ở Swagger: <http://127.0.0.1:8000/docs>.

---

## Cấu hình chi tiết

### AI Agent (Gemini Free)

1. Lấy API key miễn phí tại <https://aistudio.google.com/apikey> (60 req/min, không cần thẻ).
2. Đặt vào `.env`:
   ```
   LLM_PROVIDER=gemini
   GEMINI_API_KEY=<key-của-bạn>
   GEMINI_MODEL=gemini-2.0-flash-exp
   ```
3. Không có key, Agent vẫn chạy được bằng local tool router (vẫn gọi đúng backend tools, không bịa số).

### Data Sources (free)

| Source | Key? | Dùng cho | Cách lấy |
|--------|------|----------|----------|
| Yahoo Finance (HTTP v8) | Không | **Universe 966 mã duy nhất** (Yahoo global + VN SSI + crypto + 3 chỉ số), nến daily | Đã có sẵn (yfinance cũng dùng được) |
| yfinance (Python) | Không | US stocks + crypto + indexes | `pip install yfinance` (đã có sẵn) |
| Finnhub | Có (free) | US stocks, bar ngày | <https://finnhub.io/> |
| Alpha Vantage | Có (free) | Fallback daily OHLCV | <https://www.alphavantage.co/support/#api-key> |
| SSI iBoard | Không | Cổ phiếu VN (HOSE/HNX/UPCOM) | Public API của SSI |
| Multi-source | Auto | Failover chain | Set `DATA_SOURCE=multi_source` |

Tập cấu hình ngày 12/12/2026 có **966 mã**. Số mã đủ dữ liệu, có mô hình và có dự báo cho một phiên phải đo riêng. Xem [tài liệu dữ liệu](docs/lakehouse.md).

### Storage

- `STORAGE_BACKEND=minio` (mặc định): dùng MinIO container đang chạy ở `localhost:9000`.
- `STORAGE_BACKEND=local` dùng tệp để phát triển. Tác vụ theo lịch yêu cầu MinIO sẽ báo lỗi nếu tiến trình thực tế chuyển sang kho cục bộ.

### Lịch cập nhật và kiểm tra dữ liệu

- DAG `lakehouse_daily` chạy 08:30 và 21:30 UTC hằng ngày. Khi có snapshot trước, cuối tuần chỉ nạp mới crypto.
- Bốn nhóm ingest đi qua Silver, đối soát phiên, cố định benchmark, dựng Gold và kiểm tra chất lượng. `commit_snapshot` công bố các mã được duyệt trong một giao dịch SQL.
- Năm nhánh dự báo từng mã, dự báo toàn thị trường, chấm điểm, phục vụ và walk-forward đọc cùng snapshot. Cấu hình demo dùng một slot. Xem [quy tắc công bố và xử lý sự cố](docs/UPGRADE_PIPELINE_2026.md).
- Kiểm tra thời điểm của từng kết quả trên `/system`. Lịch hoạt động bình thường vẫn có thể đi kèm dữ liệu trễ hoặc mã chưa đối chiếu được.
- Dữ liệu lịch sử phụ thuộc thời điểm niêm yết và độ phủ nguồn. Đánh giá mô hình cần tách thời gian huấn luyện, thời điểm có nhãn và cửa sổ kiểm thử.

Verified datasets (snapshot 2026-09-30):
- US stocks (AAPL, MSFT, GOOGL, NVDA, ...): ~2500 rows × ~10 năm mỗi mã.
- Crypto (BTC-USD, ETH-USD): 3000-3650 rows × 8-10 năm.
- VN stocks (VCB, FPT, HPG, MWG, ...): 50/53 symbols × 5-10 năm (báo cáo chi tiết trong `backend/docs/vn_quality_reports/`).

---

## Documentation

| File | Mô tả |
|------|-------|
| [docs/HUONG_DAN_NGUOI_MOI.md](docs/HUONG_DAN_NGUOI_MOI.md) | **Bắt đầu từ đây nếu bạn chưa biết chứng khoán lẫn công nghệ** — giải thích nghiệp vụ, luồng dữ liệu, quan hệ giữa các thành phần, ví dụ và use case |
| [docs/BAN_DO_MA_NGUON.md](docs/BAN_DO_MA_NGUON.md) | **Bản đồ mã nguồn — mỗi file/thư mục dùng để làm gì** (đọc để không phải mò) |
| [docs/architecture.md](docs/architecture.md) | Kiến trúc tổng thể |
| [docs/lakehouse.md](docs/lakehouse.md) | Chi tiết Bronze/Silver/Gold + MinIO |
| [docs/data_verification.md](docs/data_verification.md) | **Bằng chứng dữ liệu thật**: đối chiếu từng tầng, số đo, ảnh chụp màn hình |
| [docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md](docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md) | **Tài liệu luận văn chính** — toàn bộ kiến trúc + số đo, sẵn sàng bảo vệ |
| [docs/SO_DO_MINH_HOA.md](docs/SO_DO_MINH_HOA.md) | Sơ đồ minh hoạ ASCII từng phần hệ thống |
| [docs/CODE_EXPLAINED_FOR_BEGINNER.md](docs/CODE_EXPLAINED_FOR_BEGINNER.md) | Giải thích code từng dòng (dành cho người đã biết Python) |
| [docs/database.md](docs/database.md) | MySQL schema (metadata) |
| [docs/ai_agent.md](docs/ai_agent.md) | AI Agent tools + Gemini config |
| [docs/data_sources.md](docs/data_sources.md) | Catalog data sources free |
| [docs/tech_stack_matrix.md](docs/tech_stack_matrix.md) | Map công nghệ -> file implementation |
| [docs/NGHIEN_CUU_DA_MA_WALK_FORWARD.md](docs/NGHIEN_CUU_DA_MA_WALK_FORWARD.md) | Nghiên cứu walk-forward đa mã chi tiết |
| [docs/QA_KIEM_THU_CHUYEN_SAU.md](docs/QA_KIEM_THU_CHUYEN_SAU.md) | Nhật ký QA: triệu chứng -> nguyên nhân -> fix -> bằng chứng |
| [docs/ANKI_FLASHCARDS.md](docs/ANKI_FLASHCARDS.md) | **Bộ thẻ ôn tập Anki** — 12 bộ, 285 thẻ, mỗi thẻ trỏ tới file thật trong dự án |
| [docs/OPERATIONS_RAM.md](docs/OPERATIONS_RAM.md) | Ghi chú vận hành: giải phóng RAM sau khi dừng WSL/Docker |
| [backend/scripts/README.md](backend/scripts/README.md) | **86 script vận hành**: dùng script nào khi nào |

---

## License

Academic Research Project - Không sử dụng cho mục đích thương mại.
