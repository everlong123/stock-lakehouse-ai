# Nhật ký quan sát · 19/12/2026

## API cục bộ

GET qua loopback đến FastAPI cổng 8000. Thêm `/api/v1/` trước đường dẫn. Mỗi hàng là một quan sát. Không suy ra SLA, p95, tính đúng giá hay khả năng chịu tải từ HTTP 200. Mã G, B, Z đánh số từ 0 theo ba đợt. Mốc thời gian đo phía client theo ms. Dấu — nghĩa là không có số đo.

| ID | Đường dẫn | HTTP hoặc lỗi | ms | Byte |
|---|---|---|---|---|
| G0 | `health` | 200 | 6.9 | 69 |
| G1 | `stocks/aapl/latest` | 200 | 77.7 | 572 |
| G2 | `stocks/FPT/latest` | 200 | 73.4 | 498 |
| G3 | `stocks/AAPL?start=2026-12-01&end=2026-12-18` | 200 | 82.5 | 3492 |
| G4 | `stocks/AAPL/indicators` | TimeoutError | 25001 | — |
| G5 | `dashboard/AAPL` | 200 | 1288.7 | 589525 |
| G6 | `forecast/published/AAPL` | 200 | 14.3 | 2783 |
| G7 | `forecast/verified/AAPL?limit=10` | 200 | 420.5 | 6498 |
| G8 | `forecast/accuracy/AAPL` | 200 | 100.6 | 40592 |
| G9 | `global-forecasts?limit=3` | 200 | 150.3 | 2023 |
| G10 | `global-forecasts/status` | 200 | 108.7 | 208 |
| G11 | `quality/gate` | 200 | 584.7 | 4513 |
| G12 | `quality/batches?limit=1` | 200 | 26.3 | 68 |
| G13 | `backtests/limits` | 200 | 2.7 | 1427 |
| G14 | `stocks/symbols` | 200 | 3.1 | 6886 |
| G15 | `stocks/AAPL?start=2026-12-17&end=2026-12-01` | 404 | 162.4 | 335 |
| G16 | `stocks/AAPL?start=2026-12-12&end=2026-12-13` | 404 | 51.1 | 335 |
| G17 | `stocks/AAPL?start=2026-12-18&end=2026-12-18` | 404 | 132 | 223 |
| G18 | `stocks/ZZQQNOTREAL/latest` | 404 | 24 | 407 |
| G19 | `stocks/AAPL?interval=5m` | 422 | 2.9 | 329 |
| G20 | `stocks/FPT.VN/latest` | 404 | 9.6 | 397 |
| G21 | `stocks/MSFT/latest` | 200 | 77.8 | 571 |
| B0 | `stocks/AAPL/latest` | 200 | 114 | 572 |
| B1 | `stocks/AAPL/indicators` | 200 | 55.9 | 212707 |
| B2 | `stocks/AAPL/indicators?rsi_period=7` | 200 | 65.2 | 212748 |
| B3 | `stocks/AAPL?start=2026-12-16&end=2026-12-16` | 404 | 67.8 | 223 |
| B4 | `stocks/AAPL?start=2026-12-16&end=2026-12-16T23:59:59Z` | 200 | 118.5 | 931 |
| B5 | `stocks/AAPL?start=2026-12-14&end=2026-12-16` | 200 | 126.2 | 1175 |
| B6 | `stocks/AAPL?start=2026-12-17&end=2026-12-19` | 200 | 132.2 | 1128 |
| B7 | `forecast/published/FPT` | 200 | 111.1 | 2709 |
| B8 | `forecast/published/MSFT` | 200 | 122.2 | 2720 |
| B9 | `global-forecasts?symbol=AAPL&horizon=5` | 200 | 16 | 727 |
| B10 | `global-forecasts?verification=true&horizon=5&limit=2` | 200 | 42.1 | 1566 |
| B11 | `global-forecasts/context?limit=2000` | 200 | 180.9 | 406449 |
| B12 | `stocks/tape?symbols=AAPL,FPT,MSFT` | 200 | 122 | 591 |
| B13 | `stocks/compare?symbols=AAPL,FPT,MSFT&days=30` | 200 | 203.3 | 6446 |
| B14 | `stocks/stats/AAPL?days=30` | 200 | 157.3 | 524 |
| B15 | `forecast/verified/AAPL` | 200 | 90.1 | 6498 |
| B16 | `forecast/compare/AAPL` | 200 | 61.2 | 5459 |
| B17 | `stocks/AAPL` | 200 | 81.1 | 588142 |
| B18 | `quality/gate/history?limit=3` | 200 | 146.6 | 11317 |
| B19 | `backtests/multi-symbol-report` | 200 | 28.3 | 65021 |
| B20 | `stocks/AAPL?start=2026-12-15&end=2026-12-16T23:59:59Z` | 200 | 72 | 1181 |
| B21 | `stocks/AAPL/latest` | 200 | 93.5 | 572 |
| Z0 | `quality/session?symbol=AAPL` | 200 | 182.1 | 3868 |
| Z1 | `stocks/FPT?start=2026-12-18&end=2026-12-19` | 200 | 222.7 | 775 |
| Z2 | `stocks/MSFT?start=2026-12-17&end=2026-12-19` | 200 | 80.2 | 1081 |
| Z3 | `stocks/AAPL?start=2026-12-16&end=2026-12-19` | 200 | 68 | 931 |
| Z4 | `global-forecasts?verification=true&horizon=1&limit=1` | 200 | 61.7 | 960 |
| Z5 | `global-forecasts?verification=true&horizon=10&limit=1` | 200 | 28.9 | 890 |
| Z6 | `global-forecasts?verification=true&horizon=20&limit=1` | 200 | 37.1 | 895 |
| Z7 | `stocks/AAPL?start=2026-12-18` | 200 | 100.3 | 880 |
| Z8 | `stocks/AAPL/indicators?rsi_period=1` | 200 | 95.8 | 207480 |
| Z9 | `quality/session?symbol=AAPL&session=2026-12-18` | 200 | 76 | 465 |
| Z10 | `stocks/AAPL/latest` | 200 | 25 | 572 |
| Z11 | `stocks/AAPL?end=2026-12-19` | 200 | 807.7 | 588142 |
| Z12 | `stocks/AAPL?start=2026-12-17` | 200 | 99 | 1128 |
| Z13 | `stocks/AAPL?start=2026-12-01&end=2026-12-19` | 200 | 86.6 | 3492 |

## Trình duyệt

Vite cổng 5173, Chrome tách biệt. Lượt desktop 1440×900 và laptop 1280×720 có tải lại. Mỗi lượt mở 9 trang và một URL không khớp ở hàng cuối. Đường dẫn là đích quan sát được. DOMContentLoaded (DCL) không đo lúc dữ liệu sẵn sàng. Hàng và đồ thị là số phần tử khớp bộ chọn tại thời điểm chụp. Bộ dò không phát hiện lỗi chữ không đồng nghĩa với kiểm tra hết nội dung. Có chặn một số kết nối theo mô tả ở báo cáo chính.

| Mẫu | Đích | Tiêu đề | Rộng | DCL ms | Tràn px | Hàng | Đồ thị | Dò chữ bất thường |
|---|---|---|---|---|---|---|---|---|
| [desktop0](bang-chung/desktop0.png) | / | AAPL, Chỉ số chính, Dự báo AI · T+1, Bạn muốn tìm hiểu gì? | 1440 | 313 | 0 | 0 | 2 | — |
| laptop0 | / | AAPL, Chỉ số chính, Dự báo AI · T+1, Bạn muốn tìm hiểu gì? | 1280 | 140 | 0 | 0 | 2 | — |
| [desktop1](bang-chung/desktop1.png) | /market | Lịch sử giá,  | 1440 | 96 | 0 | 253 | 2 | — |
| laptop1 | /market | Lịch sử giá,  | 1280 | 126 | 0 | 253 | 2 | — |
| [desktop2](bang-chung/desktop2.png) | /analysis | Xu hướng giá, Giá qua các phiên | 1440 | 129 | 0 | 0 | 1 | — |
| laptop2 | /analysis | Xu hướng giá, Giá qua các phiên | 1280 | 86 | 0 | 0 | 1 | — |
| [desktop3](bang-chung/desktop3.png) | /forecast | Dự báo AI, Dự báo cho phiên kế tiếp · T+1, Dự báo sát giá thực tế đến đâu?, Thử lại trên 5 phiên đã qua · AAPL | 1440 | 83 | 0 | 9 | 2 | — |
| laptop3 | /forecast | Dự báo AI, Dự báo cho phiên kế tiếp · T+1, Dự báo sát giá thực tế đến đâu?, Thử lại trên 5 phiên đã qua · AAPL | 1280 | 77 | 0 | 9 | 2 | — |
| [desktop4](bang-chung/desktop4.png) | /screener | Lọc cổ phiếu, 966 mã khớp bộ lọc | 1440 | 68 | 0 | 25 | 0 | — |
| laptop4 | /screener | Lọc cổ phiếu, 966 mã khớp bộ lọc | 1280 | 80 | 0 | 25 | 0 | — |
| [desktop5](bang-chung/desktop5.png) | /verification | Kiểm chứng dự báo · Global LSTM, 2600/3552 dự báo đã đối chiếu | 1440 | 60 | 0 | 40 | 0 | — |
| laptop5 | /verification | Kiểm chứng dự báo · Global LSTM, 2600/3552 dự báo đã đối chiếu | 1280 | 65 | 0 | 40 | 0 | — |
| [desktop6](bang-chung/desktop6.png) | /backtesting | Mô phỏng giao dịch, Quy tắc mua bán | 1440 | 56 | 0 | 0 | 0 | — |
| laptop6 | /backtesting | Mô phỏng giao dịch, Quy tắc mua bán | 1280 | 54 | 0 | 0 | 0 | — |
| [desktop7](bang-chung/desktop7.png) | /agent | Trợ lý AI, Bạn muốn tìm hiểu điều gì? | 1440 | 61 | 0 | 0 | 0 | — |
| laptop7 | /agent | Trợ lý AI, Bạn muốn tìm hiểu điều gì? | 1280 | 64 | 0 | 0 | 0 | — |
| [desktop8](bang-chung/desktop8.png) | /system | Truy xuất nguồn gốc dữ liệu | 1440 | 65 | 0 | 13 | 0 | — |
| laptop8 | /system | Truy xuất nguồn gốc dữ liệu | 1280 | 71 | 0 | 13 | 0 | — |
| [desktop9](bang-chung/desktop9.png) | / | AAPL, Chỉ số chính, Dự báo AI · T+1, Bạn muốn tìm hiểu gì? | 1440 | 55 | 0 | 0 | 2 | — |
| laptop9 | / | AAPL, Chỉ số chính, Dự báo AI · T+1, Bạn muốn tìm hiểu gì? | 1280 | 71 | 0 | 0 | 2 | — |

[Nhật ký thao tác lượt hai](thao-tac.md) · [Ảnh lọc mã](bang-chung/filter.png) · [Ảnh khi ngắt API](bang-chung/outage.png)

Lượt đầu thu đủ 20 mẫu trước khi script điều khiển dừng do điều hướng trang. Lượt thứ hai dùng kịch bản riêng để thử lựa chọn, lịch sử trình duyệt, bộ lọc và phục hồi. Không tính toàn bộ bộ thử UI gốc là đã đạt.

## Truy vấn quan sát theo trang

| Trang | Các phản hồi trình duyệt ghi nhận ở lượt desktop, tối đa theo bộ ghi |
|---|---|
| desktop0 | /api/v1/dashboard/AAPL 200<br>/api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/stocks/tape 200 |
| desktop1 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/stocks/AAPL 200<br>/api/v1/stocks/stats/AAPL 200<br>/api/v1/stocks/compare 200 |
| desktop2 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/stocks/AAPL/indicators 200 |
| desktop3 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/forecast/verified/AAPL 200<br>/api/v1/forecast/published/AAPL 200 |
| desktop4 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/global-forecasts/context 0<br>/api/v1/global-forecasts/context 200 |
| desktop5 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/global-forecasts 0<br>/api/v1/global-forecasts 200 |
| desktop6 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/backtests/limits 200 |
| desktop7 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/agent/sessions 0<br>/api/v1/agent/history/{session_id} 0 |
| desktop8 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/system/status 0<br>/api/v1/quality/session 0<br>/api/v1/quality/session 200 |
| desktop9 | /api/v1/stocks/symbols 200<br>/api/v1/quality/batches 0<br>/api/v1/quality/batches 200<br>/api/v1/dashboard/AAPL 200<br>/api/v1/stocks/stats/AAPL 200<br>/api/v1/stocks/tape 200 |

Số 0 trong nhật ký trình duyệt cho biết thiếu mã phản hồi HTTP, ví dụ khi hủy hoặc chặn request. Không tính số 0 là lỗi phía máy chủ.
