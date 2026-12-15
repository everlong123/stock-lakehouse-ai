# Đối chiếu pipeline và sổ dự báo theo từng mã

## Kết quả sau khi kiểm tra cả giá tham chiếu và giá thực tế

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
