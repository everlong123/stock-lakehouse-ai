# 04 — Tool validation và Evidence

> **Mục tiêu:** hiểu model chỉ đề xuất tool, còn registry/Pydantic/backend mới quyết định tool có được gọi và kết quả nào được đưa vào câu trả lời.

## 1. Tóm tắt 30 giây và bài toán thực tế

Tool registry là capability boundary: map tên tool → input model → Python callable → description. `execute_tool()` chặn tool chưa đăng ký, field ngoài schema, arguments sai Pydantic, symbol format sai hoặc symbol không nằm trong universe/storage. Sau khi callable trả kết quả, `evidence.validate()` kiểm đúng mã/ngày/giá/model/horizon/JSON finite; `reconcile()` phát hiện xung đột nhiều nguồn.

```text
LLM/local route đề xuất name+args
        ↓
TOOL_MODELS Pydantic validate
        ↓
symbol/field/allowlist checks
        ↓
TOOL_FUNCTIONS callable
        ↓
evidence.validate + reconcile
        ↓
checked facts → response
```

## 2. Mental model và luồng dữ liệu

### 2.1. Function calling không phải quyền chạy code tự do

```mermaid
flowchart TD
    M["Model proposes tool call"] --> R["Registry lookup"]
    R --> V["Pydantic + extra field check"]
    V --> S["Symbol/argument policy"]
    S --> X["Python tool"]
    X --> E["Evidence validator"]
    E -->|valid| A["Answer generation"]
    E -->|invalid| I["Error/clarification"]
```

### 2.2. Stock tools

`stock_tools.py` cung cấp các nhóm:

- `query_stock_data`, `query_historical_price`, `get_market_summary`;
- `calculate_indicators`;
- `forecast_stock`, `compare_models`, `compare_five_session_paths`;
- `run_backtest`, `run_walk_forward`.

Tool trả structured fields như symbol, session, close, source, data_version, forecast, metrics hoặc disclaimer. Không trả prose tự do làm nguồn sự thật.

### 2.3. Evidence theo loại tool

| Tool | Evidence kiểm |
|---|---|
| Quote/history | symbol, session/as_of, close finite/positive, volume, stale threshold. |
| Indicator | symbol/session, RSI range, at least one indicator value. |
| Forecast | model, horizon, target date, reference close, predicted price, band. |
| Backtest | verified run symbol/strategy/capital/dates/arithmetic. |
| Search/news | kind, source, text, URL/domain/date window/limit. |

`checked_summary()` giới hạn Gemini prose: phải reference evidence hợp lệ, không tự thêm số/URL/nhân quả/lời khuyên mua bán bị cấm.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Registry/schema/execute | [`backend/app/agent/tool_registry.py`](../../backend/app/agent/tool_registry.py) |
| Stock tool schemas/functions | [`backend/app/agent/tools/stock_tools.py`](../../backend/app/agent/tools/stock_tools.py) |
| Evidence validation | [`backend/app/agent/evidence.py`](../../backend/app/agent/evidence.py) |
| Forecast evidence | [`backend/app/forecasting/predictor.py`](../../backend/app/forecasting/predictor.py) |
| Backtest verification | [`backend/app/agent/backtest_context.py`](../../backend/app/agent/backtest_context.py) |
| Tests | [`backend/tests/test_agent_context_upgrade.py`](../../backend/tests/test_agent_context_upgrade.py) |

### Pattern cần hiểu

- `TOOL_FUNCTIONS` allowlist thực thi.
- `TOOL_MODELS` Pydantic schema canonical.
- `arguments.keys() - model.model_fields.keys()` chặn extra fields.
- `_normalize_symbol` uppercase/strip nhưng không biến unknown thành known.
- Exceptions tool biến thành safe error, chi tiết log server.
- `evidence.reconcile()` đánh dấu cả group nếu dates/prices conflict.

## 4. Tư duy thiết kế và trade-off

### Vì sao schema chặt?

LLM có thể trả field thừa/sai type. Schema chặt giảm tool abuse/ambiguous args và giúp audit. Đổi lại cần cập nhật model/description/tool implementation đồng bộ.

### Vì sao evidence fail-closed?

Số liệu sai nhưng có vẻ hợp lệ nguy hiểm hơn câu trả lời chưa xác nhận. Fail-closed làm Agent trả error/invalid thay vì chọn số “hợp lý”.

### Vì sao tool result structured?

Backend giữ facts/metadata riêng, response layer đổi ngôn ngữ/diễn đạt. Điều này tránh LLM viết lại số hoặc trộn evidence.

### Khi nào registry chưa đủ?

Tool side effect như đặt lệnh/xóa dữ liệu cần authorization/confirmation/idempotency, không chỉ Pydantic schema. Tool đọc dữ liệu và tool hành động có risk khác nhau.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Model gửi field SQL | Registry từ chối extra field/tool capability. |
| Symbol unknown | Tool error/clarification, không default. |
| Tool exception | Safe error cho user, log kỹ thuật server. |
| Giá NaN/negative | Evidence reject. |
| Hai tool khác giá | Reconcile đánh dấu conflict. |
| Forecast stale | `forecast_available=false`/reason. |
| Backtest arithmetic sai | `verified_run` reject context. |

**Câu hỏi gài:** “Gemini chọn `query_stock_data` là hệ thống đã tin kết quả chưa?”

> Chưa. Gemini chỉ đề xuất tool/arguments. Backend validate schema/symbol, thực thi callable, rồi evidence kiểm result trước khi facts được dùng trong câu trả lời.

## 6. Quiz tự kiểm tra

### Câu 1 — Tool registry là gì?

A. Name→schema→function capability map.
B. Chat transcript.
C. Airflow DAG.
D. Model weights.

**Đáp án: A.**

**Giải thích đúng:** Registry kiểm soát tool surface.

**Vì sao lựa chọn khác sai:** B/C/D sai layer.

### Câu 2 — Extra field bị xử lý thế nào?

A. Từ chối.
B. Tự chạy.
C. Bỏ qua im lặng.
D. Gửi SQL.

**Đáp án: A.**

**Giải thích đúng:** Chặn ngoài schema.

**Vì sao lựa chọn khác sai:** B/C/D nguy hiểm.

### Câu 3 — Evidence quote kiểm gì?

A. symbol/session/close/volume/freshness/finite.
B. CSS.
C. model epoch.
D. fee only.

**Đáp án: A.**

**Giải thích đúng:** Facts phải đúng object/time/value.

**Vì sao lựa chọn khác sai:** B/C/D không đủ.

### Câu 4 — Hai tool cùng symbol khác close?

A. Reconcile conflict, không chọn tùy ý.
B. Lấy average.
C. Chọn số cao.
D. Chọn tool gọi sau.

**Đáp án: A.**

**Giải thích đúng:** Conflict cần điều tra.

**Vì sao lựa chọn khác sai:** B/C/D bịa policy.

### Câu 5 — Tool exception trả gì?

A. Safe error.
B. Stack trace đầy đủ.
C. Zero.
D. Assistant cũ.

**Đáp án: A.**

**Giải thích đúng:** Không leak nội bộ/không fabricate.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — `forecast_available=false` nghĩa gì?

A. Không có forecast hợp lệ để trả, phải xem reason.
B. Giá bằng zero.
C. Model tốt.
D. API offline chắc chắn.

**Đáp án: A.**

**Giải thích đúng:** Availability/quality state.

**Vì sao lựa chọn khác sai:** B/C/D suy diễn.

### Câu 7 — Backtest evidence kiểm gì?

A. symbol/strategy/capital/date/arithmetic/run.
B. RSI only.
C. frontend.
D. provider key.

**Đáp án: A.**

**Giải thích đúng:** Context result phải khớp request.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Vì sao Pydantic không đủ một mình?

A. Cần thêm symbol allowlist, business rules và evidence validation.
B. Vì Pydantic không chạy.
C. Vì LLM.
D. Vì React.

**Đáp án: A.**

**Giải thích đúng:** Type validity khác domain correctness.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — `checked_summary` có thể thêm số mới không?

A. Không, chỉ diễn giải sources hợp lệ.
B. Có luôn.
C. Chỉ khi LLM.
D. Chỉ khi news.

**Đáp án: A.**

**Giải thích đúng:** Prose không được thay facts.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 10 — Symbol normalization làm gì?

A. Uppercase/strip và kiểm policy, không tự biến unknown thành known.
B. Đổi KO thành AAPL.
C. Tạo dữ liệu.
D. Chọn price.

**Đáp án: A.**

**Giải thích đúng:** Normalize ≠ guess.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Tool side effect cần gì thêm?

A. Authorization/confirmation/idempotency.
B. Chỉ description.
C. Chỉ retry.
D. Chỉ React.

**Đáp án: A.**

**Giải thích đúng:** Read tool và action tool khác risk.

**Vì sao lựa chọn khác sai:** B/C/D không đủ.

### Câu 12 — Evidence invalid nên làm gì?

A. Fail closed.
B. Sửa số tự động.
C. Lấy model output.
D. Bỏ warning.

**Đáp án: A.**

**Giải thích đúng:** Không biến invalid thành fact.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Tool description có phải permission không?

A. Không; registry function/schema mới tạo capability.
B. Có luôn.
C. Chỉ Gemini.
D. Chỉ UI.

**Đáp án: A.**

**Giải thích đúng:** Description hướng model, không thay backend check.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Giá response có metadata source/version vì sao?

A. Để trace/evidence/replay.
B. Để chart đẹp.
C. Để tăng token.
D. Để đổi strategy.

**Đáp án: A.**

**Giải thích đúng:** Financial fact cần provenance.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Model đề xuất, backend quyết định, evidence xác nhận, response mới diễn đạt.
B. Model quyết định toàn bộ.
C. Frontend validate giá.
D. Memory là evidence.

**Đáp án: A.**

**Giải thích đúng:** Đây là capability/evidence boundary.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Function calling không cấp quyền tự chạy code cho LLM. Model chỉ đề xuất tool; registry kiểm name/schema/symbol, callable lấy dữ liệu, evidence kiểm đúng mã/ngày/giá/model rồi mới cho response dùng. Invalid hoặc conflict phải fail closed.”
