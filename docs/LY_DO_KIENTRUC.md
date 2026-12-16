# Giải trình kiến trúc và các câu hỏi phản biện

Áp dụng cho máy chạy `start-all.ps1`. [Ba sơ đồ ở mục 2](architecture.md#2-luồng-dữ-liệu-end-to-end) lần lượt mô tả đường đi dữ liệu, phụ thuộc giữa các tác vụ và tiến trình trên máy. Khi trình bày một con số, nêu đơn vị, tập mã, thời điểm đo và nơi đọc lại được kết quả.

## 1. Lịch xử lý và tình huống lỗi

**1. Dữ liệu thay đổi trên web thì có gọi là thời gian thực được không?**

Đơn vị phân tích là nến ngày. Airflow kích hoạt xử lý lúc 08:30 và 21:30 UTC từ thứ Hai đến thứ Sáu. Ở Việt Nam đó là 15:30 cùng ngày và 04:30 ngày hôm sau. Trình duyệt có thể cập nhật trạng thái thường xuyên hơn. Giá vẫn phụ thuộc phiên đã đóng và thời điểm nhà cung cấp phát hành nến. Hệ thống không nhận từng giao dịch trong phiên.

**2. Vì sao chọn hai mốc giờ cho nhiều múi giờ? Ngày nghỉ và tiền mã hóa thì sao?**

Hai mốc tạo cơ hội cập nhật sau phiên Việt Nam và Mỹ. Giờ đóng cửa Mỹ thay đổi theo mùa. Một lần kích hoạt có thể quá sớm cho một số nguồn hoặc rơi vào ngày nghỉ. Từng mã phải xét phiên theo lịch thị trường và độ mới thực tế. Lịch ngày thường để lại khoảng trống cuối tuần cho tài sản giao dịch 24/7. Nếu cam kết cập nhật hằng ngày cho nhóm này, cần lịch riêng và đo độ trễ từng nhóm.

**3. Dùng Airflow làm gì khi chỉ chạy tuần tự?**

Airflow theo dõi từng bước, điều kiện phụ thuộc, log và lần thử lại sau lỗi. `LocalExecutor` chạy tác vụ ở tiến trình riêng để scheduler tiếp tục cập nhật heartbeat trong lúc xử lý batch. MySQL lưu metadata ở schema `airflow`. Cấu hình `parallelism=1` giới hạn một tác vụ tại một thời điểm để kiểm soát RAM trên WSL. Ba nhánh của DAG cho biết tác vụ nào đủ điều kiện chạy. Mỗi tác vụ có thể dùng nhiều luồng để xử lý các mã. Một tác vụ dài vẫn làm các tác vụ khác chờ.

**4. Có thể cập nhật hai lần vì FastAPI và Airflow cùng chạy không?**

Launcher dừng cron cũ và đặt `ORCHESTRATOR=airflow` cho API. Trong DAG, `eod` tắt tự dự báo. Chỉ `universe_forecast` công bố dự báo. `max_active_runs=1` giới hạn các lượt của DAG. Chạy lệnh ghi thủ công bên ngoài Airflow vẫn có thể đụng lịch, vì giới hạn này không phải khóa cho mọi tiến trình.

**5. Nếu một mã lỗi, vì sao vẫn cho chạy dự báo?**

Sau khi `eod` kết thúc, kể cả khi thất bại, từng mã được xét riêng. Mã có Gold hợp lệ, đủ mới và có mô hình vẫn có thể được công bố. Một phiên bản Gold từ lượt trước có thể còn hợp lệ vào ngày nghỉ. Quy tắc này ưu tiên khả năng phục vụ từng mã, đồng thời chấp nhận rằng các mã có thể đến từ các lượt nạp khác nhau.

| Sự cố | Hành vi cần quan sát |
|---|---|
| EOD lỗi sau lần thử lại | Dự báo và kiểm tra vẫn đủ điều kiện chạy. Walk-forward bị chặn, lượt DAG thất bại. |
| Dự báo lỗi, kiểm tra đạt | Dự báo là tác vụ cuối độc lập. Trạng thái thành công của kiểm tra không che lỗi dự báo. |
| Không lưu được dự báo nào | Tác vụ dự báo trả lỗi. Có ít nhất một bản ghi cũng chưa chứng minh đủ độ phủ. |
| Một chiến lược thiếu cửa sổ ghép cặp hoặc có lỗi | Báo cáo hợp lệ trước đó của chiến lược được giữ lại. Xem ngày tạo báo cáo trên web. |
| Kho yêu cầu MinIO nhưng worker dùng tệp cục bộ | Worker báo lỗi để tránh kết quả biến mất khi container kết thúc. |

Đối chiếu [DAG](../orchestration/dags/lakehouse_daily.py), [mã trả về của tác vụ](../backend/scripts/run_scheduled_job.py), [kiểm thử phụ thuộc](../backend/tests/test_airflow_dag_graph.py) và [kiểm thử lịch trong API](../backend/tests/test_orchestrator_disables_inprocess.py).

## 2. Nguồn giá và tính nhất quán

**6. Vì sao dùng ba tầng khi MySQL cũng lưu được nến ngày?**

MySQL hoàn toàn có thể lưu nến ở quy mô này. Việc tách tầng phục vụ truy vết. Bronze giữ dữ liệu theo nguồn và phiên bản ghi, Silver xử lý phiên, kiểu dữ liệu và giá bất hợp lệ, Gold phục vụ phân tích và mô hình. Nếu công thức đặc trưng sai, có thể dựng lại từ dữ liệu đã chuẩn hóa. Chi phí là thêm bản lưu, nhiều tệp nhỏ và thời gian liệt kê phân vùng. Chưa có phép đo đối chứng để kết luận Parquet luôn nhanh hơn MySQL.

**7. Nếu nguồn sửa giá quá khứ thì Bronze có còn bất biến?**

Cần phân biệt bản lưu theo phiên bản với dữ liệu đang được đọc. Nạp lại khoảng cuối có thể làm thay đổi giá của phiên cũ trong bản hiện hành. Phải kiểm tra cả Silver và Gold vì một thay đổi có thể tác động đến các chỉ báo cuốn chiếu ở nhiều phiên sau. Sửa đổi ngoài khoảng nạp lại có thể cần nạp bù riêng.

**8. Đang ghi Gold thì mất điện, người dùng có đọc nửa phiên bản không?**

Luồng có phiên bản ghi các phần dữ liệu trước rồi công bố manifest theo mã. Dữ liệu đã ghi nhưng chưa được tham chiếu có thể còn trong kho. Khi cần tái hiện một dự báo, lấy `data_version` để đọc Gold tương ứng và kiểm tra `model_version`. Việc này phụ thuộc các tệp cũ còn tồn tại. Không có giao dịch ACID chung giữa MinIO và MySQL hay một snapshot nguyên tử cho toàn bộ 966 mã.

**9. Vì sao bỏ Kafka và Iceberg?**

HTTP đủ cho việc lấy lại nến ngày theo lô. Kafka sẽ đáng cân nhắc khi nhiều ứng dụng cần nhận các sự kiện liên tục và phát lại theo vị trí đọc. Hiện tại manifest theo mã đáp ứng nhu cầu đọc lại Gold. Nếu nhiều tiến trình cần ghi đồng thời và truy vấn nhất quán toàn bảng, cần đánh giá định dạng bảng như Iceberg. Đây là giới hạn của cách quản lý phiên bản hiện tại.

Đối chiếu [kiểm thử phiên bản](../backend/tests/test_lakehouse_versioning.py), [thay đổi giá quá khứ](../backend/tests/test_restatement_propagation.py) và [công bố Gold](../backend/tests/test_lakehouse_publication.py).

## 3. Chất lượng dữ liệu

**10. Tại sao kiểm tra chất lượng lại có thể chạy sau dự báo?**

Trước khi công bố, mỗi mã phải qua kiểm tra Gold có phiên bản, thứ tự và tính hợp lệ OHLCV, đối chiếu các phiên trong 30 ngày gần nhất giữa ba tầng và độ mới theo lịch. Tác vụ `quality_gate` độc lập đánh giá toàn hệ thống. Nó kiểm tra tính hợp lý, đồng thuận giữa tầng, toàn vẹn, độ mới, đồng thuận nguồn và dấu hiệu nến chưa đóng. Phép thứ bảy truy vấn lại nhà cung cấp trên mẫu. Nếu phát hiện sai lệch muộn, cần rà soát các dự báo liên quan. Hệ thống chưa tự thu hồi các dự báo này.

**11. Nêu 966 mã nhưng mỗi lượt chỉ so với nguồn 40 mã có mâu thuẫn không?**

966 là số mã cấu hình tại mốc báo cáo. Mỗi lượt lấy tối đa 40 mã theo con trỏ, cộng các mã cần kiểm tra lại. Nếu một mã lỗi nằm ngoài 40 mã kế tiếp, lượt sau sẽ có 41 mã. Với danh sách cố định, cần ít nhất 25 lần tiến con trỏ để đi qua 966 vị trí. Đây là độ phủ chọn mẫu. Lỗi mạng, thiếu phiên chung và thay đổi danh sách đều ảnh hưởng độ phủ xác minh thực tế. Mẫu luân phiên không cho phép ước lượng tỷ lệ lỗi toàn thị trường với một mức tin cậy thống kê.

**12. Lệch giá 0,5% nhưng giá đó xuất hiện hôm khác thì có chấp nhận?**

Ghép theo mã và ngày phiên tại sàn. Trên tối đa 30 phiên chung, so giá đóng cửa với dung sai tương đối `10⁻⁶`. Nếu vượt ngưỡng, xét dấu hiệu nến đang hình thành qua biên giá và khối lượng. Chỉ tìm thấy giá giống nhau ở ngày khác chưa đủ để bỏ qua lỗi. Giá bị điều chỉnh do sự kiện doanh nghiệp, sai đơn vị và lệch múi giờ là các giả thuyết cần kiểm tra. Truy vấn lại cùng nhà cung cấp chỉ kiểm tra tính nhất quán với nguồn đó.

**13. Một mã lệch ba phiên và hai mã không truy cập được thì đếm thế nào?**

Với lô 40 mã, giả sử 38 mã đối chiếu được, một trong số đó lệch ba phiên đã chốt. Kết quả là 38 mã đã kiểm tra, một mã sai lệch, ba phiên lệch và hai mã chưa xác minh. Phép so nguồn báo `failed`. Nếu chỉ có hai mã không truy cập được thì báo `warning`. Nếu không đối chiếu được mã nào thì báo `unavailable`. Khi tổng hợp, mở từng kiểm tra để xem cả lỗi đã biết và phần chưa xác minh. Tác vụ chỉ chấp nhận `passed` hoặc `warning`.

Đối chiếu [quy tắc đối chiếu](../backend/app/core/quality_gate.py), [lưu lịch sử và con trỏ](../backend/app/services/quality_gate_service.py), [kiểm thử lỗi liên tầng](../backend/tests/test_pipeline_contract.py).

## 4. Mô hình và kết quả thực nghiệm

**14. Chạy lại cùng ngày có làm đẹp kết quả dự báo cũ không?**

Khóa nghiệp vụ gồm mã, mô hình và phiên đích. Gửi lại nội dung giống hệt trả về bản hiện có, nên số lần lưu thành công có thể lớn hơn số dòng mới. Nếu nội dung thay đổi trước khi mở phiên, bản cũ được lưu vào `prediction_revisions`. Dự báo đã chấm không được sửa. Sau phiên, hệ thống dùng giá thực tế để chấm dự báo đến hạn. Tách dự báo hồi cứu `backfill_walk_forward` khi thống kê kết quả công bố thực.

**15. Vì sao 966 nhân ba mô hình không bằng số dự báo?**

Lịch dùng `--no-train`. Mỗi cặp mã và mô hình cần có mô hình đã huấn luyện, Gold đạt yêu cầu và phiên đích hợp lệ. Thiếu LSTM thì không tạo dòng mang tên LSTM bằng kết quả của mô hình khác. Khi tính độ phủ, đếm riêng số mã duy nhất và số cặp mã–mô hình, kèm phiên đích.

**16. Có `shift(-1)` thì đã tránh rò rỉ tương lai chưa?**

Phép dịch tạo nhãn giá phiên sau. Khi chia tập, hàng cuối của tập huấn luyện có thể dùng nhãn thuộc kỳ kiểm thử. Cần kiểm tra thời điểm nhãn đã biết, phạm vi khớp bộ chuẩn hóa, thời điểm có dữ liệu chỉ số tham chiếu và bản mô hình dùng để đánh giá. Dữ liệu lịch sử được tải lại sau điều chỉnh vẫn có thể khác dữ liệu biết tại ngày dự báo. Không dùng kết quả của mô hình đã khớp trên toàn bộ lịch sử để tuyên bố hiệu năng ngoài mẫu.

**17. Sai số giá nhỏ có chứng minh mô hình hữu ích cho giao dịch không?**

So với dự báo giữ nguyên giá đóng cửa gần nhất trên cùng các phiên. Trình bày riêng sai số giá, tỷ lệ đúng hướng và kết quả chiến lược sau chi phí. LSTM là một phương án thực nghiệm. Nếu không vượt đường cơ sở, nêu rõ kết quả đó và phạm vi mẫu. Không suy ra khả năng sinh lời từ MAPE.

**18. Vì sao backtest đa mã chỉ có 102 mã trong lần đo?**

Cấu hình lấy tối đa tám mã mỗi nhóm sàn. 102 là kết quả tại lần đo, phụ thuộc danh sách và dữ liệu đủ điều kiện. So chiến lược với mua và giữ trên cùng cửa sổ. Khi đọc báo cáo cần nêu số cửa sổ ghép cặp, phí và thời điểm tạo. Các cửa sổ của cùng mã có liên hệ và danh sách mã hiện tại có thể gây thiên lệch sống sót. Không ngoại suy trực tiếp cho toàn bộ thị trường.

Đối chiếu [ghi dự báo](../backend/app/database/repositories/prediction_repository.py), [công bố theo mã](../backend/app/services/universe_forecast.py), [chấm kết quả](../backend/app/services/forecast_scoring.py) và [kiểm thử walk-forward](../backend/tests/test_backtest_walk_forward.py).

## 5. Web và trình diễn

**19. Web báo API hoạt động nhưng giá cũ, có mâu thuẫn không?**

API phản hồi, kho truy cập được, lịch hoạt động, lượt chạy thành công và phiên giá đủ mới là các thông tin khác nhau. `/system` hiển thị trạng thái Airflow từ tệp quan sát và báo cáo chất lượng đã lưu. Đối chiếu mã lượt Airflow của báo cáo với lượt gần nhất. Báo cáo cũ hoặc chạy thủ công có thể thiếu mã. Cần so thời gian bắt đầu, kết thúc, `checked_at` và ngày nến. Một báo cáo cũ vẫn có thể mang kết quả đạt. Nếu API chuyển sang tệp cục bộ, cần kiểm tra ngày của bản lưu trước khi dùng.

**20. Vì sao web không tự chạy mọi kiểm tra và backtest khi mở trang?**

Vite phục vụ giao diện React, FastAPI cung cấp dữ liệu và kết quả. Mở trang chỉ nên đọc báo cáo đã lưu. `GET /api/v1/quality/gate` đọc kết quả, `POST /api/v1/quality/gate/run?symbols=AAPL` kiểm tra riêng mà không thay kết quả toàn bộ danh sách. Form mô phỏng một mã và báo cáo đa mã có cấu hình riêng. Thay vốn ở form không làm đổi báo cáo đã lưu.

**21. Nếu trợ lý trả lời sai, kiểm chứng bằng cách nào?**

Xem mã, ngày phiên, đơn vị và dữ liệu công cụ trả về, rồi so với màn hình giá hoặc API cùng thời điểm. Phân biệt lỗi chọn công cụ, lỗi truy xuất và lỗi diễn giải. Nếu dịch vụ mô hình ngôn ngữ không khả dụng, bộ định tuyến cục bộ chỉ xử lý những dạng câu hỏi được hỗ trợ. Không dùng câu trả lời của trợ lý làm nguồn độc lập xác nhận giá.

### Trình tự minh họa tại buổi bảo vệ

1. Mở `/system`. Chọn một lượt Airflow có mã lượt chạy, đọc từng tác vụ và đối chiếu thời điểm báo cáo chất lượng.
2. Mở chi tiết so nguồn. Đọc số mã trong lô, mã thực sự so được, mã lệch và số phiên lệch. Giải thích một cảnh báo thật nếu có.
3. Chọn một mã có dự báo đã chấm. Đối chiếu ngày cuối đầu vào, giờ công bố, phiên đích, phiên bản dữ liệu và giá thực tế trong sổ dự báo.
4. Mở báo cáo mô phỏng đa mã. Nêu ngày tạo, cỡ mẫu, chi phí và chênh lệch với mua và giữ. Nếu số liệu khác bản khóa luận, so ngày đo và cấu hình trước khi giải thích.

Nguồn hiển thị gồm [API trạng thái](../backend/app/api/v1/endpoints/health.py), [API kiểm tra chất lượng](../backend/app/api/v1/endpoints/quality.py) và [trang hệ thống](../frontend/src/pages/SystemStatus.tsx).
