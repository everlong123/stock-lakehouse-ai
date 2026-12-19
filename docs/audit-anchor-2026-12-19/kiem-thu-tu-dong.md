# Kết quả tự động · Anchor · 19/12/2026

Chạy trên Windows, Python 3.11.9 từ backend/.venv, Node 24.12.0. Mã chép từ working tree main 193ff59 có thay đổi cục bộ. Tách khỏi .env và kho thật. Chỉ cho phép kết nối loopback nội bộ trong pytest. Tham số thử nghiệm gồm STORAGE_BACKEND=local, DATABASE_URL=sqlite://, tắt crawler, auto refresh, auto predict và warm layer counts trong tiến trình tạm.

- Lần đầu có 11 lỗi do thiếu hai JSON fixture và ngăn cả socket nội bộ của asyncio trên Windows. Lần sau chép đủ tests/fixtures/agent*.json và cho phép loopback. Không sửa test hay ứng dụng.
- Lệnh trong backend tạm `python -B -m pytest -p no:cacheprovider -rfs --durations=10 --junitxml=../offline-final.xml -k "not injection and not malicious and not attack and not traversal and not exploit"`.
- Kết quả cuối 2.397 đạt, 9 bỏ qua, 4 ngoài phạm vi, 6 cảnh báo, 35,17 s. Dữ liệu giả lập, DB thử nghiệm hoặc mock tùy test. Không quy đổi số ca thành tỷ lệ bao phủ mã.
- CI .github/workflows/checks.yml dùng Python 3.11 và Node 20 trên Ubuntu. CI chạy Ruff và pytest, frontend chạy npm ci rồi build. Không thấy lệnh chạy 4 bộ Node trong workflow này. Đợt này chạy trực tiếp node --test tests/*.test.mjs, tsc --noEmit --incremental false và ruff check backend/app backend/scripts --no-cache --select F821,F822,F823. TSC và Ruff exit 0. Chưa tạo bản build triển khai.

| Tệp hoặc lớp pytest dưới backend | Kết quả | Số ca |
|---|---|---|
| tests.test_accuracy_report | SKIP | 4 |
| tests.test_agent_boundary | PASS | 6 |
| tests.test_agent_context_upgrade | PASS | 40 |
| tests.test_agent_conversation | PASS | 80 |
| tests.test_agent_guardrails | PASS | 16 |
| tests.test_agent_hybrid | PASS | 27 |
| tests.test_agent_learning | PASS | 15 |
| tests.test_agent_quality | PASS | 2 |
| tests.test_agent_reasoning | PASS | 38 |
| tests.test_agent_simulation | PASS | 57 |
| tests.test_agent_universe | PASS | 1000 |
| tests.test_agent_upgrade | PASS | 10 |
| tests.test_airflow_dag_graph | PASS | 1 |
| tests.test_audit_ohlcv | PASS | 12 |
| tests.test_audit_regressions | PASS | 31 |
| tests.test_backtest_accounting | PASS | 12 |
| tests.test_backtest_benchmark | PASS | 6 |
| tests.test_backtest_validation | PASS | 31 |
| tests.test_backtest_walk_forward | PASS | 7 |
| tests.test_backtesting | PASS | 2 |
| tests.test_beginner_guidance | PASS | 23 |
| tests.test_chart_history | PASS | 4 |
| tests.test_dedupe | PASS | 17 |
| tests.test_exchange_timezone | PASS | 12 |
| tests.test_execution_and_replay_regressions | PASS | 19 |
| tests.test_features | PASS | 3 |
| tests.test_forecast_panel_audit | PASS | 9 |
| tests.test_forecast_plausibility | PASS | 13 |
| tests.test_forecast_scoring | PASS | 11 |
| tests.test_forecast_scoring | SKIP | 1 |
| tests.test_forecast_session_calendar.TestWeekendsAreNeverTargeted | PASS | 3 |
| tests.test_forecast_session_calendar.TestHolidaysAreSkipped | PASS | 3 |
| tests.test_forecast_session_calendar.TestHolidayObservedOnAnotherDay | PASS | 4 |
| tests.test_forecast_session_calendar.TestTheCalendarIsNotHardCoded | PASS | 1 |
| tests.test_forecast_session_calendar.TestStaleSymbols | PASS | 1 |
| tests.test_forecast_session_calendar | PASS | 6 |
| tests.test_forecast_staleness.TestStalenessCounting | PASS | 7 |
| tests.test_forecast_staleness | PASS | 1 |
| tests.test_forecast_staleness.TestStalenessOnRealData | SKIP | 1 |
| tests.test_forecast_universe | PASS | 8 |
| tests.test_forecasting | PASS | 3 |
| tests.test_forecasting_arima | PASS | 3 |
| tests.test_forecasting_lstm | PASS | 8 |
| tests.test_forming_bar | PASS | 17 |
| tests.test_forming_snapshot_classification | PASS | 11 |
| tests.test_frame_cache.TestTheCacheHoldsFrames | PASS | 4 |
| tests.test_frame_cache.TestInvalidation | PASS | 4 |
| tests.test_frame_cache.TestTheBound | PASS | 3 |
| tests.test_frame_cache.TestCachedRead | PASS | 2 |
| tests.test_frame_cache.TestWarming | PASS | 3 |
| tests.test_fundamentals_pipeline | PASS | 8 |
| tests.test_gold_schema_compatibility | PASS | 5 |
| tests.test_health | PASS | 2 |
| tests.test_indicators | PASS | 5 |
| tests.test_lakehouse_publication | PASS | 23 |
| tests.test_lakehouse_read_write_performance | PASS | 15 |
| tests.test_lakehouse_versioning | PASS | 3 |
| tests.test_launcher_config | PASS | 4 |
| tests.test_layer_counts | PASS | 6 |
| tests.test_light_path_matches_full_path | SKIP | 1 |
| tests.test_lineage_and_costs | PASS | 4 |
| tests.test_local_storage_prefix | PASS | 7 |
| tests.test_macro_source_integrity | PASS | 12 |
| tests.test_managed_pipeline | PASS | 28 |
| tests.test_multi_source | PASS | 11 |
| tests.test_no_fake_data | PASS | 6 |
| tests.test_no_fake_data | SKIP | 1 |
| tests.test_no_missing_imports | PASS | 463 |
| tests.test_orchestrator_disables_inprocess | PASS | 2 |
| tests.test_path_replay | PASS | 2 |
| tests.test_pipeline_contract | PASS | 13 |
| tests.test_pipeline_run_status | PASS | 4 |
| tests.test_publication_integrity | PASS | 39 |
| tests.test_quality_gate | PASS | 15 |
| tests.test_quality_gate | SKIP | 1 |
| tests.test_quality_publication_gate | PASS | 2 |
| tests.test_scale_contaminated_training | PASS | 5 |
| tests.test_scale_repair | PASS | 14 |
| tests.test_screen_and_ledger | PASS | 4 |
| tests.test_session | PASS | 11 |
| tests.test_session_repair | PASS | 10 |
| tests.test_silver_validation | PASS | 24 |
| tests.test_source_agreement_exclusions | PASS | 8 |
| tests.test_time_utils | PASS | 8 |
| tests.test_uncertainty | PASS | 13 |
| tests.test_universe_panel | PASS | 1 |
| tests.test_validation | PASS | 4 |
| tests.test_verified_publications | PASS | 16 |
| tests.test_yahoo_http_boundary | PASS | 4 |

## Ca bỏ qua và thời lượng

```text
3.33s call     tests/test_managed_pipeline.py::test_end_to_end_versioned_publication
2.86s call     tests/test_managed_pipeline.py::test_real_stages_with_fake_adapter
1.23s call     tests/test_lakehouse_publication.py::test_replay_and_failed_publication_across_month_boundary
1.05s call     tests/test_forecast_panel_audit.py::test_validation_and_test_are_purged_and_checkpoint_reproducible
0.79s call     tests/test_managed_pipeline.py::test_incremental_checkpoint_and_correction
0.65s call     tests/test_forecasting_arima.py::test_directional_accuracy_is_computed_against_the_previous_close
0.63s call     tests/test_lakehouse_publication.py::test_quality_blocks_bad_symbol_and_publishes_healthy_version
0.51s call     tests/test_managed_pipeline.py::test_prior_allows_only_adjacent_json_floats_in_rsi_state
0.50s call     tests/test_lakehouse_publication.py::test_coin_keeps_current_equity_session
0.47s call     tests/test_lakehouse_publication.py::test_crypto_gold_only_publishes_settled_sessions
SKIPPED [1] tests\test_accuracy_report.py:49: The database is unavailable.
SKIPPED [1] tests\test_accuracy_report.py:98: The database is unavailable.
SKIPPED [1] tests\test_accuracy_report.py:135: The database is unavailable.
SKIPPED [1] tests\test_accuracy_report.py:159: The database is unavailable.
SKIPPED [1] tests\test_forecast_scoring.py:134: The database is unavailable.
SKIPPED [1] tests\test_forecast_staleness.py:186: AAPL has no Gold data.
SKIPPED [1] tests\test_light_path_matches_full_path.py:72: got empty parameter set ['symbol', 'model_name']
SKIPPED [1] tests\test_no_fake_data.py:235: The database is unavailable.
SKIPPED [1] tests\test_quality_gate.py:277: the lakehouse holds no AAPL partitions
2397 passed, 9 skipped, 4 deselected, 6 warnings in 35.17s
```

## Frontend

```text
✔ only counts a lower error as an improvement on matched sessions (1.8978ms)
✔ excludes single-session models and unavailable or invalid scores (0.5864ms)
✔ only displays rates for ten or more distinct eligible dates (0.3383ms)
✔ measures the selected period using its endpoints (2.5118ms)
✔ does not invent movement for missing, invalid or reversed endpoints (0.4118ms)
✔ only approved configured symbols with a published version are selectable (3.196ms)
✔ a pending run cannot replace the committed head or race a newer release (0.3841ms)
✔ distinguish legacy mode from missing catalog responses (0.2469ms)
✔ combines search, sector, market, volume and movement with inclusive thresholds (2.5675ms)
✔ orders missing values last without mutating the source and respects saved symbols (0.4347ms)
✔ missing prices remain distinct from a flat session and are searchable (16.335ms)
✔ only expand a complete single-session response matching the tracked list (0.3127ms)
✔ missing rows use the same markets as the screener (0.2408ms)
ℹ tests 13
ℹ suites 0
ℹ pass 13
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 266.9391
```
