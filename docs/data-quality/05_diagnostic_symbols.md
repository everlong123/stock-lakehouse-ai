# 05 — Báo cáo chẩn đoán và năm mã bị giữ lại

> **Mục tiêu:** trình bày chính xác vì sao `NSC`, `PVE`, `PXS`, `SGT`, `PARA` bị giữ lại trong lần chẩn đoán 18/12/2026, đồng thời biết điều gì đã được chứng minh và điều gì vẫn cần xác minh.
>
> **Cảnh báo phạm vi:** mẫu chẩn đoán 18 mã được chủ đích chọn để có cả mã gặp vấn đề. Không được suy rộng tỷ lệ của mẫu thành tỷ lệ lỗi toàn universe.

## 1. Tóm tắt 30 giây và bài toán thực tế

Trong báo cáo chẩn đoán ngày 18/12/2026, 13 mã được duyệt và 5 mã bị giữ lại. Năm mã không có cùng một nguyên nhân:

| Mã | Quan sát được | Cách diễn giải đúng hiện tại |
|---|---|---|
| `NSC` | Thiếu phiên 15 và 16/12/2026 | Coverage gap cần đối chiếu calendar/provider; chưa được gọi là giá sai. |
| `PVE` | Thiếu các phiên 14–17/12/2026 | Mã giao dịch thưa; cần source envelope để phân biệt `no_trade` và unresolved. |
| `PXS` | Thiếu các phiên 14–17/12/2026 | Tương tự mã VN giao dịch thưa; cần kiểm SSI/provider và issuer. |
| `SGT` | Thiếu phiên 11 và 17/12/2026 | Gap cần xác minh; phần lịch sử trước mốc lakehouse có thể là earlier history, không phải internal gap. |
| `PARA` | 14/74 rows bị plausibility filter: 13 open và 1 low bất thường | Bị giữ vì dữ liệu/scale có dấu hiệu bất thường; có evidence split-contaminated history, không được tự rescale. |

Câu trả lời phản biện ngắn:

> “Năm mã bị giữ vì hai nhóm lý do khác nhau: bốn mã cần xác minh session coverage/provider evidence; PARA bị chặn bởi plausibility/scale discontinuity. Hệ thống giữ lại để không biến thiếu bằng chứng hoặc giá bất thường thành dữ liệu được công bố. Hiện chưa đủ bằng chứng để gọi bốn mã thiếu phiên là dữ liệu sai.”

## 2. Mental model và luồng chẩn đoán

### 2.1. Từ report aggregate đến quyết định từng mã

```mermaid
flowchart TD
    A["Full audit / diagnostic report"] --> B["Symbol-level issues"]
    B --> C{"Loại vấn đề"}
    C -->|missing sessions| R["session_repair + provider evidence"]
    C -->|invalid/plausibility| P["quarantine + raw evidence + scale/source audit"]
    C -->|layer mismatch| L["Bronze/Silver/Gold/session trace"]
    R --> D{"Đã đủ bằng chứng?"}
    P --> D
    L --> D
    D -->|yes| Q["rebuild/quality recheck"]
    D -->|no| H["giữ mã khỏi snapshot"]
    Q --> S["Catalog decision mới"]
```

### 2.2. Nguyên tắc “giữ lại”

Giữ mã lại không đồng nghĩa xóa mã hoặc khẳng định mã sai. Nó có nghĩa:

- không đưa mã vào snapshot mới nếu evidence chưa đủ;
- giữ raw/quality/diagnostic details;
- cho phép repair/reingest/rebuild sau khi có source evidence;
- tránh ảnh hưởng xấu lan sang Gold, model, forecast và web.

### 2.3. NSC

Báo cáo ghi thiếu phiên 15 và 16/12/2026. Tests cho NSC thể hiện các nguyên tắc:

- missing_by_venue chỉ tạo gap dựa trên ngày đã có evidence của venue;
- provider fallback có thể thử Yahoo rồi SSI cho phần remaining;
- candidate phải đúng symbol/session/settled/volume;
- apply repair phải rebuild Bronze → Silver → Gold và verify.

**Điều đã biết:** tại thời điểm chẩn đoán, coverage chưa đủ để duyệt mã.

**Điều chưa được phép kết luận:** hai ngày đó chắc chắn có giao dịch bị mất hoặc chắc chắn là ngày nghỉ. Cần source/calendar evidence.

### 2.4. PVE và PXS

PVE/PXS là mã Việt Nam giao dịch thưa. Tài liệu audit ghi Yahoo có thể không phục vụ ticker `.VN`, trong khi SSI có bar ở những phiên thực sự giao dịch. Session repair có test riêng cho sparse provider:

```text
provider trả bar ở Friday và Friday tuần sau
→ các ngày nằm trong envelope nhưng không có bar có thể là no_trade
→ không tạo daily candle cho ngày đó
```

**Điều đã biết:** thiếu các phiên 14–17/12 trong sample.

**Cách trình bày đúng:**

- kiểm tra SSI/provider envelope;
- nếu response thành công bao phủ khoảng và không có bar: `no_trade`;
- nếu provider lỗi/không đủ envelope: `unresolved/source_error`;
- chỉ repair khi có bar hợp lệ;
- không fill bằng close trước.

### 2.5. SGT

SGT khớp Yahoo ở các phiên giao nhau; Yahoo có lịch sử sâu hơn mốc lakehouse bắt đầu lưu. Vì vậy phải tách:

- **earlier history:** provider có dữ liệu trước mốc hệ thống bắt đầu lưu;
- **internal gap:** khoảng thiếu nằm trong phạm vi lakehouse đã cam kết/đang audit;
- **current missing session:** phiên mới chưa settled/provider chưa phát hành.

Báo cáo ghi thiếu 11 và 17/12/2026. Cần đối chiếu market calendar/provider response trước khi nói đây là lỗi data.

### 2.6. PARA

PARA khác bốn mã còn lại. Plausibility report loại 14/74 dòng, gồm 13 giá mở cửa và 1 giá thấp nhất bị đánh dấu bất thường. Code có hai cơ chế liên quan:

1. **Plausibility reference:** tách `floor` và `magnitude` để không nhầm penny instrument với unit error.
2. **Scale repair detector:** kiểm local jump và global span để phát hiện lịch sử lẫn nhiều price scale do reverse split/restatement.

Tài liệu code ghi PARA có các scale thay đổi mạnh và split events; scale-repair detector được thiết kế để detect chứ không rewrite giá. Rescale thủ công sẽ tạo giá provider chưa từng công bố, làm mất provenance.

**Cách xử lý đúng:**

- giữ raw rows/evidence;
- cách ly dòng/mã theo quality policy;
- kiểm split/source/history;
- chọn re-ingest từ provider hoặc exclusion khỏi aggregate/model window;
- không “sửa” giá bằng cách nhân/chia tùy ý.

## 3. Bản đồ code và pattern trọng tâm

| Trách nhiệm | File |
|---|---|
| Full-history audit | [`backend/scripts/audit_ohlcv.py`](../../backend/scripts/audit_ohlcv.py) |
| Session repair | [`backend/app/services/session_repair.py`](../../backend/app/services/session_repair.py) |
| Session repair tests | [`backend/tests/test_session_repair.py`](../../backend/tests/test_session_repair.py) |
| Quality gate | [`backend/app/core/quality_gate.py`](../../backend/app/core/quality_gate.py) |
| Plausibility | [`backend/app/lakehouse/plausibility.py`](../../backend/app/lakehouse/plausibility.py) |
| Scale detection | [`backend/app/lakehouse/scale_repair.py`](../../backend/app/lakehouse/scale_repair.py) |
| Session trace | [`backend/app/services/session_trace.py`](../../backend/app/services/session_trace.py) |
| Diagnostic report | [`docs/audits/NGHIEM_THU_2026-12-18.md`](../audits/NGHIEM_THU_2026-12-18.md) |
| Operational runbook | [`docs/ohlcv_audit_runbook.md`](../ohlcv_audit_runbook.md) |

### Pattern cần hiểu

- `repair_sessions(..., apply=False)` là read-only diagnosis; `apply=True` mới ghi/rebuild.
- `source_evidence` phân biệt observed/no-trade/error.
- `unresolved` được tính sau khi trừ `found` và `checked_no_trade`.
- `scale_repair` detect và report, không mutate stored prices.
- Diagnostic JSON giữ issue/warning/missing/repaired/no_trade để catalog/session trace dùng lại.

## 4. Tư duy thiết kế và trade-off

### Vì sao giữ mã thay vì ép publish?

Một mã chưa có đủ evidence có thể làm coverage/snapshot bị hiểu sai và làm model học từ khoảng trống giả. Giữ mã cho phép hệ thống phục vụ phần approved mà không đánh đổi tính trung thực.

**Trade-off:** số mã được duyệt thấp hơn, UI có missing và cần quy trình repair/provider audit.

### Vì sao PARA không được rescale?

Giá trong kho phải truy được về provider. Rescale tạo giá không từng xuất hiện trong source, làm mất ý nghĩa audit. Đúng hơn là giữ evidence, xác định split/source hoặc loại khỏi model window.

### Vì sao không gọi PVE/PXS là lỗi ngay?

Illiquid symbol có thể không có bar ở nhiều ngày. Nếu provider đã quan sát envelope và không có bar, đó là no-trade hợp lệ. Chỉ khi thiếu evidence hoặc provider trả mismatch mới nâng mức lỗi.

### Khi nào báo cáo này không đủ?

- Chỉ có sample 18 mã, không đại diện toàn universe.
- Provider độc lập chưa hoàn tất toàn bộ do hạ tầng.
- Lịch trading/suspension/issuer correction chưa xác minh.
- Diagnostic snapshot có thể thay đổi sau lần repair/reingest.

## 5. Điểm gãy và câu hỏi phản biện

| Mã/điểm | Câu trả lời ngắn |
|---|---|
| NSC | Thiếu 15–16/12; cần calendar/provider evidence, chưa gọi giá sai. |
| PVE | Mã giao dịch thưa; kiểm SSI envelope để phân biệt no_trade/unresolved. |
| PXS | Tương tự PVE; source/issuer và phiên VN cần được xác nhận. |
| SGT | Thiếu 11/17; phân biệt earlier history với internal gap và kiểm provider. |
| PARA | 14/74 rows bị plausibility filter; có dấu hiệu scale/split, không rescale thủ công. |
| 5 mã bị giữ | Giữ là bảo vệ publication, không phải xóa hay kết luận mọi dữ liệu sai. |
| 961/966 được duyệt | Chỉ là phạm vi snapshot lần đo, không phải accuracy hay tỷ lệ lỗi thị trường. |
| 692/272/2 | Là kết quả full audit ngày 18/12, cần nêu thời điểm/phạm vi. |

**Câu hỏi gài:** “Tại sao PARA bị giữ còn mã thiếu phiên chỉ cần repair?”

> Hai loại vấn đề khác nhau. Mã thiếu phiên cần source/calendar evidence và có thể repair nếu provider trả bar. PARA có dấu hiệu price-scale discontinuity/plausibility; không được tạo giá mới bằng rescale, nên phải điều tra split/source hoặc loại khỏi window/model.

## 6. Quiz tự kiểm tra

### Câu 1 — “Giữ lại một mã” nghĩa là gì?

A. Xóa mã.
B. Không đưa vào snapshot mới khi evidence chưa đủ, giữ details để điều tra.
C. Giá chắc chắn sai.
D. Dùng giá phiên trước.

**Đáp án: B.**

**Giải thích đúng:** Hold-out là publication safety decision.

**Vì sao lựa chọn khác sai:** A mất dữ liệu; C quá mức; D tạo giá giả.

### Câu 2 — NSC thiếu hai phiên nên kết luận gì?

A. Chắc chắn provider mất giá.
B. Coverage gap cần calendar/provider evidence.
C. Chắc chắn no_trade.
D. Xóa Silver.

**Đáp án: B.**

**Giải thích đúng:** Missing chưa phân loại được nguyên nhân.

**Vì sao lựa chọn khác sai:** A/C chưa có evidence; D quá mức.

### Câu 3 — PVE/PXS cần kiểm gì trước?

A. SSI/provider envelope và lịch giao dịch thưa.
B. CSS.
C. LSTM.
D. Xóa mọi ngày thiếu.

**Đáp án: A.**

**Giải thích đúng:** Sparse symbols cần phân biệt no_trade với unresolved.

**Vì sao lựa chọn khác sai:** B/C/D không giải quyết coverage evidence.

### Câu 4 — SGT có lịch sử Yahoo sâu hơn lakehouse nghĩa gì?

A. Mọi ngày trước mốc là internal gap.
B. Có thể là earlier_history, không tự động là gap hệ thống.
C. Giá Yahoo luôn sai.
D. Phải fill history.

**Đáp án: B.**

**Giải thích đúng:** Phạm vi audit phải xét mốc bắt đầu lưu.

**Vì sao lựa chọn khác sai:** A/C/D suy diễn.

### Câu 5 — PARA bị loại 14/74 rows vì gì?

A. Chỉ vì không có dữ liệu.
B. 13 open và 1 low bị plausibility đánh dấu bất thường.
C. Vì frontend lỗi.
D. Vì Airflow timeout.

**Đáp án: B.**

**Giải thích đúng:** Đây là quality/plausibility evidence cụ thể.

**Vì sao lựa chọn khác sai:** A/C/D không phải quan sát báo cáo.

### Câu 6 — Có nên rescale PARA bằng tay?

A. Có để model chạy.
B. Không; tạo giá provider chưa từng công bố và mất provenance.
C. Có nếu chart cần.
D. Có nếu LLM nói.

**Đáp án: B.**

**Giải thích đúng:** Scale repair detect/report, không mutate dữ liệu.

**Vì sao lựa chọn khác sai:** A/C/D ưu tiên vẻ ngoài hơn correctness.

### Câu 7 — `no_trade` cần gì?

A. Chỉ một weekday không có row.
B. Provider thành công và envelope bao phủ ngày nhưng không có bar.
C. MinIO timeout.
D. UI null.

**Đáp án: B.**

**Giải thích đúng:** No-trade cần evidence quan sát.

**Vì sao lựa chọn khác sai:** A/C/D không đủ.

### Câu 8 — Full audit 692/272/2 là gì?

A. Accuracy model.
B. PASS/FAIL/WARNING snapshot của một lần audit.
C. Tỷ lệ provider đúng.
D. Tỷ lệ sinh lời.

**Đáp án: B.**

**Giải thích đúng:** Phải nêu thời điểm/phạm vi/giới hạn.

**Vì sao lựa chọn khác sai:** A/C/D nhầm metric.

### Câu 9 — 961/966 được duyệt chứng minh gì?

A. 99,48% giá đúng.
B. Snapshot lần đo có 961 mã approved.
C. 5 mã chắc chắn sai.
D. Model đạt 99,48%.

**Đáp án: B.**

**Giải thích đúng:** Approval coverage khác accuracy.

**Vì sao lựa chọn khác sai:** A/C/D vượt bằng chứng.

### Câu 10 — Nếu provider repair trả lỗi thì mã nào?

A. no_trade.
B. unresolved/source_error và giữ mã.
C. PASS.
D. Fill close.

**Đáp án: B.**

**Giải thích đúng:** Không có response không chứng minh no-trade.

**Vì sao lựa chọn khác sai:** A/C/D che uncertainty.

### Câu 11 — Vì sao diagnostic sample không suy rộng toàn universe?

A. Nó chỉ có mẫu chủ đích 18 mã.
B. Vì JSON không đọc được.
C. Vì có quá nhiều chart.
D. Vì MySQL.

**Đáp án: A.**

**Giải thích đúng:** Sampling bias/phạm vi là giới hạn rõ trong report.

**Vì sao lựa chọn khác sai:** B/C/D không phải lý do.

### Câu 12 — Session repair apply có đủ để publish mã không?

A. Có luôn.
B. Không; cần post-rebuild verification và quality/catalog decision.
C. Có nếu Bronze ghi được.
D. Có nếu API 200.

**Đáp án: B.**

**Giải thích đúng:** Repair và publication tách bước.

**Vì sao lựa chọn khác sai:** C/D không đủ evidence.

### Câu 13 — PARA có phải chỉ là penny stock không?

A. Có.
B. Không; vấn đề là price-scale/split-contaminated history và model plausibility.
C. Có nếu close nhỏ.
D. Không có vấn đề.

**Đáp án: B.**

**Giải thích đúng:** Scale history và split events mới là điểm chính.

**Vì sao lựa chọn khác sai:** A/C giản lược sai; D phủ nhận evidence.

### Câu 14 — Câu trình bày đúng về 5 mã là gì?

A. “Năm mã đều có giá sai.”
B. “Bốn mã cần xác minh coverage/source; PARA có plausibility/scale issue, nên đều chưa được publish.”
C. “Năm mã bị xóa.”
D. “Năm mã không giao dịch.”

**Đáp án: B.**

**Giải thích đúng:** Phân biệt nguyên nhân và mức bằng chứng.

**Vì sao lựa chọn khác sai:** A/D kết luận quá mức; C sai lifecycle.

### Câu 15 — Khi bị hỏi “vấn đề còn tồn tại không?”

A. “Không, vì có report.”
B. “Có: snapshot report còn FAIL/coverage/read errors và provider full-universe chưa hoàn tất; các mã bị giữ để không ép dữ liệu lỗi đi tiếp.”
C. “Không, vì API 200.”
D. “Chỉ cần dùng LLM.”

**Đáp án: B.**

**Giải thích đúng:** Đây là câu trả lời trung thực theo bằng chứng hiện tại.

**Vì sao lựa chọn khác sai:** A/C/D không phản ánh giới hạn.

## Ghi nhớ trước khi thuyết trình

> “Vấn đề vẫn còn ở phạm vi báo cáo 18/12: 272 mã FAIL, 17 lỗi đọc, 16 mã có row invalid và 105 coverage differences; đây là snapshot của một lần audit, không phải mọi mã đều sai. NSC/PVE/PXS/SGT bị giữ vì thiếu phiên cần source/calendar evidence; PARA bị giữ vì plausibility và scale discontinuity. Giữ mã là để không ép dữ liệu chưa chứng minh đi vào snapshot, không phải xóa hay kết luận quá mức.”
