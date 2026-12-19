# D · Danh mục phát hiện

Mức độ theo ảnh hưởng nếu xảy ra trong phạm vi nêu rõ. P0 làm dừng toàn hệ thống, hỏng dữ liệu nghiêm trọng hoặc khiến phần cốt lõi không thể trình bày. P1 ảnh hưởng lớn đến kết quả hoặc demo. P2 lỗi chức năng có thể tránh. P3 bất tiện nhỏ. P4 giới hạn hoặc đề xuất. Dữ liệu chưa đủ để xác nhận P0. Không suy ra hệ thống an toàn hay sẵn sàng vận hành từ điều đó.

Mã G, B, Z và desktop tra trong [nhật ký](do-luong.md). E1–E8 tra trong [đối chiếu](doi-chieu.md). Đường dẫn tương đối dưới backend/app hoặc frontend/src. Các hành động sửa dưới đây là đề xuất.

| ID | Mức | Phạm vi | Phân loại | Phát hiện | Tái hiện | Bằng chứng | Khuyến nghị |
|---|---|---|---|---|---|---|---|
| A01 | P1 | Liên trang · dữ liệu | Lỗi xác nhận | Một mã có hai phiên “gần nhất” | Mở /screener ngày 18/12, gõ aapl, chọn Xem. Đối chiếu /analysis, /, B0, B1, G6 và B11. Lặp với FPT và MSFT. | E1, G12, Z0, Z9. services/market_service.py:119–131,181–207,228–262. pages/StockScreener.tsx:53,211. | Dùng cùng mã phát hành và phiên sàn cho luồng liên trang. Nếu thiếu, hiện rõ ngày mỗi nguồn và ngừng so khác mốc. |
| A02 | P1 | Lịch sử · chọn tầng | Lỗi xác nhận | Thu hẹp khoảng ngày lại được dữ liệu mới hơn | Gọi Z3 rồi B6. Chỉ thay start từ 16 sang 17/12/2026, giữ end 19/12. | E1, B6, Z3, Z7, Z12. services/market_service.py:228–262,343–349. lakehouse/gold.py:155–162,225–256. | Chọn phiên bản trước khi áp khoảng ngày. Công bố độ phủ và nguồn. Tránh ghép giá Silver mới với feature Gold cũ. |
| A03 | P1 | ML · dự báo đệ quy | Lỗi xác nhận ở hàm suy luận | Dịch nhãn phiên mà giữ nguyên số bước LSTM | Lấy B17 cuối 16/12. Dựng Gold theo E4. Chạy future_series AAPL LSTM horizon=5 hai lần với đồng hồ 16 và 19/12 lúc 23 UTC. | E4. forecasting/sessions.py:805–848 và forecasting/multistep.py:278–297. | Ưu tiên từ chối khi thiếu phiên đã đóng. Tách ngày quan sát, ngày phát hành, bước và ngày đích. Giữ quy tắc cấm phát hành ngược. |
| A04 | P1 | Chất lượng nhà cung cấp | Sự cố dữ liệu xác nhận | Hai lần kiểm chất lượng liên tiếp thất bại | Đọc G11 và B18. Chọn bản 19/12 lúc 08:31 UTC, xem provider_agreement và đối chiếu lần trước. | E2, G11, B18. | Đối chiếu mẫu gốc theo sàn, currency, split và timestamp. Cách ly bản chưa đạt, hiển thị kết quả theo run. |
| A05 | P2 | Quote · độ mới | Điểm yếu kiến trúc | Cờ recent có thể che thiếu phiên | So B0 với B11, B6 và ngày chạy 19/12. | E1, services/market_service.py:456–459. | Tính độ trễ theo phiên kết thúc gần nhất và SLA nhập dữ liệu của từng sàn, kèm as_of. |
| A06 | P2 | API · thời gian | Rủi ro hợp đồng | Ngày cuối chỉ có hiệu lực từ nửa đêm | So B3 và B4 với start 2026-12-16. Thử B5, rồi đảo hai ngày như G15. | B3–B5, G15–G17, api/v1/endpoints/stocks.py:416–431 và services/market_service.py:343–349. | Tách ngày theo sàn với timestamp. Với ngày dùng khoảng đến trước ngày kế tiếp, báo 422 nếu thứ tự sai. |
| A07 | P2 | Lịch sử · biến động | Lỗi xác nhận theo nghĩa thay đổi phiên | Thiếu giá tham chiếu được hiển thị thành 0% | So B4 và B20 cùng kết thúc tại 16/12 23:59:59Z, bắt đầu lần lượt 16 và 15. | B4, B20. services/market_service.py:427–445. | Lấy thêm phiên trước ngoài khoảng hoặc trả null cùng lý do. Ghi rõ nếu là biến động trong khoảng. |
| A08 | P2 | Chỉ báo · tham số | Lỗi xác nhận ngoại tuyến | Miền tham số không hợp lệ gây 500 hoặc đảo dải giá | Dùng TestClient E7. Gọi /stocks/AAPL/indicators lần lượt với rsi_period=0, bb_window=-1, bb_std=-2 và bb_window=1. | E7. api/v1/endpoints/indicators.py:15–38, indicators/rsi.py:13 và indicators/bollinger.py:22. | Ràng buộc kỳ RSI dương, cửa sổ tương thích độ lệch mẫu, hệ số hợp lệ. Trả 422 trước phép tính. |
| A09 | P2 | Chỉ báo · schema | Lỗi xác nhận | RSI7 trả dưới tên rsi_14 | Gọi B1 và B2, tính lại hai RSI theo E3. | E3, B1, B2, services/indicator_service.py và api/v1/endpoints/indicators.py. | Trả giá trị cùng period rõ ràng, duy trì khóa cũ cho mặc định và chuyển đổi có phiên bản. |
| A10 | P2 | Market · router | Lỗi xác nhận với provider thay thế | Đường dẫn ngành rơi vào nhánh mã chỉ số | Gọi /market/indices/sectors trên TestClient E7, đếm hai lời gọi provider. | E7, api/v1/endpoints/market.py:38–47,72–79. | Đăng ký route tĩnh trước route tham số và kiểm schema phản hồi. |
| A11 | P2 | Market · bộ lọc | Lỗi xác nhận ở handler | lookback_days không thay đổi truy vấn chỉ số | Dùng E7 gọi /market/indices/DJI?lookback_days=1 rồi 365. | E7, api/v1/endpoints/market.py:38–47. | Triển khai cắt dữ liệu theo phiên hoặc bỏ tham số sau chuyển đổi. |
| A12 | P3 | Lịch sử · điều hướng | Cải tiến UX | Forward đặt lại khoảng và độ phân giải | Chọn MSFT, vào /market, chọn 1T và tuần. Back rồi Forward. | pages/MarketData.tsx:123–131, mẫu week/back/forward. | Lưu khoảng và độ phân giải hợp lệ trên URL. |
| A13 | P3 | Hiệu năng chỉ báo | Cần xác minh | Có một lần chờ quá giới hạn | Xem G4, B1 và phép đo ba lượt song song. Lặp trên bản sao với bộ nhớ đệm rỗng và đã nạp. | G4, B1, mục H. | Ghi thời gian từng tầng và hiển thị tiến trình, cho phép thử lại. |
| A14 | P2 | Dòng dữ liệu | Cần xác minh | Không truy ngược trọn chuỗi từ màn hình hệ thống | Mở /system, chọn AAPL, so Z0 với Z9 và G6. | E1, desktop8, Z0, Z9. | Liên kết run, phân vùng, checksum và input_version theo ngày. Giải thích dữ liệu cũ. |
| A15 | P4 | Đánh giá Global | Giới hạn của mẫu | Chưa có bằng chứng thắng baseline T+5 | So Z4, B10, Z5, Z6 và B15 theo horizon. | E5, desktop5. | Báo cỡ mẫu theo phiên, chân trời, mô hình và tập mã. Tiếp tục thu thập đúng thời điểm. |
| A16 | P4 | CI và tích hợp | Thiếu bao phủ | Một số ca phụ thuộc môi trường chưa chạy | Đọc tóm tắt pytest và .github/workflows/checks.yml, so với Node. | kiem-thu-tu-dong.md. | Tách CI fixture và kiểm tích hợp có dữ liệu mẫu. Thêm Node và ca A01–A11. |

## Chi tiết nghiệm thu

### A01 · Một mã có hai phiên “gần nhất”

P1 · Liên trang · dữ liệu · Lỗi xác nhận

- **Tái hiện.** Mở /screener ngày 18/12, gõ aapl, chọn Xem. Đối chiếu /analysis, /, B0, B1, G6 và B11. Lặp với FPT và MSFT.
- **Kỳ vọng.** Cùng mã và mốc dữ liệu ở các trang, hoặc giải thích rõ từng mốc trước khi so.
- **Ghi nhận.** AAPL 337,76 USD ngày 18/12 ở bộ lọc và tham chiếu dự báo, 326,57 USD ngày 16/12 ở quote và lịch sử. FPT và MSFT cũng lệch.
- **Nguyên nhân và giới hạn.** Đường đọc giá ưu tiên Gold đang phục vụ. Context và sổ phát hành mang mốc khác. Chế độ batch trả enabled=false. Chưa xác định nguyên nhân upstream.
- **Bằng chứng.** E1, G12, Z0, Z9. services/market_service.py:119–131,181–207,228–262. pages/StockScreener.tsx:53,211.
- **Ảnh hưởng.** Làm sai mốc so sánh thay đổi giá và dự báo ngay trong demo.
- **Đề xuất.** Dùng cùng mã phát hành và phiên sàn cho luồng liên trang. Nếu thiếu, hiện rõ ngày mỗi nguồn và ngừng so khác mốc.
- **Hồi quy.** Fixture 3 mã có hai phiên bản. Nhấn Xem, đổi trang và refresh. So symbol, session, currency, version, close ở API và DOM.

### A02 · Thu hẹp khoảng ngày lại được dữ liệu mới hơn

P1 · Lịch sử · chọn tầng · Lỗi xác nhận

- **Tái hiện.** Gọi Z3 rồi B6. Chỉ thay start từ 16 sang 17/12/2026, giữ end 19/12.
- **Kỳ vọng.** Với cùng chính sách đọc, các hàng giao nhau phải nhất quán. Trả rõ trạng thái nếu chưa có bản đồng bộ.
- **Ghi nhận.** Khoảng rộng có đúng 1 dòng Gold đến 16/12. Khoảng hẹp có 2 dòng Silver đến 18/12 và thiếu data_version.
- **Nguyên nhân và giới hạn.** Nhánh không ghim snapshot trả ngay tầng đầu tiên có dòng sau lọc. Chưa so độ phủ theo ngày kết thúc.
- **Bằng chứng.** E1, B6, Z3, Z7, Z12. services/market_service.py:228–262,343–349. lakehouse/gold.py:155–162,225–256.
- **Ảnh hưởng.** Người dùng có thể vẽ hai biểu đồ khác nguồn và mất hai phiên khi mở rộng khoảng.
- **Đề xuất.** Chọn phiên bản trước khi áp khoảng ngày. Công bố độ phủ và nguồn. Tránh ghép giá Silver mới với feature Gold cũ.
- **Hồi quy.** So giao của khoảng lồng nhau với Gold cũ, Silver mới, không có Gold và snapshot đã ghim.

### A03 · Dịch nhãn phiên mà giữ nguyên số bước LSTM

P1 · ML · dự báo đệ quy · Lỗi xác nhận ở hàm suy luận

- **Tái hiện.** Lấy B17 cuối 16/12. Dựng Gold theo E4. Chạy future_series AAPL LSTM horizon=5 hai lần với đồng hồ 16 và 19/12 lúc 23 UTC.
- **Kỳ vọng.** Bước 1 phải nối tiếp quan sát cuối. Khi dữ liệu trễ cần chặn, hoặc mô phỏng đủ phiên trung gian và công bố độ trễ.
- **Ghi nhận.** Cùng giá 328,1217022 dịch từ 17 sang 21/12. Điểm thứ 5 dịch 23 sang 28/12. Ngày 21 đổi giá dự báo từ 331,0989480 sang 328,1217022.
- **Nguyên nhân và giới hạn.** sessions dùng ngày hiện tại làm sàn lịch, multistep lấy ngay bước đầu trên frame cũ. Không có bước bù trong đoạn đã thử.
- **Bằng chứng.** E4. forecasting/sessions.py:805–848 và forecasting/multistep.py:278–297.
- **Ảnh hưởng.** Có thể gắn sai kỳ hạn cho dự báo từ dữ liệu trễ. Chưa xác nhận ảnh hưởng đến bản đã phát hành hoặc Global.
- **Đề xuất.** Ưu tiên từ chối khi thiếu phiên đã đóng. Tách ngày quan sát, ngày phát hành, bước và ngày đích. Giữ quy tắc cấm phát hành ngược.
- **Hồi quy.** Cố định đồng hồ trước và sau mở cửa, cuối tuần, Giáng sinh. Kiểm bước từ mốc dữ liệu, cả nhánh từ chối và không ghi sổ.

### A04 · Hai lần kiểm chất lượng liên tiếp thất bại

P1 · Chất lượng nhà cung cấp · Sự cố dữ liệu xác nhận

- **Tái hiện.** Đọc G11 và B18. Chọn bản 19/12 lúc 08:31 UTC, xem provider_agreement và đối chiếu lần trước.
- **Kỳ vọng.** Mã đem công bố có kết quả đối chiếu đạt hoặc được cô lập có giải thích.
- **Ghi nhận.** PARA lệch 10 phiên. HNG và IDC chưa xác minh. Có 2 lỗi nguồn. Lần 06:21 cũng failed.
- **Nguyên nhân và giới hạn.** Chưa biết nguồn đúng, nguyên nhân khác giá hay chính sách cách ly của đúng phiên bản đang xem. Không suy ra A01 do A04.
- **Bằng chứng.** E2, G11, B18.
- **Ảnh hưởng.** Chưa thể bảo vệ tuyên bố dữ liệu đã qua mọi bước kiểm.
- **Đề xuất.** Đối chiếu mẫu gốc theo sàn, currency, split và timestamp. Cách ly bản chưa đạt, hiển thị kết quả theo run.
- **Hồi quy.** Thử một mã lệch, hai mã lỗi nguồn và mã tốt cùng lô. Xác nhận chỉ bản đủ điều kiện được phát hành, đường đọc vẫn truy được bản trước.

### A05 · Cờ recent có thể che thiếu phiên

P2 · Quote · độ mới · Điểm yếu kiến trúc

- **Tái hiện.** So B0 với B11, B6 và ngày chạy 19/12.
- **Kỳ vọng.** Cảnh báo thiếu hai phiên đã đóng nếu nguồn khác có chúng.
- **Ghi nhận.** Quote 16/12 vẫn thuộc nhóm recent.
- **Nguyên nhân và giới hạn.** Ngưỡng stale lớn hơn 10 ngày lịch, bỏ qua số phiên sàn còn thiếu.
- **Bằng chứng.** E1, services/market_service.py:456–459.
- **Ảnh hưởng.** Dễ trình bày giá cũ như dữ liệu vừa cập nhật.
- **Đề xuất.** Tính độ trễ theo phiên kết thúc gần nhất và SLA nhập dữ liệu của từng sàn, kèm as_of.
- **Hồi quy.** Ngày lễ, cuối tuần, trước đóng cửa và thiếu 1, 2, 10 phiên.

### A06 · Ngày cuối chỉ có hiệu lực từ nửa đêm

P2 · API · thời gian · Rủi ro hợp đồng

- **Tái hiện.** So B3 và B4 với start 2026-12-16. Thử B5, rồi đảo hai ngày như G15.
- **Kỳ vọng.** Nếu bộ lọc theo ngày sàn, chọn cùng ngày trả phiên đó. Phân biệt thứ tự sai và không có phiên.
- **Ghi nhận.** B3 404. B4 thêm T23:59:59Z trả 1. B5 14–16 trả đến 15. Đảo ngày 404 như cuối tuần.
- **Nguyên nhân và giới hạn.** Đầu vào datetime, so sánh <= end. Chuỗi ngày thành 00:00, trước thanh 14:30 UTC. Hành vi với datetime chính xác có thể đúng thiết kế.
- **Bằng chứng.** B3–B5, G15–G17, api/v1/endpoints/stocks.py:416–431 và services/market_service.py:343–349.
- **Ảnh hưởng.** Dễ bỏ sót ngày cuối và nhầm thiếu dữ liệu. Chưa kết luận UI luôn gửi ngày trần.
- **Đề xuất.** Tách ngày theo sàn với timestamp. Với ngày dùng khoảng đến trước ngày kế tiếp, báo 422 nếu thứ tự sai.
- **Hồi quy.** Cùng ngày, giao DST, ngày nghỉ, UTC và châu Á, end có giờ, start > end.

### A07 · Thiếu giá tham chiếu được hiển thị thành 0%

P2 · Lịch sử · biến động · Lỗi xác nhận theo nghĩa thay đổi phiên

- **Tái hiện.** So B4 và B20 cùng kết thúc tại 16/12 23:59:59Z, bắt đầu lần lượt 16 và 15.
- **Kỳ vọng.** Nếu là thay đổi phiên, cùng ngày cuối có cùng phần trăm hoặc null khi thiếu tham chiếu.
- **Ghi nhận.** Một dòng cho 0%, hai dòng cho xấp xỉ −0,33874%.
- **Nguyên nhân và giới hạn.** Dùng chính close cuối làm prev_close khi chỉ có một hàng.
- **Bằng chứng.** B4, B20. services/market_service.py:427–445.
- **Ảnh hưởng.** Người đọc nhầm thiếu tham chiếu với đứng giá.
- **Đề xuất.** Lấy thêm phiên trước ngoài khoảng hoặc trả null cùng lý do. Ghi rõ nếu là biến động trong khoảng.
- **Hồi quy.** Một dòng đầu niêm yết, một dòng có phiên trước, hai phiên bằng nhau và giá tham chiếu bằng 0.

### A08 · Miền tham số không hợp lệ gây 500 hoặc đảo dải giá

P2 · Chỉ báo · tham số · Lỗi xác nhận ngoại tuyến

- **Tái hiện.** Dùng TestClient E7. Gọi /stocks/AAPL/indicators lần lượt với rsi_period=0, bb_window=-1, bb_std=-2 và bb_window=1.
- **Kỳ vọng.** Từ chối cấu hình vô nghĩa có thông báo, luôn giữ lower ≤ middle ≤ upper khi có số.
- **Ghi nhận.** 500, 500, 200 với lower 364,876 lớn hơn upper 328,437, rồi 200 với hai dải null. Health sau đó 200.
- **Nguyên nhân và giới hạn.** Handler chuyển tham số ngoài miền vào phép tính chu kỳ và độ lệch.
- **Bằng chứng.** E7. api/v1/endpoints/indicators.py:15–38, indicators/rsi.py:13 và indicators/bollinger.py:22.
- **Ảnh hưởng.** API và biểu đồ phụ thuộc có thể lỗi hoặc diễn giải ngược dải.
- **Đề xuất.** Ràng buộc kỳ RSI dương, cửa sổ tương thích độ lệch mẫu, hệ số hợp lệ. Trả 422 trước phép tính.
- **Hồi quy.** Kiểm 0, −1, 1, 2, mặc định và thiếu đủ cửa sổ. Kiểm thứ tự dải.

### A09 · RSI7 trả dưới tên rsi_14

P2 · Chỉ báo · schema · Lỗi xác nhận

- **Tái hiện.** Gọi B1 và B2, tính lại hai RSI theo E3.
- **Kỳ vọng.** Tên trường hoặc metadata mô tả đúng chu kỳ.
- **Ghi nhận.** Khóa rsi_14 giảm từ 32,40879 sang 19,54913, số thứ hai khớp RSI7.
- **Nguyên nhân và giới hạn.** Đổi kỳ tính nhưng khóa đầu ra cố định.
- **Bằng chứng.** E3, B1, B2, services/indicator_service.py và api/v1/endpoints/indicators.py.
- **Ảnh hưởng.** Client hoặc Agent có thể gọi sai tên chỉ báo.
- **Đề xuất.** Trả giá trị cùng period rõ ràng, duy trì khóa cũ cho mặc định và chuyển đổi có phiên bản.
- **Hồi quy.** Kỳ 7, 14, 21. Kiểm cả latest, series, chú giải và tên Agent sử dụng.

### A10 · Đường dẫn ngành rơi vào nhánh mã chỉ số

P2 · Market · router · Lỗi xác nhận với provider thay thế

- **Tái hiện.** Gọi /market/indices/sectors trên TestClient E7, đếm hai lời gọi provider.
- **Kỳ vọng.** Gọi get_sector_performance một lần.
- **Ghi nhận.** get_index_data nhận SECTORS. Số lần gọi phương thức ngành bằng 0.
- **Nguyên nhân và giới hạn.** Route động khai báo trước route tĩnh.
- **Bằng chứng.** E7, api/v1/endpoints/market.py:38–47,72–79.
- **Ảnh hưởng.** Người dùng API ngành có thể nhận dữ liệu sai kiểu hoặc lỗi phụ thuộc provider.
- **Đề xuất.** Đăng ký route tĩnh trước route tham số và kiểm schema phản hồi.
- **Hồi quy.** Đối chiếu đường tĩnh, DJI, summary và breadth trên cùng router.

### A11 · lookback_days không thay đổi truy vấn chỉ số

P2 · Market · bộ lọc · Lỗi xác nhận ở handler

- **Tái hiện.** Dùng E7 gọi /market/indices/DJI?lookback_days=1 rồi 365.
- **Kỳ vọng.** Số ngày thay đổi phép lấy hoặc giới hạn dữ liệu, hoặc không quảng bá tham số.
- **Ghi nhận.** Cùng get_index_data với đối số DJI, trả thẳng kết quả thử.
- **Nguyên nhân và giới hạn.** Handler nhận tham số nhưng không áp dụng.
- **Bằng chứng.** E7, api/v1/endpoints/market.py:38–47.
- **Ảnh hưởng.** So các khoảng ngày có thể không có tác dụng.
- **Đề xuất.** Triển khai cắt dữ liệu theo phiên hoặc bỏ tham số sau chuyển đổi.
- **Hồi quy.** Dùng 365 mốc phân biệt và kiểm số hàng, ngày đầu, ngày cuối cho hai khoảng.

### A12 · Forward đặt lại khoảng và độ phân giải

P3 · Lịch sử · điều hướng · Cải tiến UX

- **Tái hiện.** Chọn MSFT, vào /market, chọn 1T và tuần. Back rồi Forward.
- **Kỳ vọng.** Khôi phục lựa chọn khi quay lại hoặc cho biết đã đặt lại.
- **Ghi nhận.** Mã MSFT còn, 22 phiên trở về 253, 1N và ngày.
- **Nguyên nhân và giới hạn.** Trạng thái bộ lọc cục bộ được khởi tạo lại khi trang gắn lại.
- **Bằng chứng.** pages/MarketData.tsx:123–131, mẫu week/back/forward.
- **Ảnh hưởng.** Mất bối cảnh khi trình bày.
- **Đề xuất.** Lưu khoảng và độ phân giải hợp lệ trên URL.
- **Hồi quy.** Back, Forward, tải lại, chuyển mã và hai tab.

### A13 · Có một lần chờ quá giới hạn

P3 · Hiệu năng chỉ báo · Cần xác minh

- **Tái hiện.** Xem G4, B1 và phép đo ba lượt song song. Lặp trên bản sao với bộ nhớ đệm rỗng và đã nạp.
- **Kỳ vọng.** Truy vấn hoàn thành trong ngân sách thời gian demo.
- **Ghi nhận.** G4 quá 25 s, B1 55,9 ms. Không tái hiện ổn định.
- **Nguyên nhân và giới hạn.** Chưa định vị ở máy khách, đọc kho hay tính toán.
- **Bằng chứng.** G4, B1, mục H.
- **Ảnh hưởng.** Trang có thể chờ lâu trong buổi demo.
- **Đề xuất.** Ghi thời gian từng tầng và hiển thị tiến trình, cho phép thử lại.
- **Hồi quy.** Đo riêng thời gian đọc, tính, truyền và kết xuất ở hai trạng thái cache.

### A14 · Không truy ngược trọn chuỗi từ màn hình hệ thống

P2 · Dòng dữ liệu · Cần xác minh

- **Tái hiện.** Mở /system, chọn AAPL, so Z0 với Z9 và G6.
- **Kỳ vọng.** Truy được phiên nguồn qua các tầng hoặc có lý do bản cũ thiếu liên kết.
- **Ghi nhận.** Gold có phiên bản, Bronze và Silver báo chưa liên kết lịch sử, không tìm thấy phiên 18/12 ở Z9.
- **Nguyên nhân và giới hạn.** Chưa xác định do dữ liệu kế thừa, con trỏ khác hay hạn chế hiển thị. Status bị chặn trong trình duyệt.
- **Bằng chứng.** E1, desktop8, Z0, Z9.
- **Ảnh hưởng.** Khó chứng minh nguồn gốc dự báo trước hội đồng.
- **Đề xuất.** Liên kết run, phân vùng, checksum và input_version theo ngày. Giải thích dữ liệu cũ.
- **Hồi quy.** Truy một bản công bố và một bản kế thừa, đối chiếu từng mốc với manifest.

### A15 · Chưa có bằng chứng thắng baseline T+5

P4 · Đánh giá Global · Giới hạn của mẫu

- **Tái hiện.** So Z4, B10, Z5, Z6 và B15 theo horizon.
- **Kỳ vọng.** Chỉ công bố kết luận trên các cặp dự báo và giá thật đủ điều kiện.
- **Ghi nhận.** T+5 chưa có cặp đã chấm. T+1 mới 3 ngày và MAE cao hơn baseline.
- **Nguyên nhân và giới hạn.** Mẫu kiểm chứng theo thời điểm còn ngắn. Chưa phân tách mọi lý do chưa chấm.
- **Bằng chứng.** E5, desktop5.
- **Ảnh hưởng.** Tuyên bố chính xác vượt trội sẽ thiếu cơ sở.
- **Đề xuất.** Báo cỡ mẫu theo phiên, chân trời, mô hình và tập mã. Tiếp tục thu thập đúng thời điểm.
- **Hồi quy.** Kiểm loại backfill, đếm duy nhất theo khóa và bắt buộc so baseline trên cùng mẫu.

### A16 · Một số ca phụ thuộc môi trường chưa chạy

P4 · CI và tích hợp · Thiếu bao phủ

- **Tái hiện.** Đọc tóm tắt pytest và .github/workflows/checks.yml, so với Node.
- **Kỳ vọng.** CI tái hiện được các luồng quan trọng bằng fixture và kiểm tích hợp riêng.
- **Ghi nhận.** 9 skip, 4 ngoài phạm vi. 13 ca Node chạy riêng. Chưa thấy lệnh chạy chúng trong workflow đã đọc.
- **Nguyên nhân và giới hạn.** Bản sao cách ly không có DB và kho đầy đủ.
- **Bằng chứng.** kiem-thu-tu-dong.md.
- **Ảnh hưởng.** Kết quả xanh có thể bỏ sót hồi quy xuyên trang.
- **Đề xuất.** Tách CI fixture và kiểm tích hợp có dữ liệu mẫu. Thêm Node và ca A01–A11.
- **Hồi quy.** Kiểm báo cáo từng job, theo dõi số skip cùng lý do và xác minh bản build.
