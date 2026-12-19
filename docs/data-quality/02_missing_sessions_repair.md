# 02 — Phiên thiếu và Session Repair

> **Mục tiêu:** hiểu vì sao một phiên bị coi là thiếu, khi nào được gọi là `no_trade`, khi nào phải giữ `unresolved`, và `session_repair` sửa dữ liệu như thế nào mà không tạo giá giả.

## 1. Tóm tắt 30 giây và bài toán thực tế

Một symbol không có bar ở một ngày không tự động nghĩa là provider lỗi. Hệ thống phải xét market calendar, session bounds, cutoff, dữ liệu của các mã cùng venue và phản hồi provider độc lập. `session_repair` chỉ hỏi lại những ngày có evidence là cần kiểm tra; provider phải chứng minh có bar hoặc đã quan sát envelope nhưng không có giao dịch. Nếu chưa chứng minh được, status là `unresolved` và mã bị giữ khỏi publish.

```text
Gold/Silver coverage
       ↓
market sessions + session_bounds + cutoff
       ↓
missing_by_venue / probe empty dates
       ↓
fetch_missing(primary → fallback)
       ├─ valid bar → available → optional repair
       ├─ provider envelope proves no bar → no_trade
       ├─ provider error/no evidence → unresolved/source_error
       └─ conflict/invalid → repair error, không ghi
```

## 2. Mental model và luồng dữ liệu

### 2.1. Gap là lý do hỏi nguồn, không phải bằng chứng đã giao dịch

```mermaid
flowchart TD
    C["Coverage hiện tại"] --> G["Missing candidate"]
    G --> K["Market/venue/session bounds"]
    K --> P["Query provider độc lập"]
    P -->|bar hợp lệ| A["available"]
    P -->|envelope quan sát + không bar| N["no_trade"]
    P -->|error/không đủ envelope| U["unresolved/source error"]
    A --> R["dry-run hoặc apply repair"]
    R --> B["Bronze → Silver → Gold → verify"]
```

### 2.2. Các tập ngày cần phân biệt

- **observed:** đã thấy row thuộc session trong layer.
- **confirmed/settled:** row đủ điều kiện và cutoff đã qua.
- **candidate gap:** ngày thị trường có evidence nhưng symbol chưa confirmed.
- **no_trade:** provider thành công, envelope bao phủ ngày, không có bar hợp lệ.
- **unresolved:** chưa đủ evidence để nói có giao dịch hay không.
- **source error:** provider/query thất bại.

`missing_by_venue()` chỉ dùng ngày đã có evidence của venue; không lấy ngày giao dịch của thị trường khác để ép vào symbol.

### 2.3. Session repair đọc/ghi gì?

| Bước | Đọc | Kết quả |
|---|---|---|
| Coverage | Gold/Silver window | observed và confirmed sessions |
| Market probe | representative symbols cùng venue | phát hiện ngày toàn thị trường có thể trống |
| Provider fetch | primary provider rồi fallback | raw candidates + source evidence |
| Candidate filter | session day, volume, duplicate close, cutoff | chỉ giữ bar đáng tin |
| Dry-run | không ghi | available/no_trade/unresolved/error report |
| Apply | Bronze + rebuild Silver/Gold | repaired rows + post-rebuild verification |

### 2.4. Provider envelope evidence

Một response sparse nhưng thành công có thể chứng minh một khoảng envelope: provider trả các bar trước và sau ngày cần hỏi, cho thấy ngày nằm trong phạm vi quan sát nhưng không có bar. Với mã giao dịch thưa như PVE/PXS, đây là cách phân biệt `no_trade` với outage.

Nếu provider trả lỗi hoặc không đủ biết phạm vi, không được gắn `no_trade`. Phải giữ `source_errors`/`unresolved`.

### 2.5. Candidate filtering

`candidates()`:

- kiểm đúng symbol;
- chuẩn hóa timestamp/session day;
- loại flat placeholder không volume;
- xử lý nhiều row cùng session;
- nếu close mâu thuẫn thì raise lỗi;
- ưu tiên daily opening stamp khi các close trùng;
- kiểm session settled trước khi trả candidate.

Không lấy last quote tùy ý để làm daily close. Candidate phải giữ receipt/source/price cùng nhau để downstream có thể đối chiếu.

### 2.6. Dry-run và apply

Dry-run trả report nhưng không ghi. Apply chỉ nên chạy khi `available` có bar hợp lệ:

```text
apply:
  Bronze.append(frame, lineage=session_repair)
  rebuild Silver từ found - 1 day
  rebuild Gold từ vùng ảnh hưởng
  đọc lại Gold
  kiểm settled + provider/Gold mismatch
  ghi repaired nếu pass
```

Nếu post-rebuild mismatch hoặc session chưa confirmed, repair phải báo lỗi thay vì coi như thành công. Repair không chỉnh prediction đã công bố và không tự đổi catalog snapshot.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Coverage/repair | [`backend/app/services/session_repair.py`](../../backend/app/services/session_repair.py) |
| Session days/timezone | [`backend/app/lakehouse/exchange_timezone.py`](../../backend/app/lakehouse/exchange_timezone.py), [`market_hours.py`](../../backend/app/lakehouse/market_hours.py) |
| Settled bars | [`backend/app/services/forecast_scoring.py`](../../backend/app/services/forecast_scoring.py) |
| Layer mismatch | [`backend/app/services/publication_quality.py`](../../backend/app/services/publication_quality.py) |
| Rebuild jobs | [`backend/app/pipelines/worker.py`](../../backend/app/pipelines/worker.py) |
| Tests | [`backend/tests/test_session_repair.py`](../../backend/tests/test_session_repair.py) |
| CLI/docs | [`docs/ohlcv_audit_runbook.md`](../ohlcv_audit_runbook.md) |

### Pattern cần hiểu

- `missing_by_venue` không cross-market holiday.
- `_probe_empty_dates` chỉ probe tối đa representative symbols; không biến weekday thành giao dịch chắc chắn.
- `fetch_missing(..., return_evidence=True)` trả frame, failures và evidence.
- `apply=False` là read-only safety boundary.
- `apply=True` luôn propagate Bronze → Silver → Gold rồi verify lại.
- Provider fallback chỉ tra remaining days, tránh coi response partial là complete.

## 4. Tư duy thiết kế và trade-off

### Vì sao không tự tạo bar cho ngày thiếu?

Vì close/volume giả làm sai mọi downstream và không có provenance. Missing rõ ràng có thể xử lý; fake data khó phát hiện hơn và làm audit mất ý nghĩa.

### Vì sao mã thanh khoản thấp có thể `no_trade`?

Nếu provider thành công và response envelope bao phủ khoảng cần kiểm, ngày không có bar là evidence no-trade hợp lệ. Điều này giữ mã có lịch giao dịch thưa mà không ép daily candle.

### Vì sao unresolved chặn publish?

Unresolved nghĩa hệ thống chưa biết ngày đó là no-trade hay thiếu dữ liệu. Cho phép publish sẽ biến giới hạn hạ tầng thành tuyên bố dữ liệu đầy đủ.

### Khi nào repair không đủ?

- Provider đã restate giá nhưng query repair không lấy được lịch sử đủ rộng.
- Session calendar sai hoặc issuer mapping sai.
- Nhiều source mâu thuẫn không có policy chọn receipt.
- Cần sửa dữ liệu đã nằm trong snapshot committed và phải tạo snapshot mới.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi/điểm gãy | Trả lời ngắn |
|---|---|
| Thứ bảy thiếu bar | Không kết luận lỗi; xét market calendar/venue. |
| Provider trả empty | Không gọi no_trade nếu không có envelope/evidence. |
| Mã giao dịch thưa | Provider sparse envelope có thể chứng minh no_trade. |
| Apply repair có sửa prediction không? | Không; chỉ rebuild dữ liệu và verify, prediction/scoring có lifecycle riêng. |
| Vì sao rebuild từ `found - 1 day`? | Feature/target ở boundary có thể phụ thuộc phiên trước. |
| Nhiều close cùng session | Nếu không cùng giá hoặc không xác định opening stamp, reject để điều tra. |
| Có thể dùng giá mới nhất thay ngày thiếu? | Không, sai session và sai provenance. |
| Repair thành công nghĩa snapshot đã đổi? | Không; cần Quality/Catalog publication riêng. |

**Câu hỏi gài:** “PVE/PXS thiếu nhiều ngày, có phải dữ liệu hỏng?”

> Chưa được kết luận như vậy. Đây là mã giao dịch thưa; cần source evidence. Nếu provider chứng minh envelope nhưng không có bar thì `no_trade`; nếu không có evidence thì `unresolved` và giữ mã.

## 6. Quiz tự kiểm tra

### Câu 1 — Gap có nghĩa gì?

A. Chắc chắn có giao dịch bị mất.
B. Lý do để hỏi lại nguồn, chưa phải bằng chứng giao dịch.
C. Giá bằng phiên trước.
D. Model fail.

**Đáp án: B.**

**Giải thích đúng:** Missing cần calendar/source evidence.

**Vì sao lựa chọn khác sai:** A suy diễn; C tạo dữ liệu; D nhầm layer.

### Câu 2 — `no_trade` hợp lệ khi nào?

A. Provider timeout.
B. Provider thành công và envelope bao phủ ngày nhưng không có bar.
C. Bronze rỗng.
D. UI không hiển thị.

**Đáp án: B.**

**Giải thích đúng:** No-trade cần evidence quan sát.

**Vì sao lựa chọn khác sai:** A/D là hạ tầng/UI; C không đủ bằng chứng.

### Câu 3 — `unresolved` nghĩa gì?

A. Chắc chắn thị trường nghỉ.
B. Chưa đủ bằng chứng để phân loại gap.
C. Dữ liệu đúng.
D. Row invalid đã sửa.

**Đáp án: B.**

**Giải thích đúng:** Unresolved nên giữ/chặn publish.

**Vì sao lựa chọn khác sai:** A/C/D vượt quá trạng thái.

### Câu 4 — Vì sao không cross-market holiday?

A. Lịch VN/US/JP không giống nhau.
B. Để tăng CPU.
C. Vì React cấm.
D. Vì Parquet không có date.

**Đáp án: A.**

**Giải thích đúng:** Ngày giao dịch của venue khác nhau.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 5 — `apply=False` làm gì?

A. Ghi Bronze.
B. Chỉ kiểm tra/report, không ghi.
C. Xóa Gold.
D. Commit snapshot.

**Đáp án: B.**

**Giải thích đúng:** Dry-run là safety boundary.

**Vì sao lựa chọn khác sai:** A/C/D là side effect khác.

### Câu 6 — Apply repair phải làm gì sau fetch?

A. Chỉ ghi Bronze.
B. Bronze → rebuild Silver/Gold → đọc lại và verify.
C. Đổi status thành pass.
D. Sửa prediction.

**Đáp án: B.**

**Giải thích đúng:** Derived layers phải nhất quán với input mới.

**Vì sao lựa chọn khác sai:** A chưa propagation; C/D che lỗi.

### Câu 7 — Tại sao giữ source evidence?

A. Để biết provider có quan sát envelope/no-trade/error.
B. Để UI chọn màu.
C. Để train model.
D. Để đổi symbol.

**Đáp án: A.**

**Giải thích đúng:** Evidence là cơ sở phân loại gap.

**Vì sao lựa chọn khác sai:** B/C/D không phải mục tiêu.

### Câu 8 — Nếu có hai close mâu thuẫn cùng session?

A. Lấy trung bình.
B. Raise/reject để điều tra.
C. Lấy giá cao hơn.
D. Bỏ qua timestamp.

**Đáp án: B.**

**Giải thích đúng:** Không có policy chứng minh giá nào đúng.

**Vì sao lựa chọn khác sai:** A/C tạo dữ liệu; D mất session semantics.

### Câu 9 — PVE/PXS thiếu phiên nên nói gì?

A. Chắc chắn sai.
B. Mã giao dịch thưa; cần provider envelope evidence.
C. Fill bằng close trước.
D. Xóa khỏi universe.

**Đáp án: B.**

**Giải thích đúng:** Illiquid symbol cần policy no-trade/unresolved.

**Vì sao lựa chọn khác sai:** A/C/D quá mức.

### Câu 10 — Vì sao repair query thêm lead-in days?

A. Để chứng minh observation envelope.
B. Để tạo dữ liệu thêm.
C. Để tăng số rows report.
D. Để bỏ cutoff.

**Đáp án: A.**

**Giải thích đúng:** Một request quá hẹp khó chứng minh ngày đầu tiên nằm trong phạm vi quan sát.

**Vì sao lựa chọn khác sai:** B/C/D không đúng mục đích.

### Câu 11 — `settled_bars` dùng để làm gì?

A. Xác định row đủ điều kiện coi là phiên đã chốt.
B. Tính màu chart.
C. Chọn model.
D. Tạo UUID.

**Đáp án: A.**

**Giải thích đúng:** Repair không dùng forming bar như confirmed close.

**Vì sao lựa chọn khác sai:** B/C/D khác layer.

### Câu 12 — Repair thành công có tự đổi snapshot không?

A. Có.
B. Không; cần quality/catalog commit.
C. Có nếu API 200.
D. Có nếu cache invalidate.

**Đáp án: B.**

**Giải thích đúng:** Data repair và publication tách lifecycle.

**Vì sao lựa chọn khác sai:** C/D không phải publication.

### Câu 13 — Vì sao repair từ `found - 1 day`?

A. Để sửa boundary feature/label phụ thuộc phiên trước.
B. Để xóa một ngày.
C. Vì provider chỉ trả một ngày.
D. Vì MySQL yêu cầu.

**Đáp án: A.**

**Giải thích đúng:** Target next-session của row trước có thể đổi.

**Vì sao lựa chọn khác sai:** B/C/D sai semantics.

### Câu 14 — Provider error nên được phân loại thế nào?

A. no_trade.
B. source_error/unresolved.
C. PASS.
D. Fill price.

**Đáp án: B.**

**Giải thích đúng:** Không có response thì không chứng minh no-trade.

**Vì sao lựa chọn khác sai:** A/C/D che hạ tầng/data uncertainty.

### Câu 15 — Debug missing session bắt đầu ở đâu?

A. CSS.
B. session calendar/cutoff → coverage → provider evidence → repair report.
C. LLM.
D. Xóa Bronze.

**Đáp án: B.**

**Giải thích đúng:** Đi theo evidence path.

**Vì sao lựa chọn khác sai:** A/C không phải source; D mất bằng chứng.

## Ghi nhớ trước khi thuyết trình

> “Gap chỉ là lý do hỏi lại nguồn, chưa phải bằng chứng đã có giao dịch. `no_trade` cần provider envelope chứng minh; lỗi nguồn hoặc thiếu envelope là `unresolved/source_error`. Session repair có dry-run và apply; apply phải đi Bronze → Silver → Gold rồi verify, không tự tạo giá, không tự commit snapshot và không sửa prediction.”
