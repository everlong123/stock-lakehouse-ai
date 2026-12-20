# 01 — OHLCV và Quality Gate

> **Mục tiêu:** giải thích vì sao một row OHLCV bị giữ lại, khác nhau giữa invalid data và missing data, và Quality Gate quyết định PASS/WARNING/FAIL như thế nào.

## 1. Tóm tắt 30 giây và bài toán thực tế

OHLCV hợp lệ không chỉ là có đủ cột. Một daily bar cần có open/high/low/close/volume hợp lý, timestamp thuộc đúng symbol/session, không phải placeholder và không tạo mâu thuẫn giữa các tầng. Bronze giữ raw evidence; Silver loại khỏi dữ liệu phân tích nếu invalid; Quality Gate giữ lại report/decision để mã lỗi không bị ép vào snapshot.

```text
provider row
   ↓
Bronze giữ raw + rejection evidence
   ↓
Silver kiểm OHLCV/session
   ↓
Quality Gate:
  integrity · freshness · layer agreement · source · forming bar
   ↓
PASS / WARNING / FAIL / UNAVAILABLE
```

Báo cáo 18/12/2026 ghi nhận 16 mã có row OHLCV không hợp lệ, 105 khác biệt coverage và 17 lỗi đọc. Đây là lý do quality vẫn là vấn đề hiện tại; không thể nói mọi lỗi đã biến mất.

## 2. Mental model và luồng dữ liệu

### 2.1. Row invalid khác symbol bị giữ lại

```mermaid
flowchart TD
    R["Raw OHLCV"] --> B["Bronze evidence"]
    B --> V{"OHLCV/session valid?"}
    V -->|yes| S["Silver/Gold candidate"]
    V -->|no| Q["quarantine + quality report"]
    S --> G["Quality Gate"]
    Q --> G
    G --> P["publication decision"]
```

Row invalid không bị xóa để làm đẹp báo cáo. Nó bị loại khỏi Silver/Gold nhưng raw/reason vẫn giữ để điều tra.

### 2.2. Các quy tắc chính

- `high >= open` và `high >= close`.
- `low <= open` và `low <= close`.
- `high >= low`.
- `volume >= 0`.
- Giá/volume hữu hạn, không NaN/infinity.
- Mỗi tầng Silver/Gold tối đa một daily bar sau canonicalize.
- Không dùng placeholder flat quote không có volume như một giao dịch thật.
- Giá bất thường phải đối chiếu scale lịch sử/source, không tự sửa.

### 2.3. Quality Gate giữ bằng chứng gì?

Quality Gate lưu trạng thái, số symbol đã kiểm tra, số failed/warned, offenders, details, `checked_at`, provider batch và Airflow run id. Bảy nhóm kiểm tra gồm tính hợp lý, layer agreement, integrity, freshness, source agreement, forming snapshot và provider comparison theo mẫu.

Một check `unavailable` nghiêm trọng hơn `failed`: failed cho biết có vấn đề nhìn thấy; unavailable nghĩa hệ thống chưa biết kết quả. Không được biến unavailable thành passed.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Plausibility/reference price | [`backend/app/lakehouse/plausibility.py`](../../backend/app/lakehouse/plausibility.py) |
| Bronze rejection | [`backend/app/lakehouse/bronze.py`](../../backend/app/lakehouse/bronze.py) |
| Quality checks/report | [`backend/app/core/quality_gate.py`](../../backend/app/core/quality_gate.py) |
| Quality history/service | [`backend/app/services/quality_gate_service.py`](../../backend/app/services/quality_gate_service.py) |
| Publication quality | [`backend/app/services/publication_quality.py`](../../backend/app/services/publication_quality.py) |
| Full audit script | [`backend/scripts/audit_ohlcv.py`](../../backend/scripts/audit_ohlcv.py) |
| Quality tests | [`backend/tests/test_audit_ohlcv.py`](../../backend/tests/test_audit_ohlcv.py), [`test_plausibility.py`](../../backend/tests/test_plausibility.py) |

### Pattern cần hiểu

- `CheckResult` là kết quả một check, không phải verdict toàn hệ thống.
- `QualityGateReport` aggregate các check và lấy mức nghiêm trọng nhất.
- `offenders` là danh sách giới hạn để report không phình vô hạn; không có nghĩa chỉ những mã đó tồn tại.
- Rejection report và quality report khác nhau: một cái nói row bị loại, một cái nói batch/symbol có đủ điều kiện publish không.

## 4. Tư duy thiết kế và trade-off

### Vì sao không ép dữ liệu lỗi đi tiếp?

Một row sai volume/open có thể làm sai rolling indicator, forecast, backtest và snapshot. Giữ raw nhưng chặn curated layer tạo khả năng điều tra mà không nhiễm downstream.

**Trade-off:** coverage giảm, dashboard có gap và vận hành phải xử lý quarantine. Nhưng fill bằng giá cũ/zero làm dữ liệu trông đầy đủ giả tạo.

### Vì sao quality có WARNING?

Không phải mọi cảnh báo đều đủ mạnh để chặn toàn batch. WARNING cho phép serving theo policy nhưng phải giữ details và phạm vi chưa xác minh.

### Khi nào Quality Gate chưa đủ?

Quality Gate không chứng minh provider đúng tuyệt đối, không chứng minh model sinh lời và không thay thế audit độc lập. Provider comparison chỉ kiểm tra sample/window; cần ghi rõ coverage.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Câu trả lời ngắn |
|---|---|
| Volume bằng 0 | Không tự kết luận lỗi; xem symbol/source/session. Nhưng row placeholder flat không được coi là bar thật. |
| Open bất thường | Giữ raw, chạy plausibility/reference và kiểm split/unit/source; không tự sửa giá. |
| Quality Gate pass | Chỉ nói các check trong phạm vi đã pass, không nói toàn bộ dữ liệu hay model đúng. |
| Unavailable check | Là “chưa biết”, nghiêm trọng hơn fail nhìn thấy; cần retry/điều tra hạ tầng. |
| Row invalid | Quarantine khỏi Silver/Gold nhưng giữ Bronze evidence và reason. |
| Một mã FAIL | Không suy ra mọi mã fail; snapshot có thể partial nhưng phải công bố coverage. |

**Câu hỏi gài:** “Tại sao không thay row lỗi bằng close phiên trước?”

> Vì đó là một giá không đến từ provider của phiên đang xét, phá provenance và có thể làm sai indicator/forecast. Hệ thống giữ missing/invalid evidence để xử lý, không tạo dữ liệu giả.

## 6. Quiz tự kiểm tra

### Câu 1 — OHLCV hợp lệ tối thiểu cần gì?

A. Chỉ có close.
B. Quan hệ OHLC hợp lý, volume không âm, giá hữu hạn và đúng session.
C. Chỉ có timestamp.
D. Chỉ cần API trả 200.

**Đáp án: B.**

**Giải thích đúng:** Numeric validity và semantic/session validity đều cần.

**Vì sao lựa chọn khác sai:** A/C thiếu trường; D chỉ là HTTP availability.

### Câu 2 — Row invalid được xử lý thế nào?

A. Xóa khỏi mọi nơi.
B. Giữ raw evidence, loại khỏi curated layer và ghi reason/report.
C. Đổi thành zero.
D. Gửi cho frontend.

**Đáp án: B.**

**Giải thích đúng:** Vừa bảo toàn điều tra vừa ngăn nhiễm downstream.

**Vì sao lựa chọn khác sai:** A mất bằng chứng; C tạo dữ liệu giả; D sai boundary.

### Câu 3 — `high < close` là gì?

A. Row cần điều tra/invalid.
B. Luôn là split hợp lệ.
C. Giá mới nhất.
D. Warning UI בלבד.

**Đáp án: A.**

**Giải thích đúng:** Vi phạm quan hệ OHLC cơ bản.

**Vì sao lựa chọn khác sai:** B không có bằng chứng; C/D không phải semantics.

### Câu 4 — `unavailable` khác `failed` thế nào?

A. Không khác.
B. Failed biết có lỗi; unavailable chưa thực hiện/không thu được kết quả.
C. Unavailable luôn pass.
D. Failed chỉ là warning.

**Đáp án: B.**

**Giải thích đúng:** Unavailable là thiếu kiến thức, không phải sạch.

**Vì sao lựa chọn khác sai:** A/C/D làm giảm mức nghiêm trọng.

### Câu 5 — Quality Gate có chứng minh model tốt không?

A. Có.
B. Không; nó kiểm dữ liệu/publication, model cần đánh giá riêng.
C. Có nếu PASS.
D. Có nếu chart đẹp.

**Đáp án: B.**

**Giải thích đúng:** Data quality và predictive performance khác nhau.

**Vì sao lựa chọn khác sai:** A/C/D đánh đồng các lớp kiểm chứng.

### Câu 6 — Volume bằng 0 nên luôn làm gì?

A. Đổi thành volume phiên trước.
B. Kiểm source/placeholder/session và policy; không tự fill.
C. Xóa symbol.
D. Đổi close thành zero.

**Đáp án: B.**

**Giải thích đúng:** Volume zero có thể có semantics khác nhau; cần evidence.

**Vì sao lựa chọn khác sai:** A/C/D tạo dữ liệu hoặc kết luận quá mức.

### Câu 7 — Vì sao lưu `offenders` có giới hạn?

A. Để che lỗi.
B. Để report không phình; details/count vẫn cần cho phạm vi.
C. Để giảm số lỗi thật.
D. Vì chỉ có một mã lỗi.

**Đáp án: B.**

**Giải thích đúng:** Payload cần kiểm soát nhưng không được thay đổi semantics.

**Vì sao lựa chọn khác sai:** A/C/D không đúng mục tiêu.

### Câu 8 — Warning có được đọc không?

A. Theo policy có thể được, nhưng phải hiển thị cảnh báo/phạm vi.
B. Luôn bị xóa.
C. Luôn chắc chắn đúng.
D. Là model score.

**Đáp án: A.**

**Giải thích đúng:** WARNING là trạng thái có điều kiện.

**Vì sao lựa chọn khác sai:** B/C/D nhầm status.

### Câu 9 — Giá mở bất thường nên sửa ngay bằng median?

A. Có.
B. Không; giữ evidence và điều tra unit/split/provider/reference.
C. Có nếu UI lỗi.
D. Có nếu LLM đề xuất.

**Đáp án: B.**

**Giải thích đúng:** Median không phải giá giao dịch thật.

**Vì sao lựa chọn khác sai:** A/C/D tạo giá không provenance.

### Câu 10 — Full audit cho biết gì?

A. Mọi giá chắc chắn đúng.
B. Các check nội bộ và coverage trong lần audit.
C. Model sinh lời.
D. Provider không bao giờ sửa lịch sử.

**Đáp án: B.**

**Giải thích đúng:** Full audit vẫn có phạm vi/thời điểm/giới hạn.

**Vì sao lựa chọn khác sai:** A/C/D vượt quá bằng chứng.

### Câu 11 — PASS của Silver có nghĩa Gold đã publish?

A. Có.
B. Không; Quality/Catalog còn là các boundary sau đó.
C. Có nếu Parquet tồn tại.
D. Có nếu Airflow xanh.

**Đáp án: B.**

**Giải thích đúng:** Transform, quality và publication tách nhau.

**Vì sao lựa chọn khác sai:** C/D không đủ.

### Câu 12 — Vì sao không fill missing bằng previous close?

A. Vì previous close luôn sai.
B. Vì đó không phải quan sát của phiên thiếu và phá provenance.
C. Vì React không cho phép.
D. Vì MySQL cấm.

**Đáp án: B.**

**Giải thích đúng:** Missing phải giữ missing/unverified.

**Vì sao lựa chọn khác sai:** A quá tuyệt đối; C/D sai layer.

### Câu 13 — 16 mã invalid trong audit nghĩa gì?

A. Toàn bộ 966 mã sai.
B. Có 16 mã có row invalid trong phạm vi audit; cần xem chi tiết.
C. 16 row chắc chắn là provider lỗi.
D. 16 model fail.

**Đáp án: B.**

**Giải thích đúng:** Report theo symbol/row và cần phân loại nguyên nhân.

**Vì sao lựa chọn khác sai:** A/C/D suy diễn.

### Câu 14 — Quality report nên lưu gì?

A. Chỉ boolean.
B. Status, counts, offenders, details, checked_at và run context.
C. Chỉ screenshot.
D. Chỉ close.

**Đáp án: B.**

**Giải thích đúng:** Audit cần evidence và tái lập.

**Vì sao lựa chọn khác sai:** A/C/D thiếu thông tin.

### Câu 15 — Câu trả lời đúng khi bị hỏi “dữ liệu có thật không?”

A. API 200 nên chắc chắn thật.
B. Đã đối chiếu các layer/check trong phạm vi nào; provider độc lập và audit có giới hạn gì.
C. LLM nói đúng.
D. MinIO là database nên thật.

**Đáp án: B.**

**Giải thích đúng:** Cần nêu bằng chứng, phạm vi và giới hạn.

**Vì sao lựa chọn khác sai:** A/C/D không phải verification.

## Ghi nhớ trước khi thuyết trình

> “Quality Gate không ép dữ liệu lỗi đi tiếp. Row invalid được giữ raw để điều tra, loại khỏi Silver/Gold và ghi reason. PASS/WARNING/FAIL là decision trong phạm vi các check đã chạy; unavailable nghĩa chưa biết. Không fill missing bằng giá cũ, không suy ra model tốt từ quality pass, và luôn nêu phạm vi/thời điểm của audit.”
