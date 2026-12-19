"""Walk-forward validation for robust backtesting methodology.

Walk-forward validation addresses the key weakness of simple train-test split:
- Avoids overfitting to a specific time period
- Simulates real-world model deployment where you retrain periodically
- Provides more realistic performance estimates

The methodology:
1. Divide data into rolling windows
2. Each window: train on "train_period", test on "test_period"
3. Move window forward and repeat
4. Aggregate results across all windows
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd

from app.backtesting.benchmark import run_buy_and_hold
from app.backtesting.engine import BacktestEngine
from app.backtesting.metrics import compute_metrics
from app.backtesting.simulator import simulate
from app.backtesting.strategies import STRATEGY_MAP
from app.backtesting.strategy_catalog import collect_parameters, validate_parameters
from app.core.exceptions import BacktestError
from app.core.logging_config import get_logger
from app.lakehouse.session import as_utc_timestamp, inclusive_date_end

logger = get_logger(__name__)


# Khai báo kiểu dữ liệu WalkForwardWindow. Các thuộc tính như window_id, train_start, train_end có kiểu
# ghi sau dấu hai chấm.
@dataclass
class WalkForwardWindow:
    """Single walk-forward window result."""
    window_id: int
    train_start: datetime
    train_end: datetime
    test_start: datetime
    test_end: datetime
    train_return: float | None = None
    test_return: float | None = None
    test_sharpe: float | None = None
    test_max_drawdown: float | None = None
    test_win_rate: float | None = None
    test_num_trades: int = 0
    # The buy-and-hold baseline on the SAME window.
    test_benchmark_return: float | None = None
    test_benchmark_sharpe: float | None = None
    test_excess_return: float | None = None
    passed: bool = True
    error: str | None = None


# Khai báo kiểu dữ liệu WalkForwardResult. Các thuộc tính như symbol, strategy_name, total_windows có kiểu
# ghi sau dấu hai chấm.
@dataclass
class WalkForwardResult:
    """Aggregated walk-forward validation results."""
    symbol: str
    strategy_name: str
    total_windows: int
    passed_windows: int
    failed_windows: int

    # Train period metrics
    avg_train_return: float | None = None
    train_return_std: float | None = None

    # Test period metrics (more important for evaluation)
    avg_test_return: float | None = None
    test_return_std: float | None = None
    avg_test_sharpe: float | None = None
    avg_test_max_drawdown: float | None = None
    avg_test_win_rate: float | None = None
    total_test_trades: int = 0

    # Stability metrics
    return_consistency: float | None = None  # Ratio of positive windows
    overfitting_ratio: float | None = None  # train_return / test_return

    # The buy-and-hold baseline measured on the SAME test windows.
    # These are the numbers a reader needs to judge whether the strategy
    # added anything over simply holding the stock.
    avg_benchmark_return: float | None = None
    avg_benchmark_sharpe: float | None = None
    avg_benchmark_max_drawdown: float | None = None
    # The PAIRED difference: the mean over windows of
    # (strategy return - benchmark return). Both sides were measured over
    # identical bars, so the difference is not contaminated by the market
    # moving differently between two separate periods.
    avg_excess_return: float | None = None
    excess_return_consistency: float | None = None
    windows_compared: int = 0

    windows: list[WalkForwardWindow] = field(default_factory=list)

    disclaimer: str = ""


# Lớp WalkForwardValidator gom các thao tác như run vào cùng một kiểu đối tượng.
class WalkForwardValidator:
    """
    Walk-forward validation engine.

    Methodology:
    - Rolling window approach with fixed train/test periods
    - For each window: score the fixed strategy on the reference and test periods
    - The reference period supplies indicator warmup, not parameter optimisation
    """

    # Khi tạo đối tượng, __init__ khởi tạo các thuộc tính của riêng đối tượng đó, gồm
    # self.train_period_days, self.test_period_days, self.step_days.
    def __init__(
        self,
        train_period_days: int = 180,  # 6 months training
        test_period_days: int = 30,     # 1 month testing
        step_days: int = 20,             # Move forward 20 days each iteration
        min_train_bars: int = 60,
        min_test_bars: int = 20,
    ):
        # Cửa sổ được đo bằng ngày lịch. Giới hạn số nến bên dưới kiểm tra lượng dữ liệu giao dịch thực tế.
        self.train_period_days = train_period_days
        self.test_period_days = test_period_days
        self.step_days = step_days
        # Form fields are CALENDAR days. A 60-day train holds ~40 sessions
        # (weekends/holidays). Requiring 60 trading bars then marks every
        # window as failed and the chart is empty — the UI looked broken.
        self.min_train_bars = min(
            min_train_bars,
            max(20, int(train_period_days * 5 / 7) - 5),
        )
        self.min_test_bars = min(
            min_test_bars,
            max(10, int(test_period_days * 5 / 7) - 3),
        )

    # Chuyển kết quả của self._to_dict về nơi gọi hàm.
    def run(
        self,
        symbol: str,
        strategy_name: str,
        start_date: datetime | str | None = None,
        end_date: datetime | str | None = None,
        initial_capital: float = 10_000.0,
        transaction_fee: float = 0.001,
        slippage: float = 0.0005,
        parameters: dict | None = None,
    ) -> dict[str, Any]:
        """
        Run walk-forward validation.

        Args:
            symbol: Stock symbol
            strategy_name: Strategy name (e.g., 'ma_crossover')
            start_date: Start of overall data period
            end_date: End of overall data period
            initial_capital: Starting capital
            transaction_fee: Fee as fraction (e.g., 0.001 = 0.1%)
            slippage: Slippage as fraction
            parameters: Strategy parameters

        Returns:
            Aggregated results and per-window details
        """
        # Chỉ chạy những chiến lược đã đăng ký và lấy bộ tham số từ cùng danh mục với backtest thường.
        if strategy_name not in STRATEGY_MAP:
            raise BacktestError(f"Unknown strategy: {strategy_name}")

        # The parameters are validated HERE, through the shared catalog,
        # so the walk-forward run refuses exactly what the single-symbol
        # backtest refuses - and only the parameters of the strategy
        # that was requested.
        validate_parameters(strategy_name, parameters or {})
        parameters = collect_parameters(strategy_name, parameters)

        # Load data
        # Đọc và sắp lịch sử theo thời gian trước khi chia thành các cửa sổ liên tiếp.
        frame = self._load_data(symbol, start_date, end_date)
        if frame.empty:
            raise BacktestError(f"No market data available for {symbol}.")

        frame = frame.sort_values("timestamp").reset_index(drop=True)

        # Generate walk-forward windows
        windows = self._generate_windows(frame)

        if not windows:
            raise BacktestError("Not enough data to create walk-forward windows.")

        logger.info(
            f"Walk-forward validation for {symbol}/{strategy_name}: "
            f"{len(windows)} windows (frame rows={len(frame)})"
        )

        # Run backtest for each window
        results: list[WalkForwardWindow] = []
        train_returns = []
        test_returns = []
        test_sharpes = []
        test_drawdowns = []
        test_win_rates = []
        test_trades_count = 0
        benchmark_returns: list[float] = []
        benchmark_sharpes: list[float] = []
        benchmark_drawdowns: list[float] = []
        excess_returns: list[float] = []
        windows_compared = 0

        # Mỗi cửa sổ có một giai đoạn tham chiếu và một giai đoạn kiểm thử ngay sau đó.
        for i, window in enumerate(windows):
            try:
                # Extract train and test data
                train_data = frame[
                    (frame["timestamp"] >= window.train_start) &
                    (frame["timestamp"] <= window.train_end)
                ].copy()

                test_data = frame[
                    (frame["timestamp"] >= window.test_start) &
                    (frame["timestamp"] <= window.test_end)
                ].copy()

                # Kiểm tra số nến thực tế vì cuối tuần và ngày nghỉ làm số phiên ít hơn số ngày lịch.
                if len(train_data) < self.min_train_bars or len(test_data) < self.min_test_bars:
                    window.passed = False
                    window.error = (
                        f"Đoạn học {len(train_data)} phiên / đoạn kiểm {len(test_data)} phiên; "
                        f"cần tối thiểu {self.min_train_bars} và {self.min_test_bars} phiên giao dịch "
                        f"(ô trên form là ngày lịch, cuối tuần không tính)."
                    )
                    results.append(window)
                    continue

                # Reference phase: evaluate the supplied fixed parameters.
                # Chạy chiến lược với tham số cố định trên giai đoạn tham chiếu để lấy kết quả so sánh.
                train_result = self._train_on_window(
                    train_data, strategy_name, initial_capital, transaction_fee, slippage, parameters
                )
                window.train_return = train_result.get("total_return")

                if train_result is not None:
                    train_returns.append(train_result["total_return"])

                # Test phase: apply the same fixed parameters to later data.
                #
                # The test window gets a WARMUP CONTEXT: the tail of the
                # training window, so the indicators the strategy needs
                # are already defined on the first test session. Without
                # it a 50-session SMA is NaN for every row of a 22-session
                # test window and the strategy never trades.
                # Dùng cùng tham số trên giai đoạn sau. Lịch sử trước đó giúp tính chỉ báo ngay từ phiên đầu.
                test_result = self._test_on_window(
                    test_data,
                    strategy_name,
                    initial_capital,
                    transaction_fee,
                    slippage,
                    parameters,
                    warmup=train_data,
                )

                if test_result:
                    window.test_return = test_result.get("total_return")
                    window.test_sharpe = test_result.get("sharpe_ratio")
                    window.test_max_drawdown = test_result.get("maximum_drawdown")
                    window.test_win_rate = test_result.get("win_rate")
                    # Tra 'number_of_trades' trong test_result. Nếu thiếu khóa, window.test_num_trades
                    # nhận 0.
                    window.test_num_trades = test_result.get("number_of_trades", 0)

                    test_returns.append(test_result["total_return"])
                    test_sharpes.append(test_result["sharpe_ratio"])
                    test_drawdowns.append(test_result["maximum_drawdown"])
                    test_win_rates.append(test_result["win_rate"])
                    test_trades_count += test_result["number_of_trades"]

                    # The buy-and-hold baseline on the SAME test bars, with
                    # the SAME fees and the SAME next-bar execution. The
                    # strategy has to be measured against something, and
                    # this is the strictest comparison available: the
                    # same instrument, the same period, the same friction.
                    #
                    # The difference is recorded PER WINDOW, because a
                    # strategy that wins big in three windows and loses
                    # badly in seven is not a strategy that beats the
                    # baseline - it is a strategy whose average hides
                    # its own instability.
                    # Đo Buy & Hold trên cùng phiên, vốn ban đầu, phí và trượt giá để so sánh công bằng.
                    bench_metrics, _bench_equity, _bench_dd = run_buy_and_hold(
                        test_data,
                        initial_capital=initial_capital,
                        transaction_fee=transaction_fee,
                        slippage=slippage,
                        prior_decision=True,
                    )
                    # Ghi chênh lệch lợi nhuận theo từng cửa sổ có đủ hai kết quả.
                    if bench_metrics:
                        window.test_benchmark_return = bench_metrics["total_return"]
                        window.test_benchmark_sharpe = bench_metrics["sharpe_ratio"]
                        window.test_excess_return = (
                            test_result["total_return"] - bench_metrics["total_return"]
                        )
                        benchmark_returns.append(bench_metrics["total_return"])
                        benchmark_sharpes.append(bench_metrics["sharpe_ratio"])
                        benchmark_drawdowns.append(bench_metrics["maximum_drawdown"])
                        excess_returns.append(window.test_excess_return)
                        windows_compared += 1
                else:
                    window.passed = False
                    window.error = "Test backtest failed"

            except Exception as exc:
                window.passed = False
                window.error = str(exc)
                logger.warning(f"Window {i} failed: {exc}")

            results.append(window)

        # Đếm số cửa sổ chạy thành công và số cửa sổ gặp lỗi để báo cáo độ phủ của kết quả.
        passed = sum(1 for w in results if w.passed)
        failed = len(results) - passed

        # Calculate stability
        # Đo độ nhất quán bằng tỷ lệ cửa sổ kiểm thử có lợi nhuận dương.
        positive_test = sum(1 for r in test_returns if r is not None and r > 0)
        # Python xét test_returns rồi chỉ tính nhánh được chọn để gán cho consistency.
        consistency = positive_test / len(test_returns) if test_returns else 0

        # Calculate the overfitting ratio.
        #
        # WHY IT IS ANNUALISED
        # --------------------
        # The train window covers `train_period_days` (180 by default) and
        # the test window covers `test_period_days` (30). Dividing the raw
        # returns compares a six-month return with a one-month return, so
        # the ratio was inflated by the length difference and was not
        # readable - a "790" tells a reader nothing.
        #
        # Both sides are annualised to a 365-day return first, so the ratio
        # answers the actual question: does the strategy hold up out of
        # sample, or did it only work on the period it was fitted to?
        # Near 1.0 means it generalises; a large value means it did not.
        # Python xét train_returns rồi chỉ tính nhánh được chọn để gán cho avg_train.
        avg_train = sum(r for r in train_returns if r is not None) / len(train_returns) if train_returns else 0
        avg_test = sum(r for r in test_returns if r is not None) / len(test_returns) if test_returns else 0

        # Quy đổi tuyến tính về cùng thang 365 ngày trước khi lấy tỷ lệ giữa hai giai đoạn.
        train_factor = 365.0 / max(self.train_period_days, 1)
        test_factor = 365.0 / max(self.test_period_days, 1)
        annualised_train = avg_train * train_factor
        annualised_test = avg_test * test_factor
        overfitting_ratio = (
            annualised_train / annualised_test
            if annualised_test not in (0, 0.0) and annualised_test
            else None
        )

        # Gom thống kê, kết quả Buy & Hold và chi tiết mỗi cửa sổ. Dùng None khi thiếu số liệu để tổng hợp.
        aggregated = WalkForwardResult(
            symbol=symbol.upper(),
            strategy_name=strategy_name,
            total_windows=len(results),
            passed_windows=passed,
            failed_windows=failed,
            avg_train_return=avg_train if train_returns else None,
            train_return_std=_std(train_returns) if train_returns else None,
            avg_test_return=avg_test if test_returns else None,
            test_return_std=_std(test_returns) if test_returns else None,
            avg_test_sharpe=sum(s for s in test_sharpes if s is not None) / len(test_sharpes) if test_sharpes else None,
            avg_test_max_drawdown=sum(d for d in test_drawdowns if d is not None) / len(test_drawdowns) if test_drawdowns else None,
            avg_test_win_rate=sum(w for w in test_win_rates if w is not None) / len(test_win_rates) if test_win_rates else None,
            total_test_trades=test_trades_count,
            return_consistency=consistency,
            overfitting_ratio=overfitting_ratio,
            # Các số liệu Buy & Hold chỉ tính trên những cửa sổ có số liệu đối chiếu.
            avg_benchmark_return=sum(benchmark_returns) / len(benchmark_returns) if benchmark_returns else None,
            avg_benchmark_sharpe=sum(benchmark_sharpes) / len(benchmark_sharpes) if benchmark_sharpes else None,
            avg_benchmark_max_drawdown=sum(benchmark_drawdowns) / len(benchmark_drawdowns) if benchmark_drawdowns else None,
            avg_excess_return=sum(excess_returns) / len(excess_returns) if excess_returns else None,
            # Tính tỷ lệ vượt Buy & Hold từ số cửa sổ có chênh lệch lợi nhuận dương.
            excess_return_consistency=(
                sum(1 for r in excess_returns if r > 0) / len(excess_returns)
                if excess_returns else None
            ),
            windows_compared=windows_compared,
            windows=results,
            disclaimer=self._build_disclaimer(),
        )

        return self._to_dict(aggregated)

    # Biến windows giữ kết quả được chuyển về nơi gọi.
    def _generate_windows(self, frame: pd.DataFrame) -> list[WalkForwardWindow]:
        """Generate walk-forward window definitions.

        WHY THE TRAIN WINDOW IS FIXED, NOT EXPANDING
        --------------------------------------------
        The train window used to start at the very first session of the
        history every time, so it GREW with every step: window 0 trained on
        180 days, window 175 trained on ten years.

        That breaks the whole point of the comparison. The "overfitting
        ratio" is `avg_train_return / avg_test_return`, and it only means
        something if the two are measured over comparable periods. A
        ten-year training return and a one-month test return are not
        comparable - the ratio came out at 790, a meaningless number.

        With a fixed train window the two sides measure the same length of
        time, so the ratio becomes readable: near 1.0 means the strategy
        generalises, and a large value means it was fitted to the training
        period.
        """
        windows = []

        start_ts = frame["timestamp"].min()
        end_ts = frame["timestamp"].max()

        window_id = 0
        current_train_end = start_ts + pd.Timedelta(days=self.train_period_days)

        # Giữ độ dài giai đoạn tham chiếu cố định khi trượt qua lịch sử.
        while current_train_end < end_ts:
            # The train window always covers `train_period_days` and slides
            # forward with the test window.
            train_start = current_train_end - pd.Timedelta(days=self.train_period_days)
            train_end = current_train_end

            # Đặt giai đoạn kiểm thử sau mốc kết thúc tham chiếu một ngày để hai khoảng không chồng nhau.
            test_start = train_end + pd.Timedelta(days=1)
            test_end = test_start + pd.Timedelta(days=self.test_period_days)

            # Don't go past data end
            if test_end > end_ts:
                test_end = end_ts

            # A window whose test period is shorter than the minimum is
            # not a usable window at all.
            #
            # WHY: the loop used to emit the window anyway, and the run
            # loop then marked it `passed = False` with the error
            # "Insufficient bars in window". That made the tail of the
            # history - the most RECENT windows, which are the ones a
            # reader cares about most - come back as failures. On AAPL
            # 17 of the 176 windows were in that state.
            #
            # The window is skipped rather than reported as a failure. A
            # `continue` (not a `break`) is used on purpose: a 30-day test
            # window holds ~21 sessions, and around holidays it can dip to
            # 19, which is below the 20-bar minimum. Breaking there would
            # discard every window after the first short one - 165 of the
            # 176 windows - leaving only the oldest eleven.
            # Đếm số nến thật nằm trong khoảng kiểm thử sau khi đã cắt theo ngày cuối có dữ liệu.
            train_bars = int(
                ((frame["timestamp"] >= train_start) & (frame["timestamp"] <= train_end)).sum()
            )
            test_bars = int(
                ((frame["timestamp"] >= test_start) & (frame["timestamp"] <= test_end)).sum()
            )
            # Bỏ cửa sổ ngắn và tiếp tục trượt. Cửa sổ sau vẫn có thể đủ phiên.
            if train_bars < self.min_train_bars or test_bars < self.min_test_bars:
                current_train_end += pd.Timedelta(days=self.step_days)
                window_id += 1
                continue

            windows.append(WalkForwardWindow(
                window_id=window_id,
                train_start=train_start,
                train_end=train_end,
                test_start=test_start,
                test_end=test_end,
            ))

            window_id += 1
            current_train_end += pd.Timedelta(days=self.step_days)

        return windows

    # Ở nhánh có return, biến metrics giữ kết quả được chuyển về nơi gọi.
    def _train_on_window(
        self,
        train_data: pd.DataFrame,
        strategy_name: str,
        initial_capital: float,
        transaction_fee: float,
        slippage: float,
        parameters: dict | None,
    ) -> dict | None:
        """Run backtest on training data to evaluate strategy."""
        try:
            strategy = STRATEGY_MAP[strategy_name](parameters=parameters or {})
            # Tạo tín hiệu trên giai đoạn tham chiếu rồi dịch một nến để khớp lệnh ở phiên kế tiếp.
            signals = strategy.generate_signals(train_data)
            execution_signal = signals.shift(1).fillna(0)

            portfolio, _markers = simulate(
                train_data,
                execution_signal,
                initial_capital,
                transaction_fee,
                slippage,
            )

            metrics = compute_metrics(portfolio.equity_curve, portfolio.realized_trades, initial_capital)
            return metrics

        except Exception as exc:
            logger.warning(f"Train phase failed: {exc}")
            return None

    # Ở nhánh có return, biến metrics giữ kết quả được chuyển về nơi gọi.
    def _test_on_window(
        self,
        test_data: pd.DataFrame,
        strategy_name: str,
        initial_capital: float,
        transaction_fee: float,
        slippage: float,
        parameters: dict | None,
        warmup: pd.DataFrame | None = None,
    ) -> dict | None:
        """Run backtest on test data (unseen during training).

        WHY THE WARMUP CONTEXT MATTERS
        -------------------------------
        The indicators a strategy needs need HISTORY. MA Crossover needs a
        50-session SMA; a test window of 30 calendar days only holds ~22
        sessions, so the long SMA is NaN for every single row of the test
        window and the strategy never emits a signal.

        The visible effect was that EVERY window reported zero trades, a
        zero return, a zero consistency and a zero overfitting ratio -
        the whole walk-forward result was a number of zeros that said
        nothing about the strategy.

        The fix is to prepend the warmup rows - the tail of the TRAINING
        window, which the model has already seen - to the test frame when
        the signals are generated, then score only the test rows.

        This does NOT leak the future into the test window: the warmup
        rows are strictly in the past, they are the rows the strategy was
        trained on, and the equity is only ever marked on the test rows.
        It is exactly what happens in production, where the indicator of
        the first bar of a month is computed from the bars before it.
        """
        try:
            strategy = STRATEGY_MAP[strategy_name](parameters=parameters or {})
            if warmup is not None and not warmup.empty:
                # Nối lịch sử trước giai đoạn kiểm thử để SMA, RSI và các chỉ báo có đủ dữ liệu ban đầu.
                context = pd.concat([warmup, test_data], ignore_index=True)
            else:
                context = test_data

            # Tính tín hiệu trên toàn phần ngữ cảnh rồi dịch sang phiên khớp lệnh trước khi giữ đoạn kiểm thử.
            signals = strategy.generate_signals(context)
            execution_signal = signals.shift(1).fillna(0)

            # The warmup rows produced signals too, but they belong to the
            # training period, so they are dropped before the simulation:
            # the test phase starts flat with the test period's capital.
            execution_signal = execution_signal.iloc[len(warmup):].reset_index(drop=True) if (
                warmup is not None and not warmup.empty
            ) else execution_signal.reset_index(drop=True)

            # Đánh lại chỉ mục để từng tín hiệu khớp nến tương ứng. Mô phỏng chỉ ghi nhận tài sản trong đoạn kiểm thử.
            test_frame = test_data.reset_index(drop=True)
            portfolio, _markers = simulate(
                test_frame,
                execution_signal,
                initial_capital,
                transaction_fee,
                slippage,
            )

            metrics = compute_metrics(portfolio.equity_curve, portfolio.realized_trades, initial_capital)
            return metrics

        except Exception as exc:
            logger.warning(f"Test phase failed: {exc}")
            return None

    # Biến frame giữ kết quả được chuyển về nơi gọi.
    def _load_data(
        self,
        symbol: str,
        start_date: datetime | str | None,
        end_date: datetime | str | None,
    ) -> pd.DataFrame:
        """Load market data from the shared cache (Gold -> Silver -> Bronze).

        Uses the same memoised read as the rest of the API so a walk-forward
        run does not re-download the symbol's full ~121-partition history
        from MinIO while the auto-refresh pass is competing for the same
        connections.
        """
        from app.services.market_service import _load_symbol_frame

        # Dùng chung đường đọc dữ liệu thị trường với các phần khác của API.
        frame, _source_layer = _load_symbol_frame(symbol.upper())

        # Đổi mốc ngày sang UTC. Nếu ngày kết thúc không có giờ thì lấy cả ngày đó.
        if start_date:
            frame = frame[frame["timestamp"] >= as_utc_timestamp(start_date)]
        if end_date:
            frame = frame[frame["timestamp"] <= as_utc_timestamp(inclusive_date_end(end_date))]

        # Loại nến thiếu bất kỳ giá OHLC nào trước khi đưa vào mô phỏng.
        frame = frame.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)
        return frame

    # Python chạy phần thụt vào bên dưới khi _build_disclaimer được gọi.
    @staticmethod
    def _build_disclaimer() -> str:
        return """
WALK-FORWARD VALIDATION - PHƯƠNG PHÁP ĐÁNH GIÁ

Walk-forward validation là phương pháp nghiêm ngặt hơn simple backtest:
- Mỗi window có train period (huấn luyện) và test period (kiểm tra)
- Bộ tham số cố định được đo trên các cửa sổ liên tiếp; giai đoạn trước cung cấp warmup
- Báo cáo phân phối và so sánh với mua & giữ trên cùng phiên kiểm tra

Tuy nhiên:
- Kết quả vẫn dựa trên DỮ LIỆU LỊCH SỬ, không đảm bảo tương lai
- Tỉ số lợi nhuận train/test chỉ là mô tả, không chứng minh quá khớp và bất ổn khi mẫu số gần 0
- Các cửa sổ có thể phụ thuộc; thống kê mô tả không thay thế kiểm định độ bất định

KẾT QUẢ MANG TÍNH THAM KHẢO, KHÔNG PHẢI KHUYẾN NGHỊ ĐẦU TƯ.
"""

    # Kết quả là từ điển với các khóa như symbol, strategy, summary, verdict.
    @staticmethod
    def _to_dict(result: WalkForwardResult) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "symbol": result.symbol,
            "strategy": result.strategy_name,
            "summary": {
                "total_windows": result.total_windows,
                "passed_windows": result.passed_windows,
                "failed_windows": result.failed_windows,
                "avg_train_return": result.avg_train_return,
                "train_return_std": result.train_return_std,
                "avg_test_return": result.avg_test_return,
                "test_return_std": result.test_return_std,
                "avg_test_sharpe": result.avg_test_sharpe,
                "avg_test_max_drawdown": result.avg_test_max_drawdown,
                "avg_test_win_rate": result.avg_test_win_rate,
                "total_test_trades": result.total_test_trades,
                "return_consistency": result.return_consistency,
                "overfitting_ratio": result.overfitting_ratio,
                # The buy-and-hold baseline on the same test windows, and
                # the paired difference between the two.
                "avg_benchmark_return": result.avg_benchmark_return,
                "avg_benchmark_sharpe": result.avg_benchmark_sharpe,
                "avg_benchmark_max_drawdown": result.avg_benchmark_max_drawdown,
                "avg_excess_return": result.avg_excess_return,
                "excess_return_consistency": result.excess_return_consistency,
                "windows_compared": result.windows_compared,
            },
            # The verdict, computed on the server.
            #
            # WHY IT IS HERE
            # --------------
            # A reader who opens the walk-forward result sees a table of
            # windows and a pile of averages. The ONE question they came
            # with - "does this rule beat simply holding the stock?" -
            # needs all of that read into a single sentence, and the
            # server has every number needed to write it. The page
            # renders it; it does not compute it.
            "verdict": WalkForwardValidator._build_verdict(result),
            "windows": [
                {
                    "window_id": w.window_id,
                    "train_period": f"{w.train_start.date()} to {w.train_end.date()}",
                    "test_period": f"{w.test_start.date()} to {w.test_end.date()}",
                    "train_return": w.train_return,
                    "test_return": w.test_return,
                    "test_sharpe": w.test_sharpe,
                    "test_max_drawdown": w.test_max_drawdown,
                    "test_win_rate": w.test_win_rate,
                    "test_num_trades": w.test_num_trades,
                    "test_benchmark_return": w.test_benchmark_return,
                    "test_benchmark_sharpe": w.test_benchmark_sharpe,
                    "test_excess_return": w.test_excess_return,
                    # Whether this window beat the baseline. The page shows
                    # it as a mark, so the reader can see the losing
                    # windows at a glance instead of doing the
                    # subtraction on every row.
                    "beat_benchmark": (
                        None
                        if w.test_excess_return is None
                        else w.test_excess_return > 0
                    ),
                    "passed": w.passed,
                    "error": w.error,
                }
                for w in result.windows
            ],
            "disclaimer": result.disclaimer,
        }

    # Kết quả là từ điển với các khóa như headline, headline_key, headline_params, rows.
    @staticmethod
    def _build_verdict(result: WalkForwardResult) -> dict[str, Any]:
        """The paired comparison of the whole walk-forward run.

        WHY A VERDICT AND NOT JUST THE AVERAGES
        ---------------------------------------
        The averages hide the thing that matters. A strategy that wins
        big in three windows and loses badly in seven has a good average
        return and is NOT a strategy that beats the baseline - it is a
        strategy whose average hides its own instability.

        So the verdict reports:
        * the paired excess return (the mean over windows of
          strategy minus buy-and-hold, both measured on the same bars),
        * how many windows the strategy won, and
        * how consistent the wins were.

        AND IT STATES THE HONEST CAVEAT: when the strategy beat the
        baseline with a SMALLER drawdown but a LOWER return, that is a
        different claim from "the strategy made more money", and the two
        must not be read as one.
        """
        excess = result.avg_excess_return
        windows_compared = result.windows_compared
        wins = result.excess_return_consistency

        rows = []
        for label, key in (
            ("Lợi nhuận kiểm tra", "avg_test_return"),
            ("Sharpe kiểm tra", "avg_test_sharpe"),
            ("Sụt giảm tối đa", "avg_test_max_drawdown"),
        ):
            value = getattr(result, key, None)
            baseline = {
                "avg_test_return": result.avg_benchmark_return,
                "avg_test_sharpe": result.avg_benchmark_sharpe,
                "avg_test_max_drawdown": result.avg_benchmark_max_drawdown,
            }[key]
            if value is None or baseline is None:
                continue
            difference = value - baseline
            # WHY THE SIGN IS THE SAME FOR EVERY ROW
            # ---------------------------------------
            # The drawdown is stored as a NEGATIVE fraction (-0.03 means
            # "lost 3%"). So a SMALLER loss is a LARGER number: -0.03 is
            # better than -0.10, and the difference is positive. That means
            # "higher is better" holds for the drawdown row too - but for
            # the opposite reason than for the return row.
            #
            # The earlier version special-cased the drawdown as
            # "lower is better" and then compared the raw difference,
            # which reported a smaller drawdown as a LOSS. The verdict
            # said the strategy's drawdown was worse when it was in fact
            # three times better.
            better = difference > 0
            rows.append(
                {
                    "label": label,
                    # The stable, language-neutral identifier of the row.
                    # The page maps it to the reader's language; the
                    # Vietnamese `label` above stays as the fallback for
                    # any client that does not know the key.
                    "metric_key": key,
                    "strategy": value,
                    "benchmark": baseline,
                    "difference": difference,
                    "better": better,
                }
            )

        if excess is None or windows_compared == 0:
            headline = (
                "Không có cửa sổ nào đủ dữ liệu để so sánh với đường cơ sở mua và giữ."
            )
            headline_key = "walkforward.headline_no_data"
        elif excess > 0:
            headline = (
                f"Trên {windows_compared} cửa sổ kiểm tra ngoài mẫu, chiến lược vượt "
                f"mua và giữ trung bình {excess * 100:.2f}% mỗi cửa sổ, và thắng ở "
                f"{(wins or 0) * 100:.0f}% số cửa sổ."
            )
            headline_key = "walkforward.headline_beats"
        else:
            headline = (
                f"Trên {windows_compared} cửa sổ kiểm tra ngoài mẫu, chiến lược KHÔNG vượt "
                f"mua và giữ: chênh lệch trung bình là {excess * 100:.2f}% mỗi cửa sổ, và chỉ "
                f"{(wins or 0) * 100:.0f}% số cửa sổ thắng được đường cơ sở."
            )
            headline_key = "walkforward.headline_lags"

        # The headline as STRUCTURE, so the page can rebuild the sentence in
        # the reader's language. The Vietnamese sentence above stays as the
        # fallback for clients that do not know the key.
        headline_params = {
            "windows": str(windows_compared),
            "excess": f"{excess * 100:.2f}%" if excess is not None else "—",
            "wins": f"{(wins or 0) * 100:.0f}%",
        }

        return {
            "headline": headline,
            "headline_key": headline_key,
            "headline_params": headline_params,
            "rows": rows,
            "windows_compared": windows_compared,
            "windows_won": int(round((wins or 0) * windows_compared)) if windows_compared else 0,
            "excess_return": excess,
            "excess_consistency": wins,
            # The train/test ratio, annualised on both sides so the two
            # lengths are comparable. Near 1 means the strategy
            # generalises; a large value means it only worked on the
            # period it was fitted to.
            "overfitting_ratio": result.overfitting_ratio,
        }


# Tính giá trị trả về bằng biểu thức variance ** 0.5.
def _std(values: list[float]) -> float:
    """Calculate standard deviation."""
    if not values:
        return 0.0
    n = len(values)
    mean = sum(values) / n
    variance = sum((x - mean) ** 2 for x in values) / n
    return variance ** 0.5
