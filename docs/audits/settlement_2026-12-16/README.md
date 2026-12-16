# Đối chiếu pipeline và sổ dự báo theo từng mã

## Chu kỳ ngày 16/12/2026, giờ Việt Nam

Lượt `scheduled__2026-12-15T08:30:00+00:00` của DAG `lakehouse_daily` bắt đầu thực tế lúc 06:06:46, kết thúc lúc 07:19:22. Cả bốn tác vụ thành công. Lịch kế tiếp trên API là 15:30 ngày 16/12. Mã lượt chạy dùng ngày logic của Airflow.

| Tác vụ | Kết quả và phạm vi |
|---|---|
| EOD | Lần đầu gặp lỗi CMG và PLD. Sau khi sửa ánh xạ CMG sang Việt Nam và PLD sang Mỹ, lần hai xử lý 966 mã, cập nhật 22 mã ở Silver và Gold, 0 lỗi. |
| Dự báo | 1.032 lượt lưu thành công, gồm cả ghi lại nội dung trùng. 805 dự báo cho phiên 16/12 có thời điểm công bố mới trên 735 mã. Có 0 lỗi và 0 điểm mới. |
| Chất lượng | Khớp ba tầng cho 966 mã, 60.072 lượt so sánh trong cửa sổ 30 ngày. Mẫu Yahoo khớp 1.200 phiên trên 40 mã. Mức `warning` do 5 dòng giá bất thường bị loại và ảnh chụp khi nến còn hình thành ở 775 mã. |
| Walk-forward | Mẫu ban đầu gồm BK với 5 nến từ kho lưu trữ. Sau khi lấy mẫu từ 966 mã của EOD, cả MA và RSI đều xử lý 102 mã, mỗi chiến lược có 3.709 cửa sổ ghép cặp và 0 lỗi. |

**Kiểm tra Airflow.** Khi dùng SequentialExecutor, heartbeat dừng lúc 06:31:59 trong khi worker dự báo chạy đến 06:59:05. Đã chuyển lịch sử 8 lượt DAG và 32 tác vụ vào schema MySQL `airflow` trong lúc chờ thử lại walk-forward. Ba tác vụ đầu chạy với cấu hình cũ. Scheduler dùng LocalExecutor với một slot chạy lại riêng walk-forward từ 07:16:35 đến 07:19:21. Endpoint `/health` ghi heartbeat lúc 07:17:41, 07:18:22 và 07:19:16 trong khi tác vụ chạy. API qua Vite và MySQL đều ghi nhận thành công cho cùng mã lượt.

**Bằng chứng công bố.** 1.061 trong 1.100 dòng mục tiêu 16/12 có đầu vào hợp lệ khi kiểm tra. 39 dòng cũ của 29 mã Đức thiếu nến tham chiếu đã chốt. AAPL có ba dự báo công bố lại lúc 06:32:35 với giá tham chiếu 327,68 USD nhận lúc 06:06:54, sau ngưỡng 04:15. MySQL và API công bố khớp cả ba dòng. [Truy vết AAPL](aapl_publication.json)

**Giới hạn chấm điểm.** MySQL có 54.833 dòng đã chấm tính cả lịch sử, mốc ghi điểm gần nhất là 16:58:10 ngày 15/12. Trong 842 dòng chưa chấm có mục tiêu đến hết 15/12, 712 thiếu giá tham chiếu đủ điều kiện, 128 thiếu phiên bản, một dòng PXS sai công ty và PVE #55509 thiếu nến 14/12. Cần kiểm tra lượt có điểm mới sau khi nhận nến đã chốt. Phát lại ba dự báo FPT trên SQLite trong bộ nhớ với Gold thật chấm được 3 dòng, chạy lại ghi thêm 0 dòng. Giá thực tế 48.700 đồng và cả ba kết quả hướng khớp web. [Truy vết FPT](fpt_replay.json)

## Đối chiếu điểm đã ghi và dự báo đang chờ

Ngày 15/12, MySQL ghi điểm cho hai dự báo lúc 16:58:10, trong khoảng chạy 16:26:06–16:58:11 của tác vụ `universe_forecast` thuộc lượt `manual__repair_20261215_1530`. Cả tác vụ và DAG thành công. Giá, sai số và kết quả hướng khớp giữa MySQL, Gold và API Dashboard qua Vite khi kiểm tra lại sáng 16/12. [Dữ liệu đối chiếu theo ID, thời gian UTC](airflow_scores.json)

| Dự báo | Công bố ngày 14/12 (giờ Việt Nam) | Giá tham chiếu → dự báo | Nhận giá ngày 15/12 | Kết quả |
|---|---|---|---|---|
| DHA #55918 | 15:39:08 | 61.000 → 61.001,39 | 16:17:52, giá 61.000 | Đứng giá, loại khỏi mẫu số đúng hướng |
| SGT #55938 | 15:39:31 | 9.090 → 9.081,86 | 16:17:58, giá 9.290 | Dự báo giảm, thực tế tăng, tính là sai |

Hai lần ghi điểm này diễn ra trước bản sửa. Bảng dự báo thiếu khóa liên kết trực tiếp tới lượt Airflow. Phép kiểm tra ghép theo khoảng thời gian của tác vụ và chỉ tìm thấy tác vụ tương ứng lúc chấm cho hai dòng trên. Dashboard đọc phiên bản Gold hiện hành nên thời gian nhận nến có thể thay đổi khi nguồn cập nhật. Công cụ yêu cầu bằng chứng nến đã có trước lúc ghi điểm. Ví dụ, FPT #56047 bị từ chối vì MySQL ghi điểm lúc 11:54:14 trong khi Gold nhận giá đã chốt lúc 16:17:43.

**Theo dõi bản sửa với CMG #56761.** Giá tham chiếu 24.250 đồng được nhận lúc 16:16:13 ngày 15/12. Dự báo 24.272,89 đồng xuất hiện lúc 06:34:15 ngày 16/12 trong lượt chạy buổi sáng, trước giờ mở cửa 09:00. MySQL và API công bố khớp nhau. Lúc kiểm tra, CMG đang chờ nến sau ngưỡng 15:15, chưa có điểm và chưa góp vào mẫu số của phiên 16/12.

Sau khi DAG buổi chiều hoàn tất, từ thư mục `backend` với cấu hình kết nối MySQL và MinIO của ứng dụng, chạy [công cụ truy vết](../../../backend/scripts/trace_forecast_settlement.py) bằng `python scripts/trace_forecast_settlement.py 56761 --output ../docs/audits/settlement_2026-12-16/cmg_after_close.json`. Tài khoản cần quyền đọc `airflow.task_instance` và `airflow.dag_run`. Mã thoát 0 xác nhận dữ liệu khớp và thời điểm ghi điểm nằm trong tác vụ thành công của DAG thành công. Mã 2 cho biết còn chờ nến, điểm hoặc xác nhận lượt chạy. Kiểm tra thêm giờ công bố và phiên bản đầu vào so với bản lưu buổi sáng để phát hiện thay đổi dự báo.

## Kết quả Dashboard sau khi Airflow hoàn tất

Từ 07:19:26 đến 07:20:15 ngày 16/12/2026 (giờ Việt Nam), script kiểm tra qua Vite đã đọc được 966/966 mã. Trong đó, 956 mã có mẫu đã xác minh và 949 mã có ít nhất một phiên tăng hoặc giảm. [Chi tiết từng mã](verified_after_airflow.csv)

Trong 1.448 lượt đã xác minh, 38 lượt đứng giá. Dự báo đúng hướng ở **704/1.410 lượt có biến động (49,93%)**. Đây là kết quả trên lịch sử đủ điều kiện hiển thị. Lần chạy Airflow vừa hoàn tất ghi thêm 0 điểm mới.

So với [lần kiểm tra lúc 01:53](verified_settled_inputs.csv), chỉ mã CMG thay đổi số lượt xác minh, từ 1 lên 2. Số lượt đúng hướng giữ ở mức 704, còn mẫu số tăng từ 1.409 lên 1.410. Mỗi lượt ứng với một mô hình cho một mã và một phiên mục tiêu.

- 10 mã chưa có mẫu gồm BTC-USD, EMBJ, ETH-USD, MRNA, NSC, PVE, PXS, ^DJI, ^GSPC và ^IXIC.
- 7 mã chỉ có mẫu đứng giá gồm ETR, FATE, HCM, KMI, SHB, TCB và VTO.
- Các bộ đếm loại trừ ghi nhận 1.337 lượt sai thời điểm, 0 lượt sai giá, 1.062 lượt thiếu giá đóng cửa đã chốt, 8 lượt sai doanh nghiệp và 7.714 lượt thiếu giá tham chiếu hợp lệ.

## Kết quả sau khi kiểm tra cả giá tham chiếu và giá thực tế (trước khi Airflow hoàn tất)

Lúc 01:53–01:54 ngày 16/12/2026 (UTC+7), phép kiểm tra HTTP qua Vite hoàn tất 966/966 mã. Có 956 mã có ít nhất một lượt đối chiếu và 949 mã có ít nhất một lượt xác định được hướng. Trong 1.447 lượt mô hình–phiên, 704/1.409 lượt đúng hướng (49,96%) và 38 lượt đi ngang. Mẫu số tính theo lượt mô hình–phiên, nên nhiều mô hình dự báo cùng một phiên đóng góp nhiều lượt. [CSV từng mã](verified_settled_inputs.csv)

API đọc giá tham chiếu từ nến cuối của phiên bản Gold mà dự báo đã dùng. Nó kiểm tra thời điểm nhận nến sau ngưỡng chốt, trước hoặc bằng thời điểm công bố, khớp thời điểm kết thúc dữ liệu và khớp giá tham chiếu MySQL. Giá thực tế dùng nến của phiên mục tiêu trong phiên bản Gold được đối chiếu. Có 8.428 lượt bị loại ở bước kiểm tra giá tham chiếu, bao gồm các dòng cũ thiếu thông tin truy vết. Có 10 mã chưa có mẫu đủ điều kiện gồm BTC-USD, EMBJ, ETH-USD, MRNA, NSC, PVE, PXS, ^DJI, ^GSPC và ^IXIC. Các số ở các mục phía dưới là ảnh chụp trước khi áp dụng đầy đủ hai phép kiểm tra.

**PXS và NSC.** PXS từng có 2.542 nến từ truy vấn Yahoo thiếu hậu tố sàn. Ba tầng cùng khớp OHLCV dù dữ liệu thuộc công ty khác. Dữ liệu khôi phục từ SSI gồm 2.008 nến từ 03/10/2016 đến 11/12/2026, với giá đóng cửa cuối 2.100 đồng. Phiên bản Gold sau khôi phục là `20261215T184003Z-e4b04f1be4f243be945a7b6193aa0894`, mô hình hồi quy tuyến tính là `7441539469074975b92c31e00e90ee9a`. Hệ thống loại tám dự báo PXS sai công ty khi đọc. Tại 01:45, đầu vào PXS trễ hai phiên và API từ chối tạo dự báo mới. Dashboard trả đơn vị VND cho cả PXS và NSC. [Ảnh chụp sau sửa mã sàn, trước khi kiểm tra giá tham chiếu](verified_dashboard_after_issuer.csv)

**Lượt Airflow bắt đầu lúc 01:00:36.** Run `manual__verified_settlement_20261216` hoàn thành EOD cho 966 mã, cập nhật 773 mã ở Silver và Gold, ghi nhận 0 lỗi EOD. Lần thử thứ hai của task dự báo ghi 1.100 dự báo và 0 điểm mới. Task kết thúc với mã lỗi 1, log báo PXS lệch danh sách phiên Bronze/Gold trong cửa sổ đối chiếu. Tại 01:55, Airflow ghi `universe_forecast=failed`, `quality_gate=running`, `walk_forward=queued`.

**Truy vết AAPL.** Dòng MySQL 57151 cho phiên 16/12 dùng giá tham chiếu 329,29998779296875 USD, giá dự báo 329,5047955662544 USD, phiên bản đầu vào `20261215T180050Z-24d7348b11d240b3a66aa69089c49bbd`. Batch ghi lúc 18:10:43 UTC ngày 15/12, khi thị trường Mỹ còn mở. API áp dụng quy tắc mới loại dòng này khỏi dự báo EOD đủ điều kiện. Dòng 56054 cho phiên 15/12 cũng thiếu nến tham chiếu đã chốt trong phiên bản Gold đầu vào. Tại 01:55, trong 714 dự báo vận hành chưa chấm có phiên bản Gold và mục tiêu đến hết 15/12, chỉ dòng PVE 55509 có giá tham chiếu đủ điều kiện. Gold PVE mới nhất tại thời điểm kiểm tra ba tầng là ngày 11/12, trong khi phiên mục tiêu là 14/12.

## Ảnh chụp trước khi sửa dữ liệu PXS

Lúc 00:40 ngày 16/12/2026 (UTC+7), danh sách chọn mã của web có 966 mã. Phép kiểm tra đọc bảng `predictions` trong MySQL và các phân vùng Bronze, Silver, Gold trong MinIO. Danh sách mở rộng có 1.001 mã khi tính cả dữ liệu lưu trữ ngoài danh mục. Các số trong bảng dưới đây chỉ tính 966 mã đang chọn được trên web.

| Phép đối chiếu | Kết quả |
|---|---:|
| Mã khớp OHLCV các phiên trong cửa sổ gần nhất giữa ba tầng | 966 / 966 |
| Mã có ít nhất một dự báo vận hành trong sổ | 963 / 966 |
| Mã có ít nhất một dự báo vận hành đã chấm | 961 / 966 |
| Lượt dự báo vận hành đang chờ | 1.200 |
| Lượt dự báo vận hành đã chấm | 9.657 |
| Lượt đã chấm thiếu giá Gold đủ điều kiện đối chiếu | 867 |
| Lượt có chênh lệch giữa giá đã chấm và giá Gold đủ điều kiện | 697 trên 279 mã |
| Lượt đảo đúng/sai hướng khi tính lại với giá Gold đủ điều kiện | 118 trên 76 mã |
| Lượt chuyển giữa có và thiếu kết luận về hướng | 33 |
| Lượt đã chấm thiếu thời điểm mở phiên để kiểm tra thời điểm công bố | 1.331 |
| Lượt phát lại lịch sử đã chấm | 44.632 trên 745 mã |

Các điều kiện có thể cùng xảy ra trên một dòng. Một lượt ứng với một tổ hợp mã, mô hình và phiên mục tiêu. NSC và PVE có dự báo đang chờ. Ba chỉ số ^DJI, ^GSPC và ^IXIC có dữ liệu giá và chưa có dự báo vận hành trong sổ.

**Phạm vi ba tầng.** Bộ kiểm tra dùng cửa sổ 30 ngày lịch tính lùi từ phiên Gold mới nhất của từng mã, kiểm tra thứ tự, trùng phiên, giá mở/cao/thấp/đóng cửa và khối lượng. Hai tầng phải có cùng các phiên trong cửa sổ với Gold sau khi áp dụng quy tắc nến crypto. Mốc gần nhất có thể khác nhau theo thị trường và độ trễ thu thập. NSC có Gold đến 10/12 và PVE đến 11/12. Việc đối chiếu này đo tính nhất quán nội bộ. Xác nhận giá với sàn hoặc nhà cung cấp độc lập là một phép kiểm tra khác.

**Phạm vi chấm.** Dòng `live_*` gồm dự báo từ API và batch. Dòng `backfill_*` là phát lại dữ liệu lịch sử. Ngày phiên dùng quy tắc của lakehouse cho từng mã. `gold_missing` đếm phiên thiếu giá hữu hạn dương. `gold_not_confirmed` còn tính các phiên thiếu bằng chứng nến ngày đã được nhận sau ngưỡng đóng cửa. Ngưỡng theo giờ địa phương có tính giờ mùa hè, dùng mốc thận trọng ở phiên đóng cửa sớm. `before_cutoff` đếm lần ghi điểm trước ngưỡng này. Riêng mốc đó chưa đủ chứng minh sàn vẫn đang giao dịch. `settled_price_differs` dùng dung sai tương đối 0,0001% và tuyệt đối 0,00000001 theo đơn vị giá. Gold có thể được điều chỉnh sau lần chấm gốc.

**Truy vết FPT.** Ba dự báo cho phiên 15/12 được ghi điểm lúc 11:54:14 giờ Việt Nam với giá 47.500. Nến Gold được thu thập lúc 16:17:43 cùng ngày có giá 48.700. Với giá này, hồi quy tuyến tính và LSTM chuyển từ đúng hướng sang sai, ARIMA chuyển từ sai sang đúng. Dòng chi tiết giữ nguyên mã bản ghi MySQL cho từng mô hình.

**Cách tra cứu.** Trong [symbols.csv](symbols.csv), lọc `selectable = 1` và chọn mã. Các cột liệt kê phiên Gold gần nhất, phiên dự báo gần nhất, các mô hình có hồ sơ trong registry, kết quả kiểm tra ba tầng và số lượt theo từng trạng thái. Hồ sơ registry chỉ xác nhận mô hình đã đăng ký. [observations.csv](observations.csv) chứa các lượt đã chấm có ít nhất một cờ đối chiếu cùng giá và kết quả hướng tương ứng. Trong [mã kiểm tra](../../../backend/scripts/audit_forecast_settlement.py), dữ liệu dự báo được đọc một lần và Gold được đọc theo phiên bản có hiệu lực cho từng mã. Mỗi lượt chạy tạo một ảnh chụp mới theo thời điểm đọc.

## Chỉ số vận hành trên dashboard

Lúc 01:08 ngày 16/12/2026 (UTC+7), [phép kiểm tra HTTP](../../../backend/scripts/audit_dashboard_verification.py) gọi API qua máy chủ web cho cả 966 mã. [Kết quả từng mã](verified_dashboard.csv) ghi thời điểm đọc và phiên bản Gold riêng vì Airflow có thể công bố phiên bản mới trong khi quét danh mục.

Có 8.197 lượt mô hình–phiên đủ dữ liệu đối chiếu. Trong đó 8.066 lượt có hướng biến động thực tế, với 4.089 lượt đúng hướng. 131 lượt có giá đóng cửa bằng giá tham chiếu. EMBJ, MRNA, NSC, PVE, ^DJI, ^GSPC và ^IXIC có mẫu kiểm chứng bằng 0 tại thời điểm đọc. Riêng FPT có 7/14 lượt đúng hướng.

Dashboard đọc các dự báo từ batch và API, kiểm tra thời điểm ghi trước cả mốc mở phiên đã lưu và giờ mở cửa thông thường của thị trường. Bảng chi tiết dùng giá của phiên mục tiêu từ cùng một phiên bản Gold đã công bố cho mã đó. Chỉ nhận nến ngày có thời điểm thu thập sau ngưỡng đóng cửa. Nếu nhà cung cấp điều chỉnh giá, chỉ số đối chiếu với Gold hiện hành có thể thay đổi. Sổ MySQL lưu kết quả lần chấm gốc. Các quy tắc giờ mở và ngưỡng đóng sử dụng múi giờ của thị trường. FRT, NET và DBC trong danh mục dùng phiên Mỹ.

## Độ phủ công bố lúc 07:41 ngày 16/12/2026, giờ Việt Nam

Trong 966 mã trên web, 963 mã từng có dự báo tự động. Sổ MySQL có dự báo cho 956 mã với phiên mục tiêu 16/12. Khi kiểm tra lại giá tham chiếu, 29 mã Đức thiếu bằng chứng nến đã chốt. API công bố hiển thị 927 mã, trong đó 926 mã có hồi quy tuyến tính, 68 có ARIMA và 67 có LSTM. Có 62 mã có cả ba mô hình. Một mã có thể thuộc nhiều nhóm, nên tổng ba nhóm là 1.061 lượt dự báo. Phép đo này xét riêng phiên 16/12. Con số 956 mã có mẫu đã đối chiếu lúc 07:20 xét các phiên đã qua.

### Ví dụ AZN trên thị trường Mỹ

Dự báo #57183 cho phiên 16/12 dùng giá tham chiếu 177,31 USD. Hồi quy tuyến tính dự báo 177,29 USD lúc 06:32:43. Lúc 07:43:42, người dùng huấn luyện ARIMA và chạy thử đến phiên thứ năm, ngày 22/12, được 177,39 USD. Kết quả chạy thử chỉ xuất hiện ở phần thử mô hình.

Ở lần kiểm tra buổi sáng, chỉ #54585 cho phiên 14/12 đủ điều kiện đối chiếu. Dự báo tăng từ 184,69 lên 184,80 USD, trong khi giá đóng cửa giảm còn 180,50 USD. Sai số tuyệt đối bằng 4,30 USD. Chia sai số cho giá tham chiếu được 2,33%. Một lượt sai cho tỷ lệ 0/1. Hệ thống loại một lượt thiếu bằng chứng thời điểm và chín lượt thiếu xác nhận giá tham chiếu. Một lượt đang chờ nến đã chốt. [Dữ liệu từng mã](verified_after_airflow.csv)
