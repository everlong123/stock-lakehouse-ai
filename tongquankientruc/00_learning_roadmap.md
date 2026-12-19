# Lộ trình học Anchor từ người mới đến bảo vệ luận văn

## 1. Mục tiêu của curriculum

Curriculum này biến codebase Anchor thành một giáo trình học theo nhiều tầng. Người học bắt đầu từ những khái niệm nhỏ nhất, sau đó lần theo chúng trong mã nguồn thật, mô phỏng execution flow, sửa lỗi có chủ đích và luyện trả lời câu hỏi phản biện.

Khi hoàn thành toàn bộ lộ trình, người học cần có khả năng

- giải thích bài toán nghiệp vụ mà Anchor đang giải quyết
- vẽ lại kiến trúc từ trình duyệt đến storage, database và batch scheduler
- đọc được Python, TypeScript và TSX cần thiết cho đường chạy chính
- lần theo một request từ React đến FastAPI và ngược lại
- hiểu vì sao OHLCV đi qua Bronze, Silver và Gold
- phân biệt dữ liệu trong MySQL với dữ liệu trong Parquet
- giải thích cách train, predict, score và backtest hoạt động
- mô tả AI Agent khi chạy local, khi gọi Gemini và khi dùng tool
- nhận diện phần đã triển khai, phần chỉ cấu hình và phần đã bị gỡ
- dự đoán lỗi, tìm nguyên nhân và đề xuất cách kiểm tra
- trả lời câu hỏi bảo vệ ở cả mức định nghĩa, áp dụng và phản biện

Tài liệu hiện tại mới hoàn tất nền móng. Hai file đầu tiên là [bản đồ mã nguồn](01_source_code_map.md) và roadmap này. Các chương chuyên sâu sẽ được viết tiếp theo thứ tự bên dưới.

## 2. Cách học và quy ước đọc tài liệu

### 2.1 Ba loại nội dung

| Ký hiệu trong các chương sau | Cách hiểu |
|---|---|
| **Mã thật** | Trích nguyên văn từ file đang có trong repository, kèm đường dẫn chính xác. |
| **Ví dụ minh họa** | Đoạn code nhỏ được viết để dạy syntax hoặc cơ chế. Ví dụ này không tự động tồn tại trong dự án. |
| **Đề xuất cải tiến** | Nhận xét kiến trúc hoặc phương án có thể cân nhắc. Không được trình bày như ý định chắc chắn của tác giả. |

Mỗi đoạn quan trọng sẽ cố gắng trả lời đủ tám câu hỏi. Khái niệm là gì, nó giải quyết vấn đề nào, cơ chế bên trong ra sao, syntax hoạt động thế nào, code thật nằm ở đâu, dữ liệu thay đổi ra sao khi chạy, quyết định kỹ thuật có ưu nhược điểm gì và nó liên hệ với thành phần nào khác.

### 2.2 Trạng thái triển khai

Curriculum dùng bốn nhãn để tránh nhầm giữa kiến trúc mong muốn và hệ thống thật.

- **Đã xác minh** có route, import, lời gọi hoặc test cho thấy code đang được dùng.
- **Dùng một phần** có code nhưng phụ thuộc điều kiện dữ liệu hoặc cấu hình.
- **Chỉ cấu hình hoặc dự phòng** có trong settings, Docker hoặc fallback nhưng chưa được coi là đường mặc định.
- **Lịch sử hoặc đã gỡ** được tài liệu repository xác nhận đã xóa khỏi triển khai hiện tại.

Iceberg và Kafka thuộc nhóm lịch sử hoặc đã gỡ. MinIO có thể được thay bằng local storage. Gemini có local fallback. Airflow và in-process auto-refresh là hai cơ chế điều phối cần được học như hai lựa chọn có điều kiện.

## 3. Lộ trình tổng thể

```mermaid
flowchart TD
    M0[0. Bản đồ mã nguồn] --> P1[1. Kiến trúc hệ thống]
    P1 --> P2[2. Lập trình nền tảng]
    P2 --> P3[3. React và TypeScript]
    P3 --> P4[4. HTTP và FastAPI]
    P4 --> P5[5. MySQL và ORM]
    P5 --> P6[6. MinIO và object storage]
    P6 --> P7[7. Parquet và data engineering]
    P7 --> P8[8. Airflow và orchestration]
    P8 --> P9[9. Machine learning]
    P9 --> P10[10. AI Agent]
    P10 --> P11[11. Tích hợp end-to-end]
    P11 --> P12[12. Ngân hàng câu hỏi bảo vệ]
    P12 --> P13[13. Thi cuối khóa]
```

Thứ tự này giúp người học không bị ném thẳng vào LSTM hoặc tool calling khi chưa biết function, HTTP, DataFrame và transaction là gì.

## 4. Phần 0. Định hướng và bản đồ mã nguồn

### Mục tiêu

- Biết repository được chia thành backend, frontend, orchestration, database migration, tests và docs như thế nào.
- Nhận diện entry point `backend/app/main.py`, `frontend/src/main.tsx`, `frontend/src/App.tsx` và các DAG Airflow.
- Hiểu vai trò của API router, service layer, lakehouse layer, repository và model registry.
- Biết cách kiểm tra một claim bằng import, decorator, caller, callee hoặc test.

### Tài liệu và file thực tế

- [01_source_code_map.md](01_source_code_map.md)
- `backend/app/main.py`
- `backend/app/api/v1/router.py`
- `frontend/src/main.tsx`
- `frontend/src/App.tsx`
- `docker-compose.yml`
- `orchestration/dags/lakehouse_daily.py`

### Flow cần nắm

```text
Browser → React page → API wrapper → FastAPI route → service → lakehouse hoặc MySQL → response
Airflow → run_scheduled_job.py → pipeline hoặc forecast service → Parquet và MySQL
```

### Bài tập

1. Tìm route được gọi khi mở `/market`.
2. Vẽ mũi tên từ `StockScreener.tsx` đến endpoint context.
3. Phân loại Iceberg, Kafka, MinIO, Airflow và Redis theo bốn nhãn trạng thái.
4. Chọn một hàm trong `MarketService` rồi tìm caller trực tiếp của nó.

### Trọng tâm bảo vệ

- Vì sao không thể chỉ nhìn `docker-compose.yml` để kết luận một tính năng đang được dùng.
- Vì sao cần phân biệt code có tồn tại với code có đường chạy thật.
- Luồng nào là batch và luồng nào là interactive request.

## 5. Phần 1. Kiến trúc hệ thống

### Mục tiêu

- Hiểu Anchor là nền tảng phân tích thị trường, dự báo và trợ lý hỏi đáp dữ liệu.
- Phân biệt use case hiển thị giá, phân tích kỹ thuật, dự báo, backtest, screener, system status và agent chat.
- Giải thích lý do tách web, API, lakehouse, MySQL, object storage và scheduler.
- So sánh MySQL với Parquet, MinIO với filesystem, Airflow với cron và REST với truy cập database trực tiếp.

### Prerequisite

- Biết đọc sơ đồ và đường dẫn file.
- Biết khái niệm process, service và request ở mức trực giác.

### File thực tế sẽ học

- `docs/architecture.md`
- `docs/lakehouse.md`
- `backend/app/main.py`
- `backend/app/core/config.py`
- `docker-compose.yml`
- `backend/app/api/v1/router.py`

### Flow chính

- User flow từ React đến FastAPI.
- Data flow từ provider đến Bronze, Silver, Gold.
- Forecast flow từ Gold đến model rồi đến prediction publication.
- Agent flow từ chat endpoint đến tool registry và evidence.

### Bài tập và đánh giá

- Vẽ runtime architecture bằng Mermaid.
- Viết bảng trách nhiệm của từng thành phần.
- Giải thích một trường hợp MySQL không phù hợp để lưu toàn bộ OHLCV.
- Phân tích failure scenario khi MinIO mất kết nối nhưng local snapshot còn tồn tại.

### Trọng tâm bảo vệ

- “Tại sao cần hai loại storage?”
- “Vì sao kiến trúc không dùng một database duy nhất?”
- “Nếu cần giao dịch ACID ở cấp bảng thì kiến trúc hiện tại thiếu gì?”

## 6. Phần 2. Lập trình nền tảng cho codebase

### Mục tiêu

Học Python, JavaScript và TypeScript theo đúng mức cần thiết để đọc code thật.

- biến, kiểu dữ liệu, biểu thức, điều kiện và vòng lặp
- hàm, tham số, giá trị trả về và scope
- list, dict, tuple, set, DataFrame và object
- module, import, package và dependency
- class, object, method, inheritance và dependency injection
- exception, `try`, `except`, `finally` và logging
- file operation, JSON, environment variable và path
- async function, thread, executor và sự khác nhau giữa chờ I/O với chạy CPU
- TypeScript type, interface, generic, union và optional value
- JSX, arrow function và callback trong React

### File thực tế sẽ học

- `backend/app/main.py`
- `backend/app/database/session.py`
- `backend/app/services/pipeline_service.py`
- `backend/app/pipelines/orchestrator.py`
- `frontend/src/api/client.ts`
- `frontend/src/hooks/useStocks.ts`
- `frontend/src/pages/MarketData.tsx`

### Phương pháp dạy

Mỗi khái niệm sẽ có ví dụ nhỏ trước, sau đó đối chiếu với một đoạn code thật. Chẳng hạn `try/except` sẽ được nối với fallback storage, còn `ThreadPoolExecutor` sẽ được nối với `/stocks/tape` và stream agent.

### Bài tập

- Dự đoán kết quả một list comprehension từ code thật.
- Viết lại một hàm sync thành async ở ví dụ minh họa và giải thích giới hạn của thay đổi.
- Đọc type của một API response rồi chỉ ra trường nào có thể là `null`.
- Tìm nơi `finally` bảo đảm tài nguyên được giải phóng.

### Trọng tâm bảo vệ

- Vì sao `async def` không tự làm một phép tính CPU chạy nhanh hơn.
- Vì sao `dict` phù hợp cho payload JSON nhưng không thay thế DataFrame trong feature engineering.
- Vì sao exception handler chung không nên che mất log phía server.

## 7. Phần 3. React frontend

### Mục tiêu

- Hiểu component, props, state, render và component composition.
- Hiểu `BrowserRouter`, route lazy loading và provider.
- Hiểu hook, TanStack Query, query key, cache, loading, error và retry.
- Hiểu event handler, form, mutation và cách UI cập nhật sau request.
- Lần theo thao tác thật trên Dashboard, Market Data, Screener, Forecasting và AI Agent.

### File thực tế sẽ học

- `frontend/src/main.tsx`
- `frontend/src/App.tsx`
- `frontend/src/api/client.ts`
- `frontend/src/api/stocks.ts`
- `frontend/src/api/forecasting.ts`
- `frontend/src/api/agent.ts`
- `frontend/src/hooks/useStocks.ts`
- `frontend/src/hooks/useForecast.ts`
- `frontend/src/hooks/useBacktest.ts`
- `frontend/src/pages/StockScreener.tsx`
- `frontend/src/pages/Forecasting.tsx`
- `frontend/src/components/agent/ChatBox.tsx`

### Flow thực hành

```text
StockScreener.tsx
→ fetchSymbols và /global-forecasts/context
→ global_forecasts.py
→ global_screen.gold_screen
→ JSON rows
→ filterObservations trong frontend
→ bảng hiển thị
```

### Bài tập

- Thêm trạng thái empty state cho một query trong ví dụ riêng.
- Dự đoán UI khi request trả HTTP 422.
- Đọc `ChatBox.tsx` và mô tả cách NDJSON stream được tách thành evidence và result.
- Tìm query key và giải thích khi nào dữ liệu được dùng lại.

### Trọng tâm bảo vệ

- Vì sao frontend không truy cập thẳng MySQL.
- Vì sao query cache không phải nguồn dữ liệu bền vững.
- Vì sao cần hiển thị loading và error thay vì im lặng để biểu đồ trống.

## 8. Phần 4. HTTP và FastAPI backend

### Mục tiêu

- Hiểu HTTP method, URL, header, query, path, body, status code và JSON.
- Hiểu REST route và cách decorator gắn route với hàm Python.
- Hiểu Pydantic request validation và response envelope.
- Hiểu dependency injection cho database session và service.
- Hiểu exception mapping, request ID, GZip và CORS.
- Phân biệt synchronous endpoint, thread pool và streaming response.

### File thực tế sẽ học

- `backend/app/main.py`
- `backend/app/api/v1/router.py`
- `backend/app/api/v1/endpoints/stocks.py`
- `backend/app/api/v1/endpoints/forecasting.py`
- `backend/app/api/v1/endpoints/backtesting.py`
- `backend/app/api/v1/endpoints/agent.py`
- `backend/app/schemas/`
- `backend/app/api/dependencies.py`

### Flow thực hành

- `GET /api/v1/stocks/{symbol}` đến `MarketService.get_history`.
- `POST /api/v1/forecast/train` đến `ForecastingService.train` với training token.
- `POST /api/v1/agent/chat/stream` đến `StreamingResponse` và NDJSON.

### Bài tập

- Viết mẫu request và response cho một endpoint thật.
- Dự đoán status code khi thiếu trường Pydantic.
- Tìm điểm tạo `X-Request-ID` và giải thích vì sao cần nó khi debug.
- So sánh `/agent/chat` với `/agent/chat/stream`.

### Trọng tâm bảo vệ

- Vì sao endpoint train có token còn predict không dùng token đó.
- Vì sao `get_db` phải rollback khi exception.
- Vì sao stream không nên gửi raw model output khi hệ thống yêu cầu evidence đã kiểm tra.

## 9. Phần 5. MySQL, SQLAlchemy và Alembic

### Mục tiêu

- Học table, row, column, primary key, index, constraint, transaction và isolation ở mức cần thiết.
- Hiểu ORM model khác với database row như thế nào.
- Hiểu session lifecycle của SQLAlchemy.
- Đọc migration và biết schema thay đổi qua thời gian ra sao.
- Biết dữ liệu nào cần nằm trong MySQL và dữ liệu nào nên ở object storage.

### File thực tế sẽ học

- `backend/app/database/base.py`
- `backend/app/database/session.py`
- `backend/app/database/models/*.py`
- `backend/app/database/repositories/*.py`
- `backend/alembic/versions/0001_initial.py` đến `0013_lineage_indexes.py`
- `backend/app/services/forecasting_service.py`
- `backend/app/services/agent_service.py`

### Flow thực hành

- Pipeline service ghi `pipeline_runs`.
- Forecast service ghi `model_runs` và `predictions`.
- Agent service ghi `agent_conversations` và feedback.

### Bài tập

- Vẽ quan hệ logic giữa prediction và prediction revision.
- Tìm cột nào dùng index và giải thích query nào hưởng lợi.
- Mô phỏng rollback khi persist conversation thất bại.
- So sánh bản ghi forecast chưa score với forecast score bằng `NULL` và giá trị 0.

### Trọng tâm bảo vệ

- Vì sao lưu OHLCV lớn trong MySQL có thể kém phù hợp với workload phân tích cột.
- Vì sao migration phải chạy có thứ tự.
- Vì sao session của một request không nên dùng chung tùy tiện giữa nhiều thread.

## 10. Phần 6. MinIO và object storage

### Mục tiêu

- Hiểu object, bucket, key, prefix và S3-compatible API.
- Hiểu cách Parquet được chuyển thành bytes và lưu vào MinIO.
- Hiểu local fallback và rủi ro dữ liệu stale.
- Hiểu retry, health check, cache backend và reconnect.
- Đọc bucket naming và object naming trong Anchor.

### File thực tế sẽ học

- `backend/app/lakehouse/storage_base.py`
- `backend/app/lakehouse/minio_storage.py`
- `backend/app/lakehouse/local_storage.py`
- `backend/app/lakehouse/storage_factory.py`
- `backend/app/api/v1/endpoints/health.py`
- `backend/app/api/v1/endpoints/admin.py`
- `docker-compose.yml`

### Flow thực hành

```text
DataFrame
→ dataframe_to_parquet_bytes
→ write_parquet
→ bucket + object key
→ read_prefix hoặc read_prefix_window
→ DataFrame
```

### Bài tập

- Tìm nơi bucket được ánh xạ từ tên layer.
- Dự đoán kết quả khi MinIO không sẵn sàng lúc startup.
- Giải thích vì sao local fallback cần cảnh báo freshness.
- Viết runbook kiểm tra MinIO từ health endpoint đến storage reconnect.

### Trọng tâm bảo vệ

- Vì sao filesystem local và MinIO có cùng interface nhưng khác đặc tính vận hành.
- Vì sao cache storage backend có thể làm trạng thái cũ tồn tại trong process.
- Vì sao object path `symbol=X/year=Y/month=M` hỗ trợ đọc theo cửa sổ thời gian.

## 11. Phần 7. Parquet và data engineering

### Mục tiêu

- Hiểu row-oriented và column-oriented storage.
- Hiểu schema, row group, column chunk, page, encoding và compression.
- Hiểu partitioning, predicate pushdown và giới hạn của việc có nhiều file nhỏ.
- Hiểu Bronze, Silver, Gold và nguyên tắc lineage.
- Hiểu quality gate, quarantine, manifest, catalog và approved snapshot.

### File thực tế sẽ học

- `backend/app/lakehouse/bronze.py`
- `backend/app/lakehouse/silver.py`
- `backend/app/lakehouse/gold.py`
- `backend/app/lakehouse/pipeline.py`
- `backend/app/pipelines/orchestrator.py`
- `backend/app/lakehouse/catalog.py`
- `backend/app/lakehouse/versioning.py`
- `backend/app/features/feature_engineering.py`
- `backend/app/features/target_features.py`

### Flow thực hành

- provider fetch OHLCV
- Bronze append kèm lineage
- validate missing, duplicate, OHLC và volume
- Silver transform và quarantine
- quality gate
- Gold features
- serving cho dashboard, forecast, backtest và agent

### Bài tập

- Tạo DataFrame nhỏ có một dòng OHLC không hợp lệ và dự đoán `invalid_ohlc_count`.
- Giải thích tại sao `shift(-1)` tạo nhãn phiên kế tiếp mà không dùng giá tương lai trong feature.
- So sánh đọc toàn bộ prefix với `read_prefix_window`.
- Phân tích giới hạn khi file partition quá nhỏ.

### Trọng tâm bảo vệ

- Vì sao Parquet phù hợp cho scan cột và time-series analytics.
- Vì sao manifest không đồng nghĩa với ACID transaction.
- Khi nào Iceberg hoặc một table format khác đáng cân nhắc hơn hiện trạng.

## 12. Phần 8. Apache Airflow và orchestration

### Mục tiêu

- Hiểu DAG, task, dependency, schedule, retry, state, backfill và idempotency.
- Đọc DockerOperator và cách Airflow gọi job image.
- Phân biệt Airflow với cron và auto-refresh trong FastAPI.
- Hiểu snapshot, quality gate, settle và serving trong lịch EOD.
- Biết failure scenario khi task chạy lại hoặc model volume không được mount.

### File thực tế sẽ học

- `orchestration/dags/lakehouse_daily.py`
- `orchestration/dags/lakehouse_replay.py`
- `backend/scripts/run_scheduled_job.py`
- `backend/app/services/auto_refresh.py`
- `docker-compose.yml`
- `backend/tests/test_airflow_dag_graph.py`

### Flow thực hành

```text
Airflow scheduler
→ DockerOperator
→ run_scheduled_job.py
→ ingest / silver / gold / forecast / score
→ logs và task state
```

### Bài tập

- Đọc dependency graph và tìm task nào chặn forecast.
- Viết tiêu chí idempotency cho ingest một symbol.
- Mô phỏng retry sau khi Silver ghi xong nhưng Gold chưa ghi.
- So sánh cron profile với Airflow profile trong Compose.

### Trọng tâm bảo vệ

- Vì sao không nên chạy Airflow và in-process auto-refresh cùng lúc.
- Vì sao backfill cần hàm idempotent.
- Vì sao task state `success` chưa đủ để kết luận dữ liệu đúng nếu quality gate chưa pass.

## 13. Phần 9. Machine learning và forecasting

### Mục tiêu

- Hiểu feature, target, supervised learning, train, validation, test và inference.
- Hiểu chronological split cho dữ liệu thời gian.
- Hiểu data leakage, scale contamination và warmup rows.
- So sánh Linear Regression, ARIMA, LSTM và Global LSTM.
- Hiểu model serialization, model registry, prediction publication và scoring.
- Phân biệt metric dự báo với lợi nhuận đầu tư.

### File thực tế sẽ học

- `backend/app/forecasting/dataset.py`
- `backend/app/forecasting/preprocessing.py`
- `backend/app/forecasting/trainer.py`
- `backend/app/forecasting/predictor.py`
- `backend/app/forecasting/model_registry.py`
- `backend/app/forecasting/linear_regression.py`
- `backend/app/forecasting/arima.py`
- `backend/app/forecasting/lstm.py`
- `backend/app/forecasting/global_lstm.py`
- `backend/app/services/forecasting_service.py`
- `backend/app/services/global_publication.py`
- `backend/app/services/forecast_scoring.py`

### Flow thực hành

```text
Gold features
→ chọn feature và target
→ chronological split
→ preprocessing không nhìn tương lai
→ train model
→ lưu artifact và ModelRun
→ predict target session
→ lưu Prediction
→ khi có actual close thì score
```

### Bài tập

- Tính thủ công `target_return_next` trên năm dòng dữ liệu.
- Chỉ ra dòng cuối có target NaN vì lý do gì.
- Tạo ví dụ leakage khi scale toàn bộ dataset trước split.
- So sánh model per-symbol với global model.
- Phân biệt `predicted_close`, `actual_close`, `abs_error` và `direction_correct`.

### Trọng tâm bảo vệ

- Vì sao split ngẫu nhiên có thể làm sai đánh giá chuỗi thời gian.
- Vì sao model đã train không đồng nghĩa có forecast hợp lệ cho mọi symbol.
- Vì sao scheduled forecast dùng model đã có thay vì train lại trong daily batch.

## 14. Phần 10. AI Agent

### Mục tiêu

- Hiểu LLM, prompt, context, memory, tool calling và retrieval.
- Phân biệt agent local deterministic với Gemini planner.
- Hiểu tool registry, Pydantic tool schema, execute tool và evidence validation.
- Hiểu RAG ở phạm vi thực tế của Anchor.
- Hiểu owner hash, feedback, timeout, quota, hallucination và security.
- Biết `market_news` đọc RSS trực tiếp, không phải news Lakehouse.

### File thực tế sẽ học

- `backend/app/agent/agent.py`
- `backend/app/agent/orchestration.py`
- `backend/app/agent/tool_registry.py`
- `backend/app/agent/llm_client.py`
- `backend/app/agent/memory.py`
- `backend/app/agent/retrieval.py`
- `backend/app/agent/evidence.py`
- `backend/app/agent/tools/stock_tools.py`
- `backend/app/agent/tools/fundamental_tools.py`
- `backend/app/agent/tools/global_tools.py`
- `backend/app/agent/tools/system_tools.py`
- `backend/app/services/agent_service.py`
- `backend/app/api/v1/endpoints/agent.py`
- `frontend/src/components/agent/ChatBox.tsx`

### Flow thực hành

- ChatBox tạo request và header owner.
- AgentService đọc context và áp deadline.
- Local router hoặc Gemini lập kế hoạch.
- Tool registry validate và execute.
- Evidence reconcile kiểm tra số liệu.
- Kết quả được lưu MySQL và stream về UI.

### Bài tập

- Trace một câu hỏi giá đơn giản không cần Gemini.
- Trace một câu hỏi mở có thể đi qua Gemini.
- Dự đoán hành vi khi thiếu Gemini API key.
- Tìm giới hạn số tool call và timeout.
- Phân tích vì sao RSS title không chứng minh quan hệ nhân quả với giá cổ phiếu.

### Trọng tâm bảo vệ

- “Agent khác gì một chatbot gọi API?”
- “RAG của dự án nằm ở đâu và giới hạn gì?”
- “Làm sao ngăn LLM tự bịa số liệu?”
- “Redis có phải nguồn sự thật của conversation không?”

## 15. Phần 11. Tích hợp end-to-end

Phần này không dạy công nghệ mới. Mục tiêu là ghép các mảnh thành execution trace hoàn chỉnh.

### Kịch bản A. Người dùng xem lịch sử giá

```text
MarketData.tsx
→ frontend/src/api/stocks.ts
→ GET /api/v1/stocks/{symbol}
→ stocks.py
→ MarketService.get_history
→ Gold hoặc Silver hoặc Bronze read path
→ JSON records
→ chart render
```

### Kịch bản B. Nạp và chuẩn hóa OHLCV

```text
Airflow hoặc pipeline endpoint
→ provider
→ ingest_symbol
→ Bronze
→ validate_ohlc_frame
→ transform_to_silver
→ quality gate
→ build_gold_layer
```

### Kịch bản C. Train và forecast

```text
Gold features
→ ForecastingService.train
→ trainer và model registry
→ ModelRun
→ predictor
→ Prediction
→ scoring khi target session đã có giá thật
```

### Kịch bản D. Agent trả lời câu hỏi

```text
AIAgent.tsx
→ ChatBox
→ /agent/chat/stream
→ AgentService
→ StockAnalysisAgent
→ local hoặc Gemini
→ tool registry
→ evidence
→ conversation repository
→ NDJSON về UI
```

### Kịch bản E. Backtest

```text
Backtesting.tsx
→ /backtests/run hoặc /backtests/walk-forward
→ BacktestService
→ engine
→ strategy
→ simulator
→ metrics
→ BacktestRun
```

Mỗi kịch bản sẽ được viết thành một chương thực hành riêng với sample data, bảng intermediate values, code walkthrough và failure scenarios.

## 16. Phần 12. Chuẩn bị bảo vệ luận văn

Ngân hàng câu hỏi sẽ chia thành bảy cấp.

1. **Nền tảng** kiểm tra định nghĩa và syntax.
2. **Cơ chế** kiểm tra hiểu biết bên trong.
3. **Áp dụng** yêu cầu liên hệ file và flow thật.
4. **So sánh** yêu cầu giải thích trade-off.
5. **Tư duy phản biện** yêu cầu chỉ ra giới hạn.
6. **Đối kháng** tìm mâu thuẫn hoặc claim vượt quá bằng chứng.
7. **Tình huống** đưa ra lỗi, dữ liệu bẩn, scale hoặc outage.

Mỗi câu sẽ có đáp án, lý do đúng, lý do đáp án gần đúng bị loại, câu hỏi nối tiếp và đường dẫn file liên quan. Các câu hỏi sẽ đặc biệt kiểm tra những điểm dễ nói quá tay.

- MinIO có thể fallback local nhưng local snapshot có thể cũ.
- Có manifest và catalog nhưng chưa có ACID table transaction đầy đủ.
- Có Gemini client nhưng local router vẫn là đường fallback quan trọng.
- Có retrieval hybrid nhưng không được gọi là vector database độc lập.
- Có Airflow DAG nhưng một số môi trường vẫn có auto-refresh in-process.
- Có nhiều model class nhưng model availability phụ thuộc artifact đã train.

## 17. Phần 13. Thi cuối khóa

Thi cuối khóa sẽ kết hợp nhiều dạng bài.

- câu hỏi trắc nghiệm có giải thích đáp án
- đúng hoặc sai kèm phản biện
- trả lời ngắn
- đọc code và dự đoán output
- sửa bug trong flow thật
- sửa code nhỏ trong API hoặc feature pipeline
- vẽ kiến trúc và data flow
- xử lý scenario outage hoặc stale data
- trả lời câu hỏi hội đồng theo thời gian giới hạn

Bài thi không chỉ chấm số lượng thuật ngữ nhớ được. Người học phải chỉ ra bằng chứng trong file, dự đoán trạng thái trung gian và nói rõ phần nào là giới hạn của triển khai.

## 18. Kế hoạch học đề xuất

| Giai đoạn | Nội dung | Kết quả cần đạt |
|---|---|---|
| 1 | Bản đồ mã nguồn và kiến trúc | Vẽ được runtime architecture và tìm được entry point. |
| 2 | Python, TypeScript, HTTP | Đọc được function, route, hook và payload cơ bản. |
| 3 | React và FastAPI | Trace được một request hai chiều. |
| 4 | MySQL, MinIO, Parquet | Phân biệt metadata, object, partition và DataFrame. |
| 5 | Airflow và pipeline | Giải thích được batch, retry, state và quality gate. |
| 6 | ML và backtest | Trace được train, predict, score và historical simulation. |
| 7 | AI Agent | Trace được local, Gemini, tools, memory và evidence. |
| 8 | End-to-end và defense | Trả lời câu hỏi phản biện dựa trên bằng chứng. |

Mỗi buổi học nên có một phần đọc khái niệm, một phần đọc code thật, một phần mô phỏng và một phần tự kiểm tra. Chỉ chuyển chương khi có thể giải thích bằng lời của mình, không chỉ nhắc lại định nghĩa.

## 19. Tiêu chí hoàn thành từng chương

Một chương chỉ được đánh dấu hoàn thành khi đáp ứng đủ các tiêu chí sau.

- Thuật ngữ và prerequisite đã được định nghĩa.
- Syntax quan trọng đã được giải thích.
- Code thật có đường dẫn chính xác.
- Execution order và input/output có thể truy trace.
- Có ví dụ dữ liệu cụ thể hoặc mô phỏng giá trị trung gian.
- Có ưu điểm, nhược điểm, alternative và failure scenario.
- Có bài tập nhiều mức và đáp án chi tiết ở file answer key.
- Có câu hỏi bảo vệ liên kết với file thật.
- Không biến cấu hình hoặc tài liệu cũ thành claim về runtime.

Độ dài tài liệu không được dùng làm bằng chứng rằng người học đã hiểu. Curriculum sẽ tách riêng ba trạng thái.

- **Đã viết đủ tài liệu** nghĩa là chương có nội dung, code walkthrough và assessment.
- **Đúng kỹ thuật** nghĩa là nội dung khớp code và tài liệu authoritative.
- **Đã hiểu thật** chỉ được kết luận sau khi người học tự giải thích, sửa code hoặc vượt qua bài kiểm tra.

## 20. Tài liệu tham khảo nền tảng

Các chương chuyên sâu sẽ dẫn link cụ thể đến tài liệu chính thức khi dùng claim bên ngoài repository.

- FastAPI documentation
- React documentation
- TypeScript Handbook
- SQLAlchemy documentation
- Alembic documentation
- MySQL Reference Manual
- MinIO S3 API documentation
- Apache Parquet documentation
- Apache Airflow documentation
- scikit-learn documentation
- PyTorch documentation
- Google Gemini function calling documentation
- RAG và ReAct trong tài liệu học thuật liên quan

Các link và trích dẫn sẽ được bổ sung trực tiếp trong từng chương để người học có thể kiểm chứng claim thay vì học thuộc từ một nguồn duy nhất.

## 21. Bước tiếp theo của curriculum

Sau khi source map và roadmap được duyệt, thứ tự viết tài liệu là

1. `02_programming_fundamentals.md`
2. `01_system_architecture.md` nếu cần tách phần kiến trúc khỏi source map
3. `03_react_frontend.md`
4. `04_fastapi_backend.md`
5. `05_mysql.md`
6. `06_minio_object_storage.md`
7. `07_parquet_data_engineering.md`
8. `08_airflow_orchestration.md`
9. `09_machine_learning.md`
10. `10_ai_agent.md`
11. `11_end_to_end_integration.md`
12. `12_thesis_defense_question_bank.md`
13. `13_final_assessment.md`

Các file này sẽ được viết từng chương để giữ chất lượng code walkthrough và không làm loãng nội dung bằng một tài liệu khổng lồ duy nhất.