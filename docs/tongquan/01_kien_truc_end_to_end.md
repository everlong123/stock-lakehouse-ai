# 01 — Kiến trúc end-to-end

> **Mục tiêu:** sau khi đọc file này, người mới có thể kể lại một dữ liệu giá đi từ nguồn đến màn hình, phân biệt luồng chuẩn bị dữ liệu với luồng phục vụ người dùng, và trả lời các câu hỏi phản biện về batch, consistency và ranh giới trách nhiệm.
>
> **Trạng thái kiến trúc được mô tả:** batch EOD qua Airflow; Parquet trên MinIO theo các tầng Bronze/Silver/Gold; MySQL lưu metadata và bản ghi nghiệp vụ; FastAPI cung cấp API; React hiển thị kết quả. Kafka, Iceberg, WebSocket streaming và pipeline tin tức trong Lakehouse không thuộc triển khai hiện tại.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Anchor là hệ thống biến dữ liệu giá từ nhiều provider thành dữ liệu có thể **truy vết, làm sạch, kiểm tra và phân tích**. Một DAG Airflow khởi chạy các tác vụ Python theo lịch. Dữ liệu đi qua Bronze → Silver → Gold; các tác vụ dự báo và đánh giá đọc Gold. Kết quả nghiệp vụ như dự báo, lịch sử chạy và hội thoại được lưu trong MySQL. React không đọc trực tiếp kho dữ liệu mà gọi FastAPI.

```text
Chuẩn bị dữ liệu:
provider → Airflow → Python → Bronze → Silver → Gold → ML / quality / backtest
                                                               ↓
                                                   MySQL lưu kết quả nghiệp vụ

Phục vụ người dùng:
trình duyệt → React → FastAPI → service / Gold / MySQL / Agent tool
                                      ↓
                              response hoặc stream → React
```

### Bài toán thực tế

Giả sử người dùng chọn `AAPL`, chọn một ngày và mở biểu đồ. Hệ thống phải trả lời được nhiều câu hỏi hơn “giá là bao nhiêu?”:

1. Đó là ngày lịch hay phiên giao dịch thực sự?
2. Giá đến từ provider nào và được tải trong lần chạy nào?
3. Dữ liệu đã được chuẩn hóa và loại bản ghi lỗi chưa?
4. Biểu đồ đọc Gold hiện hành hay một bản dự báo đã công bố trong MySQL?
5. Nếu pipeline chạy lỗi một mã, dữ liệu của các mã khác có còn phục vụ được không?
6. Nếu người dùng hỏi qua AI Agent, con số đến từ tool nào chứ không phải do mô hình ngôn ngữ tự đoán?

Kiến trúc end-to-end tồn tại để nối các câu hỏi đó thành một đường đi có thể kiểm tra lại, không chỉ để “làm cho trang web hiện ra”.

## 2. Mental model và luồng dữ liệu

### 2.1. Mental model: hai đường ống dùng chung dữ liệu đã công bố

Hãy hình dung hệ thống có hai đường ống:

- **Đường ống chuẩn bị** giống dây chuyền hậu cần: nhận dữ liệu, lưu dấu vết, làm sạch, tạo feature, chạy kiểm tra và công bố kết quả.
- **Đường ống phục vụ** giống quầy tra cứu: nhận câu hỏi, đọc dữ liệu đã chuẩn bị hoặc bản ghi nghiệp vụ, rồi trả kết quả cho người dùng.

Đường ống phục vụ không nên tự ý biến mọi request thành một lần ingest hoặc train model. Việc nặng và việc theo lịch thuộc pipeline; request web chủ yếu đọc kết quả đã lưu hoặc chạy phép tính mà endpoint cho phép.

### 2.2. Sơ đồ end-to-end

```mermaid
flowchart LR
    P["Nguồn giá ngày"] --> D["Airflow DAG lakehouse_daily"]
    D --> E["eod: tác vụ Python"]
    E --> B["Bronze: dữ liệu theo nguồn"]
    B --> S["Silver: chuẩn hóa theo phiên"]
    S --> G["Gold: feature + data_version"]

    G --> F["universe_forecast"]
    G --> W["walk_forward"]
    B --> Q["quality_gate"]
    S --> Q
    G --> Q
    P -. "mẫu đối chiếu" .-> Q

    F --> M["MySQL: predictions / model runs"]
    W --> R["Báo cáo lưu"]
    Q --> R

    M --> A["FastAPI"]
    G --> A
    R --> A
    A --> U["React"]
    A --> T["AI Agent tools"]
```

**Cách đọc sơ đồ:**

1. Provider cấp dữ liệu đầu vào; nó không phải database nội bộ của hệ thống.
2. Airflow quyết định khi nào và theo phụ thuộc nào các tác vụ chạy.
3. Tác vụ EOD ghi và biến đổi dữ liệu qua ba tầng.
4. Các tác vụ sau đọc kết quả EOD theo điều kiện riêng: dự báo và quality gate có thể xét từng mã sau EOD; walk-forward cần EOD thành công.
5. FastAPI là điểm vào của web và cũng là nơi Agent gọi các chức năng backend.
6. React chỉ nhận response rồi hiển thị; nó không thay thế các bước kiểm tra dữ liệu.

### 2.3. Luồng chuẩn bị dữ liệu: bước đọc/ghi

| Bước | Thành phần | Đọc | Ghi hoặc tạo | Ý nghĩa kiểm chứng |
|---|---|---|---|---|
| 1 | Airflow | DAG và lịch | Trạng thái task, log, retry | Biết lần chạy nào và task nào đã thực sự chạy. |
| 2 | Tác vụ EOD | Provider và dữ liệu cần cập nhật | Bronze, Silver, Gold | Tạo dữ liệu nội bộ theo từng tầng. |
| 3 | Bronze | Bản ghi theo nguồn | Parquet Bronze, lineage/manifest liên quan | Có thể hỏi provider đã trả dữ liệu gì. |
| 4 | Silver | Bronze | Bản ghi chuẩn hóa theo phiên | Giảm lỗi kiểu dữ liệu, trùng lặp và OHLC không hợp lệ. |
| 5 | Gold | Silver | Feature, target và phiên bản Gold | Tạo đầu vào có cấu trúc cho phân tích và ML. |
| 6 | Forecast | Gold có version và model đã có | Dự báo/bản công bố trong MySQL | Tách thời điểm công bố khỏi thời điểm chấm điểm. |
| 7 | Quality gate | Bronze, Silver, Gold và mẫu provider | Báo cáo chất lượng | Đánh giá liên tầng và độ mới; không tự động thu hồi dự báo. |
| 8 | Walk-forward | Dữ liệu đủ điều kiện và cửa sổ thời gian | Báo cáo đánh giá | So sánh theo thời gian, không chỉ đo một lần fit trên toàn bộ lịch sử. |

### 2.4. Luồng phục vụ người dùng: bước đọc/ghi

```text
[Người dùng chọn mã/ngày]
          ↓
[React tạo request HTTP]
          ↓
[FastAPI router → endpoint → service]
          ↓
 ┌───────────────────────────────────────────────┐
 │ Đọc Gold: giá, feature, dữ liệu theo phiên     │
 │ Đọc MySQL: prediction, run, conversation      │
 │ Gọi Agent: memory → tool → evidence → reply   │
 └───────────────────────────────────────────────┘
          ↓
[FastAPI trả JSON hoặc stream]
          ↓
[React cập nhật bảng, chart, trạng thái tải/lỗi]
```

Ví dụ một trang tra cứu giá có thể đọc Gold; trang kiểm chứng dự báo cần đọc bản công bố trong MySQL và giá thực tế để đối chiếu; chat cần thêm ngữ cảnh hội thoại và tool phù hợp. Không nên suy ra rằng mọi màn hình đều đọc cùng một nguồn hoặc rằng MySQL chứa toàn bộ giá lịch sử.

### 2.5. Lịch và phụ thuộc của DAG

DAG `lakehouse_daily` có quan hệ phụ thuộc khái quát:

```mermaid
flowchart TD
    E["eod"] -->|all_done| F["universe_forecast"]
    E -->|all_done| Q["quality_gate"]
    E -->|all_success| W["walk_forward"]
```

- `all_done` nghĩa là nhánh sau được xem xét kể cả khi EOD có task thất bại.
- `all_success` chặt hơn: mọi điều kiện upstream phải thành công.
- `AUTO_PREDICT_ENABLED=false` tắt dự báo bên trong EOD; `universe_forecast --no-train` dùng model có sẵn.
- DAG giới hạn tối đa một active run; điều đó không khóa các lệnh ghi thủ công chạy bên ngoài Airflow.
- `parallelism=1` kiểm soát RAM bằng cách giới hạn task tại một thời điểm; đây là quyết định vận hành, không phải tuyên bố rằng hệ thống không thể song song về mặt thuật toán.

Lịch được mô tả là 08:30 và 21:30 UTC từ thứ Hai đến thứ Sáu, tương ứng 15:30 cùng ngày và 04:30 hôm sau ở Việt Nam. Hai mốc này là cơ hội cập nhật sau các phiên khác nhau, không bảo đảm mọi mã đã có nến mới ở cả hai lần.

### 2.6. Ranh giới nhất quán dữ liệu

Gold ghi các phân vùng mới trước khi công bố manifest theo mã. Vì vậy, một phần dữ liệu đã ghi nhưng chưa được tham chiếu có thể tồn tại trong MinIO mà chưa phải phiên bản được đọc. Khi tái hiện một dự báo, cần dùng `data_version` của bản ghi và kiểm tra `model_version`, thay vì chỉ đọc “Gold mới nhất”.

Ranh giới này có ba hệ quả:

1. Có thể tái hiện theo version nếu các file cũ còn được giữ.
2. Không có giao dịch ACID chung giữa MinIO và MySQL.
3. Không có snapshot nguyên tử bao trùm toàn bộ mã trong một lần công bố.

Do đó, “API hoạt động” không đồng nghĩa với “mọi dữ liệu vừa được cập nhật”, và “một mã có Gold hợp lệ” không đồng nghĩa với “toàn bộ universe đã cập nhật thành công”.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Bản đồ theo trách nhiệm

| Trách nhiệm | Vị trí đã đối chiếu | Cần tìm gì |
|---|---|---|
| Khai báo DAG và phụ thuộc | [`orchestration/dags/lakehouse_daily.py`](../orchestration/dags/lakehouse_daily.py) | Task EOD, `universe_forecast`, `quality_gate`, `walk_forward`, lịch và trigger rule. |
| Chạy tên tác vụ | [`backend/scripts/run_scheduled_job.py`](../backend/scripts/run_scheduled_job.py) | Cách nhận job và trả mã kết thúc cho Airflow. |
| Làm mới dữ liệu cuối phiên | [`backend/app/services/auto_refresh.py`](../backend/app/services/auto_refresh.py) | Tìm dữ liệu cần cập nhật, gọi provider và dựng các tầng sau. |
| Chọn provider | [`backend/app/data_sources/factory.py`](../backend/app/data_sources/factory.py), [`multi_source.py`](../backend/app/data_sources/multi_source.py) | Factory chọn provider và failover giữa nhiều nguồn. |
| Ba tầng lakehouse | [`backend/app/lakehouse/bronze.py`](../backend/app/lakehouse/bronze.py), [`silver.py`](../backend/app/lakehouse/silver.py), [`gold.py`](../backend/app/lakehouse/gold.py) | Ranh giới raw, clean và feature. |
| Lưu trữ | [`backend/app/lakehouse/storage_factory.py`](../backend/app/lakehouse/storage_factory.py), [`minio_storage.py`](../backend/app/lakehouse/minio_storage.py), [`local_storage.py`](../backend/app/lakehouse/local_storage.py) | Chọn MinIO hoặc local backend theo cấu hình. |
| Điều phối pipeline | [`backend/app/pipelines/orchestrator.py`](../backend/app/pipelines/orchestrator.py) | Entry point và các bước ingest/transform/build. |
| Dự báo | [`backend/app/services/universe_forecast.py`](../backend/app/services/universe_forecast.py) | Công bố theo mã, điều kiện Gold/model và batch forecast. |
| Chấm dự báo | [`backend/app/services/forecast_scoring.py`](../backend/app/services/forecast_scoring.py) | Đọc giá thực tế và cập nhật kết quả chấm. |
| Đánh giá chiến lược | [`backend/app/backtesting/walk_forward.py`](../backend/app/backtesting/walk_forward.py), [`benchmark.py`](../backend/app/backtesting/benchmark.py) | Cửa sổ train/test và đường cơ sở. |
| Lưu nghiệp vụ | [`backend/app/database/models/`](../backend/app/database/models/), [`repositories/`](../backend/app/database/repositories/) | ORM và thao tác với prediction, run, conversation. |
| API | [`backend/app/main.py`](../backend/app/main.py), [`backend/app/api/v1/router.py`](../backend/app/api/v1/router.py), [`backend/app/api/v1/endpoints/`](../backend/app/api/v1/endpoints/) | App, nhóm route, endpoint và schema/service được gọi. |
| Web | [`frontend/src/App.tsx`](../frontend/src/App.tsx), [`frontend/src/api/`](../frontend/src/api/), [`frontend/src/pages/`](../frontend/src/pages/) | Route, client API, trang và component hiển thị. |
| Agent | [`backend/app/agent/agent.py`](../backend/app/agent/agent.py), [`tool_registry.py`](../backend/app/agent/tool_registry.py), [`tools/`](../backend/app/agent/tools/) | Chọn tool, thực thi tool và trả bằng chứng. |

### 3.2. Pattern cú pháp cần hiểu

#### a. DAG và dependency

Trong DAG, các task được nối bằng toán tử phụ thuộc. Mũi tên không phải là lời gọi hàm tuần tự đơn giản; nó là điều kiện để scheduler quyết định task nào được phép bắt đầu. Khi phản biện, phải hỏi trigger rule là `all_done` hay `all_success`, vì hai điều này tạo hành vi lỗi khác nhau.

#### b. Factory và abstraction

`factory.py` chọn provider theo cấu hình; `storage_factory.py` chọn backend lưu trữ. Ý nghĩa của pattern này là code pipeline gọi một interface chung thay vì biết chi tiết từng provider hoặc MinIO/local. Đổi lại, contract giữa interface và implementation phải được kiểm thử; fallback không có nghĩa là dữ liệu từ các nguồn hoàn toàn tương đương.

#### c. Layer boundary

Bronze, Silver và Gold là boundary dữ liệu, không chỉ là ba tên thư mục:

```text
Bronze:  "nguồn đã trả gì?"
Silver:  "bản ghi nào hợp lệ và thuộc phiên nào?"
Gold:    "dữ liệu nào sẵn cho feature/phân tích/model?"
```

Nếu một hàm vừa lấy HTTP, vừa làm sạch, vừa tính feature, vừa ghi MySQL, nó đang làm mờ boundary và khó truy vết lỗi. Điểm vào thực tế cần được kiểm tra trong code; không được suy ra từ tên module rằng mọi bước luôn được thực thi trong một transaction.

#### d. API router → endpoint → service

Router ghép nhóm địa chỉ; endpoint nhận request và schema; service chứa xử lý ứng dụng; storage/database thực hiện đọc ghi. Đây là đường lần theo chuẩn khi debug:

```text
URL → router → endpoint → schema dependency → service
                                  ├─ Gold/MinIO
                                  └─ MySQL repository
```

#### e. Versioned publication

`data_version` và manifest là cơ chế chỉ ra bản Gold nào được dùng. Một bản ghi forecast có thể cần giữ cả phiên bản model và phiên bản dữ liệu để sau này phân biệt:

```text
cùng symbol + cùng target_session
nhưng data_version hoặc model_version khác
→ có thể là kết quả khác và phải được xem như revision khác
```

### 3.3. Cách lần theo một lỗi “giá cũ trên web”

1. Kiểm tra timestamp và ngày phiên ở response/API, không kết luận từ việc trang tải được.
2. Xác định endpoint FastAPI và service mà endpoint gọi.
3. Kiểm tra service đang đọc Gold version nào hoặc đọc bản ghi MySQL nào.
4. Đối chiếu ngày nến với trạng thái EOD và quality report.
5. Truy ngược Airflow task, log, provider và phiên giao dịch của mã.
6. Nếu là forecast, kiểm tra `data_version`, `model_version`, thời điểm công bố và trạng thái scoring.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao chọn batch EOD thay vì streaming?

Đơn vị phân tích hiện tại là nến ngày; provider cung cấp dữ liệu qua HTTP và hệ thống cần khả năng tải lại một khoảng lịch sử khi nguồn sửa số liệu. Batch EOD vì vậy đủ cho mục tiêu hiện tại và giảm số thành phần vận hành.

**Đánh đổi:**

- Không có giá từng giao dịch trong phiên.
- Có độ trễ giữa phiên đóng, lúc provider phát hành dữ liệu và lúc DAG hoàn tất.
- Hai mốc lịch không xử lý hoàn hảo mọi múi giờ, ngày nghỉ hoặc tài sản 24/7.
- Nếu cần sự kiện liên tục, replay theo offset hoặc nhiều consumer, kiến trúc hiện tại sẽ không còn đủ.

Câu trả lời ngắn:

> “Hệ thống tối ưu cho dữ liệu nến ngày và xử lý lại theo lô, không cam kết realtime tick-by-tick. Batch làm giảm chi phí vận hành; đổi lại là độ trễ và không có streaming semantics.”

### 4.2. Vì sao tách Airflow khỏi logic Python?

Airflow giỏi ở lịch, dependency, retry, log và trạng thái task. Python service/layer giỏi ở gọi provider, biến đổi DataFrame, ghi Parquet, dựng feature và xử lý nghiệp vụ. Tách hai vai trò giúp có thể chạy logic bằng script/test mà không buộc mọi lần chạy phải đi qua scheduler.

**Đánh đổi:** phải quản lý contract giữa DAG và script. Nếu một script đổi tên job, tham số hoặc mã trả về mà DAG không đổi theo, lịch có thể chạy nhưng làm sai việc.

### 4.3. Vì sao chấp nhận xử lý từng mã sau EOD?

Sau khi EOD kết thúc, forecast có thể xét từng mã có Gold hợp lệ, đủ mới và có model. Cách này tăng khả năng phục vụ: một mã lỗi không nhất thiết làm mất kết quả của mọi mã khác.

**Đánh đổi:** các mã có thể đến từ những lần nạp khác nhau; universe không còn là snapshot nguyên tử. Khi báo cáo độ phủ, phải nêu rõ số mã đạt, số mã lỗi và thời điểm/phiên bản tương ứng.

### 4.4. Khi nào kiến trúc này sai hoặc cần đổi?

Kiến trúc hiện tại không phù hợp nếu yêu cầu chuyển thành một trong các dạng sau:

- cần giá tick-by-tick với nhiều consumer;
- cần nhiều writer cập nhật đồng thời và truy vấn nhất quán toàn bảng;
- cần transaction chung giữa trạng thái nghiệp vụ và dữ liệu object;
- cần truy vấn SQL thời điểm trên toàn bộ bảng ở quy mô lớn;
- cần lịch riêng theo từng thị trường/tài sản 24/7 với SLA độ trễ chặt;
- cần cập nhật schema mà không dựng lại Silver/Gold;
- cần bảo đảm snapshot toàn bộ universe tại cùng một thời điểm quan sát.

Khi đó, cần đánh giá lại streaming broker, table format/catalog, orchestration/concurrency và chiến lược snapshot. Không được trả lời rằng chỉ cần tăng số worker là giải quyết được mọi giới hạn.

### 4.5. Những điều không được suy ra từ kiến trúc

- Có MinIO không có nghĩa là mọi file đều tự động version hóa vô hạn.
- Có quality gate không có nghĩa là dự báo sai đã tự bị thu hồi.
- Có Airflow không có nghĩa là không thể có lệnh chạy thủ công đụng lịch.
- Có MySQL không có nghĩa là mọi dữ liệu giá đều nằm trong MySQL.
- Có ML không có nghĩa là mô hình tốt hơn baseline.
- Có AI Agent không có nghĩa là câu trả lời ngôn ngữ là bằng chứng độc lập.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy vận hành

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| Provider trả thiếu hoặc chậm | Gold thiếu phiên mới | Kiểm tra provider, calendar, Bronze và độ mới | “API khỏe không chứng minh provider đã có nến mới; phải kiểm tra phiên và timestamp.” |
| EOD lỗi một mã | Độ phủ không đủ nhưng mã khác vẫn có kết quả | Xem trạng thái từng mã và quality report | “Hệ thống ưu tiên phục vụ từng mã; phải công bố độ phủ, không gọi đó là snapshot toàn universe.” |
| Airflow chạy trùng lệnh thủ công | Hai tiến trình cùng ghi | Xem lịch, launcher và lịch sử run | “`max_active_runs=1` chỉ giới hạn DAG, không phải khóa toàn hệ thống.” |
| Mất điện lúc ghi Gold | Có file chưa được tham chiếu | Kiểm tra manifest và version | “Chỉ đọc bản được manifest công bố; file mồ côi không tự thành dữ liệu hợp lệ.” |
| MinIO và MySQL lệch trạng thái | Forecast có nhưng version Gold không còn | Kiểm tra `data_version`, file giữ lại và record MySQL | “Hai hệ thống không có transaction ACID chung; retention và quy trình đối soát là điều kiện vận hành.” |
| Quality gate cảnh báo | Task thành công nhưng có phần chưa xác minh | Đọc status và chi tiết mẫu | “`warning` là hoàn tất có cảnh báo, không phải bằng chứng mọi mã đều đúng.” |
| Giá đã bị nguồn sửa | Lịch sử/feature thay đổi sau backfill | So sánh Bronze, Silver, Gold và version | “Restatement cần lan truyền lên tầng sau; bản hiện hành không mặc nhiên là dữ liệu biết tại quá khứ.” |
| Web hiển thị cũ | Trang phản hồi 200 nhưng ngày giá cũ | So `checked_at`, ngày nến, run id | “Availability, freshness và correctness là ba thuộc tính khác nhau.” |

### 5.2. Câu hỏi gài thường gặp

**Câu 1 — “Có FastAPI và Airflow cùng chạy, có phải hệ thống đang cập nhật hai lần không?”**

Trả lời: Không mặc nhiên. Launcher đặt `ORCHESTRATOR=airflow`, dừng cron cũ và EOD tắt tự dự báo; tuy nhiên lệnh thủ công ngoài Airflow vẫn có thể cạnh tranh vì `max_active_runs=1` không phải distributed lock.

**Câu 2 — “Nếu quality gate chạy sau forecast, dự báo đã dùng dữ liệu bẩn rồi phải không?”**

Trả lời: Trước khi công bố, mỗi mã vẫn phải qua các điều kiện Gold/version và kiểm tra riêng. Quality gate là kiểm tra tổng thể độc lập, có thể phát hiện sai lệch muộn; hệ thống hiện chưa tự thu hồi dự báo khi gate thất bại.

**Câu 3 — “Tại sao không để React gọi thẳng MinIO?”**

Trả lời: FastAPI giữ ranh giới truy cập, logic nghiệp vụ, kiểm tra tham số và cách kết hợp MySQL với lakehouse. Cho web truy cập object storage trực tiếp sẽ làm lộ cấu trúc lưu trữ và đẩy logic consistency xuống client.

**Câu 4 — “Airflow chạy tuần tự thì dùng làm gì?”**

Trả lời: Giá trị chính là dependency, retry, log, trạng thái và khả năng quan sát; song song dữ liệu trong một task là vấn đề khác. `parallelism=1` là giới hạn RAM hiện tại, không phải định nghĩa của Airflow.

**Câu 5 — “Gold là dữ liệu cuối cùng, vậy tại sao cần Bronze và Silver?”**

Trả lời: Bronze giúp biết nguồn đã gửi gì, Silver giúp biết dữ liệu nào hợp lệ và thuộc phiên nào, Gold phục vụ feature/phân tích. Không có tầng trước, lỗi trong công thức hoặc transform khó dựng lại và khó chứng minh nguồn gốc.

**Câu 6 — “MySQL lưu được nến ngày, vậy MinIO/Parquet là thừa?”**

Trả lời: MySQL có thể đủ ở quy mô nhỏ; lựa chọn hiện tại tách dữ liệu phân tích theo tầng khỏi metadata/nghiệp vụ. Trade-off là thêm vận hành manifest, retention và đối soát giữa hai hệ thống.

**Câu 7 — “Một dự báo trong MySQL là sự thật cuối cùng chứ?”**

Trả lời: Nó là bản ghi nghiệp vụ tại thời điểm công bố, gắn với model/data version và có thể được chấm sau khi phiên đích kết thúc. Phải phân biệt forecast đã công bố với kết quả thực tế và forecast chạy lại.

**Câu 8 — “Web cập nhật trạng thái mỗi vài giây thì có phải realtime không?”**

Trả lời: Không. Trạng thái UI có thể được đọc thường xuyên, nhưng giá nền tảng là nến ngày phụ thuộc phiên đóng và provider; hệ thống không nhận từng giao dịch trong phiên.

**Câu 9 — “Nếu một mã lỗi, tại sao không fail toàn bộ để bảo đảm nhất quán?”**

Trả lời: Đó là trade-off. Hệ thống chọn phục vụ các mã còn đủ điều kiện, nhưng phải báo độ phủ và không tuyên bố một snapshot toàn universe. Nếu nghiệp vụ cần snapshot nguyên tử, thiết kế hiện tại chưa đáp ứng.

**Câu 10 — “Có quality report nghĩa là dữ liệu chắc chắn đúng?”**

Trả lời: Không. Report cho biết các phép kiểm tra, mẫu đối chiếu và trạng thái tại một thời điểm. Nó không loại bỏ mọi lỗi provider, lỗi lịch, lỗi điều chỉnh giá hay lỗi ngoài phạm vi mẫu.

**Câu 11 — “Có AI Agent thì người dùng có thể bỏ qua màn hình/API kiểm chứng không?”**

Trả lời: Không. Agent là lớp hiểu câu hỏi và gọi tool; con số cần được đối chiếu mã, ngày, đơn vị và dữ liệu tool. Câu văn của LLM không phải nguồn sự thật độc lập.

**Câu 12 — “Tại sao không dùng Kafka và Iceberg cho kiến trúc ‘hiện đại’ hơn?”**

Trả lời: Hiện tại dữ liệu là nến ngày theo batch và nhu cầu đọc lại theo version từng mã; thêm chúng sẽ tăng chi phí vận hành. Nhưng nếu có streaming liên tục, nhiều consumer/writer hoặc snapshot nhất quán toàn bảng, cần đánh giá lại lựa chọn này.

## 6. Quiz tự kiểm tra

### Câu 1 — Chọn phát biểu đúng nhất

Luồng chính của dữ liệu giá là:

A. React → MySQL → Airflow → provider → Gold
B. Provider → Airflow/Python → Bronze → Silver → Gold → các tác vụ phân tích
C. MinIO → React → FastAPI → provider
D. AI Agent → Gold → Airflow → MySQL

**Đáp án: B.**

**Giải thích đúng:** Airflow điều phối tác vụ Python lấy dữ liệu; dữ liệu đi qua ba tầng trước khi dùng cho ML, quality hoặc backtest.

**Vì sao các lựa chọn khác sai:** A đảo ngược luồng và gán React/MySQL làm điểm khởi đầu; C bỏ qua backend và thứ tự ingest; D đặt Agent làm nguồn dữ liệu thay vì lớp gọi công cụ.

### Câu 2 — Tình huống

Người dùng thấy trang web trả HTTP thành công nhưng ngày giá mới nhất vẫn là hôm qua. Kết luận nào đúng?

A. FastAPI chắc chắn bị hỏng.
B. Hệ thống chắc chắn realtime nhưng cache sai.
C. API availability không chứng minh freshness; cần kiểm tra provider, phiên giao dịch, EOD và timestamp.
D. React phải tự tải provider trực tiếp.

**Đáp án: C.**

**Giải thích đúng:** Khả năng phản hồi, độ mới và tính đúng là các thuộc tính khác nhau; batch EOD còn phụ thuộc provider đã phát hành nến hay chưa.

**Vì sao các lựa chọn khác sai:** A chỉ suy ra từ một triệu chứng; B gán sai mô hình realtime; D phá vỡ ranh giới backend và kiểm soát truy cập.

### Câu 3 — Airflow có vai trò chính nào?

A. Lưu toàn bộ OHLCV.
B. Thay thế FastAPI.
C. Lập lịch, quản lý phụ thuộc, retry, log và trạng thái task.
D. Tự huấn luyện mọi model mà không gọi Python.

**Đáp án: C.**

**Giải thích đúng:** Logic nghiệp vụ nằm trong script/service/layer; Airflow điều phối chúng.

**Vì sao các lựa chọn khác sai:** A là vai trò của lakehouse; B là vai trò API; D nhầm orchestration với implementation của ML.

### Câu 4 — Vì sao `all_done` và `all_success` quan trọng?

A. Hai điều kiện hoàn toàn giống nhau.
B. `all_done` cho phép downstream được xem xét sau khi upstream kết thúc dù có lỗi; `all_success` yêu cầu upstream thành công.
C. `all_success` luôn chạy nhanh hơn.
D. Chúng quyết định kiểu dữ liệu Parquet.

**Đáp án: B.**

**Giải thích đúng:** Khác biệt này giải thích tại sao forecast/quality có thể tiếp tục xét sau EOD lỗi, còn walk-forward bị chặn khi EOD không thành công.

**Vì sao các lựa chọn khác sai:** A phủ nhận khác biệt dependency; C không phải ý nghĩa của trigger rule; D không liên quan định dạng file.

### Câu 5 — Tình huống mất điện khi ghi Gold

Hành vi an toàn nhất là gì?

A. Đọc mọi file mới nhất theo thời gian sửa.
B. Đọc các phần đã ghi dù chưa có manifest.
C. Chỉ đọc phiên bản được manifest công bố; kiểm tra `data_version` khi tái hiện.
D. Xóa toàn bộ Gold.

**Đáp án: C.**

**Giải thích đúng:** File đã ghi nhưng chưa được công bố có thể là phần chưa hoàn tất; manifest xác định bản được tham chiếu.

**Vì sao các lựa chọn khác sai:** A và B có thể đọc dữ liệu dở dang; D gây mất dữ liệu và không phải cách xử lý sự cố tối thiểu.

### Câu 6 — Tầng nào trả lời câu hỏi “provider đã gửi gì?”

A. Bronze
B. Silver
C. Gold
D. MySQL predictions

**Đáp án: A.**

**Giải thích đúng:** Bronze giữ dữ liệu theo nguồn và hỗ trợ lineage/đối chiếu đầu vào.

**Vì sao các lựa chọn khác sai:** Silver đã chuẩn hóa; Gold đã phục vụ phân tích; predictions là bản ghi dự báo chứ không phải raw input.

### Câu 7 — Tình huống một mã lỗi trong EOD

Theo thiết kế hiện tại, điều gì có thể xảy ra?

A. Mọi mã chắc chắn bị hủy.
B. Mã có Gold hợp lệ, đủ mới và có model vẫn có thể được forecast; độ phủ phải được báo rõ.
C. Mã lỗi được thay bằng dữ liệu giả.
D. React tự gọi provider để bù.

**Đáp án: B.**

**Giải thích đúng:** Hệ thống xét từng mã sau EOD để tăng khả năng phục vụ, chấp nhận universe không phải snapshot nguyên tử.

**Vì sao các lựa chọn khác sai:** A quá mạnh; C vi phạm tính trung thực dữ liệu; D sai ranh giới frontend/backend.

### Câu 8 — Phát biểu nào đúng về MySQL và MinIO?

A. MySQL là bản sao đầy đủ của MinIO.
B. MinIO tự mở transaction ACID với MySQL.
C. MinIO/Parquet phục vụ dữ liệu lakehouse; MySQL phục vụ metadata và bản ghi nghiệp vụ; hai nơi cần cơ chế đối soát.
D. Cả hai đều chỉ là cache.

**Đáp án: C.**

**Giải thích đúng:** Hai hệ thống có mục đích và vòng đời khác nhau; kiến trúc hiện tại không có transaction chung.

**Vì sao các lựa chọn khác sai:** A và B phóng đại consistency; D phủ nhận vai trò lưu trữ lâu dài.

### Câu 9 — Batch EOD có phải realtime không?

A. Có, vì trình duyệt có thể refresh.
B. Có, vì Airflow có hai lịch mỗi ngày.
C. Không; đây là cập nhật theo lô nến ngày, có độ trễ và không nhận từng giao dịch trong phiên.
D. Chỉ realtime khi dùng React.

**Đáp án: C.**

**Giải thích đúng:** Tần suất cập nhật giao diện không thay đổi bản chất nguồn và pipeline.

**Vì sao các lựa chọn khác sai:** Refresh UI không tạo dữ liệu mới; hai lần chạy/ngày vẫn là batch; React không quyết định semantics dữ liệu.

### Câu 10 — Khi debug giá cũ, thứ tự nào hợp lý nhất?

A. Sửa CSS trước.
B. Kiểm tra timestamp/ngày phiên → endpoint/service → Gold hoặc MySQL → Airflow/provider.
C. Xóa database rồi reload.
D. Hỏi Agent xem nó nghĩ gì.

**Đáp án: B.**

**Giải thích đúng:** Đây là đường lần theo từ triệu chứng ở UI về nguồn và run cụ thể, không phá dữ liệu.

**Vì sao các lựa chọn khác sai:** A không tác động nguồn dữ liệu; C là hành động hủy hoại; D không thay thế quan sát hệ thống.

### Câu 11 — Câu nào mô tả đúng AI Agent?

A. Agent là database mới chứa toàn bộ giá.
B. Agent có thể chọn tool backend, lấy kết quả và diễn đạt; câu trả lời vẫn cần kiểm chứng bằng dữ liệu tool.
C. Agent luôn biết giá đúng dù provider lỗi.
D. Agent thay thế quality gate.

**Đáp án: B.**

**Giải thích đúng:** Agent là lớp điều phối ngôn ngữ và công cụ, không phải nguồn sự thật hay hệ thống kiểm tra toàn cục.

**Vì sao các lựa chọn khác sai:** A, C và D đều gán cho Agent trách nhiệm của storage/provider/quality pipeline.

### Câu 12 — Vì sao cần `data_version` khi tái hiện forecast?

A. Để biết màu biểu đồ.
B. Để biết bản Gold nào đã làm đầu vào cho kết quả.
C. Để thay thế ngày giao dịch.
D. Để khóa trình duyệt.

**Đáp án: B.**

**Giải thích đúng:** Gold có thể được dựng lại hoặc thay đổi sau restatement; version giúp liên hệ forecast với dữ liệu đầu vào cụ thể.

**Vì sao các lựa chọn khác sai:** A là presentation; C không thay calendar/session; D không liên quan versioning dữ liệu.

### Câu 13 — Tình huống cần snapshot nguyên tử toàn universe

Một hội đồng yêu cầu mọi mã trong 966 mã phải được đọc từ cùng một snapshot nguyên tử. Đánh giá nào chính xác?

A. Kiến trúc hiện tại đã bảo đảm điều đó nhờ `max_active_runs=1`.
B. Chỉ cần tăng `parallelism`.
C. Kiến trúc hiện tại không bảo đảm snapshot nguyên tử toàn bộ mã; cần đánh giá lại cơ chế table/version/snapshot.
D. React có thể ghép các mã thành snapshot.

**Đáp án: C.**

**Giải thích đúng:** `max_active_runs=1` giới hạn các DAG run, còn publication theo mã và hai hệ thống lưu trữ không tạo transaction toàn universe.

**Vì sao các lựa chọn khác sai:** A nhầm giới hạn scheduler với snapshot dữ liệu; B không giải quyết consistency; D đẩy trách nhiệm dữ liệu xuống client.

### Câu 14 — Khi nào việc thêm Kafka/Iceberg có lý do kỹ thuật rõ ràng hơn?

A. Chỉ vì tên công nghệ hiện đại.
B. Khi có streaming liên tục, nhiều consumer/writer, replay theo vị trí đọc hoặc nhu cầu snapshot/schema evolution ở cấp bảng.
C. Khi muốn đổi màu giao diện.
D. Khi một lần provider trả chậm.

**Đáp án: B.**

**Giải thích đúng:** Đây là các nhu cầu vượt quá batch HTTP và manifest theo mã hiện tại.

**Vì sao các lựa chọn khác sai:** A là cargo cult; C không liên quan data plane; D cần xử lý provider/retry chứ không tự động cần nền tảng mới.

### Câu 15 — Chọn kết luận đúng về quality gate

A. `warning` luôn có nghĩa toàn bộ dữ liệu đúng.
B. Quality gate là một phép kiểm tra độc lập; cần đọc status và chi tiết mẫu, và nó không tự động thu hồi mọi forecast.
C. Quality gate thay thế Bronze/Silver.
D. Nếu quality gate pass thì model chắc chắn sinh lời.

**Đáp án: B.**

**Giải thích đúng:** Gate cung cấp bằng chứng về các kiểm tra tại một thời điểm; status phải được diễn giải cùng phạm vi và mẫu.

**Vì sao các lựa chọn khác sai:** A nhầm warning với proof; C sai ranh giới tầng; D nhầm chất lượng dữ liệu với hiệu quả giao dịch.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Hệ thống có hai luồng. Luồng batch do Airflow điều phối lấy dữ liệu, đi qua Bronze–Silver–Gold, rồi chạy dự báo và kiểm tra. Luồng người dùng bắt đầu ở React, đi qua FastAPI để đọc Gold hoặc các bản ghi MySQL và trả kết quả. Thiết kế này ưu tiên truy vết và tách dữ liệu phân tích khỏi nghiệp vụ, nhưng chấp nhận độ trễ EOD, không có snapshot ACID toàn universe và phải tự quản lý version/đối soát giữa MinIO với MySQL.”
