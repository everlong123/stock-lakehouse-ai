# 04 — Airflow, Machine Learning và đánh giá theo thời gian

> **Mục tiêu:** sau khi đọc file này, người mới có thể phân biệt orchestration với logic ML, đọc dependency của DAG, giải thích quy trình Gold → train → forecast → score, và phản biện về leakage, baseline, walk-forward, snapshot cùng độ tin cậy của metric.
>
> **Trạng thái hiện tại:** DAG `lakehouse_daily` điều phối batch EOD bằng `DockerOperator`. Pipeline ingest và dựng Gold đi qua reconcile/quality/commit snapshot trước khi các nhánh sau commit đọc dữ liệu. ML hiện có Linear Regression, ARIMA và LSTM; training chia train/validation/test theo thứ tự thời gian; forecast đã công bố được chấm sau khi phiên đích có giá thực tế; walk-forward và backtest được đánh giá ngoài mẫu theo các cửa sổ thời gian.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Airflow là **người điều phối**, không phải mô hình và cũng không phải nơi chứa toàn bộ logic pipeline. DAG quyết định lịch, thứ tự, trigger rule, retry, timeout và container chạy job nào. Python đọc Gold, train hoặc nạp model, tạo forecast, lưu metadata/prediction, rồi một bước khác chấm forecast bằng giá thực tế.

```text
Airflow DAG
  → ingest theo nhóm thị trường
  → Silver
  → reconcile → freeze benchmark → Gold candidate
  → quality gate → commit snapshot
  → forecast / global forecast / settle / serving / walk-forward

Gold đã công bố
  → feature + target
  → chronological train/validation/test
  → model registry
  → forecast phiên tương lai
  → MySQL predictions
  → phiên đích xảy ra
  → đọc actual close từ Gold
  → score MAE/error/direction
```

### Bài toán thực tế

Một con số “mô hình dự báo đúng 60%” có thể có nhiều nghĩa khác nhau:

- 60% trên tập test lịch sử đã tách một lần;
- 60% trên các cửa sổ walk-forward ngoài mẫu;
- 60% của những forecast hệ thống thật sự đã công bố trước phiên mở cửa;
- 60% đúng hướng nhưng sai số giá lớn;
- 60% trước phí, trượt giá và chưa so với mua-và-giữ.

Kiến trúc Airflow + ML phải làm rõ **metric được tạo ở đâu, từ dữ liệu nào, tại thời điểm nào và có nhìn thấy tương lai hay không**. Nếu không, kết quả đẹp có thể chỉ là leakage, backtest sai cách hoặc nhầm giữa forecast hồi cứu và forecast production.

## 2. Mental model và luồng dữ liệu

### 2.1. Airflow là scheduler có trạng thái, không phải business logic

Hãy tách hai lớp:

- **Orchestration layer:** DAG, dependency, trigger rule, retry, lịch và container execution.
- **Application/ML layer:** provider, Bronze/Silver/Gold, feature engineering, model fit, prediction, scoring và backtest.

```mermaid
flowchart LR
    A["Airflow scheduler"] --> B["DAG dependency + retry"]
    B --> C["DockerOperator"]
    C --> D["run_scheduled_job.py"]
    D --> E["Python service / layer / ML"]
    E --> F["MinIO: Gold + model artifacts"]
    E --> G["MySQL: run + prediction + evidence"]
```

Airflow biết task có thành công hay thất bại qua process/exit status và log. Nó không tự biết một MAE có hợp lý, một feature có leakage hay một snapshot có đúng nghiệp vụ nếu Python job không kiểm tra điều đó.

### 2.2. Luồng DAG hiện tại

```mermaid
flowchart TD
    I["initialize"] --> VN["ingest_vn"]
    I --> US["ingest_us"]
    I --> INT["ingest_international"]
    I --> CR["ingest_crypto"]
    VN --> S["silver"]
    US --> S
    INT --> S
    CR --> S
    S --> R["reconcile"]
    R --> F["freeze benchmark"]
    F --> G["gold candidate"]
    G --> Q["quality_gate"]
    Q --> C["commit_snapshot"]
    C --> UF["universe_forecast"]
    C --> GF["global_forecast"]
    C --> ST["settle"]
    C --> SV["serving"]
    C --> WF["walk_forward"]
```

**Cách đọc:**

1. `initialize` chuẩn bị batch và các điều kiện cần thiết.
2. Bốn nhóm ingest có thể là nhánh độc lập về mặt DAG, rồi hội tụ vào Silver.
3. `reconcile`, `freeze`, `gold` tạo candidate và xử lý phụ thuộc benchmark.
4. `quality_gate` quyết định candidate có đủ điều kiện tiếp tục không.
5. `commit_snapshot` đổi head/công bố snapshot; các consumer sau đó mới đọc batch đã pin.
6. Forecast, settle, serving và walk-forward là các consumer tách biệt sau commit; một nhánh lỗi không được diễn giải thành mọi nhánh đều thành công.

### 2.3. Lịch, retry và điều kiện chạy

DAG `lakehouse_daily` được khai báo với:

- lịch `30 8,21 * * *`, tức 08:30 và 21:30 UTC;
- `catchup=False`;
- `max_active_runs=1`;
- retry mặc định một lần, delay 10 phút, có exponential backoff và giới hạn delay;
- mỗi job chạy bằng `DockerOperator` trong container backend riêng;
- `ANCHOR_PIN_RUN` được truyền cho các consumer sau commit để chúng đọc đúng batch Airflow.

Đây là các chính sách orchestration, không phải bảo đảm transaction cho mọi writer. `max_active_runs=1` chỉ hạn chế nhiều DAG run đồng thời; một lệnh thủ công ghi ngoài DAG vẫn có thể cạnh tranh nếu không có cơ chế khóa/kiểm soát riêng.

### 2.4. Luồng train một model

```mermaid
sequenceDiagram
    participant T as Trainer
    participant G as GoldLayer
    participant P as Preprocessing
    participant M as Model
    participant E as Evaluator
    participant R as Registry
    participant DB as MySQL

    T->>G: Read symbol Gold + data_version
    G-->>T: Feature frame
    T->>T: Add next-session target
    T->>T: Drop warmup/target NaN
    T->>P: chronological_split
    P-->>T: train / validation / test
    T->>M: fit(train, validate)
    M-->>T: fitted evaluation model
    T->>M: predict(test)
    T->>E: MAE/RMSE/MAPE/directional accuracy
    E-->>T: hold-out metrics
    T->>R: Save model + registry metadata
    T->>DB: Save model run / metrics / version
```

Trong production mode, trainer có thể đánh giá model bằng hold-out trước, sau đó fit model shipped trên toàn bộ lịch sử đến `end_date`; metric vẫn phải giữ nghĩa là metric của evaluation model trên hold-out. Không được lấy metric của model đã học trên toàn bộ dữ liệu rồi gọi đó là out-of-sample.

### 2.5. Split theo thời gian và target phiên sau

`chronological_split` sắp xếp theo `timestamp`, sau đó cắt liên tiếp thành train, validation và test. Nó không shuffle time series.

```text
thời gian tăng dần →
[ train ] [ validation ] [ test ]
```

Target như `target_close_next` được tạo bằng cách dịch giá phiên sau. Điều này tạo nhãn đúng hướng nghiệp vụ nhưng **chưa tự động chứng minh không leakage**. Cần kiểm tra thêm:

- target của hàng cuối train có nhìn sang phiên thuộc test không;
- feature chỉ dùng thông tin có thể biết tại thời điểm dự báo;
- scaler/transform chỉ fit trên train hoặc phạm vi được phép;
- benchmark/macro data có `available_at` phù hợp không;
- model dùng để đánh giá có thực sự chưa thấy hold-out không.

Đặc biệt, `shift(-1)` là cách tạo label, không phải cơ chế split. Hai vấn đề phải được kiểm tra riêng.

### 2.6. Forecast production và forecast hồi cứu

Một model được registry lưu có hai cách được dùng:

- **Forecast tương lai:** dùng Gold hiện tại và tạo một hoặc nhiều phiên tương lai.
- **Forecast hồi cứu/history:** dựng lại điều model sẽ nói trước các phiên đã xảy ra, rồi so với actual của các phiên đó.

History trên chart không nên bị nhầm với forecast đã công bố. Với model evaluation, dự báo hold-out cần được tạo theo thông tin có trước từng phiên, đặc biệt với ARIMA/state update. Forecast production cần ghi target session, reference close, input end, model version, data version và source.

### 2.7. Forecast → settle → score

```mermaid
flowchart LR
    G1["Gold phiên trước"] --> F["Forecast trước target open"]
    F --> L["MySQL predictions"]
    T["Target session xảy ra"] --> G2["Gold actual close"]
    G2 --> S["forecast_scoring"]
    L --> S
    S --> O["actual_close + abs_error + error_pct + direction_correct"]
```

`forecast_scoring.py` chỉ so sánh; nó không train và không tạo lại forecast để làm đẹp kết quả. Nếu Gold chưa có bar đủ điều kiện cho target session, prediction giữ trạng thái chưa score. `NULL` ở outcome nghĩa là “chưa được kiểm chứng”, không phải sai số bằng zero.

Điều này khác với metric hold-out:

| Loại đo | Câu hỏi |
|---|---|
| Hold-out evaluation | Model này làm gì trên đoạn lịch sử giữ lại khi đánh giá? |
| Walk-forward | Hiệu năng thay đổi thế nào qua nhiều cửa sổ train/test liên tiếp? |
| Published forecast scoring | Forecast hệ thống thật sự công bố trước phiên đã đúng đến đâu? |
| Backtest | Quy tắc giao dịch giả lập thay đổi vốn thế nào, sau phí/trượt ra sao? |

### 2.8. Walk-forward và baseline

Walk-forward tạo nhiều cửa sổ lăn theo thời gian:

```text
Cửa sổ 1: [ train 1 ][ test 1 ]
Cửa sổ 2:      [ train 2 ][ test 2 ]
Cửa sổ 3:             [ train 3 ][ test 3 ]
                         → thời gian tiến về tương lai
```

Mỗi cửa sổ cần:

1. train/reference period đủ để indicator warm-up;
2. test period chưa dùng để chọn/fit chiến lược theo cách gây leakage;
3. kết quả strategy và buy-and-hold trên **cùng** test bars;
4. excess return = strategy return − benchmark return;
5. tổng hợp consistency, drawdown, Sharpe, trades và lỗi từng window.

So sánh cùng cửa sổ quan trọng hơn việc đặt hai kết quả ở hai giai đoạn khác nhau rồi trừ chúng. Nếu một window lỗi hoặc thiếu dữ liệu, phải ghi lỗi và không giả vờ đó là zero-return thành công.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Bản đồ Airflow/orchestration

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| DAG EOD | [`orchestration/dags/lakehouse_daily.py`](../orchestration/dags/lakehouse_daily.py) | Lịch, `max_active_runs`, retries, task order, `DockerOperator`, env và `ANCHOR_PIN_RUN`. |
| Chạy job | [`backend/scripts/run_scheduled_job.py`](../backend/scripts/run_scheduled_job.py) | Tên job/stage, exit code và mapping sang service. |
| Batch orchestration | [`backend/app/pipelines/orchestrator.py`](../backend/app/pipelines/orchestrator.py) | Ingest, validate, Silver, Gold và kết quả pipeline. |
| Auto refresh | [`backend/app/services/auto_refresh.py`](../backend/app/services/auto_refresh.py) | Luồng làm mới dữ liệu khi chạy ngoài DAG hoặc theo cấu hình. |
| Snapshot/catalog | [`backend/app/lakehouse/catalog.py`](../backend/app/lakehouse/catalog.py) | Batch, head, member, version và pin đọc. |
| Quality gate | [`backend/app/core/quality_gate.py`](../backend/app/core/quality_gate.py), [`quality_gate_service.py`](../backend/app/services/quality_gate_service.py) | Bảy nhóm kiểm tra, status và bằng chứng. |

### 3.2. Bản đồ forecasting

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Model base/implementation | [`backend/app/forecasting/linear_regression.py`](../backend/app/forecasting/linear_regression.py), [`arima.py`](../backend/app/forecasting/arima.py), [`lstm.py`](../backend/app/forecasting/lstm.py) | Cách fit/predict của từng model. |
| Training orchestrator | [`backend/app/forecasting/trainer.py`](../backend/app/forecasting/trainer.py) | Đọc Gold, target, split, evaluation và full fit. |
| Split | [`backend/app/forecasting/preprocessing.py`](../backend/app/forecasting/preprocessing.py) | `TimeSeriesSplit`, `chronological_split`, không shuffle. |
| Dataset | [`backend/app/forecasting/dataset.py`](../backend/app/forecasting/dataset.py) | Sliding window cho sequence model. |
| Model registry | [`backend/app/forecasting/model_registry.py`](../backend/app/forecasting/model_registry.py) | Save/load artifact và registry record. |
| Inference | [`backend/app/forecasting/predictor.py`](../backend/app/forecasting/predictor.py) | Hold-out history và future forecast. |
| Metric | [`backend/app/forecasting/evaluator.py`](../backend/app/forecasting/evaluator.py) | MAE, RMSE, MAPE, directional accuracy. |
| Feature/target | [`backend/app/features/target_features.py`](../backend/app/features/target_features.py), [`feature_engineering.py`](../backend/app/features/feature_engineering.py) | Cột đầu vào và nhãn phiên sau. |
| Forecast service | [`backend/app/services/forecasting_service.py`](../backend/app/services/forecasting_service.py), [`universe_forecast.py`](../backend/app/services/universe_forecast.py) | Train/predict đơn mã và công bố universe. |
| Scoring | [`backend/app/services/forecast_scoring.py`](../backend/app/services/forecast_scoring.py) | Actual close từ Gold và outcome ledger. |

### 3.3. Bản đồ backtest/walk-forward

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Engine | [`backend/app/backtesting/engine.py`](../backend/app/backtesting/engine.py) | Tín hiệu, event loop và trade. |
| Portfolio/simulator | [`portfolio.py`](../backend/app/backtesting/portfolio.py), [`simulator.py`](../backend/app/backtesting/simulator.py) | Cash, position, phí và trượt. |
| Metrics | [`metrics.py`](../backend/app/backtesting/metrics.py) | Return, Sharpe, drawdown, win rate, profit factor. |
| Strategy | [`strategies/`](../backend/app/backtesting/strategies/) | MA crossover và RSI. |
| Benchmark | [`benchmark.py`](../backend/app/backtesting/benchmark.py) | Buy-and-hold trên cùng cửa sổ. |
| Walk-forward | [`walk_forward.py`](../backend/app/backtesting/walk_forward.py) | Window, paired comparison và aggregate result. |

### 3.4. Pattern cú pháp cần hiểu

#### a. DAG context manager và dependency operator

```python
with DAG(...) as dag:
    initialize = _job("initialize", [...])
    initialize >> ingest_vn >> silver
```

`with DAG` gắn task vào DAG context; `>>` khai báo dependency, không phải gọi hàm ngay tại lúc parse file. Scheduler dùng graph này để quyết định thứ tự chạy. Task thực tế được tạo bởi helper `_job`, rồi chạy command trong container qua `DockerOperator`.

#### b. `trigger_rule`

Task sau upstream có thể dùng `all_success`, `all_done` hoặc rule khác. Đọc graph phải đọc cả trigger rule; chỉ nhìn mũi tên là chưa đủ. `all_done` cho phép downstream được xem xét sau khi upstream kết thúc dù có failure; `all_success` yêu cầu upstream thành công.

#### c. `DockerOperator` và exit status

Airflow không import trực tiếp mọi hàm ML vào scheduler. Nó chạy:

```text
python scripts/run_scheduled_job.py <job-or-stage> ...
```

trong container backend. Process exit code, log và timeout trở thành trạng thái task. Nếu job bắt lỗi rồi trả exit code thành công trong khi dữ liệu hỏng, Airflow sẽ không tự phát hiện; chất lượng phải được biểu diễn bằng logic và status rõ ràng trong job.

#### d. Dataclass cho split/result

`TimeSeriesSplit` chứa `train`, `validation`, `test`. `WalkForwardWindow` chứa mốc train/test và metric từng cửa sổ. Dataclass làm rõ shape nội bộ và tránh truyền các tuple không tên, nhưng không tự kiểm tra leakage hoặc chất lượng dữ liệu.

#### e. `fit` trước `predict`

Model học tham số từ train/validation rồi dự báo test. Với ARIMA, state có thể được cập nhật tuần tự bằng các quan sát được phép; cập nhật state bằng actual tương lai trước thời điểm forecast sẽ biến đánh giá thành leakage. Cần đọc thứ tự gọi `fit`, `extend/update` và `predict` chứ không chỉ nhìn tên class.

#### f. Forecast ledger

Prediction record chứa target session, reference close, predicted close, `model_version`, `data_version`, source và outcome fields. Đây là pattern “ghi trước, chấm sau”: immutable evidence quan trọng hơn việc tính lại một số mới sau khi đã biết actual.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao commit snapshot trước khi chạy consumer?

Nếu forecast, serving và walk-forward cùng đọc dữ liệu đang biến đổi, mỗi nhánh có thể thấy một tập input khác nhau. Candidate → quality gate → commit tạo một ranh giới publication: consumer sau commit đọc batch đã được duyệt/pin.

**Đánh đổi:** phải lưu catalog/head/manifest, checksum và evidence; pipeline phức tạp hơn Parquet ghi thẳng. Nhưng đổi lại, có thể nói rõ consumer đang đọc batch nào và rollback/đối soát có điểm tham chiếu.

Commit snapshot không làm Bronze/Silver và mọi output sau commit trở thành một transaction duy nhất. Nguyên tử được mô tả ở phạm vi danh sách Gold đã duyệt; các nhánh consumer vẫn có vòng đời riêng.

### 4.2. Vì sao `--no-train` trong universe forecast?

Batch công bố nhiều mã cần latency và tính ổn định. `universe_forecast --no-train` dùng model đã có trong registry; train lại được tách thành job/lịch khác, như global retrain.

**Đánh đổi:** thiếu model hoặc model cũ có thể làm giảm coverage; không được điền một model khác vào tên model bị thiếu. Khi báo cáo, phải tách số mã duy nhất, số cặp mã–model và target session.

### 4.3. Vì sao split theo thời gian?

Trong thực tế, model dự báo tương lai từ quá khứ. Shuffle làm các mẫu tương lai có thể lọt vào train, khiến metric quá lạc quan. Chronological split mô phỏng hướng thời gian đúng hơn.

**Đánh đổi:** số mẫu hiệu dụng giảm, các giai đoạn regime khác nhau có thể làm metric dao động, và một split duy nhất vẫn phụ thuộc vào mốc cắt. Vì vậy cần walk-forward và baseline, không chỉ một hold-out.

### 4.4. Vì sao tách hold-out score khỏi published forecast score?

Hold-out kiểm tra một model/evaluation procedure trên lịch sử. Published forecast score kiểm tra bằng chứng hệ thống đã thật sự công bố trước phiên. Hai câu hỏi có mục tiêu khác nhau; gộp chúng sẽ che giấu lỗi pipeline, stale input, timing hoặc selection bias.

**Đánh đổi:** phải duy trì prediction ledger, actual ingestion và job settle; nhưng kết quả production trung thực hơn.

### 4.5. Vì sao cần baseline và paired comparison?

Một model có MAE nhỏ chưa chứng minh có giá trị giao dịch. Price-level error phụ thuộc scale từng mã; directional accuracy bỏ qua biên độ; return strategy chịu phí/trượt. Buy-and-hold trên cùng phiên test tạo mốc dễ hiểu hơn.

Walk-forward nên báo:

- metric model/strategy trên test;
- metric buy-and-hold trên cùng test;
- excess return;
- consistency qua các cửa sổ;
- drawdown, Sharpe và chi phí;
- số window thực sự so sánh được.

**Đánh đổi:** báo cáo dài và khó kể bằng một con số, nhưng tránh kết luận quá mức từ một metric đẹp.

### 4.6. Khi nào Airflow + ML hiện tại không còn phù hợp?

Cần đánh giá lại nếu:

- cần event-level streaming thay vì batch nến ngày;
- số lượng model/feature/experiment cần lineage và feature store chuyên dụng;
- một task vượt giới hạn RAM/thời gian của container đơn;
- cần scheduling theo dependency dữ liệu động ở quy mô lớn;
- cần distributed training hoặc GPU orchestration;
- cần bảo đảm exactly-once giữa object store, model registry và SQL;
- cần online learning hoặc phục vụ latency rất thấp;
- cần đánh giá thống kê chặt hơn thay vì chỉ aggregate metrics.

Không nên chữa mọi vấn đề bằng cách thêm task Airflow. Nếu logic leakage nằm trong feature/trainer, scheduler nhanh hơn không làm kết quả đúng hơn.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| Task chạy trước commit | Consumer thấy candidate chưa được duyệt | Kiểm tra dependency, `ANCHOR_PIN_RUN`, head | “Consumer phải đọc batch đã commit/pin, không đọc file ứng viên tùy tiện.” |
| Một upstream lỗi nhưng downstream vẫn chạy | Forecast/quality có kết quả partial | Đọc trigger rule và per-symbol status | “`all_done` là chủ ý để thu thập bằng chứng/ xét mã đủ điều kiện; coverage phải báo rõ.” |
| `max_active_runs=1` bị hiểu thành global lock | Lệnh thủ công đụng writer | Kiểm tra process ngoài Airflow | “Nó chỉ giới hạn DAG run, không khóa mọi tiến trình ghi.” |
| Tạo target bằng `shift(-1)` rồi tuyên bố hết leakage | Metric cao bất thường | Audit cutoff, split, feature và available_at | “Shift tạo nhãn; leakage phải kiểm tra toàn pipeline theo thời điểm.” |
| Fit scaler/model trên toàn bộ data | Hold-out quá đẹp | Kiểm tra preprocessing fit scope | “Transform học tham số phải nằm trong phạm vi được phép, trước khi chấm hold-out.” |
| Dùng actual tương lai để update state trước predict | ARIMA/history quá tốt | Đọc thứ tự walk-forward update/predict | “Actual chỉ được dùng sau thời điểm forecast tương ứng.” |
| Forecast đã biết actual rồi mới viết lại | Ledger mất bằng chứng ban đầu | So `created_at`, source, revisions và outcome | “Score chỉ điền actual/outcome; không sửa forecast đã công bố để làm đẹp.” |
| Gold thiếu `data_version` | Không tái hiện được model input | Kiểm tra Gold manifest và trainer guard | “Phải rebuild/publish Gold version trước khi train production model.” |
| Model thiếu nhưng ghi dòng thay thế | Coverage giả tạo | Đếm model name thật và registry | “Thiếu model thì thiếu forecast, không gắn nhãn model khác.” |
| Chỉ nhìn MAE/MAPE | Kết luận model sinh lời | So baseline, direction, cost và backtest | “Sai số giá không phải lợi nhuận giao dịch.” |
| Walk-forward test quá ngắn | Chart trống/0 trade hoặc metric bất ổn | Kiểm tra calendar days vs trading bars | “Cấu hình ngày lịch phải đủ số phiên warm-up/test thực tế.” |
| Một window lỗi bị tính là zero | Aggregate bị kéo sai | Xem `failed_windows`, error và windows_compared | “Window lỗi phải tách khỏi window hợp lệ, không biến thành kết quả tốt/xấu giả.” |
| Quality gate pass nhưng forecast sai | Dữ liệu tốt bị nhầm với model tốt | Tách quality status và forecast metric | “Quality gate kiểm tra dữ liệu/publication, không chứng minh model sinh lời.” |
| Retry ghi duplicate | Nhiều record/side effect | Kiểm tra run id/idempotency/unique key | “Retry cần job idempotent và khóa nghiệp vụ; Airflow retry không tự triệt side effect.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “Airflow có trực tiếp huấn luyện model không?”**

Trả lời: Airflow điều phối task và chạy command trong container; Python trainer thực hiện đọc Gold, split, fit, evaluate và lưu artifact. Vì vậy lỗi metric phải debug ở code ML, không chỉ nhìn DAG xanh/đỏ.

**Câu 2 — “Tại sao không train ngay trong task EOD?”**

Trả lời: Tách train khỏi forecast batch giúp giảm thời gian và biến động của EOD; universe forecast dùng model đã có. Đổi lại, model có thể cũ hoặc thiếu và coverage phải được báo.

**Câu 3 — “DAG có một task lỗi thì vì sao vẫn có forecast?”**

Trả lời: Dependency/trigger rule và chính sách per-symbol cho phép xét các mã còn Gold hợp lệ sau EOD; đây là partial success có chủ ý, không phải toàn universe thành công. Walk-forward có điều kiện chặt hơn.

**Câu 4 — “`max_active_runs=1` có chống mọi ghi đồng thời không?”**

Trả lời: Không. Nó giới hạn DAG run đồng thời. Lệnh thủ công hoặc process khác ngoài Airflow vẫn cần lock/contract riêng.

**Câu 5 — “Có `shift(-1)` thì đã tránh look-ahead chưa?”**

Trả lời: Chưa đủ. Shift tạo nhãn phiên sau; phải kiểm tra feature, scaler, benchmark availability, split boundary và thời điểm model được fit/chấm.

**Câu 6 — “Vì sao không shuffle để train/test đại diện đều hơn?”**

Trả lời: Với time series, shuffle có thể đưa tương lai vào train và làm metric lạc quan. Cần tôn trọng thứ tự thời gian; đại diện qua nhiều giai đoạn được xử lý bằng walk-forward.

**Câu 7 — “MAE thấp nghĩa là có thể giao dịch có lãi?”**

Trả lời: Không. MAE là sai số giá; cần so baseline, đúng hướng, chiến lược execution, phí, slippage, drawdown và out-of-sample result.

**Câu 8 — “Forecast đã lưu có được chấm lại bằng giá mới nhất không?”**

Trả lời: Actual phải đọc từ Gold đủ điều kiện của target session. Nếu chưa có actual, giữ unscored; scoring không thay forecast bằng kết quả biết sau đó.

**Câu 9 — “Tại sao cần `data_version` trong forecast?”**

Trả lời: Để biết model đã đọc Gold nào. Nếu Gold bị rebuild/restated, cùng symbol và model vẫn có thể cho kết quả khác.

**Câu 10 — “Walk-forward khác train/test split một lần thế nào?”**

Trả lời: Split một lần phụ thuộc một mốc cắt; walk-forward lặp nhiều cửa sổ, mô phỏng retrain và test tiến theo thời gian, rồi đo độ ổn định.

**Câu 11 — “Tại sao benchmark phải chạy trên cùng test window?”**

Trả lời: Để strategy và buy-and-hold chịu cùng thị trường, cùng phiên và cùng điều kiện; chênh lệch khi đó có ý nghĩa paired hơn.

**Câu 12 — “Nếu quality gate pass thì model có tốt không?”**

Trả lời: Không. Gate đánh giá dữ liệu/publication/consistency; model quality cần hold-out, walk-forward, baseline và scoring riêng.

**Câu 13 — “Retry Airflow có thể làm dự báo bị ghi hai lần không?”**

Trả lời: Có thể nếu job side effect không idempotent. Cần run ID, khóa nghiệp vụ, unique key và logic upsert; retry chỉ là cơ chế chạy lại, không phải dedup toàn cục.

**Câu 14 — “LSTM phức tạp hơn thì chắc chắn tốt hơn Linear Regression?”**

Trả lời: Không. Mô hình phải được so trên cùng split/window, feature, horizon và baseline; complexity không thay thế bằng chứng ngoài mẫu.

**Câu 15 — “Một báo cáo có 102 mã có đại diện cho toàn universe không?”**

Trả lời: Không mặc định. Phải nêu cách lấy mẫu, số nhóm, số mã đủ dữ liệu, cửa sổ và thời điểm chạy; không ngoại suy trực tiếp nếu chưa có thiết kế sampling/độ tin cậy.

## 6. Quiz tự kiểm tra

### Câu 1 — Vai trò đúng nhất của Airflow là gì?

A. Tự thay thế mọi model ML.
B. Lập lịch, quản lý dependency, retry, log và chạy job/container.
C. Lưu toàn bộ OHLCV thay MinIO.
D. Tự chứng minh không leakage.

**Đáp án: B.**

**Giải thích đúng:** Airflow điều phối execution; logic dữ liệu và ML nằm trong Python job/layer.

**Vì sao các lựa chọn khác sai:** A/D là trách nhiệm của code ML/quality và cần kiểm chứng; C là storage layer.

### Câu 2 — Dependency nào bảo đảm consumer chỉ chạy sau snapshot commit?

A. Consumer được viết sau trong cùng file Python.
B. Đường dependency từ ingest/Silver/Gold/quality đến `commit_snapshot`, rồi từ commit đến consumer.
C. React refresh trang.
D. MySQL tự đoán thứ tự DAG.

**Đáp án: B.**

**Giải thích đúng:** Scheduler chỉ hiểu graph dependency và trigger rules; consumer phải phụ thuộc task commit.

**Vì sao các lựa chọn khác sai:** Thứ tự dòng không phải dependency runtime; React/MySQL không thay Airflow scheduler.

### Câu 3 — `max_active_runs=1` bảo đảm điều gì?

A. Không có bất kỳ writer nào trên hệ thống.
B. Không có hơn một DAG run của DAG đó hoạt động đồng thời.
C. Không có retry.
D. Mọi symbol được commit cùng một transaction MySQL.

**Đáp án: B.**

**Giải thích đúng:** Đây là giới hạn concurrency ở cấp DAG run.

**Vì sao các lựa chọn khác sai:** Writer thủ công vẫn có thể chạy; retry vẫn được cấu hình; transaction snapshot là cơ chế khác.

### Câu 4 — `chronological_split` khác random split ở điểm nào?

A. Nó shuffle mạnh hơn.
B. Nó sắp xếp/cắt train-validation-test theo thời gian, không shuffle.
C. Nó không có test set.
D. Nó chỉ dùng cho MySQL.

**Đáp án: B.**

**Giải thích đúng:** Time order mô phỏng việc dự báo tương lai từ quá khứ và giảm leakage do trộn thời gian.

**Vì sao các lựa chọn khác sai:** A ngược lại; C sai vì có ba phần; D là preprocessing ML.

### Câu 5 — Tình huống `shift(-1)` được dùng để tạo `target_close_next`

Kết luận nào đúng?

A. Leakage chắc chắn bằng zero.
B. Shift tạo nhãn phiên sau; vẫn phải kiểm tra split, feature availability và cutoff.
C. Có thể shuffle sau đó mà không ảnh hưởng.
D. Không cần test set.

**Đáp án: B.**

**Giải thích đúng:** Label construction và leakage audit là hai việc khác nhau.

**Vì sao các lựa chọn khác sai:** A/D phóng đại ý nghĩa shift; C bỏ qua time-series dependency.

### Câu 6 — Forecast scoring nên lấy `actual_close` từ đâu?

A. Từ chính `predicted_close`.
B. Từ giá thực tế của target session trong Gold đủ điều kiện.
C. Từ lời giải thích của LLM.
D. Từ giá đầu vào của phiên trước.

**Đáp án: B.**

**Giải thích đúng:** Scoring phải đóng vòng forecast bằng quan sát thật; nếu chưa có bar thì để unscored.

**Vì sao các lựa chọn khác sai:** A là circular; C không phải nguồn dữ liệu; D là reference close, không phải actual target.

### Câu 7 — `NULL` ở `actual_close` có nghĩa gì?

A. Forecast chắc chắn sai zero.
B. Forecast chưa được kiểm chứng vì target session chưa có actual đủ điều kiện.
C. Model dự đoán giá âm.
D. Airflow task luôn thất bại.

**Đáp án: B.**

**Giải thích đúng:** Chưa score phải khác với score có sai số bằng 0 hoặc failure.

**Vì sao các lựa chọn khác sai:** A nhầm missing với zero; C/D không suy ra từ NULL outcome.

### Câu 8 — Vì sao cần giữ model evaluation tách khỏi shipped model?

A. Để làm metric đẹp hơn.
B. Để metric hold-out vẫn đo model chưa thấy hold-out, trong khi shipped model có thể fit toàn bộ lịch sử sau evaluation.
C. Vì registry không lưu model.
D. Vì Airflow không chạy được Python.

**Đáp án: B.**

**Giải thích đúng:** Production fit và honest evaluation có mục tiêu khác nhau nhưng metric phải giữ nghĩa nhất quán.

**Vì sao các lựa chọn khác sai:** A là hành vi sai; C/D trái implementation.

### Câu 9 — Metric nào đo share dự báo đúng hướng?

A. MAE
B. RMSE
C. MAPE
D. Directional accuracy

**Đáp án: D.**

**Giải thích đúng:** Directional accuracy so dấu thay đổi dự báo và thực tế so với previous close.

**Vì sao các lựa chọn khác sai:** MAE/RMSE là sai số theo đơn vị giá; MAPE là sai số phần trăm, không phải hướng.

### Câu 10 — Tình huống model có MAPE thấp nhưng backtest thua buy-and-hold

Kết luận hợp lý là gì?

A. Code chắc chắn sai vì MAPE thấp.
B. MAPE không đủ chứng minh lợi nhuận; cần xem baseline, phí, slippage, execution và cửa sổ ngoài mẫu.
C. Tăng LSTM layers là đủ.
D. Bỏ qua backtest.

**Đáp án: B.**

**Giải thích đúng:** Forecast error và trading return là hai objective khác nhau.

**Vì sao các lựa chọn khác sai:** A không có bằng chứng; C overengineering; D bỏ mất kiểm chứng nghiệp vụ.

### Câu 11 — Walk-forward window đúng gồm gì?

A. Train và test cùng một rows.
B. Train/reference trước, test sau, rồi dịch cửa sổ về tương lai.
C. Chỉ có test không cần train.
D. Random rows ở mỗi vòng.

**Đáp án: B.**

**Giải thích đúng:** Đây là mô phỏng triển khai lặp lại theo thời gian.

**Vì sao các lựa chọn khác sai:** A gây leakage; C không mô phỏng fit; D phá thứ tự thời gian.

### Câu 12 — Vì sao benchmark phải dùng cùng test bars?

A. Để hai kết quả có cùng điều kiện thị trường và paired excess return có nghĩa.
B. Để benchmark luôn thắng.
C. Để không cần tính phí.
D. Để giảm số window bằng cách bỏ test.

**Đáp án: A.**

**Giải thích đúng:** Cùng window làm chênh lệch strategy − benchmark công bằng hơn.

**Vì sao các lựa chọn khác sai:** B là thiên vị; C/D trái mục tiêu so sánh thực nghiệm.

### Câu 13 — Tình huống một window walk-forward lỗi

Cách aggregate nào trung thực hơn?

A. Gán return bằng 0 rồi tính như window thành công.
B. Ghi `failed_windows`/error, tách khỏi `windows_compared` và báo phạm vi còn lại.
C. Xóa window khỏi log.
D. Dùng kết quả window trước thay thế mà không ghi chú.

**Đáp án: B.**

**Giải thích đúng:** Người đọc cần biết coverage và lỗi, không bị đánh lừa bởi zero giả.

**Vì sao các lựa chọn khác sai:** A/C che giấu failure; D làm mất tính audit/reproducibility.

### Câu 14 — `ANCHOR_PIN_RUN` có mục đích gì?

A. Đặt seed ngẫu nhiên cho LSTM.
B. Cho consumer biết batch/run đã được Airflow pin để đọc đúng snapshot.
C. Đổi transaction fee.
D. Chọn màu dashboard.

**Đáp án: B.**

**Giải thích đúng:** Pin run nối consumer sau commit với batch cụ thể.

**Vì sao các lựa chọn khác sai:** Seed/fee/UI là các cấu hình khác, không phải ý nghĩa pin snapshot.

### Câu 15 — Phát biểu nào đúng về quality gate và ML?

A. Quality gate pass chứng minh model sinh lời.
B. Quality gate kiểm tra dữ liệu/publication; ML vẫn cần hold-out, walk-forward, baseline và scoring.
C. Model metric có thể bỏ qua quality gate.
D. Airflow xanh chứng minh không leakage.

**Đáp án: B.**

**Giải thích đúng:** Data quality và predictive/trading performance là các lớp đánh giá khác nhau.

**Vì sao các lựa chọn khác sai:** A/D đánh đồng trạng thái vận hành với chất lượng model; C bỏ qua input validity.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Airflow chỉ điều phối lịch, dependency, retry và container; Python mới thực hiện ingest, Gold, train, forecast và scoring. DAG phải commit snapshot trước khi consumer đọc. ML chia dữ liệu theo thời gian, không shuffle; `shift(-1)` chỉ tạo target chứ chưa đủ chống leakage. Tôi tách hold-out metric, walk-forward, published-forecast scoring và backtest, luôn so baseline cùng cửa sổ vì MAE thấp không tự chứng minh chiến lược có lãi.”
