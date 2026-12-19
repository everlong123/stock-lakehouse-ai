# 03 — Lakehouse, MinIO, Parquet và MySQL

> **Mục tiêu:** sau khi đọc file này, người mới có thể giải thích dữ liệu giá đi qua Bronze → Silver → Gold như thế nào, phân biệt Parquet với MinIO và MySQL, đọc một đường dẫn partition, và trả lời câu hỏi phản biện về lineage, version, ghi đè, consistency và phục hồi.
>
> **Trạng thái hiện tại:** lakehouse chỉ lưu dữ liệu giá theo ba tầng Bronze/Silver/Gold bằng Parquet trên MinIO hoặc filesystem local. MySQL lưu metadata và bản ghi nghiệp vụ như pipeline run, model run, backtest, prediction và hội thoại. Apache Iceberg, Kafka, WebSocket streaming và pipeline tin tức trong Lakehouse không thuộc triển khai hiện tại.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Lakehouse của Anchor là một chuỗi biến đổi dữ liệu dạng bảng:

- **Bronze** giữ dữ liệu giá gần nguồn, kèm schema, nguồn và thông tin nạp.
- **Silver** chuẩn hóa phiên, loại trùng, kiểm tra OHLCV và ghi nhận bản ghi lỗi thay vì âm thầm bỏ chúng.
- **Gold** tạo feature, indicator và target cho phân tích, dashboard, ML và backtest.
- **Parquet** là định dạng file dạng cột.
- **MinIO** là dịch vụ object storage giữ các file đó; local storage là backend thay thế.
- **MySQL** giữ metadata/nghiệp vụ có cấu trúc, không phải bản sao của toàn bộ OHLCV.

```text
provider
   ↓
Bronze Parquet: bản ghi gần nguồn + lineage
   ↓
Silver Parquet: OHLCV sạch + quality
   ↓
Gold Parquet: feature + target + manifest/version
   ├── dashboard / API đọc giá và feature
   ├── ML / backtest đọc dữ liệu phân tích
   └── MySQL giữ run, prediction, model metadata, conversation
```

### Bài toán thực tế

Một bảng giá chỉ hữu ích khi hệ thống có thể trả lời:

1. Dòng này đến từ provider nào và được nạp lúc nào?
2. Bản ghi trùng hoặc OHLC bất hợp lệ đã được xử lý ra sao?
3. Feature được tính từ dữ liệu nào, với version nào?
4. Khi nguồn sửa giá quá khứ, tầng nào cần dựng lại?
5. Nếu MinIO tạm thời không sẵn sàng, backend đang đọc local hay báo lỗi?
6. Một forecast trong MySQL có thể tái hiện từ Gold version nào?

Ba tầng không chỉ là ba thư mục. Chúng là các **ranh giới trách nhiệm** để tách dữ liệu gần nguồn, dữ liệu đã kiểm tra và dữ liệu sẵn cho phân tích.

## 2. Mental model và luồng dữ liệu

### 2.1. Phân biệt bốn khái niệm

Người mới thường gộp bốn thứ sau thành “database”. Chúng khác nhau:

| Khái niệm | Ví dụ trong hệ thống | Câu hỏi nó trả lời |
|---|---|---|
| **Định dạng file** | Apache Parquet | Bảng được mã hóa và lưu dưới dạng file như thế nào? |
| **Object storage** | MinIO | File được đặt ở đâu, đọc/ghi qua interface nào? |
| **Lakehouse layer** | Bronze/Silver/Gold | File đang ở giai đoạn chất lượng/nghiệp vụ nào? |
| **Relational database** | MySQL | Metadata/bản ghi có quan hệ nào, cần truy vấn và cập nhật ra sao? |

Ví dụ: `stock-gold` là bucket MinIO; bên trong có các object Parquet; các object được tổ chức theo quy ước partition của Gold; MySQL có thể lưu `data_version` của một prediction, nhưng không chứa toàn bộ rows Gold.

### 2.2. Sơ đồ medallion architecture

```mermaid
flowchart LR
    P["Provider: OHLCV"] --> L["BronzeLayer"]
    L --> B["stock-bronze\nParquet + lineage"]
    B --> S["SilverLayer.transform"]
    S --> V["Silver\nOHLCV chuẩn hóa + quality"]
    V --> G["GoldLayer.transform"]
    G --> F["stock-gold\nfeatures + targets"]
    F --> A["API / dashboard / ML / backtest"]

    B -. "source versions" .-> S
    V -. "silver inputs" .-> G
    G --> M["manifest + data_version"]
    M --> SQL["MySQL predictions / runs"]
```

**Cách đọc sơ đồ:**

1. Provider trả bảng đầu vào; pipeline không coi response đó là dữ liệu phân tích ngay.
2. Bronze giữ bằng chứng đầu vào và áp dụng schema/kiểm tra đầu vào.
3. Silver biến Bronze thành OHLCV hợp lệ hơn theo phiên và lưu quality report.
4. Gold gọi feature engineering để tạo các cột dùng cho phân tích và model.
5. Gold publish manifest/version để biết partition nào thuộc bản được công bố.
6. MySQL lưu record nghiệp vụ tham chiếu version, nhưng object storage vẫn là nơi giữ dữ liệu Gold.

### 2.3. Quy ước partition kiểu Hive

Một object có thể có đường dẫn:

```text
symbol=AAPL/year=2026/month=09/part-001.parquet
```

Ý nghĩa:

```text
symbol=AAPL   → mã dữ liệu
year=2026     → năm của timestamp
month=09      → tháng của timestamp
part-001      → file dữ liệu trong partition
```

`parquet_manager.py` xây đường dẫn từ `symbol` và `timestamp`, thêm cột `year`/`month`, rồi tách DataFrame thành các nhóm. Dấu `/` sau prefix symbol rất quan trọng: `symbol=M/` không được phép khớp nhầm `symbol=MA/`, `symbol=MCD/` hoặc `symbol=META/`.

Partition không phải table index hoàn chỉnh. Nó là quy ước giúp list/read có mục tiêu. Muốn biết dữ liệu nào thực sự hợp lệ, vẫn phải đọc schema, quality metadata và logic layer.

### 2.4. Luồng Bronze: đọc/ghi

| Bước | Hoạt động | Kết quả |
|---|---|---|
| 1 | Nhận DataFrame từ provider | OHLCV gần nguồn |
| 2 | `land(...)` ghi bản response gốc vào `_landing/{run_id}` | Bằng chứng response nhận được, kể cả khi validation sau đó thất bại |
| 3 | `validate_schema(...)` kiểm tra cột bắt buộc và ép kiểu | Schema Bronze với symbol/timestamp/giá/volume/source/ingestion time |
| 4 | Dedupe và các kiểm tra plausibility | Bản ghi hợp lệ hơn, có thống kê loại/giữ |
| 5 | `split_by_partition(...)` | Nhóm theo symbol/year/month |
| 6 | `StorageBackend.write_parquet(...)` và metadata JSON | Object Parquet + lineage/manifest/metadata |

Bronze thường được mô tả là append-only để giữ lịch sử nhận dữ liệu, nhưng cần nói chính xác trong phản biện: append-only không có nghĩa mọi giá trị của mọi partition luôn bất biến vĩnh viễn. Khi provider restate giá quá khứ hoặc pipeline merge dữ liệu hiện hành, bản đọc hiện tại có thể thay đổi; lineage ghi provenance không tự khôi phục giá trị cũ đã bị ghi đè.

### 2.5. Luồng Silver: đọc/ghi

Silver nhận Bronze và áp dụng các quy tắc đã công bố:

- `high >= open` và `high >= close`;
- `low <= open` và `low <= close`;
- `high >= low`;
- `volume >= 0`;
- business key là `(symbol, timestamp)`;
- timestamp được chuẩn hóa về UTC;
- bản ghi lỗi được log/count và ghi dưới `_errors/`, không silent drop.

Sau transform, Silver ghi các partition từ `changed_since` trở đi nếu biết mốc thay đổi. Nó ghi `_quality.json` cùng manifest để lần đọc sau biết generation/version. Khi dữ liệu thay đổi, cache frame của symbol phải được invalidate; nếu không, API có thể đọc bản cũ trong memory dù object đã đổi.

Một chi tiết quan trọng: đọc theo cửa sổ không được cache như toàn bộ history dưới cùng một key. Nếu lưu một frame sáu tháng vào cache mang danh nghĩa “toàn bộ symbol”, lần đọc sau có thể tưởng mã chỉ có sáu tháng dữ liệu.

### 2.6. Luồng Gold: đọc/ghi và công bố

Gold dùng Silver để tạo:

- return, log return, price/volume change;
- SMA, EMA, RSI, MACD, Bollinger và các chỉ báo khác;
- volatility, ATR, ADX, supertrend, volume features;
- lag features và macro/regime features;
- target phiên sau như `target_close_next`, `target_return_next`, `target_direction_next`.

Gold ghi partition và manifest theo version. Luồng khái quát:

```text
GoldLayer.transform(silver_frame)
        ↓
feature DataFrame + input_ranges + silver_inputs
        ↓
chia partition
        ↓
ghi object version trước
        ↓
ghi _manifests/{version}/{symbol}.json
        ↓
ghi _published.json / _committed/{version}/{symbol}.json
        ↓
data_version được dùng khi đọc lại
```

Khi có managed snapshot, Gold có thể yêu cầu candidate phải được approve trước khi publish. Đây là cơ chế bảo vệ phạm vi snapshot, không phải transaction ACID thay thế cho MySQL.

### 2.7. Đọc theo cửa sổ và đọc partition mới nhất

Một symbol mười năm có khoảng nhiều partition theo tháng. Nếu request chỉ cần sáu tháng, `read_prefix_window` và `filter_keys_by_window` giữ lại các partition có tháng giao với cửa sổ. Key không nhận diện được `year/month` được giữ lại thay vì bỏ âm thầm, vì không chắc nó không chứa dữ liệu cần thiết.

Nếu chỉ cần giá mới nhất, `read_newest_partition` đọc tối đa hai partition mới nhất:

- partition mới nhất có thể chỉ chứa một phiên đầu tháng;
- cần partition trước đó để tính thay đổi so với giá đóng cửa phiên trước;
- đọc hai partition giúp tránh báo `0.00%` sai ở ranh giới tháng.

Đây là tối ưu đọc có cùng kết quả nghiệp vụ, không phải một nguồn dữ liệu khác.

### 2.8. Storage abstraction: MinIO và local

```mermaid
flowchart TD
    C["Bronze/Silver/Gold/API"] --> F["get_storage_backend()"]
    F -->|STORAGE_BACKEND=minio\nhealthy| M["MinioStorageBackend"]
    F -->|STORAGE_BACKEND=local\nhoặc MinIO không khả dụng| L["LocalStorageBackend"]
    M --> MB["MinIO buckets\nstock-bronze/silver/gold"]
    L --> FS["backend/data/\nbronze/silver/gold"]
```

`StorageBackend` định nghĩa interface chung cho write/read Parquet, list object, JSON metadata, count và health. Factory cache backend đã chọn trong process; `refresh=True` dùng khi cần probe lại. Khi cấu hình MinIO nhưng MinIO không khỏe, factory có thể retry rồi fallback local trong các trường hợp được phép. Riêng managed snapshot có thể yêu cầu MinIO và báo lỗi thay vì dùng local để tránh kết quả biến mất khi worker/container kết thúc.

**Cảnh báo phản biện:** fallback local không tự động có nghĩa hệ thống vẫn nhất quán. Local path có thể là filesystem khác với container/worker, dữ liệu có thể không được chia sẻ hoặc không được giữ lâu dài. Phải kiểm tra cấu hình và nơi chạy thực tế.

### 2.9. MySQL nằm ở đâu trong luồng?

```text
Lakehouse object data:
  Bronze/Silver/Gold rows → MinIO + Parquet

Application metadata:
  pipeline_runs
  model_runs
  backtest_runs
  predictions
  agent_conversations
  users
       ↓
  MySQL / SQLAlchemy repositories
```

`predictions` là ví dụ rõ nhất: một row có symbol, model, target session, predicted/actual close, scoring fields, `model_version`, `data_version`, source layer và thời điểm. Gold vẫn là nơi đọc dữ liệu thực tế/feature; MySQL giữ sổ nghiệp vụ để tra cứu, chấm điểm và tái hiện liên kết.

`pipeline_runs` ghi pipeline name, symbol, status, thời gian, số records, error count và message. Nó mô tả lần chạy; nó không thay thế toàn bộ dữ liệu rows trong Bronze/Silver/Gold.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Bản đồ lakehouse

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Interface storage | [`backend/app/lakehouse/storage_base.py`](../backend/app/lakehouse/storage_base.py) | `StorageBackend`, `write_parquet`, `read_prefix_window`, `read_newest_partition`, JSON/health. |
| Chọn backend | [`storage_factory.py`](../backend/app/lakehouse/storage_factory.py) | `get_storage_backend`, cache backend, retry MinIO và fallback. |
| MinIO | [`minio_storage.py`](../backend/app/lakehouse/minio_storage.py) | Mapping layer → bucket, list/read/write object. |
| Local | [`local_storage.py`](../backend/app/lakehouse/local_storage.py) | Mapping layer → `backend/data/...`. |
| Partition | [`parquet_manager.py`](../backend/app/lakehouse/parquet_manager.py) | `partition_relative_path`, `split_by_partition`, `filter_keys_by_window`, `partitions_from`. |
| Bronze | [`bronze.py`](../backend/app/lakehouse/bronze.py) | `BRONZE_SCHEMA`, `validate_schema`, `land`, `append`, lineage/dedupe. |
| Silver | [`silver.py`](../backend/app/lakehouse/silver.py) | `transform`, `write`, `read_window`, quality report, cache invalidation. |
| Gold | [`gold.py`](../backend/app/lakehouse/gold.py) | `transform`, feature build, manifest, published version và read version. |
| Feature engineering | [`backend/app/features/feature_engineering.py`](../backend/app/features/feature_engineering.py) | Tạo cột Gold từ Silver. |
| Pipeline | [`backend/app/pipelines/orchestrator.py`](../backend/app/pipelines/orchestrator.py) | Entry point ingest → validate → Silver → Gold. |

### 3.2. Bản đồ MySQL

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Base/session | [`backend/app/database/base.py`](../backend/app/database/base.py), [`session.py`](../backend/app/database/session.py) | SQLAlchemy base và database session. |
| Pipeline metadata | [`models/pipeline_run.py`](../backend/app/database/models/pipeline_run.py) | Record trạng thái một lần chạy. |
| Prediction ledger | [`models/prediction.py`](../backend/app/database/models/prediction.py) | Forecast, actual, score và data/model version. |
| Các model khác | [`backend/app/database/models/`](../backend/app/database/models/) | User, model run, backtest, agent conversation. |
| CRUD nghiệp vụ | [`backend/app/database/repositories/`](../backend/app/database/repositories/) | Cách service đọc/ghi record. |
| Migration | [`backend/alembic/versions/`](../backend/alembic/versions/) | Thay đổi schema MySQL theo version. |

### 3.3. Pattern cú pháp cần hiểu

#### a. Abstract base class

```python
class StorageBackend(ABC):
    @abstractmethod
    def write_parquet(self, layer: str, relative_path: str, frame: pd.DataFrame) -> str:
        ...
```

`ABC` và `@abstractmethod` tạo contract: local và MinIO phải cung cấp cùng thao tác cơ bản. Code layer phụ thuộc interface thay vì phụ thuộc SDK MinIO hoặc `Path` trực tiếp.

#### b. Factory

```python
backend = get_storage_backend()
```

Factory ẩn việc chọn implementation. Cần đọc config, health check, retry và cache để biết lời gọi này có thể trả MinIO hay local. Tên hàm đơn giản không có nghĩa hành vi đơn giản.

#### c. DataFrame → Parquet bytes

`dataframe_to_parquet_bytes` dùng `BytesIO` và `to_parquet(..., engine="pyarrow", index=False)`. `index=False` tránh biến index Pandas thành một cột dữ liệu ngoài ý muốn. Ngược lại, `parquet_bytes_to_dataframe` khôi phục bytes thành DataFrame.

#### d. Groupby partition

`split_by_partition(frame)` thêm `year/month`, group theo `symbol/year/month`, rồi trả mapping:

```text
relative_path → DataFrame của partition đó
```

Mapping này cho phép layer chỉ ghi các partition cần thiết thay vì ghi một file toàn lịch sử.

#### e. Manifest và data version

Manifest là JSON metadata mô tả version và mapping partition → object path. Nó không phải bản thân dữ liệu. Khi đọc version, code dùng manifest để chọn đúng object; khi manifest chưa publish, object đã ghi chưa nên được xem là bản hiện hành.

#### f. SQLAlchemy mapped model

```python
class Prediction(Base):
    __tablename__ = "predictions"
    data_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
```

Class model mô tả bảng/cột MySQL. Nó không biến Parquet thành cột MySQL và không tự tạo transaction giữa MySQL với MinIO. Repository/service mới quyết định lúc nào đọc/ghi model.

### 3.4. Đọc đúng đường dẫn khi debug

```text
MinIO bucket: stock-gold
Object key:   symbol=AAPL/year=2026/month=09/part-001.parquet
Metadata:     symbol=AAPL/_published.json
Manifest:     _manifests/{version}/AAPL.json
MySQL row:    predictions.data_version = {version}
```

Cần phân biệt bucket với object key và manifest với row nghiệp vụ. “File tồn tại” chưa đủ; phải biết file có nằm trong version được publish không.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao dùng ba tầng?

Tách tầng giúp trả lời ba loại câu hỏi khác nhau:

- **Bronze:** nguồn đã gửi gì?
- **Silver:** bản ghi nào hợp lệ, trùng hay thuộc phiên nào?
- **Gold:** dữ liệu nào sẵn cho indicator, feature, ML và dashboard?

Nếu công thức Gold sai, có thể dựng lại từ Silver thay vì tải lại provider. Nếu Silver sai, có thể xem Bronze/lineage để điều tra. Đây là lợi ích truy vết và khả năng rebuild, không phải cam kết rằng mọi dữ liệu lịch sử luôn bất biến.

**Đánh đổi:** thêm storage, thêm bước, thêm metadata, thêm thời gian list/read và phải quản lý consistency giữa layer. Với dữ liệu nhỏ, một bảng MySQL duy nhất có thể đơn giản hơn.

### 4.2. Vì sao Parquet trên MinIO?

Parquet phù hợp bảng phân tích vì lưu dạng cột và có thể đọc partition/cột cần thiết. MinIO cung cấp object storage S3-compatible để tách dữ liệu file khỏi process backend và giữ bucket theo layer. Local backend giúp phát triển không cần Docker hoặc MinIO.

**Đánh đổi:** Parquet trực tiếp không tự cung cấp catalog/table transaction, concurrent writer semantics hay time travel đầy đủ. MinIO cũng không tự tạo transaction chung với MySQL. Hệ thống phải tự quản lý path, manifest, retention và kiểm tra partial write.

### 4.3. Vì sao không dùng MySQL duy nhất?

MySQL có thể lưu OHLCV ở quy mô prototype, nhưng thiết kế hiện tại tách:

- dữ liệu chuỗi/feature dạng file và có thể rebuild theo layer;
- record nghiệp vụ cần index, relation, update và truy vấn rõ như predictions/runs/conversations.

Lựa chọn không dựa trên mệnh đề “MySQL không lưu được dữ liệu lớn”. Mệnh đề chính xác là “hai nhóm dữ liệu có vòng đời và access pattern khác nhau”.

**Đánh đổi:** ứng dụng phải nối hai hệ thống. Một prediction có thể tồn tại trong MySQL trong khi object version nó tham chiếu đã bị retention hoặc không còn truy cập được. Đây là rủi ro vận hành phải đo và kiểm soát.

### 4.4. Vì sao đọc theo cửa sổ và ghi từ `changed_since`?

Nếu chỉ cần một năm, không cần tải toàn bộ nhiều năm. Nếu một bar mới chỉ ảnh hưởng phần cuối của chuỗi và feature đều nhìn về quá khứ, không cần ghi lại mọi partition cũ. `partitions_from` giảm I/O và latency.

**Đánh đổi:** tối ưu chỉ đúng khi giả định causal/incremental còn đúng. Nếu một thay đổi lịch sử, corporate action, công thức feature hoặc target làm ảnh hưởng các phiên trước, mốc `changed_since` phải lùi đủ xa hoặc phải full rebuild. Tối ưu sai sẽ tạo dữ liệu “có vẻ mới” nhưng feature cũ không đồng nhất.

### 4.5. Khi nào kiến trúc này không còn phù hợp?

Cần đánh giá table format/catalog hoặc kiến trúc lưu trữ khác khi:

- nhiều process ghi đồng thời vào cùng bảng/partition;
- cần snapshot nhất quán toàn bảng hoặc toàn universe;
- cần time travel đáng tin cậy theo timestamp;
- cần schema evolution không viết lại Silver/Gold;
- cần query SQL liên bảng lớn qua nhiều engine;
- cần retention/version lifecycle tự động và audit mạnh;
- kích thước/độ trễ vượt khả năng Pandas in-process;
- cần streaming event, replay và nhiều consumer.

Iceberg có thể hữu ích trong các trường hợp đó, nhưng “hiện đại hơn” tự nó không phải lý do đủ để thêm container/catalog.

### 4.6. Vì sao không bật Spark mặc định?

Tài liệu hiện tại xác nhận engine transform mặc định là Pandas in-process; Spark có abstraction và có thể bật khi cấu hình cho phép nhưng không phải đường chạy mặc định. Với quy mô hiện tại, giữ hạ tầng đơn giản giảm chi phí vận hành.

**Đánh đổi:** Pandas giới hạn bởi RAM/process và không cung cấp scale-out tự nhiên. Nếu dữ liệu vượt khả năng một máy hoặc cần phân phối computation, cần benchmark và thiết kế lại thay vì chỉ bật một flag.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| Provider sửa giá quá khứ | Silver/Gold hiện tại thay đổi | So Bronze hiện tại, changed range, manifest và feature sau đó | “Restatement có thể lan truyền; lineage không tự khôi phục giá trị cũ.” |
| File Parquet đã ghi nhưng manifest chưa publish | Có object mồ côi | Đọc manifest/published pointer, không chỉ list file | “Chỉ version được công bố mới là input hợp lệ.” |
| MinIO chết, factory fallback local | Dữ liệu đọc khác hoặc mất khi container kết thúc | Kiểm tra `backend_name`, config, health và filesystem | “Fallback là khả năng chạy, không phải bảo đảm shared persistence/consistency.” |
| Cache chưa invalidate | API trả rows cũ sau write | So generation/manifest và cache state | “Object mới không tự làm cache memory mới; write phải invalidate.” |
| Prefix khớp nhầm symbol | Một mã có rows của mã khác | Kiểm tra trailing slash ở prefix | “Boundary object key sai có thể trộn dữ liệu; prefix phải kết thúc bằng `/`.” |
| Đọc cửa sổ bỏ nhầm file | Thiếu rows ở tháng biên | Kiểm tra overlap month và key không nhận dạng được | “Giữ cả hai tháng biên và key không parse được để tránh silent data loss.” |
| Incremental rebuild quá ngắn | Feature/target lịch sử lệch | So full rebuild với incremental | “Chỉ tối ưu khi dependency causal và changed_since đủ sớm.” |
| MySQL có prediction, Gold không còn | Không tái hiện được forecast | Kiểm tra `data_version`, retention và object path | “Record nghiệp vụ và artifact phải có chính sách retention/đối soát chung.” |
| Silver drop lỗi không có bằng chứng | Số rows giảm không giải thích được | Đọc `_errors/`, quality report và counts | “Invalid rows phải được count/log/report, không silent drop.” |
| Nhầm bucket với table | Query/list sai nơi | Kiểm tra bucket, object key, manifest | “MinIO object path không phải bảng SQL.” |
| Chạy nhiều writer | Manifest/partition bị cạnh tranh | Xem concurrency, run id và commit policy | “Parquet trực tiếp không tự cho transaction table; cần điều phối writer.” |
| Schema Gold thêm cột | Reader cũ/feature cũ hỏng | Kiểm tra migration/rebuild và contract | “Hiện tại schema evolution có thể cần dựng lại Silver/Gold.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “Bronze append-only có nghĩa dữ liệu không bao giờ thay đổi?”**

Trả lời: Không nên nói tuyệt đối. Bronze giữ bằng chứng gần nguồn và tránh xóa âm thầm, nhưng provider có thể restate quá khứ và bản hiện hành có thể được merge/cập nhật. Lineage ghi nguồn/thời điểm, không tự cung cấp time travel.

**Câu 2 — “Có `_lineage.json` thì tái hiện đúng thí nghiệm cũ được không?”**

Trả lời: Chưa chắc. Lineage cho provenance; nếu giá trị cũ đã bị ghi đè thì cần snapshot input, code version và config tương ứng để tái hiện chính xác.

**Câu 3 — “Parquet có phải database không?”**

Trả lời: Không. Parquet là định dạng file; MinIO là nơi giữ object; logic partition/manifest/layer mới tạo nên cách quản lý dataset hiện tại.

**Câu 4 — “Fallback local nghĩa là hệ thống không bị ảnh hưởng khi MinIO chết?”**

Trả lời: Chỉ có thể tiếp tục đọc/ghi local trong điều kiện được phép. Worker khác có thể không thấy cùng filesystem, dữ liệu có thể không bền vững, và managed snapshot có thể yêu cầu MinIO thay vì fallback.

**Câu 5 — “Tại sao đọc giá mới nhất cần hai partition?”**

Trả lời: Vì cần giá đóng cửa phiên trước để tính change; partition mới nhất ở ngày đầu tháng có thể chỉ chứa một bar.

**Câu 6 — “Tại sao không đọc toàn bộ lịch sử rồi lọc bằng Pandas?”**

Trả lời: Có thể đúng nhưng tốn I/O theo toàn bộ history. Đọc theo window giảm số partition tải xuống; nếu cache đã có full history thì có thể cắt trong memory.

**Câu 7 — “MySQL có thể lưu toàn bộ OHLCV, vậy lakehouse có thừa không?”**

Trả lời: Có thể làm ở quy mô nhỏ. Lý do tách là access pattern và vòng đời: Parquet/MinIO phục vụ dữ liệu phân tích theo tầng; MySQL phục vụ record nghiệp vụ. Trade-off là thêm consistency/retention cần quản lý.

**Câu 8 — “Gold là tầng cuối, sao còn cần manifest?”**

Trả lời: Tên tầng không chỉ ra chính xác version. Manifest ánh xạ version với các partition được publish, giúp reader không chọn nhầm file đã ghi nhưng chưa commit.

**Câu 9 — “Manifest có phải transaction ACID không?”**

Trả lời: Không. Manifest là cơ chế publication/version do ứng dụng quản lý; nó không tạo transaction nguyên tử chung giữa các object hoặc giữa MinIO với MySQL.

**Câu 10 — “Quality report chứng minh mọi dòng đúng chưa?”**

Trả lời: Chưa. Nó chứng minh các phép kiểm tra và counts trong phạm vi/lúc chạy đó. Provider restatement, lỗi ngoài mẫu, lịch thị trường hoặc lỗi logic vẫn cần được xem xét.

**Câu 11 — “Thêm một cột Gold có cần migration MySQL không?”**

Trả lời: Không nhất thiết nếu cột chỉ thuộc Parquet, nhưng reader/feature contract và Silver/Gold rebuild phải tương thích. Nếu metadata nghiệp vụ cũng đổi thì MySQL cần Alembic migration riêng.

**Câu 12 — “Tại sao không bật Spark để hệ thống luôn sẵn sàng scale?”**

Trả lời: Scale phải dựa trên benchmark và nhu cầu thật. Với quy mô hiện tại, Pandas in-process giữ hạ tầng đơn giản; bật Spark thêm JVM và vận hành nhưng không tự chứng minh nhanh hơn.

## 6. Quiz tự kiểm tra

### Câu 1 — Thành phần nào là định dạng file?

A. MinIO
B. MySQL
C. Parquet
D. Airflow

**Đáp án: C.**

**Giải thích đúng:** Parquet mã hóa bảng theo định dạng file dạng cột; MinIO là object storage, MySQL là relational database, Airflow là orchestrator.

**Vì sao các lựa chọn khác sai:** A là nơi giữ object; B lưu metadata/nghiệp vụ; D lập lịch và theo dõi task.

### Câu 2 — Tầng nào trả lời “provider đã gửi gì?”

A. Bronze
B. Silver
C. Gold
D. `predictions` trong MySQL

**Đáp án: A.**

**Giải thích đúng:** Bronze giữ dữ liệu gần nguồn cùng source/ingestion metadata và landing evidence.

**Vì sao các lựa chọn khác sai:** Silver đã transform; Gold đã tạo feature/target; predictions là forecast ledger.

### Câu 3 — Tình huống một dòng có `high < close`

Bước nào có trách nhiệm phát hiện quy tắc OHLC này?

A. React
B. Silver transform/quality
C. MySQL user model
D. Nginx

**Đáp án: B.**

**Giải thích đúng:** Silver kiểm tra quan hệ OHLC và ghi nhận invalid rows/quality thay vì để dữ liệu đi thẳng vào Gold.

**Vì sao các lựa chọn khác sai:** React/Nginx không phải nơi xác thực dữ liệu thị trường; user model không liên quan OHLC.

### Câu 4 — Đường dẫn nào là partition hợp lệ theo quy ước?

A. `AAPL/table.sql`
B. `symbol=AAPL/year=2026/month=09/part-001.parquet`
C. `mysql/AAPL/2026`
D. `gold?symbol=AAPL`

**Đáp án: B.**

**Giải thích đúng:** Hệ thống dùng Hive-style path theo symbol/year/month và file Parquet.

**Vì sao các lựa chọn khác sai:** A/C/D không phải layout object hiện tại.

### Câu 5 — Vì sao prefix symbol cần dấu `/` cuối?

A. Để Parquet nén tốt hơn.
B. Để `symbol=M/` không khớp nhầm `MA`, `MCD` hoặc `META`.
C. Để MySQL tạo index.
D. Để Airflow retry.

**Đáp án: B.**

**Giải thích đúng:** Object storage list theo prefix; boundary directory là điều kiện để đọc đúng một mã.

**Vì sao các lựa chọn khác sai:** A/C/D không liên quan cách prefix match của object storage.

### Câu 6 — Tình huống có object Gold mới nhưng chưa có manifest publish

Nên đọc object đó như thế nào?

A. Luôn đọc vì timestamp file mới nhất.
B. Chỉ đọc nếu nó thuộc manifest/version được công bố.
C. Gộp ngẫu nhiên với object cũ.
D. Đưa cho React tự chọn.

**Đáp án: B.**

**Giải thích đúng:** Manifest xác định tập partition hợp lệ; object chưa publish có thể là dữ liệu dở dang/mồ côi.

**Vì sao các lựa chọn khác sai:** A không đảm bảo complete; C có thể trộn version; D đẩy consistency xuống client.

### Câu 7 — `data_version` trong prediction dùng để làm gì?

A. Đổi màu chart.
B. Liên kết forecast với phiên bản Gold đầu vào.
C. Lưu mật khẩu MySQL.
D. Xác định HTTP method.

**Đáp án: B.**

**Giải thích đúng:** Khi Gold được rebuild/restated, version giúp biết forecast đã dựa trên dữ liệu nào.

**Vì sao các lựa chọn khác sai:** A/D là presentation/protocol; C thuộc credential/security, không phải prediction version.

### Câu 8 — Vì sao `read_newest_partition` đọc tối đa hai partition?

A. Vì luôn có đúng hai tháng dữ liệu.
B. Vì cần previous close để tính biến động, nhất là ở ngày đầu tháng.
C. Vì MySQL chỉ trả hai rows.
D. Vì Parquet không đọc được một file.

**Đáp án: B.**

**Giải thích đúng:** Partition mới nhất có thể chứa một phiên đầu tháng; partition trước cung cấp close tham chiếu.

**Vì sao các lựa chọn khác sai:** A không đúng mọi mã; C/D bịa giới hạn không có trong thiết kế.

### Câu 9 — Tình huống MinIO không khỏe

Phát biểu đúng nhất về factory là gì?

A. Luôn dùng local mà không cần cấu hình.
B. Có thể retry và fallback local trong điều kiện được phép; managed snapshot có thể yêu cầu MinIO.
C. Tự khôi phục mọi object đã mất.
D. Chuyển toàn bộ MySQL thành Parquet.

**Đáp án: B.**

**Giải thích đúng:** `get_storage_backend` chọn implementation, probe health và cache backend; fallback không phải replication.

**Vì sao các lựa chọn khác sai:** A bỏ qua `STORAGE_BACKEND`; C/D vượt quá trách nhiệm factory.

### Câu 10 — Fallback local có bảo đảm mọi worker thấy cùng dữ liệu không?

A. Có, vì local luôn là shared storage.
B. Không; filesystem có thể khác giữa process/container và không có persistence như MinIO.
C. Có, nếu dùng Parquet.
D. Có, nếu frontend refresh.

**Đáp án: B.**

**Giải thích đúng:** Local backend chỉ đổi nơi đọc/ghi trong môi trường hiện tại; không tự tạo shared volume hoặc replication.

**Vì sao các lựa chọn khác sai:** Parquet là format, không phải sharing; refresh UI không thay đổi filesystem.

### Câu 11 — Vì sao đọc theo window phải giữ cả tháng biên?

A. Để tăng số file cho chắc chắn.
B. Vì phiên gần ranh giới tháng có thể nằm trong partition giao với cửa sổ.
C. Vì MySQL yêu cầu tháng tròn.
D. Vì `year/month` chỉ dùng cho UI.

**Đáp án: B.**

**Giải thích đúng:** Window theo ngày và partition theo tháng; cả tháng đầu/cuối có thể chứa rows cần đọc.

**Vì sao các lựa chọn khác sai:** A ngược mục tiêu tối ưu; C/D không liên quan semantics partition.

### Câu 12 — Khi nào incremental rebuild có thể sai?

A. Khi feature chỉ nhìn về quá khứ và changed_since đúng.
B. Khi có restatement lịch sử, thay đổi công thức/target hoặc changed_since quá muộn.
C. Khi dùng DataFrame.
D. Khi bucket tên là `stock-gold`.

**Đáp án: B.**

**Giải thích đúng:** Nếu input cũ hoặc dependency của feature thay đổi, các partition trước mốc có thể cũng thay đổi và phải rebuild rộng hơn.

**Vì sao các lựa chọn khác sai:** A là điều kiện khiến tối ưu hợp lệ; C/D không tự gây lỗi logic.

### Câu 13 — MySQL trong kiến trúc này chủ yếu lưu gì?

A. Toàn bộ object OHLCV thay cho MinIO.
B. Metadata và record nghiệp vụ như pipeline run, prediction, model run, backtest và conversation.
C. CSS bundle.
D. Airflow DAG source duy nhất.

**Đáp án: B.**

**Giải thích đúng:** MySQL phục vụ dữ liệu quan hệ/cập nhật rõ; lakehouse giữ dữ liệu giá dạng Parquet.

**Vì sao các lựa chọn khác sai:** A trái ranh giới storage; C thuộc frontend build; D DAG nằm trong code orchestration.

### Câu 14 — `_lineage.json` có thể thay thế time travel không?

A. Có, vì lineage chứa mọi giá trị cũ.
B. Không; lineage ghi provenance/thời điểm, nhưng không khôi phục giá trị đã bị ghi đè nếu không giữ snapshot.
C. Có, nếu dùng MySQL.
D. Chỉ cần đổi tên file.

**Đáp án: B.**

**Giải thích đúng:** Metadata nguồn gốc khác với bản lưu bất biến của nội dung dữ liệu.

**Vì sao các lựa chọn khác sai:** A phóng đại lineage; C không tự lưu lịch sử Parquet; D không tạo version.

### Câu 15 — Khi nào nên đánh giá Iceberg hoặc table format tương tự?

A. Chỉ vì nghe hiện đại.
B. Khi cần snapshot cấp bảng, nhiều writer, time travel, schema evolution hoặc query qua nhiều engine.
C. Khi muốn sửa màu button.
D. Khi một API trả 404.

**Đáp án: B.**

**Giải thích đúng:** Đây là những nhu cầu mà Parquet + quy ước path + manifest tự quản lý hiện tại hỗ trợ hạn chế.

**Vì sao các lựa chọn khác sai:** A là cargo cult; C thuộc frontend; D cần debug routing/data availability, không tự dẫn đến đổi table format.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Lakehouse tách dữ liệu giá thành Bronze gần nguồn, Silver đã chuẩn hóa và Gold sẵn cho feature/model. Parquet là định dạng file, MinIO là nơi giữ object, còn MySQL lưu metadata và nghiệp vụ như run, prediction và conversation. Thiết kế này giúp truy vết và rebuild nhưng không có transaction ACID chung, lineage không phải time travel, và incremental write chỉ đúng khi dependency causal cùng mốc thay đổi được kiểm soát.”
