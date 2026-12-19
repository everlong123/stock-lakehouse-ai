# Anchor · Báo cáo kiểm thử toàn hệ thống trước bảo vệ

**Ngày kiểm tra 19/12/2026 · Windows và WSL Ubuntu 24.04 · giờ Việt Nam UTC+7**

Đề tài *Xây dựng nền tảng Data Lakehouse phân tích và dự báo chứng khoán thời gian thực ứng dụng học sâu và AI Agent*. Bản được xem xét là working tree trên main tại 193ff59, có thay đổi cục bộ trước lúc bắt đầu. Chỉ dùng mã commit để dựng lại sẽ không tái tạo đầy đủ trạng thái đã kiểm.

## A. Kết luận điều hành

**Chưa sẵn sàng demo trực tiếp xuyên suốt với tuyên bố dữ liệu đồng bộ.** Có thể trình bày nguyên mẫu phân tích dữ liệu ngày và các kết quả đã đo nếu ghi rõ phiên dữ liệu, loại dự báo và phần nào đã kiểm chứng. Lý do quan trọng nhất xuất hiện ngay khi chuyển trang. AAPL ở bộ lọc có giá 337,76 USD ngày 18/12, trong khi trang giá và chỉ báo dừng ở 326,57 USD ngày 16/12. FPT và MSFT cũng có tình trạng tương tự. Không có bằng chứng giá nào sai so với sàn chỉ từ phép so này.

| Mức | Số mục | Điều cần xử lý |
|---|---|---|
| P0 | 0 xác nhận | Phạm vi được phép chưa phát hiện sự cố làm ngừng toàn hệ thống. Chưa đánh giá an toàn triển khai. |
| P1 | 4 | A01 lệch ngày giữa trang, A02 thay khoảng ngày làm đổi tầng, A03 nhãn dự báo dịch khi thiếu phiên, A04 hai lần kiểm chất lượng thất bại. |
| P2 | 8 | A05–A11 và A14. Độ mới, ý nghĩa thời gian và thay đổi giá, tham số chỉ báo, định tuyến, lookback và truy vết. |
| P3 | 2 | A12 đặt lại bộ lọc khi điều hướng, A13 một lần chờ chỉ báo quá 25 giây. |
| P4 | 2 | A15 giới hạn mẫu kiểm chứng, A16 khoảng trống CI và tích hợp. |

Các mức trên bao gồm lỗi, sự cố dữ liệu, nguy cơ và đề xuất. A01 và A02 có liên hệ. Chưa chứng minh A04 gây ra A01. A03 được tái hiện trong hàm suy luận cục bộ. Chưa có bằng chứng sổ dự báo thật đã ghi sai kỳ hạn.

**Điểm có thể trình bày bằng số liệu.** 13 chỉ báo mặc định và RSI7 ở điểm cuối AAPL khớp tính độc lập với sai số tối đa khoảng 9,66 × 10⁻¹². Ba model theo mã cho 5 điểm hữu hạn. Các trường hợp không lệnh, lãi, lỗ và BUY lặp cho số dư khớp phép tính tay. Hai khổ màn hình hiển thị được chín URL, và trang lịch sử phục hồi sau khi gỡ chặn API rồi tải lại.

**Giới hạn cần nói trước hội đồng.** Trong báo cáo Global T+1, sai số tuyệt đối trung bình theo phần trăm giá tham chiếu là 1,772655% so với 1,766507% nếu giữ nguyên giá cũ. 2.600 dự báo được chấm chỉ trải trên ba ngày. Global T+5 chưa có cặp đã chấm trong 3.552 dự báo được truy vấn. Chưa có cơ sở khẳng định vượt phương án giữ giá. Tần suất được xác minh ở lịch sử và dự báo là dữ liệu ngày xử lý theo đợt. Chưa chứng minh luồng giá cấp tick hoặc cam kết độ trễ thời gian thực.

### Hồ sơ và cách đọc

| Tài liệu | Nội dung |
|---|---|
| [Danh mục module](module.md) | 475 tệp theo bộ lọc, 41 thư mục, tên hàm và mốc dòng. |
| [Danh mục API](api.md) | 82 thao tác OpenAPI, handler, tham số và schema. |
| [Nhật ký đo](do-luong.md) | 58 lượt GET, 20 mẫu trình duyệt và 12 ảnh bằng chứng. |
| [Đối chiếu E1–E8](doi-chieu.md) | Giá, chất lượng, chỉ báo, đồng hồ LSTM, sai số, backtest, router và Agent. |
| [Danh mục phát hiện](phat-hien.md) | 16 mục gồm phân loại, cách tái hiện, nguyên nhân, tác động, hướng sửa và hồi quy. |
| [Ma trận nghiệm thu](ma-tran.md) | 67 nhóm ca và độ bao phủ theo chức năng. |
| [Kiểm thử tự động](kiem-thu-tu-dong.md) | Kết quả theo nhóm Python, các ca bỏ qua và 13 test Node. |
| [Ma trận sự cố](su-co.md) | 25 tình huống với kết quả thực, cách phục hồi và phần chưa thử. |
| [Chuẩn bị bảo vệ](bao-ve.md) | 18 câu hỏi phản biện, lộ trình năm nhóm và checklist thực hành. |

### Phương pháp và ranh giới

- Đọc mã, đối chiếu OpenAPI và GET tại FastAPI cổng 8000. Trong 58 lần gọi trực tiếp đến 22 mẫu đường dẫn, có 50 phản hồi 200, 6 phản hồi 404, 1 phản hồi 422 và một lần hết thời gian chờ. Một số mã lỗi là kết quả mong đợi. Không gán PASS cho HTTP 200 nếu nội dung sai.
- Dùng Vite cổng 5173 và Chrome với hồ sơ tạm. Mở chín trang và URL không khớp trên desktop 1440×900 và laptop 1280×720. Trong kịch bản trình duyệt đã chặn các nhóm /system/status, /admin, /agent, /market của API, /data và kết nối HTTPS để hạn chế tác động lên dịch vụ bên ngoài. Do đó phần chỉ số tích hợp, Agent và trạng thái hệ thống chỉ có bằng chứng giới hạn. Có thể đọc /quality/session riêng. Giao diện báo lỗi khi chặn chủ động không được tính thành lỗi vận hành.
- Chạy unit test, TestClient, Agent local, suy luận và mô phỏng trên bản sao tạm. Dùng OHLCV đã đọc và bản sao artifact AAPL. Dữ liệu mô phỏng được ghi rõ trong từng phép thử. Không gọi thao tác ghi trên API thật, không thay cấu hình, mã ứng dụng, lockfile, dữ liệu hay trọng số sản xuất. Không khởi động lại hạ tầng. Chỉ tạo tài liệu và ảnh trong thư mục báo cáo của dự án.
- Hoạt động đánh giá có giới hạn. Chưa nhấn mọi nút, chưa thử mọi tổ hợp tham số, triển khai lại, chạy toàn bộ luồng ghi hoặc so với nguồn sàn độc lập. Các thủ tục còn thiếu nằm trong E và F. Ngày ghi trong báo cáo là mốc kiểm tra, dữ liệu có thể đổi sau đó.

## B. Kiểm kê và kiến trúc

Hai điểm vào chính là frontend/src/main.tsx, frontend/src/App.tsx:41–50 và backend/app/main.py với FastAPI lifespan. Vite cung cấp giao diện phát triển, client Axios khai báo 90.000 ms ở frontend/src/api/client.ts:16. Thời hạn 25 s của phép đo độc lập G4 là ngưỡng khác. Có 61 GET trong 82 thao tác OpenAPI bao gồm đường dẫn gốc. Nhóm nghiệp vụ gồm stocks, dashboard, indicators, market, data, lakehouse, forecasting, backtesting, agent, quality, health và admin.

```mermaid
flowchart TB
  U[Người dùng] --> R[React và bộ định tuyến]
  R --> C[Client HTTP và trạng thái truy vấn]
  C --> A[FastAPI và các router v1]
  A --> Q[Giá, dashboard, chỉ báo, trace]
  A --> P[Dịch vụ pipeline]
  D[Airflow và lịch tác vụ] --> J[run_scheduled_job]
  J --> P
  S[Nguồn OHLCV] --> M[MultiSource]
  M --> P
  P --> B[Bronze và đầu vào gốc]
  B --> V[Silver chuẩn hóa, loại trùng]
  V --> G[Gold đặc trưng, manifest và phiên bản]
  G --> Q
  V -. đọc dự phòng .-> Q
  G --> T[Huấn luyện theo thời gian]
  T --> K[Registry và artifact]
  K --> F[Dự báo theo mã và Global]
  G --> F
  F --> L[Bản công bố và kiểm chứng]
  L --> A
  A --> X[Backtest và walk-forward]
  G --> X
  A --> H[Agent và công cụ]
  H --> Q
  H --> F
  H --> X
  H -. tùy cấu hình .-> O[Dịch vụ LLM]
  A --> Y[Repository và DB nghiệp vụ]
  B -.-> Z[MinIO hoặc lưu trữ cục bộ]
  V -.-> Z
  G -.-> Z
```

Đây là sơ đồ phụ thuộc logic theo mã. Các mũi tên diễn tả luồng dữ liệu hoặc lời gọi, không chứng minh mọi nhánh đã chạy trong cùng một lô. Đặc biệt đường đọc công bố có thể trả bản đã lưu mà không suy luận lại.

| Thành phần | Vai trò kiểm được | Phụ thuộc và điểm cần đề phòng |
|---|---|---|
| React, TS, Vite | Các trang và component trong frontend/src. Dashboard tải trực tiếp, các trang khác dùng lazy trong App.tsx. | Chuyển trang nhanh có thể còn tiêu đề cũ trong lúc chờ. Theo dõi mã và phiên kèm kết quả. |
| FastAPI | Router ở backend/app/api/v1/endpoints, service, schema và dependency. main.py:92–122 có bước khởi tạo và nhánh refresh, warm counts theo cấu hình. | Không tự khởi động backend mới trên kho thật chỉ để thử nghiệm. Theo dõi timeout, tác vụ nền và số liệu cache. |
| Airflow và lịch | orchestration/dags/lakehouse_daily.py:76–127 dùng DockerOperator và scripts/run_scheduled_job.py. Biểu thức lịch chính 30 8,21 * * *. Có DAG replay riêng. | Cần xác minh timezone, DAG đang bật, log từng stage và scheduler nào chịu trách nhiệm ở môi trường demo. Có tệp Compose chính và minimal, start-all.ps1 và .bat. Chưa kiểm toàn bộ chuỗi khởi động nguội. |
| Nguồn thị trường | data_sources/multi_source.py:81–89,210–241. Chuỗi mặc định 1d là yahoo_http → yfinance → Finnhub → Alpha Vantage → web_scraper → SSI VN. | Bỏ SSI với mã ngoài VN, bỏ Finnhub và Alpha Vantage với mã VND. Ngoại lệ và kết quả rỗng chuyển nguồn, trả frame đầu tiên không rỗng, hết nguồn báo DataSourceError. Chưa xác nhận retry, hạn mức và độ đầy đủ từng nhà cung cấp. |
| Kho đối tượng | storage_factory, minio_storage và local_storage. Cấu hình mặc định ở core/config.py:118–123 gồm stock-bronze, stock-silver, stock-gold, stock-models, stock-backtests và stock-silver-fundamentals. | Đây là tên cấu hình. Chưa kiểm kê từng bucket trực tiếp. Có registry artifact cục bộ. Cần xác định kho và con trỏ từng tiến trình. |
| DB nghiệp vụ | Các model SQL và repository cho pipeline_run, model_run, prediction, prediction_revision, backtest_run, agent_conversation và user. Môi trường có MySQL, MinIO và Airflow trong WSL. | Sự hiện diện service chưa xác lập mọi kết nối. Bản sao thử dùng cấu hình SQLite tạm và không có DB tích hợp đầy đủ. |
| ML và đánh giá | Linear Regression, ARIMA, LSTM theo mã, Global LSTM, path_replay, predictor, scoring và verified_publications. | Cần khớp thời điểm dữ liệu, feature, scaler, artifact, phiên và cỡ mẫu. |
| Agent | StockAnalysisAgent, bộ nhớ, tool_registry, tool schema và lớp dịch vụ. Có nhánh local và tích hợp LLM. | Đăng ký công cụ không bảo đảm provider, kho và mô hình ngoài đang hoạt động. Chưa thử live Gemini, lịch sử nhiều phiên hay đường stream thành công. |
| Quan sát | health.py:41–52,134–147,273–356 có status, Airflow, quality và bộ đếm bất đồng bộ với trạng thái cache. logging_config.py và log theo module. | Tách health tiến trình, tình trạng kho, tuổi số đếm, độ mới giá và trạng thái gate. Chưa thu log server toàn chuỗi. |

**Công cụ Agent.** 21 tên trong backend/app/agent/tool_registry.py:71–100 gồm `search_documents`, `get_public_guide`, `query_stock_data`, `query_historical_price`, `get_market_summary`, `calculate_indicators`, `forecast_stock`, `compare_five_session_paths`, `compare_models`, `run_backtest`, `run_walk_forward`, `get_fundamental_metrics`, `get_income_statement`, `get_balance_sheet`, `get_cash_flow`, `get_market_index`, `get_orderbook`, `get_symbols_info`, `get_trained_models`, `get_system_architecture`, `get_storage_stats`. Đây là danh mục đăng ký. Phản hồi cục bộ thực tế xem E8.

## C. Kết quả theo luồng người dùng

Các đường gọi dưới đây đã bỏ tiền tố /api/v1. Xem [nhật ký trình duyệt](do-luong.md) để phân biệt đường gọi thật với nhánh chỉ đọc từ mã. Số trang đếm theo định tuyến, bao gồm trang Kiểm chứng.

| Trang và thao tác | Luồng tới dữ liệu và trở về | Kết quả và giới hạn |
|---|---|---|
| [/ · Tổng quan](bang-chung/desktop0.png) | Dashboard → dashboard/AAPL và stocks/tape → dashboard_service và market_service → dữ liệu giá, bản dự báo → thẻ giá, biểu đồ và bảng chạy. | G5 trả được dashboard. Giá dùng mốc 16/12. Phải đối chiếu tham chiếu T+1 trước khi so. Chưa xác minh nguồn chỉ số bên ngoài. |
| [/market · Lịch sử](bang-chung/desktop1.png) | MarketData → stocks/{symbol}, stats và compare → chọn tầng, lọc thời gian, tính thống kê → bảng phiên và biểu đồ theo khoảng, độ phân giải. | 253 phiên ở cửa sổ mặc định khi đo. MSFT 1T có 22 phiên, Forward đặt lại 1N. Khoảng API lồng nhau có thể khác nguồn. A02, A06, A07, A12. |
| [/analysis · Xu hướng](bang-chung/desktop2.png) | TechnicalAnalysis → stocks/{symbol}/indicators → indicator_service → market_service và hàm chỉ báo → series, latest và đồ thị. | Khớp tính độc lập cuối mẫu. RSI tùy chỉnh có tên sai và biên BB có thể đảo. A08, A09, A13. |
| [/forecast · Dự báo](bang-chung/desktop3.png) | Forecasting → forecast/published và verified → dịch vụ công bố và kiểm chứng → mô hình, giá tham chiếu, giờ phát hành, kết quả đối chiếu. | T+1 AAPL đích 21/12. Ba giá dự báo từ 337,18 đến 339,49 USD. Đây là min và max của ba model. UI có giải thích thực tế có thể nằm ngoài. Phần 5 phiên đã qua là replay. Chưa kích hoạt replay thật. |
| [/screener · Lọc](bang-chung/desktop4.png) | StockScreener → global-forecasts/context và danh mục mã → global_screen, bổ sung mã thiếu, lọc trên client, cắt trang 25 dòng → chọn Xem sang /analysis. | Đếm 966, context 947 mã. FPT, AAPL mỗi mã một kết quả. QQZZ123 bằng 0. Phiên mới nhất khác trang đích A01. |
| [/verification · Kiểm chứng](bang-chung/desktop5.png) | GlobalForecasts với verification → global-forecasts theo horizon → sổ Global và số liệu đã đối chiếu → chỉ số và bảng kết quả. | UI ghi 2.600/3.552 đã đối chiếu, khớp Z4 ở T+1. B10, Z5, Z6 chưa có cặp cho kỳ hạn dài. |
| [/backtesting · Mô phỏng](bang-chung/desktop6.png) | Backtesting → limits → form. Nhánh chạy theo mã qua backtest_service, engine, chiến lược, simulator, portfolio và metrics → kết quả. B19 đọc báo cáo đa mã. | Form hoạt động ở mức tải cấu hình. Xác minh phép toán qua engine cục bộ E6. Chưa gửi form hoặc kiểm lưu lịch sử thật. |
| [/agent · Trợ lý AI](bang-chung/desktop7.png) | AIAgent → ChatBox → session, history và nhánh chat → agent_service, bộ nhớ, chọn tool và dữ liệu → trả lời. | Mở khi chặn API cho thấy lỗi kết nối. Đã kiểm riêng chín câu tiếng Việt ở chế độ local. Chưa xác minh toàn luồng stream và lưu DB. |
| [/system · Hệ thống](bang-chung/desktop8.png) | SystemStatus → system/status và quality/session → health, session_trace, phiên bản Gold và trường nguồn → bảng truy vết. | Tab báo lỗi status như dự kiến khi chặn. Trace trả AAPL 16/12 và thiếu liên kết hai tầng trước. Chưa xác minh bộ đếm live. |

Đường dẫn /forecast/unknown quay về / theo wildcard. Đợt đo thứ hai không ghi nhận console error trong bộ ghi đã dùng. Gõ thường khớp AAPL, FPT và 0005.HK có gợi ý, FPT.VN và chuỗi lạ không khớp. Khi chèn trễ 540 ms và chuyển nhanh, sau 250 ms vẫn còn tiêu đề cũ, sau bốn giây là đúng trang. Chưa chứng minh có sai trạng thái kéo dài. Các ca UI chưa thực hiện được nêu ở ma trận E.

## D. Danh mục phát hiện

[16 phát hiện và ca hồi quy](phat-hien.md). Ba kiểm tra ngắn có thể thay đổi quyết định demo là so phiên AAPL giữa các trang, thu hẹp ngày từ 16 sang 17/12 và đặt lại đồng hồ trên bản sao LSTM. Phép thử thứ ba phải ở môi trường tách biệt. Cần đọc thêm trạng thái chất lượng G11 và lịch sử B18 trước khi lựa chọn bản dữ liệu.

## E. Ma trận kiểm thử và độ bao phủ

[67 nhóm kiểm thử](ma-tran.md) gồm 36 PASS, 13 FAIL, 5 BLOCKED và 13 NOT TESTED. Số nhóm này bao gồm yêu cầu trải nghiệm khi demo và các tiêu chí biên do người đánh giá chọn. Một số FAIL là khác biệt với tiêu chí trải nghiệm, ví dụ cách hiểu ngày cuối ở A06. Không dùng số nhóm để tính tỷ lệ chính xác của toàn hệ thống.

[Kiểm thử tự động](kiem-thu-tu-dong.md) trên Python 3.11.9 có 2.397 đạt, 9 skip, 4 loại khỏi phạm vi và 6 cảnh báo trong 35,17 s. Node 24.12.0 có 13/13 đạt. TypeScript và ba quy tắc Ruff đã chọn đều thành công. Lượt đầu gặp lỗi môi trường tạm, đã điều chỉnh môi trường cách ly và bổ sung fixture cho bản sao. Không thay test hoặc mã sản phẩm. Chưa đo độ phủ dòng lệnh hay chạy build production. Đề xuất ưu tiên bộ kiểm xuyên trang trong CI và test chặn sai kỳ hạn khi đầu vào trễ.

## F. Sự cố và phục hồi

[Ma trận 25 tình huống](su-co.md) ghi rõ trường hợp thử trực tiếp, có fixture hoặc chưa thử. Đã xác nhận thông báo mất kết nối và phục hồi sau tải lại ở trang lịch sử. Tool lỗi trong Agent local không tự điền giá trong mẫu đã hỏi. Thiếu model báo lỗi miền. Rủi ro khó nhận thấy nhất là số vẫn hợp lệ về kiểu trong khi sai mốc dữ liệu hoặc kỳ hạn. Chưa diễn tập gián đoạn hạ tầng, khởi động lại giữa tác vụ hay đầy ổ đĩa.

## G. Giới hạn đánh giá bảo mật và quyền riêng tư

Không thực hiện kiểm thử xâm nhập, tìm lỗ hổng hoặc tạo PoC khai thác. Không có kết luận hay xếp hạng bảo mật từ đợt này. Các quan sát 422, 500, định tuyến sai và lỗi tool được đánh giá như lỗi chức năng hoặc phản hồi nghiệp vụ. Chúng không chứng minh mức an toàn của ứng dụng. Chưa xác minh xác thực, phân quyền, giới hạn truy cập, bảo mật phụ thuộc và cấu hình triển khai trên từng endpoint. Hồ sơ không đưa giá trị bí mật, tệp môi trường hay nội dung hội thoại người dùng vào báo cáo.

## H. Hiệu năng, ổn định và đồng thời

Đo trên máy phát triển cục bộ, ứng dụng đã chạy sẵn. Không khóa tải máy, không kiểm soát mọi cache. Cấu hình tiến trình suy luận thử giới hạn OMP, OpenBLAS và MKL ở một luồng mỗi thư viện. DCL đo mốc DOMContentLoaded trình duyệt. Thời điểm đồ thị nhận hết dữ liệu có thể muộn hơn.

| Đối tượng | Đo được | Phạm vi diễn giải |
|---|---|---|
| Health G0 | 6,9 ms | Chỉ kiểm phản hồi tiến trình. |
| Dashboard G5 | 1.288,7 ms, 589.525 byte | Mẫu một lần. Cần tách thời gian lấy nguồn và dựng phản hồi. |
| Lịch sử B17 | 81,1 ms, 588.142 byte | 2.563 hàng AAPL. |
| Context B11 | 180,9 ms, 406.449 byte | 947 mã. Bảng UI hiển thị 25 dòng mỗi trang. Phân trang client không giảm lượng dữ liệu tải xuống ban đầu. |
| Chỉ báo G4 và B1 | 25.001 ms hết hạn rồi 55,9 ms thành công | Chưa đủ bằng chứng xác định do cache. |
| Ba GET latest đồng thời | 120,0 / 85,5 / 31,6 ms | Đều HTTP 200 cùng phiên bản. |
| Ba GET indicators đồng thời | 186,1 / 170,0 / 177,4 ms | Đều HTTP 200 cùng phiên bản. |
| 9 URL desktop và laptop | DCL 56–313 ms và 54–140 ms | Không bao gồm wildcard. Không dùng để tuyên bố thời gian có dữ liệu. |
| Tạo đặc trưng | 134,15 ms, lần kiểm bổ sung 132,34 ms | 2.563 × 91, không tính lấy giá. |
| Suy luận 5 điểm | LR 186,1 ms, LSTM 113,5 ms, ARIMA 42,1 ms | Thời gian nạp tách riêng ở E4. Hai luồng LSTM cho kết quả giống nhau. |
| Backtest | 87,9 và 69,73 ms | Engine dùng giá sẵn trong bộ nhớ. 99,3 s ở B19 là số từ báo cáo lưu, không phải đo lại. |
| Agent local | 0,0–6,9 ms theo độ phân giải đã làm tròn | Chín lời gọi cục bộ, nhiều tool thiếu dữ liệu. Không đại diện thời gian Gemini. |
| Bộ nhớ | RSS 342,56 MiB tại một mốc | Tiến trình thử mô hình, không phải peak của backend. |

Chưa có số đo p95, CPU, thời gian ingest thật, tổng dung lượng kho, tải người dùng, thời gian vẽ biểu đồ riêng, rò bộ nhớ hay số truy vấn DB. Các lần hủy request rồi gửi lại trên trình duyệt và dung lượng dashboard là điểm cần đo thêm. Chưa kết luận N+1 hoặc lỗi bộ nhớ. Nên ghi thời điểm bắt đầu đọc, đọc xong, tính xong, trả response và lúc đồ thị hiển thị, chia nhóm cache rỗng và đã nạp.

## I. Kiến trúc và tính toàn vẹn dữ liệu

### Từ nhà cung cấp tới ảnh dữ liệu có phiên bản

| Tầng | Định dạng và xử lý theo mã | Rủi ro hoặc bằng chứng |
|---|---|---|
| Đầu vào | OHLCV ngày theo mã, mốc thời gian, nguồn và lúc nhận. Phân biệt ngày tại sàn với timestamp UTC. multi_source.py trả frame không rỗng đầu tiên. | Không bảo đảm frame đầu tiên phủ đủ cửa sổ. Kiểm sai mã, tỷ lệ đơn vị, điều chỉnh, timestamp và độ đầy đủ trước khi dùng. |
| Bronze | lakehouse/bronze.py:80,206–217 giữ đầu ra adapter trước lọc qua Parquet và JSON tham chiếu, vùng giá có phân vùng và kiểm trùng. | Phân biệt bản gốc và thanh được chấp nhận. Trace hiện tại chưa nối hết về mẫu gốc. |
| Silver | silver.py:58–88,330–369. Ghi phân vùng theo symbol, năm, tháng, có silver_manifest. Hàng lỗi có nhánh _errors. Khử trùng (symbol,timestamp) giữ last, xử lý cùng thanh và phiên, loại trùng lại và sắp xếp. | duplicate_count của trùng chính xác tách khỏi số hàng gộp theo phiên. Cùng mốc nhưng khác giá cần kiểm thứ tự đầu vào để biết tính tất định. |
| Gold | gold.py:66–140,178–189,204–256. Tính đặc trưng, lưu liên kết silver_inputs, benchmark_inputs, bản phân vùng, manifest theo version, current và committed. Đọc kiểm contract nếu có. | Có cơ chế chọn phiên bản và cache theo version, snapshot. Z0 trả contract trống ở mẫu này. Chưa xác nhận mọi bản cũ có kiểm schema. |
| Phục vụ | MarketService truy vấn Gold và các nhánh dự phòng. Dashboard và chỉ báo đọc luồng giá, Global context và forecast có đường đọc riêng. | A01–A02. Cần xác định một phiên bản hợp lệ trước khi lọc ngày. G12, Z0 và G6 cho thấy khác biệt cần truy thêm. |

Mẫu đường dẫn do lakehouse/parquet_manager.py:12–17 xây dựng là `symbol=AAPL/year=2026/month=09/part-001.parquet`. Gold lưu bản đồ phân vùng ở `_manifests/{version}/{symbol}.json` và mốc hoàn thành ở `_committed/{version}/{symbol}.json`. Ghi song song từng phân vùng và manifest nhiều bước chưa tự chứng minh giao dịch nguyên tử khi storage lỗi. Các ca checkpoint, correction, replay qua tháng và ngăn công bố bản lỗi đã đạt ở fixture. Chưa thử ghi lại hai lô giống hệt hoặc mô phỏng ngừng giữa từng lần ghi trên MinIO triển khai thật.

### Từ đặc trưng tới đánh giá

- **Huấn luyện.** forecasting/trainer.py:193–277 tạo mốc đích tiếp theo và dùng chronological_split. LSTM và hồi quy dùng target_close_next, ARIMA có đường đánh giá walk-forward. Các mốc chia tập, fit_mode và metrics_source ở dòng 293–352 cần được đọc theo đúng artifact. Mô hình khớp lại toàn dữ liệu có thể giữ chỉ số đánh giá từ giai đoạn holdout trước đó.
- **Tiền xử lý và suy luận.** forecasting/lstm.py:88,97,211–233,277 và linear_regression.py:46,61 phân biệt fit_transform lúc huấn luyện và transform lúc dự báo. Thử đảo cột vẫn khớp. Không thấy bằng chứng refit scaler trong đường suy luận đã đọc. Chưa tái tạo huấn luyện để khẳng định không có rò dữ liệu tương lai. Global dùng các dịch chuyển tương lai để tạo nhãn trong global_lstm.py:77–82. Cần kiểm các cột này chỉ xuất hiện bên đích và không đi vào đặc trưng trước cutoff.
- **Kỳ hạn.** Mô hình một bước được gọi đệ quy ở multistep.py. E4 xác nhận trường hợp lịch dịch trong khi bước không tăng. Đường Global có mốc 18/12 cho đích 28/12 phù hợp lịch. Không quy đồng hai đường. Ba định danh model AAPL và số đặc trưng 1, 23, 10 khớp metadata bản công bố cho ARIMA, LR, LSTM. Trường hợp Global còn cần đối chiếu môi trường lưu.
- **Phát hành.** Cần truy ngược từ symbol, model_version, input_version, thời điểm công bố, phiên tham chiếu và ngày đích đến giá thật dùng chấm. Sổ published, verified, accuracy có tiêu chí khác nhau. Xem E5. Chưa thử tác vụ ghi hoặc kiểm failure giữa giao dịch.
- **Mô phỏng.** backtesting/engine.py:95–133 dời tín hiệu một bước, simulator.py:79–103 dùng open và có nhánh dự phòng close. portfolio.py:64–154 cho phép số lượng lẻ, mua theo tiền khả dụng. Cần nêu giả định khớp lệnh trước khi suy diễn về khả năng giao dịch thật. E6 kiểm tiền trong ca nhỏ, chưa loại trừ thiên lệch chọn mã, thiếu thanh khoản, mã ngừng giao dịch hay dữ liệu đã chỉnh sửa sau thời điểm mô phỏng.

## J. Phản biện khóa luận

[18 câu hỏi và bằng chứng cho từng câu](bao-ve.md). Cần trả lời rõ tốc độ nhận dữ liệu thực sự, nguồn giá giữa các trang, quan hệ giữa replay và dự báo phát hành, khả năng vượt baseline, giả định của backtest và mức kiểm chứng Agent. Với câu hỏi về thời gian thực, cách mô tả được chứng minh là hệ thống phục vụ truy vấn tương tác trên dữ liệu OHLCV ngày được cập nhật theo đợt, có xử lý lịch phiên và sổ dự báo.

## K. Thứ tự khắc phục

[Lộ trình năm nhóm và tiêu chí nghiệm thu](bao-ve.md). Đầu tiên xác định lô dữ liệu đủ điều kiện và xử lý A04. Tiếp theo thống nhất mốc đọc A01, A02, A05 và kiểm điều kiện phát hành A03. Trước khi nộp xử lý hợp đồng thời gian, chỉ báo, router và truy vết. Đo lại bằng cùng ca tái hiện và bộ hồi quy sau khi được phê duyệt sửa. Chưa triển khai thay đổi.

## L. Quyết định demo và phương án thay thế

[Checklist, kịch bản 8 phút và phương án dự phòng](bao-ve.md). Chuyển sang demo xuyên suốt khi có ít nhất một mã chính và một mã dự phòng đã so được phiên cùng nguồn, không còn lỗi chất lượng chưa giải thích ở bản dùng, đủ lịch sử và xác nhận kỳ hạn. Nếu thiếu một trong các điều kiện đó, chỉ trình bày từng chức năng đã kiểm, dùng ảnh ghi ngày và công khai điểm lệch. Tách biệt phần thử Agent và tác vụ ghi chưa được kiểm trong môi trường thật.
