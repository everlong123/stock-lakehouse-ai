"""Publish next-session forecasts in bounded groups, then score due targets.

Each group's Gold frames are held directly until all its models have run;
shared cache TTL expiry cannot trigger another universe-wide download.
Training is optional and separate from routine scheduled publication.
"""

# Trì hoãn xử lý chú thích kiểu, giúp biểu thức kiểu không cần được tính ngay khi nạp tệp.
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from app.core.logging_config import get_logger
from app.forecasting import light_forecast
from app.forecasting.model_registry import model_directory
from app.lakehouse import frame_cache
from app.lakehouse.gold import GoldLayer
from app.core.exceptions import NotFoundError
from app.services.publication_quality import validate_publication_input

# Logger ghi nhận tiến trình và lỗi theo tên mô-đun.
logger = get_logger(__name__)

#: How many symbols' Gold frames are read at the same time.
#:
#: Four outer reads limit contention with each storage reader's own pool.
#: The reads are MinIO round-trips and they overlap almost
#: perfectly, so the pass is latency-bound. Eight keeps the server
#: comfortably busy - the read path in the storage backend already uses
#: 6 threads per symbol, and MinIO resets connections when it is
#: overloaded (measured 22 resets during a 30-symbol browse on
#: 2026-11-03), so the number is deliberately not higher.
# Số luồng đọc đồng thời lấy từ biến môi trường; mặc định là 4.
_READ_WORKERS = int(os.getenv("UNIVERSE_READ_WORKERS", "4"))


# Tổng hợp số lượng và lỗi của một lượt dự báo trên tập mã.
@dataclass
class UniverseForecastSummary:
    """What one universe-wide pass did."""

    # Các bộ đếm huấn luyện, dự báo, lưu trữ và chấm điểm đều bắt đầu từ 0.
    trained: int = 0
    training_skipped: int = 0
    training_failed: int = 0
    forecast: int = 0
    forecast_failed: int = 0
    stored: int = 0
    scored: int = 0
    elapsed_seconds: float = 0.0
    # Mỗi đối tượng có danh sách lỗi riêng, không dùng chung giữa các lượt chạy.
    errors: list[str] = field(default_factory=list)

    # Chuyển kết quả sang từ điển; làm tròn thời gian và chỉ xuất tối đa 20 lỗi.
    def as_dict(self) -> dict[str, Any]:
        return {
            "trained": self.trained,
            "training_skipped": self.training_skipped,
            "training_failed": self.training_failed,
            "forecast": self.forecast,
            "forecast_failed": self.forecast_failed,
            "stored": self.stored,
            "scored": self.scored,
            "elapsed_seconds": round(self.elapsed_seconds, 2),
            "errors": self.errors[:20],
        }


# Kiểm tra tệp đăng ký của mô hình theo mã; lỗi kiểm tra được coi là không có mô hình.
def _has_model(symbol: str, model_name: str) -> bool:
    try:
        return (model_directory(symbol, model_name) / "registry.json").exists()
    except Exception:  # noqa: BLE001
        return False


# Dự báo theo từng nhóm mã để kiểm soát tải, sau đó chấm các phiên đã có kết quả.
def run_universe_forecast(
    symbols: list[str] | None = None,
    model_name: str | list[str] = "linear_regression",
    train: bool = False,
    retrain_stale: bool = True,
    store: bool = True,
    score: bool = True,
) -> UniverseForecastSummary:
    """Produce and store the next-session forecast for the whole universe.

    ``train=False`` skips the training pass, which is what the nightly
    batch does when a separate training job has already run.

    WHY THIS CAN PUBLISH SEVERAL MODELS FOR THE SAME SESSION
    ---------------------------------------------------------
    The batch used to publish exactly one forecast per symbol, from
    whichever model the configuration named. That made the comparison
    between models impossible to make on live data: the ledger held
    46,329 linear-regression forecasts and 5 ARIMA ones, so "which model
    is better in production" could only be answered from a backtest.

    Passing several model names makes the batch publish one forecast per
    (symbol, model) for the SAME target session. The ``predictions``
    table's unique key is ``(symbol, model_name, target_session)``, so
    the rows coexist without a schema change, and the Dashboard and the
    forecasting page can read them side by side.

    A symbol that has no trained model for one of the requested models
    simply gets no row for that model. It is never given a substitute.
    """
    from app.database.repositories.prediction_repository import PredictionRepository
    from app.database.session import check_database_connection, get_session_factory
    from app.forecasting.universe_training import list_gold_symbols, train_universe

    # ONE model name, or several? Normalise to a list either way, so the
    # rest of the function has exactly one code path.
    # Chuẩn hóa một tên hoặc danh sách tên thành danh sách chữ thường, bỏ tên rỗng.
    model_names: list[str] = (
        [model_name] if isinstance(model_name, str) else list(model_name)
    )
    # Trong biểu thức tạo model_names, name lần lượt nhận từng phần tử của model_names. Phần if giữ lại
    # các phần tử thỏa điều kiện.
    model_names = [name.strip().lower() for name in model_names if name and name.strip()]
    # Danh sách rỗng dùng mô hình hồi quy tuyến tính mặc định.
    if not model_names:
        model_names = ["linear_regression"]

    # Bắt đầu tính thời gian bằng đồng hồ đo khoảng thời gian.
    summary = UniverseForecastSummary()
    started = time.perf_counter()

    # ── 1. Train what needs training ────────────────────────────────────
    # Huấn luyện chỉ chạy khi tham số train được bật.
    if train:
        logger.info("Universe forecast: training pass starting.")
        # Each model family is trained on its own. Linear regression is
        # cheap enough to cover the whole universe; ARIMA and LSTM are
        # only trained for the symbols they were already prepared for,
        # because training LSTM for a thousand symbols would take hours.
        # Khi không chỉ định mã, mô hình khác hồi quy tuyến tính chỉ huấn luyện mã đã có đăng ký.
        for name in model_names:
            training_symbols = symbols
            if symbols is None and name != "linear_regression":
                # Trong biểu thức tạo training_symbols, symbol lần lượt nhận từng phần tử của
                # list_gold_symbols(). Phần if giữ lại các phần tử thỏa điều kiện.
                training_symbols = [symbol for symbol in list_gold_symbols() if _has_model(symbol, name)]
            training = train_universe(symbols=training_symbols, model_name=name)
            # Cộng kết quả của từng mô hình và ghi tối đa 20 lỗi huấn luyện mỗi mô hình.
            summary.trained += len(training.trained)
            summary.training_skipped += len(training.skipped)
            summary.training_failed += len(training.failed)
            for symbol, reason in list(training.failed.items())[:20]:
                summary.errors.append(f"train {name} {symbol}: {reason}")

    # Dùng danh sách mã được truyền vào hoặc lấy toàn bộ mã có trong lớp Gold.
    target = list(symbols) if symbols is not None else list_gold_symbols()
    # Không có mã thì kết thúc sớm, không mở phiên cơ sở dữ liệu hoặc chấm điểm.
    if not target:
        summary.elapsed_seconds = time.perf_counter() - started
        return summary

    # ── 2 + 3. Forecast and store ───────────────────────────────────────
    # Chỉ tạo phiên cơ sở dữ liệu khi được yêu cầu lưu; lỗi kết nối không ngăn dự báo.
    owns_session = False
    session = None
    if store:
        if not check_database_connection():
            summary.errors.append("The database is unavailable; the forecasts were not stored.")
        else:
            try:
                session = get_session_factory()()
                owns_session = True
            except Exception as exc:  # noqa: BLE001
                summary.errors.append(f"The database is unavailable: {exc}")

    # Repository chỉ tồn tại khi đã tạo được phiên cơ sở dữ liệu.
    layer = GoldLayer()
    # Python xét session is not None rồi chỉ tính nhánh được chọn để gán cho repository.
    repository = PredictionRepository(session) if session is not None else None

    # Hold a bounded group of frames directly. Cache TTL expiry must not
    # force the batch to download the whole universe a second time.
    # Ghi nhớ giới hạn cache để khôi phục sau bước chấm điểm.
    previous_bound = frame_cache.GLOBAL_CACHE.max_symbols
    try:
        # Đọc dữ liệu Gold theo nhóm; dữ liệu rỗng hoặc lỗi đọc được tính là một lần thất bại.
        for symbol, gold in _forecast_frames(layer, target):
            symbol = symbol.upper()
            if isinstance(gold, Exception):
                summary.errors.append(f"read {symbol}: {gold}")
                summary.forecast_failed += 1
                continue

            # Every model this symbol actually has. A symbol without a
            # trained model for a family gets NO row for that family -
            # it never receives a substitute forecast.
            # Trong biểu thức tạo available, name lần lượt nhận từng phần tử của model_names. Phần if giữ
            # lại các phần tử thỏa điều kiện.
            available = [name for name in model_names if _has_model(symbol, name)]
            if not available:
                summary.forecast_failed += 1
                continue

            # Dùng cùng dữ liệu Gold cho từng mô hình có sẵn của mã.
            try:
                if not gold.attrs.get("snapshot_id"):
                    validate_publication_input(symbol, gold, layer.storage)
                else:
                    from app.lakehouse.contracts import inference_features
                    gold = inference_features(gold)
            except Exception as exc:
                summary.errors.append(f"quality {symbol}: {exc}")
                summary.forecast_failed += 1
                continue
            for name in available:
                try:
                    # horizon=1 yêu cầu dự báo cho một phiên tiếp theo.
                    point = light_forecast.next_point(symbol, name, gold, horizon=1)
                    if not point.get("available"):
                        summary.forecast_failed += 1
                        continue

                    summary.forecast += 1

                    # Chỉ lưu khi có repository và phiên mục tiêu; dự báo vẫn được đếm nếu không lưu.
                    if repository is not None and point.get("target_session"):
                        # Lưu giá, lợi suất và thông tin nguồn, dữ liệu đầu vào, phiên và phiên bản mô hình.
                        payload = {
                            "symbol": symbol,
                            "model_name": name,
                            "target_session": point["target_session"],
                            "reference_close": point.get("reference_close"),
                            "predicted_close": point["predicted_close"],
                            "predicted_return": point.get("predicted_return"),
                            "horizon": 1,
                            "source": "auto_eod_batch",
                            "source_layer": "gold",
                            "data_staleness_days": point.get("data_staleness_days"),
                            "target_open_at": point.get("target_open_at"),
                            "input_data_end": point.get("input_data_end"),
                            "model_version": point.get("model_version"),
                            "data_version": gold.attrs["data_version"],
                        }
                        try:
                            # Giao dịch lồng nhau cô lập lỗi của từng bản ghi; upsert thêm mới hoặc cập nhật.
                            with session.begin_nested():
                                row = repository.upsert(payload)
                                if gold.attrs.get("snapshot_id"):
                                    from app.lakehouse.catalog import record_evidence
                                    record_evidence(session, row, "forecast", gold.attrs["snapshot_id"],
                                                    gold.attrs["data_version"], model=row.model_version,
                                                    published=row.created_at.isoformat(),
                                                    reference=row.reference_close,
                                                    price=row.predicted_close)
                            # Phiên do hàm tạo được commit sau mỗi bản ghi lưu thành công.
                            if owns_session:
                                session.commit()
                            summary.stored += 1
                        except Exception as exc:  # noqa: BLE001
                            logger.warning(
                                "Universe forecast: cannot store %s/%s (%s)",
                                symbol,
                                name,
                                exc,
                            )
                            session.rollback()
                            summary.errors.append(f"store {symbol}/{name}: {exc}")
                # Lỗi của một mô hình không dừng xử lý các mô hình hoặc mã còn lại.
                except NotFoundError:
                    summary.forecast_failed += 1
                except Exception as exc:  # noqa: BLE001 - one model must not stop the pass
                    summary.errors.append(f"forecast {symbol}/{name}: {exc}")
                    logger.warning(
                        "Universe forecast failed for %s/%s: %s", symbol, name, exc
                    )
                    summary.forecast_failed += 1

        # Commit phần giao dịch còn lại sau khi xử lý hết các mã.
        if owns_session and session is not None:
            session.commit()
    # Lỗi toàn lượt được ghi nhận và phiên do hàm tạo được rollback khi có thể.
    except Exception as exc:  # noqa: BLE001
        logger.warning("Universe forecast pass failed: %s", exc)
        summary.errors.append(str(exc))
        if owns_session and session is not None:
            try:
                session.rollback()
            except Exception:  # noqa: BLE001
                pass
    finally:
        # Đóng phiên do hàm tạo ngay cả khi quá trình dự báo gặp lỗi.
        if owns_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass

    # ── 4. Score the forecasts that can now be verified ─────────────────
    #
    # The scoring pass only reads symbols with due, unscored targets.
    try:
        from app.services.forecast_scoring import score_all

        # Chấm các dự báo đến hạn chưa được chấm và thu thập lỗi theo mã.
        scored = score_all() if score else {}
        summary.scored = int(scored.get("scored") or 0)
        if scored.get("reason") and scored["reason"] != "Nothing to score.":
            summary.errors.append(f"score: {scored['reason']}")
        for failure in scored.get("failed") or []:
            summary.errors.append(f"score {failure.get('symbol')}: {failure.get('reason')}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Universe forecast: the scoring pass failed: %s", exc)
        summary.errors.append(f"score: {exc}")
    finally:
        # The batch's larger cache bound is restored here, so the process
        # does not keep holding the whole lakehouse after the pass.
        # Khôi phục giới hạn cache đã ghi nhớ, kể cả khi bước chấm điểm thất bại.
        frame_cache.GLOBAL_CACHE.resize(previous_bound)

    summary.elapsed_seconds = time.perf_counter() - started
    logger.info(
        "Universe forecast: %d forecasts, %d stored, %d scored, %d failures in %.1fs",
        summary.forecast,
        summary.stored,
        summary.scored,
        summary.forecast_failed,
        summary.elapsed_seconds,
    )
    return summary


# Đọc tối đa batch_size mã mỗi nhóm, giữ dữ liệu trong bộ nhớ đến khi nhóm được xử lý.
# Chuẩn bị các bảng đầu vào mà luồng dự báo cần.
def _forecast_frames(layer, symbols, batch_size: int = 32):
    """Read each symbol once per bounded group, independent of cache TTL."""
    # Nhóm luồng giúp các lần đọc dữ liệu có thể diễn ra đồng thời.
    with ThreadPoolExecutor(max_workers=_READ_WORKERS) as pool:
        for offset in range(0, len(symbols), batch_size):
            group = symbols[offset:offset + batch_size]
            frames = {}
            # Ánh xạ mỗi tác vụ đọc về mã tương ứng để nhận kết quả theo thứ tự hoàn thành.
            pending = {pool.submit(layer.read, symbol): symbol for symbol in group}
            for future in as_completed(pending):
                symbol = pending[future]
                try:
                    frames[symbol] = future.result()
                except Exception as exc:
                    logger.warning("Cannot read forecast input for %s: %s", symbol, exc)
                    frames[symbol] = exc
            # Trả dữ liệu theo thứ tự mã ban đầu, không theo thứ tự các tác vụ hoàn thành.
            for symbol in group:
                yield symbol, frames[symbol]
            logger.info("Universe forecast progress: %s/%s symbols processed", min(offset + len(group), len(symbols)), len(symbols))
