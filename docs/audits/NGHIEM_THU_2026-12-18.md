# Anchor · Kiểm tra trước phản biện ngày 18/12/2026

**Đề xuất khóa phạm vi để học và tổng duyệt. Chưa gắn thẻ v1.0.0.** Kết quả áp dụng cho thư mục làm việc trên nền commit `4fff5be6d`, gồm các thay đổi chưa commit. [Bài học và kịch bản demo](../ON_PHAN_BIEN.md).

| Hạng mục | Bằng chứng | Giới hạn |
|---|---|---|
| Kiến trúc Lakehouse | Kiểm thử công bố snapshot, tranh chấp ghi, phiên bản và truy xuất phiên. API truy xuất AAPL phản hồi thành công. | Chưa đo tải đồng thời toàn hệ thống. |
| Bronze, Silver, Gold | [Mẫu 5 mã](sample_2026-12-18.json) hoàn thành 12 bước đến serving, duyệt 5/5 mã, tạo 7 phiên. | Phát lại tối đa 4 phân vùng Silver gần nhất trên MinIO, dùng SQLite và Parquet riêng. |
| Airflow | Kiểm thử đồ thị DAG hàng ngày và hai DAG phát lại, gồm cờ `--sample` và thứ tự các bước. | Kiểm thử thay thế các lớp Airflow và Docker. Lần chạy thật [ngày 17/12](LAKEHOUSE_ACCEPTANCE.md) vẫn là 11/12 tác vụ thành công, trạng thái chung failed. |
| Chất lượng | [Mẫu chẩn đoán 18 mã](diagnostic_2026-12-18.json) duyệt 13 và giữ 5. Kiểm tra một mã nay chỉ liệt kê đúng thư mục của mã đó. | Mẫu chủ đích có cả 5 mã gặp vấn đề. Không suy rộng tỷ lệ 13/18. |
| MySQL và MinIO | MySQL trả lời truy vấn đọc, Alembic ở `0013_lineage_indexes`. Đọc được các phân vùng MinIO để phát lại. | Không thử dừng dịch vụ trong lần này. |
| Dự báo | [Đối chiếu ngày 17/12](forecast_upgrade_2026-12-17/README.md) cho thấy giữ nguyên giá có MAE thấp nhất ở cả bốn kỳ hạn. | Chưa huấn luyện lại. Hai ngày đích có giá thật tại thời điểm đo chưa đủ để kết luận về hiệu quả dài hạn. |
| Backtesting | [Kiểm thử](../../backend/tests/test_lineage_and_costs.py) đối chiếu thứ tự tín hiệu, lệnh cuối kỳ, phí, trượt giá và kết quả khi bỏ chi phí. | Chưa kiểm tra thao tác mô phỏng trên web. |
| Agent | [Kết quả](agent_2026-12-18.json) định tuyến đúng 150/150 câu hồi quy. Bộ câu bổ sung tăng từ 140 lên 149/150 sau sửa. | Dùng công cụ giả lập, tắt LLM. Bộ bổ sung đã được dùng để sửa lỗi. Câu “Tra giá ko” dẫn đến hỏi lại. |
| API | 47/47 kiểm tra trên API đang chạy. Đầu vào thiếu mã phải trả HTTP 422, mã lỗi INVALID_REQUEST và vị trí body.symbol. | Máy chủ đang chạy có thể đang giữ mã cũ trong bộ nhớ. Những thay đổi Agent được kiểm tra trong tiến trình Python mới. |
| Frontend | TypeScript và Vite build thành công. Qua proxy cổng 5173, health, truy xuất phiên AAPL, giá AAPL, dự báo đã công bố AAPL và danh sách batch đều trả HTTP 200 cùng success=true. | Kết nối trình duyệt thử nghiệm bị ngắt trước khi thao tác. Chưa xác nhận hiển thị và tương tác. |

## Giải thích năm mã

| Mã | Quan sát trong mẫu chẩn đoán |
|---|---|
| NSC | Thiếu phiên 15 và 16/12/2026. |
| PVE, PXS | Mỗi mã thiếu các phiên từ 14 đến 17/12/2026. |
| SGT | Thiếu phiên 11 và 17/12/2026. |
| PARA | Bộ lọc loại 14/74 dòng, gồm 13 giá mở cửa và 1 giá thấp nhất bị đánh dấu bất thường. |

Cần đối chiếu lịch giao dịch từng mã và nguồn giá độc lập trước khi điều chỉnh. Giữ nguyên điều kiện công bố. Trong lần phát lại 966 mã ngày 17/12, con số 961 là phạm vi của snapshot. Số mã mỗi phiên thay đổi theo thị trường và ngày.

## Tái kiểm tra

Từ thư mục gốc trên máy có dịch vụ đang chạy, dùng PowerShell. Đổi tên tệp đầu ra mỗi lần để giữ bằng chứng cũ. Hai lần phát lại nhỏ đã dùng ngưỡng RAM 2.048 MB trong tiến trình riêng do máy còn dưới 6.144 MB. Không đổi cấu hình mặc định hay áp dụng ngưỡng thử này cho toàn thị trường.

```powershell
backend\.venv\Scripts\python.exe backend/scripts/e2e_api_check.py
npm.cmd --prefix frontend run build
Push-Location backend
try {
    $env:MINIO_ENDPOINT = "127.0.0.1:9000"
    .\.venv\Scripts\python.exe -m pytest tests -q -o addopts= -rs --tb=short --disable-warnings
    .\.venv\Scripts\python.exe -m scripts.agent_holdout
    .\.venv\Scripts\python.exe -m scripts.rehearse_daily --sample --output "../docs/audits/sample_$(Get-Date -Format yyyyMMdd_HHmmss).json"
} finally {
    Pop-Location
}
```

Lần chạy cuối có 2.342 bài đạt, 1 bài bỏ qua và 6 cảnh báo. ROKU nằm ngoài danh mục hiện tại, đọc Gold trả về 0 dòng nên chưa đối chiếu được hai đường dự báo cho mã này.

## Trước khi gắn thẻ

1. Khởi động bản đang kiểm tra, chạy trọn [kịch bản demo](../ON_PHAN_BIEN.md) và xác nhận kết quả hiển thị.
2. Xác nhận scheduler chạy được DAG mẫu. Nếu dùng kết quả toàn bộ 966 mã, báo cáo trạng thái thực của lần chạy, giữ nguyên các cảnh báo và điều kiện duyệt.
3. Đối chiếu phiên bản báo cáo, slide và mã nguồn trước khi gắn thẻ. Loại cấu hình cá nhân, dữ liệu tạm và thông tin đăng nhập khỏi bản phát hành.
