# Bản đồ mã nguồn Anchor

Nếu mới mở đồ án, hãy bắt đầu bằng một câu hỏi trên web, chẳng hạn **“Khi chọn ngày ở trang Lọc cổ phiếu, giá đến từ đâu?”**. Bạn có thể [lần theo đúng thao tác đó](#loc-co-phieu) qua bốn tệp. Khi cần hiểu cả hệ thống để thuyết trình, đọc các phần dưới đây theo thứ tự.

| Bạn muốn tìm hiểu | Đọc phần |
|---|---|
| Tiến trình nào chạy trên Windows, tiến trình nào chạy trong Docker? | [Khởi động hệ thống](#khoi-dong) |
| Giá của một phiên đi từ nguồn về kho thế nào? | [Lịch thu thập](#thu-thap) → [Kho dữ liệu](#lakehouse) |
| Dữ liệu nào nằm trong MySQL? Mô hình dự báo dùng dữ liệu ra sao? | [Cơ sở dữ liệu](#mysql) → [Dự báo và mô phỏng](#phan-tich) |
| Khi người dùng bấm nút, trình duyệt gọi hàm Python nào? | [API](#api) → [Giao diện](#giao-dien) → [Ví dụ Lọc cổ phiếu](#loc-co-phieu) |
| Trợ lý nhớ câu trước và tra cứu bằng cách nào? | [Trợ lý AI](#agent) |
| Tìm ví dụ kiểm thử và tài liệu giải thích cú pháp ở đâu? | [Kiểm thử và tài liệu học](#kiem-thu) |

## Hai luồng để đọc toàn bộ kiến trúc

**Luồng chuẩn bị dữ liệu** chạy theo lịch. Airflow giao việc cho Python lấy giá từ nhà cung cấp. Python chuẩn hóa và lưu giá theo phiên. Những tác vụ dự báo có thể dùng dữ liệu đã xử lý để công bố kết quả cho lần tra cứu sau.

**Luồng phục vụ người dùng** bắt đầu ở trình duyệt. React gửi yêu cầu tới FastAPI. Tùy tính năng, Python đọc giá trong kho, đọc một dự báo đã lưu trong MySQL, hoặc thực hiện phép tính được yêu cầu. React nhận kết quả và vẽ bảng hay biểu đồ.

```text
Chuẩn bị      Airflow → tác vụ Python → nhà cung cấp → Bronze → Silver → Gold
                                                                          │
                                             Tác vụ dự báo đọc Gold ←──────┘
                                                      ↓
                                             MySQL lưu bản công bố

Tra cứu       Trình duyệt ⇄ React ⇄ FastAPI ⇄ phần xử lý của tính năng
                                                 ├─ Lọc theo phiên → đọc Gold
                                                 ├─ Kiểm chứng dự báo → đọc bản công bố và giá đối chiếu
                                                 └─ Chat → đọc ngữ cảnh, chọn công cụ theo câu hỏi
```

Ở thư mục gốc, [orchestration/](../orchestration/) chứa lịch chạy, [backend/](../backend/) chứa chương trình Python, [frontend/](../frontend/) chứa ứng dụng web và [docs/](./README.md) chứa tài liệu. Trong trình soạn thảo, bạn có thể giữ **Ctrl** rồi bấm tên hàm để đi tới phần định nghĩa. Trong bản đồ này, bấm tên tệp để mở mã nguồn.

<a id="khoi-dong"></a>

## 1. PowerShell và Docker Compose khởi động những gì?

Trên Windows, bắt đầu từ [start-all.bat](../start-all.bat). Tệp này gọi [start-all.ps1](../start-all.ps1). Trong cách khởi động mặc định này, **Vite** phục vụ web trên cổng `5173`, **Uvicorn** chạy ứng dụng FastAPI trên cổng `8000`, còn các dịch vụ hạ tầng như MySQL, MinIO và Airflow chạy qua Docker trong WSL. WSL là môi trường Linux bên trong Windows.

| Muốn biết | Mở ở đâu |
|---|---|
| Thao tác khởi động trên máy và địa chỉ để mở web | [START.md](../START.md) |
| Dịch vụ nào được bật cùng nhau, dùng cổng nào, gắn thư mục nào để giữ dữ liệu | [docker-compose.yml](../docker-compose.yml). Tìm `profiles` để xem nhóm dịch vụ, `volumes` để xem nơi gắn dữ liệu. |
| Python đọc cấu hình nguồn dữ liệu, kho và mô hình ở đâu | [core/config.py](../backend/app/core/config.py) |
| Phân biệt các thư mục cũng có tên “script” | [scripts/](../scripts/) chứa tiện ích cấp dự án, như lệnh hỗ trợ WSL. [backend/scripts/](../backend/scripts/) chứa các chương trình Python để vận hành, sửa dữ liệu hoặc đánh giá hệ thống. |

<a id="thu-thap"></a>

## 2. Airflow xếp lịch, Python lấy giá từ nguồn

Một **phiên** là một buổi giao dịch của thị trường tương ứng. Để tìm nguyên nhân một mã còn thiếu giá sau phiên, cần lần từ lịch chạy đến nguồn và bước kiểm tra phiên.

| Bước | Mã nguồn | Dữ liệu hoặc công việc đi tiếp thế nào |
|---|---|---|
| Xếp lịch | [orchestration/dags/lakehouse_daily.py](../orchestration/dags/lakehouse_daily.py) | Airflow đọc các tác vụ và quan hệ phụ thuộc giữa chúng, gọi chung là **DAG**. Trong lịch hằng ngày, sau tác vụ cuối phiên có các nhánh cho kiểm tra chất lượng, dự báo và kiểm thử theo thời gian. Lịch huấn luyện lại mô hình chung được khai báo riêng. |
| Chạy tác vụ cuối phiên | [run_scheduled_job.py](../backend/scripts/run_scheduled_job.py) → [auto_refresh.py](../backend/app/services/auto_refresh.py) | Chương trình đầu nhận tên tác vụ. Với tác vụ cuối phiên, dịch vụ làm mới tìm dữ liệu cần cập nhật, gọi nguồn, ghi vào kho và điều phối việc tính lại các tầng sau. |
| Chọn và gọi nguồn giá | [data_sources/factory.py](../backend/app/data_sources/factory.py), [multi_source.py](../backend/app/data_sources/multi_source.py) | Đây là nơi xem cách chọn và phối hợp nguồn. Để xem một nguồn trả dữ liệu gì, mở bộ kết nối cụ thể, chẳng hạn [SSI Việt Nam](../backend/app/data_sources/ssi_vn_provider.py) hoặc [Yahoo HTTP](../backend/app/data_sources/yahoo_http_provider.py). |
| Rà lại phiên còn thiếu | [session_repair.py](../backend/app/services/session_repair.py), [market_hours.py](../backend/app/lakehouse/market_hours.py) | Tệp đầu xử lý việc kiểm tra lại và bổ sung dữ liệu. Tệp sau chứa quy tắc về thời điểm phiên đã chốt. Khi điều tra một mã, cần biết thị trường, ngày của phiên và nguồn đã trả giá nào. |

<a id="lakehouse"></a>

## 3. Pandas, Parquet và MinIO biến giá tải về thành dữ liệu tra cứu

Ví dụ, để hiển thị “giá đóng cửa tăng bao nhiêu so với phiên trước”, Anchor cần cả giá của hai phiên và phải nhận diện đúng ngày giao dịch. Thư mục [lakehouse/](../backend/app/lakehouse/) chia công việc thành ba tầng để có thể lần ngược kết quả.

| Tầng | Câu hỏi mà tầng này trả lời | Mở tệp |
|---|---|---|
| **Bronze** — bản ghi từ nguồn | Nguồn đã gửi giá nào cho mã này? Dữ liệu đi qua kiểm tra đầu vào rồi được ghi để có thể đối chiếu. | [bronze.py](../backend/app/lakehouse/bronze.py) |
| **Silver** — dữ liệu đã chuẩn hóa | Các bản ghi nào thuộc cùng một phiên? Tầng này xử lý trùng lặp và chuẩn hóa dữ liệu để so sánh theo thời gian. | [silver.py](../backend/app/lakehouse/silver.py) |
| **Gold** — dữ liệu sẵn cho phân tích | Từ chuỗi giá đã làm sạch, có thể tính thêm mức thay đổi và các đại lượng phục vụ phân tích nào? | [gold.py](../backend/app/lakehouse/gold.py), [features/](../backend/app/features/) |

**Pandas** xử lý các bảng trong Python. **Parquet** là định dạng tệp để lưu bảng theo cột. **MinIO** là dịch vụ giữ các tệp đó. Muốn biết một lần chạy dùng MinIO hay ổ đĩa cục bộ, xem [storage_factory.py](../backend/app/lakehouse/storage_factory.py) cùng cấu hình khởi động. Với MinIO chạy trong Docker, mục `volumes` của dịch vụ trong Compose cho biết nơi gắn dữ liệu. Thư mục [minio/](../minio/) chứa tệp để đóng gói dịch vụ.

**Đi từ công thức đến bảng nhiều mã.** Thư mục [indicators/](../backend/app/indicators/) chứa các phép tính trên chuỗi giá của một mã. [feature_engineering.py](../backend/app/features/feature_engineering.py) tổ chức việc tạo các cột dùng cho phân tích. [universe_snapshot.py](../backend/app/features/universe_snapshot.py) tập hợp nhiều mã thành bảng theo phiên và lưu lại. Bảng theo phiên này cấp dữ liệu cho trang Lọc cổ phiếu. Khi cần xem ai kích hoạt việc xây lại Silver và Gold, mở [pipelines/worker.py](../backend/app/pipelines/worker.py).

<a id="mysql"></a>

## 4. MySQL, SQLAlchemy và Alembic lưu lịch sử nghiệp vụ

Khi người dùng hỏi “trước phiên đó hệ thống đã dự báo bao nhiêu?”, giá thực tế và giá dự báo là hai thông tin riêng. Kho Gold cung cấp dữ liệu thị trường đã xử lý. MySQL giữ các bản ghi nghiệp vụ như lần chạy, dự báo đã lưu và lịch sử hội thoại.

| Đường dẫn | Cách đọc |
|---|---|
| [database/models/](../backend/app/database/models/) | **SQLAlchemy** ánh xạ bảng và cột trong cơ sở dữ liệu sang mã Python. Ví dụ, [prediction.py](../backend/app/database/models/prediction.py) mô tả bản ghi dự báo. Từ `model` ở thư mục này mang nghĩa *mô tả dữ liệu*. |
| [database/repositories/](../backend/app/database/repositories/) | Tìm ở đây khi muốn biết chương trình ghi, tìm lại hoặc cập nhật bản ghi như thế nào. Ví dụ, [conversation_repository.py](../backend/app/database/repositories/conversation_repository.py) thao tác với lịch sử chat. |
| [alembic/versions/](../backend/alembic/versions/) | **Alembic** quản lý các lần thay đổi cấu trúc cơ sở dữ liệu, chẳng hạn thêm cột để phiên bản mới của ứng dụng có thể đọc và ghi. |
| [services/global_publication.py](../backend/app/services/global_publication.py) | Trường hợp cụ thể của Global LSTM. Tìm `global_lstm_forecasts` để xem bảng công bố, `run_daily` để xem cách công bố, `score_due` để xem lúc nào có thể bổ sung giá đóng cửa thực tế. |

<a id="phan-tich"></a>

## 5. Python dùng dữ liệu cho dự báo và mô phỏng

Ở phần này, *mô hình* là một chương trình học từ dữ liệu lịch sử để tính giá ước lượng. Có ba câu hỏi nghiệp vụ dẫn đến ba nhóm tệp khác nhau.

| Câu hỏi người dùng | Điểm vào | Đọc tiếp để hiểu cách làm |
|---|---|---|
| “Nếu chạy thử dự báo cho AAPL thì được kết quả gì?” | [services/forecasting_service.py](../backend/app/services/forecasting_service.py) | [trainer.py](../backend/app/forecasting/trainer.py) điều phối huấn luyện, [model_registry.py](../backend/app/forecasting/model_registry.py) quản lý mô hình đã lưu, [predictor.py](../backend/app/forecasting/predictor.py) dùng mô hình để tính dự báo. Có thể mở một cách tính cụ thể như [hồi quy tuyến tính với scikit-learn](../backend/app/forecasting/linear_regression.py), [ARIMA với statsmodels](../backend/app/forecasting/arima.py) hoặc [LSTM với PyTorch](../backend/app/forecasting/lstm.py). |
| “Dự báo đã công bố cho nhiều mã khớp với thực tế đến đâu?” | [global_lstm.py](../backend/app/forecasting/global_lstm.py) → [global_publication.py](../backend/app/services/global_publication.py) | Global LSTM học từ chuỗi giá của nhiều mã trong cùng một mô hình. Sau khi công bố và có giá thực tế đủ điều kiện, [global_screen.py](../backend/app/services/global_screen.py) đọc các bản ghi để so sánh. [GlobalForecasts.tsx](../frontend/src/pages/GlobalForecasts.tsx) hiển thị kết quả theo kỳ hạn đã chọn. |
| “Nếu áp dụng quy tắc mua bán lên dữ liệu lịch sử, số vốn sẽ thay đổi thế nào?” | [services/backtest_service.py](../backend/app/services/backtest_service.py) | [strategies/](../backend/app/backtesting/strategies/) đặt quy tắc mua bán. [engine.py](../backend/app/backtesting/engine.py) chạy qua lịch sử, [simulator.py](../backend/app/backtesting/simulator.py) mô phỏng giao dịch, [metrics.py](../backend/app/backtesting/metrics.py) tính kết quả. [walk_forward.py](../backend/app/backtesting/walk_forward.py) kiểm thử lần lượt trên các khoảng thời gian sau giai đoạn dùng để chọn chiến lược. |

Ví dụ, nếu muốn giải thích dòng **“Chưa có giá đóng cửa”**, hãy đi theo hàng thứ hai. Một dự báo có thể đã được lưu trước khi có giá thực tế để đối chiếu. Muốn biết tại sao *một mã cụ thể* còn trống, cần xem ngày đích, giá của phiên đó và điều kiện trong `score_due`.

<a id="api"></a>

## 6. FastAPI nối các chức năng Python với web

**API** là giao diện để hai chương trình trao đổi yêu cầu và kết quả. Trong Anchor, một địa chỉ như `GET /api/v1/stocks/symbols` yêu cầu backend trả danh sách mã. `GET` là thao tác đọc. Địa chỉ đó nằm trên web, còn tệp xử lý nằm trong thư mục Python.

1. [app/main.py](../backend/app/main.py) khởi tạo ứng dụng. [api/v1/router.py](../backend/app/api/v1/router.py) ghép các nhóm địa chỉ, chẳng hạn nhóm `stocks` và nhóm `agent`.
2. Trong [api/v1/endpoints/](../backend/app/api/v1/endpoints/), mỗi tệp nhận yêu cầu của một nhóm tính năng. Ví dụ, tìm `get_symbols` trong [stocks.py](../backend/app/api/v1/endpoints/stocks.py). Dòng `@router.get(...)` phía trên hàm cho biết yêu cầu nào sẽ chạy hàm đó.
3. [schemas/](../backend/app/schemas/) dùng Pydantic để mô tả các trường dữ liệu vào và ra. [services/](../backend/app/services/) tổ chức phần xử lý, chẳng hạn lấy lịch sử giá, chạy mô hình hoặc truy vấn kết quả đã công bố. Khi đọc thấy `from app.services ...`, tìm tiếp trong `backend/app/services/`.

<a id="giao-dien"></a>

## 7. React và TypeScript biến kết quả API thành màn hình

[Vite](../frontend/vite.config.ts) phục vụ ứng dụng trong lúc phát triển và đóng gói web. [main.tsx](../frontend/src/main.tsx) gắn ứng dụng React vào trang. [App.tsx](../frontend/src/App.tsx) nối địa chỉ người dùng mở với màn hình tương ứng, ví dụ `/screener` mở trang Lọc cổ phiếu.

| Thư mục trong frontend | Khi nào mở |
|---|---|
| [pages/](../frontend/src/pages/) | Tìm **màn hình hoàn chỉnh**. Chẳng hạn [MarketData.tsx](../frontend/src/pages/MarketData.tsx) cho Lịch sử giá, [Forecasting.tsx](../frontend/src/pages/Forecasting.tsx) cho Dự báo. |
| [components/](../frontend/src/components/) | Tìm **một phần của màn hình**. Ví dụ, [charts/](../frontend/src/components/charts/) chứa biểu đồ và [layout/](../frontend/src/components/layout/) chứa thanh điều hướng, khung trang. Giao diện dùng Tailwind CSS và các kiểu dùng chung trong [index.css](../frontend/src/index.css). |
| [api/](../frontend/src/api/) và [hooks/](../frontend/src/hooks/) | Tìm chỗ lấy dữ liệu. [client.ts](../frontend/src/api/client.ts) cấu hình Axios để gửi yêu cầu tới `/api/v1`. Các hàm React gọi là *hook* giúp dùng lại xử lý giữa các màn hình. Khi gặp `useQuery`, đó là TanStack Query quản lý việc tải dữ liệu và dùng lại kết quả theo khóa truy vấn. |
| [types/](../frontend/src/types/), [lib/](../frontend/src/lib/) và [utils/](../frontend/src/utils/) | `types` mô tả hình dạng dữ liệu cho TypeScript. `lib` có logic dùng trên web như lọc mã và đổi ngôn ngữ. `utils` có các hàm nhỏ như [định dạng giá và tiền tệ](../frontend/src/utils/format.ts). |

<a id="loc-co-phieu"></a>

### Lần theo một thao tác thật ở trang Lọc cổ phiếu

| Thứ tự mở | Tìm gì trong tệp? | Điều bạn có thể tự kiểm tra |
|---|---|---|
| 1. [StockScreener.tsx](../frontend/src/pages/StockScreener.tsx) | Tìm `fetchSymbols` và `/global-forecasts/context`. | Trang lấy **danh mục mã** và **bảng giá theo phiên** qua hai yêu cầu riêng. Đổi ngày làm thay đổi bảng giá cần đọc. Khi gặp đường dẫn như `@/api/stocks`, dấu `@/` tương ứng với `frontend/src/`. |
| 2. [global_forecasts.py](../backend/app/api/v1/endpoints/global_forecasts.py) | Tìm `@router.get("/context")` và hàm `context`. | Đây là nơi FastAPI nhận yêu cầu lấy bảng theo phiên rồi gọi `gold_screen`. |
| 3. [global_screen.py](../backend/app/services/global_screen.py) | Tìm định nghĩa `gold_screen`. | Hàm đọc bảng Gold đã lưu, trả về ngày, số bản ghi phù hợp (`count`) và các hàng gửi về web (`rows`). Nhờ tách hai trường này, web biết khi nào mới tải được một phần. |
| 4. [stockScreen.ts](../frontend/src/lib/stockScreen.ts) | Tìm `sessionRows` và `filterObservations`. | Khi nhận đủ các hàng hợp lệ của một phiên và khớp với danh mục, web thêm hàng có `close: null` cho mã thiếu giá. `null` nghĩa là chưa có giá. Sau bước lọc và sắp xếp, trang chỉ hiển thị các hàng thuộc trang đang xem. |

Vì vậy, khi đọc bảng, hãy tách **số mã trong danh mục**, **số mã có giá của phiên đã chọn** và **số dòng đang hiện sau khi lọc, phân trang**. Có thể kiểm tra bước nào làm con số thay đổi bằng cách theo dõi lần lượt `count`, `rows`, rồi kết quả của `filterObservations`. Riêng nguyên nhân một mã thiếu giá cần truy về [luồng thu thập](#thu-thap).

<a id="agent"></a>

## 8. Trợ lý AI dùng Gemini, công cụ Python và bộ nhớ hội thoại

Lấy ví dụ người dùng hỏi **“Giá AAPL hôm qua?”**, rồi hỏi **“Còn 4 ngày trước?”**. Để trả lời lượt sau, hệ thống cần biết đang nói về mã nào, hiểu ngày cần tra và lấy được giá đúng phiên.

| Phần việc | Công nghệ và tệp nên mở |
|---|---|
| Nhận câu hỏi | [ChatBox.tsx](../frontend/src/components/agent/ChatBox.tsx) gọi [api/agent.ts](../frontend/src/api/agent.ts). Hàm `sendChat` dùng `fetch` để đọc phản hồi theo dòng từ `POST /api/v1/agent/chat/stream`. [Endpoint Python](../backend/app/api/v1/endpoints/agent.py) chuyển yêu cầu tới [agent_service.py](../backend/app/services/agent_service.py). |
| Nhớ lượt trước | [memory.py](../backend/app/agent/memory.py) đọc ngữ cảnh theo cuộc trò chuyện. [conversation_repository.py](../backend/app/database/repositories/conversation_repository.py) đọc và ghi lịch sử trong MySQL khi có kết nối. Redis có thể làm bộ nhớ đệm để lấy ngữ cảnh nhanh hơn khi được cấu hình. |
| Học từ lời sửa | [learning.py](../backend/app/agent/learning.py) nhận cách hỏi bạn vừa sửa, kiểm tra kết quả tra cứu và tạo mẫu dùng lại trong chat mới. Đọc [ví dụ](ai_agent.md#học-từ-lời-sửa-trong-chat) rồi xem [kiểm thử](../backend/tests/test_agent_learning.py) để biết cách thay mã và ngày. |
| Đánh giá câu trả lời | [AnswerFeedback.tsx](../frontend/src/components/agent/AnswerFeedback.tsx) hiển thị 👍 và 👎. [conversation_repository.py](../backend/app/database/repositories/conversation_repository.py) lưu lựa chọn vào MySQL. [Airflow](../orchestration/dags/lakehouse_daily.py) chạy [agent_quality.py](../backend/scripts/agent_quality.py) để nhóm phản hồi và kiểm tra hằng ngày. Xem [cách đọc báo cáo](ai_agent.md#phản-hồi-và-kiểm-tra-hằng-ngày). |
| Hiểu ý và chọn công cụ | [agent.py](../backend/app/agent/agent.py) có điểm vào `reply`. [orchestration.py](../backend/app/agent/orchestration.py) điều phối nhánh Gemini. **Function calling** nghĩa là mô hình yêu cầu gọi một hàm có tên và tham số. Python tra [tool_registry.py](../backend/app/agent/tool_registry.py) để thực thi hàm tương ứng trong [tools/](../backend/app/agent/tools/). |
| Tra số liệu hay tra văn bản | Với câu hỏi giá, công cụ lấy dữ liệu có cấu trúc như mã, ngày và giá. Khi câu hỏi cần tài liệu, [retrieval.py](../backend/app/agent/retrieval.py) kết hợp tìm từ khóa bằng SQLite FTS5 với tìm đoạn gần nhau theo véc-tơ bằng sqlite-vec. Đây là phần tìm kiếm kết hợp của **RAG**, tức tra cứu tài liệu liên quan để làm căn cứ cho câu trả lời. |
| Tìm theo nghĩa | [semantic.py](../backend/app/agent/semantic.py) dùng mô hình E5 để biến câu thành dãy số. Hai câu gần nghĩa thường có dãy số gần nhau. [Script cài đặt](../backend/scripts/setup_agent_embeddings.py) tải mô hình về máy một lần. |
| Kiểm tra và diễn đạt | [evidence.py](../backend/app/agent/evidence.py) kiểm tra kết quả công cụ. [review.py](../backend/app/agent/review.py) giới hạn việc thử nguồn khác khi thiếu dữ liệu. [llm_client.py](../backend/app/agent/llm_client.py) gọi Gemini API khi đủ điều kiện. Chế độ `local` của Agent dùng quy tắc và mẫu trả lời trong Python. |
| Đo hiệu quả | [usage.py](../backend/app/agent/usage.py) đếm token từng lượt. [benchmark_agent.py](../backend/scripts/benchmark_agent.py) đo việc chọn công cụ và tìm tài liệu. Xem [hướng dẫn đọc kết quả](ai_agent.md) và [kiểm thử](../backend/tests/test_agent_upgrade.py). |
| Đo chất lượng | [evaluate_agent.py](../backend/scripts/evaluate_agent.py) chạy bộ câu hỏi đánh giá riêng. Có thể đọc tệp này để biết kết quả nào được coi là đạt cho từng trường hợp. |
| Giải nghĩa trong đồ án | [domain.py](../backend/app/agent/domain.py) chứa nội dung giải thích. [finance_guide.py](../backend/app/agent/finance_guide.py) tìm thuật ngữ. [intent.py](../backend/app/agent/intent.py) so câu hỏi với ví dụ gần nghĩa khi chưa rõ chủ đề. |
| Hỏi tiếp sau mô phỏng | Trong [backtest_context.py](../backend/app/agent/backtest_context.py), đọc lần lượt `snapshot` để kiểm tra kết quả, `recent_run` để tìm đúng lượt và `review` để giải thích số liệu. [simulation.py](../backend/app/agent/simulation.py) xử lý yêu cầu thay đổi mã, vốn và chiến lược. |
| Tự kiểm tra | [Kiểm thử nhiều lượt](../backend/tests/test_agent_context_upgrade.py) minh họa cách dùng cơ sở dữ liệu tạm. [audit_agent.py](../backend/scripts/audit_agent.py) chấm [40 câu thử thách](../backend/tests/fixtures/agent_challenge_v1.json) với dữ liệu giả lập. |

<a id="kiem-thu"></a>

## 9. Kiểm thử, vận hành và tài liệu học

| Bạn cần làm gì? | Nơi bắt đầu |
|---|---|
| Xem một tính năng phải xử lý những tình huống nào | [backend/tests/](../backend/tests/) cho Python, [frontend/tests/](../frontend/tests/) cho web. Tìm tên tính năng trong tên tệp, đọc dữ liệu đầu vào rồi xem kết quả mà phép kiểm tra yêu cầu. |
| Biết GitHub tự chạy kiểm tra nào khi mã nguồn thay đổi | [.github/workflows/checks.yml](../.github/workflows/checks.yml). Đây là cấu hình kiểm tra mã. Lịch xử lý dữ liệu của hệ thống chạy trên máy nằm ở [DAG Airflow](../orchestration/dags/lakehouse_daily.py). |
| Học cách đọc hàm, biến và lời gọi giữa các tệp | [Giải thích mã cho người mới](./CODE_EXPLAINED_FOR_BEGINNER.md). Muốn tra một thuật ngữ chứng khoán đang thấy trên màn hình, mở [Hướng dẫn người mới](./HUONG_DAN_NGUOI_MOI.md). |
| Tìm ví dụ để trình bày đồ án | [docs/notebooks/](./notebooks/) có bài thực hành kho dữ liệu. [docs/audits/](./audits/) lưu bằng chứng theo từng đợt kiểm tra. [KHOA_LUAN/](../KHOA_LUAN/) và [powerpoint/](../powerpoint/) chứa tài liệu viết và trình bày. |
| Tra sâu hơn theo công nghệ | [Kho dữ liệu](./lakehouse.md) · [Cơ sở dữ liệu](./database.md) · [Trợ lý AI](./ai_agent.md) · [Bảng công nghệ](./tech_stack_matrix.md) · [Mục lục tài liệu](./README.md) |

Khi tìm mã để sửa, ưu tiên `backend/app/` hoặc `frontend/src/`. Các thư mục như `.venv/` và `node_modules/` chứa thư viện đã cài, còn `frontend/dist/` là kết quả đóng gói giao diện. Nếu muốn đổi cách hiển thị một giá tiền, sửa ở `frontend/src/` để những lần đóng gói sau dùng được thay đổi đó.
