# Hợp đồng HTTP · 19/12/2026

82 thao tác từ OpenAPI trên máy chạy, gồm 61 GET. Có 58 lần gọi trực tiếp trên 22 mẫu đường dẫn. Xem [nhật ký đo](do-luong.md). Con số này tách riêng khỏi kiểm thử bằng trình duyệt và TestClient. Dấu * bên cạnh tên trường chỉ trường bắt buộc. Hợp đồng mô tả schema công bố, có thể khác phản hồi thực tế. Đặc biệt lưu ý thứ tự định tuyến ở market/indices và các đáp ứng lỗi ngoài schema.

Các đường dẫn bên dưới dùng tiền tố `/api/v1`, trừ đường dẫn gốc. Cột phạm vi nêu lý do giới hạn kiểm tra. GET có thể vẫn tải dữ liệu hoặc khởi tạo bộ nhớ đệm. Mọi thao tác POST, PATCH và DELETE trên dịch vụ thật đều được loại khỏi đợt đo. Chỉ hiển thị schema ứng dụng và tên hàm, không kèm thông tin xác thực.

## forecasting

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/global-forecasts` | global_forecasts<br>api/v1/endpoints/global_forecasts.py:10 | horizon integer = 5<br>symbol string / null<br>market string / null<br>limit integer ≥1 ≤2000 = 100<br>verification boolean = false<br>offset integer ≥0 = 0 | 200 tự do<br>422 HTTPValidationError | G9, B9, B10, Z4, Z5, Z6 |
| GET `/global-forecasts/context` | context<br>api/v1/endpoints/global_forecasts.py:21 | symbol string = ""<br>session date / null<br>limit integer ≥1 ≤2000 = 2000 | 200 tự do<br>422 HTTPValidationError | B11 |
| GET `/global-forecasts/status` | global_status<br>api/v1/endpoints/global_forecasts.py:28 | — | 200 tự do | G10 |
| POST `/forecast/train` | train_forecast<br>api/v1/endpoints/forecasting.py:29 | body TrainRequest | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| POST `/forecast/predict` | predict_forecast<br>api/v1/endpoints/forecasting.py:40 | body PredictRequest | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/forecast/path-replay/{symbol}` | forecast_path_replay<br>api/v1/endpoints/forecasting.py:49 | symbol* string<br>version string / null | 200 object<br>422 HTTPValidationError | Có thể chạy model · chưa đo trực tiếp |
| GET `/forecast/compare/{symbol}` | compare_forecast<br>api/v1/endpoints/forecasting.py:57 | symbol* string | 200 object<br>422 HTTPValidationError | B16 |
| GET `/forecast/next-session/{symbol}` | next_session_forecast<br>api/v1/endpoints/forecasting.py:68 | symbol* string<br>model_name string / null<br>horizon integer ≥1 ≤1 = 1 | 200 object<br>422 HTTPValidationError | Có thể chạy model · chưa đo trực tiếp |
| POST `/forecast/next-session/{symbol}/store` | store_next_session_forecast<br>api/v1/endpoints/forecasting.py:87 | symbol* string<br>model_name string / null<br>horizon integer ≥1 ≤1 = 1 | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/forecast/published/{symbol}` | published_forecasts<br>api/v1/endpoints/forecasting.py:107 | symbol* string | 200 object<br>422 HTTPValidationError | G6, B7, B8 |
| GET `/forecast/verified/{symbol}` | verified_symbol_forecasts<br>api/v1/endpoints/forecasting.py:203 | symbol* string<br>limit integer ≥1 ≤1000 = 180 | 200 object<br>422 HTTPValidationError | G7, B15 |
| GET `/forecast/accuracy` | forecast_accuracy<br>api/v1/endpoints/forecasting.py:217 | symbol string / null<br>model_name string / null<br>limit integer ≥1 ≤1000 = 180 | 200 object<br>422 HTTPValidationError | Truy vấn · chưa đo trực tiếp |
| GET `/forecast/accuracy/{symbol}` | symbol_forecast_accuracy<br>api/v1/endpoints/forecasting.py:481 | symbol* string<br>model_name string / null<br>limit integer ≥1 ≤1000 = 180 | 200 object<br>422 HTTPValidationError | G8 |
| POST `/forecast/score` | score_pending_forecasts<br>api/v1/endpoints/forecasting.py:493 | symbol string / null | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |

## health

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/health` | health<br>api/v1/endpoints/health.py:41 | — | 200 object | G0 |
| GET `/system/status` | system_status<br>api/v1/endpoints/health.py:48 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |

## dashboard

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/dashboard/{symbol}` | get_dashboard<br>api/v1/endpoints/dashboard.py:18 | symbol* string<br>start date-time / null<br>end date-time / null | 200 object<br>422 HTTPValidationError | G5 |

## stocks

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/stocks/symbols` | get_symbols<br>api/v1/endpoints/stocks.py:50 | — | 200 object | G14 |
| GET `/stocks/tape` | get_tape<br>api/v1/endpoints/stocks.py:86 | symbols string = "AAPL,MSFT,NVDA,TSLA,AMZN,GOOGL,META,FPT,VCB,VHM" | 200 object<br>422 HTTPValidationError | B12 |
| GET `/stocks/compare` | compare_symbols<br>api/v1/endpoints/stocks.py:171 | symbols string = "AAPL,MSFT,NVDA"<br>days integer ≥30 ≤3650 = 252 | 200 object<br>422 HTTPValidationError | B13 |
| GET `/stocks/stats/{symbol}` | symbol_stats<br>api/v1/endpoints/stocks.py:310 | symbol* string<br>days integer ≥30 ≤3650 = 252 | 200 object<br>422 HTTPValidationError | B14 |
| GET `/stocks/{symbol}` | get_stock<br>api/v1/endpoints/stocks.py:417 | symbol* string<br>start date-time / null<br>end date-time / null<br>interval string = "1d" | 200 object<br>422 HTTPValidationError | G3, G15, G16, G17, G19, B3, B4, B5, B6, B17, B20, Z1, Z2, Z3, Z7, Z11, Z12, Z13 |
| GET `/stocks/{symbol}/latest` | get_latest<br>api/v1/endpoints/stocks.py:455 | symbol* string<br>interval string = "1d" | 200 object<br>422 HTTPValidationError | G1, G2, G18, G20, G21, B0, B21, Z10 |
| GET `/stocks/{symbol}/csv` | download_csv<br>api/v1/endpoints/stocks.py:462 | symbol* string<br>start date-time / null<br>end date-time / null<br>interval string = "1d" | 200 tự do<br>422 HTTPValidationError | Truy vấn · chưa đo trực tiếp |

## indicators

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/stocks/{symbol}/indicators` | get_indicators<br>api/v1/endpoints/indicators.py:15 | symbol* string<br>sma boolean = true<br>ema boolean = true<br>rsi boolean = true<br>macd boolean = true<br>bollinger boolean = true<br>rsi_period integer = 14<br>bb_window integer = 20<br>bb_std number = 2 | 200 object<br>422 HTTPValidationError | G4, B1, B2, Z8 |

## lakehouse

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| POST `/pipeline/run` | run_lakehouse_pipeline<br>api/v1/endpoints/pipeline.py:116 | body PipelineRunRequest | 200 PipelineRunResponse<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/pipeline/run/{run_id}` | get_pipeline_run<br>api/v1/endpoints/pipeline.py:162 | run_id* string<br>use_minio boolean / null | 200 PipelineRunResponse<br>422 HTTPValidationError | Truy vấn · chưa đo trực tiếp |
| GET `/pipeline/layers/{symbol}` | get_layer_info<br>api/v1/endpoints/pipeline.py:181 | symbol* string<br>use_minio boolean / null | 200 LayerInfoResponse<br>422 HTTPValidationError | Truy vấn · chưa đo trực tiếp |
| GET `/pipeline/data/{symbol}` | get_lakehouse_data<br>api/v1/endpoints/pipeline.py:199 | symbol* string<br>layer string bronze,silver,gold = "gold"<br>limit integer ≥1 ≤10000 = 100<br>use_minio boolean / null | 200 object<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/pipeline/storage/status` | get_storage_status<br>api/v1/endpoints/pipeline.py:254 | — | 200 StorageStatusResponse | Truy vấn · chưa đo trực tiếp |
| GET `/pipeline/symbols/supported` | get_supported_symbols<br>api/v1/endpoints/pipeline.py:276 | — | 200 object | Truy vấn · chưa đo trực tiếp |
| POST `/pipeline/storage/initialize` | initialize_storage<br>api/v1/endpoints/pipeline.py:288 | use_minio boolean = true | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |

## backtesting

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/backtests/multi-symbol-report` | multi_symbol_report<br>api/v1/endpoints/backtesting.py:17 | strategy string = "ma_crossover" | 200 object<br>422 HTTPValidationError | B19 |
| GET `/backtests/limits` | backtest_limits<br>api/v1/endpoints/backtesting.py:94 | — | 200 object | G13 |
| POST `/backtests/run` | run_backtest<br>api/v1/endpoints/backtesting.py:124 | body BacktestRequest | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| POST `/backtests/walk-forward` | run_walk_forward<br>api/v1/endpoints/backtesting.py:136 | body WalkForwardRequest | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/backtests/history` | backtest_history<br>api/v1/endpoints/backtesting.py:179 | symbol string / null | 200 object<br>422 HTTPValidationError | Truy vấn · chưa đo trực tiếp |

## agent

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| POST `/agent/chat` | agent_chat<br>api/v1/endpoints/agent.py:40 | body ChatRequest | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| POST `/agent/chat/stream` | stream_chat<br>api/v1/endpoints/agent.py:52 | body ChatRequest | 200 tự do<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/agent/history/{session_id}` | agent_history<br>api/v1/endpoints/agent.py:85 | session_id* string | 200 object<br>422 HTTPValidationError | Hội thoại riêng · chưa đo trực tiếp |
| GET `/agent/sessions` | agent_sessions<br>api/v1/endpoints/agent.py:97 | — | 200 object<br>422 HTTPValidationError | Hội thoại riêng · chưa đo trực tiếp |
| DELETE `/agent/sessions/{session_id}` | delete_agent_session<br>api/v1/endpoints/agent.py:114 | session_id* string | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| PUT `/agent/messages/{message_id}/feedback` | rate_message<br>api/v1/endpoints/agent.py:126 | message_id* integer<br>body FeedbackRequest | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| DELETE `/agent/messages/{message_id}` | delete_agent_message<br>api/v1/endpoints/agent.py:140 | message_id* integer | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |

## data

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/data/stocks/supported` | get_supported_stocks<br>api/v1/endpoints/data.py:24 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| POST `/data/stocks/ingest` | ingest_stocks<br>api/v1/endpoints/data.py:35 | body [string] / null | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/data/stocks/{symbol}/latest` | get_stock_latest<br>api/v1/endpoints/data.py:62 | symbol* string | 200 object<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/data/stocks/{symbol}` | get_stock<br>api/v1/endpoints/data.py:79 | symbol* string | 200 object<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/data/fundamental/{symbol}` | get_fundamental<br>api/v1/endpoints/data.py:96 | symbol* string | 200 object<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| POST `/data/fundamental/ingest` | ingest_fundamental<br>api/v1/endpoints/data.py:109 | body [string] | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/data/macro/exchange-rate` | get_exchange_rate<br>api/v1/endpoints/data.py:134 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/data/macro/gold` | get_gold_price<br>api/v1/endpoints/data.py:146 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/data/macro/oil` | get_oil_price<br>api/v1/endpoints/data.py:158 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/data/macro/interest-rates` | get_interest_rates<br>api/v1/endpoints/data.py:170 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/data/macro/cpi` | get_cpi<br>api/v1/endpoints/data.py:184 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/data/macro/summary` | get_macro_summary<br>api/v1/endpoints/data.py:199 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| POST `/data/macro/ingest` | ingest_macro<br>api/v1/endpoints/data.py:210 | — | 200 object | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| POST `/data/ingest/all` | ingest_all<br>api/v1/endpoints/data.py:226 | — | 200 object | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |

## market

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/market/indices` | get_all_indices<br>api/v1/endpoints/market.py:29 | — | 200 tự do | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/indices/{symbol}` | get_index<br>api/v1/endpoints/market.py:39 | symbol* string<br>lookback_days integer ≥1 ≤365 = 30 | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/indices/{symbol}/summary` | get_index_summary<br>api/v1/endpoints/market.py:52 | symbol* string | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/indices/{symbol}/breadth` | get_market_breadth<br>api/v1/endpoints/market.py:63 | symbol* string | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/indices/sectors` | get_sector_performance<br>api/v1/endpoints/market.py:73 | — | 200 tự do | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/orderbook/{symbol}` | get_orderbook<br>api/v1/endpoints/market.py:88 | symbol* string<br>depth integer ≥1 ≤50 = 10 | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/trades/{symbol}` | get_recent_trades<br>api/v1/endpoints/market.py:121 | symbol* string<br>limit integer ≥1 ≤1000 = 100 | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/trades/{symbol}/summary` | get_trade_summary<br>api/v1/endpoints/market.py:135 | symbol* string | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/fundamental/{symbol}` | get_fundamental_metrics<br>api/v1/endpoints/market.py:148 | symbol* string | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/fundamental/{symbol}/income-statement` | get_income_statement<br>api/v1/endpoints/market.py:159 | symbol* string<br>years integer ≥1 ≤10 = 4 | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/fundamental/{symbol}/balance-sheet` | get_balance_sheet<br>api/v1/endpoints/market.py:173 | symbol* string<br>years integer ≥1 ≤10 = 4 | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/fundamental/{symbol}/cash-flow` | get_cash_flow<br>api/v1/endpoints/market.py:187 | symbol* string<br>years integer ≥1 ≤10 = 4 | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| GET `/market/fundamental/{symbol}/stored` | get_stored_fundamentals<br>api/v1/endpoints/market.py:202 | symbol* string | 200 tự do<br>422 HTTPValidationError | Tích hợp, tùy nguồn · chưa đo trực tiếp |

## quality

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/quality/gate` | quality_gate<br>api/v1/endpoints/quality.py:43 | run boolean = false | 200 object<br>422 HTTPValidationError | G11 |
| GET `/quality/gate/history` | quality_gate_history<br>api/v1/endpoints/quality.py:55 | limit integer ≥1 ≤100 = 30 | 200 object<br>422 HTTPValidationError | B18 |
| POST `/quality/gate/run` | run_quality_gate<br>api/v1/endpoints/quality.py:65 | symbols string / null | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| GET `/quality/batches` | batch_status<br>api/v1/endpoints/quality.py:88 | batch string / null | 200 object<br>422 HTTPValidationError | G12 |
| GET `/quality/lineage` | snapshot_lineage<br>api/v1/endpoints/quality.py:98 | batch* string<br>symbol* string độ dài ≥1 độ dài ≤32 | 200 object<br>422 HTTPValidationError | Truy vấn · chưa đo trực tiếp |
| GET `/quality/session` | session_trace<br>api/v1/endpoints/quality.py:109 | symbol* string<br>version string / null<br>session date / null | 200 object<br>422 HTTPValidationError | Z0, Z9 |

## admin

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/admin/auto-refresh/status` | get_status<br>api/v1/endpoints/admin.py:21 | — | 200 object | Tích hợp, tùy nguồn · chưa đo trực tiếp |
| POST `/admin/auto-refresh/run` | trigger_run<br>api/v1/endpoints/admin.py:38 | symbols string / null | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| POST `/admin/auto-refresh/cache/invalidate` | invalidate_cache<br>api/v1/endpoints/admin.py:63 | symbols string / null | 200 object<br>422 HTTPValidationError | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |
| POST `/admin/auto-refresh/storage/reconnect` | reconnect_storage<br>api/v1/endpoints/admin.py:102 | — | 200 object | Thay đổi trạng thái hoặc tính toán, chưa gọi · chưa đo trực tiếp |

## root

| Thao tác | Handler | Đầu vào | Trả về theo schema | Mẫu đo hoặc phạm vi |
|---|---|---|---|---|
| GET `/` | root<br>main.py:231 | — | 200 object | Truy vấn · chưa đo trực tiếp |

## Cấu trúc dữ liệu

| Schema | Thuộc tính hoặc lựa chọn |
|---|---|
| BacktestRequest | symbol* string độ dài ≥1 độ dài ≤16<br>strategy* string<br>start_date date-time / null<br>end_date date-time / null<br>initial_capital number ≤1000000000 >0 = 10000<br>transaction_fee number ≥0 ≤0.05 = 0.001<br>slippage number ≥0 ≤0.05 = 0.0005<br>short_window integer / null<br>long_window integer / null<br>rsi_period integer / null<br>lower_threshold number / null<br>upper_threshold number / null |
| ChatRequest | session_id* string độ dài ≥4 độ dài ≤64<br>message* string độ dài ≥1 độ dài ≤4000<br>symbol string độ dài ≤32 / null |
| FeedbackRequest | feedback* string up,down / null<br>reason string symbol,date,numbers,intent,other / null |
| HTTPValidationError | detail [ValidationError] |
| LayerInfoResponse | symbol* string<br>bronze* object<br>silver* object<br>gold* object<br>storage_backend* string |
| PipelineRunRequest | symbols [string] / null<br>use_minio boolean / null<br>skip_silver boolean = false<br>skip_gold boolean = false<br>interval string = "1d"<br>lookback_days integer ≥1 ≤3650 = 3650 |
| PipelineRunResponse | run_id* string<br>status* string<br>started_at* string<br>completed_at* string / null<br>bronze_records* integer<br>silver_records* integer<br>gold_records* integer<br>duplicates_removed* integer<br>invalid_records* integer<br>quality_score* number<br>symbols_processed* [string]<br>storage_backend* string<br>errors* [string]<br>warnings* [string] |
| PredictRequest | symbol* string độ dài ≥1 độ dài ≤16<br>model_name* string<br>horizon integer ≥1 ≤60 = 5 |
| StorageStatusResponse | backend* string<br>available* boolean<br>details object / null |
| TrainRequest | symbol* string độ dài ≥1 độ dài ≤16<br>model_name* string<br>horizon integer ≥1 ≤30 = 1<br>sequence_length integer / null<br>hidden_size integer / null<br>num_layers integer / null<br>epochs integer / null<br>arima_p integer / null<br>arima_d integer / null<br>arima_q integer / null |
| ValidationError | loc* [string / integer]<br>msg* string<br>type* string |
| WalkForwardRequest | symbol* string độ dài ≥1 độ dài ≤16<br>strategy* string<br>train_period_days integer ≥60 ≤730 = 180<br>test_period_days integer ≥10 ≤180 = 30<br>step_days integer ≥1 ≤180 = 20<br>start_date date-time / null<br>end_date date-time / null<br>initial_capital number ≤1000000000 >0 = 10000<br>transaction_fee number ≥0 ≤0.05 = 0.001<br>slippage number ≥0 ≤0.05 = 0.0005<br>short_window integer / null<br>long_window integer / null<br>rsi_period integer / null<br>lower_threshold number / null<br>upper_threshold number / null |
