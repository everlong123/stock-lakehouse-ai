"""Backtest application service."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.backtesting.engine import BacktestEngine  # noqa: F401 - re-exported for callers
from app.backtesting.strategy_catalog import collect_parameters
from app.core.exceptions import BacktestError, DataValidationError
from app.core.heavy_worker import run_in_process
from app.core.logging_config import get_logger
from app.database.repositories.backtest_repository import BacktestRepository
from app.database.session import check_database_connection
from app.lakehouse.local_storage import LocalStorageBackend

logger = get_logger(__name__)


# Điều phối chạy kiểm thử chiến lược và lưu kết quả.
class BacktestService:
    # Chuyển cấu hình và dữ liệu sang bộ mô phỏng cho một mã.
    def run(self, payload: dict[str, Any], db: Session | None = None, *, persist: bool = True) -> dict[str, Any]:
        # Only the parameters of the REQUESTED strategy are forwarded.
        #
        # WHY: the engine validates through the strategy catalog, and the
        # catalog applies the rule of the requested strategy only. The
        # other strategy's fields are not sent at all, so a stale value
        # left in the form can never make the request invalid.
        # Chỉ thu thập tham số thuộc chiến lược được yêu cầu.
        parameters = collect_parameters(
            payload.get("strategy", "ma_crossover"),
            payload,
        )
        # Chạy kiểm thử, lưu bản JSON cục bộ và thử lưu vào cơ sở dữ liệu.
        result = self._run_engine(payload, parameters)
        if not persist:
            return result
        LocalStorageBackend().write_json(
            "backtests",
            f"{result['symbol']}_{result['strategy']}_latest.json",
            result,
        )
        self._persist(result, db)
        return result

    # Ở nhánh có return, chuyển kết quả của run_backtest_job về nơi gọi hàm.
    def _run_engine(self, payload: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
        """Run the backtest engine, in a child process when possible.

        WHY: the engine replays the full history bar by bar, which is pure
        pandas/Python work and therefore GIL-bound. In the API process it
        competed with the auto-refresh pass and a 1-second backtest could
        take a minute. A child process has its own GIL, so it stays fast.
        """
        from app.backtesting.worker import run_backtest_job

        # Chuẩn bị dữ liệu đầu vào và các giá trị mặc định cho tác vụ.
        kwargs = {
            "symbol": payload["symbol"],
            "strategy_name": payload["strategy"],
            "start_date": payload.get("start_date"),
            "end_date": payload.get("end_date"),
            "initial_capital": payload.get("initial_capital", 10000),
            "transaction_fee": payload.get("transaction_fee", 0.001),
            "slippage": payload.get("slippage", 0.0005),
            "parameters": parameters,
        }

        # Biến môi trường cho phép chạy trực tiếp trong tiến trình hiện tại.
        if os.getenv("HEAVY_WORKER_IN_PROCESS", "0").strip() in ("1", "true", "yes"):
            return run_backtest_job(**kwargs)

        # Ưu tiên tiến trình con; lỗi dữ liệu được chuyển tiếp, lỗi khác chạy dự phòng.
        try:
            return run_in_process(run_backtest_job, **kwargs)
        except (DataValidationError, BacktestError):
            # A rejected PARAMETER is not a broken child process. The
            # in-process fallback below would run the same job with the
            # same invalid parameters and raise the same error, so
            # retrying only costs time and hides the real message.
            #
            # It also matters which status code reaches the reader: the
            # validation error is a 422 ("this input is wrong"), while an
            # infrastructure failure is a 500 ("retry"). Swallowing one as
            # the other sends the reader down the wrong path.
            raise
        except Exception as exc:  # noqa: BLE001 - fall back to the in-process path
            logger.warning(
                "Backtest child process failed (%s); falling back to in-process run.",
                exc,
            )
            return run_backtest_job(**kwargs)

    # Ở nhánh có return, duyệt rows, lần lượt đặt mỗi phần tử vào row để tạo kết quả.
    def history(self, symbol: str | None = None, db: Session | None = None) -> list[dict[str, Any]]:
        # Chỉ đọc lịch sử khi có phiên làm việc và kết nối cơ sở dữ liệu.
        if db is not None and check_database_connection():
            try:
                rows = BacktestRepository(db).list_history(symbol)
                # Chuyển bản ghi thành từ điển; ngày tháng được đổi sang chuỗi ISO.
                return [
                    {
                        "id": row.id,
                        "symbol": row.symbol,
                        "strategy": row.strategy,
                        "start_date": row.start_date.isoformat() if row.start_date else None,
                        "end_date": row.end_date.isoformat() if row.end_date else None,
                        "initial_capital": row.initial_capital,
                        "final_capital": row.final_capital,
                        "total_return": row.total_return,
                        "win_rate": row.win_rate,
                        "sharpe_ratio": row.sharpe_ratio,
                        "maximum_drawdown": row.maximum_drawdown,
                        "number_of_trades": row.number_of_trades,
                        "profit_factor": row.profit_factor,
                        "created_at": row.created_at.isoformat() if row.created_at else None,
                    }
                    for row in rows
                ]
            except Exception as exc:
                logger.warning("Unable to read backtest history: %s", exc)
        return []

    # Ghi kết quả chạy để phần lịch sử có thể đọc lại.
    def _persist(self, result: dict[str, Any], db: Session | None) -> None:
        # Bỏ qua lưu cơ sở dữ liệu khi không có phiên hoặc kết nối.
        if db is None or not check_database_connection():
            return
        try:
            # Lưu các chỉ số hiệu quả cùng tham số của lần kiểm thử.
            BacktestRepository(db).create(
                {
                    "symbol": result["symbol"],
                    "strategy": result["strategy"],
                    "start_date": _parse(result.get("start_date")),
                    "end_date": _parse(result.get("end_date")),
                    "initial_capital": result["initial_capital"],
                    "final_capital": result["final_capital"],
                    "total_return": result["total_return"],
                    "win_rate": result["win_rate"],
                    "sharpe_ratio": result["sharpe_ratio"],
                    "maximum_drawdown": result["maximum_drawdown"],
                    "number_of_trades": result["number_of_trades"],
                    "profit_factor": result["profit_factor"],
                    "parameters": str(result.get("parameters")),
                }
            )
        except Exception as exc:
            logger.warning("Unable to persist backtest run: %s", exc)


# Chuyển thời gian sang UTC rồi loại thông tin múi giờ trước khi lưu.
def _parse(value) -> datetime | None:
    if not value:
        return None
    import pandas as pd

    return pd.to_datetime(value, utc=True).to_pydatetime().replace(tzinfo=None)


# Điều phối kiểm định trên các cửa sổ huấn luyện và kiểm tra liên tiếp.
class WalkForwardService:
    """Service for walk-forward validation."""

    # Điều phối đánh giá chiến lược qua các cửa sổ thời gian liên tiếp.
    def run(
        self,
        payload: dict[str, Any],
        db: Session | None = None,
        *,
        persist: bool = True,
    ) -> dict[str, Any]:
        """Run walk-forward validation.

        The validation runs in a CHILD PROCESS, not a thread.

        WHY: it is the single most CPU-bound thing the agent can be asked to
        do - the strategy is replayed over ~175 rolling windows, and each
        window re-computes RSI over the whole training slice. In the API
        process that work competes for the GIL with the auto-refresh pass
        running in the background, and the measured effect was brutal:

            idle API process ...... 2.2 s
            refresh running ....... 13.3 s
            real server load ...... 96 s  -> blew the 75 s agent deadline

        A child process has its own interpreter and its own GIL, so the
        validation keeps its speed no matter how busy the parent is. The
        result is a plain dict, so it survives the pickle round-trip
        unchanged.
        """
        # Chạy kiểm định trước khi ghi bản kết quả mới nhất xuống bộ nhớ cục bộ.
        result = self._run_validation(payload)
        if not persist:
            return result

        # Save result
        LocalStorageBackend().write_json(
            "backtests",
            f"{result['symbol']}_{result['strategy']}_walkforward_latest.json",
            result,
        )

        return result

    # Ở nhánh có return, chuyển kết quả của run_walk_forward_job về nơi gọi hàm.
    def _run_validation(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute the validation, in a child process when possible."""
        from app.backtesting.worker import run_walk_forward_job

        # Chọn chiến lược mặc định khi yêu cầu không chỉ định.
        strategy = payload.get("strategy", "ma_crossover")
        # Only the parameters of the REQUESTED strategy are forwarded.
        # A stale value left in the form for the other strategy cannot
        # make the request invalid, and the engine never sees it.
        # Loại tham số không thuộc chiến lược đang chọn.
        parameters = collect_parameters(strategy, payload)

        # Chuẩn bị dữ liệu đầu vào và các giá trị mặc định cho tác vụ.
        kwargs = {
            "symbol": payload["symbol"],
            "strategy_name": strategy,
            "train_period_days": payload.get("train_period_days", 180),
            "test_period_days": payload.get("test_period_days", 30),
            "step_days": payload.get("step_days", 20),
            "start_date": payload.get("start_date"),
            "end_date": payload.get("end_date"),
            "initial_capital": payload.get("initial_capital", 10000),
            "transaction_fee": payload.get("transaction_fee", 0.001),
            "slippage": payload.get("slippage", 0.0005),
            "parameters": parameters,
        }

        # Biến môi trường cho phép chạy trực tiếp trong tiến trình hiện tại.
        if os.getenv("HEAVY_WORKER_IN_PROCESS", "0").strip() in ("1", "true", "yes"):
            # Escape hatch for debugging: run in this process.
            return run_walk_forward_job(**kwargs)

        # Lỗi đầu vào được chuyển tiếp; lỗi tiến trình khác kích hoạt chạy dự phòng.
        try:
            return run_in_process(run_walk_forward_job, **kwargs)
        except (DataValidationError, BacktestError):
            # A rejected PARAMETER is not a broken child process - see the
            # note in `BacktestService._run_engine`. Retrying in-process
            # would fail the same way and cost the reader the message.
            raise
        except Exception as exc:  # noqa: BLE001 - fall back to the in-process path
            logger.warning(
                "Walk-forward child process failed (%s); falling back to in-process run.",
                exc,
            )
            return run_walk_forward_job(**kwargs)
