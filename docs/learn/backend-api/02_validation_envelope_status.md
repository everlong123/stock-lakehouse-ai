# 02 — Pydantic, envelope và HTTP status

> **Mục tiêu:** hiểu validation request, response envelope và ý nghĩa các status code chính.

## 1. Tóm tắt 30 giây và bài toán thực tế

Pydantic models mô tả contract input/output ở boundary. FastAPI validate path/query/body trước handler; request sai thường trả 422. Response thành công dùng `{success, data, message}` qua `ok()`. Error cũng giữ envelope gần giống với code/request_id/detail để frontend biết cần hiển thị gì.

## 2. Mental model và luồng dữ liệu

```text
HTTP path/query/body
   ↓ FastAPI/Pydantic validation
invalid → 422 {success:false, message, detail}
valid
   ↓ endpoint/service
success → 200 {success:true, data, message}
domain/HTTP error → status phù hợp + code/request_id/detail
```

### Status thường gặp

| Status | Ý nghĩa |
|---:|---|
| 200 | Request xử lý thành công ở application. |
| 401 | Thiếu/không hợp lệ identity/owner header ở route cần nó. |
| 403 | Không đủ quyền, ví dụ train API token. |
| 404 | Không có resource/data phù hợp. |
| 409 | Conflict, ví dụ ghi ngoài managed catalog/đụng trạng thái. |
| 422 | Input validation không đạt. |
| 500 | Unhandled server error, chi tiết ở log/request id. |
| 503/504 | Service unavailable/timeout theo endpoint. |

### Envelope

```json
{"success": true, "data": {}, "message": null}
```

Frontend `ApiEnvelope<T>` dùng generic để typed `data`, nhưng TypeScript không tự validate JSON runtime.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Envelope helpers | [`backend/app/schemas/common.py`](../../backend/app/schemas/common.py) |
| Stock request schema | [`backend/app/schemas/stock.py`](../../backend/app/schemas/stock.py) |
| Forecast schema | [`backend/app/schemas/forecasting.py`](../../backend/app/schemas/forecasting.py) |
| Backtest schema | [`backend/app/schemas/backtesting.py`](../../backend/app/schemas/backtesting.py) |
| Validation handler | [`backend/app/main.py`](../../backend/app/main.py) |
| Frontend envelope/error | [`frontend/src/api/client.ts`](../../frontend/src/api/client.ts) |

### Pattern cần hiểu

- `BaseModel`/`Field` đặt type/default/bounds.
- `RequestValidationError` lấy `loc/msg/type` và trả 422.
- `ok(data, message)` tạo success envelope.
- `fail(message)` tạo failure envelope.
- Domain exception map class name thành error code và giữ request id.

## 4. Tư duy thiết kế và trade-off

### Vì sao validate ở server?

Frontend có thể bị bypass; API được gọi từ script/Agent/client khác. Server là boundary tin cậy để kiểm field/range/permission.

### Vì sao envelope thống nhất?

Frontend không cần đoán shape từng endpoint và có thể hiển thị message/error thống nhất. Đổi lại payload thêm một lớp `data` và phải giữ contract ổn định.

### Vì sao 422 khác 500?

422 là request người dùng không đạt contract; 500 là server không xử lý được dù input có thể hợp lệ. Phân biệt giúp debug và UX đúng.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| TypeScript type đủ validate JSON? | Không, chỉ compile-time; cần contract/runtime/integration tests nếu cần. |
| 422 có nghĩa backend crash? | Không, thường validation trước handler. |
| 200 có nghĩa data fresh? | Không, kiểm timestamp/version. |
| 500 detail có trả stack trace? | Không nên; server log giữ detail, client nhận message chung/request id. |
| 403 train API | Token vận hành thiếu/sai; không nên để frontend giữ secret. |

**Câu hỏi gài:** “Tại sao không trả mọi lỗi bằng 200 với `success=false`?”

> HTTP status vẫn mang semantics cho proxy/client/monitoring; envelope bổ sung application detail. Dùng 200 cho mọi lỗi làm monitoring và retry/UX khó phân biệt.

## 6. Quiz tự kiểm tra

### Câu 1 — Pydantic dùng để gì?

A. Mô tả/validate request/response fields.
B. Vẽ chart.
C. Lưu MinIO.
D. Chạy Airflow.

**Đáp án: A.**

**Giải thích đúng:** Pydantic là boundary schema.

**Vì sao lựa chọn khác sai:** B/C/D khác module.

### Câu 2 — 422 thường là gì?

A. Validation error.
B. Successful forecast.
C. MySQL port.
D. GZip.

**Đáp án: A.**

**Giải thích đúng:** Input không đạt model/rule.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Success envelope có gì?

A. success/data/message.
B. Chỉ error.
C. Chỉ SQL.
D. Chỉ HTML.

**Đáp án: A.**

**Giải thích đúng:** `ok()` chuẩn hóa response.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — 403 train endpoint nghĩa gì?

A. Thiếu/sai operator token.
B. Symbol không có giá.
C. Frontend loading.
D. MinIO partition.

**Đáp án: A.**

**Giải thích đúng:** `require_training_access` dùng constant-time compare.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — 404 khác 422 thế nào?

A. 404 resource/data không có; 422 input không hợp lệ.
B. Hai cái giống nhau.
C. 404 luôn server crash.
D. 422 luôn MySQL.

**Đáp án: A.**

**Giải thích đúng:** Hai failure boundary khác nhau.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — `detail` của 422 thường chứa gì?

A. loc/msg/type errors.
B. Model weights.
C. Gold rows.
D. CSS.

**Đáp án: A.**

**Giải thích đúng:** Handler trích metadata validation.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Generic `ApiEnvelope<T>` giúp gì?

A. Typed data compile-time.
B. Runtime auth.
C. SQL transaction.
D. Airflow retry.

**Đáp án: A.**

**Giải thích đúng:** Không tự runtime validate.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Vì sao error có request_id?

A. Nối client message với server logs.
B. Chọn ticker.
C. Tạo snapshot.
D. Tính MAE.

**Đáp án: A.**

**Giải thích đúng:** Observability.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — 500 client nên thấy gì?

A. Message an toàn + request id, không stack trace.
B. Password.
C. Toàn bộ traceback.
D. Giá zero.

**Đáp án: A.**

**Giải thích đúng:** Không leak nội bộ.

**Vì sao lựa chọn khác sai:** B/C/D nguy hiểm/sai.

### Câu 10 — HTTP status và envelope có thể cùng tồn tại không?

A. Có, status cho protocol, envelope cho application detail.
B. Không.
C. Chỉ frontend.
D. Chỉ MySQL.

**Đáp án: A.**

**Giải thích đúng:** Hai lớp bổ trợ.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — 409 thường là gì?

A. Conflict state.
B. Validation field.
C. CSS.
D. Model score.

**Đáp án: A.**

**Giải thích đúng:** Ví dụ managed pipeline ghi ngoài policy/head conflict.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Field bounds nên enforce ở đâu?

A. Server schema/engine, frontend có thể mirror UX.
B. Chỉ frontend.
C. Chỉ prompt.
D. Chỉ CSS.

**Đáp án: A.**

**Giải thích đúng:** Client không đáng tin cậy.

**Vì sao lựa chọn khác sai:** B/C/D không đủ.

### Câu 13 — `fail()` trả gì?

A. success=false,data=null,message.
B. Gold data.
C. Model.
D. Cookie.

**Đáp án: A.**

**Giải thích đúng:** Standard failure shape.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — 503/504 nên phân biệt với offline thế nào?

A. Server đã/đang không phục vụ; client đọc status/message cụ thể.
B. Luôn cùng 422.
C. Luôn data đúng.
D. Luôn frontend bug.

**Đáp án: A.**

**Giải thích đúng:** Error mapping có giá trị chẩn đoán.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Schema + status + envelope tạo contract; không lớp nào một mình chứng minh data correctness.
B. 200 là đủ.
C. TypeScript là runtime validator.
D. 422 là server crash.

**Đáp án: A.**

**Giải thích đúng:** Cần cả protocol/data verification.

**Vì sao lựa chọn khác sai:** B/C/D sai.
