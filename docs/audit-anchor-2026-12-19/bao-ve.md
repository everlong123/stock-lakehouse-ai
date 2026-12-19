# Chuẩn bị bảo vệ Anchor

## J · Câu hỏi hội đồng có thể đặt

| Câu hỏi | Vì sao khó | Bằng chứng | Điểm yếu | Có thể bảo vệ? | Chuẩn bị |
|---|---|---|---|---|---|
| Chỗ nào trong hệ thống của em là thời gian thực? | Tiêu đề đề tài dễ khiến người nghe kỳ vọng dữ liệu tick. | DAG lakehouse_daily, API 1d, G19, E1. | Cập nhật khi có bản dữ liệu và trả lời tương tác. Chưa có số đo luồng tick. | Một phần | Tách thời điểm giao dịch, nhận, xử lý, công bố và đọc. Trình bày độ trễ thật theo sàn. |
| Tại sao tôi bấm AAPL 337,76 USD mà sang trang khác chỉ còn 326,57 USD? | Đổi trang đã thay thời điểm tham chiếu. | E1, Z3, B6. | Gold phục vụ và context lệch phiên. | Chưa | Đồng bộ phiên và truy rõ phiên bản, kiểm thêm FPT và MSFT. |
| Tại sao health tốt mà dữ liệu kiểm tra lại failed? | Sức khỏe tiến trình và chất lượng dữ liệu là hai phép đo riêng. | G0, G11, B18, health.py. | PARA lệch và hai mã chưa xác minh. | Có thể giải thích, chưa thể nhận dữ liệu sạch | Hiển thị trạng thái từng kiểm tra và phạm vi bản đã chấp nhận. |
| Một bản giá đã qua những bước nào, có truy về dữ liệu gốc được không? | Tên các tầng không chứng minh truy vết được. | Z0, desktop8, manifests ở gold.py. | Có nguồn, mốc nhận và Gold. Thiếu liên kết Bronze và Silver trong mẫu. | Một phần | Chuẩn bị một mã truy đủ cả ba tầng và mã dự báo. Nêu rõ đường đi bản cũ. |
| Nếu nạp hai lần hoặc nguồn sửa giá, hàng nào được giữ? | Cùng timestamp và cùng phiên là hai khái niệm. | silver.py:341–369, dedupe.py, các test replay. | keep=last phụ thuộc thứ tự input. Chưa chứng minh mọi thứ tự cho cùng kết quả. | Một phần | Đảo thứ tự một fixture xung đột, giải thích quy tắc ưu tiên và đếm hàng loại. |
| MinIO, Spark, Airflow và MySQL thật sự làm gì trong lần chạy này? | Tệp cấu hình và dịch vụ đang chạy chưa chứng minh engine đã xử lý dữ liệu. | storage_factory.py, DAG dùng DockerOperator, mô hình DB, E4. | Chỉ quan sát tính toán Python và pandas ở phép thử. Chưa có log job Spark. | Một phần | Đưa log theo run cho mỗi thành phần được khẳng định. Tách tính năng tùy chọn khỏi kiến trúc đã demo. |
| Dự báo 5 phiên trên màn hình là quá khứ hay tương lai? | T+1, replay và Global là ba luồng. | desktop3, desktop5, B9 và E5. | Replay quá khứ không phải bằng chứng đã phát hành T+5. | Có nếu trình bày riêng | Cho thấy ngày nguồn, phát hành, đích, horizon và lúc chấm của cùng một bản. |
| Nếu hôm nay thiếu hai phiên giá, mô hình dự báo bước thứ mấy? | Lịch có thể bỏ qua ngày trong khi mạng vẫn chạy bước đầu. | E4, A03. | Cùng năm giá trị dời hai phiên. | Chưa ở hàm cục bộ | Chặn đầu vào thiếu phiên hoặc kiểm đủ bước trung gian và kiểm đường phát hành. |
| LSTM có tốt hơn việc lấy giá hôm qua không? | Số lượng dự báo lớn có thể chỉ trải trên rất ít ngày. | E5. Global T+1 1,772655% so với 1,766507%, T+5 chưa có cặp. | Chưa chứng minh vượt baseline. Đây là số Global, không đại diện mọi model. | Chưa | Báo sai số theo ngày và thị trường, so cặp trên cùng tập, công bố độ bất định. |
| Làm sao biết mô hình chưa nhìn thấy tương lai? | Dữ liệu điều chỉnh và target có thể dùng thông tin chỉ có sau cutoff. | trainer.py, lstm.py:88,97,277, test_forecast_panel_audit. | Có tách thao tác scaler và test trên fixture. Chưa tái lập tất cả artifact và dữ liệu theo thời điểm. | Một phần | Khóa tập dữ liệu theo thời điểm nhận. Thay dữ liệu sau cutoff và kiểm đầu ra phía trước. |
| Bản mô hình nào đã tạo đúng điểm trên màn hình? | Active hiện tại có thể khác bản phát hành trước. | Registry AAPL và G6 đối chiếu được 3 định danh. E5 ghi khác biệt Global. | Chưa nối được kho Global đang phục vụ đến con trỏ cục bộ. | Một phần | Truy từ forecast_id đến model_version và input_version trong đúng môi trường, tải lại đúng artifact. |
| Khoảng p10–p90 có nghĩa là luôn đúng 80% không? | Độ bao phủ quan sát khác bảo đảm cho tương lai. | 2.089/2.600 trên 3 ngày ở E5. | Thiếu phân tích theo thị trường, kỳ hạn và độ rộng khoảng. | Có thể giải thích giới hạn | Nêu 80,35% là quan sát mẫu, công bố thêm độ rộng và sai số theo nhóm. |
| Backtest có mua đúng giá vừa dùng để tạo tín hiệu không? | Thời điểm tạo lệnh ảnh hưởng trực tiếp lợi nhuận. | engine.py:95–133, simulator.py:79–103, E6. | Dời tín hiệu một bước, có đường dùng close khi thiếu open, mô hình tiền cho phép cổ phiếu lẻ. | Một phần | Dẫn sổ một giao dịch từ tín hiệu tới khớp và thu phí. Đánh dấu fallback. |
| Vì sao kết quả AAPL đẹp mà phần lớn cửa sổ lại thua mua và giữ? | Một mã thuận lợi dễ tạo sai lệch chọn mẫu. | B19, E6. | Chỉ 94/947 mã, tỷ lệ thắng 38,41% theo cửa sổ, chưa loại trừ thiên lệch sống sót. | Không thể kết luận thắng thị trường | Nêu cách lấy mẫu và dùng danh mục theo từng thời điểm kể cả mã ngừng giao dịch. |
| Agent thực sự tra dữ liệu hay đang tự viết câu trả lời? | Đăng ký tool chưa chứng minh câu trả lời gắn được với nguồn. | tool_registry.py và E8. | Khi lỗi chưa thấy bịa số. Chưa đối chiếu ca Gemini thành công và câu hỏi nối tiếp. | Một phần | Chuẩn bị một lượt có tool, tham số, kết quả, timestamp, nguồn đối chiếu và một lượt thiếu dữ liệu. |
| Có phải nút nào có trên giao diện cũng chạy được? | Mount trang chỉ chứng minh phần hiển thị. | desktop6–8, ma trận T, F. | Chưa gọi tác vụ ghi, chưa kiểm hết bộ lọc và chưa xác minh status bình thường. | Chưa | Diễn tập trên bản thử có quyền ghi, ghi lại từng kết quả và giới hạn. |
| Dự báo này có phải khuyến nghị mua cổ phiếu không? | Sai số dự báo và hiệu quả chiến lược có mục tiêu khác nhau. | E5, E6 và chú thích trên UI. | Phí, thanh khoản, dữ liệu trễ và bất định đều có thể đổi quyết định. | Có thể xác định phạm vi nghiên cứu | Trình bày dự báo tham khảo và mô phỏng lịch sử riêng. Không cam kết lợi nhuận. |
| 2.397 test đạt có chứng minh triển khai production được không? | Có test mô phỏng, skip và điểm lỗi đã tái hiện. | Kết quả tự động, A01–A16, F01–F25. | Chưa kiểm tải kéo dài, khôi phục hệ thống, bản build và an toàn triển khai. | Chưa | Nêu đúng bằng chứng thử nghiệm nguyên mẫu cùng các điều kiện còn thiếu. |

## K · Thứ tự khắc phục đề xuất

Mức khó và rủi ro là ước lượng kỹ thuật, chưa phải cam kết thời gian. Mọi thay đổi ứng dụng đều chờ phê duyệt. Có thể điều tra A03 độc lập với việc tìm nguyên nhân của A04.

| Nhóm | Ưu tiên và công việc | Tác động | Độ khó | Phụ thuộc | Rủi ro hồi quy | Điều kiện nghiệm thu |
|---|---|---|---|---|---|---|
| Trước demo | 1. Xác định bản phát hành hợp lệ cho từng mã. Điều tra PARA và hai lỗi nguồn, A04. | Rất cao | Trung bình | Nguồn đối chứng, lịch sàn, mã run | Trung bình | Có trạng thái theo mã và lý do loại, gate kiểm lại trên đúng bản. |
| Trước demo | 2. Thống nhất phiên đọc và ngày cuối, A01 A02 A05. | Rất cao | Cao | Bản đủ điều kiện, manifest, query và cache UI | Cao | So chéo AAPL FPT MSFT và hai khoảng lồng nhau. Thiếu phiên phải hiện ra. |
| Trước demo | 3. Chặn dịch nhãn khi trễ dữ liệu, A03. | Rất cao | Trung bình | Lịch sàn, kiểm thời điểm phát hành và đầu vào | Cao | Chạy lại E4 ở hai đồng hồ, bảo đảm chặn trước khi lưu nếu thiếu phiên. |
| Trước demo | 4. Kiểm lại tên kỳ hạn, mức độ kiểm chứng, phương án thay thế cho Agent và status. | Cao | Thấp | E5, lần diễn tập có sự cho phép | Thấp | Đọc đúng phiên, mức lỗi và baseline. Có ảnh ghi ngày và thông báo thiếu. |
| Trước nộp | 5. Chuẩn hóa thời gian, thay đổi giá và schema chỉ báo, A06–A09. | Cao | Trung bình | Hợp đồng API, client và Agent | Cao | B3–B5, B20, E3 và E7, thử cả consumer cũ. |
| Trước nộp | 6. Sửa thứ tự route và lookback, A10 A11. | Trung bình | Thấp | Router và dữ liệu mẫu nhiều ngày | Thấp | Provider ngành được gọi, số hàng đúng với từng lookback. |
| Trước nộp | 7. Truy phiên bản đầu vào và model xuyên suốt, A14. | Cao | Cao | Kho đúng môi trường, metadata legacy | Cao | Từ một forecast tra được nguồn và toàn chuỗi mã. Thiếu liên kết có giải thích. |
| Trước nộp | 8. Hoàn thiện bằng chứng thực nghiệm, A15. | Cao | Cao | Thời gian chờ giá thật, tập theo cutoff | Trung bình | So baseline cùng mẫu, tách replay, kiểm biến đổi dữ liệu sau cutoff, đối soát benchmark. |
| Nên sửa | 9. Đo nguyên nhân timeout và khôi phục trạng thái trang, A12 A13. | Trung bình | Trung bình | Đo từng bước, bộ nhớ đệm và URL | Trung bình | So lần đầu và lần lặp, Back/Forward giữ khoảng. |
| Nên sửa | 10. Thêm Node vào CI và bộ kiểm tích hợp biệt lập, A16. | Cao | Trung bình | Fixture DB, kho và trình duyệt | Trung bình | Báo từng ca bỏ qua và chạy hồi quy A01–A11 trong CI. |
| Tùy chọn | 11. Bảng so phiên từng trang và nguồn tra cứu trong câu trả lời Agent. | Trung bình | Trung bình | Metadata đồng nhất | Thấp | Một phiên và nguồn kiểm chứng được từ UI, kể cả khi thiếu trường. |
| Giới hạn chấp nhận có điều kiện | 12. Dữ liệu ngày, benchmark lịch sử, lệnh khớp giả định và mẫu T+5 còn ít. | Cao nếu nói quá | Thấp để mô tả | Thống nhất phạm vi với giảng viên | Thấp | Slide, báo cáo và lời trình bày cùng nêu giới hạn. Không gọi là tick hoặc cam kết lợi nhuận. |

## L · Checklist tại buổi bảo vệ

### Trước ngày trình bày

- [ ] Ghi mã phiên bản chương trình, tình trạng thay đổi cục bộ, mã model và bản dữ liệu đã diễn tập. Lưu bảng ngày sàn, ngày nhận, phát hành, đích và ngày đã chấm cho mã chính lẫn mã dự phòng.
- [ ] Diễn tập trên máy sẽ trình bày, ở 1280×720, với người khác bấm từ trang lọc vào biểu đồ. Lấy AAPL, FPT và MSFT làm bộ phát hiện lệch. Cả ba từng lệch ngày nên chỉ chọn sau khi kiểm lại. Chưa có mã dự phòng nào được xác nhận đồng bộ ở đợt này.
- [ ] Xác nhận việc bật launcher hoặc khởi động dịch vụ sẽ không vô tình kích hoạt ingest, train hoặc publish ngoài kế hoạch. Dùng đúng quy trình từng chạy thành công ở máy bảo vệ.
- [ ] Chuẩn bị bản sao ngoại tuyến của thư mục báo cáo, kiểm 12 ảnh mở được. Ghi ngày trên slide. Nếu có video demo thành công khác, ghi rõ phiên và thời điểm quay.
- [ ] Không đổi dependency, đồng hồ, múi giờ, credentials, scheduler, cấu hình, model, dữ liệu mẫu hay mục tiêu kỳ hạn ngay sát giờ. Không chạy backfill hoặc train để xử lý lỗi hiển thị tức thời.

### Khởi động và quyết định có demo live

1. **Nền tảng.** Kiểm tra WSL và các dịch vụ đã cấu hình, kho MinIO và DB. Kiểm Airflow, tác vụ gần nhất và trạng thái đang chạy trước khi cho phép làm mới. Chưa thử khởi động nguội trong audit.
2. **API.** Kiểm tra [health](http://127.0.0.1:8000/api/v1/health), sau đó [gate](http://127.0.0.1:8000/api/v1/quality/gate) và [lịch sử](http://127.0.0.1:8000/api/v1/quality/gate/history?limit=3). Health phải đọc được. Kết quả chất lượng phải áp dụng cho chính phiên trình bày, các ngoại lệ được giải thích và cô lập.
3. **Giá.** So [latest](http://127.0.0.1:8000/api/v1/stocks/AAPL/latest), [trace](http://127.0.0.1:8000/api/v1/quality/session?symbol=AAPL), [bản công bố](http://127.0.0.1:8000/api/v1/forecast/published/AAPL) và ngày trên /screener. Giá tham chiếu chỉ so khi khớp phiên và đơn vị. Với sổ cũ cần nêu rõ as_of riêng.
4. **Mô hình.** Kiểm bản phát hành có model_version, input_version, thời điểm trước mở cửa và ngày đích theo lịch. Đếm 5 phiên sàn bằng tay. Nếu chưa có kết quả thật, ghi chưa chấm. Không lấy replay làm bằng chứng dự báo trước.
5. **UI.** Mở [Anchor](http://127.0.0.1:5173/), kiểm mã, ngày và đơn vị ở Tổng quan → Lịch sử → Xu hướng → Dự báo → Kiểm chứng. Lọc theo mã, chọn kết quả, quay lại và so ngày. Kiểm /system có thời điểm cập nhật và trạng thái cache.
6. **Agent và mô phỏng.** Nếu đã có phép dùng môi trường thử, hỏi giá và RSI cùng mã, đổi mã, so tool với API rồi thử câu hỏi thiếu dữ liệu. Chỉ chạy mô phỏng trên môi trường cho phép ghi, nêu vốn, phí, trượt giá và benchmark. Khi chưa đủ điều kiện, trình bày bằng chứng E6 và E8 đúng phạm vi.
7. **Điều kiện dừng.** Dừng phần live liên quan khi không xác minh được mốc giá, bản sử dụng bị lỗi chất lượng chưa giải thích, nhãn dự báo lệch bước hoặc công cụ trả số không truy được. Chuyển sang bằng chứng có ngày. Không ẩn sự cố.

### Kịch bản ngắn và phương án dự phòng

- **Phút 1–2.** Từ [Tổng quan](bang-chung/desktop0.png) tới [truy xuất nguồn](bang-chung/desktop8.png). Nêu giao dịch ngày, nguồn và thời điểm nhận. Ảnh hệ thống ở chế độ lỗi một phần, chỉ dùng minh họa trace và giới hạn.
- **Phút 3–4.** Mở [lọc](bang-chung/filter.png), [lịch sử](bang-chung/desktop1.png) và [xu hướng](bang-chung/desktop2.png). Nếu dùng ảnh ngày 19/12/2026, chỉ thẳng hai mốc 16 và 18/12. RSI14 tại mốc Gold 16/12 là 32,40879.
- **Phút 5–6.** Tách [T+1 và replay](bang-chung/desktop3.png) khỏi [Global](bang-chung/desktop5.png). Đưa ví dụ 18 → 28/12 cho năm phiên. Nói rõ chưa có mẫu Global T+5 được chấm vào ngày audit.
- **Phút 7–8.** Dùng [form mô phỏng](bang-chung/desktop6.png) và [số liệu E6, E8](doi-chieu.md). Trình bày phép tính giao dịch lỗ và cách Agent phản hồi khi thiếu dữ liệu. Ảnh [Agent](bang-chung/desktop7.png) chỉ chứng minh trạng thái mất kết nối.
- **Khi API chậm.** Kiểm health, đợi một lần tải hoàn tất, thử lại một lần với GET. Nếu vẫn lỗi, dùng [ảnh mất kết nối](bang-chung/outage.png) và số liệu đã lưu. Không bấm lặp thao tác có thể ghi.
- **Khi kết quả khác dự kiến.** Ghi lại mã, phiên, thời điểm và version. Không đổi ngày hệ thống hoặc thay dữ liệu. Chuyển sang phần khác đã xác minh. Không gán ngày 19/12/2026 cho tình trạng hiện tại ở buổi bảo vệ khác ngày.

[Trở lại báo cáo](README.md) · [Phát hiện](phat-hien.md) · [Sự cố](su-co.md)
