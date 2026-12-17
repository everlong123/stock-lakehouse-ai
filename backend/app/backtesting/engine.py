"""Event-driven research backtest engine with next-bar execution."""

from __future__ import annotations

from datetime import datetime

import pandas as pd

from app.backtesting.benchmark import run_buy_and_hold
from app.backtesting.metrics import compute_metrics, drawdown_series
from app.backtesting.simulator import simulate
from app.backtesting.strategies import STRATEGY_MAP
from app.backtesting.strategy_catalog import validate_parameters
from app.core.exceptions import BacktestError
from app.core.logging_config import get_logger
from app.lakehouse.session import as_utc_timestamp, inclusive_date_end

logger = get_logger(__name__)


# Trong thân hàm có lời gọi validate_parameters(strategy_name, parameters).
def _validate_parameters(strategy_name: str, parameters: dict) -> None:
    """Reject the parameter values that make a strategy meaningless.

    WHY THE ENGINE CHECKS AND NOT ONLY THE HTTP SCHEMA
    ---------------------------------------------------
    The engine is called from four places: the HTTP endpoint, the AI
    agent's tools, the walk-forward runner and the nightly job. Only the
    first goes through the request schema. A rule that lives only in the
    schema is a rule the other three paths can violate.

    The failures this prevents are not cosmetic:

    * A zero-length rolling window makes the indicator maths divide by
      zero or produce an empty series. The exception escapes the worker
      process, so the caller gets "Internal server error" and no idea
      which window was wrong.
    * A "short" window that is not shorter than the "long" window is not
      a faster version of the same rule - it is a different rule with
      confusing names. The backtest runs, returns a plausible-looking
      number, and the number describes a strategy nobody intended to
      test. That is worse than an error.
    WHY THE CATALOG AND NOT AN INLINE CHECK
    ---------------------------------------
    The rules live in ``app/backtesting/strategy_catalog.py`` so the
    schema, the engine and the UI all enforce the same thing. The
    catalog also applies the rule of the REQUESTED strategy only: an MA
    run is not refused because the (unused) RSI thresholds are out of
    order, and vice versa.
    """
    # Dùng chung quy tắc của catalog cho cả các đường gọi ngoài HTTP.
    validate_parameters(strategy_name, parameters)


# Lớp BacktestEngine gom các thao tác như run vào cùng một kiểu đối tượng.
class BacktestEngine:
    """
    Signal on close of bar t, execute at open (fallback close) of bar t+1.
    This avoids look-ahead bias.
    """

    # Biến result giữ kết quả được chuyển về nơi gọi.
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
    ) -> dict:
        # Chạy backtest trên dữ liệu lịch sử và trả kết quả cùng đường cơ sở.
        # Từ chối tên chiến lược không có và vốn ban đầu không dương.
        if strategy_name not in STRATEGY_MAP:
            raise BacktestError(f"Unknown strategy: {strategy_name}")
        if initial_capital <= 0:
            raise BacktestError("initial_capital must be positive.")

        # The parameters are checked HERE as well as in the request
        # schema, because the engine is also called from the agent, the
        # walk-forward runner and the nightly job - paths that do not go
        # through the HTTP schema.
        #
        # WHY IT MATTERS: a zero-length rolling window makes the
        # indicator maths produce an empty or NaN series, and the failure
        # surfaces as an unhandled exception inside the worker process.
        # The caller sees HTTP 500 with "Internal server error" and no
        # idea which window was wrong. A `BacktestError` carries the
        # reason out of the worker, so the reader is told what to fix.
        _validate_parameters(strategy_name, parameters or {})

        # Tải các nến trong khoảng yêu cầu, tạo chiến lược và tính tín hiệu.
        frame = self._load_ohlcv(symbol, start_date, end_date)
        strategy = STRATEGY_MAP[strategy_name](parameters=parameters or {})
        signals = strategy.generate_signals(frame)
        # Shift execution by one bar: act on the next open/close.
        # Dời tín hiệu sang nến kế tiếp; nến đầu không có tín hiệu trước đó.
        execution_signal = signals.shift(1).fillna(0)

        # Mô phỏng giao dịch có phí và trượt giá, rồi tính chỉ số danh mục.
        portfolio, markers = simulate(
            frame,
            execution_signal,
            initial_capital,
            transaction_fee,
            slippage,
        )

        # Replay the same orders without friction. Adding fees back misses slippage and compounding.
        gross, _ = simulate(frame, execution_signal, initial_capital, 0, 0)
        params = parameters or {}
        if strategy_name == "ma_crossover":
            fast = int(params.get("short_window", 20))
            slow = int(params.get("long_window", 50))
            buy, sell = f"SMA({fast}) > SMA({slow})", f"SMA({fast}) <= SMA({slow})"
        else:
            rsi = f"RSI({int(params.get('rsi_period', 14))})"
            buy = f"{rsi} < {params.get('lower_threshold', 30)}"
            sell = f"{rsi} > {params.get('upper_threshold', 70)}"

        metrics = compute_metrics(portfolio.equity_curve, portfolio.realized_trades, initial_capital)

        # The buy-and-hold benchmark on the SAME bars, with the SAME fees
        # and the SAME next-bar execution convention. Without it the
        # strategy's return has nothing to be measured against.
        bench_metrics, bench_equity, bench_drawdown = run_buy_and_hold(
            frame,
            initial_capital=initial_capital,
            transaction_fee=transaction_fee,
            slippage=slippage,
        )

        # Chuẩn hóa kết quả, lịch sử vốn, giao dịch và so sánh để trả về.
        result = {
            "symbol": symbol.upper(),
            "strategy": strategy_name,
            "start_date": str(frame["timestamp"].iloc[0]),
            "end_date": str(frame["timestamp"].iloc[-1]),
            "initial_capital": initial_capital,
            "final_capital": metrics["final_capital"],
            "total_return": metrics["total_return"],
            "gross_return": gross.cash / initial_capital - 1,
            "total_fees": sum(t.fees for t in portfolio.realized_trades),
            "cost_impact": gross.cash - portfolio.cash,
            "data_version": frame.attrs.get("data_version"),
            "win_rate": metrics["win_rate"],
            "sharpe_ratio": metrics["sharpe_ratio"],
            "maximum_drawdown": metrics["maximum_drawdown"],
            "number_of_trades": metrics["number_of_trades"],
            "profit_factor": metrics["profit_factor"],
            "parameters": {
                **(parameters or {}),
                "transaction_fee": transaction_fee,
                "slippage": slippage,
            },
            "equity_curve": [
                {
                    "timestamp": str(point["timestamp"]),
                    "equity": float(point["equity"]),
                    "price": float(point["price"]),
                }
                for point in portfolio.equity_curve
            ],
            "drawdown": [
                {"timestamp": str(point["timestamp"]), "drawdown": float(point["drawdown"])}
                for point in drawdown_series(portfolio.equity_curve)
            ],
            "trades": [
                {
                    "entry_signal": entry["signal_time"],
                    "exit_signal": exit_order["signal_time"],
                    "entry_reason": buy,
                    "exit_reason": "end_of_period" if exit_order.get("forced") else sell,
                    "entry_time": str(trade.entry_time),
                    "exit_time": str(trade.exit_time),
                    "entry_price": trade.entry_price,
                    "exit_price": trade.exit_price,
                    "quantity": trade.quantity,
                    "pnl": trade.pnl,
                    "return_pct": trade.return_pct,
                    # Both the entry and the exit fee. The PnL above is
                    # already net of them.
                    "fees": trade.fees,
                }
                for trade, entry, exit_order in zip(
                    portfolio.realized_trades, markers[::2], markers[1::2], strict=True
                )
            ],
            "markers": markers,
            # The baseline the strategy has to beat. The UI draws it on
            # the same axis as the strategy's equity curve.
            "benchmark": {
                "name": "buy_and_hold",
                "total_return": bench_metrics.get("total_return"),
                "sharpe_ratio": bench_metrics.get("sharpe_ratio"),
                "maximum_drawdown": bench_metrics.get("maximum_drawdown"),
                "final_capital": bench_metrics.get("final_capital"),
                "equity_curve": bench_equity,
                "drawdown": bench_drawdown,
            },
            # The two headline comparisons, so a reader does not have to
            # subtract the numbers by hand.
            "excess_return_vs_benchmark": (
                metrics["total_return"] - bench_metrics["total_return"]
                if bench_metrics else None
            ),
            "beat_benchmark": (
                metrics["total_return"] > bench_metrics["total_return"]
                if bench_metrics else None
            ),
            # The verdict, in the shape the reader actually needs: one
            # row per comparison, each with a plain-language reading.
            #
            # WHY THIS IS COMPUTED ON THE SERVER
            # -----------------------------------
            # The page used to show two SEPARATE blocks of metrics - the
            # strategy's numbers, then the baseline's numbers - and the
            # reader had to subtract them by hand to find the one thing
            # they cared about: did the timing add anything over just
            # holding the stock?
            #
            # The verdict is the paired comparison, computed once, here,
            # so the page cannot present two numbers side by side and
            # leave the reader to do the arithmetic. It also states the
            # caveat that matters most - a strategy that beats the
            # baseline by being out of the market most of the time is a
            # different claim from one that beats it while fully
            # invested.
            "verdict": self._build_verdict(metrics, bench_metrics, portfolio),
            "disclaimer": (
                "Backtesting evaluates historical hypothetical performance only. "
                "It does not prove that a strategy will be profitable in the future."
            ),
        }
        # Ghi tóm tắt lần chạy trước khi trả kết quả.
        logger.info(
            "Backtest %s %s return=%.4f trades=%s",
            symbol,
            strategy_name,
            metrics["total_return"],
            metrics["number_of_trades"],
        )
        return result

    # Kết quả là từ điển với các khóa như headline, headline_key, headline_params, rows.
    @staticmethod
    def _build_verdict(
        metrics: dict,
        bench_metrics: dict,
        portfolio,
    ) -> dict:
        """The paired comparison, ready for the page to render.

        Every entry carries the strategy's number, the baseline's
        number, the difference, and a one-line reading in plain
        language. The page renders the rows; it does not compute them.
        """
        # How much of the time the strategy actually held the stock.
        #
        # WHY IT MATTERS: a strategy that beats buy-and-hold by being
        # flat 80% of the time is a claim about TIMING, but it is a
        # different claim from "this rule finds good entries". Without
        # the exposure number the reader cannot tell the two apart.
        # Tỷ lệ phơi nhiễm là phần số điểm vốn được đánh dấu đang nắm giữ.
        equity = portfolio.equity_curve
        exposure = 0.0
        if equity:
            in_market = sum(1 for point in equity if point.get("in_market"))
            exposure = in_market / len(equity)

        # Kết quả là từ điển với các khóa như label, metric_key, strategy, benchmark.
        def row(label: str, key: str) -> dict | None:
            # Tạo một dòng so sánh; bỏ dòng khi thiếu một trong hai giá trị.
            value = metrics.get(key)
            baseline = bench_metrics.get(key) if bench_metrics else None
            if value is None or baseline is None:
                return None
            difference = value - baseline
            # WHY THE SIGN IS THE SAME FOR EVERY ROW
            # ---------------------------------------
            # The drawdown is stored as a NEGATIVE fraction (-0.03 means
            # "lost 3%"). A SMALLER loss is a LARGER number: -0.03 beats
            # -0.10, and the difference is positive. So "the difference is
            # positive" means "better" for the drawdown row too - but for
            # the opposite reason than for the return row.
            #
            # The earlier version special-cased the drawdown as
            # "lower is better" and then compared the raw difference,
            # which reported a smaller drawdown as a LOSS. The verdict
            # said the strategy's drawdown was worse when it was in fact
            # three times better.
            return {
                "label": label,
                # THE MACHINE KEY OF THE ROW.
                #
                # `label` is a Vietnamese sentence fragment, so the page
                # cannot translate it - it has no way to know that
                # "Tổng lợi nhuận" means "Total return". `metric_key` is
                # the stable, language-neutral identifier of the row, and
                # the page maps it to the active locale.
                #
                # Keeping both means the backend stays the single source
                # of truth for WHICH metrics are compared, while the
                # wording belongs to the layer that knows the reader's
                # language.
                "metric_key": key,
                "strategy": value,
                "benchmark": baseline,
                "difference": difference,
                "better": difference > 0,
                # A plain-language reading of the row, so the page does
                # not have to write one.
                "verdict": "tốt hơn" if difference > 0 else "kém hơn",
            }

        # Lập các dòng so sánh lợi nhuận, Sharpe và mức sụt giảm.
        rows = [
            row("Tổng lợi nhuận", "total_return"),
            row("Sharpe", "sharpe_ratio"),
            row("Sụt giảm tối đa", "maximum_drawdown"),
        ]

        # The headline: the ONE sentence the reader came for.
        #
        # WHY THE NUMBER IS IN PERCENTAGE POINTS
        # ---------------------------------------
        # `total_return` is a FRACTION: 3.046 means +304.6%, and 10.951
        # means +1095.1%. The difference between the two is a difference
        # of FRACTIONS, so it has to be scaled by 100 before it is
        # printed as a number the reader can read.
        #
        # The old code did that scaling correctly, but it printed the
        # result with a bare "%" - "thấp hơn 790.50%" - which reads as
        # "790% WORSE", when the real meaning is "790 percentage points
        # LOWER over ten years of compounding". Those are very different
        # claims, and the second one is easy to over-read.
        #
        # So the gap is now stated in percentage points, and when it is
        # small the sentence says so in words instead of printing a
        # decimal that implies more precision than the data has.
        # Chọn câu kết luận theo chênh lệch lợi nhuận tính bằng điểm phần trăm.
        excess = metrics.get("total_return")
        # Python xét bench_metrics rồi chỉ tính nhánh được chọn để gán cho baseline.
        baseline = bench_metrics.get("total_return") if bench_metrics else None
        if excess is None or baseline is None:
            headline = "Không đủ dữ liệu để so sánh với đường cơ sở mua và giữ."
            headline_key = "backtest.headline_no_data"
            headline_params: dict[str, str] = {}
        else:
            gap_points = (excess - baseline) * 100.0
            if abs(gap_points) < 1.0:
                # Under one percentage point the two are practically
                # tied; a precise number here would imply a precision
                # the data does not have.
                gap_text = "gần như ngang bằng (chênh lệch dưới 1 điểm phần trăm)"
                # The machine form of the gap. The page turns this into
                # the reader's language; the Vietnamese phrase above is
                # only the server-side fallback.
                gap_param = "tied"
                gap_value = ""
            else:
                gap_text = f"{abs(gap_points):.0f} điểm phần trăm"
                gap_param = "points"
                gap_value = f"{abs(gap_points):.0f}"

            # Chênh lệch bằng 0 cũng đi vào nhánh không vượt đường cơ sở.
            if gap_points > 0:
                headline = (
                    f"Chiến lược vượt mua và giữ {gap_text} "
                    f"trên toàn khoảng {len(equity)} phiên, với mức nắm giữ "
                    f"{exposure * 100:.0f}% thời gian."
                )
                headline_key = "backtest.headline_beats"
            else:
                headline = (
                    f"Chiến lược KHÔNG vượt mua và giữ: thấp hơn {gap_text} "
                    f"trên toàn khoảng {len(equity)} phiên, và chỉ nắm giữ "
                    f"{exposure * 100:.0f}% thời gian."
                )
                headline_key = "backtest.headline_lags"

            # THE HEADLINE AS STRUCTURE, NOT AS A SENTENCE.
            #
            # The sentence above is Vietnamese, so the page cannot show it
            # in another language. `headline_key` names the same claim in a
            # language-neutral way and `headline_params` carries the
            # numbers, so the page can rebuild the sentence in the
            # reader's language.
            #
            # `gap` is a NUMBER ("806"), never a phrase: the unit
            # ("percentage points") and the near-tie wording belong to
            # the language that has to say them.
            #
            # The Vietnamese sentence is still returned, because it is the
            # fallback for any client that does not know the key - and
            # because the server remains the single source of truth for
            # WHICH claim is being made.
            headline_params = {
                "gap": gap_value,
                "gap_kind": gap_param,
                "sessions": str(len(equity)),
                "exposure": f"{exposure * 100:.0f}%",
            }

        # Bỏ các dòng thiếu dữ liệu và trả thêm mức nắm giữ cùng số phiên.
        return {
            "headline": headline,
            "headline_key": headline_key,
            "headline_params": headline_params,
            "rows": [item for item in rows if item is not None],
            "exposure": exposure,
            "trades": metrics.get("number_of_trades", 0),
            "sessions": len(equity),
            "excess_return": (
                metrics["total_return"] - bench_metrics["total_return"]
                if bench_metrics
                else None
            ),
        }

    # Biến frame giữ kết quả được chuyển về nơi gọi.
    def _load_ohlcv(
        self,
        symbol: str,
        start_date: datetime | str | None,
        end_date: datetime | str | None,
    ) -> pd.DataFrame:
        # Tải và lọc OHLCV; yêu cầu ít nhất 60 nến có đủ giá.
        # Read through the shared market-service cache instead of going
        # straight to the lakehouse.
        #
        # WHY: a long-history symbol is split into ~121 monthly parquet
        # partitions. Reading them straight from MinIO on every backtest
        # meant a full re-download of the symbol's entire history, and while
        # the auto-refresh pass was rebuilding the same layers those reads
        # queued behind the refresh's own traffic. Measured on this box: the
        # same backtest took 1.2s standalone and 153s through the API, which
        # blew past the frontend's 90s timeout.
        #
        # The market service already caches a symbol's frame (LRU + TTL) and
        # the auto-refresh invalidates the entry for a symbol right after it
        # rewrites that symbol, so a backtest still sees fresh data - it just
        # does not re-download the whole history for every request.
        from app.services.market_service import _load_symbol_frame

        # Đọc dữ liệu mã chuẩn hóa; báo lỗi khi nguồn không có dữ liệu.
        frame, _source_layer = _load_symbol_frame(symbol.upper())
        if frame.empty:
            raise BacktestError(
                f"No market data available for {symbol}. Run the lakehouse pipeline first "
                f"(POST /api/v1/pipeline/run or wait for auto-refresh on startup)."
            )
        # Sắp xếp theo thời gian, lọc hai đầu bao gồm ngày kết thúc và bỏ giá thiếu.
        frame = frame.sort_values("timestamp").reset_index(drop=True)
        if start_date:
            frame = frame[frame["timestamp"] >= as_utc_timestamp(start_date)]
        if end_date:
            frame = frame[frame["timestamp"] <= as_utc_timestamp(inclusive_date_end(end_date))]
        frame = frame.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)
        if len(frame) < 60:
            raise BacktestError("Need at least 60 bars to backtest this strategy.")
        return frame
