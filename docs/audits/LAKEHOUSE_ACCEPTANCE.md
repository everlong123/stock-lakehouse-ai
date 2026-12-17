# Kiểm chứng kiến trúc Lakehouse ngày 17/12/2026

## Kết quả quan trọng

**Đánh giá sau kiểm chứng bổ sung là 9,10/10 theo thang kiến trúc khóa luận.** Kết quả 966/966 dưới đây chỉ áp dụng cho kiểm tra Gold riêng lẻ. Khi đi qua cả quy trình công bố, 961/966 mã được duyệt. Xem [kết quả tích hợp](#kiểm-chứng-bổ-sung-ngày-17122026).

[Trước sửa](minio_before.json) có 914/966 mã đạt, 36 lỗi validation và 16 lỗi checksum. Kiểm tra mẫu cho thấy volume_change có thể vô cực sau một phiên khối lượng 0 và NaN trong obv_change có thể đổi biểu diễn khi qua Parquet. Đã sửa phép chia và chuẩn hóa NaN khi băm. Giữ kiểm tra giá trị vô cực và so sánh checksum.

[Sau sửa](minio_replay.json) có 966/966 mã đạt, tổng 113.890 dòng trong 158,765 giây. Hai lần dùng cùng digest của benchmark ^GSPC, khác thời điểm cutoff và không khóa dữ liệu nguồn. Mỗi mã lấy tối đa sáu phân vùng tháng gần nhất từ MinIO Silver, lọc phiên đã xác nhận, dựng Gold, kiểm tra OHLCV, nhãn, warmup và tính hữu hạn, sau đó ghi và đọc Parquet trong bộ nhớ. Không ghi vào kho thật. Phép đo này chưa bao gồm tải từ nhà cung cấp, Bronze, bộ quality gate liên mã, công bố và serving. Thời gian phụ thuộc tải máy khi chạy.

| Thử nghiệm | Kết quả | Giới hạn |
|---|---|---|
| [Panel thực](local_replay.json) | 474.723 dòng, 966 mã, tính lại các đặc trưng thị trường trong 2,927 giây | So với panel đã lưu, sai số tương đối 1e-8 và tuyệt đối 1e-10 |
| [Silver cục bộ](local_replay.json) | 368/368 mã khớp khi cập nhật benchmark, 285/285 mã đủ 36 dòng khớp khi nối phiên | Tối đa 24 tháng, proxy AAPL, so sánh chính xác trước bản sửa volume và checksum |
| [MySQL 8.4.11](mysql_probe.json) | Rollback trước đổi head, thử lại, công bố lặp và từ chối phiên bản cũ đều đạt | Bảng tạm InnoDB, một kết nối, mô phỏng hai batch cùng parent theo thứ tự |
| [MinIO và Airflow](read_recovery.json) | Lỗi phía client một lần rồi GET thật khớp checksum, dừng sau ba lỗi liên tiếp | Scheduler và metadatabase báo healthy tại lần đo lại sau một lần timeout, chưa thử ngắt worker |
| Hồi quy | 414 test qua, hai cảnh báo, frontend build thành công | Bộ test chọn theo pipeline, cảnh báo Starlette và pandas |

### Thử tải Parquet cục bộ

[Dữ liệu đo](scale.json) dùng OHLCV sinh với seed 42, chia khối 100.000 dòng, nén Snappy và đối chiếu toàn bảng sau mỗi lần đọc. Thời gian chỉ đo ghi và đọc từng khối với cache nóng. Không suy rộng sang tốc độ mạng, toàn bộ feature engineering hay DAG.

| Số dòng | Ghi (giây) | Đọc (giây) |
|---:|---:|---:|
| 1 triệu | 0,4811 | 0,1184 |
| 5 triệu | 2,0952 | 0,4972 |
| 10 triệu | 3,4721 | 0,8784 |
| 50 triệu | 20,9939 | 4,8849 |

## Cách tái lập

Chạy từ backend trên máy có dữ liệu tương ứng. Mỗi script cập nhật báo cáo JSON theo tên cố định. Sao lưu số liệu trước khi đo lại. Các biến cổng dưới đây dành cho Compose trên máy thử nghiệm.

```powershell
.\.venv\Scripts\python.exe scripts/benchmark_scale.py
.\.venv\Scripts\python.exe scripts/replay_local.py
$env:MINIO_ENDPOINT = "127.0.0.1:9000"
$env:MYSQL_PORT = "3307"
.\.venv\Scripts\python.exe scripts/replay_minio.py
.\.venv\Scripts\python.exe scripts/probe_mysql.py
.\.venv\Scripts\python.exe scripts/probe_read_recovery.py
```

## Đánh giá kỹ thuật

Mỗi mục tối đa 1 điểm. Điểm dựa trên mã và bằng chứng thu được, có tính phán đoán. Không dùng số lượng công nghệ làm tiêu chí.

| Tiêu chí | Trước | Sau | Cơ sở |
|---|---:|---:|---|
| Kiến trúc và luồng | 0,95 | 0,95 | Biên công bố rõ |
| Medallion | 0,90 | 0,90 | Chưa chạy lại cả ba tầng cho 966 mã |
| Chất lượng | 0,90 | 0,95 | Sửa lỗi phát hiện qua dữ liệu thật, giữ gate |
| Incremental | 0,80 | 0,90 | Checkpoint chính xác, còn đọc lịch sử |
| Phiên bản và nguyên tử | 0,85 | 0,95 | Đã kiểm tra rollback và retry bằng MySQL thật |
| Metadata và quản trị | 0,80 | 0,90 | Contract, truy vết một phần và kiểm kê chỉ đọc |
| Điều phối và phục hồi | 0,85 | 0,90 | Có cảnh báo thời gian và thử lỗi MinIO, chưa thử dừng worker |
| Lưu trữ và mở rộng | 0,65 | 0,75 | Kiểm chứng I/O 50 triệu dòng cục bộ, thiếu tải đồng thời dài hạn |
| ML và thời gian | 0,85 | 0,85 | Chưa đo thêm độ ổn định của mô hình theo thời gian |
| Thực nghiệm | 0,65 | 0,85 | Có kết quả 966 mã và lỗi thật, thiếu thử nghiệm toàn DAG |
| **Tổng** | **8,20** | **8,90** | |

Xem [hướng dẫn vận hành](../UPGRADE_PIPELINE_2026.md) về khôi phục, schema, lưu giữ và phân công trách nhiệm.

## Kiểm chứng bổ sung ngày 17/12/2026

### Dữ liệu thật và phạm vi được duyệt

[Chạy trực tiếp](daily_966.json) lấy lại tối đa bốn phân vùng Silver gần nhất của mỗi mã từ MinIO để giả lập nguồn. Các tác vụ nạp 78 mã Việt Nam, 662 Mỹ, 224 quốc tế và 2 crypto. Silver và Gold đều xử lý 966 mã. Tại thời điểm đo, tổng số dòng Gold là 72.304. Catalog SQLite và Parquet đầu ra nằm trong thư mục tạm riêng. Tác vụ serving tạo bảy phiên, tối đa 961 mã một phiên. Dữ liệu được phép công bố cho 961/966 mã (99,48%). Không dùng tỷ lệ này để suy ra độ chính xác của giá.

| Mã bị giữ lại | Bằng chứng khi chạy trực tiếp |
|---|---|
| NSC | Thiếu 15 và 16/12 |
| PVE, PXS | Thiếu từ 14 đến 17/12 |
| SGT | Thiếu 11 và 17/12 |
| PARA | Bộ lọc từ chối 14/74 dòng, gồm 13 giá mở cửa và 1 giá thấp nhất bất hợp lý |

Các ngày trên thuộc tháng 12/2026. Chưa có xác nhận độc lập về lịch ngừng giao dịch hay điều chỉnh giá. Không điền giả phiên hoặc bỏ qua kiểm tra. Chỉ số errors của một tác vụ đếm lỗi thực thi, quyết định duyệt từng mã nằm ở bước công bố.

### Airflow

**Trạng thái cuối là `failed` với 11/12 tác vụ thành công.** Lần tự chạy lại serving mất 54,735 giây và vẫn chỉ duyệt 961/966 mã. Airflow ghi nhận 18 phút 06 giây từ lúc DAG bắt đầu đến lúc kết thúc, gồm thời gian chờ và thử lại. Báo cáo JSON lưu lần đầu trong `stages.serving`, lần sau trong `serving_retry` và trạng thái cuối trong `airflow_run` cùng `task_states`.

[DAG phát lại](airflow_966.json) `lakehouse_replay_966`, lượt `acceptance_20261217`, chạy từng bước bằng DockerOperator. 11 tác vụ từ khởi tạo đến commit_snapshot thành công. Gold xử lý 966 mã trong 370,612 giây. Lần serving đầu tạo bảy phiên trong 106,85 giây. Số mã từng phiên, năm mã bị giữ và nhóm nguyên nhân khớp với lần chạy trực tiếp. Có 192 mã trong phiên 17/12. Tổng 961 mã được duyệt là phạm vi của snapshot, không bảo đảm mỗi phiên có đủ 961 mã.

Điều kiện nghiệm thu yêu cầu đủ 966 mã. Bước serving trả mã lỗi khi thiếu mã dù đã tạo được dữ liệu trong kho thử. Scheduler từng mất heartbeat và phải khởi động lại container Airflow. Thời gian trong báo cáo là thời gian thực thi từng bước, không thể cộng lại để suy ra độ trễ toàn DAG. Nguồn phát lại dùng chính Silver trên MinIO, đích là SQLite và Parquet riêng. Chưa xác nhận DAG `lakehouse_daily` với nhà cung cấp trực tiếp hoặc các nhánh ML.

### Kiểm thử đồng thời, tải và incremental

| Phép đo | Kết quả | Giới hạn |
|---|---|---|
| [MySQL](writers_mysql.json) và [SQLite](writers_sqlite.json) | Mỗi hệ chạy 8 luồng trong 10 vòng. 10 lần thắng, 70 lần bị từ chối vì parent cũ. Kiểm tra 100 thành viên sau mỗi lần thắng. 60 lỗi trong 300 giây không để lộ thành viên dở dang, retry thành công | Lỗi trước UPDATE do client tạo. SQLite dùng BEGIN IMMEDIATE. Không thử 8 DAG cùng ghi Parquet |
| [Dừng MySQL 8.4](mysql_outage.json) | Docker dừng DB riêng trong 300 giây. 60 lần đọc lỗi. Từ lần lỗi đầu đến khi kiểm tra phục hồi xong là 302,02 giây. Snapshot ban đầu còn nguyên, batch đã tạo trước sự cố công bố được và công bố lặp giữ nguyên kết quả | Poll mỗi 5 giây, không đo RTO của toàn bộ dự án. Dừng có kiểm soát giữa hai lần công bố, chưa thử mất ổ đĩa hoặc mất điện giữa giao dịch |
| [50 triệu dòng](flow_50000000.json) | 2.000 tập độc lập × 25.000 dòng OHLCV tổng hợp, 6 tiến trình. 1.367,75 giây, 36.556 dòng/giây. Tổng dung lượng ghi qua các bước 45,89 GB | Schema Bronze, biến đổi Silver, Gold, kiểm tra checksum và đặc trưng phục vụ từng mã. Parquet cục bộ, chưa gồm API, MinIO, kiểm tra liên mã, SQL và Airflow. Chạy đồng thời với replay |
| [Gold incremental](incremental.json) | AAPL, ^GSPC, FPT, 1101.TW. 4 lần đọc lịch sử Silver ở lượt đầu, 0 lượt sau. Phiên bản và checksum khớp. 20,729 và 3,741 giây | Hai lượt cùng benchmark, đầu ra cục bộ. Không tách tác động cache. Khi có thay đổi vẫn có thể đọc toàn bộ lịch sử |
| Lưu giữ | Kiểm thử chuyển và phục hồi file cục bộ, từ chối plan cũ, batch đang xử lý, bucket thiếu versioning hoặc object đổi version | MinIO dùng mock cho thao tác cách ly. Không xóa dữ liệu thật |

Chạy lại 121 test thuộc 10 tệp về DAG, lakehouse, local storage, managed pipeline, quality gate, sửa phiên và Silver với STORAGE_BACKEND=local. Kết quả 121 qua trong 82,97 giây với một cảnh báo deprecation của Starlette. Đây là tập hồi quy chọn lọc.

### Chấm lại theo cùng 10 tiêu chí

| Tiêu chí (tối đa 1 điểm mỗi mục) | Trước | Sau | Căn cứ |
|---|---:|---:|---|
| Kiến trúc và luồng | 0,95 | 0,95 | Giữ nguyên ranh giới công bố |
| Medallion | 0,90 | 0,95 | Đã chạy cả ba tầng với 966 mã từ nguồn phát lại |
| Chất lượng | 0,95 | 0,95 | Hai lần chạy cùng giữ lại năm mã cần xác minh |
| Incremental | 0,90 | 0,90 | Mới đo đầu vào không đổi trên bốn mã, vẫn đọc Gold |
| Phiên bản và nguyên tử | 0,95 | 0,95 | Xác nhận tranh chấp ở catalog, chưa thử ghi Parquet đa worker |
| Metadata và quản trị | 0,90 | 0,90 | Đã thử cách ly cục bộ, chưa thực nghiệm phục hồi phiên bản trên MinIO |
| Điều phối và phục hồi | 0,90 | 0,90 | Có can thiệp thủ công để khôi phục scheduler |
| Lưu trữ và mở rộng | 0,75 | 0,85 | Đo biến đổi và đặc trưng trên 50 triệu dòng, còn thiếu tải xuyên hệ thống |
| ML và thời gian | 0,85 | 0,85 | Chưa có bằng chứng bổ sung |
| Thực nghiệm | 0,85 | 0,90 | Chạy qua Airflow và dừng MySQL thật, chưa đạt điều kiện đủ 966 mã |
| **Tổng** | **8,90** | **9,10** | |

Điểm đánh giá kiến trúc và mức độ kiểm chứng cho khóa luận. Chưa có cơ sở cam kết SLA vận hành thực tế.

### Tái lập

Trong backend với .venv đã kích hoạt, dùng các lệnh sau. Cấu hình endpoint MinIO và MySQL theo máy chạy. Chạy từng bài độc lập nếu muốn hạn chế ảnh hưởng của tranh chấp tài nguyên. Các script sẽ ghi lại báo cáo cùng tên.

```powershell
python -m scripts.rehearse_daily
python -m scripts.probe_incremental
python -m scripts.probe_writers
python -m scripts.probe_writers --sqlite
python -m scripts.benchmark_flow --workers 6 --paths 2000
```

Trên Ubuntu từ gốc dự án, chạy `bash backend/scripts/rehearse_outage.sh` với hai image có sẵn của dự án. Script tạo mạng nội bộ, container MySQL thử và client, dừng DB thử 300 giây rồi khởi động lại, sau đó dọn các tài nguyên tạm. Xem hướng dẫn vận hành để chạy DAG thủ công và kiểm kê.
