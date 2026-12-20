# 03 — Freeze benchmark và Gold

> **Mục tiêu:** sau khi đọc file này, người mới có thể giải thích vì sao phải cố định cutoff/benchmark trước khi tạo Gold, phân biệt Gold candidate với Gold đã publish, hiểu feature/target và cơ chế rebuild incremental.
>
> **Luồng trung tâm:** Silver đã đối soát → freeze benchmark/cutoff → Gold transform → feature/target contract → candidate/versioned partitions → chờ Quality Gate và Catalog commit.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Freeze là ranh giới thời gian và input: các bước sau chỉ được dùng dữ liệu đã đủ điều kiện biết tại cutoff, đặc biệt benchmark `^GSPC` và `available_at`. Gold dùng Silver đã frozen để tính indicator, feature, target và contract. Trong catalog mode, Gold có thể được ghi như **candidate** vào version riêng; candidate chưa được Quality Gate và Catalog commit thì chưa phải dữ liệu đang phục vụ.

```text
Silver đã đối soát
        ↓
freeze benchmark ^GSPC + observation cutoff
        ↓
GoldLayer.transform(silver, benchmark)
        ├─ features nhìn về quá khứ
        ├─ labels phiên sau
        ├─ market-as-of features
        └─ schema/contract/checksum metadata
        ↓
Gold candidate version
        ↓
Quality Gate → Catalog commit → published snapshot
```

### Bài toán thực tế

Nếu tạo feature lúc 21:30 UTC nhưng benchmark hoặc giá tham chiếu được cập nhật sau đó, model có thể nhìn thấy dữ liệu chưa tồn tại tại thời điểm dự báo. Kết quả sẽ “đúng theo dữ liệu hiện tại” nhưng không tái hiện được thông tin khi đó.

Cần trả lời được:

- Gold đã dùng benchmark nào và benchmark đó available lúc nào?
- Target `next session` có bị đưa nhầm vào feature không?
- Candidate khác published Gold ở điểm nào?
- Một bar mới cuối lịch sử ảnh hưởng những partition nào?
- Restatement giá cũ hoặc benchmark change có làm đổi feature/label không?
- `data_version`, contract và input ranges giúp tái hiện ra sao?

## 2. Mental model và luồng dữ liệu

### 2.1. Freeze là “đóng băng điều kiện quan sát”, không chỉ copy file

```mermaid
flowchart LR
    S["Silver đã xác nhận"] --> C["Cutoff / session eligibility"]
    B["Benchmark ^GSPC"] --> F["Freeze benchmark as-of"]
    C --> F
    F --> G["Gold transform"]
    G --> X["Candidate version"]
    X --> Q["Quality Gate"]
    Q --> P["Published snapshot"]
```

Freeze bảo đảm các feature/model sau đó dùng cùng một “thế giới quan” tại mốc chốt. Nó không tự biến mọi object thành immutable và không tự commit candidate.

### 2.2. Bước đọc/ghi của Freeze → Gold

| Bước | Thành phần | Đọc | Ghi/kết quả | Câu hỏi kiểm chứng |
|---|---|---|---|---|
| 1 | Silver input | Silver rows + manifests | Frame đủ điều kiện | Rows nào đã settled/cutoff? |
| 2 | Benchmark freeze | Silver `^GSPC`, available time | Benchmark frame pinned | Có dùng giá xuất hiện sau cutoff không? |
| 3 | Gold transform | Silver + benchmark | Features/targets DataFrame | Feature có nhìn trước không? |
| 4 | Contract | Columns, types, labels, revision | Contract hash/metadata | Reader/model có đọc đúng revision không? |
| 5 | Dependency metadata | source versions/input ranges | attrs/manifest fields | Gold phụ thuộc Silver/benchmark nào? |
| 6 | Candidate write | frame + run id | versioned Parquet + manifest | Candidate đã publish chưa? |
| 7 | Cache invalidation | symbol vừa ghi | cache bỏ bản cũ | Reader có lấy version mới đúng không? |

### 2.3. Benchmark as-of và leakage

Benchmark market features như `index_close`/`market_return` phải ghép theo dữ liệu có thể biết tại cutoff. Với chỉ số Mỹ, cần xét giờ đóng cửa và `available_at`; không được lấy giá cuối ngày từ tương lai rồi gắn vào phiên trước.

```text
Tại cutoff T:
  chỉ dùng benchmark receipt/observation có available_at <= T
  không dùng bản provider nhận sau T
```

Nếu benchmark thay đổi mà giá symbol không đổi, Gold có thể chỉ cần cập nhật nhóm market features. Nếu giá Silver thay đổi, cần tính lại chuỗi phụ thuộc và nhãn liên quan.

### 2.4. Gold features và target

Gold có thể gồm:

- price/return/log return/lag;
- trend: SMA/EMA;
- momentum: RSI/MACD;
- volatility: rolling std/ATR/Bollinger;
- volume/OBV/VWAP;
- advanced indicators/candlestick;
- macro/regime;
- target `target_close_next`, `target_return_next`, `target_direction_next`.

Target là nhãn để học, không phải feature được phép dùng khi inference. `inference_features()` loại `LABELS`; `validate_features()` kiểm label được tạo đúng bằng `add_target_features`.

```text
feature row at t  → thông tin được biết ở t
label row at t    → kết quả của session kế tiếp t+1
```

`shift(-1)` tạo target, nhưng không tự chứng minh toàn pipeline không leakage. Cần kiểm cutoff, feature availability, scaler và split.

### 2.5. Gold contract

Contract mô tả schema logic/feature revision và được hash để reader phát hiện khác biệt. `FEATURE_REVISION` phải tăng khi logic feature hoặc điều kiện session eligibility thay đổi dù số cột không đổi.

Các trường hợp schema:

- **additive:** thêm cột theo policy, thường cần tạo lại partition và kiểm model;
- **breaking:** xóa cột/đổi kiểu/đổi semantics, cần migration và reader tương thích;
- **same contract:** có thể reuse nếu input digest/state phù hợp.

Không được coi “cùng tên cột” là cùng semantics nếu công thức đã đổi.

### 2.6. Gold candidate và published Gold

Trong `GoldLayer.write()`:

- nếu có managed snapshot và không phải `candidate`, có thể bị từ chối để ngăn ghi ngoài catalog;
- candidate ghi object version riêng và manifest nhưng chưa đổi published pointer;
- publish thường ghi `_published.json`/committed metadata sau khi được duyệt;
- `data_version` xác định version được đọc lại.

```text
candidate object + manifest
        ≠
Gold version đang phục vụ

candidate → quality → catalog commit → head/member → serving
```

Đây là ranh giới quan trọng khi phản biện: file đã tồn tại trong MinIO chưa có nghĩa API được phép đọc nó.

### 2.7. Incremental Gold rebuild

`contracts.compute()` và `GoldLayer.write()` hỗ trợ phân biệt:

- **reuse:** input/contract/state không đổi;
- **market_only:** benchmark thay đổi nhưng Silver price input không đổi;
- **append:** nối thêm các phiên cuối với state Wilder/recursive state phù hợp;
- **full:** giá lịch sử/contract/dependency thay đổi cần dựng lại.

Gold phải xét cả target của phiên trước earliest changed session. Vì target của hàng trước trỏ đến phiên mới, chỉ thay đổi một phiên đầu vùng mới cũng có thể làm label hàng trước đổi.

```text
new session D
  → feature của D
  → target của D-1
  → partition chứa D-1 cũng có thể phải ghi lại
```

### 2.8. Checksum và dependency metadata

Gold lưu `input_ranges`, `silver_inputs`, `benchmark_inputs`, contract và trạng thái Wilder khi có. `digest()` hash columns/rows theo giá trị logic ổn định qua Parquet round-trip.

Khi đọc lại/khôi phục:

1. kiểm checksum Gold;
2. kiểm contract/schema hash;
3. kiểm state recursive/Wilder nếu incremental;
4. kiểm input version/range;
5. chỉ sau đó mới dùng cho forecast/serving.

Checksum phát hiện sai lệch, không tự sửa dữ liệu và không phải bằng chứng provider ban đầu đúng.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Freeze/contracts

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Daily contracts | [`backend/app/lakehouse/contracts.py`](../../backend/app/lakehouse/contracts.py) | `confirmed`, `digest`, `inference_features`, `validate_features`, `compute`. |
| Session/cutoff | [`backend/app/lakehouse/market_hours.py`](../../backend/app/lakehouse/market_hours.py), [`session.py`](../../backend/app/lakehouse/session.py) | session bounds, settled bars và slicing. |
| Publication quality | [`backend/app/services/publication_quality.py`](../../backend/app/services/publication_quality.py) | benchmark/source/cutoff evidence. |
| Gold schema | [`backend/app/lakehouse/gold_schema.py`](../../backend/app/lakehouse/gold_schema.py) | contract description/evolution. |
| Feature builder | [`backend/app/features/feature_engineering.py`](../../backend/app/features/feature_engineering.py) | indicator/feature orchestration. |

### 3.2. Gold

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Gold transform/write | [`backend/app/lakehouse/gold.py`](../../backend/app/lakehouse/gold.py) | benchmark read, transform, candidate, version, manifest và published pointer. |
| Version ID | [`backend/app/lakehouse/versioning.py`](../../backend/app/lakehouse/versioning.py) | run id, source refs, input ranges. |
| Catalog pin | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) | snapshot pin, approved version và read boundary. |
| Feature dependencies | [`backend/app/features/macro_features.py`](../../backend/app/features/macro_features.py), [`target_features.py`](../../backend/app/features/target_features.py) | market-as-of và next-session target. |
| Gold tests | [`backend/tests/test_lakehouse_publication.py`](../../backend/tests/test_lakehouse_publication.py), [`test_restatement_propagation.py`](../../backend/tests/test_restatement_propagation.py) | publication/incremental/restatement behavior. |

### 3.3. Pattern cú pháp cần hiểu

#### a. `DataFrame.attrs` cho metadata

Gold giữ `input_ranges`, `silver_inputs`, `benchmark_inputs`, `contract`, `wilder` ngoài columns. Các attrs này được đưa vào manifest; không đưa chúng vào feature matrix để tránh model học metadata.

#### b. Compare digest trước incremental path

`compute()` so digest input/old frame và contract trước khi chọn reuse/append/market-only/full. Đây là pattern “đoạn đường nhanh chỉ được dùng sau khi chứng minh tiền đề”, không phải đoán dựa trên số rows.

#### c. Candidate flag

```python
GoldLayer.write(frame, candidate=True)
```

Flag thay đổi publication semantics: ghi version ứng viên nhưng chưa coi là published. Khi đọc code, phải theo cả nhánh `candidate` và `self.snapshot`; chỉ nhìn `write_parquet` là chưa đủ.

#### d. Label validation

`validate_features()` tự tạo expected labels rồi so với columns Gold. Đây là invariant kiểm tra target shift, nhưng vẫn cần cutoff audit để chắc input features không dùng tương lai.

#### e. Recursive state

EMA/RSI/Wilder state có thể được tiếp tục khi append nếu checksum/state/contract khớp. Nếu giá cũ hoặc contract đổi, phải restart/full compute; không được dùng một tail ngắn để “xấp xỉ” state mà không có bằng chứng tương đương.

### 3.4. Cách điều tra một forecast bị nghi nhìn tương lai

1. Lấy `data_version` và Gold manifest của forecast.
2. Kiểm `input_ranges`, `silver_inputs`, `benchmark_inputs`.
3. Xác định target session và input data end.
4. Kiểm `available_at`/cutoff của benchmark và source.
5. Kiểm columns dùng inference có chứa `LABELS` không.
6. So feature/target với full recompute từ Silver frozen.
7. Kiểm model registry và thời điểm train/evaluation.
8. Không kết luận từ metric thấp/cao trước khi hoàn tất cutoff audit.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao cần freeze benchmark?

Benchmark là input ngoài symbol nhưng có thể ảnh hưởng feature/regime. Freeze giúp mọi symbol trong batch dùng cùng nguyên tắc as-of, tránh mỗi mã lấy benchmark ở thời điểm khác nhau.

**Đánh đổi:** phải lưu/đối chiếu benchmark version, available time và state; pipeline thêm bước và có thể thất bại nếu benchmark không đủ.

### 4.2. Vì sao tạo Gold candidate trước commit?

Cho phép dựng và kiểm tra dữ liệu mới mà không làm reader thấy nửa batch. Nếu quality fail, head cũ vẫn có thể được giữ; candidate trở thành evidence để điều tra.

**Đánh đổi:** tồn tại object candidate/mồ côi cần retention/quarantine và catalog cleanup. Có file mới không đồng nghĩa được phép serving.

### 4.3. Vì sao Gold phải tách feature và target?

Feature là thông tin đầu vào tại thời điểm dự báo; target là kết quả tương lai dùng để train/score. Tách rõ giúp inference loại target và audit leakage.

**Đánh đổi:** schema/phần preprocessing phức tạp hơn và phải kiểm target shift, nhưng tránh kết quả model giả tạo.

### 4.4. Vì sao có incremental path?

Tính lại toàn bộ history tốn I/O/CPU dù chỉ nối phiên mới. Nếu input digest, contract và recursive state chứng minh an toàn, append/market-only có thể giảm chi phí.

**Đánh đổi:** logic nhiều nhánh và failure mode khó hơn full rebuild. Khi có restatement/contract change, phải fallback full; tối ưu không được ưu tiên hơn correctness.

### 4.5. Khi nào Freeze/Gold hiện tại không đủ?

- Cần point-in-time snapshot cho mọi source với độ chính xác receipt cao hơn.
- Cần feature store online/offline nhất quán.
- Cần schema evolution tự động qua nhiều model version.
- Cần xử lý corporate actions/price adjustment với semantics chính thức.
- Cần nhiều writer cùng candidate và transaction cấp bảng.
- Cần model feature lineage chi tiết đến từng cell/transform.

Khi đó cần mở rộng contract/catalog/lineage hoặc dùng table/feature platform phù hợp; không chỉ tăng `FEATURE_REVISION`.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| Benchmark đến sau cutoff | Model nhìn thấy tương lai | Kiểm `available_at`, receipt và pinned benchmark | “Chỉ dùng benchmark có thể biết tại cutoff.” |
| Candidate bị đọc như published | API thấy dữ liệu chưa quality | Kiểm catalog/head/snapshot pin | “Candidate tồn tại không đồng nghĩa được serving.” |
| Target lọt vào inference | Metric/model quá đẹp | Kiểm `LABELS` và `inference_features` | “Target là label, phải loại khỏi input.” |
| `shift(-1)` bị hiểu là đủ chống leakage | Holdout sai | Audit feature/cutoff/scaler/split | “Shift tạo label, không thay thế leakage audit.” |
| Incremental append sau restatement | Feature cũ không đổi | So digest/changed_since/full recompute | “Restatement thường cần full hoặc rebuild từ earliest affected.” |
| Target phiên trước không rebuild | Label gần boundary sai | Kiểm changed index và previous row | “Target của phiên trước có thể trỏ đến bar mới.” |
| Contract revision không tăng | Reader dùng semantics cũ | Kiểm `FEATURE_REVISION`/schema hash | “Logic feature/session eligibility đổi phải được version hóa.” |
| Checksum chỉ hash file metadata | Payload đổi không phát hiện | Kiểm digest rows/columns | “Checksum cần bao phủ giá trị logic, không chỉ path/ETag.” |
| Benchmark-only change tính lại toàn bộ không cần thiết | Batch chậm | Kiểm `market_only` path và equality | “Có thể reuse price features nếu dependency chứng minh.” |
| Gold state rounded khác manifest | Incremental sai | Kiểm `_same_wilder_state`/contract | “State recursive phải đối chiếu trước khi tiếp tục.” |
| Candidate không có input ranges | Không tái hiện được dependency | Đọc manifest | “Gold manifest phải ghi Silver/benchmark inputs.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “Freeze có phải copy toàn bộ Silver không?”**

Trả lời: Không nhất thiết. Freeze cố định input/cutoff/benchmark và reference version để downstream có cùng điều kiện quan sát. Việc copy hay reuse immutable object phụ thuộc implementation.

**Câu 2 — “Gold candidate khác Gold đang phục vụ ở đâu?”**

Trả lời: Candidate đã ghi nhưng chưa được quality/catalog commit; serving chỉ dùng version thuộc snapshot/head được approve.

**Câu 3 — “Tại sao benchmark `^GSPC` ảnh hưởng mã khác?”**

Trả lời: Gold có market/macro features và regime; benchmark revision có thể đổi feature của nhiều mã, nên cần freeze và dependency metadata.

**Câu 4 — “Có target next-day trong Gold thì có leakage không?”**

Trả lời: Có target trong dataset train là bình thường; leakage xảy ra nếu target/tương lai lọt vào inference features hoặc cutoff không được tôn trọng.

**Câu 5 — “Vì sao `shift(-1)` không đủ?”**

Trả lời: Shift chỉ tạo nhãn. Còn phải kiểm feature availability, benchmark as-of, scaler, split boundary và model evaluation timing.

**Câu 6 — “Tại sao không luôn full rebuild để an toàn?”**

Trả lời: Full rebuild đơn giản hơn nhưng tốn tài nguyên. Incremental được phép khi có digest/state/contract proof; khi premise không khớp thì phải full rebuild.

**Câu 7 — “Thêm cột Gold có cần đổi version không?”**

Trả lời: Cần theo schema/contract policy. Additive vẫn cần rebuild và kiểm reader/model; breaking change cần migration/reader compatibility.

**Câu 8 — “Checksum có chứng minh dữ liệu provider đúng không?”**

Trả lời: Không. Checksum chứng minh bytes/rows sau transport không bị đổi so với reference; nó không chứng minh source ban đầu đúng.

**Câu 9 — “Nếu candidate quality fail thì xóa ngay không?”**

Trả lời: Không nhất thiết. Candidate là evidence để điều tra; retention/quarantine phải theo policy, và không được xóa trước khi hiểu impact/rollback.

**Câu 10 — “Gold version có phải snapshot toàn universe không?”**

Trả lời: Một Gold version thường gắn theo symbol/manifest; snapshot/catalog mới quyết định membership và head ở phạm vi publication. Không đồng nhất hai khái niệm.

## 6. Quiz tự kiểm tra

### Câu 1 — Freeze benchmark nhằm mục đích gì?

A. Đổi màu dashboard.
B. Cố định benchmark/cutoff để feature dùng dữ liệu có thể biết tại thời điểm chốt.
C. Xóa toàn bộ Silver.
D. Train LSTM.

**Đáp án: B.**

**Giải thích đúng:** Freeze tạo point-in-time boundary cho Gold/ML.

**Vì sao các lựa chọn khác sai:** A/C/D không phải vai trò freeze.

### Câu 2 — Candidate Gold là gì?

A. Gold chắc chắn đang serving.
B. Version đã ghi để kiểm tra nhưng chưa được quality/catalog commit.
C. Bronze raw.
D. MySQL chat history.

**Đáp án: B.**

**Giải thích đúng:** Candidate tách write mới khỏi publication boundary.

**Vì sao các lựa chọn khác sai:** A nhầm publication; C/D sai layer.

### Câu 3 — Cột nào là target, không phải inference feature?

A. `close_lag_1`
B. `sma_20`
C. `target_close_next`
D. `volume_ma_20`

**Đáp án: C.**

**Giải thích đúng:** `target_close_next` là nhãn phiên sau.

**Vì sao các lựa chọn khác sai:** A/B/D là feature lịch sử/derived input.

### Câu 4 — `shift(-1)` chứng minh điều gì?

A. Toàn bộ pipeline không leakage.
B. Cách tạo nhãn phiên sau; vẫn cần audit cutoff/features/split.
C. Dữ liệu đã được quality gate.
D. Candidate đã commit.

**Đáp án: B.**

**Giải thích đúng:** Label construction chỉ là một phần của leakage control.

**Vì sao các lựa chọn khác sai:** A/C/D là các kết luận vượt quá phép shift.

### Câu 5 — Tình huống benchmark có `available_at` sau cutoff

Nên làm gì?

A. Dùng vì timestamp phiên đã cũ.
B. Không dùng cho batch đó; giữ cutoff evidence và xử lý theo policy.
C. Nội suy benchmark.
D. Đổi target.

**Đáp án: B.**

**Giải thích đúng:** Observation time/availability quan trọng hơn việc session date đã qua.

**Vì sao các lựa chọn khác sai:** A bỏ qua point-in-time; C tạo dữ liệu; D không sửa nguyên nhân.

### Câu 6 — Khi nào incremental append hợp lệ hơn?

A. Chỉ vì số rows mới nhỏ.
B. Khi input digest/contract/state và monotonic assumptions chứng minh phần cũ không đổi.
C. Khi UI cần nhanh.
D. Khi provider không có log.

**Đáp án: B.**

**Giải thích đúng:** Optimization phải dựa trên invariant, không chỉ kích thước batch.

**Vì sao các lựa chọn khác sai:** A/C là lý do hiệu năng nhưng không chứng minh correctness; D ngược lại.

### Câu 7 — Restatement phiên D có thể làm đổi gì?

A. Chỉ row D.
B. Feature sau D và target của phiên trước D, tùy dependency.
C. Chỉ metadata JSON.
D. Chỉ frontend.

**Đáp án: B.**

**Giải thích đúng:** Rolling/recursive features và next-session label lan truyền theo thời gian.

**Vì sao các lựa chọn khác sai:** A/C/D đánh giá thấp propagation.

### Câu 8 — `FEATURE_REVISION` dùng để làm gì?

A. Đếm số user.
B. Version hóa logic feature/session eligibility khi semantics đổi.
C. Chọn provider.
D. Đặt port MinIO.

**Đáp án: B.**

**Giải thích đúng:** Cùng schema columns nhưng logic đổi vẫn cần revision để reader/model biết.

**Vì sao các lựa chọn khác sai:** A/C/D là config khác.

### Câu 9 — Checksum Gold chứng minh điều gì?

A. Provider luôn đúng.
B. Dữ liệu được hash khớp reference và có thể phát hiện sai lệch transport/version.
C. Model luôn sinh lời.
D. Snapshot đã commit.

**Đáp án: B.**

**Giải thích đúng:** Checksum là integrity/reproducibility check, không thay quality/publication/model evaluation.

**Vì sao các lựa chọn khác sai:** A/C/D là kết luận khác.

### Câu 10 — Candidate file tồn tại trong MinIO nhưng API không thấy. Điều gì có thể đúng?

A. API chắc chắn hỏng.
B. Candidate chưa thuộc published head/snapshot.
C. React phải đọc trực tiếp file.
D. Gold không có dữ liệu.

**Đáp án: B.**

**Giải thích đúng:** Object existence và publication permission là hai boundary khác nhau.

**Vì sao các lựa chọn khác sai:** A chưa có bằng chứng; C phá serving boundary; D sai vì file tồn tại.

### Câu 11 — Vì sao Gold manifest cần `silver_inputs`/`benchmark_inputs`?

A. Để trang web chọn màu.
B. Để biết Gold phụ thuộc version/input nào khi tái hiện hoặc audit.
C. Để tăng kích thước file.
D. Để thay target.

**Đáp án: B.**

**Giải thích đúng:** Dependency metadata là phần của reproducibility.

**Vì sao các lựa chọn khác sai:** A/C/D không phản ánh mục đích lineage.

### Câu 12 — Nếu contract Gold breaking thì sao?

A. Đọc tiếp không cần kiểm.
B. Cần migration/reader compatibility và rebuild/test theo policy.
C. Chỉ đổi tên file.
D. Xóa model.

**Đáp án: B.**

**Giải thích đúng:** Xóa cột/đổi kiểu/đổi semantics có thể làm reader/model sai.

**Vì sao các lựa chọn khác sai:** A/C không xử lý schema; D quá mức.

### Câu 13 — `market_only` path hợp lệ khi nào?

A. Giá Silver input không đổi, chỉ benchmark thay đổi và code chứng minh các feature khác có thể reuse.
B. Mọi input đều đổi.
C. Target bị thiếu.
D. Candidate chưa có contract.

**Đáp án: A.**

**Giải thích đúng:** Dependency-aware optimization chỉ cập nhật market features khi price input ổn định.

**Vì sao các lựa chọn khác sai:** B/C/D phá tiền đề reuse.

### Câu 14 — Gold version có đồng nghĩa current catalog head không?

A. Có luôn.
B. Không; version là artifact/manifest, head là publication pointer.
C. Chỉ khi React đọc.
D. Chỉ khi Bronze append.

**Đáp án: B.**

**Giải thích đúng:** Catalog/head quyết định version nào được serving.

**Vì sao các lựa chọn khác sai:** A nhầm object với publication; C/D không liên quan.

### Câu 15 — Cách kiểm tra nghi ngờ future leakage hợp lý nhất?

A. Chỉ xem MAE.
B. Kiểm data_version, cutoff/available_at, inference columns, target exclusion, split và full recompute.
C. Hỏi Agent.
D. Tăng số epoch.

**Đáp án: B.**

**Giải thích đúng:** Leakage là vấn đề toàn pipeline và temporal provenance.

**Vì sao các lựa chọn khác sai:** A không đủ; C không phải evidence; D không sửa methodology.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Freeze cố định cutoff và benchmark as-of để Gold không nhìn thấy dữ liệu tương lai. Gold tách feature với target, ghi contract, input ranges và data version. Candidate đã tồn tại nhưng chưa được quality/catalog commit thì chưa được serving. Incremental rebuild chỉ dùng khi digest, contract và state chứng minh an toàn; restatement có thể làm đổi feature sau đó và target của phiên trước.”
