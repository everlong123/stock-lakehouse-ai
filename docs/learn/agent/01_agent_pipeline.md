# 01 — Pipeline xử lý câu hỏi của Agent

> **Mục tiêu:** hiểu thứ tự từ nhận câu hỏi đến trả lời, và biết bước nào chạy trước Gemini/tool.

## 1. Tóm tắt 30 giây và bài toán thực tế

Agent không gửi mọi câu trực tiếp cho LLM. `StockAnalysisAgent.reply()` ưu tiên các route local có thể kiểm soát: capability/conversation, finance guide, backtest context, simulation, market/index, reference resolution và quote đơn giản. Câu hỏi mở mới đi vào orchestration/Gemini; số liệu vẫn phải qua tool registry và evidence.

```text
ChatBox
  → Agent endpoint
  → AgentService + memory
  → StockAnalysisAgent.reply
      ├─ capability/conversation
      ├─ guide/knowledge
      ├─ simulation preparation
      ├─ symbol/reference/market routing
      ├─ local quote/comparison
      ├─ deep LLM orchestration
      └─ explicit tool route
  → validate/reconcile evidence
  → response/stream
```

## 2. Mental model và luồng dữ liệu

### 2.1. Pipeline sequence

```mermaid
sequenceDiagram
    actor U as User
    participant C as ChatBox
    participant E as FastAPI Agent endpoint
    participant S as AgentService
    participant A as StockAnalysisAgent
    participant M as Memory
    participant T as ToolRegistry
    participant V as Evidence

    U->>C: question
    C->>E: message + session + owner header
    E->>S: chat(...)
    S->>M: load recent context
    S->>A: reply(message, default_symbol, memory)
    A->>A: normalize/intent/route
    A->>T: execute tool if needed
    T-->>A: structured result
    A->>V: validate/reconcile
    V-->>S: checked result
    S-->>E: answer + tool trace
    E-->>C: JSON/NDJSON
```

### 2.2. Thứ tự route quan trọng

Trong `reply()`:

1. chặn câu hỏi ngoài phạm vi như thời tiết nếu không có instrument;
2. capability/conversational reply;
3. finance guide/knowledge trước simulation để “drawdown trong backtest là gì?” không bị chạy backtest;
4. xem recent run/backtest context;
5. `prepare_simulation()` xử lý câu hỏi/mệnh lệnh backtest;
6. market/index/reference/symbol resolution;
7. conversation/comparison/simple quote;
8. deep request → LLM orchestration;
9. global/tool routes và fallback.

Thứ tự này ngăn một từ khóa như “backtest” trong câu hỏi khái niệm bị hiểu thành command.

### 2.3. Input/output mỗi bước

| Bước | Input | Output |
|---|---|---|
| Nhận câu | message/session/symbol | request validated |
| Memory | recent turns/args | context giới hạn |
| Normalize | alias/diacritics/reference | câu rõ hơn hoặc clarification |
| Intent | pattern/semantic examples | route/topic/tool candidate |
| Tool validation | name + args | typed kwargs hoặc error |
| Tool execution | symbol/date/capital | structured data |
| Evidence | data + args | checked result hoặc invalid |
| Response | facts + explanation | assistant message + trace |

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Main orchestrator | [`backend/app/agent/agent.py`](../../backend/app/agent/agent.py) |
| API endpoint | [`backend/app/api/v1/endpoints/agent.py`](../../backend/app/api/v1/endpoints/agent.py) |
| Service/persistence | [`backend/app/services/agent_service.py`](../../backend/app/services/agent_service.py) |
| Dialogue/reference | [`backend/app/agent/dialogue.py`](../../backend/app/agent/dialogue.py) |
| Intent examples | [`backend/app/agent/intent.py`](../../backend/app/agent/intent.py) |
| Simulation parser | [`backend/app/agent/simulation.py`](../../backend/app/agent/simulation.py) |
| Tool registry | [`backend/app/agent/tool_registry.py`](../../backend/app/agent/tool_registry.py) |
| Evidence | [`backend/app/agent/evidence.py`](../../backend/app/agent/evidence.py) |
| Frontend stream | [`frontend/src/api/agent.ts`](../../frontend/src/api/agent.ts), [`ChatBox.tsx`](../../frontend/src/components/agent/ChatBox.tsx) |

### Pattern cần hiểu

- Local route trước LLM giúp nhanh/tái lập.
- `resolve_references()` giữ context nhưng không đoán khi ambiguity.
- `intent.nearest()` chỉ chọn knowledge topic, không chọn symbol/vốn.
- `prepare_simulation()` dùng fullmatch để không nuốt phần câu chưa hiểu.
- Tool output là structured data; response generation là bước sau evidence.

## 4. Tư duy thiết kế và trade-off

### Vì sao route local trước Gemini?

Giảm latency/quota và xử lý deterministic flows an toàn hơn. Đổi lại local router không hiểu mọi câu hỏi mở.

### Vì sao intent knowledge không quyết định ticker?

Semantic similarity “câu hỏi về leakage” không phải bằng chứng người dùng hỏi mã nào. Symbol/vốn cần parser/allowlist/context riêng.

### Vì sao hỏi lại thay vì đoán?

Một mã sai tạo câu trả lời có vẻ hợp lệ nhưng hoàn toàn sai. Clarification làm tăng một lượt chat nhưng bảo vệ correctness.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Agent gọi Gemini mọi câu | Không; local routes xử lý nhiều câu quen thuộc trước. |
| Guide có từ backtest | Guide được xét trước simulation để ưu tiên giải thích. |
| Intent score cao | Chỉ chọn knowledge topic, không tự quyết định ticker/vốn. |
| Memory | Giữ context/args, không thay evidence mới. |
| Tool result | Phải qua registry/evidence trước response. |
| Ambiguous symbol | Hỏi lại, không default mã gần nhất. |

**Câu hỏi gài:** “Tại sao không để Gemini tự đọc câu và chọn luôn mã?”

> Vì model có thể hiểu ngữ cảnh nhưng backend cần boundary deterministic cho symbol, ngày và vốn. Gemini có thể đề xuất tool/args, còn registry và validation mới quyết định thực thi.

## 6. Quiz tự kiểm tra

### Câu 1 — Bước nào xảy ra trước tool execution?

A. Validate/route/parameter check.
B. Render chart.
C. Commit snapshot.
D. Score forecast.

**Đáp án: A.**

**Giải thích đúng:** Agent phải hiểu intent và validate args trước tool.

**Vì sao lựa chọn khác sai:** B/C/D thuộc luồng khác.

### Câu 2 — Vì sao finance guide trước simulation?

A. Tránh hiểu câu giải thích metric thành lệnh chạy.
B. Để train LSTM.
C. Để đọc MinIO.
D. Để đổi currency.

**Đáp án: A.**

**Giải thích đúng:** “Drawdown trong backtest là gì?” cần explanation.

**Vì sao lựa chọn khác sai:** B/C/D không liên quan.

### Câu 3 — Intent semantic dùng để gì?

A. Chọn chủ đề knowledge khi câu đủ rõ.
B. Đo giá.
C. Xác định vốn.
D. Commit tool.

**Đáp án: A.**

**Giải thích đúng:** Intent không thay symbol/capital validation.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Memory nên giữ gì?

A. Context/parameters đã xác minh.
B. Giá cũ làm evidence duy nhất.
C. Password.
D. Mọi câu Gemini không kiểm.

**Đáp án: A.**

**Giải thích đúng:** Memory giúp hiểu câu nối tiếp.

**Vì sao lựa chọn khác sai:** B/D stale/untrusted; C security.

### Câu 5 — Evidence validation diễn ra khi nào?

A. Sau tool result trước response cuối.
B. Sau UI render.
C. Trước khi nhận câu.
D. Chỉ hàng tháng.

**Đáp án: A.**

**Giải thích đúng:** Không stream số liệu chưa kiểm.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Local route có ưu điểm gì?

A. Nhanh/tái lập/ít phụ thuộc LLM.
B. Hiểu mọi câu hỏi.
C. Thay database.
D. Tự học weights.

**Đáp án: A.**

**Giải thích đúng:** Local có phạm vi giới hạn.

**Vì sao lựa chọn khác sai:** B/C/D phóng đại.

### Câu 7 — Khi ambiguity mã, route nên làm gì?

A. Clarify.
B. Chọn ticker đầu tiên.
C. Dùng default AAPL.
D. Lấy giá trung bình.

**Đáp án: A.**

**Giải thích đúng:** Hỏi lại bảo vệ symbol correctness.

**Vì sao lựa chọn khác sai:** B/C/D đoán.

### Câu 8 — Vì sao `prepare_simulation` dùng fullmatch?

A. Không nuốt phần câu chưa hiểu.
B. Để tăng phí.
C. Để xóa memory.
D. Để chọn RSI.

**Đáp án: A.**

**Giải thích đúng:** Partial parse có thể tạo command sai.

**Vì sao lựa chọn khác sai:** B/C/D không phải mục tiêu.

### Câu 9 — Agent endpoint trả stream gì?

A. Evidence rồi data/error event.
B. SQL raw.
C. Provider key.
D. Model weights.

**Đáp án: A.**

**Giải thích đúng:** NDJSON stream được kiểm soát.

**Vì sao lựa chọn khác sai:** B/C/D nguy hiểm/sai contract.

### Câu 10 — LLM có được tự quyết định vốn không?

A. Không; parser/Pydantic/currency validation kiểm soát.
B. Có luôn.
C. Chỉ nếu câu ngắn.
D. Chỉ nếu KO.

**Đáp án: A.**

**Giải thích đúng:** Capital là boundary cần rõ đơn vị.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — Tool error nên làm gì?

A. Trả lỗi/clarify an toàn.
B. Đổi thành số zero.
C. Bịa response.
D. Dùng assistant cũ.

**Đáp án: A.**

**Giải thích đúng:** Fail closed.

**Vì sao lựa chọn khác sai:** B/C/D tạo dữ liệu giả.

### Câu 12 — Conversation route có gọi tool không?

A. Không nhất thiết; có thể trả local conversational response.
B. Luôn gọi forecast.
C. Luôn gọi backtest.
D. Luôn đọc Bronze.

**Đáp án: A.**

**Giải thích đúng:** Không biến mọi câu chat thành data query.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Alias mapping dùng để gì?

A. Đổi tên doanh nghiệp đã đối chiếu thành ticker.
B. Đo uncertainty.
C. Tính Sharpe.
D. Đặt fee.

**Đáp án: A.**

**Giải thích đúng:** Alias là controlled mapping.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Tool registry là gì?

A. Capability boundary name→schema→function.
B. Chat history.
C. UI route.
D. Model checkpoint.

**Đáp án: A.**

**Giải thích đúng:** Backend quyết định tool nào được gọi.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Chuỗi đúng nhất?

A. nhận → resolve → intent → tool/clarify → validate → execute → evidence → answer.
B. LLM → answer → tool.
C. UI → database trực tiếp.
D. memory → answer không kiểm.

**Đáp án: A.**

**Giải thích đúng:** Đây là pipeline bảo vệ correctness.

**Vì sao lựa chọn khác sai:** B/C/D bỏ qua boundary.

## Ghi nhớ trước khi thuyết trình

> “Agent không bắt đầu bằng LLM. Nó đi qua normalize/context, intent và route; nếu cần tool thì registry validate schema rồi mới gọi Python. Evidence được kiểm trước câu trả lời. Khi không rõ mã/ngày/vốn, Agent hỏi lại thay vì đoán.”
