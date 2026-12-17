"""Run one Airflow or legacy cron task. Nonzero exit signals failure."""
# Chọn công việc định kỳ cần chạy và ghi log kết quả để theo dõi lịch.
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.logging_config import get_logger, setup_logging  # noqa: E402

logger = get_logger(__name__)

LOG_DIR = ROOT / "logs"
SCHEDULED_LOG = LOG_DIR / "scheduled_jobs.log"


# Ghi nối tiếp một dòng có dấu thời gian vào nhật ký của tác vụ chạy theo lịch.
def _log_line(message: str) -> None:
    """Append a dated line to the scheduled-job log.

    The file is the ONLY record of what cron ran. Container stdout is
    rotated away by Docker, and `docker compose logs` is not a place to look
    three weeks later when asking "did last night's batch run?".
    """
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).isoformat()
        # with quản lý tài nguyên vừa mở và đóng lại khi rời khối, kể cả khi có lỗi.
        with SCHEDULED_LOG.open("a", encoding="utf-8") as handle:
            handle.write(f"{stamp} {message}\n")
    except Exception:  # noqa: BLE001 - logging must never break the job
        pass


# Biến summary giữ kết quả được chuyển về nơi gọi.
def run_eod(args: argparse.Namespace) -> dict:
    """Refresh the layers. Only legacy configurations may also predict here."""
    from app.features.universe_snapshot import RECHECK_DAYS
    from app.services.auto_refresh import AutoRefreshService, refresh_symbols
    from app.services.session_repair import repair_sessions

    service = AutoRefreshService()
    summary = service.run_once()
    if not summary.get("skipped"):
        today = datetime.now(timezone.utc).date()
        repair = repair_sessions(refresh_symbols(), today - timedelta(days=RECHECK_DAYS - 1),
                                 today, apply=True)
        summary["session_repair"] = repair
        summary.setdefault("errors", []).extend(repair["errors"])
        _log_line(f"eod: checked={repair['checked']} missing={repair['missing']} "
                  f"repaired={sum(map(len, repair['repaired'].values()))} "
                  f"unresolved={repair['unresolved']} "
                  f"markets_without_data={repair['unconfirmed_market_dates']} "
                  f"provider_issues={list(repair['source_errors'])}")
    _log_line(
        f"eod: symbols={summary.get('symbols_total')} "
        f"silver={summary.get('silver_rebuilt')} gold={summary.get('gold_rebuilt')} "
        f"forecasts={summary.get('next_session_forecasts')} "
        f"errors={len(summary.get('errors') or [])}"
    )
    return summary


# Biến payload giữ kết quả được chuyển về nơi gọi.
def run_universe_forecast(args: argparse.Namespace) -> dict:
    """Publish eligible forecasts, then score past targets. Airflow passes --no-train."""
    from app.services.auto_refresh import refresh_symbols
    from app.services.universe_forecast import run_universe_forecast as _run

    # `--model` accepts a comma-separated list so the batch can publish
    # one forecast per model for the same target session.
    # Trong biểu thức tạo models, name lần lượt nhận từng phần tử của str(args.model).split(','). Phần if
    # giữ lại các phần tử thỏa điều kiện.
    models = [name.strip() for name in str(args.model).split(",") if name.strip()]
    if not models:
        models = ["linear_regression"]

    from app.lakehouse import catalog
    pinned, versions = catalog.pin()
    summary = _run(
        **({"score": False} if pinned else {}),
        # Gold also holds historical tickers outside the current EOD universe.
        symbols=list(versions) if pinned else (refresh_symbols() if args.no_train else None),
        model_name=models if len(models) > 1 else models[0],
        train=not args.no_train,
    )
    payload = summary.as_dict()
    _log_line(
        f"universe-forecast: models={','.join(models)} "
        f"trained={payload['trained']} forecasts={payload['forecast']} "
        f"stored={payload['stored']} scored={payload['scored']} "
        f"errors={len(payload['errors'])} elapsed={payload['elapsed_seconds']}s"
    )
    return payload


# Biến payload giữ kết quả được chuyển về nơi gọi.
def run_quality_gate(args: argparse.Namespace) -> dict:
    """Audit the lakehouse and compare a rotating sample with the provider."""
    from app.services.quality_gate_service import run_and_persist

    payload = run_and_persist(provider_name=args.provider)
    _log_line(
        f"quality-gate: verdict={payload.get('verdict')} "
        f"batch={payload.get('provider_batch_size')} "
        f"elapsed={payload.get('elapsed_seconds')}s"
    )
    return payload


# Kết quả là từ điển với khóa reports.
def run_walk_forward(args: argparse.Namespace) -> dict:
    """Compare strategies with buy and hold on paired windows."""
    from app.services.auto_refresh import refresh_symbols
    from app.services.walk_forward_report_service import (
        format_summary,
        persist_report,
        run_report,
    )

    strategies = [
        name.strip()
        for name in str(args.strategy).split(",")
        if name.strip()
    ] or ["ma_crossover"]

    # Both strategies sample the same EOD universe, excluding archived Bronze partitions.
    from app.lakehouse import catalog
    snapshot, versions = catalog.pin()
    universe = list(versions) if snapshot else list(refresh_symbols())
    results: list[dict] = []
    for strategy in strategies:
        payload = run_report(
            strategy=strategy,
            universe=universe,
            per_exchange=args.per_exchange,
            limit=args.limit,
            train_days=args.train_days,
            test_days=args.test_days,
            step_days=args.step_days,
            progress=lambda message: _log_line(f"walk-forward: {message}"),
        )
        if snapshot:
            payload["snapshot_id"] = snapshot
        head = payload["head_to_head"]
        if not payload["errors"] and head["paired_windows"] > 0:
            persist_report(strategy, payload)
        _log_line(
            f"walk-forward: strategy={strategy} "
            f"symbols={payload['config']['symbols_tested']} "
            f"paired_windows={head['paired_windows']} "
            f"median_excess={head['median_paired_excess_return']} "
            f"pct_symbols_beating_bh={head['pct_symbols_beating_buy_hold']} "
            f"errors={len(payload['errors'])} "
            f"elapsed={payload['elapsed_seconds']}s"
        )
        print(format_summary(payload))
        results.append(
            {
                "strategy": strategy,
                "symbols_tested": payload["config"]["symbols_tested"],
                "paired_windows": head["paired_windows"],
                "median_paired_excess_return": head["median_paired_excess_return"],
                "pct_symbols_beating_buy_hold": head["pct_symbols_beating_buy_hold"],
                "errors": len(payload["errors"]),
                "elapsed_seconds": payload["elapsed_seconds"],
            }
        )

    return {"reports": results}


# Chuyển kết quả của run_daily về nơi gọi hàm.
def run_global_forecast(args: argparse.Namespace) -> dict:
    from app.services.global_publication import run_daily
    return run_daily()


# Kết quả là từ điển với khóa active.
def run_global_retrain(args: argparse.Namespace) -> dict:
    from datetime import timedelta
    from build_global_training_panel import export
    from train_global_lstm import evaluate
    import torch
    from app.forecasting.global_lstm import GlobalLSTM
    from app.services.global_publication import activate_version
    from app.core.config import settings

    root = settings.model_dir_path / "_global_lstm"
    today = datetime.now(timezone.utc).date()
    candidate = export(today - timedelta(days=730), today, root)
    evaluate(candidate, epochs=4)
    net = GlobalLSTM()
    net.load_state_dict(torch.load(candidate / "global_lstm.pt", map_location="cpu", weights_only=True))
    if not all(torch.isfinite(param).all() for param in net.parameters()):
        raise ValueError("Nonfinite checkpoint")
    activate_version(candidate)
    return {"active": candidate.name}


def run_stage(args):
    from app.services.batch_flow import execute
    return execute(args.stage)


def run_settlement(args):
    from app.lakehouse import catalog
    from app.services.forecast_scoring import score_all
    snapshot, versions = catalog.pin()
    if not snapshot:
        raise RuntimeError("No published batch")
    result = score_all(symbols=list(versions))
    if result.get("reason") not in (None, "Nothing to score.") or result.get("failed"):
        raise RuntimeError(f"Settlement incomplete: {result}")
    from app.services.global_publication import settle_global
    result["global_scored"] = settle_global()
    return result


def run_serving(args):
    import pandas as pd
    from app.features.universe_snapshot import read_panel, select_inputs, refresh_sessions
    from app.lakehouse.gold import GoldLayer
    layer = GoldLayer()
    cutoff = pd.Timestamp.now(tz="UTC")
    versions, sectors = select_inputs(layer.storage, cutoff, reader=layer)
    day = cutoff.date()
    panel, _ = read_panel(layer, versions, day - timedelta(days=155), day, cutoff,
                          monthly=True, use_cache=True)
    return {"sessions": refresh_sessions(layer, panel, versions, sectors, cutoff, day)}


JOBS = {
    "stage": run_stage,
    "settle": run_settlement,
    "serving": run_serving,
    "global-retrain": run_global_retrain,
    "global-forecast": run_global_forecast,
    "eod": run_eod,
    "universe-forecast": run_universe_forecast,
    "quality-gate": run_quality_gate,
    "walk-forward": run_walk_forward,
}


# Điều kiện ok quyết định nhánh nào cung cấp giá trị trả về.
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "job",
        choices=sorted(JOBS),
        help="The job to run: eod, universe-forecast, quality-gate, walk-forward",
    )
    parser.add_argument(
        "--model",
        default="linear_regression",
        help=(
            "The model(s) the universe forecast uses. Comma-separated to "
            "publish one forecast per model for the same session, e.g. "
            "'linear_regression,arima,lstm'. A symbol without a trained "
            "model for one of them gets no row for that model."
        ),
    )
    parser.add_argument(
        "--strategy",
        default="ma_crossover",
        help=(
            "The strategy(ies) the walk-forward report covers. "
            "Comma-separated, e.g. 'ma_crossover,rsi_strategy'."
        ),
    )
    parser.add_argument(
        "--per-exchange",
        type=int,
        default=8,
        help=(
            "How many symbols the walk-forward report takes from EVERY "
            "exchange. 8 measured 102 symbols in 75.5 s on 18/11/2026."
        ),
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Sample N symbols from the whole universe (walk-forward only).",
    )
    parser.add_argument(
        "--train-days",
        type=int,
        default=365,
        help="Walk-forward training window length in days.",
    )
    parser.add_argument(
        "--test-days",
        type=int,
        default=90,
        help="Walk-forward test window length in days.",
    )
    parser.add_argument(
        "--step-days",
        type=int,
        default=90,
        help="How far each walk-forward window slides, in days.",
    )
    parser.add_argument(
        "--provider",
        default="yahoo_http",
        help="The provider the quality gate re-fetches from.",
    )
    parser.add_argument(
        "--no-train",
        action="store_true",
        help="Skip the training pass; use the models that are already on disk.",
    )
    parser.add_argument("--stage")
    args = parser.parse_args(argv)

    setup_logging()
    started = datetime.now(timezone.utc)
    _log_line(f"start job={args.job}")
    attempt = None

    try:
        from app.core.config import settings
        from app.lakehouse.storage_factory import get_storage_backend

        # Local files in an ephemeral worker disappear after DockerOperator exits.
        if settings.storage_backend == "minio" and get_storage_backend().backend_name != "minio":
            raise RuntimeError("Scheduled work requires the configured MinIO store")
        from app.lakehouse import catalog
        if catalog.enabled() and args.job in {"universe-forecast", "global-forecast", "settle", "serving", "walk-forward"}:
            from app.services.batch_flow import finish_consumer, start_consumer
            attempt = start_consumer(args.job)
        result = JOBS[args.job](args)
    except Exception as exc:  # noqa: BLE001
        # A failing job must not take cron down. cron keeps running the
        # timetable regardless, and the log line records the failure.
        if attempt:
            finish_consumer(attempt, False, (datetime.now(timezone.utc) - started).total_seconds(),
                            {"exception": type(exc).__name__})
        logger.exception("Scheduled job %s failed", args.job)
        _log_line(f"fail job={args.job} error={exc}")
        print(json.dumps({"job": args.job, "ok": False, "error": str(exc)}))
        traceback.print_exc()
        return 1

    elapsed = (datetime.now(timezone.utc) - started).total_seconds()
    ok = not result.get("errors") and not result.get("skipped")
    if args.job == "stage":
        # Per-symbol failures proceed to quarantine. Only a failed stage blocks the DAG.
        ok = result.get("status") != "FAILED"
    elif args.job == "quality-gate":
        ok = ok and result.get("verdict") in {"passed", "warning"}
    elif args.job == "walk-forward":
        reports = result.get("reports") or []
        ok = ok and bool(reports) and all(
            not r["errors"] and r["paired_windows"] > 0 for r in reports
        )
    elif args.job == "universe-forecast":
        # Individual symbols may lack a model. Empty output needs attention.
        ok = ok and result.get("stored", 0) > 0
    if attempt:
        metrics = {k: v for k, v in result.items() if isinstance(v, (int, float))}
        if isinstance(result.get("errors"), list):
            metrics["errors"] = len(result["errors"])
        finish_consumer(attempt, ok, elapsed, metrics)
    _log_line(f"done job={args.job} ok={ok} elapsed={elapsed:.1f}s")
    print(json.dumps({"job": args.job, "ok": ok, "elapsed_seconds": elapsed, "result": result}, default=str))
    return 0 if ok else 1


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
