# 02 — Silver và Reconcile

> **Mục tiêu:** sau khi đọc file này, người mới có thể phân biệt làm sạch dữ liệu với đối soát phiên, giải thích các quy tắc OHLCV/UTC/dedupe của Silver, hiểu quality report và biết vì sao dữ liệu thiếu hoặc lệch source phải được ghi nhận thay vì nội suy.
>
> **Luồng trung tâm:** Bronze → Silver transform/write/read → session reconciliation → quyết định dữ liệu nào đủ điều kiện cho Freeze và Gold.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

Silver nhận Bronze và biến các bản ghi gần nguồn thành chuỗi OHLCV chuẩn hóa để downstream có thể so sánh theo phiên. Silver kiểm tra quan hệ OHLC, volume, timestamp UTC, business key `(symbol, timestamp)`, duplicate và session canonicalization; bản ghi lỗi phải có count/report và có thể được ghi dưới `_errors/`. Reconcile là bước rộng hơn: đối chiếu phiên kỳ vọng với phiên thực tế, source, cutoff/available time và sự đồng thuận giữa các tầng hoặc provider.

```text
Bronze
  ├─ raw rows + source/version
  ↓
Silver.transform()
  ├─ dedupe / canonicalize session
  ├─ validate OHLCV / UTC
  └─ quality report + invalid evidence
  ↓
Silver.write()
  ├─ Parquet Silver partitions
  └─ _quality.json + silver manifest
  ↓
Reconcile
  ├─ phiên nào phải có?
  ├─ phiên nào đã settled?
  ├─ Bronze/Silver có khớp?
  ├─ source/time cutoff có hợp lệ?
  └─ mã nào cần cách ly/cảnh báo?
```

### Bài toán thực tế

Một ngày không có dòng trong Silver có thể do nhiều nguyên nhân:

- thị trường nghỉ thật;
- provider chưa phát hành nến;
- request lấy sai timezone/session;
- dòng bị loại vì OHLC không hợp lệ;
- symbol đã ngừng giao dịch;
- adapter trả dữ liệu của issuer khác;
- Bronze có restatement nhưng Silver chưa rebuild.

Chỉ nhìn “thiếu dòng” không đủ để kết luận lỗi. Silver tạo dữ liệu chuẩn hóa; Reconcile dùng calendar, source evidence và các tầng để phân loại khoảng trống.

## 2. Mental model và luồng dữ liệu

### 2.1. Silver trả lời “dòng nào có thể dùng?”, Reconcile trả lời “phiên nào đáng lẽ phải có?”

```mermaid
flowchart LR
    B["Bronze rows"] --> T["Silver transform"]
    T --> V["OHLCV + session validation"]
    V --> W["Silver write + quality"]
    W --> S["Silver stored rows"]
    S --> R["Reconcile"]
    B --> R
    P["Provider/session calendar/evidence"] --> R
    R --> D["PASS / WARNING / FAIL / isolate"]
```

- Silver làm rõ chất lượng của rows hiện có.
- Reconcile làm rõ mức đầy đủ/hợp lệ của các phiên trong một khoảng thời gian.
- Một frame Silver hợp lệ vẫn có thể thiếu phiên; một phiên thiếu chưa chắc là dữ liệu lỗi.

### 2.2. Bước đọc/ghi của Silver

| Bước | Thành phần | Đọc | Ghi/kết quả | Câu hỏi kiểm chứng |
|---|---|---|---|---|
| 1 | `SilverLayer.transform` | Bronze frame | Clean frame + quality dict | Bao nhiêu rows hợp lệ/bị loại? |
| 2 | Session canonicalization | timestamp/source/symbol | Một biểu diễn phiên thống nhất | Cùng phiên có bị đếm hai lần không? |
| 3 | OHLCV validation | open/high/low/close/volume | Invalid count/reasons | Có silent drop không? |
| 4 | Source/version tracking | `bronze_version` | `bronze_inputs` | Silver dựa trên Bronze nào? |
| 5 | `SilverLayer.write` | clean frame + report | Parquet Silver + manifest | Chỉ ghi vùng đổi hay full rebuild? |
| 6 | Quality metadata | report/manifest | `_quality.json` theo symbol | Reader biết generation nào không? |
| 7 | Cache invalidation | symbol vừa ghi | cache bị xóa | API có đọc frame cũ không? |
| 8 | Reconcile | Bronze/Silver/calendar/provider evidence | status + issues | Khoảng thiếu là nghỉ, chưa có hay lỗi? |

### 2.3. Quy tắc Silver

Các quy tắc cơ bản đã được đối chiếu:

```text
high >= open
high >= close
low <= open
low <= close
high >= low
volume >= 0
business key = (symbol, timestamp)
timestamp storage = UTC
```

Silver không nên tự tạo giá cho dòng thiếu. Nếu OHLC invalid, hệ thống phải ghi reason/count/sample hoặc `_errors/`, rồi để quality/reconcile quyết định batch có được công bố hay không.

### 2.4. Canonical session và timezone

Provider có thể đóng dấu cùng phiên bằng các timestamp UTC khác nhau. Silver dùng session/calendar helpers để canonicalize daily sessions và collapse các observation trùng phiên theo policy. Mục tiêu là mỗi symbol có một bar đại diện cho một phiên, nhưng không được làm mất dữ liệu intraday thật nếu pipeline đang hỗ trợ interval đó.

Cần tách ba khái niệm:

- **event/receipt timestamp:** timestamp provider ghi trên row;
- **ingestion time:** lúc hệ thống nhận row;
- **session day:** ngày giao dịch theo exchange calendar của symbol.

Reconcile phải dùng session day và market hours; không lấy `timestamp.date()` UTC một cách máy móc cho mọi thị trường.

### 2.5. Transform bằng Pandas hoặc Spark

`SilverLayer.transform()` chọn Spark nếu `spark_enabled()` và session khởi tạo được; nếu không, dùng Pandas. Đây là execution engine, không thay đổi contract của Silver:

```text
Bronze frame
   → _transform_pandas hoặc _transform_spark
   → clean frame + quality report
   → source_versions(bronze_version)
```

Không nên nói “Silver luôn chạy Spark” hoặc “Spark quyết định dữ liệu đúng”. Spark/Pandas chỉ thực hiện transform; rules, quality và output contract mới quyết định semantics.

### 2.6. Write, manifest và cache

Silver ghi manifest JSON trước, chia frame thành partition và ghi các partition từ `changed_since` nếu có. Sau đó ghi `_quality.json` theo symbol với `silver_manifest`. Cache frame của symbol bị invalidate để reader không trả dữ liệu cũ sau write.

Đọc theo window có một nguyên tắc quan trọng: cache toàn bộ history và frame cửa sổ không được dùng chung một key. Nếu lưu sáu tháng dưới key “AAPL full history”, lần đọc sau sẽ tưởng AAPL chỉ có sáu tháng.

### 2.7. Reconcile: các lớp kiểm tra

Reconcile có thể kiểm tra các câu hỏi sau, tùy stage/code path:

1. **Session completeness:** phiên trong calendar đã settled có xuất hiện không?
2. **Layer agreement:** Bronze và Silver có cùng phiên/giá trong tolerance không?
3. **Source agreement:** provider retry có trả cùng payload hay khác nhau?
4. **Availability cutoff:** dữ liệu có được nhận trước mốc observation/forecast không?
5. **Forming bar:** dòng mới nhất có thể còn đang hình thành không?
6. **Issuer/market identity:** symbol có thuộc đúng venue/issuer không?
7. **Restatement propagation:** Silver thay đổi có yêu cầu Gold rebuild không?

Kết quả nên giữ chi tiết `missing_sessions`, `mismatches`, `unverified_symbols`, source và checked_at. `warning` không nên bị đọc thành “tất cả đúng”; `failed` không nên bị thay bằng giá cũ.

### 2.8. Reconcile và ngày nghỉ

Weekday là ứng viên kiểm tra, không phải bằng chứng chắc chắn thị trường phải có bar. Với mỗi symbol cần xét market calendar, pre-listing, suspended session, special holiday và provider evidence. Crypto có lịch khác cổ phiếu.

```text
weekday không có row
    ≠ chắc chắn lỗi

weekday + session_bounds + provider evidence + thiếu ở nhiều tầng
    → mới có cơ sở nâng mức cảnh báo/fail
```

Không nội suy close cho ngày thiếu. Câu trả lời đúng khi chưa phân loại là “chưa xác minh” chứ không phải “giá bằng phiên trước”.

### 2.9. Restatement propagation

Nếu Bronze sửa một bar cũ:

```text
Bronze changed session = D
        ↓
Silver canonicalization/quality từ vùng ảnh hưởng
        ↓
Reconcile kiểm lại phiên và source
        ↓
Gold tính lại feature/target phụ thuộc D
        ↓
Quality Gate đánh giá candidate mới
```

Với feature nhìn về quá khứ, bar mới ở cuối lịch sử thường chỉ ảnh hưởng phần cuối; nhưng restatement lịch sử hoặc thay đổi benchmark có thể ảnh hưởng nhiều phiên sau và nhãn của phiên trước. `changed_since` phải là earliest affected session, không chỉ ngày batch vừa chạy.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Silver

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Silver transform/write/read | [`backend/app/lakehouse/silver.py`](../../backend/app/lakehouse/silver.py) | `transform`, `write`, `read`, `read_window`, cache và manifest. |
| Session canonicalization | [`backend/app/lakehouse/session.py`](../../backend/app/lakehouse/session.py) | `canonicalize_daily_sessions`, slice/window và session close. |
| Exchange timezone | [`backend/app/lakehouse/exchange_timezone.py`](../../backend/app/lakehouse/exchange_timezone.py) | session day theo venue/source. |
| Market hours | [`backend/app/lakehouse/market_hours.py`](../../backend/app/lakehouse/market_hours.py) | session bounds/cutoff. |
| Spark switch | [`backend/app/lakehouse/spark_session.py`](../../backend/app/lakehouse/spark_session.py) | `spark_enabled`, lazy session và fallback execution. |
| Incremental partition | [`parquet_manager.py`](../../backend/app/lakehouse/parquet_manager.py) | `partitions_from` và changed range. |

### 3.2. Reconcile/quality

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Daily contract | [`backend/app/lakehouse/contracts.py`](../../backend/app/lakehouse/contracts.py) | `sessions_due`, `confirmed`, digest, feature/label validation và dependency. |
| Publication quality | [`backend/app/services/publication_quality.py`](../../backend/app/services/publication_quality.py) | session bars, quality inputs và decision evidence. |
| Quality gate | [`backend/app/core/quality_gate.py`](../../backend/app/core/quality_gate.py) | checks, status và sampled source comparison. |
| Quality gate service | [`backend/app/services/quality_gate_service.py`](../../backend/app/services/quality_gate_service.py) | lưu lịch sử, cursor và report. |
| Restatement tests | [`backend/tests/test_restatement_propagation.py`](../../backend/tests/test_restatement_propagation.py) | thay đổi lịch sử lan truyền thế nào. |
| Pipeline contract tests | [`backend/tests/test_pipeline_contract.py`](../../backend/tests/test_pipeline_contract.py) | lỗi liên tầng và contract. |

### 3.3. Pattern cú pháp cần hiểu

#### a. Tuple return cho frame + quality

```python
frame, quality = silver.transform(bronze_frame)
```

Transform trả cả dữ liệu và report. Nếu chỉ giữ frame, mất counts/reasons cần cho quality gate và audit.

#### b. `attrs` và metadata ngoài columns

Silver/Gold dùng `DataFrame.attrs` cho manifest, input ranges, contract hoặc state. `attrs` không phải column và có thể mất khi copy/serialize nếu không xử lý rõ; vì vậy write/manifest phải lưu metadata riêng khi cần tái lập.

#### c. `changed_since` không phải `ingestion_time`

- `ingestion_time`: lúc hệ thống nhận row.
- `changed_since`: earliest session content có thể thay đổi và cần rebuild.

Dùng nhầm hai giá trị làm incremental rebuild quá hẹp hoặc quá rộng.

#### d. Session helper thay cho `.dt.date` đơn giản

Session helper biết venue/timezone/market hours. Tên hàm như `session_days`, `session_bounds`, `canonicalize_daily_sessions` biểu thị business calendar, không chỉ format timestamp.

#### e. Quality status là dữ liệu, không phải exception duy nhất

Một số vấn đề cần raise để chặn transform; một số vấn đề cần ghi report/status để batch có thể partial/warning. Khi đọc code phải theo cả exception path và report path.

### 3.4. Cách điều tra một phiên bị thiếu

1. Xác định symbol, venue và ngày session địa phương.
2. Kiểm tra market bounds: phiên đó có settled tại cutoff chưa?
3. Kiểm tra provider response/landing và Bronze có row không.
4. Nếu Bronze có, đọc Silver quality/errors và canonicalization.
5. So source/timestamp/ingestion time với cutoff.
6. Kiểm tra có phải forming bar, holiday, suspension hoặc pre-listing không.
7. Xem reconcile decision và quality gate status.
8. Chỉ sau đó mới kết luận Gold/API thiếu do upstream hay do serving snapshot.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao không silent drop invalid rows?

Silent drop làm mất khả năng phân biệt “không có dữ liệu” với “dữ liệu bị loại”. Quality report/errors giữ counts và mẫu để người vận hành biết vấn đề nằm ở provider, parser hay business rule.

**Đánh đổi:** report/error objects tăng storage và cần giao diện/triage. Nhưng một hệ thống phản biện được cần bằng chứng lỗi, không chỉ frame đẹp.

### 4.2. Vì sao Reconcile là bước riêng?

Transform chỉ nhìn rows đang có; completeness/session correctness cần biết rows đáng lẽ có, calendar và cutoff. Tách reconcile giúp không nhồi logic lịch thị trường vào hàm clean OHLCV.

**Đánh đổi:** thêm stage và trạng thái phức tạp; phải tránh kiểm tra trùng và định nghĩa rõ source of truth cho từng check.

### 4.3. Vì sao không fill missing session bằng close trước?

Fill tạo số không đến từ provider và có thể làm model/quality tưởng dữ liệu thật. Với dữ liệu tài chính, “chưa xác minh” có giá trị hơn một giá nội suy không có provenance.

**Đánh đổi:** dashboard có thể có gap và coverage thấp; UI phải hiển thị missing/unknown rõ ràng.

### 4.4. Vì sao cache phải phân biệt full history/window?

Cache full frame giúp các layer đọc lặp nhanh; cache window riêng dưới cùng key gây mất semantics. Đây là trade-off giữa tốc độ và correctness của cache identity.

**Đánh đổi:** cần memory/invalidation phức tạp hơn; nhưng cache sai dữ liệu nguy hiểm hơn cache miss.

### 4.5. Khi nào Silver/Reconcile hiện tại không đủ?

- Cần calendar chính thức cho mọi venue nhưng metadata lịch chưa đầy đủ.
- Cần point-in-time correction và time travel hoàn chỉnh.
- Cần nhiều source đồng thời với consensus policy rõ ràng.
- Cần xử lý tick-level/event-time watermarks.
- Cần schema/quality contract tự động version hóa giữa nhiều engine.

Không nên chữa bằng cách nới tolerance hoặc fill missing hàng loạt; phải xác định thiếu capability nào.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| UTC date dùng thay session date | Bar lệch ngày ở thị trường khác múi giờ | Kiểm `session_days`/exchange timezone | “Timestamp lưu UTC, nhưng session day theo market calendar.” |
| Invalid row bị silent drop | Coverage giảm không giải thích | Đọc quality/error report | “Silver phải ghi count/reason/sample, không bỏ im lặng.” |
| Weekday bị coi là phiên chắc chắn | False missing trên ngày nghỉ | Kiểm `session_bounds` và market | “Weekday chỉ là probe candidate, không phải evidence.” |
| Forming bar bị dùng như settled | Feature/forecast sớm | Kiểm cutoff/available_at/settled bars | “Chỉ dùng observation đủ điều kiện tại cutoff.” |
| Silver cache stale | API đọc frame cũ sau write | Kiểm invalidate + manifest generation | “Write phải invalidate cache; cache không tự biết object đổi.” |
| Window cache tráo full history | Mã chỉ còn sáu tháng | So cache key và read path | “Partial frame không được lưu dưới identity của full symbol.” |
| Reconcile chỉ so ngày gần nhất | Lỗi lịch sử bị bỏ qua | Kiểm cửa sổ reconciliation | “Cần kiểm phạm vi phiên và nêu coverage.” |
| Source mismatch không ghi | Giá khác nhưng không biết nguồn | Kiểm source/version trong rows | “Source là evidence, không được bỏ khỏi Silver/Bronze.” |
| Restatement rebuild quá ngắn | Indicator/target cũ | So full rebuild với incremental | “Earliest affected session có thể lùi và nhãn phiên trước cũng đổi.” |
| WARNING bị gọi là PASS tuyệt đối | Demo nói mọi mã đúng | Đọc status/detail/sample | “WARNING cho phép đọc nhưng vẫn có phần chưa xác minh.” |
| Silver chạy Spark bị hiểu là chất lượng cao hơn | Không kiểm rules | So contract/output, không chỉ engine | “Engine thực thi không thay thế quality semantics.” |
| Dữ liệu issuer khác venue | Giá hợp lệ nhưng sai công ty | Kiểm instrument/source/market identity | “Hợp lệ số học chưa đủ; phải đúng issuer/venue.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “Bronze đã có OHLC hợp lệ, vì sao cần Silver?”**

Trả lời: Bronze kiểm input contract/plausibility; Silver chuẩn hóa session, dedupe theo nghiệp vụ, kiểm consistency và tạo quality output ổn định cho feature/model.

**Câu 2 — “Một ngày làm việc không có giá chắc chắn là lỗi provider đúng không?”**

Trả lời: Chưa chắc. Cần market calendar, holiday/suspension/pre-listing và provider evidence. Weekday chỉ là ứng viên kiểm tra.

**Câu 3 — “Tại sao không dùng UTC date cho đơn giản?”**

Trả lời: Một timestamp UTC có thể thuộc ngày giao dịch địa phương khác nhau giữa các venue. Session day phải theo exchange timezone/market hours để ghép đúng phiên.

**Câu 4 — “Reconcile có sửa dữ liệu thiếu không?”**

Trả lời: Không nên tự tạo close. Nó phân loại missing/unverified/mismatch và cung cấp evidence; policy publication mới quyết định pass/warning/fail.

**Câu 5 — “WARNING có nghĩa dữ liệu dùng được hay không?”**

Trả lời: Có thể được phép đọc theo policy, nhưng phải nêu phần cảnh báo và phạm vi chưa xác minh. WARNING không đồng nghĩa toàn bộ rows đúng.

**Câu 6 — “Nếu source trả hai giá khác nhau, Silver lấy giá nào?”**

Trả lời: Cần policy theo source/session/cutoff; không chọn tùy ý. Reconcile ghi mismatch để quality/catalog quyết định hoặc cách ly.

**Câu 7 — “Incremental Silver có thể bỏ qua các tháng cũ không?”**

Trả lời: Chỉ khi dependency chứng minh rows cũ không đổi. Restatement, canonicalization hoặc thay đổi contract có thể cần rebuild từ mốc sớm hơn hoặc full rebuild.

**Câu 8 — “Cache Silver có làm mất tính nhất quán không?”**

Trả lời: Có thể nếu không kiểm manifest/invalidate. Cache phải gắn generation và bị xóa sau write; window read không được ghi đè full-history cache.

**Câu 9 — “Silver có phải snapshot đã được approve không?”**

Trả lời: Không. Silver là tầng clean/intermediate. Snapshot approval là publication/catalog boundary sau Gold/quality.

**Câu 10 — “Dùng Spark thì có giải quyết lỗi session không?”**

Trả lời: Không. Spark/Pandas là engine; session calendar và business rules mới quyết định đúng/sai.

## 6. Quiz tự kiểm tra

### Câu 1 — Silver khác Bronze ở điểm nào?

A. Silver làm sạch/chuẩn hóa rows; Bronze giữ dữ liệu gần nguồn.
B. Silver là MySQL; Bronze là React.
C. Silver chỉ chứa model.
D. Hai tầng luôn giống nhau.

**Đáp án: A.**

**Giải thích đúng:** Silver tạo curated OHLCV và quality từ Bronze.

**Vì sao các lựa chọn khác sai:** B/C sai vai trò; D bỏ qua transform boundary.

### Câu 2 — Reconcile chủ yếu trả lời câu hỏi nào?

A. Chart dùng màu gì.
B. Phiên nào đáng lẽ có, đã settled chưa và các tầng/source có đồng thuận không.
C. Model nào nhiều layer hơn.
D. User nào đăng nhập.

**Đáp án: B.**

**Giải thích đúng:** Reconcile bổ sung calendar/cutoff/completeness cho transform.

**Vì sao các lựa chọn khác sai:** A/C/D không liên quan session/data agreement.

### Câu 3 — `high < close` nên được xử lý thế nào ở Silver?

A. Sửa `high = close` không ghi log.
B. Ghi invalid reason/count/evidence và áp dụng policy quality.
C. Đổi close thành zero.
D. Gửi thẳng Gold.

**Đáp án: B.**

**Giải thích đúng:** Không được silently mutate dữ liệu không có căn cứ.

**Vì sao các lựa chọn khác sai:** A tạo dữ liệu giả; C phá dữ liệu; D bỏ qua validation.

### Câu 4 — `ingestion_time` khác session day thế nào?

A. Không khác.
B. Ingestion là lúc nhận; session day là ngày giao dịch theo market calendar.
C. Ingestion luôn là ngày local.
D. Session day là thời điểm ghi JSON.

**Đáp án: B.**

**Giải thích đúng:** Hai mốc phục vụ provenance và business calendar khác nhau.

**Vì sao các lựa chọn khác sai:** A/C/D nhầm semantics timestamp.

### Câu 5 — Tình huống thứ Bảy không có row cổ phiếu

Kết luận nào đúng?

A. Chắc chắn provider lỗi.
B. Phải kiểm market calendar; không được suy ra lỗi chỉ từ weekday/weekend.
C. Fill close thứ Sáu.
D. Xóa symbol.

**Đáp án: B.**

**Giải thích đúng:** Cổ phiếu thường nghỉ cuối tuần; crypto có lịch khác.

**Vì sao các lựa chọn khác sai:** A thiếu evidence; C tạo dữ liệu; D quá mức.

### Câu 6 — Vì sao không cache window dưới key full history?

A. Vì Pandas không có cache.
B. Vì reader sau có thể tưởng symbol chỉ có rows của window.
C. Vì MySQL cấm cache.
D. Vì Airflow không đọc được.

**Đáp án: B.**

**Giải thích đúng:** Cache identity phải phản ánh phạm vi dữ liệu.

**Vì sao các lựa chọn khác sai:** A/C/D không phải nguyên nhân.

### Câu 7 — `changed_since` biểu thị gì?

A. Lúc browser mở trang.
B. Phiên sớm nhất có content có thể thay đổi và cần rebuild.
C. Luôn bằng ingestion time mới nhất.
D. Ngày tạo MySQL.

**Đáp án: B.**

**Giải thích đúng:** Đây là dependency boundary cho incremental write.

**Vì sao các lựa chọn khác sai:** A/C/D nhầm mốc vận hành với mốc ảnh hưởng dữ liệu.

### Câu 8 — Tình huống forming bar chưa settled

Có nên đưa vào Gold forecast không?

A. Có, vì timestamp đã tồn tại.
B. Chỉ khi contract/cutoff xác nhận đủ điều kiện; nếu chưa thì giữ unverified.
C. Có, nhưng đổi close thành close trước.
D. Có, nếu UI cần dữ liệu.

**Đáp án: B.**

**Giải thích đúng:** Forecast phải tôn trọng observation cutoff và session settlement.

**Vì sao các lựa chọn khác sai:** A/D đánh đồng tồn tại row với settled; C là nội suy.

### Câu 9 — Silver transform dùng Spark có nghĩa gì?

A. Dữ liệu tự động đúng hơn.
B. Engine thực thi có thể là Spark; business validation/contract vẫn phải áp dụng.
C. Không cần quality report.
D. Không cần Pandas schema.

**Đáp án: B.**

**Giải thích đúng:** Execution engine và data semantics là hai lớp khác nhau.

**Vì sao các lựa chọn khác sai:** A/C/D phóng đại vai trò Spark.

### Câu 10 — Restatement Bronze ảnh hưởng gì?

A. Không ảnh hưởng Silver/Gold.
B. Có thể ảnh hưởng session, indicators, target và snapshot; cần propagation/rebuild.
C. Chỉ ảnh hưởng CSS.
D. Chỉ ảnh hưởng chat.

**Đáp án: B.**

**Giải thích đúng:** Feature/label dependency lan truyền theo thời gian.

**Vì sao các lựa chọn khác sai:** A/C/D bỏ qua data pipeline.

### Câu 11 — WARNING nên được diễn giải thế nào?

A. Tất cả dữ liệu chắc chắn đúng.
B. Được phép theo policy nhưng có phần cảnh báo/chưa xác minh cần nêu rõ.
C. Luôn phải xóa batch.
D. Là model metric.

**Đáp án: B.**

**Giải thích đúng:** Status cần đi kèm detail và scope.

**Vì sao các lựa chọn khác sai:** A quá mạnh; C/D nhầm quality status.

### Câu 12 — Reconcile có nên fill missing session bằng previous close không?

A. Có để chart liền.
B. Không; phải giữ missing/unverified và dùng policy publication.
C. Có nếu giá không đổi.
D. Có nếu Gemini đồng ý.

**Đáp án: B.**

**Giải thích đúng:** Previous close là dữ liệu của phiên khác, không phải observation mới.

**Vì sao các lựa chọn khác sai:** A/C tạo giả định; D không phải evidence.

### Câu 13 — Tại sao cần kiểm source/issuer ngoài OHLC hợp lệ?

A. Giá hợp lệ số học nhưng có thể là issuer/venue khác.
B. Để tăng file count.
C. Để chọn CSS.
D. Không cần.

**Đáp án: A.**

**Giải thích đúng:** Semantic identity quan trọng như numeric validity.

**Vì sao các lựa chọn khác sai:** B/C không liên quan; D bỏ qua rủi ro ticker collision.

### Câu 14 — Nếu Silver cache không invalidate sau write, lỗi nào có thể xảy ra?

A. API đọc frame cũ dù object đã cập nhật.
B. Provider tự sửa lại.
C. Airflow tự commit.
D. MySQL tự xóa.

**Đáp án: A.**

**Giải thích đúng:** Process memory không tự biết object storage đổi.

**Vì sao các lựa chọn khác sai:** B/C/D không phải hành vi cache.

### Câu 15 — Debug phiên thiếu nên bắt đầu ở đâu?

A. Frontend CSS.
B. Session/market bounds → Bronze/landing → Silver quality → reconcile → snapshot.
C. LLM prompt.
D. Xóa MinIO.

**Đáp án: B.**

**Giải thích đúng:** Đi từ nguồn và boundary dữ liệu đến serving, giữ bằng chứng.

**Vì sao các lựa chọn khác sai:** A/C không phải data source; D phá evidence.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “Silver làm sạch và chuẩn hóa rows Bronze; Reconcile kiểm tra câu hỏi rộng hơn: phiên nào đáng lẽ có, đã settled chưa, source/cutoff và các tầng có đồng thuận không. Timestamp UTC không đồng nghĩa session day địa phương. Missing không được nội suy thành close trước. Quality phải ghi reason/count, cache phải invalidate, và restatement lịch sử phải lan truyền tới Silver/Gold từ earliest affected session.”
