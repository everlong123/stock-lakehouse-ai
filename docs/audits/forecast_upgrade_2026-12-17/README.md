# Đánh giá trang Dự báo ngày 17/12/2026

**Quyết định** — Giữ mô hình đang chạy. Bản LSTM thử nghiệm chỉ giảm nhẹ MAE so với công thức cũ ở T+5 trên toàn bộ mẫu. Chưa có kỳ hạn nào mà LSTM hay Ridge dự báo giá tốt hơn cách giữ nguyên giá đóng cửa gần nhất theo MAE.

## Đối chiếu dự báo đã công bố

Lúc 23 giờ 07 ngày 17/12/2026 theo giờ Việt Nam, sổ Global có 1.925 dự báo mỗi kỳ hạn. T+1 có 974 kết quả trên 2 ngày đích. MAE của mô hình là 1,6046 điểm phần trăm, so với 1,5900 khi giữ nguyên giá. Có 869/974 giá đóng cửa trong khoảng P10–P90, với độ rộng trung bình bằng 5,84% giá gốc. T+5, T+10 và T+20 chưa có giá đối chiếu. Đây là thống kê tại thời điểm đọc, tách biệt với sổ dự báo phiên kế tiếp của từng mã.

Hai ngày đích chưa đủ để đánh giá độ ổn định. Giao diện hiện số đếm ngay và chỉ hiện tỷ lệ so sánh sau ít nhất 10 ngày đủ điều kiện. Tỷ lệ đúng hướng chỉ đếm ngày giá thực tế thay đổi. Mốc 10 ngày chỉ phục vụ hiển thị.

## Kiểm định lịch sử

Ảnh dữ liệu nguồn có 485.233 dòng, 966 mã. Trong 8 khối liên tiếp từ 15/04 đến 24/11/2026 có 964 mã thuộc 16 thị trường đủ đầu vào. Từ 146.600 cặp mã và ngày gốc, có 576.423 kết quả theo kỳ hạn. Các kết quả có thể trùng phiên và cùng chịu biến động thị trường.

MAE được tính theo điểm phần trăm lợi suất đơn, mỗi quan sát có trọng số bằng nhau. Mọi phương pháp dùng chung các hàng có kết quả thực tế tại từng kỳ hạn. Cột cuối đo tỷ lệ giá thật nằm trong khoảng P10–P90 của LSTM theo công thức cũ, với mục tiêu 80%.

| Kỳ hạn | Số kết quả | Giữ nguyên giá | LSTM cũ | LSTM thử nghiệm | Ridge | Bao phủ |
|---|---:|---:|---:|---:|---:|---:|
| T+1 | 146.446 | 1,7521 | 1,7558 | 1,7579 | 1,7639 | 78,36% |
| T+5 | 145.834 | 3,9651 | 3,9971 | 3,9956 | 3,9962 | 78,53% |
| T+10 | 145.202 | 5,5183 | 5,5872 | 5,5947 | 5,5903 | 78,82% |
| T+20 | 138.941 | 8,0193 | 8,1009 | 8,1310 | 8,1955 | 77,42% |

- T+1 có 144.317 quan sát giá thay đổi. Dấu lợi suất dự báo đúng 50,77% với LSTM cũ, 49,38% với bản thử nghiệm và 49,54% nếu luôn đoán tăng. Phép đo này tách biệt với đầu ra xác suất ba lớp giảm, đi ngang và tăng.
- Riêng thị trường VN, cả hai LSTM đều có MAE cao hơn giữ nguyên giá ở cả bốn kỳ hạn. Với FPT ở T+20, MAE lần lượt là 7,4133 và 7,3170 so với 7,0395 trên 154 quan sát. Độ bao phủ của bản cũ với FPT chỉ đạt 66,23%. Kết quả gộp có thể che khuất sai lệch theo mã.
- Mức cải thiện MAE bằng 1 trừ tỷ số MAE mô hình trên MAE đối chứng. So với LSTM cũ, khoảng ước lượng 95% của bản thử nghiệm chứa 0 ở cả bốn kỳ hạn. Chưa đủ cơ sở để thay mô hình.
- Giá PARA trong dữ liệu tăng từ 0,425 lên 4,1395 giữa ngày 23 và 26/10/2026, tương đương 874%. Chưa xác minh được nguyên nhân. Bảng chính giữ toàn bộ quan sát. Khi tính lại MAE với hai ngưỡng loại riêng các lợi suất tuyệt đối từ 50% hoặc 100%, cả ba mô hình vẫn thua giữ nguyên giá ở cả bốn kỳ hạn. Đây là kiểm tra độ nhạy sau khi biết kết quả, không dùng để chọn giao dịch hoặc huấn luyện lại.

## Phương pháp và giới hạn

1. Mỗi khối kiểm tra dài 28 ngày lịch. Chỉ huấn luyện trên mẫu có ngày kết thúc nhãn T+20 trước khối kiểm tra. Dùng 20 phiên lịch sử để chọn ngày dự báo. Khi chấm T+1, không yêu cầu phải có đủ dữ liệu T+20.
2. LSTM đối chứng được huấn luyện lại theo công thức 4 vòng cho từng khối. Bản thử nghiệm cân trọng số một số thành phần sai số theo nghịch đảo căn bậc hai của kỳ hạn, chọn số vòng trong cửa sổ 42 ngày trước khối kiểm tra rồi huấn luyện lại trên toàn bộ mẫu đã đủ nhãn. Ridge dùng đặc trưng phiên cuối, chuẩn hóa riêng trên tập huấn luyện.
3. Dùng 2.000 lượt lấy mẫu lại theo khối ngày gốc liên tiếp, giữ các mã và sai số của từng cặp mô hình cùng nhau. Độ dài khối lần lượt là 7, 8, 15 và 30 ngày quan sát. Khoảng 95% chỉ là ước lượng gần đúng, chưa hiệu chỉnh cho nhiều phép so sánh.
4. Một hạt giống ngẫu nhiên, một ảnh dữ liệu lịch sử. Giá có thể đã được điều chỉnh và dữ liệu có thể đến muộn. Chưa tái tạo toàn bộ phiên bản dữ liệu sẵn có ở từng thời điểm, chưa xử lý đầy đủ sự kiện doanh nghiệp và lịch giao dịch từng sàn. Chưa đo lợi nhuận sau chi phí.

## Tái lập

Chạy trong thư mục backend với ảnh dữ liệu gốc có SHA-256 trùng [manifest.json](manifest.json). Lệnh đầu cần thư mục đầu ra mới. Nếu đã có đủ 8 tệp Parquet, chỉ cần chạy lệnh báo cáo với đường dẫn thư mục tương ứng.

```powershell
$panel = "data/models/_global_lstm/20261216T020102Z-5efcaed451ee4714addd63e6951cfa93/panel.parquet"
.venv/Scripts/python.exe scripts/benchmark_forecast_panel.py $panel data/global_training/forecast_audit_replay
.venv/Scripts/python.exe scripts/report_forecast_panel.py data/global_training/forecast_audit_replay data/global_training/report_replay
```

Xem [bảng điểm và khoảng ước lượng](scores.csv), [kết quả theo khối, thị trường, mã](breakdown.csv) và [kiểm tra độ nhạy](sensitivity.csv). Các tệp này chỉ chứa kết quả kiểm định lịch sử.
