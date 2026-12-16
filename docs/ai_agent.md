# Anchor AI Agent

Anchor dùng hai luồng. Luồng nhanh xử lý chào hỏi, định nghĩa đã biết, giá theo ngày và mô phỏng có tham số rõ ràng bằng Python. Luồng phân tích sâu xử lý câu hỏi kết hợp dữ liệu và tài liệu. Chẳng hạn, khi hỏi “Tại sao AAPL giảm và tin tức nào liên quan?”, Anchor tra giá và tìm tiêu đề tin song song. Tiêu đề chỉ cho biết có tin liên quan, chưa chứng minh nguyên nhân.

## Bảy module

| Module | Cách vận hành |
| --- | --- |
| Gemini Orchestrator | `agent.py` và `orchestration.py` gửi câu hỏi, mã, ngữ cảnh rút gọn và schema cho Gemini Function Calling. Backend hợp nhất với các truy vấn bắt buộc, loại lệnh trùng và giới hạn sáu lệnh. |
| Structured Retrieval | `tool_registry.py` kiểm tra tham số qua Pydantic và gọi các dịch vụ Python hiện có để đọc Lakehouse, tính chỉ báo, dự báo hoặc backtest. Các lệnh độc lập dùng chung nhóm tám luồng. |
| Vector Retrieval | `retrieval.py` dùng SQLite FTS5 BM25 và sqlite-vec trong bộ nhớ. Vector cục bộ dùng TF-IDF và SVD khi có đủ tài liệu. RRF kết hợp hai thứ hạng, sau đó ưu tiên thuật ngữ tài chính. Agent lấy tối đa ba tài liệu mỗi truy vấn. |
| Conversation Memory | `memory.py` đọc tên công cụ và các tham số chọn lọc của tối đa bốn lượt gần nhất theo chủ sở hữu và phiên. MySQL lưu lịch sử lâu dài. Redis lưu tạm ngữ cảnh 15 phút và đối chiếu ID còn tồn tại trong MySQL khi đọc. |
| Evidence Aggregation | `evidence.py` kiểm tra mã, ngày phiên, giá, các giá trị hữu hạn, mô hình, số phiên dự báo, mốc tham chiếu và xung đột giữa các nguồn. Kết quả lỗi bị loại trước khi tổng hợp. |
| Response Generation | Gemini nhận câu hỏi và tối đa 1.100 ký tự mỗi nguồn được phép. Lượt này không có công cụ. Backend giữ nguyên số liệu đã kiểm tra và chỉ thêm phần diễn giải có mã nguồn hợp lệ như [E1]. Nếu Gemini lỗi hoặc câu trả lời vi phạm bộ lọc, Anchor hiển thị phần dữ liệu đã kiểm tra. |
| Agent Evaluation | `scripts/evaluate_agent.py` chạy độc lập với tập mẫu có phiên bản. Dịch vụ chat ghi thời gian, tên công cụ, nguồn trả lời và số lỗi trong log mỗi lượt. |

## Nguồn và giới hạn

Chỉ mục xây theo nhu cầu cho từng tiến trình. Nguồn gồm hướng dẫn công khai của Anchor, tối đa 60 tiêu đề RSS Kinh doanh của VnExpress trong bảy ngày gần nhất và tối đa bốn kỳ kết quả kinh doanh qua Yahoo Finance. Chỉ mục tin được làm mới theo cửa sổ năm phút, chỉ mục báo cáo theo giờ. Agent không lưu đệm kết quả dự báo. Báo cáo ở dạng bản ghi theo kỳ, tin ở dạng tiêu đề. Kho này chưa hỗ trợ tìm toàn văn PDF hoặc các bài báo cũ. Mức độ bao phủ tin cho cổ phiếu quốc tế còn hạn chế.

Ngày tương đối tính theo giờ Việt Nam. Giá lịch sử ghi riêng ngày yêu cầu và phiên thực tế. Nếu bản ghi cách ngày tra cứu quá mười ngày lịch, Anchor báo thiếu dữ liệu. Ngưỡng này chỉ phát hiện khoảng trống lớn. Luôn xem ngày phiên khi cần xác định độ mới. Bộ lọc phần diễn giải kiểm tra trích dẫn, chữ số mới và một số phát biểu mâu thuẫn. Người đọc vẫn cần đối chiếu ý nghĩa với nguồn.

## Dữ liệu và quyền công cụ

Danh mục ở `backend/app/agent/tool_registry.py` gồm tra cứu giá, chỉ báo, báo cáo tài chính, chỉ số, sổ lệnh, dự báo, so sánh mô hình, backtest, walk-forward và thống kê hệ thống. Backtest trong chat trả kết quả tính trong bộ nhớ. Hướng dẫn công khai về storage, quyền truy cập, dự báo, đánh giá, chỉ báo và phạm vi được quản lý trong `PUBLIC_GUIDES`. Công cụ không nhận câu SQL, câu lệnh hệ điều hành, đường dẫn tệp hay tên biến môi trường để đọc tùy ý.

## API và lịch sử

Frontend tạo một UUID v4 ngẫu nhiên trong localStorage và gửi qua header `X-Anchor-Chat` với mọi yêu cầu `/api/v1/agent/*`. Client API tự tạo UUID riêng và giữ bí mật giống bearer token. Bảng `agent_conversations` lưu SHA-256 của UUID để lọc theo chủ sở hữu khi ghi, liệt kê, đọc và xóa. Ai có token đều có quyền truy cập tương ứng. Xóa localStorage sẽ mất quyền truy cập trên trình duyệt đó. Migration `0010_chat_owner` giữ nguyên các bản ghi cũ với chủ sở hữu NULL và API không hiển thị chúng.

`POST /api/v1/agent/chat` nhận thân JSON như sau.

```json
{"session_id":"demo-01","message":"So sánh AAPL và BID","symbol":"AAPL"}
```

Trường `data` của phản hồi chứa `session_id`, `assistant_message`, `tools`, `suggested_questions` và `tool_count`. Mỗi tin nhắn tối đa 4.000 ký tự. Mỗi tiến trình backend xử lý tối đa bốn lượt chat đồng thời. Tác vụ còn chạy sau timeout vẫn chiếm một chỗ cho đến khi hoàn tất.

React gọi `POST /api/v1/agent/chat/stream` với cùng header và nội dung. Mỗi dòng NDJSON chứa `evidence` nếu có bằng chứng sẵn sàng, sau đó là `data` hoặc `error`. Giao diện hiển thị bằng chứng trong lúc chờ Gemini. API chỉ gửi phần diễn giải sau khi kiểm tra toàn bộ. `planner` cho biết bên lập kế hoạch và `answer_source` cho biết nguồn câu trả lời cuối cùng.

`timings.first_content_ms` đo từ khi vào dịch vụ đến lúc có nội dung đầu tiên ở backend, `total_ms` đo đến khi dịch vụ hoàn tất. Luồng sâu có thêm thời gian lập kế hoạch, truy xuất và tổng hợp. Hai số đo chưa gồm thời gian truyền qua trình duyệt. Khi kiểm chuẩn, tách các nhóm câu hỏi và đo p50, p95 theo từng nhóm trên hạ tầng triển khai.

## Cấu hình

Cài các gói trong `backend/requirements.txt`. Đặt `LLM_PROVIDER=gemini` và `GEMINI_API_KEY` trong môi trường backend. Compose lấy khóa từ môi trường chạy Compose. Có thể chọn `GEMINI_MODEL`. Ngân sách mặc định của hai lượt Gemini là `AGENT_PLANNER_SECONDS=5` và `AGENT_GENERATION_SECONDS=6`. Chế độ `LLM_PROVIDER=local` dùng quy tắc Python. Khi bật Gemini, câu hỏi, ngữ cảnh rút gọn và phần bằng chứng được chọn có thể được gửi đến Google.

Compose cấp `AGENT_REDIS_URL` qua mạng nội bộ của backend. Backend chạy trực tiếp trên Windows có thể dùng Redis qua URL riêng. Nếu bỏ trống hoặc Redis lỗi, Agent đọc MySQL. Khi MySQL mất kết nối, chat vẫn chạy nhưng không khôi phục được ngữ cảnh các lượt trước.

## Đánh giá ngoại tuyến

Chạy tại thư mục `backend` bằng PowerShell.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.evaluate_agent
```

Tập mẫu `tests/fixtures/agent_eval.json` kiểm tra định tuyến, nối tiếp theo ngày, phát hiện dữ liệu lỗi, Hit@3 và MRR@3 của chỉ mục kiến thức. Lệnh trả mã lỗi khi có ca sai hoặc thiếu tài liệu cần tìm trong ba kết quả đầu. Công cụ thị trường dùng dữ liệu mô phỏng. Thời gian ngoại tuyến chỉ dùng để phát hiện thay đổi khi chạy lại cùng điều kiện.

## Chạy thử

Từ thư mục backend, lệnh sau chạy cục bộ và không lưu lịch sử.

```powershell
.\.venv\Scripts\python.exe scripts\run_agent.py --fallback "So sánh AAPL và BID"
```

Khi triển khai, cập nhật cả frontend và backend. Entrypoint Docker chạy `alembic upgrade head` và FastAPI cũng thử migration lúc startup. Kiểm tra revision `0010_chat_owner` cùng cột `owner_hash` trên đúng MySQL của ứng dụng trước khi dùng lịch sử.
