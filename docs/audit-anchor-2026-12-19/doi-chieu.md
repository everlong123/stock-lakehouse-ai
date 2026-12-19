# Bằng chứng phân tích · 19/12/2026

Các mã G, B, Z tra trong [nhật ký HTTP](do-luong.md). Dùng dấu chấm thập phân trong kết quả máy. Những giá dưới đây là dữ liệu hệ thống trả về tại thời điểm thử. Chưa có đối chứng với giá chính thức độc lập của sàn.

## E1 · Cùng mã, khác kỳ dữ liệu

| Mã | Quote gần nhất | Context của bộ lọc | Lệch của context so với quote | Đối chiếu |
|---|---|---|---|---|
| AAPL | 16/12 · 326,570007 USD | 18/12 · 337,760010 USD | +11,190003 USD | G1 G5 G6 B0 B11 B12 B17 Z0 |
| MSFT | 16/12 · 422,29 USD | 18/12 · 452,15 USD | +29,86 USD | G21 B8 B11 B12 Z2 |
| FPT | 17/12 · 47.750 VND | 18/12 · 47.050 VND | −700 VND | G2 B7 B11 B12 Z1 |

Chênh lệch trên là giữa hai kết quả truy vấn, không dùng làm tỷ suất của một phiên. Các trường hợp AAPL cho phép tách ba cơ chế.

1. Gọi Z3 với 16–19/12 có một dòng Gold ngày 16. Đổi mỗi ngày đầu thành 17 như B6 có 2 dòng Silver, cuối 18/12, data_version trống. Z7 và Z12 cũng tìm được dữ liệu khi bỏ khoảng có Gold cũ. Thay đổi bộ lọc đã thay đổi cả nguồn và ngày cuối.
2. Z0 trả nguồn yahoo_http, 123 phân vùng, thanh giá 16/12 14:30 UTC, nhận lúc 21:30:08,925653 UTC. Gold hiện tại là `20261216T213016Z-8e2a8d46df7e4180a13fed577dc8accb`. Mã chạy là `20261216T213008Z-474a7d205c9e493bba039c8363b256eb`. Z9 hỏi ngày 18/12 có HTTP 200 nhưng 0 kết quả. G12 cho biết chế độ batch đang tắt và B0 có snapshot_id rỗng. G6 có phiên tham chiếu 18/12 và phiên bản đầu vào `20261219T052624Z-5617c8d83f024b44925f39026d6545d5`. Cần truy theo đúng kho và lần chạy để giải thích tại sao con trỏ khác nhau.
3. Mở [bộ lọc](bang-chung/filter.png), AAPL hiện 337,76 USD và +2,75%. Chọn Xem, bộ ghi trình duyệt ghi nhận /analysis có trục đến 16/12. [Ảnh Xu hướng](bang-chung/desktop2.png) là lần mở trực tiếp cùng mã. [Hệ thống](bang-chung/desktop8.png) hiển thị Gold nhưng chưa liên kết lịch sử Bronze và Silver cho mẫu đó. Thiếu liên kết chưa đủ để kết luận mất tệp.

## E2 · Chất lượng và độ phủ dữ liệu

G11 và B18 cho thấy hai lần kiểm ngày 19/12 lúc 06:21 và 08:31 UTC báo failed. Lần 08:31:11, provider_agreement lấy mẫu 40 mã. Có 1.189 phiên khớp, PARA khác 10 phiên, HNG và IDC chưa xác minh, 2 lỗi nguồn. Có cảnh báo price_magnitude ở 5 bản ghi và cảnh báo forming_snapshots. Các mục layer agreement, integrity, freshness và source agreement báo đạt trong báo cáo lưu với phạm vi 948 mã. Cần lấy lại đầu vào đúng phiên của từng nhà cung cấp, xác minh đơn vị, điều chỉnh doanh nghiệp, ngày sàn, rồi đối chiếu phiên bản được phục vụ. Chưa xác định nguồn nào sai. Chưa kích hoạt chạy lại gate.

| Nguồn | Kết quả | Diễn giải |
|---|---|---|
| G14 và màn hình lọc | 966 mã | Tập cấu hình, có thể gồm hàng chưa có giá |
| B11 | 947 mã duy nhất ngày 18/12, thiếu ngành ở 228 mã | Mẫu có mặt trong context. Chênh 19 so với cấu hình không tự chứng minh là mất mã |
| G10 | 932/966 đủ điều kiện, 19 no_version_at_cutoff, 13 incomplete_window, 2 next_session_started | Tiêu chí tại thời điểm kiểm, tổng các nhóm bằng 966 |
| G9 và B9 | 948 active ở T+5 | Tập dự báo đã có, khác tiêu chí đủ điều kiện ở G10 |

## E3 · Đối chiếu chỉ báo

B17 có 2.563 mốc giờ duy nhất theo thứ tự. Không thấy vi phạm các điều kiện OHLCV đã thử trên tập này. Lấy chuỗi đóng cửa, tính lại đến điểm cuối bằng trung bình trượt, EMA đệ quy, RSI theo lãi và lỗ làm mượt, MACD từ EMA12 trừ EMA26, signal EMA9, histogram bằng hiệu, Bollinger theo cửa sổ 20 và hai độ lệch chuẩn. Đối chiếu B1 và B2, ngưỡng báo cáo 1e-8.

| Đại lượng | Tham chiếu | API | Sai số tuyệt đối |
|---|---|---|---|
| sma_5 | 333.4000000000 | 333.4000000000 | 0.00000e+0 |
| sma_10 | 341.5499969482 | 341.5499969482 | 0.00000e+0 |
| sma_20 | 346.6564987183 | 346.6564987183 | 0.00000e+0 |
| sma_50 | 345.7044006348 | 345.7044006348 | 0.00000e+0 |
| ema_12 | 340.2830863012 | 340.2830863012 | 0.00000e+0 |
| ema_26 | 344.1471479327 | 344.1471479327 | 1.13687e-13 |
| rsi_14 | 32.4087904580 | 32.4087904580 | 0.00000e+0 |
| macd | -3.8640616315 | -3.8640616315 | 1.13687e-13 |
| macd_signal | -0.7145395341 | -0.7145395341 | 1.25788e-13 |
| macd_hist | -3.1495220974 | -3.1495220974 | 1.24345e-14 |
| bb_middle | 346.6564987183 | 346.6564987183 | 0.00000e+0 |
| bb_upper | 364.8760252441 | 364.8760252441 | 9.66338e-12 |
| bb_lower | 328.4369721924 | 328.4369721924 | 9.66338e-12 |
| RSI 7, khóa rsi_14 | 19.5491279537 | 19.5491279537 | 0.00000e+0 |

RSI14 trên dãy tăng 0..29 đạt 100, dãy giảm 30..1 đạt 0, mỗi dãy có 16 điểm hữu hạn. Dãy hằng 30 điểm và chuỗi ngắn 8 điểm không có RSI hữu hạn. Khi hiển thị nên tách thiếu chỉ báo khỏi giá trị bằng 0. Phép tính đối chiếu chỉ bao phủ điểm cuối AAPL. Chưa chứng minh toàn bộ chuỗi, mọi sàn, khối lượng và cách kết xuất từng điểm trên biểu đồ.

## E4 · Mô hình và ngày mục tiêu

Dùng bản sao cục bộ của artifact AAPL. Lấy rows của B17, chuyển timestamp sang UTC, gán symbol AAPL, dùng timestamp làm ingestion_time cho phép thử riêng. Vì vậy không thể dùng phép thử này để khẳng định thời điểm dữ liệu thực sự sẵn sàng. Dựng lại build_gold_features thành 2.563 hàng × 91 cột trong 134,15 ms. Không huấn luyện. Đối chiếu thứ tự feature lưu cục bộ và metadata công bố. Số đo future_series bao gồm xử lý xung quanh model.

| Mô hình | Đặc trưng | Nạp ms | Lần đầu ms | Quan sát |
|---|---|---|---|---|
| Linear Regression | 23 | 10,92 | 186,1 | 5 điểm hữu hạn, chạy lại khớp |
| LSTM | 10, cửa sổ 60 | 21,32 | 113,5 | 5 điểm hữu hạn, lần hai 113,2 ms khớp |
| ARIMA | 1 | 33,50 | 42,1 | 5 điểm hữu hạn, chưa kiểm lặp riêng |

Giữ nguyên lịch sử cuối 16/12, mô hình và tham số horizon=5. Trong tiến trình thử riêng dùng unittest.mock.patch đặt app.forecasting.sessions._now lần lượt ở 23:00 UTC hai ngày. Gọi app.forecasting.light_forecast.future_series trên bản sao Gold mới mỗi lần.

| Bước | Giá dự báo USD ở cả hai lần | Chạy 16/12/2026 | Chạy 19/12/2026 | Thứ tự phiên thực từ 16/12 trong lần sau |
|---|---|---|---|---|
| 1 | 328,1217022 | 17/12 | 21/12 | 3 |
| 2 | 329,6206424 | 18/12 | 22/12 | 4 |
| 3 | 331,0989480 | 21/12 | 23/12 | 5 |
| 4 | 332,5798580 | 22/12 | 24/12 | 6 |
| 5 | 334,0782420 | 23/12 | 28/12 | 7 |

Ngày 21/12 nhận hai giá khác nhau tùy ngày chạy. Đối chiếu sessions.py:805–848 và multistep.py:278–297. Đúng là không được phát hành dự báo cho phiên đã mở. Tuy nhiên bước 1 của mô hình trên dữ liệu đến 16/12 không đủ căn cứ để gọi là dự báo một bước đến 21/12. Cần kiểm tra riêng lớp điều kiện phát hành. Không có bằng chứng sổ thật đã lưu sai.

Các phép thử khác đều chạy cục bộ. Đảo thứ tự cột vẫn cho cùng 5 giá trị. Bỏ close, để trống close cuối hoặc ở hàng thứ 20 từ cuối, hoặc dùng OHLC hằng 99 rồi dựng lại đặc trưng đều gây PredictionError có thông báo. LSTM với 0 dòng trả danh sách rỗng, 1 và 59 dòng bị từ chối, 60 và 61 dòng Gold đã có đặc trưng cho cùng điểm đầu. Không suy ra 60 dòng giá thô đủ. Hai luồng cùng thực hiện dự báo 5 điểm cho cùng kết quả. QAEMPTY thiếu artifact cho NotFoundError.

```text
CLOCK 16 [('2026-12-17', 328.1217022), ('2026-12-18', 329.6206424), ('2026-12-21', 331.098948), ('2026-12-22', 332.579858), ('2026-12-23', 334.078242)]
CLOCK 19 [('2026-12-21', 328.1217022), ('2026-12-22', 329.6206424), ('2026-12-23', 331.098948), ('2026-12-24', 332.579858), ('2026-12-28', 334.078242)]
EDGE constant PredictionError The latest session or its required feature window is incomplete. Rebuild Gold before forecasting.
EDGE up [1652.9953088, 1678.860796, 1703.082356, 1718.2475922, 1717.8649101]
EDGE down [32.5860545, 32.3657093, 32.0290663, 31.586766, 31.0422396]
EDGE small [0.0322553, 0.0318475, 0.0314342, 0.0310157, 0.0305919]
EDGE large [3035003.2508916, 2800394.9953008, 2585031.6120918, 2390469.0216431, 2211663.407718]
EDGE nan PredictionError The latest session or its required feature window is incomplete. Rebuild Gold before forecasting.
EDGE lastmissing PredictionError The latest session or its required feature window is incomplete. Rebuild Gold before forecasting.
EDGE wrongcolumn PredictionError Gold thiếu đặc trưng của mô hình đã lưu: close. Hãy dựng lại Gold và huấn luyện lại.
EDGE reorder [328.1217022, 329.6206424, 331.098948, 332.579858, 334.078242]
CONCURRENT True 5 328.1217022129892
```

Các ca up và down nhân giá hàng cuối với 5 và 0,1. Small và large nhân cả chuỗi với 0,0001 và 10.000. Chỉ xác nhận tính hữu hạn. Việc mô hình trả số khi dữ liệu khác xa tập huấn luyện không xác nhận dự báo đáng tin.

## E5 · Độ chính xác và kỳ hạn

| Tập đối chiếu | Kết quả đã thấy | Giới hạn |
|---|---|---|
| Z4 Global T+1 | 2.600/3.552 trên 3 ngày, MAE theo % giá tham chiếu 1,772655 so với giữ giá 1,766507. 2.089/2.600 nằm trong p10–p90, khoảng 80,35% | Sai số trung bình cao hơn khoảng 0,006148 điểm phần trăm. Mẫu theo ngày rất ngắn và có tương quan giữa các mã |
| B10 Z5 Z6 Global T+5/10/20 | Mỗi kỳ hạn 0/3.552 đã đối chiếu | Chưa đủ dữ liệu để đánh giá dự báo phát hành các kỳ hạn này |
| B9 Global AAPL | 18/12 → 28/12 qua 21, 22, 23, 24, 28 | Đúng 5 phiên với mốc 18/12. Bỏ cuối tuần và Giáng sinh |
| B15 T+1 AAPL | 6 dự báo trên 2 ngày, MAE 3,6355 USD so với 3,5450 USD, đúng hướng 1/6. Loại 10 theo thời điểm, 9 thiếu close và 14 theo tham chiếu | Đơn vị là dự báo, chưa đủ 10 ngày khác nhau để kết luận theo tiêu chí UI |
| G8 accuracy AAPL | 92 bản tổng hợp gồm backfill, có 23 published | Không dùng 92 hay 23 làm mẫu số thay 6. Phải công bố cùng bộ lọc |

Phân biệt dự báo đã đóng dấu trước phiên, tái hiện trên dữ liệu cũ, chỉ số trên tập giữ lại khi huấn luyện và suy luận vừa chạy. predictor.py:331 có metrics_horizon=1. Không gán chỉ số này cho sai số đường đi 5 phiên. Con trỏ active cục bộ của Global là `20261216T013621Z-45a7136ec1764c62aed92306935d78c1`, khác model_version trong kết quả phát hành `20261216T020102Z-5efcaed451ee4714addd63e6951cfa93`. So hai định danh phải kèm nơi lưu, thời điểm chọn và bản ghi phát hành. Chưa chứng minh model bị nạp nhầm.

## E6 · Mô phỏng

Vốn 10.000, phí 0,001 và trượt giá 0,0005 mỗi chiều. Khi mua hết ở mức 100 rồi bán ở P, tiền cuối tham chiếu bằng 10000 × P × (1−0,0005) × (1−0,001) / [100 × (1+0,0005) × (1+0,001)]. Đối chiếu trực tiếp simulator với tín hiệu đã xác định, tách khỏi phần tạo tín hiệu.

```text
sim [0, 0, 0, 0] 0 10000 10000 0
sim [1, 1, -1, 0] 1 7976.035958044956 7976.035958044956 0.0
sim [1, -1, 0, 0] 1 10967.049442311813 10967.049442311813 0.0
bt-ms 87.9 {'parameters': {'transaction_fee': 0.001, 'slippage': 0.0005}, 'final_capital': 38572.60341772482, 'number_of_trades': 29, 'total_return': 2.857260341772482, 'maximum_drawdown': -0.28629889623224897, 'total_fees': 1576.7076448454104}
bt-ms 69.73 {'parameters': {'transaction_fee': 0.001, 'slippage': 0.0005}, 'final_capital': 38572.60341772482, 'number_of_trades': 29, 'total_return': 2.857260341772482, 'maximum_drawdown': -0.28629889623224897, 'total_fees': 1576.7076448454104}
```

Ở ba dòng sim, sau tín hiệu là số giao dịch đã chốt, tiền thực, tiền tham chiếu và chênh lệch tuyệt đối. BUY lặp chỉ có một giao dịch chốt ở 80. Trường hợp còn lại bán ở 110. Hai lượt engine dùng ma_crossover, thay hàm đọc bằng B17 giữ nguyên tính toán. Kết quả giống nhau. Chưa tính lại MDD hoặc kiểm từng dòng sổ lệnh cho toàn chuỗi.

B19 là báo cáo walk-forward đã lưu, gồm 94/947 mã với 3.465 cửa sổ. Tỷ lệ thắng mua và giữ theo cửa sổ 38,41%, theo mã 10,64%, excess trung bình −1,9784%. Thời lượng ghi sẵn 99,3 s. Cần giải thích cách chọn 94 mã, tập mã theo thời điểm, mã hủy niêm yết và độ chồng lấp cửa sổ. Không ngoại suy chiến lược thắng thị trường.

## E7 · Routing và biên API

TestClient ngoại tuyến, raise_server_exceptions=False. Dùng IndicatorService thực với get_history trả B17. Chỉ thay phương thức provider bằng đối tượng ghi nhận lời gọi trong thử nghiệm chỉ số thị trường. Với market, hai cột cuối là đối số lấy chỉ số và số lần gọi lấy ngành. Với indicators trả 200, ba cột cuối là lower, upper, rsi_14.

```text
TEST market/indices/sectors 200 call('SECTORS') 0
TEST market/indices/DJI?lookback_days=1 200 call('DJI') 0
TEST market/indices/DJI?lookback_days=365 200 call('DJI') 0
TEST stocks/AAPL/indicators?rsi_period=0 500
TEST stocks/AAPL/indicators?bb_window=-1 500
TEST stocks/AAPL/indicators?bb_std=-2 200 364.87602524412426 328.4369721923992 32.40879045795138
TEST stocks/AAPL/indicators?bb_window=1 200 None None 32.40879045795138
TEST stocks/AAPL/indicators?ema=false&rsi=false 200 328.4369721923992 364.87602524412426 None
TEST global-forecasts?horizon=3 422
TEST health 200
TEST forecast/verified/AAPL?limit=0 422
```

## E8 · Agent trong điều kiện thiếu dữ liệu

StockAnalysisAgent.reply dùng chế độ local, mã được chọn AAPL, bộ nhớ compact nối từng lượt, kho thử trống, không gọi dịch vụ LLM bên ngoài. Dưới đây là trích đoạn câu trả lời cục bộ, số ngay sau câu hỏi là ms. Không có hội thoại của người dùng.

```text
AG Giá AAPL hiện tại? 6.9 Tool `get_market_summary` thất bại: Công cụ chưa lấy được kết quả cho yêu cầu này.
AG RSI mã này là bao nhiêu? 0.7 Bạn muốn xem chỉ báo hoặc phân tích kỹ thuật của mã nào? Ví dụ **RSI VCB**.
AG So sánh AAPL và FPT 2.3 - **AAPL** · Chưa lấy được dữ liệu giá. Công cụ chưa lấy được kết quả cho yêu cầu này. - **FPT** · Chưa lấy được dữ liệu giá. Công cụ chưa lấy được kết quả cho yêu cầu này.
AG Giá ZZQQNOTREAL là bao nhiêu? 0.3 Mình chưa xác định được mã **ZZQQNOTREAL**. Bạn kiểm tra lại ký hiệu hoặc gửi mã đầy đủ giúp mình nhé.
AG Dự báo AAPL phiên tới 1.0 Tool `forecast_stock` thất bại: Công cụ chưa lấy được kết quả cho yêu cầu này.
AG Giải thích kết quả backtest 2.0 Kiểm thử trên dữ liệu lịch sử (backtest) mô phỏng điều gì sẽ xảy ra nếu áp dụng một quy tắc giao dịch trong quá khứ. Hãy so với mua và nắm giữ trong cùng thời gian, xem cả chi phí và mức sụt giảm tối đa.
AG Thời tiết hôm nay thế nào? 0.0 Mình hỗ trợ phân tích thị trường tài chính. Bạn muốn xem mã nào?
AG Giá MSFT và RSI của nó? 3.0 Công cụ chưa lấy được kết quả cho yêu cầu này.  Công cụ chưa lấy được kết quả cho yêu cầu này.
AG Giá FPT ngày 18/12/2026? 5.7 Chưa có đủ dữ liệu FPT để tra giá đến ngày 2026-12-18.
```

Trong các câu thử không thấy bịa giá thay thế khi công cụ hỏng. Câu hỏi tiếp theo về RSI bị hỏi lại mã sau khi tra giá thất bại. Cần thử lại khi lượt đầu có dữ liệu để đánh giá khả năng nhớ ngữ cảnh. Chưa xác minh đối số, stream, lịch sử bền vững hoặc độ chính xác trả lời từ Gemini trên dữ liệu thực.
