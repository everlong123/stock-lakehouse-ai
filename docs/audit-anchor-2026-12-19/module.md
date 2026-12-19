# Danh mục mã nguồn · Anchor

Có 475 tệp theo bộ lọc ở 41 thư mục trong working tree. Cây này liệt kê các module chính dưới backend/app, backend/scripts, frontend/src, orchestration và scripts theo các đuôi Python, TS, TSX, JS, CSS, SQL, PowerShell, shell và YAML ở thư mục ứng dụng, Python ở backend/scripts. Danh mục dùng để định vị mã. Sự có mặt của tệp chưa xác nhận dịch vụ đang hoạt động. Không liệt kê môi trường ảo, thư viện cài đặt, dữ liệu người dùng, tài sản tĩnh và trọng số. Xem thêm [các nhóm pytest](kiem-thu-tu-dong.md) và [các handler của API](api.md).

| Thư mục | Số tệp | Tệp |
|---|---|---|
| backend/app | 2 | `__init__.py`, `main.py` |
| backend/app/agent | 23 | `__init__.py`, `agent.py`, `backtest_context.py`, `conversation.py`, `dialogue.py`, `domain.py`, `evidence.py`, `finance_guide.py`, `guardrails.py`, `intent.py`, `learning.py`, `llm_client.py`, `markdown_normalizer.py`, `markets.py`, `memory.py`, `orchestration.py`, `prompts.py`, `retrieval.py`, `review.py`, `semantic.py`, `simulation.py`, `tool_registry.py`, `usage.py` |
| backend/app/agent/tools | 6 | `__init__.py`, `fundamental_tools.py`, `global_tools.py`, `stock_tools.py`, `system_tools.py`, `walkforward_tools.py` |
| backend/app/api | 2 | `__init__.py`, `dependencies.py` |
| backend/app/api/v1 | 2 | `__init__.py`, `router.py` |
| backend/app/api/v1/endpoints | 14 | `__init__.py`, `admin.py`, `agent.py`, `backtesting.py`, `dashboard.py`, `data.py`, `forecasting.py`, `global_forecasts.py`, `health.py`, `indicators.py`, `market.py`, `pipeline.py`, `quality.py`, `stocks.py` |
| backend/app/backtesting | 11 | `__init__.py`, `benchmark.py`, `engine.py`, `metrics.py`, `portfolio.py`, `simulator.py`, `strategy_base.py`, `strategy_catalog.py`, `trade.py`, `walk_forward.py`, `worker.py` |
| backend/app/backtesting/strategies | 3 | `__init__.py`, `ma_crossover.py`, `rsi_strategy.py` |
| backend/app/core | 11 | `__init__.py`, `config.py`, `constants.py`, `data_integrity.py`, `exceptions.py`, `heavy_worker.py`, `logging_config.py`, `quality_gate.py`, `request_gate.py`, `security.py`, `seeding.py` |
| backend/app/data_sources | 16 | `__init__.py`, `alpha_vantage_provider.py`, `base.py`, `enhanced_fundamental_provider.py`, `factory.py`, `finnhub_provider.py`, `macro_provider.py`, `market_index_provider.py`, `multi_source.py`, `orderbook_provider.py`, `ssi_vn_provider.py`, `stooq_provider.py`, `time_utils.py`, `web_scraper_provider.py`, `yahoo_http_provider.py`, `yfinance_python_provider.py` |
| backend/app/database | 3 | `__init__.py`, `base.py`, `session.py` |
| backend/app/database/models | 8 | `__init__.py`, `agent_conversation.py`, `backtest_run.py`, `model_run.py`, `pipeline_run.py`, `prediction.py`, `prediction_revision.py`, `user.py` |
| backend/app/database/repositories | 6 | `__init__.py`, `backtest_repository.py`, `conversation_repository.py`, `model_repository.py`, `pipeline_repository.py`, `prediction_repository.py` |
| backend/app/features | 9 | `__init__.py`, `advanced_features.py`, `feature_engineering.py`, `macro_features.py`, `price_features.py`, `target_features.py`, `technical_features.py`, `universe_panel.py`, `universe_snapshot.py` |
| backend/app/forecasting | 19 | `__init__.py`, `arima.py`, `base.py`, `dataset.py`, `evaluator.py`, `global_lstm.py`, `light_forecast.py`, `linear_regression.py`, `lstm.py`, `lstm_network.py`, `model_registry.py`, `multistep.py`, `path_replay.py`, `predictor.py`, `preprocessing.py`, `sessions.py`, `trainer.py`, `uncertainty.py`, `universe_training.py` |
| backend/app/indicators | 7 | `__init__.py`, `bollinger.py`, `ema.py`, `macd.py`, `rsi.py`, `service.py`, `sma.py` |
| backend/app/lakehouse | 26 | `__init__.py`, `bronze.py`, `catalog.py`, `compaction.py`, `contracts.py`, `dedupe.py`, `exchange_timezone.py`, `forming_bar.py`, `frame_cache.py`, `fundamentals_silver.py`, `gold.py`, `gold_schema.py`, `local_storage.py`, `market_hours.py`, `minio_storage.py`, `parallel_write.py`, `parquet_manager.py`, `pipeline.py`, `plausibility.py`, `scale_repair.py`, `session.py`, `silver.py`, `spark_session.py`, `storage_base.py`, `storage_factory.py`, `versioning.py` |
| backend/app/pipelines | 3 | `__init__.py`, `orchestrator.py`, `worker.py` |
| backend/app/schemas | 8 | `__init__.py`, `agent.py`, `backtesting.py`, `common.py`, `dashboard.py`, `forecasting.py`, `indicator.py`, `stock.py` |
| backend/app/services | 27 | `__init__.py`, `agent_service.py`, `auto_refresh.py`, `backtest_service.py`, `batch_flow.py`, `crawler_service.py`, `dashboard_service.py`, `data_ingestion_service.py`, `forecast_availability.py`, `forecast_backfill.py`, `forecast_scoring.py`, `forecasting_service.py`, `global_publication.py`, `global_screen.py`, `indicator_service.py`, `market_service.py`, `next_session_forecast.py`, `pipeline_service.py`, `publication_quality.py`, `quality_gate_service.py`, `session_repair.py`, `session_trace.py`, `snapshot_status.py`, `symbol_catalog.py`, `universe_forecast.py`, `verified_publications.py`, `walk_forward_report_service.py` |
| backend/scripts | 156 | `_e2e_defense_smoke.py`, `agent_holdout.py`, `agent_quality.py`, `analyze_ohlc.py`, `audit_agent.py`, `audit_agent_symbol_smoke.py`, `audit_dashboard_verification.py`, `audit_forecast_direction.py`, `audit_forecast_settlement.py`, `audit_global_forecast_inputs.py`, `audit_layer_coverage.py`, `audit_live_universe.py`, `audit_ohlcv.py`, `audit_retention.py`, `audit_symbol_capabilities.py`, `audit_universe_coverage.py`, `audit_vn_dedupe.py`, `backfill_forecast_ledger.py`, `backfill_global.py`, `backfill_gold.py`, `backfill_missing_days.py`, `backfill_silver_gold.py`, `backfill_thin_history.py`, `backup_bronze.py`, `benchmark_agent.py`, `benchmark_flow.py`, `benchmark_forecast_panel.py`, `benchmark_pipeline.py`, `benchmark_scale.py`, `bootstrap_infrastructure.py`, `build_global_training_panel.py`, `build_universe_gold.py`, `check_agent_name.py`, `check_api_sessions.py`, `check_backtest_params.py`, `check_brand_mark.py`, `check_coverage.py`, `check_day_coverage.py`, `check_dead_symbols.py`, `check_epoch_symbols.py`, `check_epoch_timestamps.py`, `check_forecast_shape.py`, `check_gap_rule_collisions.py`, `check_latest_date.py`, `check_layer_divergence.py`, `check_max_trade_date.py`, `check_minio_api.py`, `check_missing_symbols.py`, `check_mysql_counts.py`, `check_stale_banner.py`, `check_thesis_markdown.py`, `check_thesis_style.py`, `check_universe_alive.py`, `check_unserved_symbols.py`, `check_vn_data_loss.py`, `classify_mismatches.py`, `collect_universe_sectors.py`, `count_layer_objects.py`, `diagnose_calendar_gaps.py`, `diagnose_dst_stamps.py`, `diagnose_duplicates.py`, `diagnose_gold_calendar.py`, `diagnose_lstm_saturation.py`, `diagnose_missing_day.py`, `diagnose_row_sources.py`, `diagnose_silver_calendar.py`, `e2e_api_check.py`, `e2e_edge_check.py`, `e2e_feature_check.py`, `e2e_ui_check.py`, `e2e_web_check.py`, `e2e_write_check.py`, `evaluate_agent.py`, `evaluate_market_context.py`, `experiment_cross_sectional.py`, `experiment_lstm_scalers.py`, `experiment_predictable_targets.py`, `fast_cross_sectional.py`, `ingest_all.py`, `ingest_historical.py`, `ingest_vn.py`, `init_database.py`, `inspect_layer_divergence.py`, `inspect_stored_rows.py`, `manage_snapshot.py`, `measure_forecast_bias.py`, `measure_forecast_shape.py`, `measure_lstm_drift.py`, `measure_lstm_ratio.py`, `measure_lstm_scaler.py`, `measure_parallel_training.py`, `probe_ceiling_across_symbols.py`, `probe_forecast_ceiling.py`, `probe_incremental.py`, `probe_mysql.py`, `probe_read_recovery.py`, `probe_writers.py`, `probe_yahoo_period_boundary.py`, `publish_forecasts.py`, `purge_epoch_partitions.py`, `purge_fabricated_rows.py`, `purge_fake_predictions.py`, `purge_implausible_bronze.py`, `purge_impossible_predictions.py`, `purge_symbol_bronze_junk.py`, `read_lineage.py`, `rebuild_gold.py`, `reduce_em_dash.py`, `rehearse_daily.py`, `rehearse_outage.py`, `reingest_window.py`, `relay_diag.py`, `relay_ports.py`, `repair_bronze.py`, `repair_live_universe.py`, `repair_prediction_scores.py`, `repair_sessions.py`, `replay_local.py`, `replay_minio.py`, `replay_provider_for_day.py`, `report_forecast_panel.py`, `resume_backfill.py`, `run_agent.py`, `run_multi_symbol_walkforward.py`, `run_pipeline.py`, `run_scheduled_job.py`, `run_spark_pipeline.py`, `scan_divergence_fast.py`, `schedule_batch.py`, `seed_database.py`, `setup_agent_embeddings.py`, `show_multibar_days.py`, `smoke_all_routes.py`, `start_relay.py`, `sync_models_to_vps.py`, `test_alpha_vs_beta.py`, `test_cross_sectional.py`, `test_signal_as_strategy.py`, `trace_forecast_settlement.py`, `train_global_lstm.py`, `train_models.py`, `train_representative_models.py`, `train_universe.py`, `transform_to_silver.py`, `update_thesis_results.py`, `validate_cross_sectional_signal.py`, `validate_session_fix.py`, `validate_uncertainty.py`, `verify_against_source.py`, `verify_cross_sectional.py`, `verify_latest_fast_path.py`, `verify_layers.py`, `verify_thesis_numbers.py`, `verify_vn_signal.py`, `verify_windowed_stats.py`, `walk_forward_alpha.py` |
| frontend/src | 4 | `App.tsx`, `index.css`, `main.tsx`, `vite-env.d.ts` |
| frontend/src/api | 8 | `agent.ts`, `backtesting.ts`, `client.ts`, `forecasting.ts`, `indicators.ts`, `quality.ts`, `snapshots.ts`, `stocks.ts` |
| frontend/src/components/agent | 5 | `AnswerFeedback.tsx`, `ChatBox.tsx`, `ChatMessage.tsx`, `Markdown.tsx`, `ToolCallDisplay.tsx` |
| frontend/src/components/backtesting | 6 | `BacktestParameterForm.tsx`, `ExcessReturnHistogram.tsx`, `MultiSymbolWalkForward.tsx`, `SingleSymbolBacktest.tsx`, `SingleSymbolWalkForward.tsx`, `VerdictPanel.tsx` |
| frontend/src/components/charts | 8 | `CandlestickChart.tsx`, `DashboardCharts.tsx`, `EquityCurve.tsx`, `ForecastChart.tsx`, `IndicatorChart.tsx`, `PriceChart.tsx`, `VerifiedForecastChart.tsx`, `chartStyles.ts` |
| frontend/src/components/common | 22 | `BarIntervalSelector.tsx`, `BrandMark.tsx`, `ChartTimeControls.tsx`, `ChartViewToggle.tsx`, `DataTable.tsx`, `Details.tsx`, `EmptyState.tsx`, `ErrorBoundary.tsx`, `ErrorState.tsx`, `Explainer.tsx`, `KeyStatistics.tsx`, `Loading.tsx`, `PageHeader.tsx`, `Panel.tsx`, `PriceMovement.tsx`, `QuoteHeader.tsx`, `ReadingGuide.tsx`, `Sparkline.tsx`, `SubTabs.tsx`, `SymbolSearch.tsx`, `ThemeToggle.tsx`, `TimeRangeSelector.tsx` |
| frontend/src/components/dashboard | 4 | `LakehouseWatchlist.tsx`, `MetricCard.tsx`, `NextSessionCard.tsx`, `RecentActivity.tsx` |
| frontend/src/components/forecasting | 6 | `ForecastBaselinePanel.tsx`, `ForecastPathReplay.tsx`, `ForecastUncertaintyPanel.tsx`, `ForecastVerification.tsx`, `GoldContext.tsx`, `PublishedForecastComparison.tsx` |
| frontend/src/components/layout | 4 | `Header.tsx`, `MainLayout.tsx`, `MarketTape.tsx`, `NavBar.tsx` |
| frontend/src/components/market | 1 | `SymbolUniverse.tsx` |
| frontend/src/components/quality | 4 | `PipelineStatus.tsx`, `QualityGatePanel.tsx`, `SessionTrace.tsx`, `SnapshotPanel.tsx` |
| frontend/src/components/ui | 5 | `badge.tsx`, `button.tsx`, `checkbox.tsx`, `input.tsx`, `select.tsx` |
| frontend/src/hooks | 7 | `useBacktest.ts`, `useForecast.ts`, `useMarket.tsx`, `useMarketBusy.ts`, `useStocks.ts`, `useTheme.tsx`, `useWatchlist.ts` |
| frontend/src/lib | 4 | `i18n.tsx`, `publication.ts`, `stockScreen.ts`, `utils.ts` |
| frontend/src/pages | 9 | `AIAgent.tsx`, `Backtesting.tsx`, `Dashboard.tsx`, `Forecasting.tsx`, `GlobalForecasts.tsx`, `MarketData.tsx`, `StockScreener.tsx`, `SystemStatus.tsx`, `TechnicalAnalysis.tsx` |
| frontend/src/types | 4 | `agent.ts`, `backtesting.ts`, `forecasting.ts`, `stock.ts` |
| frontend/src/utils | 6 | `backtestLabels.ts`, `constants.ts`, `forecastComparison.ts`, `format.ts`, `priceMovement.ts`, `resample.ts` |
| orchestration | 2 | `bootstrap.py`, `status.py` |
| orchestration/dags | 2 | `lakehouse_daily.py`, `lakehouse_replay.py` |
| scripts | 2 | `_agent_preview.py`, `wsl-command.ps1` |

## Mốc đối chiếu mã

Trích định nghĩa mức module từ phần mã đã thu thập. Số dòng là vị trí tại đợt audit. Danh sách này không tính các phương thức trong lớp, tệp trống hoặc các hàm chưa được trích nguồn.

| Tệp | Định nghĩa và dòng |
|---|---|
| backend/app/agent/agent.py | _describe_trend:74, StockAnalysisAgent:79, _ranking_reply:614, _guide_reply:701, _clarify:708, _guard_clarification:714, _is_valid_ticker:727, _stock_opinion:783, _opinion_target:816, _unknown_target:830, _ask_code:860, _comparison_pair:889, _compare_quotes:908, _extract_symbol:952, _ticker_pattern:998, _mentions_symbol:1003, _has_finance_intent:1018, _is_pure_finance_intent:1074, _has_project_intent:1142, _handle_project_question:1159, _render_project_answer:1251, _project_suggestions:1430, _render_local_answer:1441, _greeting_suggestions:1598, _fallback_suggestions:1608, _follow_up_suggestions:1618 |
| backend/app/agent/backtest_context.py | Run:15, snapshot:32, verified_run:41, recent_run:78, money:97, comparison:102, review:118 |
| backend/app/agent/conversation.py | capability_reply:10, conversational_reply:38, _time_matches:75, today_vn:87, has_time_reference:92, time_correction:98, without_time_reference:114, quote_time:126 |
| backend/app/agent/dialogue.py | instruments:19, prior_instruments:33, clarify:41, resolve_references:56, prior_date:115, comparison:124 |
| backend/app/agent/evidence.py | day:16, validate:22, reconcile:98, checked_summary:135 |
| backend/app/agent/finance_guide.py | fold_text:55, guide_request:65, related_questions:117, number_vi:134, explain_rsi:141 |
| backend/app/agent/guardrails.py | IntentDecision:23, _candidate_tickers:86, decide:104, clarification:141 |
| backend/app/agent/intent.py | _index:36, nearest:45, knowledge:67 |
| backend/app/agent/learning.py | clean:36, _shape:41, rules:73, Lookup:96, _neighbor:134, _guide_lesson:152, resolve:172 |
| backend/app/agent/llm_client.py | _throttle:67, _is_hard_quota_error:111, _is_transient_error:124, _backoff_delay:153, _short:176, _is_timeout_reason:186, _gemini_model_candidates:219, _parse_gemini_response:232, LLMClient:261, _convert_to_gemini_contents:512, _convert_to_gemini_tools:580, _clean_schema:604 |
| backend/app/agent/markdown_normalizer.py | _fix_bold_spacing:45, _table_to_bullets:56, normalize_markdown:92 |
| backend/app/agent/markets.py | named_indexes:34, _without_date:40, parse_market:46, _reply:66, ask_index:71, index_quote:76, _count_changes:104, _breadth:120, route_market:139 |
| backend/app/agent/memory.py | _client:21, compact:30, _row_context:67, read_context:87, resolve:116 |
| backend/app/agent/orchestration.py | deep_request:27, forecast_args:38, general_news:56, required_calls:61, merge_plan:94, retrieve:138, plan_with_gemini:165, generate:194 |
| backend/app/agent/retrieval.py | SearchInput:26, terms:40, HybridIndex:48, _index:136, search_documents:170, render_documents:198 |
| backend/app/agent/review.py | recovered:16, alternatives:24, review:46, missing_symbols:83 |
| backend/app/agent/semantic.py | _load:20, _encode:36, _close:67, encode:73 |
| backend/app/agent/simulation.py | _capital_text:53, _amount_only:60, _continue_backtest:73, prepare_simulation:130, capital_for:207, describe_simulation:249 |
| backend/app/agent/tool_registry.py | openai_tools:163, execute_tool:187 |
| backend/app/agent/tools/fundamental_tools.py | FundamentalMetricsInput:15, IncomeStatementInput:21, BalanceSheetInput:27, CashFlowInput:33, MarketIndexInput:39, OrderBookInput:44, get_fundamental_metrics:50, get_income_statement:58, get_balance_sheet:76, get_cash_flow:94, get_market_index:112, get_orderbook:127 |
| backend/app/agent/tools/global_tools.py | UniverseQuery:14, RelativeQuery:20, VolumeQuery:25, prospects:30, relative:35, liquidity:40, NewsQuery:45, market_news:51, render_global:77 |
| backend/app/agent/tools/stock_tools.py | StockQueryInput:22, HistoricalQuoteInput:29, StockQueryOutput:37, IndicatorInput:48, IndicatorOutput:55, ForecastInput:69, ForecastOutput:78, CompareInput:100, CompareOutput:106, BacktestInput:115, BacktestOutput:123, MarketSummaryInput:153, MarketSummaryOutput:160, _normalize_symbol:170, _evidence:188, query_stock_data:193, query_historical_price:213, calculate_indicators:249, forecast_stock:271, compare_five_session_paths:329, compare_models:341, run_backtest:360, get_market_summary:397 |
| backend/app/agent/tools/system_tools.py | PublicGuideInput:49, get_public_guide:55, SymbolsInfoInput:60, TrainedModelsInput:69, SystemArchitectureInput:78, StorageStatsInput:86, _safe_count:97, _models_root:107, _discover_trained_symbols:119, _summarise_trained_models:143, get_symbols_info:165, get_trained_models:223, get_system_architecture:288, get_storage_stats:380 |
| backend/app/agent/tools/walkforward_tools.py | WalkForwardInput:15, run_walk_forward:24 |
| backend/app/agent/usage.py | record:10, track:24 |
| backend/app/api/dependencies.py | get_db:24, get_market_service:47, get_indicator_service:52, get_forecasting_service:57, get_backtest_service:62, get_walk_forward_service:67, get_dashboard_service:72, get_pipeline_service:77, get_agent_service:82 |
| backend/app/api/v1/endpoints/admin.py | get_status:21, trigger_run:38, invalidate_cache:63, reconnect_storage:102 |
| backend/app/api/v1/endpoints/agent.py | chat_owner:27, agent_chat:40, stream_chat:52, agent_history:85, agent_sessions:97, delete_agent_session:114, rate_message:126, delete_agent_message:140 |
| backend/app/api/v1/endpoints/backtesting.py | multi_symbol_report:17, backtest_limits:94, run_backtest:124, run_walk_forward:136, backtest_history:179 |
| backend/app/api/v1/endpoints/dashboard.py | get_dashboard:18 |
| backend/app/api/v1/endpoints/data.py | get_supported_stocks:24, ingest_stocks:35, get_stock_latest:62, get_stock:79, get_fundamental:96, ingest_fundamental:109, get_exchange_rate:134, get_gold_price:146, get_oil_price:158, get_interest_rates:170, get_cpi:184, get_macro_summary:199, ingest_macro:210, ingest_all:226 |
| backend/app/api/v1/endpoints/forecasting.py | require_training_access:20, train_forecast:29, predict_forecast:40, forecast_path_replay:49, compare_forecast:57, next_session_forecast:68, store_next_session_forecast:87, published_forecasts:107, verified_symbol_forecasts:203, forecast_accuracy:217, _empty_summary:337, _summarise:356, _is_impossible_row:467, symbol_forecast_accuracy:481, score_pending_forecasts:493 |
| backend/app/api/v1/endpoints/global_forecasts.py | global_forecasts:10, context:21, global_status:28 |
| backend/app/api/v1/endpoints/health.py | health:41, system_status:48, _airflow_status:134, _quality_gate_status:147, _compute_layer_counts:178, _compute_layer_counts_subprocess:212, _compute_layer_counts_inprocess:238, _schedule_refresh:273, _layer_counts:316, _layer_counts_snapshot:321, warm_layer_counts:363, _persist_counts:383, _load_persisted_counts:393, restore_layer_counts:414, _last_pipeline_run:433 |
| backend/app/api/v1/endpoints/indicators.py | get_indicators:15 |
| backend/app/api/v1/endpoints/market.py | get_all_indices:29, get_index:39, get_index_summary:52, get_market_breadth:63, get_sector_performance:73, get_orderbook:88, get_recent_trades:121, get_trade_summary:135, get_fundamental_metrics:148, get_income_statement:159, get_balance_sheet:173, get_cash_flow:187, get_stored_fundamentals:202, _jsonable:260 |
| backend/app/api/v1/endpoints/pipeline.py | PipelineRunRequest:30, PipelineRunResponse:72, LayerInfoResponse:92, StorageStatusResponse:103, run_lakehouse_pipeline:116, get_pipeline_run:162, get_layer_info:181, get_lakehouse_data:199, get_storage_status:254, get_supported_symbols:276, initialize_storage:288 |
| backend/app/api/v1/endpoints/quality.py | quality_gate:43, quality_gate_history:55, run_quality_gate:65, batch_status:88, snapshot_lineage:98, session_trace:109 |
| backend/app/api/v1/endpoints/stocks.py | _available_symbols:42, get_symbols:50, get_tape:86, compare_symbols:171, symbol_stats:310, get_stock:417, get_latest:455, download_csv:462 |
| backend/app/backtesting/benchmark.py | buy_and_hold_signal:46, run_buy_and_hold:70 |
| backend/app/backtesting/engine.py | _validate_parameters:22, BacktestEngine:56 |
| backend/app/backtesting/metrics.py | compute_metrics:13, drawdown_series:81 |
| backend/app/backtesting/portfolio.py | Portfolio:17 |
| backend/app/backtesting/simulator.py | _extract:32, simulate:48 |
| backend/app/backtesting/strategies/ma_crossover.py | MACrossoverStrategy:12 |
| backend/app/backtesting/strategies/rsi_strategy.py | RSIStrategy:13 |
| backend/app/backtesting/strategy_base.py | BaseStrategy:11 |
| backend/app/backtesting/strategy_catalog.py | ParameterSpec:47, StrategySpec:78, get_strategy:185, parameter_keys:198, default_parameters:205, collect_parameters:215, validate_parameters:251, _check_cross_field_rule:305, catalog_payload:330 |
| backend/app/backtesting/trade.py | Trade:12 |
| backend/app/backtesting/walk_forward.py | WalkForwardWindow:39, WalkForwardResult:63, WalkForwardValidator:107, _std:825 |
| backend/app/backtesting/worker.py | run_walk_forward_job:28, run_backtest_job:70 |
| backend/app/core/config.py | Settings:70, get_settings:372 |
| backend/app/core/constants.py | configured_universe:760, require_supported_symbol:781, currency_for_symbol:855, yahoo_ticker:909 |
| backend/app/core/data_integrity.py | is_fabricated_symbol:82, describe_fabricated_symbol:91, is_impossible_price:148, describe_impossible_price:191 |
| backend/app/core/exceptions.py | StockLakehouseError:9, DataSourceError:21, DataValidationError:30, StorageError:39, DatabaseError:48, ModelTrainingError:57, PredictionError:81, BacktestError:90, AgentError:99, AgentTimeoutError:108, LLMTimeoutError:124, NotFoundError:139 |
| backend/app/core/heavy_worker.py | _available_memory_mb:111, _affordable_workers:146, _build_pool:185, get_pool:196, _discard_pool:232, shutdown_pool:249, run_in_process:262 |
| backend/app/core/logging_config.py | _wrap_emit:20, _SafeRotatingFileHandler:45, _resolve_log_path:112, setup_logging:140, get_logger:200 |
| backend/app/core/quality_gate.py | CheckResult:100, QualityGateReport:136, _worst:169, lakehouse_symbols:193, partition_index:218, _window_keys:265, check_plausibility:308, _session_closes:356, _session_bars:409, _layer_closes:473, _three_indexes:502, check_layer_agreement:521, check_integrity:634, _integrity_reasons:730, check_freshness:779, check_source_agreement:881, _unexplained_disagreements:1033, check_forming_snapshots:1072, _next_batch:1195, check_against_provider:1220, _stored_closes:1417, _is_forming_snapshot:1443, _stored_bars:1490, run_gate:1538 |
| backend/app/core/request_gate.py | request_started:54, request_finished:63, in_flight:73, user_active:81, wait_while_user_active:99 |
| backend/app/core/seeding.py | set_global_seed:12 |
| backend/app/data_sources/alpha_vantage_provider.py | AlphaVantageProvider:27 |
| backend/app/data_sources/base.py | exclude_flat_placeholders:12, StockDataProvider:22 |
| backend/app/data_sources/enhanced_fundamental_provider.py | FinancialMetrics:22, EnhancedFundamentalProvider:62 |
| backend/app/data_sources/factory.py | get_data_provider:37 |
| backend/app/data_sources/finnhub_provider.py | FinnhubProvider:29 |
| backend/app/data_sources/macro_provider.py | MacroDataProvider:19 |
| backend/app/data_sources/market_index_provider.py | MarketIndexProvider:19 |
| backend/app/data_sources/multi_source.py | _is_fatal_provider_error:63, MultiSourceProvider:95, build_default_adapter:258 |
| backend/app/data_sources/orderbook_provider.py | OrderBookEntry:20, OrderBook:29, Trade:43, OrderBookProvider:55 |
| backend/app/data_sources/ssi_vn_provider.py | SSIVNProvider:59 |
| backend/app/data_sources/stooq_provider.py | StooqProvider:31 |
| backend/app/data_sources/time_utils.py | as_utc:29, to_unix:42, to_date_str:49, to_ymd:60, utc_today:66 |
| backend/app/data_sources/web_scraper_provider.py | StockScraperProvider:23 |
| backend/app/data_sources/yahoo_http_provider.py | YahooHttpProvider:28 |
| backend/app/data_sources/yfinance_python_provider.py | _safe_yfinance_import:36, YFinancePythonProvider:51 |
| backend/app/database/models/agent_conversation.py | AgentConversation:15, AgentQualityDaily:44 |
| backend/app/database/models/backtest_run.py | BacktestRun:14 |
| backend/app/database/models/model_run.py | ModelRun:14 |
| backend/app/database/models/pipeline_run.py | PipelineRun:14 |
| backend/app/database/models/prediction_revision.py | PredictionRevision:13 |
| backend/app/database/models/prediction.py | Prediction:50 |
| backend/app/database/models/user.py | User:14 |
| backend/app/database/repositories/backtest_repository.py | BacktestRepository:14 |
| backend/app/database/repositories/conversation_repository.py | _truncate:15, ConversationRepository:31 |
| backend/app/database/repositories/model_repository.py | ModelRepository:16 |
| backend/app/database/repositories/pipeline_repository.py | PipelineRepository:14 |
| backend/app/database/repositories/prediction_repository.py | PredictionRepository:23, _utc_naive:594, _reference_ratio:603, _within_reference_factor:628, _beyond_reference_factor:634 |
| backend/app/features/advanced_features.py | add_advanced_indicators:21, stochastic_oscillator:58, cci:79, williams_r:101, atr:120, keltner_channel:138, adx:170, aroon:204, obv:225, vwap:245, mfi:262, ichimoku:288, supertrend:319, detect_candlestick_patterns:366, add_candlestick_features:425, add_volume_profile_features:440, add_composite_signals:472 |
| backend/app/features/feature_engineering.py | build_gold_features:46, build_gold_features_simple:123, drop_warmup_rows:130 |
| backend/app/features/macro_features.py | uses_us_close:13, _us_close:18, add_market_asof_features:25, add_macro_features:76, add_sector_features:115, add_market_regime_features:150, add_correlation_features:199, MacroFeatureBuilder:238 |
| backend/app/features/price_features.py | add_price_features:10 |
| backend/app/features/target_features.py | add_target_features:10 |
| backend/app/features/technical_features.py | add_technical_features:11 |
| backend/app/features/universe_panel.py | confirmed_bars:13, symbol_features:22, bar_features:28, market_features:63, sector_features:94 |
| backend/app/features/universe_snapshot.py | select_inputs:22, monthly_panel:61, read_panel:98, daily_features:146, refresh_sessions:161, assert_replay_equal:187, build:197, persist_daily:240 |
| backend/app/forecasting/arima.py | ARIMAForecastModel:22 |
| backend/app/forecasting/base.py | BaseForecastModel:14 |
| backend/app/forecasting/dataset.py | SequenceDataset:10 |
| backend/app/forecasting/evaluator.py | mean_absolute_error:10, root_mean_squared_error:18, mean_absolute_percentage_error:26, directional_accuracy:35, evaluate_forecast:52 |
| backend/app/forecasting/global_lstm.py | encode:19, GlobalLSTM:31, loss:52, targets:71, Samples:91, train:131, forecast:181 |
| backend/app/forecasting/light_forecast.py | _reference_close:53, session_date:64, describe_input_lag:78, staleness_days:94, future_series:180, next_point:215, _arima_future:277, _fitted_through:338 |
| backend/app/forecasting/linear_regression.py | LinearRegressionForecastModel:24 |
| backend/app/forecasting/lstm_network.py | LSTMNetwork:10 |
| backend/app/forecasting/lstm.py | LSTMForecastModel:28 |
| backend/app/forecasting/model_registry.py | _lazy_load_lstm:24, model_directory:34, save_registry_record:45, load_registry_record:55, load_model:78, load_evaluation_model:97, list_trained_models:120 |
| backend/app/forecasting/multistep.py | _feature_columns:86, _prediction_offset:95, _recompute_indicators:109, _last_prediction:162, forecast_ahead:217, holdout_history:333 |
| backend/app/forecasting/path_replay.py | _paths:22, _add_saved_paths:46, _summary:88, path_replay:109 |
| backend/app/forecasting/predictor.py | _arima_history:33, _arima_test_start:92, _holdout_window:105, predict_symbol:129, _build_uncertainty:343, _score_baseline:497, _score_history:556 |
| backend/app/forecasting/preprocessing.py | TimeSeriesSplit:15, chronological_split:27 |
| backend/app/forecasting/sessions.py | _as_date:145, _occurrence_index:161, _is_last_occurrence:167, _nth_weekday:174, _candidate_rules:201, TradingCalendar:220, _modal:769, _weekdays_of:778, build_calendar:791, future_session_timestamps:805, _today:852, _now:858, _combine:863 |
| backend/app/forecasting/trainer.py | _reject_contaminated_history:32, _prepare_supervised:87, _truncate_to:103, train_model:127 |
| backend/app/forecasting/uncertainty.py | build_scenario_paths:99, collect_residuals:141, _quantiles:167, build_band:188, compare_with_baseline:309 |
| backend/app/forecasting/universe_training.py | TrainingSummary:81, list_gold_symbols:101, train_universe:123, _has_fresh_model:223 |
| backend/app/indicators/bollinger.py | bollinger_bands:11 |
| backend/app/indicators/ema.py | ema:9 |
| backend/app/indicators/macd.py | macd:11 |
| backend/app/indicators/rsi.py | rsi:10 |
| backend/app/indicators/service.py | _scalar:17, IndicatorConfig:39, _resume:65, add_indicators:85, describe_indicators:136 |
| backend/app/indicators/sma.py | sma:9 |
| backend/app/lakehouse/bronze.py | symbol_prefix:43, _new_observations:55, BronzeLayer:79, _count_restated_rows:663 |
| backend/app/lakehouse/catalog.py | utcnow:64, enabled:68, batch_id:72, database:76, current:82, begin:87, publish:103, resolve:143, _approved:174, pin:179, record_evidence:192 |
| backend/app/lakehouse/compaction.py | compact_years:9 |
| backend/app/lakehouse/contracts.py | instrument:37, sessions_due:44, confirmed:54, _row_hashes:73, digest:82, inference_features:92, validate_features:96, _same_wilder_state:111, verify_prior:137, compute:147 |
| backend/app/lakehouse/dedupe.py | _is_utc:94, trading_day:102, session_stamp:120, _payload_matches:128, _payload_matches_arrays:151, find_same_bar_duplicates:176, dedupe_same_bars:331 |
| backend/app/lakehouse/exchange_timezone.py | exchange_timezone:65, session_day_of:86, session_days:115 |
| backend/app/lakehouse/forming_bar.py | forming_snapshot_reason:119, find_forming_snapshots:207 |
| backend/app/lakehouse/frame_cache.py | FrameCache:82, get_cached:187, put_cached:193, invalidate_cached:199, clear_cached:205, cached_read:211, warm_cache:232 |
| backend/app/lakehouse/fundamentals_silver.py | FundamentalsSilverLayer:20 |
| backend/app/lakehouse/gold_schema.py | describe:33, evolution:47, verify:55 |
| backend/app/lakehouse/gold.py | GoldLayer:27 |
| backend/app/lakehouse/local_storage.py | _atomic_destination:37, LocalStorageBackend:49 |
| backend/app/lakehouse/market_hours.py | market_for_symbol:35, session_bounds:46, _venue_bounds:56 |
| backend/app/lakehouse/minio_storage.py | _is_connection_reset:63, MinioStorageBackend:82 |
| backend/app/lakehouse/parallel_write.py | write_partitions_concurrently:46 |
| backend/app/lakehouse/parquet_manager.py | partition_relative_path:12, add_partition_columns:21, split_by_partition:33, partition_month:52, filter_keys_by_window:68, partitions_from:118 |
| backend/app/lakehouse/pipeline.py | PipelineConfig:55, PipelineRun:78, LakehousePipeline:125, run_pipeline:413 |
| backend/app/lakehouse/plausibility.py | PlausibilityReport:175, _effective_floor:198, _reason_for:258, _magnitude_reason:300, screen_batch:370 |
| backend/app/lakehouse/scale_repair.py | ScaleDiscontinuity:142, ScaleReport:168, detect_scale_discontinuity:197, contaminated_symbols:270, detect_scale_span:289, is_scale_contaminated:349 |
| backend/app/lakehouse/session.py | _is_daily_bar_source:109, _modal_stamp:117, _is_already_one_row_per_day:138, _aggregate_intraday:177, _canonicalize_daily_only:202, canonicalize_daily_sessions:275, inclusive_date_end:475, as_utc_timestamp:485, slice_window:507, session_date:556, newest_bar_session_close:607 |
| backend/app/lakehouse/silver.py | SilverLayer:28 |
| backend/app/lakehouse/spark_session.py | spark_enabled:18, get_spark_session:25 |
| backend/app/lakehouse/storage_base.py | StorageBackend:13, dataframe_to_parquet_bytes:135, parquet_bytes_to_dataframe:145 |
| backend/app/lakehouse/storage_factory.py | get_storage_backend:24, reset_storage_backend_cache:89 |
| backend/app/lakehouse/versioning.py | new_run_id:10, source_versions:16, input_ranges:24 |
| backend/app/main.py | _np_safe_encode:25, lifespan:92, track_inflight_requests:172, api_error:190, http_error:198, invalid_request:204, domain_exception_handler:215, unhandled_exception_handler:223, root:231 |
| backend/app/pipelines/orchestrator.py | ingest_symbol:42, validate_ohlc_frame:90, transform_to_silver:146, build_quality_report:187, assert_quality_passed:256, build_gold_layer:274, run_symbol_pipeline:312 |
| backend/app/pipelines/worker.py | rebuild_silver_job:30, rebuild_gold_job:58 |
| backend/app/schemas/agent.py | FeedbackRequest:10, ChatRequest:25 |
| backend/app/schemas/backtesting.py | BacktestRequest:70, WalkForwardRequest:163, limits_payload:224 |
| backend/app/schemas/common.py | APIResponse:13, Pagination:22, ok:28, fail:33 |
| backend/app/schemas/dashboard.py | DashboardQuery:9 |
| backend/app/schemas/forecasting.py | TrainRequest:9, PredictRequest:24 |
| backend/app/schemas/indicator.py | IndicatorRequest:9 |
| backend/app/schemas/stock.py | OHLCVPoint:11, StockQuery:24, PipelineRunRequest:31 |
| backend/app/services/agent_service.py | _persistable_tool_result:34, _dump_agent_threads:61, AgentService:104 |
| backend/app/services/auto_refresh.py | _env_bool:63, _env_int:71, _memory_headroom_ok:102, _newest_session_close:124, _closes_differ:134, _changed_since_from_result:143, _silver_diverged_from_bronze:183, refresh_symbols:215, AutoRefreshService:224, get_service:918, start_auto_refresh:927, stop_auto_refresh:935 |
| backend/app/services/backtest_service.py | BacktestService:24, _parse:157, WalkForwardService:166 |
| backend/app/services/batch_flow.py | group_of:38, public_errors:43, data_error:85, stage_counts:89, CandidateStore:109, Batch:132, _start_task:477, start_consumer:492, finish_consumer:505, execute:518 |
| backend/app/services/crawler_service.py | StockCrawler:23, get_crawler:158, start_crawler:167, stop_crawler:178 |
| backend/app/services/dashboard_service.py | DashboardService:29 |
| backend/app/services/data_ingestion_service.py | DataIngestionService:27, get_ingestion_service:348 |
| backend/app/services/forecast_availability.py | model_window:16, published_inputs:21, publication_reason:40 |
| backend/app/services/forecast_backfill.py | BackfillSummary:70, backfill_symbol:97, backfill_universe:201, _holdout_window:238, _session_date:258, _reference_close:275 |
| backend/app/services/forecast_scoring.py | _session_date:70, _last_daily_bars:93, _closes_by_session:109, _pxs_input_is_vietnamese:115, has_valid_issuer:130, published_before_open:137, _can_score:146, observation_cutoff:153, eligible_daily_bars:159, settled_bars:183, settled_closes:192, _input_reference:198, has_settled_reference:214, score_forecast:228, score_symbol:282, score_all:409 |
| backend/app/services/forecasting_service.py | ForecastingService:27, _as_dt:140, _common_session_metrics:152, pd_to_datetime:207 |
| backend/app/services/global_publication.py | score_due:30, active_version:59, activate_version:67, settle_global:77, run_daily:97 |
| backend/app/services/global_screen.py | screen:15, gold_screen:89, quality:123 |
| backend/app/services/indicator_service.py | IndicatorService:10, _to_float:90 |
| backend/app/services/market_service.py | _cache_get:90, _cache_put:108, _load_symbol_frame_uncached:119, _canonicalize_read_frame:136, _as_utc_timestamp:162, _load_symbol_latest_uncached:181, _load_symbol_frame:211, _load_symbol_frame_window:228, clear_symbol_cache:266, invalidate_symbol_cache:278, MarketService:302 |
| backend/app/services/next_session_forecast.py | has_trained_model:53, build_next_session_forecast:64, _reference_close:228, store_next_session_forecast:242, predict_and_store:328 |
| backend/app/services/pipeline_service.py | PipelineService:19 |
| backend/app/services/publication_quality.py | session_bars:19, bar_mismatches:37, validate_publication_input:45 |
| backend/app/services/quality_gate_service.py | _quality_storage:66, load_rotation:82, save_rotation:91, read_latest:96, read_history:111, _history_key:144, persist:157, run_and_persist:167, summary:226, _universe_size:271, _filter_checks_to_universe:278, _verdict_from_checks:309, _trend:327 |
| backend/app/services/session_repair.py | _coverage:24, missing_by_venue:38, candidates:58, fetch_missing:92, _fetch_result:149, _probe_empty_dates:168, repair_sessions:204 |
| backend/app/services/session_trace.py | history:31, _versions:91, values:116, select_day:123, upstream:130, trace:181 |
| backend/app/services/snapshot_status.py | timing:29, batches:42, lineage:109 |
| backend/app/services/symbol_catalog.py | stored_symbols:16 |
| backend/app/services/universe_forecast.py | UniverseForecastSummary:43, _has_model:74, run_universe_forecast:82, _forecast_frames:335 |
| backend/app/services/verified_publications.py | latest_publications:22, _summary:34, verified_publications:60 |
| backend/app/services/walk_forward_report_service.py | classify_exchange:147, universe_symbols:169, select_symbols:185, _median:230, _mean:238, _pct_positive:246, _by_exchange:254, run_report:287, report_key:541, persist_report:547, _annotate_live_universe:585, read_report:603, _fmt:646, _fmt_sharpe:653, _fmt_pct:660, format_summary:667 |
| frontend/src/api/agent.ts | chatAccess:5, sendChat:17, rateAnswer:55, fetchChatHistory:64, fetchChatSessions:76, deleteChatSession:83, deleteChatMessage:92, fetchDashboard:101, fetchSystemStatus:110, runPipeline:117 |
| frontend/src/api/backtesting.ts | runBacktest:11, runWalkForward:33, fetchBacktestLimits:54, fetchBacktestHistory:60, fetchMultiSymbolReport:82 |
| frontend/src/api/client.ts | isBackendOffline:27, isTimeout:32, outsideSnapshot:38, errorMessage:43, snapshotCoverageMessage:73, validationDetail:108 |
| frontend/src/api/forecasting.ts | trainModel:12, fetchPathReplay:44, predictModel:51, compareModels:60, fetchVerifiedPublications:76, fetchForecastAccuracy:84, fetchPublishedForecasts:107 |
| frontend/src/api/indicators.ts | fetchIndicators:5 |
| frontend/src/api/quality.ts | fetchQualityGate:41, runQualityGate:60 |
| frontend/src/api/snapshots.ts | batchQuery:17 |
| frontend/src/api/stocks.ts | fetchStock:6, fetchLatest:14, csvUrl:21, fetchSymbols:27, fetchTape:64, fetchCompare:102, fetchStats:147 |
| frontend/src/App.tsx | App:36 |
| frontend/src/components/agent/AnswerFeedback.tsx | AnswerFeedback:16 |
| frontend/src/components/agent/ChatBox.tsx | ChatBox:43, toTurnPair:437, formatWhen:455, SuggestedFollowUps:477 |
| frontend/src/components/agent/ChatMessage.tsx | readableSources:10, ChatMessage:27 |
| frontend/src/components/agent/Markdown.tsx | unescapeHtmlEntities:29, escapeHtml:46, matchMarker:85, parseList:117, parseMarkdown:179, renderInline:277, renderBlock:342, Markdown:418 |
| frontend/src/components/agent/ToolCallDisplay.tsx | ToolCallDisplay:14, ToolItem:26 |
| frontend/src/components/backtesting/BacktestParameterForm.tsx | parameterProblems:83, BacktestParameterForm:160, ParameterField:312 |
| frontend/src/components/backtesting/ExcessReturnHistogram.tsx | distribution:14, ExcessReturnHistogram:33 |
| frontend/src/components/backtesting/MultiSymbolWalkForward.tsx | share:29, MultiSymbolWalkForward:61, SamplingLogic:136, ReportBody:178 |
| frontend/src/components/backtesting/SingleSymbolBacktest.tsx | SingleSymbolBacktest:50, exportTrades:287 |
| frontend/src/components/backtesting/SingleSymbolWalkForward.tsx | SingleSymbolWalkForward:45, WalkForwardBody:213 |
| frontend/src/components/backtesting/VerdictPanel.tsx | VerdictPanel:32, buildVerdictHeadline:180, formatVerdictValue:241, FlatMark:269, formatVerdictNumber:275 |
| frontend/src/components/charts/CandlestickChart.tsx | CandlestickChart:51, OHLCVRow:349 |
| frontend/src/components/charts/chartStyles.ts | axisNumber:18 |
| frontend/src/components/charts/DashboardCharts.tsx | PriceAreaChart:63, VolumeChart:136 |
| frontend/src/components/charts/EquityCurve.tsx | mergeCurves:34, EquityCurve:55 |
| frontend/src/components/charts/ForecastChart.tsx | ForecastChart:63 |
| frontend/src/components/charts/IndicatorChart.tsx | IndicatorChart:16 |
| frontend/src/components/charts/PriceChart.tsx | PriceChart:45 |
| frontend/src/components/charts/VerifiedForecastChart.tsx | VerifiedForecastChart:54 |
| frontend/src/components/common/BarIntervalSelector.tsx | BarIntervalSelector:36 |
| frontend/src/components/common/BrandMark.tsx | BrandMark:20 |
| frontend/src/components/common/ChartTimeControls.tsx | ChartTimeControls:41 |
| frontend/src/components/common/ChartViewToggle.tsx | ChartViewToggle:37 |
| frontend/src/components/common/DataTable.tsx | DataTable:51, sortRows:178 |
| frontend/src/components/common/Details.tsx | Details:16 |
| frontend/src/components/common/EmptyState.tsx | EmptyState:24 |
| frontend/src/components/common/ErrorBoundary.tsx | ErrorBoundary:20 |
| frontend/src/components/common/ErrorState.tsx | ErrorState:24 |
| frontend/src/components/common/Explainer.tsx | Explainer:40 |
| frontend/src/components/common/KeyStatistics.tsx | KeyStatistics:71 |
| frontend/src/components/common/Loading.tsx | Loading:21 |
| frontend/src/components/common/PageHeader.tsx | PageHeader:26 |
| frontend/src/components/common/Panel.tsx | Panel:45 |
| frontend/src/components/common/PriceMovement.tsx | PriceMovement:6 |
| frontend/src/components/common/QuoteHeader.tsx | QuoteHeader:35, FlashNumber:145 |
| frontend/src/components/common/ReadingGuide.tsx | ReadingGuide:6 |
| frontend/src/components/common/Sparkline.tsx | Sparkline:48 |
| frontend/src/components/common/SubTabs.tsx | SubTabs:45 |
| frontend/src/components/common/SymbolSearch.tsx | SymbolSearch:16 |
| frontend/src/components/common/ThemeToggle.tsx | ThemeToggle:36 |
| frontend/src/components/common/TimeRangeSelector.tsx | TimeRangeSelector:39 |
| frontend/src/components/dashboard/LakehouseWatchlist.tsx | LakehouseWatchlist:17 |
| frontend/src/components/dashboard/MetricCard.tsx | MetricCard:59 |
| frontend/src/components/dashboard/NextSessionCard.tsx | NextSessionCard:36 |
| frontend/src/components/dashboard/RecentActivity.tsx | StatusRow:14, RecentActivity:50 |
| frontend/src/components/forecasting/ForecastBaselinePanel.tsx | ForecastBaselinePanel:30 |
| frontend/src/components/forecasting/ForecastPathReplay.tsx | ForecastPathReplay:26 |
| frontend/src/components/forecasting/ForecastUncertaintyPanel.tsx | ForecastUncertaintyPanel:32 |
| frontend/src/components/forecasting/ForecastVerification.tsx | modelLabel:20, ForecastVerification:33 |
| frontend/src/components/forecasting/GoldContext.tsx | GoldContext:12, GlobalBatchStatus:38 |
| frontend/src/components/forecasting/PublishedForecastComparison.tsx | PublishedForecastComparison:21 |
| frontend/src/components/layout/Header.tsx | Header:50 |
| frontend/src/components/layout/MainLayout.tsx | MainLayout:12 |
| frontend/src/components/layout/MarketTape.tsx | MarketTape:11, TapeRow:104, usePriceFlash:133 |
| frontend/src/components/layout/NavBar.tsx | NavBar:31 |
| frontend/src/components/market/SymbolUniverse.tsx | SymbolUniverse:7 |
| frontend/src/components/quality/PipelineStatus.tsx | PipelineStatus:13 |
| frontend/src/components/quality/QualityGatePanel.tsx | CheckRow:18, QualityGatePanel:95 |
| frontend/src/components/quality/SessionTrace.tsx | useTrace:26, SessionTrace:42, TraceExplorer:47, TracePanel:58 |
| frontend/src/components/quality/SnapshotPanel.tsx | SnapshotPanel:8 |
| frontend/src/components/ui/badge.tsx | Badge:20 |
| frontend/src/components/ui/checkbox.tsx | Checkbox:12 |
| frontend/src/components/ui/select.tsx | Select:6 |
| frontend/src/hooks/useBacktest.ts | useBacktest:5 |
| frontend/src/hooks/useForecast.ts | useForecast:5 |
| frontend/src/hooks/useMarket.tsx | useMarketSelection:7, MarketProvider:44, useMarket:49 |
| frontend/src/hooks/useMarketBusy.ts | useMarketBusy:9 |
| frontend/src/hooks/useStocks.ts | useStocks:21 |
| frontend/src/hooks/useTheme.tsx | systemTheme:63, readStoredPreference:69, applyTheme:87, ThemeProvider:101, useTheme:160 |
| frontend/src/hooks/useWatchlist.ts | readStored:6, writeStored:25, useWatchlist:32 |
| frontend/src/lib/i18n.tsx | storedLocale:1032, I18nProvider:1037, useI18n:1060, t:1067 |
| frontend/src/lib/publication.ts | publishedSymbols:9 |
| frontend/src/lib/stockScreen.ts | sessionRows:24, filterObservations:51 |
| frontend/src/lib/utils.ts | cn:45 |
| frontend/src/pages/AIAgent.tsx | AIAgentPage:6 |
| frontend/src/pages/Backtesting.tsx | BacktestingPage:22 |
| frontend/src/pages/Dashboard.tsx | DashboardPage:95, AnalysisPanel:520, ForecastPanel:630 |
| frontend/src/pages/Forecasting.tsx | ForecastingPage:19 |
| frontend/src/pages/GlobalForecasts.tsx | GlobalForecasts:32 |
| frontend/src/pages/MarketData.tsx | MarketDataPage:116, PriceLine:752 |
| frontend/src/pages/StockScreener.tsx | readWatchlist:24, StockScreener:33 |
| frontend/src/pages/SystemStatus.tsx | isHealthy:51, ServiceRow:66, SystemStatusPage:120 |
| frontend/src/pages/TechnicalAnalysis.tsx | describeFact:52, TechnicalAnalysisPage:104 |
| frontend/src/utils/backtestLabels.ts | strategyName:4, strategySummary:38, parameterLabel:51, parameterHelp:65, metricLabel:79 |
| frontend/src/utils/forecastComparison.ts | showForecastRate:16, compareForecasts:20 |
| frontend/src/utils/format.ts | isUsableNumber:13, toFinite:28, formatNumber:40, formatPercent:46, formatSignedPercent:64, formatPrice:84, currencyForSymbol:114, currencySymbol:179, formatVolume:209, shortDate:219, tradingDay:239, changeClass:264, changeColor:280, relativeTime:286, rangeStartDate:332, applyTimeRange:341 |
| frontend/src/utils/priceMovement.ts | priceMovement:11 |
| frontend/src/utils/resample.ts | barPeriodLabel:48, utcDayKey:77, weekKey:91, monthKey:103, bucketKey:111, resampleBars:136, resampleSolidBars:238 |
| orchestration/dags/lakehouse_daily.py | _source_mounts:55, _mounts:64, _job:76 |
| orchestration/dags/lakehouse_replay.py | replay:12, build_replay:46 |
