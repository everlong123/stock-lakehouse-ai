# Mục 8 — Backend API

| File | Cụm kiến thức |
|---|---|
| `01_request_lifecycle.md` | Request từ frontend qua FastAPI route đến service/data |
| `02_validation_envelope_status.md` | Pydantic, response envelope và HTTP status |
| `03_errors_database_session.md` | Error handling, request id và SQLAlchemy session |
| `04_api_versioning_security.md` | `/api/v1`, CORS, middleware, dependency boundary |
| `05_api_debug_quiz.md` | Debug request thực tế và phản biện tổng hợp |

Mỗi file kiến thức có đủ sáu mục: tóm tắt; mental model/luồng; bản đồ code/pattern; trade-off; điểm gãy/câu hỏi; 15 quiz.

## Luồng cốt lõi

```text
React/Axios
  → HTTP method + URL + query/body
  → FastAPI app/middleware
  → /api/v1 router
  → endpoint + Pydantic/Depends
  → service/repository/storage
  → API envelope hoặc error envelope
  → React loading/data/error state
```

## Các điểm phải thuộc

- `app.include_router(api_router, prefix=settings.api_prefix)` tạo API version prefix.
- Endpoint nhận request và gọi service; không nên chứa toàn bộ business logic.
- `get_db()` yield SQLAlchemy session, commit khi thành công, rollback khi exception, close ở finally.
- `APIResponse`/`ok()` dùng envelope `{success, data, message}`.
- `RequestValidationError` trả 422 với `detail`; domain/HTTP/unhandled exceptions có handler riêng.
- HTTP 200 không chứng minh dữ liệu mới hoặc đúng; cần xem timestamp, version và quality.
