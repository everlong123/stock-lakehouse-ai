# Bản đồ mã nguồn Anchor

> Đây là tài liệu khởi đầu cho curriculum học hệ thống Anchor. Nội dung được lập từ mã nguồn và cấu hình hiện có trong workspace. Tài liệu này chưa phải textbook đầy đủ. Mục tiêu của nó là giúp người học biết phải mở file nào, luồng chạy đi qua đâu và phần nào đã được xác minh.

## 1. Phạm vi và quy ước bằng chứng

Bản đồ ưu tiên các file tham gia vào đường chạy chính của ứng dụng. Những file tiện ích, test và module chuyên biệt sẽ được đưa vào các chương sau khi cần.

Ba nhãn sau được dùng thống nhất trong curriculum.

| Nhãn | Ý nghĩa |
|---|---|
| **Đã xác minh** | Có route, import, lời gọi hàm, cấu hình hoặc test cho thấy thành phần đang được mã nguồn sử dụng. |
| **Dùng một phần** | Có mã nguồn và có đường gọi, nhưng chỉ hoạt động khi một điều kiện cấu hình hoặc dữ liệu được đáp ứng. |
| **Chỉ cấu hình hoặc dự phòng** | Có trong settings, Docker Compose hoặc nhánh fallback nhưng không phải đường chạy mặc định đã được xác minh. |
| **Lịch sử hoặc đã gỡ** | Tài liệu repository ghi rõ thành phần đã bị xóa khỏi triển khai hiện tại. |
| **Chưa kết luận** | Chưa đủ bằng chứng trong lần kiểm tra này. Sẽ được kiểm tra sâu ở chương sau. |

Khi curriculum trích dẫn mã nguồn, đường dẫn luôn tính từ thư mục gốc repository. Các ví dụ minh họa trong chương học sẽ được đánh dấu riêng, không được hiểu là mã đang chạy.

## 2. Cấu trúc repository ở mức cao

| Khu vực | Ngôn ngữ chính | Vai trò đã xác minh |
|---|---|---|
| `backend/app/` | Python | Ứng dụng FastAPI, dịch vụ nghiệp vụ, lakehouse, ML, agent và truy cập MySQL. |
| `backend/alembic/` | Python | Migration cho schema MySQL từ `0001_initial.py` đến `0013_lineage_indexes.py`. |
| `backend/scripts/` | Python | Lệnh vận hành và batch được Airflow hoặc người dùng gọi. |
| `backend/tests/` | Python | Kiểm thử pipeline, DAG, publication, session repair và các quy tắc dữ liệu. |
| `frontend/src/` | TypeScript, TSX | Ứng dụng React, route, page, hook, API wrapper và component giao diện. |
| `orchestration/dags/` | Python | DAG Airflow cho lịch hằng ngày, replay và đánh giá chất lượng agent. |
| `docs/` | Markdown | Tài liệu kiến trúc, lakehouse, agent và bản đồ mã nguồn hiện có. |
| `docker-compose.yml` | YAML | Các profile chạy MySQL, MinIO, Redis, backend, frontend và Airflow. |

### 2.1 Service Docker và cổng đã thấy trong Compose

| Service | Profile chính | Cổng hoặc kết nối | Vai trò |
|---|---|---|---|
| `mysql` | `minimal`, `infra`, `app`, `all`, `orchestration` | host `3307` → container `3306` | MySQL cho metadata và trạng thái nghiệp vụ. |
| `minio` | `minimal`, `infra`, `app`, `all`, `orchestration` | host network, API MinIO ở `9000` | Object storage cho các layer Parquet và artifact theo bucket. |
| `agent-memory` | `minimal`, `app`, `all` | Redis nội bộ `6379` | Cache context agent khi URL Redis được cấu hình. |
| `backend` | `minimal`, `app`, `all` | `8000` | FastAPI API và các service Python. |
| `frontend` | `minimal`, `app`, `all` | host `8081` → container `80` | Web React được phục vụ qua web server trong container. |
| `airflow` | `app`, `all`, `orchestration` | `8088` | Scheduler và webserver Airflow. |
| `scheduler` | `cron` | phụ thuộc cấu hình Compose | Scheduler legacy, không nên chạy đồng thời với Airflow theo comment trong Compose. |

Profile quyết định service nào được khởi động. Vì vậy việc một service xuất hiện trong Compose chưa đủ để kết luận nó đang chạy trong phiên hiện tại.

## 3. Entry point của hệ thống

### 3.1 Backend và HTTP

| File | Thành phần chính | Input | Output hoặc tác dụng | Quan hệ gọi quan trọng |
|---|---|---|---|---|
| `backend/app/main.py` | `app`, `lifespan`, `track_inflight_requests`, các exception handler | HTTP request và biến môi trường | Ứng dụng FastAPI, JSON response, startup và shutdown | Import `api_router`, `settings`, `start_crawler`, `start_auto_refresh`, health warmup và database init. |
| `backend/app/api/v1/router.py` | `api_router` | Các router endpoint | Gom router dưới prefix `settings.api_prefix`, mặc định `/api/v1` | Include `health`, `dashboard`, `stocks`, `indicators`, `pipeline`, `forecasting`, `backtesting`, `agent`, `data`, `market`, `quality`, `admin`, `global_forecasts`. |
| `backend/app/core/config.py` | `Settings`, singleton `settings` | Environment và `.env` | Cấu hình runtime cho API, MySQL, storage, model, agent và orchestrator | Được import bởi gần như mọi lớp hạ tầng. |
| `backend/scripts/init_database.py` | `create_database_if_needed`, `run_migrations` | Cấu hình database | Tạo database hoặc chạy Alembic khi startup | Được gọi trong `lifespan` của `main.py`. |

`main.py` còn có các hành vi đã xác minh sau.

- Bọc CORS bằng `CORSMiddleware`.
- Nén response từ 1 KiB bằng `GZipMiddleware`.
- Gắn `X-Request-ID` và `Server-Timing` qua middleware.
- Chuyển `pandas`, `numpy` và timestamp sang dạng JSON bằng `_np_safe_encode`.
- Đăng ký handler cho HTTP error, lỗi validation, `StockLakehouseError` và lỗi không xử lý.
- Startup có thể chạy migration, khởi động crawler, khởi động auto-refresh, warm layer counts và restore counts.
- Shutdown dừng auto-refresh, crawler và worker pool.

### 3.2 Frontend

| File | Thành phần chính | Input | Output hoặc tác dụng | Quan hệ gọi quan trọng |
|---|---|---|---|---|
| `frontend/src/main.tsx` | React root, `QueryClient`, các Provider | DOM root | Mount ứng dụng React | Bọc `ErrorBoundary`, `QueryClientProvider`, `BrowserRouter`, `I18nProvider`, `ThemeProvider`, `MarketProvider`, rồi render `App`. |
| `frontend/src/App.tsx` | Route configuration | URL trình duyệt | Chọn page cho từng route | Dùng `React.lazy` cho các page ngoài Dashboard. |
| `frontend/src/api/client.ts` | Axios `api` | `VITE_API_BASE_URL` hoặc `/api/v1` | Client HTTP dùng chung | Được các file `frontend/src/api/*.ts` gọi. |

Các route React đã có trong `App.tsx`.

| Route | Page |
|---|---|
| `/` | `Dashboard.tsx` |
| `/market` | `MarketData.tsx` |
| `/analysis` | `TechnicalAnalysis.tsx` |
| `/forecast` | `Forecasting.tsx` |
| `/screener` | `StockScreener.tsx` |
| `/verification` | `GlobalForecasts.tsx` |
| `/backtesting` | `Backtesting.tsx` |
| `/agent` | `AIAgent.tsx` |
| `/system` | `SystemStatus.tsx` |

### 3.3 Batch và orchestration

| File | Thành phần | Vai trò đã xác minh |
|---|---|---|
| `orchestration/dags/lakehouse_daily.py` | `lakehouse_daily`, `lakehouse_global_retrain`, `anchor_agent_quality` | Khai báo lịch Airflow cho EOD pipeline, retrain global model và đánh giá agent. |
| `orchestration/dags/lakehouse_replay.py` | DAG replay acceptance | Chạy lại pipeline theo yêu cầu để kiểm tra hoặc tái hiện. |
| `backend/scripts/run_scheduled_job.py` | CLI job entrypoint | Airflow dùng file này để gọi batch như ingest, forecast, scoring, serving hoặc walk-forward. |
| `backend/app/services/auto_refresh.py` | background refresh service | Luồng refresh trong tiến trình FastAPI. Tự tắt khi `ORCHESTRATOR=airflow` hoặc `ORCHESTRATOR=cron`. |

## 4. Sơ đồ runtime đã xác minh

```mermaid
flowchart LR
    Browser[Trình duyệt] --> React[React + TypeScript]
    React -->|HTTP JSON hoặc NDJSON| API[FastAPI /api/v1]
    API --> Service[Service layer]
    Service --> Lake[Parquet lakehouse]
    Service --> DB[(MySQL)]
    Service --> Agent[AI Agent tools]
    Lake --> Store[MinIO hoặc LocalStorage]
    Airflow[Airflow DAG] --> Job[run_scheduled_job.py]
    Job --> Pipeline[Bronze - Silver - Gold]
    Pipeline --> Store
    Pipeline --> DB
    Agent --> Store
    Agent --> DB
    Agent --> Gemini[Gemini khi có API key]
    Agent --> Redis[Redis tùy cấu hình]
```

Sơ đồ trên không có nghĩa mọi request đều đi qua mọi khối. Ví dụ `GET /stocks/{symbol}` chủ yếu đọc lakehouse, còn `POST /agent/chat` có thể đọc MySQL, gọi tool và tùy cấu hình gọi Gemini.

## 5. Bản đồ API backend

Prefix chung là `/api/v1`. Các route dưới đây được đọc trực tiếp từ decorator trong `backend/app/api/v1/endpoints/`.

| Module | Prefix | Endpoint đã xác minh | Service hoặc lớp tiếp theo |
|---|---|---|---|
| `health.py` | không có prefix riêng | `GET /health`, `GET /system/status` | storage factory, MySQL session, layer classes, quality summary |
| `stocks.py` | `/stocks` | `GET /symbols`, `/tape`, `/compare`, `/stats/{symbol}`, `/{symbol}`, `/{symbol}/latest`, `/{symbol}/csv` | `MarketService`, storage backend, quality gate helpers |
| `indicators.py` | `/stocks` | `GET /stocks/{symbol}/indicators` | `IndicatorService` |
| `dashboard.py` | `/dashboard` | `GET /dashboard/{symbol}` | `DashboardService`, DB dependency và market data |
| `pipeline.py` | `/pipeline` | `POST /run`, `GET /run/{run_id}`, `/layers/{symbol}`, `/data/{symbol}`, `/storage/status`, `/symbols/supported`, `POST /storage/initialize` | `PipelineService`, `run_symbol_pipeline`, storage factory |
| `forecasting.py` | `/forecast` | `POST /train`, `POST /predict`, các route `path-replay`, `compare`, `next-session`, `published`, `verified`, `accuracy`, `score` | `ForecastingService`, model registry, publication và scoring services |
| `backtesting.py` | `/backtests` | `GET /multi-symbol-report`, `/limits`, `POST /run`, `POST /walk-forward`, `GET /history` | `BacktestService`, `WalkForwardService`, backtesting engine |
| `agent.py` | `/agent` | `POST /chat`, `POST /chat/stream`, history, sessions, feedback và delete message | `AgentService`, `StockAnalysisAgent`, conversation repository |
| `data.py` | `/data` | stock ingest, fundamental, macro và latest data | `DataIngestionService`, provider, Bronze hoặc Fundamentals Silver |
| `market.py` | `/market` | index, sector, orderbook, trades, fundamental | market và fundamental providers hoặc service tương ứng |
| `quality.py` | `/quality` | gate, history, batches, lineage, session | quality gate, snapshot và lineage services |
| `admin.py` | `/admin/auto-refresh` | status, run, cache invalidate, storage reconnect | auto-refresh và storage cache |
| `global_forecasts.py` | `/global-forecasts` | global forecast rows, context và status | `global_screen`, publication data, Gold inputs |

### 5.1 Luồng request điển hình từ giao diện đến backend

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as React page
    participant H as Hook hoặc API wrapper
    participant F as FastAPI endpoint
    participant S as Service
    participant D as Lakehouse hoặc MySQL

    U->>P: Chọn mã hoặc bấm nút
    P->>H: Gọi hàm fetch hoặc mutation
    H->>F: HTTP request dưới /api/v1
    F->>S: Dependency injection và gọi service
    S->>D: Đọc Parquet, ghi Parquet hoặc truy vấn MySQL
    D-->>S: DataFrame hoặc bản ghi
    S-->>F: dict hoặc list
    F-->>H: JSON envelope
    H-->>P: Cập nhật state và render
```

## 6. Bản đồ service backend

| File | Lớp hoặc hàm quan trọng | Input và output | Caller chính | Callee chính |
|---|---|---|---|---|
| `backend/app/services/market_service.py` | `MarketService.get_history`, `get_latest`, `latest_from_frame`, `to_records` | symbol, interval, cửa sổ thời gian → dict hoặc list record | `stocks.py`, `dashboard_service.py`, agent stock tools | `BronzeLayer`, `SilverLayer`, `GoldLayer`, storage factory |
| `backend/app/services/dashboard_service.py` | `DashboardService` | symbol và ngày → payload dashboard | `dashboard.py` | market service, indicator service, forecast availability và repositories |
| `backend/app/services/data_ingestion_service.py` | `DataIngestionService.ingest_us_stocks`, `ingest_fundamental`, `ingest_exchange_rates`, `ingest_gold_prices`, `ingest_oil_prices`, `ingest_interest_rates`, `ingest_cpi` | danh sách symbol hoặc không tham số → thống kê ghi và DataFrame | `data.py`, scheduled jobs | data providers, `BronzeLayer`, `FundamentalsSilverLayer` |
| `backend/app/services/pipeline_service.py` | `PipelineService.run` | symbol, interval, source → kết quả pipeline | `pipeline.py` | `run_symbol_pipeline`, `PipelineRepository` |
| `backend/app/services/forecasting_service.py` | `train`, `predict`, `compare` | payload train hoặc symbol/model/horizon → metrics, forecast hoặc comparison | `forecasting.py` | trainer, predictor, model registry, `ModelRunRepository`, `PredictionRepository` |
| `backend/app/services/backtest_service.py` | `run`, `history` | payload strategy → result và lịch sử | `backtesting.py` | engine, simulator, metrics, `BacktestRunRepository` |
| `backend/app/services/agent_service.py` | `chat`, `_reply_with_deadline`, `history`, `sessions` | session, message, owner, symbol → assistant response và tool traces | `agent.py` | `StockAnalysisAgent`, memory, conversation repository |
| `backend/app/services/auto_refresh.py` | start, stop và refresh functions | settings và lịch nội bộ → cập nhật Bronze/Silver/Gold | `main.py`, admin endpoint | data providers, pipeline, forecast services |
| `backend/app/services/global_publication.py` | publication và scoring functions | model outputs và snapshot → rows publication hoặc score | Airflow jobs, forecast endpoints | MySQL repositories, Gold data |
| `backend/app/services/universe_forecast.py` | universe forecast workflow | tập symbol và model → forecast batch | scheduled job | model registry, predictor, publication |
| `backend/app/services/quality_gate_service.py` | gate summary và run | symbols hoặc snapshot → verdict | health, quality endpoint, Airflow | validation, snapshot and storage services |

### 6.1 Hai lớp pipeline cần học riêng

Repository có hai lớp điều phối có tên gần nhau nhưng vai trò khác nhau.

1. `backend/app/lakehouse/pipeline.py` chứa `LakehousePipeline` và `run_pipeline`. Đây là lớp orchestration đơn giản theo danh sách symbol.
2. `backend/app/pipelines/orchestrator.py` là entry point hiện đại cho một symbol. Các bước chính là `ingest_symbol`, `validate_ohlc_frame`, `transform_to_silver`, `build_quality_report`, `assert_quality_passed`, `build_gold_layer` và `run_symbol_pipeline`.

Không được gộp hai lớp này thành một file duy nhất khi giải thích code.

## 7. Bản đồ lakehouse, Parquet và storage

### 7.1 Storage abstraction

| File | Vai trò | Hành vi đã xác minh |
|---|---|---|
| `backend/app/lakehouse/storage_base.py` | Interface `StorageBackend` | Chuẩn hóa `write_parquet`, `read_parquet`, `read_prefix`, JSON và object operations. |
| `backend/app/lakehouse/local_storage.py` | `LocalStorageBackend` | Ghi Parquet dưới `settings.data_root_path`, có atomic destination và folder cho bronze, silver, gold, models, backtests, quality, silver_fundamentals. |
| `backend/app/lakehouse/minio_storage.py` | `MinioStorageBackend` | Dùng S3-compatible API, tạo hoặc kiểm tra bucket, đọc ghi Parquet và JSON. |
| `backend/app/lakehouse/storage_factory.py` | `get_storage_backend`, `reset_storage_backend_cache` | Nếu cấu hình `minio` thì thử MinIO. Khi không khả dụng có thể fallback local, ngoại trừ managed snapshot yêu cầu MinIO. Kết quả được cache theo process. |
| `backend/app/lakehouse/parquet_manager.py` | chuyển DataFrame và lọc partition | Hỗ trợ serialize Parquet bytes và chọn partition theo cửa sổ ngày. |

Các bucket cấu hình trong `Settings`.

| Layer | Bucket mặc định |
|---|---|
| Bronze | `stock-bronze` |
| Silver | `stock-silver` |
| Gold | `stock-gold` |
| Models | `stock-models` |
| Backtests | `stock-backtests` |
| Fundamentals Silver | `stock-silver-fundamentals` |

Quy ước partition đã thấy trong tài liệu và code là `symbol=X/year=YYYY/month=MM/part-*.parquet`. Gold còn có manifest, catalog và approved snapshot. Những metadata này hỗ trợ truy xuất và kiểm soát publication, nhưng chưa tạo ra giao dịch ACID cấp bảng như một table format đầy đủ.

### 7.2 Medallion flow

```mermaid
flowchart LR
    Provider[Provider giá] --> Bronze[BronzeLayer]
    Bronze --> Validate[validate_ohlc_frame]
    Validate --> Silver[SilverLayer.transform]
    Silver --> Quality[build_quality_report]
    Quality --> Gate{assert_quality_passed}
    Gate -->|pass| Gold[GoldLayer + build_gold_features]
    Gate -->|fail| Quarantine[Quarantine hoặc dừng Gold]
    Gold --> Dashboard[Market và Dashboard]
    Gold --> Forecast[Trainer và Predictor]
    Gold --> Backtest[Backtest engine]
    Gold --> Agent[Agent tools]
```

### 7.3 Feature engineering

| File | Thành phần | Vai trò |
|---|---|---|
| `backend/app/features/feature_engineering.py` | `build_gold_features` | Tách từng symbol, sắp theo timestamp và kết hợp technical, price, macro, target, advanced, candlestick, volume profile, composite signal và market regime features. |
| `backend/app/features/target_features.py` | `add_target_features` | Tạo `target_close_next`, `target_return_next`, `target_direction_next` bằng `shift(-1)`. Dòng cuối có nhãn thiếu theo thiết kế. |
| `backend/app/features/technical_features.py` | technical indicators | Tính chỉ báo kỹ thuật cơ bản. |
| `backend/app/features/price_features.py` | price features | Tạo biến dẫn xuất từ giá. |
| `backend/app/features/advanced_features.py` | indicators, candlestick, volume profile, composite signals | Tạo nhóm đặc trưng mở rộng. |
| `backend/app/features/macro_features.py` | macro builder và market regime | Bổ sung ngữ cảnh vĩ mô khi được bật và có đủ dữ liệu. |

## 8. Bản đồ MySQL và ORM

### 8.1 Kết nối và migration

| File | Vai trò |
|---|---|
| `backend/app/database/base.py` | `Base` cho SQLAlchemy declarative models. |
| `backend/app/database/session.py` | Tạo engine MySQL, session factory, dependency `get_db`, kiểm tra kết nối và rollback. |
| `backend/alembic/versions/0001_initial.py` đến `0013_lineage_indexes.py` | Lịch sử thay đổi schema. |
| `backend/app/database/repositories/` | Các lớp truy vấn và ghi model, pipeline, prediction, conversation, catalog và backtest. |

### 8.2 Bảng đã xác minh qua model

| Bảng | Model | Dữ liệu chính |
|---|---|---|
| `users` | `user.py` | Người dùng hoặc định danh nghiệp vụ theo model hiện có. |
| `pipeline_runs` | `pipeline_run.py` | pipeline name, symbol, status, thời gian, số record và lỗi. |
| `model_runs` | `model_run.py` | symbol, model name, các khoảng train/validation/test, feature, parameter, metrics và model path. |
| `backtest_runs` | `backtest_run.py` | strategy, vốn đầu, vốn cuối, return, win rate, Sharpe, drawdown và số giao dịch. |
| `predictions` | `prediction.py` | forecast theo symbol, model, target session, input version, predicted close và outcome sau scoring. |
| `prediction_revisions` | `prediction_revision.py` | bản lưu append-only của dự báo trước khi revision thay thế view hiện hành. |
| `agent_conversations` | `agent_conversation.py` | user message, assistant message, tool name, arguments, result, owner hash và feedback. |
| `agent_quality_daily` | `AgentQualityDaily` trong `agent_conversation.py` | báo cáo chất lượng agent theo ngày. |

Nguyên tắc đã xác minh là MySQL lưu metadata nghiệp vụ, trạng thái, forecast, backtest và hội thoại. Chuỗi OHLCV lớn được đọc từ lakehouse Parquet, không được coi là dữ liệu chính của MySQL.

## 9. Bản đồ forecasting và backtesting

### 9.1 Forecasting

| File | Vai trò |
|---|---|
| `backend/app/forecasting/trainer.py` | Chuẩn bị dataset, chronological split, leakage checks, train và lưu model metadata. |
| `backend/app/forecasting/predictor.py` | Nạp model đã lưu và tạo dự báo. |
| `backend/app/forecasting/model_registry.py` | Đăng ký và tìm model path hoặc metadata. |
| `backend/app/forecasting/linear_regression.py` | Model hồi quy tuyến tính. |
| `backend/app/forecasting/arima.py` | Model ARIMA. |
| `backend/app/forecasting/lstm.py` và `lstm_network.py` | LSTM theo symbol. |
| `backend/app/forecasting/global_lstm.py` | Global LSTM cho nhiều symbol. |
| `backend/app/services/forecasting_service.py` | Cầu nối API với trainer, predictor và repository. |
| `backend/app/services/universe_forecast.py` | Dự báo cho universe đã cấu hình. |
| `backend/app/services/global_publication.py` | Công bố và chấm forecast theo snapshot hoặc session. |
| `backend/app/services/forecast_scoring.py` | Đối chiếu forecast với giá thực tế khi target session đã xảy ra. |

API train yêu cầu header token `X-Anchor-Train` khớp `FORECAST_TRAIN_TOKEN`. Endpoint next-session dùng model đã train và không tự train. Cấu hình `AUTO_PREDICT_ENABLED` mặc định là `false`.

### 9.2 Backtesting

| File | Vai trò |
|---|---|
| `backend/app/backtesting/engine.py` | Điều phối chạy chiến lược trên lịch sử. |
| `backend/app/backtesting/simulator.py` | Mô phỏng khớp lệnh và thay đổi vốn. |
| `backend/app/backtesting/portfolio.py` | Trạng thái danh mục. |
| `backend/app/backtesting/metrics.py` | Return, win rate, Sharpe, drawdown và các metric. |
| `backend/app/backtesting/trade.py` | Mô tả giao dịch. |
| `backend/app/backtesting/strategies/` | MA crossover, RSI và buy-and-hold benchmark theo code hiện có. |
| `backend/app/backtesting/walk_forward.py` | Chạy validation theo cửa sổ thời gian. |
| `backend/app/services/backtest_service.py` | Cầu nối API với engine và repository. |
| `backend/app/services/walk_forward_report_service.py` | Tạo hoặc đọc báo cáo walk-forward. |

Backtest là đánh giá lịch sử. Không được gọi kết quả backtest là giao dịch live.

## 10. Bản đồ AI Agent

| File | Thành phần | Vai trò |
|---|---|---|
| `backend/app/agent/agent.py` | `StockAnalysisAgent.reply`, `_llm_reply`, `_local_reply` | Điều phối hội thoại, chọn luồng local hoặc Gemini và render câu trả lời. |
| `backend/app/agent/orchestration.py` | `plan_with_gemini`, `retrieve`, `generate` | Lập kế hoạch tool, chạy tool và tổng hợp câu trả lời. |
| `backend/app/agent/tool_registry.py` | `TOOL_FUNCTIONS`, `TOOL_MODELS`, `execute_tool` | Registry và validation cho function calling. |
| `backend/app/agent/tools/stock_tools.py` | stock tools | Lấy quote, history và indicators theo schema tool. |
| `backend/app/agent/tools/fundamental_tools.py` | fundamental tools | Lấy báo cáo tài chính. |
| `backend/app/agent/tools/global_tools.py` | global tools và `market_news` | Dữ liệu global, ranking và RSS news theo yêu cầu. News hiện đọc trực tiếp RSS, không đi qua Bronze/Silver/Gold. |
| `backend/app/agent/tools/system_tools.py` | system tools | Trả architecture, storage stats, symbols và trained models. |
| `backend/app/agent/memory.py` | `read_context`, `resolve` | Đọc context từ repository và Redis tùy cấu hình, xử lý tham chiếu giữa các lượt. |
| `backend/app/agent/retrieval.py` | `HybridIndex`, `search_documents` | Retrieval kết hợp BM25 và vector theo index trong tiến trình. |
| `backend/app/agent/evidence.py` | `validate`, `reconcile`, `checked_summary` | Kiểm tra số liệu tool trước khi gửi hoặc render. |
| `backend/app/agent/llm_client.py` | `LLMClient` | Gọi Gemini khi có API key và fallback local khi không có provider khả dụng. |
| `backend/app/services/agent_service.py` | `AgentService.chat` | Quản lý deadline, owner, context, persist hội thoại và response cho API. |
| `frontend/src/pages/AIAgent.tsx` | page | Màn hình chat và lịch sử session. |
| `frontend/src/components/agent/ChatBox.tsx` | chat component | Gửi NDJSON stream và hiển thị tool traces hoặc evidence. |
| `frontend/src/api/agent.ts` | API wrapper | Gọi `/agent/chat/stream`, history, sessions, feedback và delete. |

Luồng agent đã xác minh ở mức khái quát.

```mermaid
flowchart TD
    UI[ChatBox.tsx] --> API[POST /agent/chat/stream]
    API --> Service[AgentService.chat]
    Service --> Memory[read_context]
    Memory --> MySQL[(agent_conversations)]
    Service --> Agent[StockAnalysisAgent.reply]
    Agent --> Local[Local router]
    Agent --> LLM[Gemini tùy cấu hình]
    Agent --> Registry[tool_registry.execute_tool]
    Registry --> Tools[stock, fundamental, global, system, walk-forward tools]
    Tools --> Data[Gold, MySQL, provider hoặc RSS]
    Data --> Evidence[evidence.validate và reconcile]
    Evidence --> Service
    Service --> Stream[NDJSON evidence và result]
    Stream --> UI
```

Redis là bộ nhớ đệm context tùy cấu hình, không phải nguồn lịch sử duy nhất. Khi Redis hoặc MySQL không khả dụng, hành vi cụ thể phải được học từ `memory.py`, `agent_service.py` và repository trước khi kết luận về khả năng phục hồi.

## 11. Bản đồ frontend theo page, API và hook

| Page | API wrapper hoặc hook chính | Backend group |
|---|---|---|
| `Dashboard.tsx` | `fetchDashboard`, market hooks | `/dashboard`, `/stocks`, `/forecast` |
| `MarketData.tsx` | `fetchStock`, `fetchLatest`, `fetchCompare`, `useStocks`, `useMarket` | `/stocks` |
| `TechnicalAnalysis.tsx` | `fetchIndicators` | `/stocks/{symbol}/indicators` |
| `Forecasting.tsx` | `trainModel`, `predictModel`, `compareModels`, verified and accuracy calls, `useForecast` | `/forecast` |
| `GlobalForecasts.tsx` | global forecast and snapshot calls | `/global-forecasts`, `/quality` |
| `StockScreener.tsx` | `fetchSymbols`, global context calls | `/stocks/symbols`, `/global-forecasts/context` |
| `Backtesting.tsx` | `runBacktest`, `runWalkForward`, `fetchBacktestLimits`, `fetchBacktestHistory`, `fetchMultiSymbolReport`, `useBacktest` | `/backtests` |
| `AIAgent.tsx` | `sendChat`, session, history, feedback | `/agent` |
| `SystemStatus.tsx` | `fetchSystemStatus`, quality and snapshot calls | `/system/status`, `/quality` |

Các hook dùng TanStack Query để cache, refetch và quản lý trạng thái loading hoặc error. Chi tiết key, stale time và mutation sẽ được giải thích ở chương React.

## 12. Airflow DAG và execution flow

`orchestration/dags/lakehouse_daily.py` khai báo lịch `30 8,21 * * *`. Các stage đã thấy trong DAG gồm

```text
initialize
→ ingest_vn
→ ingest_us
→ ingest_international
→ ingest_crypto
→ silver
→ reconcile
→ freeze
→ gold
→ quality_gate
→ commit_snapshot
→ universe_forecast
→ global_forecast
→ settle
→ serving
→ walk_forward
```

Một DAG riêng là `lakehouse_global_retrain`. DAG `anchor_agent_quality` chạy benchmark hoặc tổng hợp chất lượng agent theo cấu hình hiện có. `lakehouse_replay.py` phục vụ replay acceptance thủ công.

```mermaid
flowchart LR
    Init[initialize] --> Ingest[ingest theo thị trường]
    Ingest --> Silver[silver]
    Silver --> Reconcile[reconcile]
    Reconcile --> Freeze[freeze snapshot]
    Freeze --> Gold[gold]
    Gold --> Gate[quality gate]
    Gate --> Commit[commit snapshot]
    Commit --> UF[universe forecast]
    UF --> GF[global forecast]
    GF --> Settle[settle scoring]
    Settle --> Serving[serving]
    Serving --> WF[walk-forward]
```

`backend/app/services/auto_refresh.py` là đường chạy trong process cũ hoặc local. Khi `ORCHESTRATOR=airflow`, Compose và settings được cấu hình để Airflow sở hữu batch và API không refresh trùng.

## 13. Ma trận hiện trạng

| Thành phần | Trạng thái | Bằng chứng hoặc giới hạn |
|---|---|---|
| React frontend | Đã xác minh | `frontend/src/main.tsx`, `App.tsx`, pages, hooks và API wrappers. |
| FastAPI backend | Đã xác minh | `backend/app/main.py` và router v1. |
| MySQL | Đã xác minh khi kết nối khả dụng | SQLAlchemy session, models và Alembic. |
| MinIO | Đã xác minh khi `STORAGE_BACKEND=minio` và service khỏe | `MinioStorageBackend`, Compose và bucket settings. |
| Local filesystem storage | Đã xác minh như backend thay thế | `LocalStorageBackend` và fallback trong factory. |
| Bronze, Silver, Gold Parquet | Đã xác minh | Layer classes, orchestrator và docs lakehouse. |
| Airflow | Đã xác minh trong profile orchestration/app/all | DAGs, DockerOperator và scheduled job. |
| In-process auto-refresh | Dùng một phần hoặc dự phòng | Bị tắt khi Airflow hoặc cron sở hữu batch. |
| Linear Regression, ARIMA, LSTM, Global LSTM | Đã có mã và service path | Mức sử dụng thực tế phụ thuộc model đã train và cấu hình. |
| Backtesting và walk-forward | Đã xác minh | API, service, engine, strategies và report service. |
| AI Agent local router | Đã xác minh | `StockAnalysisAgent._local_reply` và tool registry. |
| Gemini | Dùng một phần | Chỉ gọi khi provider và API key đủ điều kiện. Có fallback local. |
| Redis memory | Chỉ cấu hình hoặc dùng tùy điều kiện | `agent-memory` trong Compose và `memory.py`. Cần kiểm chứng runtime để biết có đang kết nối. |
| RAG hoặc hybrid retrieval | Đã có mã, phạm vi giới hạn | `retrieval.py` tạo index trong process. Không được mô tả như hệ thống vector database độc lập. |
| News Lakehouse pipeline | Lịch sử hoặc đã gỡ | `docs/architecture.md` ghi pipeline lưu tin và giao diện tin đã bị gỡ. `market_news` vẫn đọc RSS trực tiếp cho agent. |
| Apache Iceberg | Lịch sử hoặc đã gỡ | `docs/lakehouse.md` và `docs/architecture.md` ghi rõ module và container đã bị xóa. |
| Apache Kafka | Lịch sử hoặc đã gỡ | Tài liệu ghi rõ broker và streaming files đã bị xóa. |
| Giao dịch ACID cấp bảng | Chưa có trong triển khai hiện tại | Manifest, catalog và approved snapshot không tương đương table transaction đầy đủ. |
| Streaming tick realtime | Chưa được xác minh | Kiến trúc hiện tại thiên về HTTP batch và EOD. |
| Deep learning ngoài LSTM | Chưa thấy bằng chứng | Không được suy ra từ việc có “machine learning” trong danh sách dự án. |

## 14. Các flow cần truy sâu ở các chương sau

1. Một thao tác thật trên `StockScreener.tsx` từ lúc chọn ngày đến `global_screen.gold_screen`.
2. `GET /stocks/{symbol}` từ `MarketData.tsx` đến `MarketService` và thứ tự đọc Gold, Silver, Bronze.
3. `POST /pipeline/run` đến `run_symbol_pipeline`, quality gate và `PipelineRepository`.
4. Training một model với chronological split, feature columns, target và model registry.
5. Forecast next-session, lưu `predictions`, rồi scoring khi có actual close.
6. Chạy một backtest và walk-forward, bao gồm các giả định khớp lệnh và metric.
7. Agent local fallback, điều kiện Gemini được gọi, context Redis và lớp evidence validation.
8. DAG Airflow gọi `run_scheduled_job.py`, volume model dùng chung và điều kiện retry hoặc idempotency.
9. Fallback MinIO sang local storage, cảnh báo dữ liệu cũ và cách reconnect qua admin route.
10. Schema request và response Pydantic của từng endpoint quan trọng.

## 15. Tài liệu repository nên đọc kèm

- [Bản đồ mã nguồn hiện có](../docs/BAN_DO_MA_NGUON.md)
- [Kiến trúc repository](../docs/architecture.md)
- [Lakehouse và Parquet](../docs/lakehouse.md)
- [AI Agent](../docs/ai_agent.md)
- [README dự án](../README.md)

Các tài liệu trên có thể chứa số liệu đo hoặc snapshot theo thời điểm. Khi có khác biệt, mã nguồn hiện tại và test hiện tại là bằng chứng ưu tiên cho hành vi đang chạy.
