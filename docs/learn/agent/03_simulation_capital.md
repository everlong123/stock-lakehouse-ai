# 03 — Simulation, vốn và clarification

> **Mục tiêu:** hiểu Agent nhận diện yêu cầu backtest/mô phỏng, đọc vốn và currency thế nào, và vì sao phải hỏi lại khi câu lệnh chưa đủ rõ.

## 1. Tóm tắt 30 giây và bài toán thực tế

Simulation route xử lý yêu cầu chạy backtest qua `prepare_simulation()`, đọc symbol, strategy và initial capital trước khi gọi tool `run_backtest`. Vốn phải là số rõ ràng, đúng đơn vị của symbol và nằm trong giới hạn. Nếu thiếu mã/vốn/đơn vị hoặc câu phủ định, Agent hỏi lại thay vì chạy một lệnh ngầm định.

```text
message
  → simulation intent?
  → pending context / explicit slots
  → symbol resolution
  → strategy resolution
  → amount + currency parsing
  → Pydantic BacktestInput
  → run_backtest tool
  → verified result → answer
```

## 2. Mental model và luồng dữ liệu

### 2.1. Slot filling

| Slot | Ví dụ | Nếu thiếu/không rõ |
|---|---|---|
| symbol | `FPT`, `KO`, `AAPL` | Hỏi mã. |
| strategy | MA crossover/RSI | Dùng default khi request rõ hoặc giữ strategy context. |
| initial_capital | `100 USD`, `5 triệu đồng` | Hỏi lại số tiền/đơn vị. |
| currency | USD/VND/... | Không tự quy đổi giữa currency; hỏi lại. |

### 2.2. Luồng simulation

```mermaid
flowchart LR
    Q["Backtest question"] --> I["prepare_simulation"]
    I --> S["symbol + strategy + capital"]
    S --> V["currency/amount validation"]
    V --> T["run_backtest"]
    T --> E["evidence.validate + verified_run"]
    E --> A["answer / clarification / invalid"]
```

### 2.3. Context nối tiếp

Sau câu `Backtest AMZN với 500 USD`, câu `Đổi sang RSI` có thể giữ AMZN/500 USD và đổi strategy. Câu `Còn VCB?` phát hiện currency USD→VND và hỏi vốn mới; không tự quy đổi. Câu `5 triệu đồng` chỉ được ghép vào pending capital của đúng session.

### 2.4. Câu phủ định

`simulation.py` có `_QUESTION` gồm `khong|ko|kh|k|hong|...` và negative patterns. Vì vậy:

```text
“ko chạy backtest”
  → negative/capability response
  → không gọi run_backtest
```

Nếu người dùng viết `KO` trong context ticker rõ, symbol parser mới có thể xem đó là mã; hai trường hợp không được gộp.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Simulation parser | [`backend/app/agent/simulation.py`](../../backend/app/agent/simulation.py) |
| Symbol/context | [`backend/app/agent/dialogue.py`](../../backend/app/agent/dialogue.py), [`memory.py`](../../backend/app/agent/memory.py) |
| Backtest input/tool | [`backend/app/agent/tools/stock_tools.py`](../../backend/app/agent/tools/stock_tools.py) |
| Tool registry | [`backend/app/agent/tool_registry.py`](../../backend/app/agent/tool_registry.py) |
| Backtest context verification | [`backend/app/agent/backtest_context.py`](../../backend/app/agent/backtest_context.py) |
| Tests | [`backend/tests/test_agent_context_upgrade.py`](../../backend/tests/test_agent_context_upgrade.py) |

### Pattern cần hiểu

- `fullmatch` ngăn câu chưa hiểu bị nuốt thành command.
- `_AMOUNT` nhận prefix/number/scale/currency; amount mơ hồ trả clarification.
- `currency_for_symbol()` quyết định currency kỳ vọng.
- Capital continuation chỉ dùng context đã xác minh, không dùng số từ assistant prose.
- `verified_run()` kiểm mã/strategy/capital/date/result arithmetic trước khi đọc lại.

## 4. Tư duy thiết kế và trade-off

### Vì sao không default vốn khi người dùng nói mơ hồ?

Một số luồng có default vốn theo currency, nhưng câu sửa vốn không rõ phải hỏi lại. Chạy với 1.000 thay vì 1.000.000 làm kết quả sai nhưng có vẻ hợp lệ.

### Vì sao không tự đổi USD↔VND?

Tỷ giá, thời điểm và semantics chưa phải scope của backtest tool. Tự quy đổi làm người dùng không biết vốn thực tế nào được mô phỏng.

### Vì sao giữ context nhưng không tin assistant text?

Context giữ slots/tool args đã xác minh; assistant prose có thể diễn giải sai và không phải evidence. Vốn mới phải đến từ input người dùng.

## 5. Điểm gãy và câu hỏi phản biện

| Tình huống | Trả lời ngắn |
|---|---|
| Thiếu symbol | Hỏi mã, không default ticker từ header. |
| Thiếu vốn | Hỏi số tiền/đơn vị trước khi chạy. |
| Currency khác | Không quy đổi ngầm; yêu cầu vốn theo currency mới. |
| `ko chạy` | Negative/capability response, không gọi tool. |
| `KO` | Chỉ nhận là ticker khi context/format rõ, vẫn validate. |
| Sửa strategy | Giữ slots đã xác minh, đổi strategy explicit. |
| Tool result sai arithmetic | Evidence reject, không dùng follow-up context. |

**Câu hỏi gài:** “Tại sao Agent không lấy vốn mặc định ngay khi người dùng nói ‘backtest FPT’?”

> Vì chạy một con số vốn không được người dùng xác nhận có thể làm họ hiểu sai quy mô kết quả. Agent cần xác nhận số tiền/đơn vị nếu context chưa có vốn đáng tin.

## 6. Quiz tự kiểm tra

### Câu 1 — `prepare_simulation()` làm gì?

A. Chuẩn bị intent/symbol/strategy/capital trước tool.
B. Train LSTM.
C. Commit snapshot.
D. Vẽ chart.

**Đáp án: A.**

**Giải thích đúng:** Nó là slot-filling boundary cho simulation.

**Vì sao lựa chọn khác sai:** B/C/D thuộc hệ thống khác.

### Câu 2 — Thiếu capital rõ ràng nên làm gì?

A. Hỏi lại.
B. Chọn random.
C. Chọn 1 USD luôn.
D. Bỏ fee.

**Đáp án: A.**

**Giải thích đúng:** Capital là input nghiệp vụ quan trọng.

**Vì sao lựa chọn khác sai:** B/C/D tạo kết quả sai.

### Câu 3 — “Đổi sang RSI” sau backtest hợp lệ?

A. Giữ symbol/vốn, đổi strategy.
B. Xóa context.
C. Dùng KO.
D. Chạy forecast.

**Đáp án: A.**

**Giải thích đúng:** Continuation explicit.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Đổi từ AMZN USD sang VCB thì sao?

A. Hỏi vốn VND mới.
B. Tự quy đổi.
C. Giữ USD.
D. Hủy session.

**Đáp án: A.**

**Giải thích đúng:** Tool không tự đổi currency.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — “ko chạy backtest” nên làm gì?

A. Không gọi tool.
B. Chạy KO.
C. Chạy AAPL.
D. Gọi Gemini bắt buộc.

**Đáp án: A.**

**Giải thích đúng:** Negative intent được xử lý local.

**Vì sao lựa chọn khác sai:** B/C/D đoán/sai route.

### Câu 6 — Amount parser kiểm gì?

A. Số, scale, currency, range và ambiguity.
B. CSS.
C. Provider latency.
D. Snapshot head.

**Đáp án: A.**

**Giải thích đúng:** Đây là boundary capital.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 7 — “1 ngàng đồng” xử lý thế nào?

A. Hỏi lại vì không parse chắc chắn.
B. Tự hiểu 1.000.
C. Hiểu 1 tỷ.
D. Bỏ currency.

**Đáp án: A.**

**Giải thích đúng:** Partial amount không được dùng.

**Vì sao lựa chọn khác sai:** B/C/D đoán.

### Câu 8 — Backtest tool input có validate lần nữa không?

A. Có, Pydantic/registry/engine.
B. Không.
C. Chỉ UI.
D. Chỉ LLM.

**Đáp án: A.**

**Giải thích đúng:** Agent có đường gọi ngoài HTTP.

**Vì sao lựa chọn khác sai:** B/C/D không đủ.

### Câu 9 — Memory giữ capital nào?

A. Args/snapshot đã xác minh và capital người dùng nhập.
B. Mọi prose AI.
C. Giá mới nhất.
D. Random default.

**Đáp án: A.**

**Giải thích đúng:** Context bounded/evidence aware.

**Vì sao lựa chọn khác sai:** B/C/D không tin cậy.

### Câu 10 — Nếu tool trả final_capital mâu thuẫn?

A. Evidence reject.
B. Quote luôn.
C. Làm tròn cho đẹp.
D. Dùng previous answer.

**Đáp án: A.**

**Giải thích đúng:** Arithmetic verification bảo vệ câu trả lời.

**Vì sao lựa chọn khác sai:** B/C/D che lỗi.

### Câu 11 — Strategy default có thể dùng khi nào?

A. Request đủ rõ mã/vốn và không chọn strategy khác.
B. Khi mã thiếu.
C. Khi currency mơ hồ.
D. Khi “ko chạy”.

**Đáp án: A.**

**Giải thích đúng:** Default strategy không thay required slots.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Capital scale “gấp đôi vốn” được áp dụng khi nào?

A. Có context capital đã xác minh và câu nói rõ scale.
B. Mọi câu có số 2.
C. Khi hỏi “lãi gấp đôi”.
D. Khi symbol KO.

**Đáp án: A.**

**Giải thích đúng:** Tránh nhầm mục tiêu profit với capital.

**Vì sao lựa chọn khác sai:** B/C/D ambiguity.

### Câu 13 — Why fullmatch?

A. Tránh chạy command khi câu còn phần không hiểu.
B. Để tăng data.
C. Để chọn LSTM.
D. Để giảm phí.

**Đáp án: A.**

**Giải thích đúng:** Strict parsing.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Backtest currency mismatch nên trả gì?

A. Clarification yêu cầu currency phù hợp.
B. Giá trị quy đổi ngầm.
C. Zero.
D. Forecast.

**Đáp án: A.**

**Giải thích đúng:** Không có auto FX trong scope.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Agent chỉ chạy sau khi symbol/strategy/capital đủ và evidence pass.
B. Agent luôn default mọi slot.
C. “ko” luôn là KO.
D. Assistant prose là input vốn.

**Đáp án: A.**

**Giải thích đúng:** Đây là safety pipeline.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Simulation là slot-filling có kiểm soát. Agent phải xác định mã, strategy, vốn và currency; thiếu hoặc mơ hồ thì hỏi lại. ‘ko chạy backtest’ là phủ định, không phải mã KO. Context chỉ giữ tham số đã xác minh; tool result vẫn phải qua evidence trước khi trả lời.”
