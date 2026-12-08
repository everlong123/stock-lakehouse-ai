"""Backtesting endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_backtest_service, get_db, get_walk_forward_service
from app.schemas.backtesting import BacktestRequest, WalkForwardRequest
from app.schemas.common import ok
from app.services.backtest_service import BacktestService, WalkForwardService

router = APIRouter(prefix="/backtests", tags=["backtesting"])


# Tạo báo cáo kiểm thử chiến lược trên nhiều mã.
# Đọc kết quả Walk-forward đa mã đã được tạo để giao diện hiển thị tổng hợp.
@router.get("/multi-symbol-report")
def multi_symbol_report(
    strategy: str = Query(default="ma_crossover"),
) -> dict:
    """Return the multi-symbol walk-forward + buy-and-hold report.

    WHY IT IS NOT COMPUTED ON DEMAND
    --------------------------------
    The run replays ~100 symbols over ~37 windows each, which takes
    ~75 seconds of CPU (measured 18/11/2026). Serving that from a
    request handler would tie up a worker for a minute and return a
    timeout to the browser - the exact failure mode the thesis defence
    cannot afford.

    So the report is PRODUCED AHEAD OF TIME and stored, and this
    endpoint only reads it.

    WHERE THE REPORT LIVES
    ----------------------
    In the lakehouse's ``backtests`` layer, which is MinIO in
    production. That layer is the one place the ``scheduler`` container
    (which runs the nightly job) and the ``backend`` container (which
    serves this endpoint) can both reach: they share MySQL and MinIO,
    but they do NOT share the ``data`` volume, so a file written to the
    scheduler's filesystem would be invisible here.

    The nightly job is ``run_scheduled_job.py walk-forward``. It runs the
    SAME service the manual script runs, so the numbers on the page
    cannot drift away from the numbers in the log.

    When no report exists yet, the endpoint says so plainly and gives
    the command that produces one. It never invents numbers.
    """
    from app.services.walk_forward_report_service import (
        LOCAL_REPORT_FILES,
        STRATEGIES,
        read_report,
    )

    if strategy not in STRATEGIES:
        return ok(
            {
                "available": False,
                "reason": (
                    f"Chưa có báo cáo cho chiến lược '{strategy}'. "
                    f"Các chiến lược có sẵn: {', '.join(sorted(STRATEGIES))}."
                ),
            },
            message="No report for this strategy.",
        )

    payload = read_report(strategy)
    if payload is None:
        return ok(
            {
                "available": False,
                "strategy": strategy,
                "reason": (
                    "Chưa có báo cáo đa mã. Lệnh tạo: "
                    "cd backend && .venv/Scripts/python.exe scripts/run_multi_symbol_walkforward.py "
                    f"--per-exchange 8 --strategy {strategy}. "
                    "Lệnh này cũng chạy tự động mỗi tối qua cron job "
                    "'walk-forward'."
                ),
            },
            message="Report not found.",
        )

    payload["available"] = True
    # The strategies the endpoint serves, so the UI can offer exactly the
    # ones that are actually available rather than hard-coding a list.
    payload["available_strategies"] = sorted(STRATEGIES)
    return ok(payload, message="Multi-symbol walk-forward report.")


# Trả các giới hạn áp dụng cho kiểm thử chiến lược.
# Trả thông tin chiến lược và giới hạn nhập liệu để biểu mẫu phản ánh đúng cấu hình backend.
@router.get("/limits")
def backtest_limits() -> dict:
    """The bounds the backtest schema enforces, served to the UI.

    WHY THE UI FETCHES THESE INSTEAD OF HARD-CODING THEM
    ----------------------------------------------------
    The form has to refuse a value the server will refuse, and it has to
    refuse it with the SAME rule. Two copies of the same bound drift
    apart the moment one of them is edited - and then the form either
    lets through a value the server rejects (HTTP 422 with no clue
    which field was wrong) or blocks a value the server would accept.

    So the bound lives in exactly one place, the catalog, and the form
    reads it from here.

    WHAT THE PAYLOAD NOW CARRIES
    ----------------------------
    Besides the numeric bounds, it carries the STRATEGY CATALOG: which
    parameters belong to which strategy, and the cross-field rule of
    each. That is what lets the form show only the inputs the running
    strategy reads - and refuse a combination before the request is
    sent, instead of returning a bare 422.
    """
    from app.schemas.backtesting import limits_payload

    return ok(limits_payload(), message="The bounds the backtest endpoint enforces.")


# Chạy kiểm thử chiến lược với dữ liệu yêu cầu.
# Nhận cấu hình mô phỏng và chuyển đến dịch vụ backtest cho một mã.
@router.post("/run")
def run_backtest(
    payload: BacktestRequest,
    db: Session | None = Depends(get_db),
    service: BacktestService = Depends(get_backtest_service),
) -> dict:
    result = service.run(payload.model_dump(), db=db)
    return ok(result, message="Historical backtest finished. This is not live trading.")


# Chạy đánh giá walk-forward theo các giai đoạn dữ liệu.
# Nhận cấu hình cửa sổ để kiểm tra hiệu quả của chiến lược trên các giai đoạn ngoài mẫu.
@router.post("/walk-forward")
def run_walk_forward(
    payload: WalkForwardRequest,
    service: WalkForwardService = Depends(get_walk_forward_service),
) -> dict:
    """Walk-forward validation on ONE symbol, window by window.

    WHY THIS ENDPOINT EXISTS
    ------------------------
    The page used to offer a single-symbol backtest on one tab and a
    multi-symbol walk-forward report on the other. The two are two
    different questions, and a reader who only ever saw the population
    report had to take its median on faith - there was no way to see what
    ONE window actually did.

    This endpoint is the middle step. It runs the same rolling windows on
    one symbol and returns every window's numbers, so the reader can see:

    * how the strategy behaved on each out-of-sample slice,
    * how it compared with buy-and-hold ON THAT SLICE, and
    * how many of the slices it won.

    The multi-symbol report is the same measurement aggregated over a
    sample of the universe. Both are now reachable, so the population
    number can be traced back to a single window.

    WHY IT IS A SEPARATE CALL AND NOT A MODE OF `/run`
    --------------------------------------------------
    The walk-forward replays the strategy over every window, so it costs
    roughly the same as a backtest per window. It has its own inputs -
    the window geometry - and its own output shape. Folding it into
    `/run` would have made the response shape depend on a flag, and the
    UI would have had to branch on every field.
    """
    result = service.run(payload.model_dump())
    return ok(
        result,
        message="Walk-forward validation finished. The windows are out-of-sample measurements.",
    )


# Đọc lịch sử các lần kiểm thử chiến lược.
# Đọc các lần mô phỏng đã lưu để tra cứu kết quả trước đó.
@router.get("/history")
def backtest_history(
    symbol: str | None = Query(default=None),
    db: Session | None = Depends(get_db),
    service: BacktestService = Depends(get_backtest_service),
) -> dict:
    return ok(service.history(symbol, db=db))
