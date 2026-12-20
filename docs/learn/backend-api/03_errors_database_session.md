# 03 — Error handling và Database session

> **Mục tiêu:** hiểu exception handler FastAPI và vòng đời SQLAlchemy session trong một request.

## 1. Tóm tắt 30 giây và bài toán thực tế

`get_db()` tạo session từ shared engine, yield cho endpoint/service, commit nếu không exception, rollback nếu có exception và close trong finally. FastAPI `main.py` có handler cho HTTPException, RequestValidationError, domain exception và unhandled Exception. Nhờ vậy transaction không bị bỏ dở và client nhận lỗi có cấu trúc.

## 2. Mental model và luồng dữ liệu

```text
request
  → get_db(): create session
  → endpoint/service SQL work
  ├─ success → session.commit()
  ├─ exception → session.rollback(); re-raise
  └─ finally → session.close()
        ↓
exception handler → envelope/code/request_id/status
```

### Database engine

`get_engine()` tạo SQLAlchemy engine lazy với `pool_pre_ping=True`, `pool_recycle=3600`, connect timeout 10s. `get_session_factory()` dùng `autoflush=False`, `autocommit=False`, `expire_on_commit=False`.

### Error classes

- HTTPException → HTTP code/detail.
- RequestValidationError → 422 field/model errors.
- `StockLakehouseError` → domain status/message và derived code.
- Unhandled Exception → log exception, client nhận 500 `INTERNAL_ERROR`.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| DB engine/session | [`backend/app/database/session.py`](../../backend/app/database/session.py) |
| FastAPI handlers | [`backend/app/main.py`](../../backend/app/main.py) |
| Domain exceptions | [`backend/app/core/exceptions.py`](../../backend/app/core/exceptions.py) |
| DB dependency | [`backend/app/api/dependencies.py`](../../backend/app/api/dependencies.py) |
| ORM models | [`backend/app/database/models/`](../../backend/app/database/models/) |
| Repositories | [`backend/app/database/repositories/`](../../backend/app/database/repositories/) |

### Pattern cần hiểu

- Generator dependency `yield session` biểu diễn resource lifecycle.
- Rollback phải xảy ra trước re-raise.
- `pool_pre_ping` không thay business retry/transaction handling.
- Session close ở finally kể cả commit/rollback failure.
- Health check `SELECT 1` cache 5 giây, không phải data-quality check.

## 4. Tư duy thiết kế và trade-off

### Vì sao commit ở dependency cuối request?

Đảm bảo service/repository dùng cùng session và commit/rollback tập trung. Đổi lại transaction có thể kéo dài bằng request nếu service làm việc nặng; các batch/long job nên có lifecycle riêng.

### Vì sao rollback khi exception?

Không để transaction dở dang/connection pool giữ state lỗi. Rollback không undo object writes MinIO đã xảy ra ngoài SQL.

### Vì sao health cache?

Tránh mỗi request tạo timeout/SELECT 1. Đổi lại trạng thái có thể trễ vài giây; health không thay quality gate.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Commit failure | Exception/rollback/close; cần log và retry có kiểm soát. |
| DB down | `pool_pre_ping`/health phát hiện; endpoint lỗi phù hợp. |
| Session leak | finally close bảo vệ resource. |
| MinIO write + DB rollback | Không rollback object tự động; cần reconciliation. |
| Health true | Chỉ kết nối/query được, không nói data đúng. |
| Unhandled 500 | Log chi tiết server, client message chung + request id. |

**Câu hỏi gài:** “Rollback MySQL có xóa file Parquet đã ghi không?”

> Không. SQLAlchemy rollback chỉ tác động transaction MySQL; object storage cần protocol/audit riêng vì hai kho không có transaction chung.

## 6. Quiz tự kiểm tra

### Câu 1 — `get_db` làm gì?

A. Tạo/yield/commit-or-rollback/close session.
B. Vẽ UI.
C. Tạo forecast.
D. Gọi provider.

**Đáp án: A.**

**Giải thích đúng:** Đây là lifecycle dependency.

**Vì sao lựa chọn khác sai:** B/C/D sai layer.

### Câu 2 — Exception trong request làm gì với session?

A. Rollback rồi re-raise.
B. Commit luôn.
C. Bỏ session.
D. Đổi schema.

**Đáp án: A.**

**Giải thích đúng:** Tránh transaction lỗi.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — `finally` dùng để gì?

A. Close session bất kể success/failure.
B. Train model.
C. Retry Airflow.
D. Render.

**Đáp án: A.**

**Giải thích đúng:** Resource cleanup.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — `pool_pre_ping` làm gì?

A. Kiểm connection stale trước dùng.
B. Validate OHLC.
C. Commit catalog.
D. Nén JSON.

**Đáp án: A.**

**Giải thích đúng:** Connection pool helper.

**Vì sao lựa chọn khác sai:** B/C/D khác.

### Câu 5 — Health `SELECT 1` chứng minh gì?

A. DB reachable/query được.
B. Gold đúng.
C. Snapshot mới.
D. Model tốt.

**Đáp án: A.**

**Giải thích đúng:** Infra availability.

**Vì sao lựa chọn khác sai:** B/C/D vượt scope.

### Câu 6 — Domain exception handler làm gì?

A. Map status/message/code vào error envelope.
B. Xóa data.
C. Chạy LSTM.
D. Retry frontend.

**Đáp án: A.**

**Giải thích đúng:** Consistent API error.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Unhandled exception client nhận gì?

A. 500 generic + request id; server log detail.
B. Full password.
C. 200 data.
D. Zero price.

**Đáp án: A.**

**Giải thích đúng:** Không leak internal stack.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Session commit xảy ra khi nào?

A. Sau yield nếu không exception.
B. Trước request.
C. Khi React render.
D. Khi MinIO write.

**Đáp án: A.**

**Giải thích đúng:** Dependency lifecycle.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Rollback có undo MinIO không?

A. Không.
B. Có luôn.
C. Chỉ nếu GZip.
D. Chỉ nếu React.

**Đáp án: A.**

**Giải thích đúng:** Không transaction chung.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — `autocommit=False` nghĩa gì?

A. App kiểm soát commit transaction.
B. Không có transaction.
C. Auto commit mỗi row.
D. MySQL read-only.

**Đáp án: A.**

**Giải thích đúng:** Explicit commit/rollback qua session lifecycle.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Vì sao close session?

A. Trả resource về pool/giải phóng.
B. Xóa DB.
C. Đổi data.
D. Tạo user.

**Đáp án: A.**

**Giải thích đúng:** Cleanup.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Health cache 5s trade-off gì?

A. Giảm query/timeout nhưng status có thể trễ vài giây.
B. Data luôn cũ.
C. Không kết nối DB.
D. Commit tự động.

**Đáp án: A.**

**Giải thích đúng:** Availability vs freshness of health signal.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Request validation lỗi session có commit không?

A. Handler có thể chưa chạy; dependency error path vẫn cleanup/rollback khi cần.
B. Commit data.
C. Chạy Gold.
D. Đổi path.

**Đáp án: A.**

**Giải thích đúng:** Validation boundary trước business logic.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — DatabaseError nên map thế nào?

A. Domain/status/message phù hợp, không stack trace.
B. 200 success.
C. Giá zero.
D. Xóa session.

**Đáp án: A.**

**Giải thích đúng:** Client cần actionable safe error.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. DB session lifecycle bảo vệ SQL transaction, không thay thế object-store reconciliation.
B. Rollback toàn hệ thống.
C. Health = data quality.
D. 500 nên trả traceback.

**Đáp án: A.**

**Giải thích đúng:** Đây là boundary thực tế.

**Vì sao lựa chọn khác sai:** B/C/D sai.
