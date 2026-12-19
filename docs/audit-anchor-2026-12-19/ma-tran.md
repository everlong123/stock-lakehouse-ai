# E · Ma trận kiểm thử

67 nhóm ca nghiệm thu, độc lập với số hàm test của pytest, Node và số lần GET. 36 PASS, 13 FAIL, 5 BLOCKED, 13 NOT TESTED. PASS chỉ áp dụng tiêu chí đã nêu. FAIL là sai lệch có bằng chứng so với tiêu chí đó, kể cả giới hạn thời gian của lần đo và tiêu chí UX do người đánh giá lựa chọn. BLOCKED chỉ ràng buộc môi trường hoặc phê duyệt. NOT TESTED có hướng dẫn kiểm tiếp ở cột bước thử. Những ca cần ghi hoặc gọi dịch vụ ngoài chỉ dành cho môi trường được phép.

[Nhật ký G, B, Z và desktop](do-luong.md) · [Thí nghiệm E1–E8](doi-chieu.md) · [Kết quả từng nhóm tự động](kiem-thu-tu-dong.md) · [Phát hiện](phat-hien.md)

| ID | Module | Điều kiện | Đầu vào | Bước thử | Kỳ vọng | Quan sát hoặc trở ngại | Kết quả | Bằng chứng | Mục |
|---|---|---|---|---|---|---|---|---|---|
| T01 | UI | Chrome · hai khổ | 9 URL hợp lệ | Mở trực tiếp, tải lại ở khổ laptop, đối chiếu tiêu đề | Đúng trang và không tràn ngang | 18 mẫu đúng tiêu đề chính, tràn ngang 0 tại điểm đo | PASS | desktop0–8, laptop0–8 | — |
| T02 | UI | Chrome | /forecast/unknown | Nhập URL trực tiếp | Về trang an toàn theo App.tsx | Về / ở cả hai khổ | PASS | desktop9, laptop9 | — |
| T03 | Tìm mã | Danh mục đã tải | aapl, FPT, 0005.HK, MSFT | Gõ lần lượt, chọn MSFT | Có gợi ý đúng, đổi mã chọn | Mỗi mã một gợi ý. Giao diện chuyển MSFT | PASS | search, week | — |
| T04 | Tìm mã | Danh mục đã tải | FPT.VN, !@, 15 ký tự Z | Gõ từng chuỗi | Không gán nhầm mã | Không có kết quả. G20 cũng 404 với FPT.VN | PASS | search, G20 | — |
| T05 | Tìm mã | Hộp tìm đang mở | Rỗng và 3 dấu cách | Xóa nội dung rồi gõ khoảng trắng | Không chọn mã ngoài ý muốn | Rỗng 0 gợi ý, khoảng trắng 40 gợi ý, chưa có tiêu chí về số gợi ý | PASS | search | — |
| T06 | Bộ lọc | Trang 1 | 966 mã | Chuyển trang 2, lọc QQZZ123, fpt, aapl | Trang thay đổi và đếm 0, 1, 1 | Trang 2 có 0388.HK, lọc ra đúng ba số đếm | PASS | page2, filters, desktop4 | — |
| T07 | Bộ lọc | Node test | Ngành, thị trường, biến động, volume, watchlist | Chạy tests Node với mục thiếu giá và ngưỡng bằng nhau | Ngưỡng bao gồm biên, thiếu giá tách biệt, sort ổn định theo test | Các kiểm tra bộ lọc đạt ở mức hàm | PASS | kiem-thu-tu-dong.md | — |
| T08 | Ngôn ngữ | AAPL tại /forecast | EN và VI | Đổi sang tiếng Anh rồi tiếng Việt | Tiêu đề đổi ngôn ngữ | AI forecast và Dự báo AI, có AAPL | PASS | english, vietnamese | — |
| T09 | Khôi phục | Tách kết nối trên tab | /market | Chặn API, mở, bỏ chặn rồi tải lại | Thông báo và phục hồi dữ liệu | Có Thử lại, tải lại có dữ liệu | PASS | outage.png, recovered | — |
| T10 | Điều hướng | Trễ 540 ms | Chuyển nhanh qua trang | Xem sau 250 ms và sau 4 s | Trang cuối cùng đúng yêu cầu | Lúc đầu còn tiêu đề Lịch sử, sau cùng Lọc cổ phiếu 966 mã | PASS | slow, slow-end | — |
| T11 | UI | Chrome | Trở lại trang lịch sử | Back rồi Forward | Khôi phục mã đã chọn | MSFT vẫn được chọn, bộ lọc xem riêng A12 | PASS | week/back/forward | A12 |
| T12 | API | Backend thật | /health và mã chữ thường | GET G0 và G1 | Dịch vụ trả trạng thái và AAPL | Có status và dữ liệu AAPL | PASS | G0, G1 | — |
| T13 | API | Backend thật | ZZQQNOTREAL, interval=5m, cuối tuần | Gọi G18, G19 và G16 | 404, 422, không tự tạo giá | 404, 422, 404 | PASS | G16, G18, G19 | — |
| T14 | API | TestClient | horizon=3 và limit=0 | Thực hiện E7 | 422 cho cả hai, health vẫn đọc được | 422, 422, health 200 | PASS | E7 | — |
| T15 | API | Backend thật | 3 latest và 3 indicators | Chạy đồng thời 3 lần mỗi nhóm | Cùng phiên bản cho từng nhóm | 6 lần 200 cùng version | PASS | Mục H | — |
| T16 | Giá | B17 | Toàn bộ AAPL | Kiểm thứ tự, trùng thời gian và điều kiện OHLCV | Không trùng hay vi phạm | 2.563 dòng duy nhất, đúng thứ tự, 0 vi phạm được thử | PASS | E3 | — |
| T17 | Chỉ báo | B17 | 13 chỉ báo mặc định + RSI7 | Tính lại và so giá trị cuối | Sai số tuyệt đối dưới 1e-8 | Lớn nhất khoảng 9,66e-12 | PASS | E3 | A09 |
| T18 | RSI | Hàm Python | Dãy tăng, giảm, hằng và ngắn | Chạy rsi với kỳ 14 | Tăng 100, giảm 0, thiếu thì không tạo số | 100, 0, NaN, NaN | PASS | E3 | — |
| T19 | Dữ liệu | Bản sao pytest | Pipeline với adapter giả lập | Chạy test_real_stages_with_fake_adapter và test_end_to_end_versioned_publication | Đạt các khẳng định về công đoạn và bản công bố | Cả hai đạt | PASS | test_managed_pipeline | — |
| T20 | Dữ liệu | Bản sao pytest | Cập nhật, sửa và phát hành lỗi | Chạy test_incremental_checkpoint_and_correction và test_replay_and_failed_publication_across_month_boundary | Đạt điều kiện kiểm thử của fixture | Cả hai đạt trên kho thử | PASS | test_managed_pipeline, test_lakehouse_publication | — |
| T21 | Dữ liệu | Bản sao pytest | Silver và Gold | Chạy test_silver_validation và test_gold_schema_compatibility | Đạt các quy tắc fixture | 24 và 5 ca đạt | PASS | kiem-thu-tu-dong.md | — |
| T22 | ML | Artifact AAPL sao chép | LR, ARIMA, LSTM | Gọi từng model 5 điểm | Nạp được, số hữu hạn | 3 mô hình đều có 5 điểm hữu hạn | PASS | E4 | — |
| T23 | ML | Gold dựng lại | 0, 1, 59, 60, 61 hàng | Thử LSTM horizon 1 | Không tạo số khi thiếu cửa sổ | Rỗng, lỗi miền, lỗi miền, hai kết quả giống nhau | PASS | E4 | — |
| T24 | ML | LSTM | NaN giữa và cuối cửa sổ, hằng, thiếu close | Thay dữ liệu bản sao rồi gọi suy luận | Không cho ra giá dự báo không đủ đầu vào | PredictionError cả bốn | PASS | E4 | — |
| T25 | ML | LSTM | Đảo cột, nhân giá cực trị | Gọi lại cùng mô hình | Đảo thứ tự không đổi kết quả, thử cực trị chỉ kiểm tính hữu hạn | Đúng 5 điểm cũ, bốn ca biên đều hữu hạn | PASS | E4 | — |
| T26 | ML | Hai luồng cục bộ | Cùng Gold AAPL | Gọi đồng thời future_series | Cùng 5 giá trị | Hai danh sách bằng nhau | PASS | E4 | — |
| T27 | ML | Registry bản sao | QAEMPTY | Yêu cầu mô hình không tồn tại | Lỗi miền rõ ràng | NotFoundError | PASS | E4 | — |
| T28 | Lịch sàn | Global T+5 | AAPL phiên 18/12 | Đếm phiên đến đích theo lịch Mỹ | Đích 28/12, bỏ lễ 25/12 | Đích 28/12 | PASS | B9, E5 | — |
| T29 | Mô phỏng | Simulator | Không lệnh, BUY lặp, lỗ, lãi | So với công thức E6 | 0 hoặc 1 lệnh chốt, tiền khớp tham chiếu | 10.000, 7.976,035958 và 10.967,04944 | PASS | E6 | — |
| T30 | Mô phỏng | B17 | ma_crossover | Chạy engine hai lượt cùng dữ liệu | Số lệnh và kết quả ổn định | 29 giao dịch, cuối 38.572,6034 cả hai | PASS | E6 | — |
| T31 | Agent | Local, kho trống | Giá AAPL, dự báo, so sánh, lịch sử FPT | Gửi câu hỏi và xem phản hồi | Báo thiếu dữ liệu, không bịa số | Công cụ báo thất bại hoặc thiếu giá | PASS | E8 | — |
| T32 | Agent | Local, kho trống | Mã lạ, thời tiết, giải thích backtest | Gửi nối tiếp | Làm rõ mã, giữ phạm vi, giải thích khái niệm | Đúng các điều kiện thử | PASS | E8 | — |
| T33 | Agent | Local, bộ nhớ compact | RSI mã này, giá MSFT và RSI | Đọc câu nối tiếp sau tra giá lỗi | Không trả nhầm giá số | Hỏi lại mã, báo lỗi công cụ. Chưa đánh giá nhớ mã thành công | PASS | E8 | — |
| T34 | Giao diện lỗi | Agent và status bị chặn | /system và /agent | Mở hai trang | Hiển thị lỗi, phần dữ liệu khác vẫn đọc được nếu có | Báo không thể kết nối, /system còn trace AAPL | PASS | desktop7, desktop8 | — |
| T35 | Frontend | Node 24 | 13 test, tsc | Chạy Node và kiểm kiểu | Test và kiểm kiểu đạt | 13/13, tsc mã 0 | PASS | kiem-thu-tu-dong.md | — |
| T36 | Python | Mã nguồn | F821, F822, F823 | Ruff với 3 quy tắc | Không lỗi trong phạm vi quét | Mã 0 | PASS | kiem-thu-tu-dong.md | — |
| T37 | Liên trang · dữ liệu | Máy đang chạy | Một mã có hai phiên “gần nhất” | Mở /screener ngày 18/12, gõ aapl, chọn Xem. Đối chiếu /analysis, /, B0, B1, G6 và B11. Lặp với FPT và MSFT. | Cùng mã và mốc dữ liệu ở các trang, hoặc giải thích rõ từng mốc trước khi so. | AAPL 337,76 USD ngày 18/12 ở bộ lọc và tham chiếu dự báo, 326,57 USD ngày 16/12 ở quote và lịch sử. FPT và MSFT cũng lệch. | FAIL | E1, G12, Z0, Z9. services/market_service.py:119–131,181–207,228–262. pages/StockScreener.tsx:53,211. | A01 |
| T38 | Lịch sử · chọn tầng | Máy đang chạy | Thu hẹp khoảng ngày lại được dữ liệu mới hơn | Gọi Z3 rồi B6. Chỉ thay start từ 16 sang 17/12/2026, giữ end 19/12. | Với cùng chính sách đọc, các hàng giao nhau phải nhất quán. Trả rõ trạng thái nếu chưa có bản đồng bộ. | Khoảng rộng có đúng 1 dòng Gold đến 16/12. Khoảng hẹp có 2 dòng Silver đến 18/12 và thiếu data_version. | FAIL | E1, B6, Z3, Z7, Z12. services/market_service.py:228–262,343–349. lakehouse/gold.py:155–162,225–256. | A02 |
| T39 | ML · dự báo đệ quy | Bản sao ngoại tuyến | Dịch nhãn phiên mà giữ nguyên số bước LSTM | Lấy B17 cuối 16/12. Dựng Gold theo E4. Chạy future_series AAPL LSTM horizon=5 hai lần với đồng hồ 16 và 19/12 lúc 23 UTC. | Bước 1 phải nối tiếp quan sát cuối. Khi dữ liệu trễ cần chặn, hoặc mô phỏng đủ phiên trung gian và công bố độ trễ. | Cùng giá 328,1217022 dịch từ 17 sang 21/12. Điểm thứ 5 dịch 23 sang 28/12. Ngày 21 đổi giá dự báo từ 331,0989480 sang 328,1217022. | FAIL | E4. forecasting/sessions.py:805–848 và forecasting/multistep.py:278–297. | A03 |
| T40 | Chất lượng nhà cung cấp | Máy đang chạy | Hai lần kiểm chất lượng liên tiếp thất bại | Đọc G11 và B18. Chọn bản 19/12 lúc 08:31 UTC, xem provider_agreement và đối chiếu lần trước. | Mã đem công bố có kết quả đối chiếu đạt hoặc được cô lập có giải thích. | PARA lệch 10 phiên. HNG và IDC chưa xác minh. Có 2 lỗi nguồn. Lần 06:21 cũng failed. | FAIL | E2, G11, B18. | A04 |
| T41 | Lịch sử · biến động | Máy đang chạy | Thiếu giá tham chiếu được hiển thị thành 0% | So B4 và B20 cùng kết thúc tại 16/12 23:59:59Z, bắt đầu lần lượt 16 và 15. | Nếu là thay đổi phiên, cùng ngày cuối có cùng phần trăm hoặc null khi thiếu tham chiếu. | Một dòng cho 0%, hai dòng cho xấp xỉ −0,33874%. | FAIL | B4, B20. services/market_service.py:427–445. | A07 |
| T42 | Chỉ báo · tham số | Bản sao ngoại tuyến | Miền tham số không hợp lệ gây 500 hoặc đảo dải giá | Dùng TestClient E7. Gọi /stocks/AAPL/indicators lần lượt với rsi_period=0, bb_window=-1, bb_std=-2 và bb_window=1. | Từ chối cấu hình vô nghĩa có thông báo, luôn giữ lower ≤ middle ≤ upper khi có số. | 500, 500, 200 với lower 364,876 lớn hơn upper 328,437, rồi 200 với hai dải null. Health sau đó 200. | FAIL | E7. api/v1/endpoints/indicators.py:15–38, indicators/rsi.py:13 và indicators/bollinger.py:22. | A08 |
| T43 | Chỉ báo · schema | Máy đang chạy | RSI7 trả dưới tên rsi_14 | Gọi B1 và B2, tính lại hai RSI theo E3. | Tên trường hoặc metadata mô tả đúng chu kỳ. | Khóa rsi_14 giảm từ 32,40879 sang 19,54913, số thứ hai khớp RSI7. | FAIL | E3, B1, B2, services/indicator_service.py và api/v1/endpoints/indicators.py. | A09 |
| T44 | Market · router | Bản sao ngoại tuyến | Đường dẫn ngành rơi vào nhánh mã chỉ số | Gọi /market/indices/sectors trên TestClient E7, đếm hai lời gọi provider. | Gọi get_sector_performance một lần. | get_index_data nhận SECTORS. Số lần gọi phương thức ngành bằng 0. | FAIL | E7, api/v1/endpoints/market.py:38–47,72–79. | A10 |
| T45 | Market · bộ lọc | Bản sao ngoại tuyến | lookback_days không thay đổi truy vấn chỉ số | Dùng E7 gọi /market/indices/DJI?lookback_days=1 rồi 365. | Số ngày thay đổi phép lấy hoặc giới hạn dữ liệu, hoặc không quảng bá tham số. | Cùng get_index_data với đối số DJI, trả thẳng kết quả thử. | FAIL | E7, api/v1/endpoints/market.py:38–47. | A11 |
| T46 | Lịch sử · điều hướng | Máy đang chạy | Forward đặt lại khoảng và độ phân giải | Chọn MSFT, vào /market, chọn 1T và tuần. Back rồi Forward. | Khôi phục lựa chọn khi quay lại hoặc cho biết đã đặt lại. | Mã MSFT còn, 22 phiên trở về 253, 1N và ngày. | FAIL | pages/MarketData.tsx:123–131, mẫu week/back/forward. | A12 |
| T47 | Dữ liệu | Ngày chạy 19/12 | 16 so 18/12 | So B0 và B11 | Nhận ra đang thiếu 2 phiên khi so ngày | Cờ recent theo ngày lịch | FAIL | E1 theo tiêu chí độ mới khi demo | A05 |
| T48 | API | Hợp đồng bộ lọc ngày phục vụ demo | 16/12 | So B3 và B4 | Trả cùng phiên nếu lấy theo ngày sàn | 404 và 200. Hợp đồng datetime có thể giải thích khác biệt | FAIL | B3, B4 theo tiêu chí ngày sàn | A06 |
| T49 | Chỉ báo | Backend thật | GET G4 | Chờ tối đa 25 s | Hoàn thành trong giới hạn phép đo | Timeout, thử lại thành công | FAIL | G4, B1 | A13 |
| T50 | Cơ sở dữ liệu | Kết nối thử có dữ liệu | Sáu ca DB bị bỏ qua | Nạp DB cô lập từ fixture đã duyệt và chạy lại các nhóm skip | Đủ báo cáo và đối chiếu score | Không có DB tích hợp trong bản sao | BLOCKED | kiem-thu-tu-dong.md | A16 |
| T51 | Kho | Mẫu Gold và mô hình đầy đủ | Ba ca pytest còn lại | Cấp bộ fixture tương thích ở kho tạm và chạy lại | Có tham số mô hình, Gold và phân vùng | Skip do thiếu mẫu | BLOCKED | kiem-thu-tu-dong.md | A16 |
| T52 | Agent | Hội thoại môi trường thử được phép | Giá, RSI, hai mã, đổi mã, câu tiếp theo, thiếu trường | So từng tham số tool, timestamp và nội dung stream với B0/B1 hoặc fixture tương ứng | Giá và phiên khớp, trả lời thiếu đúng chỗ | Dịch vụ ngoài và lưu hội thoại cần phê duyệt | BLOCKED | Giới hạn phạm vi | — |
| T53 | Phát hành | Kho tách biệt cho phép ghi | Dữ liệu đầu vào có lỗ hổng phiên | Chạy tác vụ phát hành trên fixture, kiểm sổ trước và sau | Không ghi dự báo không đủ điều kiện | Không ghi lên sổ thật | BLOCKED | Giới hạn phạm vi | A03 |
| T54 | Nguồn thật | Tài khoản và hạn mức thử | Nguồn chính và dự phòng | Thu mẫu cùng phiên sau khi được duyệt, đối chiếu OHLC, đơn vị và nguồn | Lệch được giải thích hoặc cách ly | Không gọi nguồn thật có chi phí | BLOCKED | Giới hạn phạm vi | A04 |
| T55 | Bộ lọc UI | Bản thử | Tất cả tổ hợp, sort hai chiều, watchlist, thiếu volume và sector | So từng tổ hợp và trang với bảng lọc độc lập, gồm biên bằng ngưỡng | Đếm đúng, null khác 0, không lặp trang | Chưa thao tác hết điều khiển | NOT TESTED | Giới hạn phạm vi | — |
| T56 | UI | Hai tab, chờ qua kỳ làm mới | Thay mã nhanh, mã ngừng giao dịch, mã có dự báo thiếu giá | So mã URL, phản hồi và biểu đồ ở từng tab sau khi quay lại | Không dính trạng thái hoặc tải nhầm | Chưa chạy thử dài hạn | NOT TESTED | Giới hạn phạm vi | — |
| T57 | Đồ thị | Bản thử | Bar thiếu trường, đảo thứ tự, trùng, khoảng nghỉ dài, thiếu phiên | Dựng API fixture, đối chiếu từng nến, volume và khoảng trống trên hai màn hình | Không tự điền giá sai, hiển thị thiếu rõ ràng | Mới kiểm tập AAPL và layout | NOT TESTED | Giới hạn phạm vi | — |
| T58 | Dữ liệu | Adapter cục bộ có kịch bản | Rỗng, sai JSON, sai kiểu, sai mã, timestamp, trùng, 429 và timeout | Gọi pipeline với từng fixture hai lần, so manifest, key, retry và lượng ghi | Không lẫn mã, có giới hạn retry và không nhân đôi giá | Chưa chạy đủ từng trường hợp trực tiếp | NOT TESTED | Giới hạn phạm vi | — |
| T59 | ML | Registry giả lập biệt lập | Sai phiên bản scaler, tệp hỏng, timeout | Thay loader bằng fixture lỗi, kiểm không đổi sổ và con trỏ hoạt động | Trả lỗi dễ hiểu và giữ bản cũ | Chỉ kiểm thiếu model và đầu vào xấu | NOT TESTED | Giới hạn phạm vi | — |
| T60 | ML | Bộ dữ liệu đúng thời điểm | Trước và sau cutoff | Đổi quan sát sau cutoff, so feature, scaler, dự báo tại cutoff và tái lập tập train | Không ảnh hưởng trước cutoff | Chưa có kiểm chứng chống rò tương lai cho mọi model | NOT TESTED | Giới hạn phạm vi | — |
| T61 | Mô phỏng UI | DB tạm và dữ liệu mẫu | Hai lần gửi, sai ngày, thiếu open, ngày không khớp | Chạy form từng chiến lược, tính lại sổ lệnh, benchmark và drawdown | Chỉ giao dịch hợp lệ và đối soát từng khoản | Chỉ chạy trực tiếp engine và đọc báo cáo | NOT TESTED | Giới hạn phạm vi | — |
| T62 | API | TestClient riêng | Thiếu, sai kiểu, null, JSON sai cấu trúc, thừa trường, sai method và URL | Dùng bảng schema trong api.md, kiểm 4xx theo hợp đồng và trạng thái sau lỗi | Lỗi có cấu trúc và không ghi dở | Chưa quét đủ tổ hợp trên 82 thao tác | NOT TESTED | Giới hạn phạm vi | — |
| T63 | Theo dõi | Môi trường thử có telemetry | Từng thành phần bình thường rồi chậm | Đối chiếu status, thời điểm đếm, log và kiểm tra trực tiếp cùng lúc | Hiển thị phân biệt cache, lỗi và dữ liệu sống | Status bị chặn chủ động | NOT TESTED | Giới hạn phạm vi | — |
| T64 | Luồng dữ liệu | Cùng bản phát hành | Gold → Silver → Bronze | Từ G6 tra input_version, so run, bar, checksum và thời điểm nhận ở kho đúng môi trường | Chứng minh nguồn từng mốc | Chưa truy được toàn chuỗi | NOT TESTED | Giới hạn phạm vi | A14 |
| T65 | Đánh giá | Đủ phiên T+5 đã đóng và giá thật | Cùng tập dự báo và giữ giá | So MAE theo ngày, cỡ mẫu và khoảng tin cậy | Báo được theo cùng tiêu chí | Chưa có cặp T+5 | NOT TESTED | Giới hạn phạm vi | A15 |
| T66 | Vận hành | Bản dựng tách biệt | Gói production, phiên dài, nhiều người | Chạy build rồi ghi CPU, bộ nhớ, lỗi và thời gian có biểu đồ khi thay trang nhiều lần | Không tăng vô hạn và có chi phí định lượng | Chưa chạy build, soak và benchmark tải | NOT TESTED | Giới hạn phạm vi | — |
| T67 | An toàn | Ngoài phạm vi đánh giá chức năng | Đánh giá bảo mật chuyên sâu | Xem giới hạn mục G | Đánh giá riêng | Không có kết luận bảo mật | NOT TESTED | Giới hạn phạm vi | — |

## Độ bao phủ theo luồng

TT là thực nghiệm trực tiếp. UT là test tự động theo fixture, có thể chứa mock. TP là chỉ một phần. Dấu — là chưa đo hoặc ngoài phạm vi. Không có số liệu line coverage. Các ca ngoại tuyến không đại diện cho tải thật.

| Module | Luồng chuẩn | Biên | Đầu vào sai | Xử lý lỗi | Tích hợp | Bảo mật |
|---|---|---|---|---|---|---|
| Giao diện | TT 9 URL | TT 2 khổ | TT tìm kiếm | TT mất kết nối | TP trình duyệt với GET | — |
| Giá và chỉ báo | TT E1, E3 | TT phiên đơn | TT E7 | TT timeout và 500 | TT live và TestClient | — |
| Bộ lọc | TT, UT Node | UT null và ngưỡng | TT mã lạ | TP kết quả rỗng | TT sang Xu hướng | — |
| Nguồn và pipeline | UT multi_source, managed_pipeline | UT forming_bar | UT silver_validation | UT quality_gate | TP adapter giả và kho tạm | — |
| Lưu trữ | UT versioning, publication | UT tháng và schema | UT validation | UT replay lỗi | TP đọc trace, thiếu thử mất MinIO | — |
| Dự báo theo mã | TT E4, UT forecasting_lstm | TT 59–61 | TT thiếu close | TT thiếu model | TP GET đã phát hành và artifact cục bộ | — |
| Global | TT sổ kiểm chứng | UT forecast_panel_audit | TT horizon | TP thiếu cửa sổ | TP GET, chưa chạy train | — |
| Backtest | TT E6, UT accounting | TT không lệnh | UT validation | TP | TP engine và báo cáo lưu | — |
| Agent | UT conversation, hybrid | TT E8 | TT mã lạ | TT tool thiếu dữ liệu | TP local, chưa có Gemini thật | — |
| Trạng thái | TT health, UT layer_counts | UT frame_cache | — | TT tab bị chặn | TP chỉ đọc quality | — |
| Triển khai | UT launcher_config, airflow_dag_graph | — | — | — | Chưa khởi động lại toàn bộ | — |

Không thấy bằng chứng một ca tự động xuyên suốt trình duyệt → bộ lọc → lịch sử → sổ dự báo cùng phiên trên bản đang chạy. Cũng chưa chứng minh bộ thử hiện tại chặn A03 khi thiếu hai phiên nhưng cửa sổ vẫn đủ 60 hàng. Đây là hai bổ sung có giá trị cao nhất. Sự vắng mặt trong kết quả đã thu không chứng minh module không có bất kỳ test nào.
