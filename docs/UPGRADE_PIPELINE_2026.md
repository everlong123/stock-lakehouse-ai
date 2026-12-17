# Anchor · Công bố dữ liệu cuối ngày theo snapshot

Ngày 17/12/2026. Phạm vi là DAG `lakehouse_daily`, API, giao diện và bộ thử nghiệm ngoại tuyến. Stack hiện có gồm Airflow, Python, pandas, Parquet, MinIO, MySQL, FastAPI và React. SQL lưu quyết định công bố. Dữ liệu giá và đặc trưng nằm trong kho đối tượng.

## Luồng thực thi

```mermaid
flowchart TD
    I[initialize] --> VN[ingest_vn]
    I --> US[ingest_us]
    I --> INT[ingest_international]
    I --> CR[ingest_crypto]
    VN & US & INT & CR --> S[silver]
    S --> R[reconcile] --> F[freeze benchmark] --> G[gold candidate]
    G --> Q[quality_gate]
    Q --> C[commit_snapshot]
    Q -. Kiểm tra không thực hiện được .-> H[Giữ snapshot trước]
    C -. Benchmark lỗi hoặc xung đột .-> H
    C --> U[universe_forecast]
    C --> P[global_forecast]
    C --> W[walk_forward]
    C --> T[settle]
    C --> D[serving]
```

DAG chạy 08:30 và 21:30 UTC hằng ngày, tương ứng 15:30 và 04:30 ngày tiếp theo tại Việt Nam. Khi đã có snapshot, thứ Bảy và Chủ nhật theo UTC chỉ nạp mới crypto và kế thừa các phiên bản khác đã đạt. Lần đầu cần dựng đủ tập mã và chỉ số `^GSPC`. Cửa sổ đối soát thường là 7 ngày, mở rộng đến 90 ngày vào lần chạy sáng thứ Hai UTC. Mốc này tính theo thời điểm khởi tạo thực tế. Cấu hình demo dùng một slot nên các nhánh độc lập có thể chạy nối tiếp. Airflow chỉ cho một DAG run hoạt động cùng lúc.

## 12 phần nâng cấp

| Phần | Cơ chế | Cách kiểm chứng |
|---|---|---|
| 01. Hợp đồng | Định danh theo thị trường và mã. Xác minh nguồn, ngày phiên địa phương, giờ đóng cửa và giờ nhận. | [contracts.py](../backend/app/lakehouse/contracts.py), test phiên qua nửa đêm UTC |
| 02. Nhật ký và nguồn gốc | `lake_batches`, `lake_tasks`, `lake_members`, `lake_prediction_evidence` và `lake_head`. Mỗi lần thử có trạng thái và thời lượng. | [catalog.py](../backend/app/lakehouse/catalog.py) và API lineage |
| 03. Công bố nguyên tử | Ghi phiên bản Gold riêng, đọc lại kiểm tra checksum. Một giao dịch SQL ghi toàn bộ danh sách mã và đổi head nếu cha vẫn đúng. | Test ngắt giao dịch, hai lô cùng cha và chạy lại cùng run ID |
| 04. Chất lượng | Lưu đầu ra adapter trước lọc ở Bronze `_landing`. Đối chiếu phiên thiếu, hỏi lại nguồn, kiểm tra sau sửa, cách ly mã lỗi. | Test mất phiên, nguồn lỗi, giá vô lý và benchmark lỗi |
| 05. Phụ thuộc | Đóng băng một bản Silver của `^GSPC`. Nếu chỉ chỉ số thay đổi, cập nhật cột thị trường. Giá thay đổi thì tính lại chuỗi đệ quy và xét cả nhãn của phiên trước. | So sánh từng cột với kết quả tính toàn bộ |
| 06. Điều phối | Bốn nhóm nguồn, thử lại theo mã và task. Dự báo, đánh giá, chấm điểm và phục vụ tách riêng sau commit. | [DAG](../orchestration/dags/lakehouse_daily.py) và test đồ thị |
| 07. Gold | Tách logic đặc trưng và nhãn khi suy luận. Thay cột nhìn trước bằng `close_lag_26`. Tạo bảng liên mã theo phiên và thời điểm chốt. | Test tính bất biến của đặc trưng khi nối thêm tương lai |
| 08. Lưu trữ | Cache Gold kiểm tra phiên bản và snapshot. Duy trì phân vùng tháng, có thể tạo bản lưu trữ theo năm sau khi xác minh. | [compaction.py](../backend/app/lakehouse/compaction.py) và EXP10 |
| 09. Tái lập | Ghi bằng chứng dự báo và chấm điểm theo phiên bản. Mô hình toàn thị trường lưu manifest đầu vào. | Đối chiếu `snapshot_id`, `data_version` và sự kiện trên từng mã |
| 10. Giám sát | Trang `/system` hiển thị lô, số lần thử, mã lỗi, cảnh báo và nguồn gốc. | [SnapshotPanel.tsx](../frontend/src/components/quality/SnapshotPanel.tsx) |
| 11. Thử lỗi | SQLite tạm, kho tệp tạm và nguồn giả lập. | [test_managed_pipeline.py](../backend/tests/test_managed_pipeline.py) |
| 12. Đo và vận hành | Đo nhiều lần, lưu thời gian thô, hướng dẫn triển khai, khôi phục và demo. | [Kết quả JSON](audits/pipeline_benchmark.json) |

## Quy tắc công bố và giới hạn

- `PASS` và `WARNING` được phép đọc. `FAIL` bị loại khỏi snapshot mới. Lô còn mã hợp lệ có thể đạt `PARTIAL_SUCCESS`. Không tự thay mã lỗi bằng giá cũ. Mã chưa được kiểm tra do thiếu phản hồi nguồn trong mẫu đối chiếu được ghi cảnh báo khi báo cáo cho phép.
- Bảy kiểm tra gồm tính hợp lý, khớp giữa các tầng, toàn vẹn, độ mới, khớp nguồn, phiên đang hình thành và đối chiếu nhà cung cấp theo mẫu luân phiên. Nếu thiếu kiểm tra, phân vùng không đọc được hoặc không xác định đủ mã lỗi, dừng công bố. Nếu `^GSPC` bị cách ly, cả lô thất bại.
- `head` là ID lô đã công bố. Báo cáo kiểm tra gần nhất có thể thuộc lô chưa commit. Kiểm tra cả head và trạng thái lô trước khi kết luận dữ liệu đang phục vụ. Nguyên tử áp dụng cho danh sách Gold đã duyệt. Bronze, Silver và kết quả từng nhánh sau commit có vòng đời riêng.
- Mọi tác vụ tiêu thụ của DAG nhận `ANCHOR_PIN_RUN` từ Airflow. Đọc theo thời điểm chỉ dùng bản đã công bố trước mốc chốt. Tệp ứng viên chưa commit không đủ điều kiện. Lịch sử trước khi có catalog có thể thiếu bằng chứng công bố.
- Lịch dựa trên giờ sàn và bằng chứng giao dịch từ dữ liệu. Ngày trống toàn thị trường được dò lại và ghi nhận nếu chưa xác minh. Đình chỉ giao dịch, ngày nghỉ đặc biệt và khoảng trước niêm yết vẫn cần kiểm tra. Không nội suy giá đóng cửa. Cửa sổ 90 ngày không bao phủ mọi điều chỉnh lịch sử.
- Thời điểm có dữ liệu lịch sử chỉ chính xác đến mức nhà cung cấp và hệ thống ghi nhận. Với chỉ số Mỹ, phép ghép theo thời gian dùng giờ đóng cửa và `available_at` nếu có. Không thể tái dựng mọi lần điều chỉnh trước ngày bắt đầu lưu phiên bản.

## Thực nghiệm và cách trình bày khi bảo vệ

Các số đo lấy từ [script](../backend/scripts/benchmark_pipeline.py) trên Windows, Python 3.11.9, pandas 2.2.3. Dữ liệu sinh gồm 600 nến ngày. Mỗi phép đo dùng trung vị 3 lần, riêng nhánh giữ nguyên dùng 5 lần. Các thử lỗi dùng bộ test độc lập.

| Mã | Thử nghiệm | Kết quả hoặc điều kiện đạt |
|---|---|---|
| EXP01 | Dựng Gold đầy đủ | 92,285 ms |
| EXP02 | Dữ liệu giữ nguyên và thử lại cùng run | 19,573 ms cho phép tính. Gọi commit 5 lần vẫn có một snapshot cho run đó |
| EXP03 | Sửa giá quá khứ | 97,816 ms, phát hiện thay đổi từ 25/03/2025 do nhãn của phiên trước |
| EXP04 | Bỏ một phiên AAPL | Tìm lại và kiểm chứng đúng một phiên |
| EXP05 | Ngắt kết nối ngay trước khi đổi head | Giao dịch rollback, độc giả vẫn thấy bản cũ |
| EXP06 | Nguồn MSFT mất kết nối và AAPL lỗi lần đầu | Thử lại AAPL thành công, cách ly MSFT. Nếu benchmark lỗi thì giữ head |
| EXP07 | Giá cao nhất âm | Còn bằng chứng đầu vào, không sinh Gold hợp lệ |
| EXP08 | Benchmark được công bố muộn | Đặc trưng phiên trước không thấy giá chưa công bố |
| EXP09 | Chỉ benchmark thay đổi | 19,252 ms so với 90,458 ms tính toàn bộ, bằng nhau chính xác trên mẫu |
| EXP10 | Đọc Parquet tháng và năm | 28 tệp, 2.065.017 byte, 157,827 ms so với 3 tệp, 529.438 byte, 18,299 ms. Checksum trùng |
| EXP11 | `market_features` trên 60 phiên × 100, 300, 600 và 966 mã | 141,432 · 379,119 · 774,895 · 1.207,827 ms |
| EXP12 | Huấn luyện lại hồi quy tuyến tính trên dữ liệu đọc từ bản lưu trữ | Cả hai dự báo bằng 100,57399113243905 trên mẫu |

EXP11 chỉ đo hàm tính đặc trưng liên mã. Các kết quả này chưa đo thời gian EOD thật trên 966 mã, chi phí mạng, MySQL và MinIO. EXP12 kiểm tra tính tái lập dữ liệu. Độ chính xác mô hình cần đánh giá ngoài mẫu theo thời gian và đối chiếu với đường cơ sở. Lưu song song bản tháng và năm làm tăng tổng dung lượng, dù bản năm riêng lẻ nhỏ hơn.

### Chạy lại từ thư mục gốc trong PowerShell

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest tests/test_managed_pipeline.py tests/test_airflow_dag_graph.py -q
.\.venv\Scripts\python.exe -m alembic heads
Pop-Location
.\backend\.venv\Scripts\python.exe backend/scripts/benchmark_pipeline.py --output docs/audits/pipeline_benchmark_local.json
```

## Triển khai và demo

1. Đợi lô cũ kết thúc, tạm dừng lịch, sao lưu MySQL và kho đối tượng. Kiểm tra migration `0011_agent_feedback` đã có trong checkout trước `0012_lake_catalog`. Backend chạy migration khi khởi động. Xác nhận `alembic current` trong đúng môi trường là `0012_lake_catalog` trước khi bật lịch.
2. Từ thư mục gốc, dùng `.\start-all.ps1 -RebuildBatch` để cập nhật image. Launcher, API Compose và DAG đã bật `ANCHOR_CATALOG=1`. Tiến trình riêng cần đặt biến này và dùng đúng cấu hình database và MinIO. Không đặt `ANCHOR_PIN_RUN` cố định cho API.
3. Trước lần commit đầu, đường đọc tương thích có thể dùng Gold cũ. Khi bật catalog, `POST /api/v1/pipeline/run` trả 409 để tránh ghi ngoài DAG. Chỉ dùng cron hoặc chế độ in-process trong môi trường riêng. Huấn luyện lại mô hình cũ nếu danh sách đầu vào có `ichimoku_chikou`.
4. Kích hoạt `lakehouse_daily`, theo dõi `/system` và các task trong Airflow. Đọc `GET /api/v1/quality/batches`, chọn lô theo `?batch=<ID>`, sau đó xem `GET /api/v1/quality/lineage?batch=<ID>&symbol=AAPL`. Phân biệt đầu vào Gold và kết quả của năm nhánh sau commit. Nếu một nhánh lỗi, chạy lại task đó trên cùng run.
5. Khi demo, trình bày một mã được sửa, một mã bị cách ly và thử lỗi ngắt giao dịch bằng test cô lập. Đối chiếu head trước và sau, phiên bản Gold, checksum và sự kiện dự báo. Khi đo trên hệ thống thật, ghi số mã đạt, số phiên thiếu, độ trễ, thời gian từng task và số lần thử.

## Khôi phục hoặc lưu trữ

Dừng lịch ghi trước khi khôi phục. Từ thư mục `backend`, đặt `$target` và `$head` bằng ID snapshot đích và head hiện tại lấy từ API. Dùng shell đã cấu hình kết nối đúng môi trường.

```powershell
$env:ANCHOR_CATALOG = "1"
.\.venv\Scripts\python.exe scripts/manage_snapshot.py $target
.\.venv\Scripts\python.exe scripts/manage_snapshot.py $target --expected-head $head --apply
```

Lệnh đầu chỉ kiểm tra. Lệnh sau xác minh lại checksum benchmark và Gold, rồi công bố một snapshot mới tham chiếu các phiên bản của lô đích. Nếu head đổi, phải kiểm tra lại. Lịch sử lô và dự báo vẫn còn. Tạo lại bảng phục vụ với `.\.venv\Scripts\python.exe scripts/run_scheduled_job.py serving` trong cùng môi trường và bỏ biến `ANCHOR_PIN_RUN` nếu có. Để quay lại trạng thái trước khôi phục, chọn head cũ làm đích và dùng head mới cho `--expected-head`.

Để lưu trữ một mã, thêm `--archive AAPL` vào lệnh kiểm tra và lệnh áp dụng. Chế độ này chỉ ghi bản năm và chỉ mục sau khi xác minh. Không đổi head, không xóa tệp. Không chạy downgrade để phục hồi dữ liệu vì downgrade xóa các bảng catalog. Nếu cần quay lại phần mềm cũ, khôi phục cấu hình, mã nguồn và bản sao dữ liệu đồng bộ trước khi mở lại lịch.

## Kiểm chứng bổ sung ngày 17/12/2026

Xem [kết quả và phạm vi thực nghiệm](audits/LAKEHOUSE_ACCEPTANCE.md). Tất cả thay đổi dùng các thư viện và dịch vụ hiện có.

### Quy tắc công bố Gold

Mỗi manifest Gold tạo qua batch có contract 1.0.0 gồm tên cột, kiểu logic và SHA-256. Timestamp UTC được so sánh độc lập với độ chính xác lưu trữ. Bảng SQL lưu dấu vân tay và trạng thái Wilder để kiểm tra trước khi dùng lại phiên bản hoặc khôi phục. Checksum giá trị băm các hàng bằng pandas rồi dùng SHA-256, phục vụ phát hiện sai lệch khi vận chuyển. Các dạng NaN được chuẩn hóa vì Parquet chỉ giữ trạng thái null. Giá trị 0 vẫn khác null.

- Khi thiếu contract ở dữ liệu cũ, chạy lại từ Silver. Khi đã có contract, đối chiếu manifest trước khi đọc. Thay đổi phiên bản cần bước chuyển đổi được kiểm thử trước khi triển khai vì đầu đọc hiện kiểm tra đúng phiên bản đang dùng.
- Thêm cột trong cùng phiên bản được phân loại additive và tạo lại toàn bộ phân vùng. Xóa cột hoặc đổi kiểu là breaking. Người phụ trách pipeline phải kiểm tra tác động tới mô hình, lập bản chuyển đổi và chạy lại kiểm thử trước khi đưa vào sử dụng.
- Khi chỉ nối phiên, kiểm tra toàn bộ tiền tố, bao gồm mã, nguồn và thời điểm nhận. Từ 34 phiên đủ điều kiện, EMA 12/26 và MACD tiếp tục từ giá trị cuối, RSI dùng mức tăng và giảm đã làm mượt. Cột khác vẫn được dựng lại và phải kiểm tra cả nhãn của phiên ngay trước phần mới. Vì cần đọc và so sánh lịch sử, chi phí tổng vẫn phụ thuộc số dòng. Không suy ra tốc độ từ số phép tính được bỏ qua.
- Khi giá cũ thay đổi, tính lại từ đầu. Khi chỉ đổi benchmark, cập nhật nhóm đặc trưng thị trường. Nếu kết quả giống hệt thì giữ phiên bản hiện có.

### Từ điển dữ liệu rút gọn

| Trường | Ý nghĩa | Quy tắc |
|---|---|---|
| symbol, timestamp | Mã và mốc phiên | Một bản ghi cho mỗi phiên theo sàn |
| ingestion_time, available_at | Thời điểm nhận và thời điểm có thể dùng nếu nguồn cung cấp | Kiểm tra cutoff trước khi dựng Gold |
| volume_change | Tỷ lệ thay đổi khối lượng | Null khi khối lượng phiên trước bằng 0 |
| ema_12, ema_26, macd_signal | Chỉ báo đệ quy theo phiên | Giữ nguyên giai đoạn khởi tạo |
| rsi_14 | Động lượng theo Wilder | Phạm vi 0 đến 100 khi xác định được |
| index_close, market_return | Dữ liệu từ chỉ số đã công bố | Ghép theo thời điểm có thể biết giá |
| target_*_next | Nhãn của phiên kế tiếp | Loại khỏi tập đầu vào suy luận |

API quality/lineage trả kiểu cột và phụ thuộc của 12 trường quan trọng. Phần còn lại cần xem mã nguồn hàm tạo đặc trưng. API quality/batches và màn hình System Status đánh dấu lần thử quá thời gian mục tiêu. Các ngưỡng ban đầu trong snapshot_status.BUDGET cần hiệu chỉnh bằng phân vị thời gian chạy theo nhóm thị trường. Ngưỡng phục vụ theo dõi và không tự hủy tác vụ.

### Vận hành và lưu giữ

Người vận hành chạy `.\.venv\Scripts\python.exe scripts/audit_retention.py` khi ANCHOR_CATALOG=1. Công cụ chỉ lập báo cáo Gold và trả mã lỗi khi thiếu tham chiếu, head thay đổi, chưa có head hoặc có batch đang xử lý. Đối chiếu toàn bộ manifest, cả phiên bản chưa được chọn, con trỏ cũ, thành viên SQL và bằng chứng dự báo. Giữ toàn bộ dữ liệu có tham chiếu để phục vụ rollback. Chỉ đưa file Parquet hơn 30 ngày chưa có manifest và chưa được tham chiếu vào danh sách xem xét. Dừng lịch ghi và kiểm tra lại trước mọi quyết định xóa thủ công vì hai kho không có giao dịch chung. Chi phí quét tăng theo số object và manifest.

Phân công đề xuất cho nhóm vận hành là theo dõi SLA và chạy kiểm kê, chủ dữ liệu duyệt ngoại lệ và thay đổi schema, người phụ trách ML xác minh nhãn và dự báo sau khôi phục. Đây là quy trình tổ chức. Quyền truy cập thực tế phụ thuộc cấu hình dịch vụ.

### Kiểm chứng và vận hành bổ sung

- Với MinIO, bước Gold lưu dấu nhận diện từ tên, kích thước và ETag của mọi Parquet Silver theo mã. Chỉ lưu khi toàn bộ dòng đã đủ điều kiện. Khi dấu này, benchmark và phiên bản logic cùng khớp, cutoff không lùi, hệ thống bỏ qua tải lịch sử Silver. Hệ thống vẫn kiểm checksum Gold, kiểm tra cửa sổ Bronze/Silver và liệt kê lại Silver trước khi trả kết quả. Đổi `contracts.FEATURE_REVISION` khi sửa công thức hay điều kiện xác nhận phiên. Lần đầu sau khi nâng cấp phải dựng lại. ETag là dấu thay đổi của object, không phải bằng chứng toàn vẹn mật mã. Chi phí liệt kê và đọc Gold vẫn tăng theo lịch sử.
- DAG `lakehouse_replay_966` chỉ chạy thủ công. Trong Ubuntu tại gốc dự án, dùng `docker exec stock-lakehouse-airflow airflow dags trigger lakehouse_replay_966`. DAG lấy bốn phân vùng Silver cuối của mỗi mã làm nguồn phát lại. Mỗi lần chạy dùng thư mục riêng theo SHA-256 của run ID trong volume `stock_lakehouse_replay_data`. Báo cáo từng tác vụ nằm trong `backend/logs/lakehouse-replays/<hash>/`. Giữ lại để điều tra lỗi và theo dõi dung lượng. DAG không chạy nhánh ML. Nếu serving tạo được dữ liệu nhưng số mã duyệt dưới 966, tác vụ vẫn báo thất bại để phát hiện thiếu mã. Đọc trường `issues` trước khi chạy lại. Không dùng phép thử này để xác nhận tính độc lập của nhà cung cấp.
- Chạy `scripts/probe_writers.py` từ backend bằng Python trong .venv. MySQL phải là Compose cục bộ với quyền tạo và dọn bảng thử nghiệm có tên ngẫu nhiên. Tùy chọn `--sqlite` dùng tệp tạm và BEGIN IMMEDIATE. Cả hai mô phỏng lỗi ở client trước khi đổi head trong 300 giây.

### Cách ly file mồ côi

Lệnh kiểm kê mặc định chỉ đọc. Khi cần áp dụng, dừng toàn bộ writer, chạy lại kiểm kê và duyệt danh sách `review_only`. Chỉ khi danh sách đúng mới thêm `--quarantine <plan_id> --writers-paused` vào cùng lệnh. Công cụ khóa head SQL trên MySQL, kiểm kê lại và từ chối nếu kế hoạch thay đổi. Không có giao dịch chung giữa SQL và object store. Ghi lại stdout để xử lý trường hợp chỉ chuyển được một phần. Không áp dụng khi còn writer ngoài catalog.

Local chuyển file vào `_quarantine/<plan_id>/<key>` cạnh thư mục Gold. Để hoàn tác, chuyển trả đúng key khi đích trống. Với MinIO, bucket phải bật versioning và từng object phải có version ID. Công cụ tạo delete marker, giữ các phiên bản cũ. Khi cần phục hồi, kiểm tra version ID đã ghi trong stdout và gỡ đúng delete marker bằng giao diện quản trị. Kiểm tra lifecycle của bucket trước khi áp dụng để tránh mất phiên bản cũ. Sau khi cách ly hoặc phục hồi, kiểm kê lại rồi mới mở writer. Cách ly chưa giải phóng dung lượng vật lý.
