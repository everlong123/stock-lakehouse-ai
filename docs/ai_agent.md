# Anchor AI Agent

Gemini nhận câu hỏi hiện tại, mã ngữ cảnh và schema các công cụ để đề xuất một lượt tra cứu. Backend xét tối đa sáu đề xuất, kiểm tra tên, tham số và danh mục mã rồi dựng câu trả lời từ kết quả. Văn bản do Gemini tự sinh bị bỏ qua. Kết quả công cụ và lịch sử chat nằm ở backend. Khi thiếu khóa, lỗi nhà cung cấp hoặc kế hoạch rỗng, bộ định tuyến cục bộ chọn công cụ qua cùng registry. Câu so sánh giá hai mã được xử lý trực tiếp.

## Dữ liệu và quyền công cụ

Danh mục ở `backend/app/agent/tool_registry.py` gồm tra cứu giá, chỉ báo, báo cáo tài chính, chỉ số, sổ lệnh, dự báo, so sánh mô hình, backtest, walk-forward và thống kê hệ thống. Backtest trong chat trả kết quả tính trong bộ nhớ. Hướng dẫn công khai về storage, quyền truy cập, dự báo, đánh giá, chỉ báo và phạm vi được quản lý trong `PUBLIC_GUIDES`. Công cụ không nhận câu SQL, câu lệnh hệ điều hành, đường dẫn tệp hay tên biến môi trường để đọc tùy ý.

## API và lịch sử

Frontend tạo một UUID v4 ngẫu nhiên trong localStorage và gửi qua header `X-Anchor-Chat` với mọi yêu cầu `/api/v1/agent/*`. Client API tự tạo UUID riêng và giữ bí mật giống bearer token. Bảng `agent_conversations` lưu SHA-256 của UUID để lọc theo chủ sở hữu khi ghi, liệt kê, đọc và xóa. Ai có token đều có quyền truy cập tương ứng. Xóa localStorage sẽ mất quyền truy cập trên trình duyệt đó. Migration `0010_chat_owner` giữ nguyên các bản ghi cũ với chủ sở hữu NULL và API không hiển thị chúng.

`POST /api/v1/agent/chat` nhận thân JSON như sau.

```json
{"session_id":"demo-01","message":"So sánh AAPL và BID","symbol":"AAPL"}
```

Trường `data` của phản hồi chứa `session_id`, `assistant_message`, `tools`, `suggested_questions` và `tool_count`. Mỗi tin nhắn tối đa 4.000 ký tự. Mỗi tiến trình backend xử lý tối đa bốn lượt chat đồng thời. Tác vụ còn chạy sau timeout vẫn chiếm một chỗ cho đến khi hoàn tất.

## Chạy thử

Từ thư mục backend, lệnh sau chạy cục bộ và không lưu lịch sử.

```powershell
.\.venv\Scripts\python.exe scripts\run_agent.py --fallback "So sánh AAPL và BID"
```

Khi triển khai, cập nhật cả frontend và backend. Entrypoint Docker chạy `alembic upgrade head` và FastAPI cũng thử migration lúc startup. Kiểm tra revision `0010_chat_owner` cùng cột `owner_hash` trên đúng MySQL của ứng dụng trước khi dùng lịch sử.
