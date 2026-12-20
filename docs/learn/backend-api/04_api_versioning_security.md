# 04 — API versioning và security boundary

> **Mục tiêu:** hiểu `/api/v1`, CORS, middleware, dependency và các giới hạn security hiện tại.

## 1. Tóm tắt 30 giây và bài toán thực tế

API được mount dưới `settings.api_prefix`, hiện dùng `/api/v1`. Router v1 gom các nhóm endpoint stocks, forecast, backtest, agent, quality... CORS giới hạn origins cấu hình; middleware thêm request id/timing/GZip; endpoint/dependency giữ validation và quyền ở server. CORS không phải authentication đầy đủ.

## 2. Mental model và luồng dữ liệu

```text
browser origin
  → CORS middleware
  → HTTP middleware request_id/timing
  → /api/v1 router
  → endpoint dependency/validation
  → service/data
```

### API versioning

Version prefix cho phép thay đổi contract có kiểm soát:

```text
/api/v1/stocks/...
/api/v1/forecast/...
/api/v1/agent/...
```

Đổi schema breaking không nên âm thầm đổi response của v1 mà không migration/client plan.

### CORS

`allow_origins=settings.cors_origin_list`, credentials/methods/headers theo config. CORS kiểm browser origin; request từ script/attacker không phải browser vẫn cần server auth/authorization.

### Security examples

- train endpoint yêu cầu `X-Anchor-Train` token nếu cấu hình;
- Agent owner header là UUID v4 hashed để scope history, nhưng là bearer credential;
- secrets/DB password ở env, không frontend bundle;
- domain errors không trả stack trace.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| API app/version/CORS | [`backend/app/main.py`](../../backend/app/main.py) |
| v1 aggregate router | [`backend/app/api/v1/router.py`](../../backend/app/api/v1/router.py) |
| Training auth | [`backend/app/api/v1/endpoints/forecasting.py`](../../backend/app/api/v1/endpoints/forecasting.py) |
| Agent owner | [`backend/app/api/v1/endpoints/agent.py`](../../backend/app/api/v1/endpoints/agent.py) |
| Frontend base URL | [`frontend/src/api/client.ts`](../../frontend/src/api/client.ts) |
| Runtime config | [`backend/app/core/config.py`](../../backend/app/core/config.py) |

### Pattern cần hiểu

- `include_router(..., prefix=settings.api_prefix)` centralizes version prefix.
- CORS middleware is origin policy, not user permission.
- `compare_digest` avoids naive token comparison.
- Exposed headers include request/timing for diagnostics.
- API secrets stay server-side; frontend only receives public base URL.

## 4. Tư duy thiết kế và trade-off

### Vì sao version API?

Client/page/Agent cần contract ổn định; version giúp thay đổi breaking có đường migration. Đổi lại phải duy trì route/schema và tránh version drift.

### Vì sao CORS config bằng env?

Deployment origin khác nhau giữa local/proxy/production. Đổi lại config sai có thể browser block hoặc mở origin quá rộng.

### Security hiện tại chưa phải auth đầy đủ

CORS, owner UUID và train token bảo vệ các scope cụ thể nhưng không phải hệ thống identity/role hoàn chỉnh. Khi có multi-user production cần authentication/authorization/secret rotation/audit.

## 5. Điểm gãy và câu hỏi phản biện

| Câu hỏi | Trả lời ngắn |
|---|---|
| CORS là auth? | Không, chỉ browser origin policy. |
| `/api/v1` nghĩa gì? | Versioned API prefix, không phải database schema. |
| Train endpoint bảo vệ gì? | Operator token nếu được cấu hình; secret không ở frontend. |
| Request ID | Observability, không phải user auth. |
| Owner UUID | Bearer scope cho chat history, không identity đầy đủ. |
| CORS `*` credentials | Không nên cấu hình rộng tùy tiện; phải kiểm origin/runtime. |

**Câu hỏi gài:** “CORS đã giới hạn localhost, vậy API an toàn chưa?”

> Chưa. CORS chỉ hạn chế browser origins; server vẫn cần authentication/authorization khi nghiệp vụ yêu cầu. Endpoint còn phải validate input và bảo vệ secrets/side effects.

## 6. Quiz tự kiểm tra

### Câu 1 — `/api/v1` là gì?

A. API version prefix.
B. MinIO bucket.
C. MySQL schema.
D. React state.

**Đáp án: A.**

**Giải thích đúng:** Prefix do FastAPI include router.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 2 — CORS bảo vệ gì?

A. Browser origin access policy.
B. DB row.
C. Model.
D. Checksum.

**Đáp án: A.**

**Giải thích đúng:** Không thay auth.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Train token nên ở đâu?

A. Backend environment/secret.
B. Frontend source.
C. URL public.
D. Chart label.

**Đáp án: A.**

**Giải thích đúng:** Không expose secret vào bundle.

**Vì sao lựa chọn khác sai:** B/C/D không an toàn.

### Câu 4 — `compare_digest` dùng để gì?

A. So token an toàn hơn naive equality.
B. So giá.
C. So checksum Parquet.
D. So MAE.

**Đáp án: A.**

**Giải thích đúng:** Timing-aware token comparison.

**Vì sao lựa chọn khác sai:** B/C/D khác.

### Câu 5 — Request ID là password?

A. Không, là correlation id/logging.
B. Có.
C. Là model version.
D. Là CORS origin.

**Đáp án: A.**

**Giải thích đúng:** Dùng debug request.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — API version giúp gì?

A. Quản lý breaking contract.
B. Tăng MinIO speed.
C. Tạo forecast.
D. Chọn CSS.

**Đáp án: A.**

**Giải thích đúng:** Client compatibility.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — Env config có trade-off gì?

A. Linh hoạt deployment nhưng config sai ảnh hưởng access/connection.
B. Không có trade-off.
C. Luôn bảo mật.
D. Thay auth.

**Đáp án: A.**

**Giải thích đúng:** Runtime config cần kiểm soát.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Owner UUID Agent có phải login đầy đủ?

A. Không, bearer identifier scoped history.
B. Có luôn.
C. Là DB password.
D. Là CORS.

**Đáp án: A.**

**Giải thích đúng:** Cần auth đầy đủ cho multi-tenant.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Exposed `X-Request-ID` giúp gì?

A. Client nối response với log.
B. Cấp admin.
C. Chọn symbol.
D. Bypass validation.

**Đáp án: A.**

**Giải thích đúng:** Observability.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — CORS origin quá rộng có rủi ro gì?

A. Browser clients ngoài intended origin có thể gọi theo policy.
B. Model sai.
C. Parquet corrupt.
D. Airflow retry.

**Đáp án: A.**

**Giải thích đúng:** Origin policy phải match deployment.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — API v1 breaking change nên làm gì?

A. Version/migration contract.
B. Đổi im lặng.
C. Sửa frontend CSS.
D. Bỏ envelope.

**Đáp án: A.**

**Giải thích đúng:** Client compatibility.

**Vì sao lựa chọn khác sai:** B/C/D nguy hiểm.

### Câu 12 — Domain error nên trả stack trace?

A. Không, log server và trả safe detail/request id.
B. Có luôn.
C. Chỉ frontend.
D. Chỉ khi CORS.

**Đáp án: A.**

**Giải thích đúng:** Security/error boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Secret Gemini nên ở đâu?

A. Backend env/Compose secret path.
B. React bundle.
C. URL query.
D. Pydantic response.

**Đáp án: A.**

**Giải thích đúng:** Client không được nhận secret.

**Vì sao lựa chọn khác sai:** B/C/D leak.

### Câu 14 — CORS chặn script server-side không?

A. Không phải cơ chế auth tổng quát.
B. Có luôn.
C. Chặn MySQL.
D. Chặn Airflow.

**Đáp án: A.**

**Giải thích đúng:** CORS là browser behavior.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Version/validation/error envelope/CORS là các boundary khác nhau; không cái nào thay auth đầy đủ.
B. CORS = auth.
C. API 200 = secure.
D. Request id = password.

**Đáp án: A.**

**Giải thích đúng:** Phân biệt rõ trách nhiệm.

**Vì sao lựa chọn khác sai:** B/C/D sai.
