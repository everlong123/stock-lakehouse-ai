# 02 — Nhận diện mã và trường hợp “ko”

> **Mục tiêu:** giải thích vì sao Agent không tự đoán “ko” là `KO`, và cách hệ thống phân biệt ticker, alias, từ phủ định, mã ngắn và tham chiếu hội thoại.

## 1. Tóm tắt 30 giây và bài toán thực tế

`KO` là ticker hợp lệ của Coca-Cola, nhưng `ko` trong tiếng Việt thường là viết tắt “không”. Nếu Agent luôn uppercase mọi token, câu “ko chạy backtest” có thể bị hiểu thành mã KO và chạy sai flow. Vì vậy `dialogue.instruments()` chỉ nhận token chữ thường khi có bằng chứng đủ rõ; token ngắn/khẩu ngữ bị loại. Khi ambiguity còn lại, Agent hỏi lại.

```text
raw message
  → remove time references
  → alias/company mapping
  → ticker token extraction
  → uppercase + supported universe check
  → short-token ambiguity filter
  → prior context/reference resolution
  → confirmed symbol hoặc clarification
```

## 2. Mental model và luồng dữ liệu

### 2.1. Ticker và language token

```mermaid
flowchart TD
    M["message: ko / KO / mã KO"] --> T["token extractor"]
    T --> C{"Context rõ?"}
    C -->|KO uppercase / mã KO| K["candidate KO"]
    C -->|ko trong câu phủ định| N["language word, không ticker"]
    C -->|ambiguous| Q["clarify symbol/request"]
    K --> V["supported/storage validation"]
    V --> R["tool route"]
```

### 2.2. Quy tắc hiện tại

`instruments(message)`:

- loại time reference trước khi tìm token;
- chỉ giữ token thuộc `SUPPORTED_UNIVERSE`;
- token lowercase ngắn hơn 3 ký tự bị bỏ qua, trừ token được viết uppercase hoặc rõ context;
- một số từ văn nói như `con`, `cho`, `hay`, `nay`, `the`, `anh`, `ban` bị loại;
- giữ thứ tự mã xuất hiện để hỗ trợ “mã thứ hai”.

Do đó:

| Input | Cách xử lý kỳ vọng |
|---|---|
| `KO` | Có thể nhận là ticker uppercase nếu route yêu cầu mã. |
| `ko` | Không tự nhận là KO; xem context là ngôn ngữ/phủ định. |
| `mã KO` | Context explicit → candidate KO. |
| `giá ko?` | Ambiguous/không đủ → hỏi lại hoặc xử lý conversation, không tra tự động. |
| `ko chạy backtest` | Simulation parser nhận phủ định, không chạy KO. |
| `giá coca cola` | Alias có đối chiếu → map KO. |

### 2.3. Alias và correction

`ALIASES` map một số tên doanh nghiệp đã đối chiếu đến ticker. `resolve_references()` thay alias trước, xử lý correction dạng “không phải X mà là Y”, rồi mới giữ mã/ngày từ memory. Nếu correction target không nằm universe, Agent hỏi lại thay vì gần đúng.

### 2.4. Context hội thoại

Nếu lượt trước đang pending symbol và người dùng trả `KO` uppercase, Agent có thể ghép mã vào câu cũ. Nếu lượt trước có hai mã, “mã thứ hai” giữ đúng thứ tự mention. Nếu có `nó/mã đó`:

- một mã trong memory → thay thế;
- hai mã → hỏi mã nào;
- không có tiền đề → hỏi lại.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Token/alias/reference | [`backend/app/agent/dialogue.py`](../../backend/app/agent/dialogue.py) |
| Symbol validation | [`backend/app/agent/tool_registry.py`](../../backend/app/agent/tool_registry.py) |
| Simulation “ko” patterns | [`backend/app/agent/simulation.py`](../../backend/app/agent/simulation.py) |
| Universe | [`backend/app/core/constants.py`](../../backend/app/core/constants.py) |
| Alias data | [`backend/app/agent/retrieval.py`](../../backend/app/agent/retrieval.py) |
| Dialogue tests | [`backend/tests/test_agent_context_upgrade.py`](../../backend/tests/test_agent_context_upgrade.py) |

### Pattern cần hiểu

- Regex `_TOKEN` tìm token nhưng không đủ để quyết định ticker.
- `token.isupper()` là một tín hiệu context, không phải proof duy nhất.
- `len(code) < 3` filter giảm ambiguity nhưng không loại mọi case.
- `_QUESTION = khong|ko|kh|k|hong|...` trong simulation xử lý language intent.
- `fullmatch` giúp câu phủ định không bị partial parse thành backtest command.

## 4. Tư duy thiết kế và trade-off

### Vì sao không uppercase mọi thứ?

Uppercase giúp normalize ticker nhưng phá ngữ nghĩa tiếng Việt. Một token `ko` có hai vai trò; false positive query KO tệ hơn một lượt hỏi lại.

### Vì sao explicit uppercase được ưu tiên?

Người dùng viết `KO` hoặc `mã KO` đang đưa bằng chứng format ticker rõ hơn. Tuy nhiên tool registry vẫn kiểm symbol/storage sau đó.

### Vì sao hỏi lại?

Đoán sai mã tạo dữ liệu hợp lệ về mặt hình thức nhưng sai đối tượng. Clarification bảo vệ financial correctness.

### Trade-off

Strict ambiguity giảm automation/tiện lợi và có thể hỏi lại câu người dùng thực ra định nói KO. Nhưng fallback hỏi lại dễ sửa hơn so với trả giá sai không nhận ra.

## 5. Điểm gãy và câu hỏi phản biện

| Input/điểm | Trả lời ngắn |
|---|---|
| `ko` | Không tự map KO vì có thể là “không”. |
| `KO` | Explicit ticker candidate, vẫn validate. |
| `mã KO` | Context rõ hơn token độc lập. |
| “không chạy backtest” | Language negative, không phải ticker. |
| Alias | Chỉ dùng alias đã đối chiếu. |
| “nó” với 2 mã | Hỏi lại mã nào. |
| Mã lạ gần giống | Không tự sửa thành mã khác. |

**Câu hỏi gài:** “KO có trong universe, sao gõ ‘ko’ không tra luôn?”

> Vì cùng chuỗi chữ có thể là từ phủ định tiếng Việt. Agent ưu tiên tránh false positive; nếu người dùng viết `KO`, `mã KO` hoặc nói tên công ty đã có alias, context đủ rõ để tra.

## 6. Quiz tự kiểm tra

### Câu 1 — Vì sao `ko` không tự thành KO?

A. Vì KO không tồn tại.
B. Vì `ko` có thể là từ phủ định.
C. Vì Agent không biết ticker.
D. Vì API cấm 2 chữ.

**Đáp án: B.**

**Giải thích đúng:** Ambiguity language/ticker.

**Vì sao lựa chọn khác sai:** KO là ticker hợp lệ; C/D sai.

### Câu 2 — `KO` uppercase khác `ko` ở đâu?

A. Uppercase là evidence format ticker rõ hơn.
B. Luôn là giá.
C. Luôn là negative.
D. Không khác.

**Đáp án: A.**

**Giải thích đúng:** Context/format ảnh hưởng resolution.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — “ko chạy backtest” nên route thế nào?

A. Chạy KO.
B. Nhận diện phủ định/capability, không chạy simulation.
C. Tra giá default.
D. Chọn AAPL.

**Đáp án: B.**

**Giải thích đúng:** Simulation regex có negative branch.

**Vì sao lựa chọn khác sai:** A/C/D đoán.

### Câu 4 — Alias dùng để gì?

A. Map tên công ty đã đối chiếu thành mã.
B. Đo fee.
C. Chọn model.
D. Tạo session.

**Đáp án: A.**

**Giải thích đúng:** Alias controlled mapping.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 5 — Token ngắn lowercase bị filter vì sao?

A. Giảm trùng với từ văn nói.
B. Để bỏ mọi mã VN.
C. Để tăng latency.
D. Để đổi currency.

**Đáp án: A.**

**Giải thích đúng:** Short words có ambiguity cao.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Người dùng nói “mã KO” thì sao?

A. Context explicit nên tạo candidate KO, sau đó validate.
B. Luôn hỏi lại.
C. Chọn K.
D. Chọn AAPL.

**Đáp án: A.**

**Giải thích đúng:** Prefix “mã” làm intent rõ hơn.

**Vì sao lựa chọn khác sai:** B/C/D không cần thiết/sai.

### Câu 7 — “nó” sau một mã nghĩa gì?

A. Có thể resolve về mã đó nếu memory có đúng một mã.
B. Luôn KO.
C. Luôn AAPL.
D. Bỏ qua.

**Đáp án: A.**

**Giải thích đúng:** Reference resolution dùng context.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — “nó” sau hai mã thì sao?

A. Hỏi lại mã nào.
B. Chọn mã đầu.
C. Chọn mã sau.
D. Lấy trung bình.

**Đáp án: A.**

**Giải thích đúng:** Ambiguity không được đoán.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Mã gần giống typo có tự sửa không?

A. Không mặc định; hỏi lại nếu chưa xác nhận.
B. Luôn sửa bằng edit distance.
C. Chọn mã đầu alphabet.
D. Bỏ tool validation.

**Đáp án: A.**

**Giải thích đúng:** False symbol is financial error.

**Vì sao lựa chọn khác sai:** B/C/D nguy hiểm.

### Câu 10 — Token extractor có đủ quyết định ticker không?

A. Không; cần context/allowlist/validation.
B. Có luôn.
C. Chỉ cần uppercase.
D. Chỉ cần length.

**Đáp án: A.**

**Giải thích đúng:** Regex candidate chưa phải confirmation.

**Vì sao lựa chọn khác sai:** B/C/D quá đơn giản.

### Câu 11 — “không phải A mà là KO” xử lý gì?

A. Loại mã bị phủ định, kiểm target KO.
B. Chọn A.
C. Chọn cả hai.
D. Bỏ câu.

**Đáp án: A.**

**Giải thích đúng:** Correction branch explicit.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Symbol validation cuối cùng nằm ở đâu?

A. Tool registry/typed input và symbol/storage checks.
B. CSS.
C. LLM prose.
D. MySQL UI.

**Đáp án: A.**

**Giải thích đúng:** Backend capability boundary.

**Vì sao lựa chọn khác sai:** B/C/D không đủ.

### Câu 13 — Vì sao hỏi lại tốt hơn default AAPL?

A. Tránh trả dữ liệu sai mã nhưng trông hợp lệ.
B. Vì AAPL không có.
C. Vì API chậm.
D. Vì RSI.

**Đáp án: A.**

**Giải thích đúng:** Correctness over convenience.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — `ko` trong “bạn có chạy ko?” là gì?

A. Language question/negative marker.
B. Ticker KO chắc chắn.
C. Price.
D. Session.

**Đáp án: A.**

**Giải thích đúng:** Context văn nói rõ.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng nhất?

A. Agent không tự đoán `ko` thành KO vì ambiguity; cần context rõ hoặc hỏi lại.
B. Agent luôn phải chọn KO.
C. Agent luôn bỏ mọi mã 2 chữ.
D. Agent dùng LLM đoán.

**Đáp án: A.**

**Giải thích đúng:** Đây là policy cân bằng automation/correctness.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “`KO` là ticker hợp lệ, nhưng `ko` cũng là từ phủ định. Vì vậy Agent không uppercase mù mọi token. `KO` hoặc `mã KO` có context rõ; `ko` trong câu ‘ko chạy backtest’ phải được hiểu là ngôn ngữ. Khi chưa chắc, Agent hỏi lại thay vì tra sai mã.”
