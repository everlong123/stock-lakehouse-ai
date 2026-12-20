# 04 — Lineage và Session Trace

> **Mục tiêu:** lần được một Gold row từ serving ngược về Silver, Bronze, landing, source và catalog; hiểu session trace dùng để điều tra một phiên, prediction và version chứ không chỉ hiển thị giá.

## 1. Tóm tắt 30 giây và bài toán thực tế

Lineage trả lời “dữ liệu này đến từ đâu và qua những bước nào?”. Session trace trả lời “ở phiên/mã cụ thể này, row nào được dùng, source nào, version nào, quality ra sao và có forecast nào liên quan?”. Trong hệ thống, Gold manifest giữ input ranges/Silver inputs/benchmark inputs; Catalog giữ member decision/snapshot; `session_trace.py` ghép các thông tin đó thành báo cáo read-only.

```text
API/Gold row
   ↓ version + session
Gold manifest
   ├─ contract / row checksum / indicators
   ├─ silver_inputs
   ├─ benchmark_inputs
   └─ input_ranges
        ↓
Silver manifest/quality
   ├─ bronze_inputs
   ├─ quality status
   └─ source/version
        ↓
Bronze version/partition + landing reference
        ↓
Catalog member + snapshot + decision
        ↓
Prediction evidence / session trace
```

## 2. Mental model và luồng dữ liệu

### 2.1. Lineage không chỉ là một đường dẫn file

```mermaid
flowchart LR
    SRC["Provider/source"] --> LAND["Bronze landing"]
    LAND --> BR["Bronze version"]
    BR --> SI["Silver manifest"]
    SI --> GV["Gold version"]
    GV --> MEM["Catalog member/snapshot"]
    GV --> API["Serving/API"]
    GV --> PRED["Prediction evidence"]
```

Mỗi cạnh cần metadata đủ để biết version/input/range. Một path mới nhất không thay thế lineage vì path có thể là candidate, restatement hoặc object không còn được reference.

### 2.2. Session trace đọc/ghi gì?

`session_trace.trace(symbol, version=None, day=None)` là read-only. Nó:

1. lấy history các version được snapshot/prediction/current publish tham chiếu;
2. chọn version cụ thể hoặc current;
3. đọc Gold manifest và chọn partition chứa ngày;
4. lấy Gold row, prices, indicators, source, timestamps, checksum;
5. đọc upstream Silver manifest/quality và Bronze version;
6. nếu catalog bật, lấy forecast rows cùng `data_version`.

Không có bước nào tự sửa dữ liệu hoặc tự publish.

### 2.3. Các lớp bằng chứng trong trace

| Lớp | Trường/bằng chứng | Câu hỏi |
|---|---|---|
| Serving | `version`, `snapshot`, `decision` | API được phép đọc bản nào? |
| Gold | prices, indicators, row checksum, contract | Gold row là gì? |
| Session | `session`, `bar_at`, `received_at` | Row thuộc phiên nào/nhận lúc nào? |
| Inputs | `silver_inputs`, `benchmark_inputs`, `input_ranges` | Gold phụ thuộc input nào? |
| Silver | manifest, quality, source refs | Silver đã xử lý ra sao? |
| Bronze | partition/version/checksum/observations | Raw evidence là gì? |
| Prediction | model, target, input_data_end | Có forecast nào dùng version này? |

### 2.4. Column lineage

Gold schema có `LINEAGE` mapping feature/column về nguồn hoặc nhóm transform. Session trace trả column lineage cho các fields có trong contract. Điều này giúp giải thích một cột như `market_return` phụ thuộc benchmark, còn `sma_20` phụ thuộc close history.

Column lineage không phải chứng minh giá trị đúng; nó là map dependency để biết kiểm tra tiếp ở đâu.

### 2.5. Incident và session trace

Nếu một mã bị giữ:

```text
trace(symbol, version, missing/affected day)
  → decision/issues/warnings/missing
  → Gold row/missing match count
  → Silver quality + Bronze refs
  → source/landing evidence
  → prediction/forecast evidence nếu có
```

Nếu không có Gold row, trace vẫn phải trả version/history/decision và lý do thiếu nếu catalog details có. Không được tạo row trace giả để làm đủ report.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Session trace | [`backend/app/services/session_trace.py`](../../backend/app/services/session_trace.py) |
| Snapshot observability | [`backend/app/services/snapshot_status.py`](../../backend/app/services/snapshot_status.py) |
| Catalog lineage endpoint | [`backend/app/api/v1/endpoints/quality.py`](../../backend/app/api/v1/endpoints/quality.py) |
| Gold contract/lineage | [`backend/app/lakehouse/gold_schema.py`](../../backend/app/lakehouse/gold_schema.py), [`contracts.py`](../../backend/app/lakehouse/contracts.py) |
| Catalog evidence | [`backend/app/lakehouse/catalog.py`](../../backend/app/lakehouse/catalog.py) |
| Frontend trace panel | [`frontend/src/components/quality/SessionTrace.tsx`](../../frontend/src/components/quality/SessionTrace.tsx), [`SnapshotPanel.tsx`](../../frontend/src/components/quality/SnapshotPanel.tsx) |

### Pattern cần hiểu

- `history()` chỉ đưa version được reference bởi snapshot/prediction/current, không list mù mọi object.
- `upstream()` kiểm version/reference trước khi đọc Silver/Bronze; legacy path có điều kiện match chặt.
- `contracts.digest(match)` tạo row checksum cho trace.
- `read_version`/manifest là replay boundary; current path không thay historical version.
- Trace read-only; sửa dữ liệu dùng repair/reingest/rebuild/publish workflow khác.

## 4. Tư duy thiết kế và trade-off

### Vì sao cần session trace?

Báo cáo aggregate nói có bao nhiêu mã fail nhưng không trả lời tại sao một session cụ thể thiếu/lệch. Trace nối row, version, input, quality và prediction để phản biện có bằng chứng.

**Đánh đổi:** query phức tạp, nhiều storage/SQL reads và có thể chậm; nhưng audit row-level cần thông tin đó.

### Vì sao lineage có thể thiếu ở legacy data?

Catalog/manifest được thêm/nâng cấp theo thời gian; Gold cũ có thể thiếu input_ranges/contract/version. Trace phải báo matched legacy/thiếu bằng chứng, không bịa lineage hồi tố.

### Khi nào session trace chưa đủ?

- Landing bị xóa hoặc retention mất raw evidence.
- Provider không còn trả cùng lịch sử.
- Receipt/source identity không đầy đủ.
- Nhiều process đã ghi đè mà không giữ version.
- Cần trace từng transform cell nhưng chỉ có column-level lineage.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Có Gold row nhưng thiếu Bronze ref | Legacy/missing lineage; không tuyên bố full provenance. |
| Trace current khác forecast | Dùng prediction data_version để replay, không current. |
| Row checksum khớp | Chỉ integrity của row match, không chứng minh source đúng. |
| Trace không có session | Không có row/không resolve được day; giữ missing evidence. |
| Catalog disabled | Có thể dùng published/archive local nhưng publication evidence hạn chế, phải nói rõ. |
| Prediction evidence thiếu | Không tự gắn forecast; truy theo data_version/prediction record nếu còn. |

**Câu hỏi gài:** “Có lineage rồi có thể bỏ Quality Gate không?”

> Không. Lineage cho biết nguồn và dependency; Quality Gate đánh giá validity/freshness/agreement/publication. Biết dữ liệu đến từ đâu không có nghĩa dữ liệu đó đúng hoặc đủ điều kiện đọc.

## 6. Quiz tự kiểm tra

### Câu 1 — Lineage trả lời câu hỏi gì?

A. Dữ liệu đến từ đâu/qua input nào.
B. Model chắc chắn tốt.
C. UI màu gì.
D. User nào mở chart.

**Đáp án: A.**

**Giải thích đúng:** Lineage là provenance/dependency.

**Vì sao lựa chọn khác sai:** B là model evaluation; C/D không phải data lineage.

### Câu 2 — Session trace có ghi sửa dữ liệu không?

A. Có.
B. Không, read-only observability.
C. Có khi API 200.
D. Có khi checksum sai.

**Đáp án: B.**

**Giải thích đúng:** Trace chỉ tổng hợp bằng chứng.

**Vì sao lựa chọn khác sai:** Repair/rebuild là workflow khác.

### Câu 3 — Trace Gold row về Bronze cần gì?

A. Version/input ranges/manifests.
B. Chỉ mtime.
C. Chỉ symbol.
D. Chỉ CSS.

**Đáp án: A.**

**Giải thích đúng:** Version references nối các tầng.

**Vì sao lựa chọn khác sai:** B/C không đủ định danh; D không liên quan.

### Câu 4 — Column lineage chứng minh gì?

A. Feature phụ thuộc nguồn/transform nào.
B. Giá chắc chắn đúng.
C. Snapshot đã pass.
D. Model sinh lời.

**Đáp án: A.**

**Giải thích đúng:** Lineage là dependency, không phải validity/performance.

**Vì sao lựa chọn khác sai:** B/C/D thuộc checks khác.

### Câu 5 — Nếu Gold row không tồn tại trong ngày trace?

A. Tạo row null thành close.
B. Trả missing/match count và evidence available.
C. Lấy current close.
D. Bỏ qua.

**Đáp án: B.**

**Giải thích đúng:** Trace trung thực trạng thái thiếu.

**Vì sao lựa chọn khác sai:** A/C tạo dữ liệu; D mất audit.

### Câu 6 — Vì sao history không list mọi object?

A. Chỉ cần versions có reference/publish/prediction để replay an toàn.
B. Vì MinIO không có list.
C. Vì React cấm.
D. Vì checksum không cần.

**Đáp án: A.**

**Giải thích đúng:** History theo reference tránh nhầm orphan.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Trace current khác forecast version nên chọn gì để tái hiện forecast?

A. Current.
B. Prediction `data_version`.
C. Mtime lớn nhất.
D. Random version.

**Đáp án: B.**

**Giải thích đúng:** Forecast input identity là data_version.

**Vì sao lựa chọn khác sai:** A có thể đã đổi; C/D không có semantics.

### Câu 8 — Legacy lineage thiếu thì nên làm gì?

A. Bịa input ref.
B. Ghi rõ thiếu/legacy evidence và không claim full provenance.
C. Xóa row.
D. Đổi checksum.

**Đáp án: B.**

**Giải thích đúng:** Chống bịa quan trọng hơn report đầy đủ giả.

**Vì sao lựa chọn khác sai:** A/D sai integrity; C mất dữ liệu.

### Câu 9 — Row checksum khớp nghĩa là gì?

A. Row match reference content.
B. Provider đúng tuyệt đối.
C. Model đúng.
D. Không cần quality.

**Đáp án: A.**

**Giải thích đúng:** Integrity hẹp hơn correctness.

**Vì sao lựa chọn khác sai:** B/C/D vượt phạm vi.

### Câu 10 — Trace cần `decision` để làm gì?

A. Biết version có PASS/WARNING/FAIL trong snapshot.
B. Tính SMA.
C. Chọn provider.
D. Đổi currency.

**Đáp án: A.**

**Giải thích đúng:** Decision là publication/quality context.

**Vì sao lựa chọn khác sai:** B/C/D khác layer.

### Câu 11 — Nếu Bronze ref tồn tại nhưng source khác expected?

A. Bỏ qua.
B. Ghi mismatch/điều tra issuer/source identity.
C. Đổi source field.
D. Lấy median.

**Đáp án: B.**

**Giải thích đúng:** Provenance mismatch là vấn đề dữ liệu.

**Vì sao lựa chọn khác sai:** A/C/D che hoặc tạo evidence giả.

### Câu 12 — Trace có thay Quality Gate không?

A. Có.
B. Không; trace observability, gate publication quality.
C. Có nếu có checksum.
D. Có nếu UI hiển thị.

**Đáp án: B.**

**Giải thích đúng:** Hai trách nhiệm khác nhau.

**Vì sao lựa chọn khác sai:** C/D không thay check aggregate.

### Câu 13 — Vì sao trace có thể chậm?

A. Nó nối SQL/catalog, manifest và nhiều object inputs.
B. Vì CSS.
C. Vì model luôn train.
D. Vì không có index.

**Đáp án: A.**

**Giải thích đúng:** Row-level audit cần nhiều reads.

**Vì sao lựa chọn khác sai:** B/C/D không phải nguyên nhân chính.

### Câu 14 — Prediction evidence nối gì?

A. Forecast với snapshot/version/input evidence.
B. UI với CSS.
C. Bronze với Airflow UI בלבד.
D. User với provider key.

**Đáp án: A.**

**Giải thích đúng:** Evidence giúp forecast replay/scoring.

**Vì sao lựa chọn khác sai:** B/C/D sai phạm vi.

### Câu 15 — Câu trả lời đúng khi lineage thiếu?

A. “Không sao, chắc đúng.”
B. “Bằng chứng lineage thiếu ở phần này; cần kiểm tra audit/legacy/version trước khi claim tái lập đầy đủ.”
C. “Xóa mã.”
D. “Dùng LLM suy ra.”

**Đáp án: B.**

**Giải thích đúng:** Nêu giới hạn bằng chứng.

**Vì sao lựa chọn khác sai:** A/D bịa; C quá mức.

## Ghi nhớ trước khi thuyết trình

> “Session trace là read-only report nối Gold row với contract, input ranges, Silver manifest, Bronze version, catalog decision và prediction evidence. Lineage cho biết dependency, checksum cho biết integrity, Quality Gate cho biết publication quality; không cái nào thay thế hai cái còn lại.”
