# 05 — AI Agent và phản biện

> **Mục tiêu:** sau khi đọc file này, người mới có thể giải thích AI Agent như một lớp điều phối có công cụ và bằng chứng, lần theo một lượt chat từ React đến tool Python rồi quay lại giao diện, và trả lời câu hỏi phản biện về hallucination, memory, RAG, function calling, quyền truy cập và đánh giá chất lượng.
>
> **Trạng thái hiện tại:** Agent có nhánh local deterministic cho các luồng quen thuộc và nhánh Gemini cho câu hỏi mở/phân tích sâu. Agent không được tự bịa giá, indicator, forecast hoặc backtest metric. Số liệu đi qua tool registry, Pydantic validation và evidence validation trước khi được diễn đạt. `market_news` đọc RSS VnExpress theo yêu cầu, không lưu tin vào Lakehouse và không dùng tin để huấn luyện dự báo.

## 1. Tóm tắt 30 giây và bài toán thực tế

### Tóm tắt 30 giây

AI Agent là lớp chuyển câu hỏi tự nhiên thành một trong các hành động có kiểm soát:

- trả lời hội thoại/khái niệm đã có trong hướng dẫn;
- gọi tool lấy giá, indicator, forecast, backtest hoặc metadata hệ thống;
- tìm tài liệu bằng retrieval kết hợp;
- hỏi lại khi thiếu mã, ngày, vốn hoặc ý định;
- dùng Gemini để lập kế hoạch/diễn đạt khi câu hỏi mở;
- kiểm tra bằng chứng trước khi gửi câu trả lời.

```text
ChatBox React
   ↓ POST /api/v1/agent/chat/stream + X-Anchor-Chat
FastAPI agent endpoint
   ↓
AgentService → memory/context → StockAnalysisAgent.reply
   ├─ local router / guide / simulation
   ├─ Gemini orchestration → tool calls
   └─ retrieval → tài liệu liên quan
             ↓
      tool_registry.execute_tool
             ↓
      Pydantic validate → Python tool → Gold/MySQL/API data
             ↓
      evidence.validate/reconcile
             ↓
      NDJSON evidence trước, data cuối sau
             ↓
      ChatBox hiển thị bằng chứng và câu trả lời
```

### Bài toán thực tế

Người dùng có thể hỏi “Giá AAPL hôm qua?”, rồi hỏi “Còn bốn ngày trước?”, hoặc hỏi “Tại sao AAPL giảm và tin nào liên quan?”. Câu hỏi sau phụ thuộc ngữ cảnh, ngày phiên, mã, tool và phạm vi dữ liệu. Một LLM chỉ nhận câu chữ không đủ để bảo đảm con số đúng.

Agent phải giải quyết đồng thời:

1. **Hiểu ý định:** đây là hỏi giá, giải thích thuật ngữ, chạy mô phỏng hay hỏi kiến trúc?
2. **Giữ ngữ cảnh:** mã/ngày/chiến lược nào được giữ từ lượt trước?
3. **Chọn tool:** tool nào có quyền và schema phù hợp?
4. **Kiểm chứng:** kết quả có đúng mã, ngày, đơn vị, phạm vi và giá trị hữu hạn không?
5. **Diễn đạt:** Gemini có thể viết câu giải thích, nhưng không được thay số đã kiểm tra.
6. **Đánh giá:** làm sao biết Agent chọn đúng tool và không hồi quy khi prompt/code thay đổi?

Câu trả lời cốt lõi:

> “Agent không phải nguồn dữ liệu. Agent là lớp điều phối: hiểu câu hỏi, chọn tool được cấp quyền, lấy dữ liệu từ backend, kiểm tra bằng chứng rồi mới diễn đạt. Khi LLM không khả dụng, các luồng đã biết vẫn có local router; khi dữ liệu không xác nhận được, hệ thống phải nói không xác nhận được thay vì đoán.”

## 2. Mental model và luồng dữ liệu

### 2.1. Agent gồm ba lớp, không phải một lời gọi LLM

```mermaid
flowchart LR
    U["Câu hỏi người dùng"] --> I["Interpretation\nlocal rules / Gemini"]
    I --> P["Planning\nchọn tool + tham số"]
    P --> X["Execution\ntool registry"]
    X --> D["Gold / MySQL / retrieval / provider"]
    D --> V["Evidence validation\nvalidate + reconcile"]
    V --> R["Response generation\nGemini hoặc local renderer"]
    R --> UI["Chat UI"]
```

- **Interpretation/planning** quyết định cần làm gì.
- **Execution** chỉ cho phép các tool đã đăng ký và tham số hợp lệ.
- **Evidence/response** quyết định kết quả nào đủ điều kiện xuất hiện và câu chữ diễn giải có vượt quá bằng chứng hay không.

Nếu gộp cả ba lớp vào một prompt “hãy trả lời”, Agent sẽ khó kiểm soát lỗi và khó truy vết.

### 2.2. Luồng chat streaming: bước đọc/ghi

| Bước | Thành phần | Đọc | Ghi hoặc trả | Ý nghĩa kiểm chứng |
|---|---|---|---|---|
| 1 | `ChatBox.tsx` | input, symbol đang chọn, session id | POST request | Biết câu hỏi và ngữ cảnh client gửi gì. |
| 2 | `api/agent.ts` | `localStorage` owner UUID | Header `X-Anchor-Chat`, body JSON | Xác định chủ lịch sử mà không gửi UUID thô vào DB. |
| 3 | `agent.py` endpoint | ChatRequest, owner header | Job stream | Validate browser token và mở service. |
| 4 | `AgentService` | memory, conversation repository | Trace/chat record | Giữ lịch sử và tool trace theo session/owner. |
| 5 | `StockAnalysisAgent.reply` | câu hỏi + memory | local result hoặc LLM plan | Chọn route, tool và clarification. |
| 6 | `tool_registry` | tên tool + args | tool result/error | Chặn tool chưa cấp quyền và args ngoài schema. |
| 7 | `evidence.py` | tool result | checked/rejected trace | Loại số liệu sai, thiếu hoặc mâu thuẫn. |
| 8 | endpoint stream | evidence/data event | NDJSON lines | Evidence có thể hiển thị trước, final answer gửi sau. |
| 9 | `ChatBox` | NDJSON reader | evidence/assistant turn/UI | Không hiển thị raw model output chưa kiểm tra. |

### 2.3. Sơ đồ sequence cho câu hỏi giá

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as ChatBox
    participant E as FastAPI Agent endpoint
    participant S as AgentService
    participant A as StockAnalysisAgent
    participant T as Tool registry
    participant L as Gold/MySQL
    participant V as Evidence

    U->>C: "Giá AAPL hôm qua?"
    C->>E: POST /agent/chat/stream + owner UUID
    E->>S: chat(session, message, symbol, owner)
    S->>A: reply(message, memory)
    A->>T: execute_tool(query_historical_price, args)
    T->>T: Pydantic validate + symbol allowlist
    T->>L: Đọc giá/phiên từ backend
    L-->>T: close, session, source
    T-->>A: tool result
    A->>V: validate(result)
    V-->>E: evidence đã kiểm tra
    E-->>C: NDJSON evidence
    A->>A: render câu trả lời không đổi số liệu
    E-->>C: NDJSON data
    C-->>U: bằng chứng + câu trả lời
```

### 2.4. Local router và Gemini

Agent không gọi Gemini cho mọi câu hỏi. Các luồng quen thuộc như chào hỏi, giải thích thuật ngữ, giá đơn giản, so sánh rõ tham số hoặc mô phỏng có thể chạy bằng Python local. Khi câu hỏi mở/phân tích sâu cần lập kế hoạch, `LLMClient`/orchestration có thể gửi câu hỏi, lịch sử rút gọn và tool schema cho Gemini.

| Nhánh | Ưu điểm | Giới hạn |
|---|---|---|
| Local deterministic | Nhanh, tái lập, không gửi dữ liệu ra provider LLM, chạy được khi thiếu API key | Không hiểu tốt mọi cách diễn đạt mở; không phải hội thoại tổng quát |
| Gemini function calling | Hiểu câu hỏi mở và chọn chuỗi tool linh hoạt hơn | Có latency, quota, chi phí/provider dependency; cần lọc output và bảo vệ dữ liệu |
| Retrieval + response | Trả lời dựa trên guide/report/news được chọn | Chất lượng phụ thuộc index, freshness, ranking và phạm vi tài liệu |

Không có API key không có nghĩa Agent trở thành một LLM local. `LLM_PROVIDER=local` là bộ quy tắc Python có phạm vi hỗ trợ giới hạn.

### 2.5. Function calling: mô hình đề xuất, backend quyết định

Function calling không nên được hiểu là Gemini tự chạy Python. Mô hình chỉ trả tên tool và arguments theo schema; backend mới:

1. kiểm tra tool có trong registry;
2. kiểm tra arguments là object và không có field ngoài model;
3. validate bằng Pydantic;
4. normalize symbol;
5. kiểm tra symbol thuộc danh mục/được lưu;
6. gọi callable Python;
7. biến exception thành lỗi an toàn;
8. đưa result qua evidence validation.

```text
Gemini: "gọi query_historical_price với symbol=AAPL, as_of=..."
             ↓ đề xuất
Backend: registry + schema + allowlist + evidence
             ↓ quyết định thực thi hoặc từ chối
```

Mô hình không được nhận quyền đọc SQL, shell, path tùy ý hoặc environment variable. Registry là capability boundary.

### 2.6. Retrieval/RAG: tìm tài liệu không phải tìm sự thật tuyệt đối

`retrieval.py` kết hợp nhiều tín hiệu tìm kiếm:

- keyword/BM25;
- vector TF-IDF/SVD trong sqlite-vec;
- semantic E5 khi có model;
- RRF để trộn thứ hạng;
- ưu tiên thuật ngữ tài chính và giới hạn số tài liệu trả về.

Luồng RAG:

```text
câu hỏi
  → truy vấn index
  → top documents
  → kiểm tra source/kind/date/limit
  → đưa đoạn được phép vào response generation
  → câu trả lời có reference như [E1]
```

RAG giúp câu trả lời bám tài liệu, nhưng không tự chứng minh tài liệu mới nhất, đúng mã hay đúng nguyên nhân. Ví dụ tin “AAPL giảm” cùng ngày chỉ chứng minh có tiêu đề liên quan; không đủ chứng minh tin đó là nguyên nhân giá giảm.

### 2.7. Conversation memory và owner boundary

Frontend tạo UUID v4 trong `localStorage`, gửi qua `X-Anchor-Chat`. Backend kiểm tra UUID v4 rồi lưu hash SHA-256 làm owner identifier. Conversation repository lọc history/feedback theo owner và session.

Memory có nhiều phạm vi:

- lịch sử chat lâu dài trong MySQL;
- context ngắn của vài lượt gần nhất cho câu nối tiếp;
- Redis cache tạm nếu cấu hình;
- mẫu học từ lời sửa khi kết quả trước đã được kiểm chứng.

Lời assistant cũ không được dùng làm bằng chứng giá mới. Memory giữ tham số/mối liên hệ để hiểu câu tiếp theo; tool phải chạy lại khi cần số liệu.

### 2.8. Evidence gate và response generation

`evidence.validate` kiểm tra theo tool:

- JSON serializable, không NaN/infinity;
- đúng symbol và session;
- giá hữu hạn, dương, volume hợp lệ;
- RSI trong khoảng 0–100;
- forecast đúng model/horizon/reference và target range;
- backtest khớp run đã xác minh;
- search result có source/text hợp lệ và tin nằm trong cửa sổ cho phép.

`reconcile` phát hiện các tool cùng mã nhưng khác ngày/giá/anchor. `checked_summary` giới hạn phần Gemini diễn giải: phải có reference hợp lệ, không tự thêm số/URL/khẳng định nguyên nhân hoặc lời khuyên mua bán bị cấm.

Điểm quan trọng: evidence gate là **fail closed** cho kết quả không xác nhận được. Nó không sửa dữ liệu bằng cách đoán.

### 2.9. Feedback và đánh giá

Người dùng có thể bấm 👍/👎; feedback gắn với message/owner và có thể kèm lý do như sai mã, sai ngày, sai số liệu hoặc hiểu sai ý. Airflow chạy `agent_quality.py` riêng để kiểm tra bộ câu hỏi và tổng hợp feedback; nó không tự sửa code hoặc tự huấn luyện Gemini.

Đánh giá cần tách:

- **tool selection:** chọn đúng tool/args;
- **retrieval:** tài liệu đúng có nằm top-k không;
- **conversation:** giữ mã/ngày/vốn qua lượt sau;
- **evidence correctness:** số liệu có đúng và nhất quán không;
- **response quality:** câu diễn giải có vượt bằng chứng không;
- **latency/error:** thời gian và tỷ lệ fail theo nhóm câu hỏi.

Một bộ benchmark nội bộ đạt 40/40 không chứng minh Agent hiểu mọi câu hỏi chưa từng thấy; cần nêu nguồn câu hỏi, dữ liệu mô phỏng/thật, cấu hình E5/Gemini và phạm vi test.

## 3. Bản đồ code và cú pháp/pattern trọng tâm

### 3.1. Bản đồ backend Agent

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Điểm vào Agent | [`backend/app/agent/agent.py`](../backend/app/agent/agent.py) | `StockAnalysisAgent.reply`, thứ tự ưu tiên guide/simulation/local/LLM. |
| Orchestration LLM | [`backend/app/agent/orchestration.py`](../backend/app/agent/orchestration.py) | Lập kế hoạch, giới hạn tool call và Gemini branch. |
| LLM adapter | [`backend/app/agent/llm_client.py`](../backend/app/agent/llm_client.py) | Provider Gemini, timeout/retry/fallback theo cấu hình. |
| Tool registry | [`backend/app/agent/tool_registry.py`](../backend/app/agent/tool_registry.py) | Tool functions, Pydantic models, descriptions, `execute_tool`. |
| Tool thực thi | [`backend/app/agent/tools/`](../backend/app/agent/tools/) | Stock, fundamental, system, walk-forward và global tools. |
| Conversation memory | [`backend/app/agent/memory.py`](../backend/app/agent/memory.py) | Context, quote parameters và learned patterns. |
| Retrieval | [`backend/app/agent/retrieval.py`](../backend/app/agent/retrieval.py), [`semantic.py`](../backend/app/agent/semantic.py) | BM25/vector/E5 và giới hạn nguồn. |
| Evidence | [`backend/app/agent/evidence.py`](../backend/app/agent/evidence.py) | `validate`, `reconcile`, `checked_summary`. |
| Review/fallback | [`backend/app/agent/review.py`](../backend/app/agent/review.py) | Giới hạn thử nguồn khác và xử lý thiếu dữ liệu. |
| Feedback | [`backend/app/database/repositories/conversation_repository.py`](../backend/app/database/repositories/conversation_repository.py) | Lưu lịch sử, owner và feedback. |
| Service | [`backend/app/services/agent_service.py`](../backend/app/services/agent_service.py) | Kết nối request, memory, Agent và persistence. |
| API | [`backend/app/api/v1/endpoints/agent.py`](../backend/app/api/v1/endpoints/agent.py) | chat JSON, chat stream, history, sessions, feedback. |
| Đánh giá | [`backend/scripts/agent_quality.py`](../backend/scripts/agent_quality.py), [`evaluate_agent.py`](../backend/scripts/evaluate_agent.py), [`benchmark_agent.py`](../backend/scripts/benchmark_agent.py) | Bộ test, benchmark và báo cáo chất lượng. |

### 3.2. Bản đồ frontend Agent

| Trách nhiệm | Vị trí đã đối chiếu | Điểm cần đọc |
|---|---|---|
| Chat UI | [`frontend/src/components/agent/ChatBox.tsx`](../frontend/src/components/agent/ChatBox.tsx) | Session state, submit, evidence, history và loading. |
| API stream | [`frontend/src/api/agent.ts`](../frontend/src/api/agent.ts) | `sendChat`, NDJSON reader, owner header và timeout. |
| Render message | [`ChatMessage.tsx`](../frontend/src/components/agent/ChatMessage.tsx) | Câu trả lời, tools, suggested questions. |
| Feedback | [`AnswerFeedback.tsx`](../frontend/src/components/agent/AnswerFeedback.tsx) | PUT feedback theo message id. |
| Tool display | [`ToolCallDisplay.tsx`](../frontend/src/components/agent/ToolCallDisplay.tsx) | Hiển thị trace phù hợp cho người dùng. |
| Types | [`frontend/src/types/agent.ts`](../frontend/src/types/agent.ts) | Shape của response/turn/session/feedback. |

### 3.3. Pattern cú pháp cần hiểu

#### a. Registry map tên → schema → callable

```python
TOOL_FUNCTIONS[name] = function
TOOL_MODELS[name] = PydanticInput

return TOOL_FUNCTIONS[name](**validated_kwargs)
```

Map này tạo capability allowlist. Thêm function vào Python chưa đủ; muốn Agent gọi được cần đăng ký description, input model và function. Ngược lại, tool có schema nhưng không có callable cũng không được thực thi.

#### b. Pydantic validation trước side effect

`model.model_validate(arguments)` biến input không tin cậy thành kwargs đã kiểm tra. Registry còn từ chối field ngoài `model_fields`, normalize symbol và kiểm tra danh mục. Validation ở đây là boundary bảo mật và correctness, không phải chỉ để type hint.

#### c. NDJSON streaming

Backend yield mỗi event thành một dòng JSON:

```text
{"evidence":"..."}\n
{"data":{...}}\n
```

Frontend phải giữ `pending` khi chunk HTTP cắt giữa một dòng, ghép với chunk sau rồi mới `JSON.parse`. Không được giả định một lần `reader.read()` tương ứng một JSON object.

#### d. Callback evidence

Endpoint truyền `on_evidence=lambda text: events.put(...)` vào service/Agent. Callback đưa bằng chứng ra trước khi toàn bộ response hoàn tất, nhưng final `data` vẫn chỉ được gửi sau validation. Đây là streaming progress có kiểm soát, không phải stream raw token của LLM.

#### e. Hash owner token

Client giữ UUID để định danh trình duyệt; server kiểm tra format và hash bytes trước khi dùng làm owner key. Hash giảm việc lưu token thô trong DB, nhưng token trong localStorage vẫn là credential bearer cho lịch sử tương ứng: ai có token có thể truy cập phạm vi đó.

#### f. Fail-closed validator

```python
try:
    validate(...)
except (...):
    return {"error": INVALID}
```

Validator biến dữ liệu không hợp lệ thành lỗi kiểm soát. Nó không “sửa” số bằng fallback tùy ý. Khi thiếu actual hoặc xung đột nguồn, câu trả lời phải giữ trạng thái chưa xác nhận.

### 3.4. Cách lần theo một câu Agent trả sai

1. Lưu nguyên câu hỏi, session id và owner context.
2. Xem `answer_source`: local hay Gemini.
3. Đọc tool trace: tool name, arguments, result, error.
4. Kiểm tra registry đã validate args và symbol chưa.
5. Đọc `evidence.validate`/`reconcile` xem result bị loại hay không.
6. So actual tool data với Gold/API/MySQL cùng timestamp.
7. Kiểm tra memory có giữ nhầm mã/ngày/vốn từ lượt trước không.
8. Kiểm tra response generation có thêm số/nhân quả ngoài source không.
9. Nếu là retrieval, kiểm tra kind, source, published time và top-k.
10. Nếu là UI, kiểm tra NDJSON parse, session switch và state update.

## 4. Tư duy thiết kế và trade-off

### 4.1. Vì sao tool-first cho số liệu?

Giá, indicator, forecast và backtest là dữ liệu có cấu trúc và có thể kiểm tra. Tool gọi trực tiếp service/backend nên có thể xác định symbol, session, source và version. LLM chỉ nên hiểu câu hỏi và diễn đạt kết quả.

**Đánh đổi:** cần xây nhiều schema/tool và giữ chúng đồng bộ với service. Nhưng đổi lại, giảm nguy cơ LLM tự sinh số và có trace để audit.

### 4.2. Vì sao giữ local fallback?

Local router cho các luồng quen thuộc nhanh, tái lập và không phụ thuộc Gemini key/quota. Nó cũng là fallback hợp lý khi provider LLM không sẵn sàng.

**Đánh đổi:** local không hiểu mọi câu hỏi mở; không nên quảng bá nó như một LLM tổng quát. Cần hiển thị/ghi `answer_source` để biết kết quả đến từ nhánh nào.

### 4.3. Vì sao Agent có thể hỏi lại?

Một câu “giá VN” có thể là tổng quan thị trường hoặc một mã; “ABV” có thể chưa được xác nhận là symbol hợp lệ; backtest thiếu vốn/đơn vị có thể làm kết quả sai. Hỏi lại trước khi gọi tool là bảo vệ correctness, không phải Agent “không thông minh”.

**Đánh đổi:** thêm một lượt tương tác và latency. Nhưng chạy sai tool rồi trả số sai có chi phí lớn hơn.

### 4.4. Vì sao memory không được làm bằng chứng?

Lời trợ lý cũ có thể sai, stale hoặc được tạo trước khi provider sửa dữ liệu. Memory chỉ giữ tham số/ngữ cảnh để nối câu; số mới phải gọi tool và validate lại.

**Đánh đổi:** một số câu nối tiếp phải đọc lại dữ liệu, nhưng kết quả có thể cập nhật theo Gold hiện tại và không tái sử dụng hallucination.

### 4.5. Vì sao tách retrieval số liệu và retrieval tài liệu?

Tra giá cần lookup có cấu trúc theo symbol/session/close. Tra “tại sao”, thuật ngữ hoặc hướng dẫn cần search text/document. Dùng RAG để tự trả giá sẽ không tốt bằng tool dữ liệu; dùng database query cho câu hỏi khái niệm cũng không phù hợp.

**Đánh đổi:** nhiều route/tool và cần xác định intent tốt. Nhưng mỗi loại câu hỏi có nguồn sự thật đúng hơn.

### 4.6. Vì sao stream evidence thay vì stream raw Gemini text?

Stream raw text có thể hiển thị câu chưa kiểm chứng, số sai hoặc lời giải thích đang bị thay đổi. Stream evidence đã kiểm tra trước, rồi gửi final answer sau, giúp UI phản hồi sớm nhưng giữ ranh giới correctness.

**Đánh đổi:** người dùng không thấy từng token và có thể phải chờ final prose; đổi lại, không lộ intermediate reasoning/raw model output và giảm thông tin mâu thuẫn.

### 4.7. Khi nào kiến trúc Agent này không còn phù hợp?

Cần đánh giá lại nếu:

- số tool tăng đến mức prompt/schema vượt khả năng quản lý;
- cần quyền theo user/role thật thay vì owner token trình duyệt;
- cần multi-tenant isolation, audit và secret management chặt hơn;
- cần event streaming lâu, reconnect, cancel và backpressure mạnh;
- cần knowledge base lớn hơn SQLite/index hiện tại;
- cần đánh giá độc lập theo rubric nội dung thay vì chỉ tool/keyword checks;
- cần model provider khác nhưng schema/converter hiện tại phụ thuộc format cụ thể;
- cần Agent tự thực hiện hành động có side effect như đặt lệnh thật.

Đặc biệt, nếu thêm công cụ có side effect, phải có authorization, confirmation và idempotency riêng; không được chỉ thêm tên vào registry.

## 5. Điểm gãy và câu hỏi phản biện

### 5.1. Bảng điểm gãy

| Điểm gãy | Biểu hiện | Cách kiểm tra | Câu trả lời ngắn |
|---|---|---|---|
| LLM tự bịa số | Câu có giá/metric không có tool trace | Kiểm tra tool/evidence và `checked_summary` | “Số liệu phải đến từ tool được kiểm chứng; nếu thiếu evidence thì không trả như sự thật.” |
| Tool schema quá rộng | Model gửi field/path/SQL lạ | Đọc `execute_tool` và Pydantic model | “Registry chặn field ngoài schema và không cấp shell/SQL tùy ý.” |
| Symbol chưa xác nhận | Agent tra mã mặc định hoặc mã sai | Kiểm tra allowlist và clarification | “Mã chưa được xác nhận phải hỏi lại, không thay bằng mã gần giống.” |
| Memory giữ giá cũ | Câu nối tiếp lặp số stale | Xem memory chỉ giữ args hay dùng assistant text | “Memory nối ngữ cảnh; số liệu mới vẫn phải gọi tool.” |
| Tool trả xung đột | Hai tool cùng mã khác giá/ngày | Chạy `reconcile` | “Trace xung đột bị đánh dấu invalid, không chọn số tùy tiện.” |
| Retrieval dùng tin làm nguyên nhân | Câu kết luận ‘giá giảm vì tin X’ | Kiểm tra source và rule diễn giải | “Tiêu đề liên quan không chứng minh quan hệ nhân quả.” |
| NDJSON parse lỗi | Chat dừng giữa câu/JSON | Kiểm tra pending buffer và chunk boundary | “Một read không đảm bảo một dòng; client phải ghép buffer trước parse.” |
| Stream trả raw output | UI thấy câu chưa kiểm tra | Đọc endpoint stream và event order | “Chỉ evidence đã kiểm tra rồi final data được stream.” |
| Gemini timeout/quota | Câu hỏi mở lỗi nhưng luồng cơ bản vẫn chạy | Xem provider/answer_source/budget | “Local fallback phục vụ luồng đã biết; không giả vờ là LLM tổng quát.” |
| UUID owner bị lộ | Người có token xem/xóa history | Kiểm tra header, hash và authorization | “UUID là bearer credential trong phạm vi lịch sử; hash DB không thay quyền truy cập.” |
| Feedback lẫn owner | User sửa/xóa message người khác | Kiểm tra repository filter owner | “Feedback/history phải khóa theo owner và message/session.” |
| Tool exception lộ stack trace | Response chứa nội bộ | Xem exception mapping/log | “Client nhận lỗi an toàn; chi tiết kỹ thuật nằm ở log được kiểm soát.” |
| Benchmark nội bộ bị overfit | Điểm cao trên câu đã dùng để sửa | So fixture/report và câu mới | “Kết quả nội bộ chỉ chứng minh regression trên bộ đó, không phải generalization.” |
| Tool side effect không confirmation | Agent chạy hành động ngoài ý muốn | Kiểm tra quyền, confirmation, idempotency | “Tool đọc và tool ghi phải có policy khác; không cấp side effect chỉ bằng function calling.” |
| News stale/ngoài phạm vi | Agent dùng bài quá cũ hoặc sai mã | Kiểm tra published window/source/symbol | “Tin phải qua giới hạn freshness/source; coverage news không phải toàn thị trường.” |

### 5.2. Câu hỏi phản biện thường gặp

**Câu 1 — “AI Agent có tự biết giá đúng không?”**

Trả lời: Không. Agent phải gọi tool đọc dữ liệu backend; LLM chỉ lập kế hoạch/diễn đạt. Nếu tool không xác nhận được giá, câu trả lời phải báo thiếu hoặc chưa xác nhận.

**Câu 2 — “Function calling có nghĩa Gemini được chạy code Python trực tiếp?”**

Trả lời: Không. Gemini đề xuất tên và arguments; backend registry validate rồi mới gọi callable Python. Capability nằm ở backend, không nằm trong model.

**Câu 3 — “Tại sao phải validate lần nữa sau khi tool đã chạy?”**

Trả lời: Tool có thể lỗi, trả sai mã/ngày, NaN, xung đột nguồn hoặc kết quả không phù hợp tham số. Evidence gate là lớp kiểm tra trước khi số liệu trở thành câu trả lời.

**Câu 4 — “Agent nhớ câu trước thì có thể lấy giá từ câu trả lời cũ không?”**

Trả lời: Không nên. Memory giữ mã/ngày/tham số để hiểu câu tiếp theo; giá và metric cần được gọi lại từ nguồn được kiểm chứng.

**Câu 5 — “Có RAG thì Agent biết mọi tin tức đúng không?”**

Trả lời: Không. RAG chỉ tìm trong phạm vi index và cửa sổ dữ liệu đã cấu hình. Tin liên quan không tự chứng minh nguyên nhân, và coverage tin quốc tế còn hạn chế.

**Câu 6 — “Tại sao Agent hỏi lại mã thay vì đoán mã gần giống?”**

Trả lời: Đoán sai mã tạo số liệu hoàn toàn sai nhưng có vẻ hợp lệ. Hỏi lại là cách bảo vệ symbol boundary và provenance.

**Câu 7 — “Gemini lỗi thì Agent có ngừng hoạt động hoàn toàn không?”**

Trả lời: Không với các luồng local đã hỗ trợ: local router có thể trả lời giá, hướng dẫn hoặc mô phỏng theo rule. Nhưng local mode không phải chat LLM tổng quát.

**Câu 8 — “Streaming chat có phải raw token streaming không?”**

Trả lời: Không. Endpoint stream NDJSON evidence đã kiểm tra trước, sau đó data/final answer; không gửi raw model output chưa qua evidence gate.

**Câu 9 — “UUID trong localStorage có bảo mật như JWT không?”**

Trả lời: Không nên gọi như vậy. Nó là bearer identifier cho phạm vi lịch sử, được hash khi lưu; ai có token có thể dùng quyền tương ứng. Đây không phải authentication/authorization đầy đủ.

**Câu 10 — “Một benchmark Agent đạt 100% có chứng minh Agent tốt không?”**

Trả lời: Chỉ trong phạm vi fixture, dữ liệu, cấu hình và rubric của benchmark đó. Nếu bộ câu hỏi được dùng để sửa code, cần câu chưa thấy và chấm nội dung để đo generalization.

**Câu 11 — “Tại sao không cho Agent nhận câu SQL để linh hoạt hơn?”**

Trả lời: SQL tùy ý mở rộng capability, rò dữ liệu và nguy cơ injection/side-channel. Tool có schema hẹp giúp kiểm soát phạm vi, audit và kiểu dữ liệu.

**Câu 12 — “Agent có thể kết luận AAPL giảm vì một bài báo tìm được không?”**

Trả lời: Không chỉ từ việc bài báo liên quan. Có thể nói có tiêu đề cùng chủ đề/thời điểm; quan hệ nhân quả cần bằng chứng riêng và không được tự thêm vào prose.

**Câu 13 — “Nếu hai tool trả hai giá khác nhau, chọn tool mới nhất được không?”**

Trả lời: Không tự động. `reconcile` đánh dấu xung đột; cần kiểm tra session, source, ingestion time và version trước khi quyết định nghiệp vụ.

**Câu 14 — “Tool đọc và tool chạy backtest có cùng mức rủi ro không?”**

Trả lời: Không. Backtest vẫn side effect về CPU/thời gian và có thể tốn tài nguyên; tool ghi/xóa/đặt lệnh còn cần authorization, confirmation và idempotency chặt hơn.

**Câu 15 — “Câu trả lời local có đáng tin hơn Gemini không?”**

Trả lời: Local dễ tái lập trong phạm vi rule và không phụ thuộc LLM, nhưng không tự động đúng hơn. Cả hai nhánh đều phải dùng tool/evidence khi trả số liệu; chất lượng phải đo theo loại câu hỏi.

## 6. Quiz tự kiểm tra

### Câu 1 — Vai trò đúng nhất của AI Agent là gì?

A. Database chứa toàn bộ giá.
B. Lớp điều phối câu hỏi, tool, bằng chứng và diễn đạt.
C. Airflow scheduler mới.
D. Nơi duy nhất train model.

**Đáp án: B.**

**Giải thích đúng:** Agent nối ngôn ngữ tự nhiên với capability backend có kiểm soát.

**Vì sao các lựa chọn khác sai:** A là storage; C là orchestration; D là forecasting pipeline, không phải Agent.

### Câu 2 — Khi Gemini đề xuất tool call, ai thực thi tool?

A. Gemini tự chạy Python.
B. `tool_registry.execute_tool` và callable backend sau validation.
C. React chạy SQL.
D. MinIO chọn hàm.

**Đáp án: B.**

**Giải thích đúng:** Model chỉ đề xuất tên/args; backend quyết định có cho phép và gọi hàm nào.

**Vì sao các lựa chọn khác sai:** A nhầm function calling với code execution tự do; C phá ranh giới; D không có vai trò orchestration.

### Câu 3 — Tại sao cần Pydantic validation trong registry?

A. Để đổi màu chat.
B. Để kiểm tra type/field/rule của arguments trước khi gọi tool.
C. Để train Gemini.
D. Để lưu Parquet.

**Đáp án: B.**

**Giải thích đúng:** Validation là boundary correctness và capability control.

**Vì sao các lựa chọn khác sai:** A/C/D không phải trách nhiệm của input model.

### Câu 4 — Tình huống model gửi field `sql` vào tool giá

Hành vi đúng là gì?

A. Thực thi SQL vì model đã yêu cầu.
B. Từ chối vì field ngoài schema/tool capability.
C. Gửi SQL cho React.
D. Đoán ý định và chạy query gần nhất.

**Đáp án: B.**

**Giải thích đúng:** Registry từ chối arguments có key ngoài model fields.

**Vì sao các lựa chọn khác sai:** A/C mở lỗ hổng quyền; D biến lỗi input thành hành động không kiểm soát.

### Câu 5 — Memory của Agent nên được dùng thế nào?

A. Là nguồn giá mới duy nhất.
B. Giữ context/parameters để nối câu; số liệu mới vẫn gọi tool.
C. Thay thế evidence validator.
D. Bỏ qua session id.

**Đáp án: B.**

**Giải thích đúng:** Assistant text có thể stale/sai; tool mới cung cấp dữ liệu kiểm chứng.

**Vì sao các lựa chọn khác sai:** A/C gây hallucination; D làm trộn cuộc trò chuyện.

### Câu 6 — Vì sao Agent hỏi lại “giá VN”?

A. Vì backend không có API nào.
B. Vì “VN” có thể là tổng quan thị trường hoặc một mã/ý định chưa đủ rõ.
C. Vì Gemini luôn bị tắt.
D. Vì MinIO không lưu giá.

**Đáp án: B.**

**Giải thích đúng:** Clarification tránh gọi nhầm tool hoặc mã mặc định.

**Vì sao các lựa chọn khác sai:** A/C/D không suy ra từ câu hỏi và không phản ánh thiết kế.

### Câu 7 — NDJSON reader phải giữ `pending` vì sao?

A. Một lần đọc HTTP luôn chứa nhiều JSON hoàn chỉnh.
B. Chunk có thể cắt giữa dòng/UTF-8; cần ghép trước khi parse.
C. Để cache MySQL.
D. Để retry Airflow.

**Đáp án: B.**

**Giải thích đúng:** Transport chunk boundary không trùng event boundary.

**Vì sao các lựa chọn khác sai:** A là giả định sai; C/D không liên quan client stream parser.

### Câu 8 — Event nào nên đến trước final `data` trong stream hiện tại?

A. Raw token Gemini.
B. Evidence đã kiểm tra nếu có.
C. Stack trace Python.
D. SQL query bí mật.

**Đáp án: B.**

**Giải thích đúng:** UI có thể hiển thị bằng chứng trong lúc chờ final answer mà không lộ output chưa xác nhận.

**Vì sao các lựa chọn khác sai:** A không phải contract hiện tại; C/D vi phạm an toàn và boundary.

### Câu 9 — Nếu `evidence.validate` thấy giá NaN thì nên làm gì?

A. Đổi NaN thành 0.
B. Trả lỗi/invalid và không dùng kết quả như số liệu.
C. Hỏi Gemini đoán.
D. Lấy giá từ assistant cũ.

**Đáp án: B.**

**Giải thích đúng:** Validator fail-closed để tránh biến missing thành giá giả.

**Vì sao các lựa chọn khác sai:** A/C/D đều tạo hoặc tái sử dụng dữ liệu không có bằng chứng.

### Câu 10 — Hai tool cùng mã trả hai close khác nhau

Hành vi đúng là gì?

A. Luôn chọn tool gọi sau.
B. `reconcile` đánh dấu xung đột, cần điều tra trước khi trả số.
C. Lấy trung bình hai giá.
D. Chọn giá cao hơn.

**Đáp án: B.**

**Giải thích đúng:** Xung đột có thể do session/source/version khác nhau; trung bình là bịa dữ liệu.

**Vì sao các lựa chọn khác sai:** A/C/D không có quy tắc nghiệp vụ và che giấu inconsistency.

### Câu 11 — RAG chứng minh điều gì?

A. Mọi tài liệu trên Internet đều đã được đọc.
B. Agent tìm được các tài liệu trong phạm vi index/ranking cho truy vấn.
C. Tin tìm được là nguyên nhân giá đổi.
D. Forecast chắc chắn đúng.

**Đáp án: B.**

**Giải thích đúng:** Retrieval có phạm vi, freshness và ranking; nó không tự tạo causal proof hay model validation.

**Vì sao các lựa chọn khác sai:** A quá rộng; C nhầm correlation/related headline với causation; D không liên quan.

### Câu 12 — Owner UUID được hash để làm gì?

A. Để biến nó thành giá cổ phiếu.
B. Để lưu định danh chủ lịch sử dưới dạng hash thay vì token thô trong DB.
C. Để cấp quyền admin.
D. Để mã hóa toàn bộ nội dung chat.

**Đáp án: B.**

**Giải thích đúng:** Hash bảo vệ representation trong DB, nhưng token client vẫn là bearer credential và không thay authentication đầy đủ.

**Vì sao các lựa chọn khác sai:** A/C/D phóng đại tác dụng của SHA-256 owner hash.

### Câu 13 — Tình huống Gemini không khả dụng

Phát biểu đúng là gì?

A. Mọi Agent response đều chắc chắn mất.
B. Local router vẫn có thể xử lý các luồng đã hỗ trợ, nhưng không phải LLM tổng quát.
C. React tự train Gemini.
D. Backend tự bịa câu trả lời mở.

**Đáp án: B.**

**Giải thích đúng:** Local fallback là rule-based/deterministic cho phạm vi giới hạn.

**Vì sao các lựa chọn khác sai:** A bỏ qua fallback; C không có trong architecture; D vi phạm nguyên tắc không bịa.

### Câu 14 — Benchmark 40/40 trên fixture nội bộ chứng minh điều gì?

A. Agent hiểu mọi câu hỏi ngoài đời.
B. Agent đạt fixture/rubric/config đã đo; cần câu mới và đánh giá nội dung để kết luận rộng hơn.
C. Forecast model sinh lời.
D. Data lakehouse không còn lỗi.

**Đáp án: B.**

**Giải thích đúng:** Bộ test có phạm vi và có thể đã được dùng để sửa hệ thống.

**Vì sao các lựa chọn khác sai:** A overgeneralization; C/D là các thuộc tính khác không được benchmark đó đo.

### Câu 15 — Vì sao không cho Agent tự nhận lệnh đặt giao dịch thật chỉ bằng function calling?

A. Vì function calling không thể trả JSON.
B. Vì hành động có side effect cần authorization, confirmation, audit, idempotency và policy riêng.
C. Vì React không có button.
D. Vì MinIO chỉ lưu Parquet.

**Đáp án: B.**

**Giải thích đúng:** Tool registry là capability boundary; tool đọc dữ liệu và tool tạo hành động có rủi ro hoàn toàn khác.

**Vì sao các lựa chọn khác sai:** A sai về kỹ thuật; C/D không giải quyết quyền và side effect.

## Ghi nhớ trước khi thuyết trình

Nếu chỉ còn 20 giây, hãy nói:

> “AI Agent không tự biết giá; nó hiểu câu hỏi, chọn tool được cấp quyền, validate tham số, lấy dữ liệu backend, kiểm tra evidence rồi mới diễn đạt. Local router xử lý luồng quen thuộc; Gemini hỗ trợ câu hỏi mở nhưng không được thay số đã kiểm tra. Memory chỉ giữ ngữ cảnh, không phải bằng chứng. RAG chỉ tìm tài liệu trong phạm vi index; tin liên quan không chứng minh nguyên nhân. Chất lượng phải đo riêng tool selection, retrieval, hội thoại, evidence, response và latency.”

## Hoàn tất bộ tài liệu Mục 1

Bộ tài liệu hiện được tách thành các file Markdown độc lập:

1. [`00_index.md`](00_index.md) — mục lục, ma trận tám thành phần và câu trả lời cốt lõi.
2. [`01_kien_truc_end_to_end.md`](01_kien_truc_end_to_end.md) — bức tranh toàn hệ thống và hai luồng chính.
3. [`02_frontend_backend.md`](02_frontend_backend.md) — React, FastAPI và contract request/response.
4. [`03_lakehouse_storage.md`](03_lakehouse_storage.md) — Bronze/Silver/Gold, Parquet, MinIO và MySQL.
5. [`04_airflow_ml.md`](04_airflow_ml.md) — Airflow, ML, scoring, baseline và walk-forward.
6. `05_ai_agent_phan_bien.md` — AI Agent, tool calling, retrieval, memory và phản biện.
