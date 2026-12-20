# 05 — Memory, learning và evaluation

> **Mục tiêu:** hiểu memory giữ context gì, học từ lời sửa ra sao và benchmark Agent có giới hạn thế nào.

## 1. Tóm tắt 30 giây và bài toán thực tế

Memory của Agent là state bounded cho follow-up: symbol, ngày, strategy, horizon, model, capital và tool args đã xác minh. Nó không replay assistant prose làm financial evidence. Redis chỉ là cache ngữ cảnh ngắn; MySQL giữ lịch sử lâu dài. Learning từ lời sửa chỉ lưu pattern cách hỏi sau khi tool/params/symbol/session/price đã verified. Evaluation chạy bộ fixture/routing/retrieval/conversation để phát hiện regression, không tự train Gemini hay tự sửa code.

```text
conversation row
  → compact bounded state
  → Redis 15m nếu có / MySQL fallback
  → reference resolution
  → tool chạy lại số liệu mới

user correction + verified tool trace
  → learned pattern
  → exact match/confirmation
  → tool vẫn chạy lại

benchmark/feedback
  → agent_quality.py
  → metrics + regressions
```

## 2. Mental model và luồng dữ liệu

### 2.1. Memory ≠ evidence

```mermaid
flowchart LR
    H["History/feedback"] --> M["compact context"]
    M --> R["resolve follow-up"]
    R --> T["run tool again"]
    T --> E["fresh evidence"]
    E --> A["answer"]
```

Memory giữ “người dùng đang nói tới mã nào/ngày nào/strategy nào”; tool mới giữ “giá hiện tại/metric đúng là gì”. Assistant message cũ không được dùng thay source.

### 2.2. Bounded state

`memory.compact()` chỉ giữ fields giới hạn như symbol, market, strategy, horizon, model_name, as_of, sessions_ago, topic/kind và initial_capital theo rules. Lịch sử có tối đa số lượt gần nhất theo service; Redis cache 15 phút khi cấu hình, MySQL là fallback.

Feedback down làm context đặc biệt: giữ user message để hiểu lời sửa nhưng không tái sử dụng câu trả lời/tool args bị đánh giá sai.

### 2.3. Learning từ correction

`learning._shape()` thay từng mã bằng `#`, giữ wording pattern. `resolve()` chỉ áp pattern exact/verified; neighbor gần nghĩa cần score đủ cao và có thể yêu cầu confirmation. Khi `verified(tools)`:

- tool count khớp số mã;
- tool name là quote/public guide phù hợp;
- args match symbol/date;
- price finite/positive;
- mới lưu learned pattern.

Learning lưu cách hỏi, không lưu giá cũ, không tự update model weights và không tự học từ câu AI tạo.

### 2.4. Evaluation layers

| Lớp | Đo gì |
|---|---|
| Routing benchmark | Chọn đúng tool/args trên fixture. |
| Dialogue benchmark | Follow-up giữ mã/strategy/capital và tính result. |
| Retrieval | Hit@3/MRR@3 tài liệu. |
| Thread audit | Nhiều lượt liên tiếp trong SQLite tạm. |
| Feedback replay | Câu bị 👎 có đổi plan/tool đúng không. |
| Agent quality daily | Benchmark + feedback + regression threshold. |

`agent_quality.py` chạy offline/local, lưu report `agent_quality_daily`, trả exit 1 khi regression. Nó không gọi Gemini thật trong task quality và không tự viết lại code.

## 3. Bản đồ code và pattern

| Trách nhiệm | File |
|---|---|
| Memory compact/read/resolve | [`backend/app/agent/memory.py`](../../backend/app/agent/memory.py) |
| Learning | [`backend/app/agent/learning.py`](../../backend/app/agent/learning.py) |
| Feedback quality | [`backend/scripts/agent_quality.py`](../../backend/scripts/agent_quality.py) |
| Offline audit | [`backend/scripts/audit_agent.py`](../../backend/scripts/audit_agent.py) |
| Benchmarks | [`backend/scripts/benchmark_agent.py`](../../backend/scripts/benchmark_agent.py), [`evaluate_agent.py`](../../backend/scripts/evaluate_agent.py) |
| Context tests | [`backend/tests/test_agent_context_upgrade.py`](../../backend/tests/test_agent_context_upgrade.py) |
| Conversation repository | [`backend/app/database/repositories/conversation_repository.py`](../../backend/app/database/repositories/conversation_repository.py) |

### Pattern cần hiểu

- `compact()` whitelist fields và giới hạn độ dài.
- `read_context()` Redis miss → MySQL fallback.
- Learned pattern chỉ lưu sau `verified(tools)`.
- Feedback down loại context/tool khỏi reuse phù hợp.
- `agent_quality.py` benchmark fixture + feedback replay, không tự sửa source.
- Benchmark score cần nêu fixture/config/E5/Gemini và data mock/live.

## 4. Tư duy thiết kế và trade-off

### Vì sao memory bounded?

Giảm prompt/context size, tránh giữ thông tin không liên quan và hạn chế assistant prose bị tái dùng. Đổi lại câu hỏi dài/đổi chủ đề nhanh có thể cần người dùng nói lại mã/ngày.

### Vì sao learning phải verified?

Một correction chưa chạy được tool không chứng minh ý định đúng; lưu nó có thể làm lỗi lặp lại. Verification tốn thêm điều kiện nhưng tránh học hallucination.

### Vì sao feedback không tự sửa code?

Feedback “không hữu ích” không chứa đáp án đúng. Quality task dùng nó để nhóm/replay/regression, không tự thay logic production.

### Giới hạn benchmark

Fixture do developer soạn có thể bị overfit; routing đúng không đồng nghĩa prose đúng; thread test dữ liệu giả không đo live provider; Hit@3 không đo completeness/toàn văn. Cần câu mới/đánh giá độc lập để kết luận generalization.

## 5. Điểm gãy và câu hỏi phản biện

| Điểm gãy | Trả lời ngắn |
|---|---|
| Redis down | Fallback MySQL context, có thể chậm/mất context nếu DB cũng down. |
| Memory cũ | Giữ slots, tool chạy lại số liệu mới. |
| Feedback down | Không tái sử dụng turn/tool bị chê như evidence. |
| Learned pattern | Chỉ lưu sau verified correction; có thể cần confirmation. |
| Benchmark 100% | Chỉ trong fixture/scope/config đã đo. |
| Daily quality fail | Airflow task đỏ/report lưu lại, không tự rewrite Agent. |
| E5 off | Retrieval/learning semantic có thể giảm; exact patterns vẫn khác. |
| Shared browser owner | Token/localStorage là bearer scope, không phải identity đầy đủ. |

**Câu hỏi gài:** “Agent nhớ được câu trước thì sao không dùng luôn giá trong câu trả lời cũ?”

> Memory chỉ giữ ngữ cảnh/tham số để hiểu follow-up. Giá cũ có thể stale/sai/restated, nên tool phải chạy lại và evidence mới mới được dùng.

## 6. Quiz tự kiểm tra

### Câu 1 — Memory giữ gì?

A. Bounded context/args.
B. Mọi giá cũ làm evidence.
C. Model weights.
D. API key.

**Đáp án: A.**

**Giải thích đúng:** Memory hỗ trợ follow-up.

**Vì sao lựa chọn khác sai:** B/C/D sai/security.

### Câu 2 — Redis down thì sao?

A. MySQL fallback nếu DB còn.
B. Luôn mất chat.
C. Tự bịa context.
D. Đổi ticker.

**Đáp án: A.**

**Giải thích đúng:** Redis là cache, MySQL là persistent fallback.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 3 — Vì sao feedback down ảnh hưởng memory?

A. Turn bị đánh giá sai không nên được reuse như evidence.
B. Để xóa DB.
C. Để đổi model.
D. Để tăng token.

**Đáp án: A.**

**Giải thích đúng:** Fail-safe context reuse.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 4 — Learned pattern được lưu khi nào?

A. Sau verified tool/args/symbol/session/price.
B. Ngay khi user viết.
C. Khi Gemini nói.
D. Khi UI refresh.

**Đáp án: A.**

**Giải thích đúng:** Chống học pattern sai.

**Vì sao lựa chọn khác sai:** B/C/D thiếu verification.

### Câu 5 — Learning lưu gì?

A. Cách diễn đạt/pattern.
B. Giá cũ.
C. Model weights.
D. MySQL password.

**Đáp án: A.**

**Giải thích đúng:** Tool vẫn chạy lại dữ liệu.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 6 — Benchmark routing đo gì?

A. Chọn tool/args đúng trên fixture.
B. Lợi nhuận cổ phiếu.
C. MinIO uptime.
D. LSTM MAE.

**Đáp án: A.**

**Giải thích đúng:** Routing ≠ answer quality toàn diện.

**Vì sao lựa chọn khác sai:** B/C/D khác benchmark.

### Câu 7 — Hit@3 đo gì?

A. Tài liệu đúng nằm top 3.
B. Giá đúng 3 ngày.
C. 3 tool chạy.
D. 3 epochs.

**Đáp án: A.**

**Giải thích đúng:** Retrieval ranking metric.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 8 — Agent quality task tự sửa code không?

A. Không, lưu metrics/regressions và trả exit status.
B. Có luôn.
C. Chỉ sửa prompt.
D. Chỉ train Gemini.

**Đáp án: A.**

**Giải thích đúng:** Quality là detection/feedback loop.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 9 — Benchmark 400/400 chứng minh gì?

A. Fixture routing/config đã pass.
B. Mọi câu hỏi user đúng.
C. Model sinh lời.
D. Provider không lỗi.

**Đáp án: A.**

**Giải thích đúng:** Phải nêu scope.

**Vì sao lựa chọn khác sai:** B/C/D vượt bằng chứng.

### Câu 10 — Thread audit dùng dữ liệu gì?

A. SQLite tạm/market mocked theo fixture.
B. Luôn live Gemini.
C. MinIO production bắt buộc.
D. Model training thật.

**Đáp án: A.**

**Giải thích đúng:** Đây là giới hạn của test.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 11 — E5 tắt ảnh hưởng gì?

A. Semantic retrieval/near-meaning có thể giảm, exact pattern vẫn có thể chạy.
B. Mọi quote mất.
C. MySQL mất.
D. Backtest đổi.

**Đáp án: A.**

**Giải thích đúng:** E5 là một retrieval component.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 12 — Memory có thay tool evidence không?

A. Không.
B. Có luôn.
C. Chỉ khi Redis.
D. Chỉ khi KO.

**Đáp án: A.**

**Giải thích đúng:** Context ≠ facts.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 13 — Learned neighbor score thấp thì sao?

A. Không tự áp dụng/không lưu hoặc yêu cầu confirmation.
B. Chạy luôn.
C. Chọn AAPL.
D. Bịa giá.

**Đáp án: A.**

**Giải thích đúng:** Ambiguous learning cần fail safe.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 14 — Feedback down chứa đáp án đúng không?

A. Không nhất thiết; chỉ nói không hữu ích/lý do.
B. Có luôn.
C. Là price.
D. Là model weight.

**Đáp án: A.**

**Giải thích đúng:** Không tự học nội dung từ thumbs down.

**Vì sao lựa chọn khác sai:** B/C/D sai.

### Câu 15 — Câu kết luận đúng?

A. Memory nối context, learning có điều kiện, benchmark có scope; số liệu mới vẫn cần tool/evidence.
B. Memory là database giá.
C. Benchmark 100% là universal proof.
D. Feedback tự sửa production.

**Đáp án: A.**

**Giải thích đúng:** Đây là lifecycle an toàn.

**Vì sao lựa chọn khác sai:** B/C/D sai.

## Ghi nhớ trước khi thuyết trình

> “Memory giữ tham số để hiểu câu nối tiếp, không giữ câu trả lời làm bằng chứng. Learning chỉ lưu pattern sau khi tool và giá đã verified. Benchmark Agent đo routing/retrieval/dialogue trong fixture cụ thể; không dùng điểm nội bộ để tuyên bố hiểu mọi câu hỏi. Feedback dùng phát hiện regression, không tự sửa code.”
