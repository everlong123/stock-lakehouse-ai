# Từ một phiên AAPL đến buổi phản biện

## Bài đầu tiên trong 45 phút

Mục tiêu là trả lời được câu “Giá AAPL trên màn hình đến từ đâu và làm sao em biết dữ liệu này được phép công bố?”.

1. **5 phút · Chọn một phiên.** Mở [giá AAPL](http://127.0.0.1:5173/api/v1/stocks/AAPL/latest) và [truy xuất phiên](http://127.0.0.1:5173/api/v1/quality/session?symbol=AAPL). Ghi mã, ngày giao dịch và giá đóng cửa. Đối chiếu ngày trước khi so giá. Nếu không có phiên bản đã công bố, mô tả thông tin còn thiếu.
2. **10 phút · Theo dõi đường đi.** Mở [DAG chính](../orchestration/dags/lakehouse_daily.py) và [các bước xử lý](../backend/app/services/batch_flow.py). Vẽ lại thứ tự khởi tạo → nạp theo nhóm thị trường → Silver → đối soát phiên → cố định đầu vào → Gold → kiểm tra → công bố. Giải thích vì sao các tác vụ nạp có thể chạy song song còn Silver cần chờ đủ các nhóm.
3. **10 phút · Kiểm tra chất lượng.** Đọc [quy tắc chất lượng](../backend/app/core/quality_gate.py) và tìm `session_gap` trong `batch_flow.py`. Mở [kết quả 18 mã](audits/diagnostic_2026-12-18.json) và chỉ ra ngày thiếu của NSC. Sàn có phiên giao dịch vẫn có thể có mã không phát sinh giao dịch. Cần đối chiếu nguồn trước khi kết luận dữ liệu bị mất.
4. **10 phút · Tìm đúng phiên bản.** Trong [catalog](../backend/app/lakehouse/catalog.py), tìm `publish` và `pin`. Một snapshot gắn các mã với phiên bản được duyệt. Tác vụ đọc giữ một snapshot để tránh trộn phiên bản khi có đợt cập nhật mới. Xem [hàm trace](../backend/app/services/session_trace.py) và tìm điều kiện ghép dự báo theo cả mã lẫn phiên bản dữ liệu.
5. **10 phút · Đi ngược từ web.** Đọc [SessionTrace.tsx](../frontend/src/components/quality/SessionTrace.tsx) rồi [API chất lượng](../backend/app/api/v1/endpoints/quality.py). Đóng trình soạn thảo và tự vẽ lại luồng. Chỉ rõ nơi lưu tệp Parquet, nơi tra metadata và nơi quyết định mã nào được công bố.

## Kịch bản demo 5 phút

| Thời gian | Thao tác | Ý cần nói |
|---|---|---|
| 0–1 phút | Mở [tổng quan](http://127.0.0.1:5173/) và chọn AAPL | Đọc giá kèm ngày phiên, thị trường và đơn vị tiền tệ. |
| 1–2 phút | Mở [hệ thống](http://127.0.0.1:5173/system) | Giải thích Bronze lưu đầu vào, Silver chuẩn hóa và Gold tạo dữ liệu phân tích. Dùng một mã thiếu phiên để minh họa lý do cách ly. |
| 2–3 phút | Mở [dự báo](http://127.0.0.1:5173/forecast) và [đối chiếu](http://127.0.0.1:5173/verification) | Chỉ ra ngày gốc, kỳ hạn, thời điểm có giá thật. Nếu chưa có giá thực tế, chưa thể tính sai số cho dự báo đó. |
| 3–4 phút | Mở [mô phỏng](http://127.0.0.1:5173/backtesting) và chọn MA | Chỉ ra tín hiệu, thời điểm khớp và tác động của phí. So sánh chiến lược với mua và giữ trên cùng thời gian. |
| 4–5 phút | Mở [trợ lý](http://127.0.0.1:5173/agent). Hỏi “Giá AAPL gần nhất?” rồi “So sánh biến động của AAPL và MSFT” | Đối chiếu mã, ngày và giá với nguồn. Mở kết quả công cụ nếu có. Hỏi thêm “Tra giá ko” để minh họa khi cần làm rõ. |

Nếu dịch vụ chưa sẵn sàng, trình bày [mẫu năm mã](audits/sample_2026-12-18.json) và [bảng sai số lịch sử](audits/forecast_upgrade_2026-12-17/README.md). Nêu đúng ngày đo và phạm vi phát lại. Không chạy lại toàn bộ 966 mã giữa buổi.

## Bốn câu giảng viên có thể hỏi

**Sao Gold đủ 966 mã mà Airflow vẫn báo lỗi?** Gold riêng lẻ kiểm tra khả năng dựng và đọc lại dữ liệu. Đến bước công bố, năm mã bị giữ. DAG nghiệm thu yêu cầu đủ 966 mã nên tác vụ cuối báo lỗi dù đã tạo được dữ liệu cho các mã còn lại.

**LSTM có tốt hơn dự báo đơn giản không?** Trên mẫu lịch sử đã đo, chưa. Tại T+5, MAE của LSTM thử nghiệm là 3,9956 điểm phần trăm, còn giữ nguyên giá là 3,9651. MAE càng nhỏ càng tốt. Kết quả này giúp giải thích quyết định giữ mô hình hiện tại và công khai mốc so sánh.

**Mô phỏng có nhìn trước tương lai không?** Tìm `signals.shift(1)` trong [engine](../backend/app/backtesting/engine.py). Tín hiệu tính sau khi đóng cửa phiên t được chuyển sang phiên kế tiếp. Xem [simulator](../backend/app/backtesting/simulator.py) để giải thích giá khớp, phí, trượt giá và tất toán cuối kỳ. Việc dịch tín hiệu chỉ xử lý thời điểm đặt lệnh. Đầu vào chiến lược cũng cần được kiểm tra theo thời gian.

**149/150 có phải độ chính xác của AI?** Đây là số câu chọn đúng công cụ và tham số trên bộ câu hỏi đã dùng để sửa lỗi, với công cụ giả lập. Trong [Agent](../backend/app/agent/agent.py), tìm `_comparison_pair` và `run_backtest`. Giải thích vì sao “MA” có thể là chiến lược hoặc mã Mastercard và vì sao hỏi lại “ko” hợp lý hơn tự chọn Coca-Cola.

## Lịch học

- **18/12** · Làm bài AAPL và tự vẽ lại kiến trúc.
- **19/12** · Đọc [bản đồ mã nguồn](BAN_DO_MA_NGUON.md), lần theo một dự báo, một lệnh mô phỏng và một câu hỏi Agent.
- **20/12** · Tự trình bày trong năm phút, trả lời bốn câu trên khi đã đóng tài liệu.
- **21–26/12** · Ghi lại từng góp ý, kèm màn hình, file hoặc số liệu liên quan. Ưu tiên vấn đề ảnh hưởng kết luận.
- **27–29/12** · Đối chiếu lại số liệu trên slide, tổng duyệt ngày 28 và bảo vệ ngày 29.
