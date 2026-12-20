# Mục 7 — AI Agent: nhận diện mã, ý định và tool

> Phần này giải thích chuỗi xử lý một câu hỏi từ frontend đến Agent/tool/evidence và lý do Agent không tự đoán mã khi người dùng viết “ko”.
>
> **Nguyên tắc cốt lõi:** một token ngắn có thể vừa là ticker hợp lệ (`KO`) vừa là từ phủ định/khẩu ngữ (`ko`, `không`). Agent ưu tiên tránh tra sai mã hơn là đoán nhanh; khi chưa đủ bằng chứng, Agent hỏi lại.

## Bộ file

| File | Cụm kiến thức | Kết quả cần đạt |
|---|---|---|
| `01_agent_pipeline.md` | Nhận câu hỏi → resolve context → intent → route | Kể đúng thứ tự xử lý trước khi gọi LLM/tool. |
| `02_symbol_resolution_ko.md` | Nhận diện ticker, alias, ambiguity và “ko” | Giải thích vì sao không tự đổi “ko” thành KO. |
| `03_simulation_capital.md` | Backtest intent, vốn, currency và clarification | Hiểu vì sao Agent hỏi lại khi thiếu mã/vốn/đơn vị. |
| `04_tool_validation_evidence.md` | Tool registry, Pydantic, stock tools, evidence | Phân biệt model đề xuất tool với backend quyết định thực thi. |
| `05_memory_learning_evaluation.md` | Memory, feedback, learned patterns và benchmark | Hiểu context không phải evidence và đánh giá Agent có giới hạn. |

Mỗi file kiến thức có đủ sáu mục:

1. Tóm tắt 30 giây và bài toán thực tế.
2. Mental model và luồng dữ liệu, có sơ đồ cùng bước đọc/ghi.
3. Bản đồ code và cú pháp/pattern trọng tâm.
4. Tư duy thiết kế và trade-off.
5. Điểm gãy và câu hỏi phản biện.
6. Quiz 12–15 câu, có đáp án và phân tích lựa chọn sai.

## Chuỗi xử lý bắt buộc

```text
1. Nhận câu hỏi từ ChatBox/API
2. Nhận diện/chuẩn hóa mã cổ phiếu và alias
3. Nhận diện ý định: knowledge / quote / indicator / forecast / backtest / news...
4. Chọn local route hoặc Gemini/tool plan
5. Kiểm tra schema và tham số tool
6. Gọi tool Python được cấp quyền
7. Validate/reconcile evidence rồi mới viết câu trả lời
8. Hỏi lại nếu mã, ngày, vốn hoặc ý định chưa rõ
```

## Câu trả lời về “ko”

`KO` là một mã cổ phiếu hợp lệ, nhưng `ko` trong tiếng Việt thường là viết tắt của “không”. Code `dialogue.instruments()` chỉ nhận ticker viết thường nếu nó đủ dài hoặc nằm trong ngữ cảnh rõ; các token ngắn như `ko` bị bỏ qua để tránh hiểu nhầm. `simulation.prepare_simulation()` cũng phân biệt “ko chạy backtest” với ticker `KO` bằng context/regex.

Vì vậy câu “ko” không được tự động biến thành “Giá KO”. Agent nên hỏi lại hoặc xử lý như câu phủ định/hội thoại tùy context.

## Quy tắc chống bịa

- Không tự đổi token ngắn thành ticker chỉ vì ticker đó tồn tại.
- Không dùng LLM để quyết định mã/vốn mà backend chưa xác nhận.
- Không lấy assistant message cũ làm giá/evidence mới.
- Không chạy backtest khi thiếu mã, vốn hoặc currency rõ ràng.
- Không hiển thị tool result trước evidence validation.
- Không coi benchmark nội bộ 100% là khả năng hiểu mọi câu hỏi ngoài mẫu.
