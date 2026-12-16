# Nghiệm thu Global LSTM toàn danh mục · 16/12/2026

[Ma trận 966 mã](coverage.csv) lấy danh mục từ cùng hàm với API, đối chiếu hai phân vùng Gold gần nhất của từng mã với registry và sổ MySQL cho phiên mục tiêu. Khi đọc lại sổ, mã kiểm tra dùng cùng điều kiện thời điểm công bố, danh tính doanh nghiệp và giá tham chiếu với API. Mỗi cột mô hình ghi kết quả độc lập.

| Dự báo cho phiên 16/12 | Số mã |
|---|---:|
| Có ít nhất một mô hình công bố hợp lệ | 927 |
| Linear Regression | 926 |
| ARIMA | 68 |
| LSTM | 67 |
| Thiếu registry LSTM | 893 |
| Có dòng LSTM nhưng thiếu xác nhận giá tham chiếu | 5 |
| Registry LSTM hiện hành tạo sau batch | 1 (AFL) |

AFL tạo registry lúc 07:53:40 giờ Việt Nam. Tác vụ dự báo đã kết thúc lúc 06:59:05. AN và AZN có tình huống tương tự với ARIMA. PVE và PXS đều thiếu hai phiên theo phép kiểm tra trên lịch sử đầy đủ. Các phiên ít giao dịch khiến việc suy lịch từ hai phân vùng gần nhất có thể đánh giá thấp độ trễ.

Đã kiểm tra 30.035 dòng Gold gần nhất trên 966 mã về OHLCV, trùng phiên và múi giờ. Có 918 mã có bằng chứng thời điểm nhận nến cuối đủ điều kiện, 48 mã còn thiếu. Các trạng thái này xét phiên bản Gold đang đọc. Giá tham chiếu của một dự báo được kiểm tra trên phiên bản lưu trong chính dự báo. Tỷ lệ giá điều chỉnh trên giá đóng cửa thay đổi hơn 0,1% giữa hai dòng liên tiếp ở 255 mã. Đây là tín hiệu để đối chiếu thêm với sự kiện doanh nghiệp. OHLCV tự nó không xác định được ngày chia tách và cổ tức. Khoảng cách ngày trong CSV tính cả ngày nghỉ.

Mốc so sánh là 704/1.410 lượt đúng hướng (49,93%) trong 1.448 lượt đã đối chiếu của các mô hình đang chạy. 38 lượt đứng giá. Phép đo gộp các mã và mô hình, theo phạm vi mẫu của [lần đối chiếu dashboard sau Airflow](../settlement_2026-12-16/verified_after_airflow.csv).

Đã chạy Start All với `-NoBrowser`. API lên cổng 8000 sau 9 giây, Vite và API qua proxy đáp ứng, kết nối MySQL và MinIO thành công. Airflow dùng lại scheduler đang chạy. Sau khi ứng dụng khởi động lại, working set của WSL là 4,56 GiB và tiến trình Python lớn nhất là 368 MiB. Đây là số đo tại một thời điểm. [Lịch sử DAG, các lần thử lại và đối chiếu sổ](../settlement_2026-12-16/README.md).

Chạy lại từ thư mục gốc với cấu hình MinIO/MySQL của Start All. Tham số cuối là thời điểm tác vụ công bố kết thúc, cần cập nhật khi kiểm tra phiên khác.

```powershell
$env:STOCK_LH_WSL_IP = '127.0.0.1'
backend/.venv/Scripts/python.exe backend/scripts/audit_global_forecast_inputs.py 2026-12-16 docs/audits/global_lstm_2026-12-16/coverage.csv --batch-end '2026-12-16T06:59:05+07:00'
```

## Dự báo Global LSTM và đối chứng

Global Multi-task LSTM học chung trên cửa sổ 20 phiên và dự báo trực tiếp T+1, T+5, T+10, T+20. Lúc 08:41 ngày 16/12/2026, hệ thống xét 966 mã và công bố đủ bốn kỳ hạn cho 811 mã, tổng cộng 3.244 dự báo. Có 15 mã thiếu cửa sổ liên tục và 140 mã đã qua giờ mở cửa phiên kế tiếp. Tại thời điểm kiểm tra, chưa có dự báo mới đến hạn chấm.

Trong hai đợt kiểm định cuốn chiếu trên FPT, VCB, AAPL và MSFT, mỗi mô hình có 202 dự báo cho mỗi kỳ hạn. Ở T+5, MAE lợi suất trung bình đều theo mã và đợt là 2,590 điểm phần trăm với Global LSTM, 2,557 với mô hình giữ nguyên giá và 2,449 với LSTM riêng. Kết quả hồi cứu trên bốn mã cho thấy việc tăng độ phủ chưa đồng thời cải thiện sai số.

[Chỉ tiêu theo mô hình, mã, kỳ hạn và đợt](benchmark.csv) gồm MAE, RMSE, macro F1, Brier và độ phủ P10–P90 cho mô hình có đầu ra tương ứng. Panel hồi cứu chứa 474.723 dòng, tạo 414.438 cửa sổ hợp lệ trên 964 mã. Mỗi epoch lấy mẫu tối đa 60.000 cửa sổ. Hồ sơ ngành có 737 mã được phân loại. [Tham số huấn luyện](training.json)

Batch Windows chạy 61,50 giây. DockerOperator chạy lại trong 110,65 giây, MySQL giữ nguyên cả 3.244 dòng và thời điểm công bố đầu tiên. Trung vị từ lúc nhận nến đến công bố là 153,57 phút. Lịch huấn luyện là 02:00 UTC thứ Bảy đầu tiên mỗi tháng. Mỗi lần huấn luyện ghi checkpoint riêng. Sau khi kiểm tra trọng số, tác vụ tạo một bản ghi mới trong thư mục activations. Tác vụ dự báo chọn bản ghi mới nhất và đọc active.txt ở những bản cài đặt cũ chưa có bản ghi kích hoạt. Có thể phục hồi bằng cách kích hoạt lại phiên bản cũ.

Mẫu chấm trên sổ thử có một dự báo đến hạn. Ba lần kiểm tra trước hạn, đủ nến và chạy lại lần lượt cập nhật 0, 1 và 0 dòng. Kiểm thử Gold loại nến nhận sau cutoff khỏi độ rộng và lợi suất. Lịch sàn được suy từ lịch sử, ngày nghỉ đột xuất và ngày nghỉ âm lịch vẫn có thể sai. Gold schema v4 kiểm tra nến trong cửa sổ lịch sử, chia đặc trưng theo tháng và dùng lại các tháng có cùng dữ liệu đầu vào. Khi giá, khối lượng, thời điểm nhận nến hoặc lịch đổi, phân vùng liên quan được tính lại. Khi replay, hệ thống dựng đặc trưng từ phiên bản giá gốc và bỏ qua cache.

[Bốn câu hỏi Agent cùng lời gọi và số liệu](agent.json) đã được chạy qua API chat. Đã đối chiếu danh sách mười mã với sổ MySQL, FPT và danh sách thanh khoản với Gold. Tin kinh doanh lấy từ RSS VnExpress và có ngày xuất bản ở từng tiêu đề. Tập huấn luyện hiện sử dụng dữ liệu giá, khối lượng và đặc trưng thị trường.

Lần chạy lại Airflow lúc 08:50 dùng schema v3 và hoàn tất trong 112,65 giây. Replay schema v3 trên Windows khớp 932 dòng Gold và 966 trạng thái. Beta và tương quan lệch tối đa 6,4 × 10⁻¹⁵ giữa hai môi trường. Kiểm tra dùng dung sai tuyệt đối 10⁻¹⁴ cho hai cột này. Các cột còn lại đối chiếu chính xác. Sau khi khởi động lại ứng dụng, working set WSL đo được 7,44 GiB. Con số bao gồm MySQL, MinIO, Airflow và bộ nhớ đệm của WSL.

## Khôi phục huấn luyện và kích hoạt mô hình

Lượt huấn luyện định kỳ đầu tiên tính xong trọng số nhưng gặp PermissionError ở bước thay active.txt trên thư mục Windows gắn vào Docker. Các dự báo đã công bố vẫn trỏ tới checkpoint ban đầu. Sau khi sửa bước kích hoạt, Airflow ghi nhận run `manual__2026-12-16T01:57:37+00:00` thành công lúc 09:02:10 giờ Việt Nam sau 271,58 giây. Checkpoint mới `20261216T020102Z-5efcaed451ee4714addd63e6951cfa93` học bốn epoch trên tập có 424.018 cửa sổ hợp lệ của 964 mã, nhãn cuối ngày 15/12. Tệp training.json và benchmark.csv ở đầu báo cáo thuộc thực nghiệm ban đầu.

Tác vụ dự báo chạy lại trên Airflow lúc 09:02 với checkpoint mới và Gold v4. Trong 966 mã, 738 mã đủ điều kiện cho 2.952 kết quả, 213 mã đã qua giờ mở cửa và 15 mã thiếu cửa sổ. Batch chạy 183,00 giây khi tạo sáu phân vùng tháng đầu tiên. Đối chiếu MySQL lúc 09:06 cho thấy sổ vẫn có 3.244 dòng gắn với checkpoint và thời điểm công bố đầu tiên. Ca thử sửa khối lượng ở phiên cuối trên 330 dòng của ba mã chỉ tạo thêm một phân vùng tháng.

Toàn bộ bộ kiểm thử backend chạy với SQLite và thư mục dữ liệu riêng có 1.924 ca đạt, 23 ca bỏ qua và sáu cảnh báo. Đã sửa định tuyến yêu cầu mô phỏng tiếng Việt, kiểm tra đồ thị hai DAG và chạy build frontend thành công. Start All xác nhận API, web, MySQL, MinIO, Airflow và proxy sẵn sàng.
Replay schema v4 trên Windows từ manifest 20261216T020558Z-924b34117e094b14bd10f8790ddf9909 của Docker đã tái lập 932 dòng và 966 trạng thái. Hai cột beta và tương quan dùng dung sai tuyệt đối 10⁻¹⁴ và tương đối 2 × 10⁻¹⁵ để xử lý làm tròn trên các giá trị lớn. Các cột khác khớp chính xác.
