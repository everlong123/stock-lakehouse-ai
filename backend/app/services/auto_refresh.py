"""
Auto-refresh service — incremental Bronze → Silver → Gold refresh on startup + periodic.

Design:
- On FastAPI startup, run a one-shot incremental refresh so data reaches "today".
- Then run periodic refresh every `auto_refresh_interval_seconds` (default 6h).
- Each symbol is processed independently:
  * If Bronze has no data, do a full history fetch (default_lookback_days).
  * Else, fetch only from (max_timestamp.date + 1 day) to now.
- Bronze append is idempotent (drops duplicates on symbol+timestamp).
- After Bronze append, if new rows were added, rebuild Silver and Gold.
- Configurable via env:
    AUTO_REFRESH_ON_START=1            (default 1)
    AUTO_REFRESH_ENABLED=1             (default 1)
    AUTO_REFRESH_INTERVAL_SECONDS=21600 (default 6h)
    AUTO_REFRESH_SYMBOLS=              (default = SUPPORTED_SYMBOLS; comma-sep; empty=all)
    AUTO_REFRESH_BATCH_SIZE=20         (default 20)
    AUTO_REFRESH_SKIP_IF_FRESH_HOURS=24 (skip if data <= N hours old)
"""

# Dịch vụ tải dữ liệu tăng dần vào Bronze, sau đó cập nhật Silver và Gold.
# Các chú thích dưới đây mô tả luồng xử lý; cấu hình chi tiết nằm trong biến môi trường.
from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from typing import Iterable

import pandas as pd

from app.core.config import settings
from app.core.exceptions import DataValidationError
from app.core.heavy_worker import run_in_process
from app.core.logging_config import get_logger
from app.core.constants import CRYPTO_PAIRS, configured_universe
from app.core.request_gate import wait_while_user_active
from app.data_sources.base import exclude_flat_placeholders
from app.data_sources.factory import get_data_provider
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.versioning import new_run_id
from app.lakehouse.silver import SilverLayer
from app.lakehouse.gold import GoldLayer
from app.lakehouse.session import canonicalize_daily_sessions, newest_bar_session_close, session_date
from app.services.publication_quality import bar_mismatches, session_bars
from app.pipelines.orchestrator import transform_to_silver, build_gold_layer
from app.pipelines.worker import rebuild_gold_job, rebuild_silver_job

# The market read path (`MarketService._load_symbol_frame`) memoises every
# symbol frame with `lru_cache` and no TTL. Without an explicit drop here the
# UI keeps serving whatever was read at first request, so freshly ingested
# Bronze/Silver/Gold rows never surface until the process restarts. The
# manual `run_pipeline` path already calls this in the orchestrator; the
# auto-refresh loop must do the same per symbol, right after it writes.
from app.services.market_service import clear_symbol_cache, invalidate_symbol_cache

logger = get_logger(__name__)


# Đọc biến môi trường dạng đúng/sai; thiếu biến thì dùng giá trị mặc định.
def _env_bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


# Chuyển cấu hình sang số nguyên; dữ liệu không hợp lệ trở về mặc định.
def _env_int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, str(default)))
    except (TypeError, ValueError):
        return default


# Free RAM (in MB) below which the refresh must NOT start a rebuild.
#
# WHY: this host had no Windows pagefile, so the commit limit equalled
# physical RAM (31.8 GB). Once the commit charge got close to that limit,
# Windows killed whatever asked for memory next - and the next thing to
# ask was the rebuild worker we were about to spawn. The rebuild then died
# halfway, leaving Silver and Gold half-written.
#
# The evidence is in the Windows System log for 2026-11-03:
#
#   Event 2004 x7  "low virtual memory condition"
#     vmmemWSL   consumed 12.9 GB
#     python.exe consumed  1.67 GB
#   Event 1000    wslservice.exe / wslrelay.exe faulted
#
# 6 GB is roughly "the host is running out of room": enough for Windows,
# Cursor, the browser and the pool to keep working, while a rebuild needs
# about 700 MB per worker.
# Ngưỡng RAM khả dụng tối thiểu tính bằng MB trước khi bắt đầu tái tạo dữ liệu.
MEMORY_HEADROOM_MB = int(os.getenv("AUTO_REFRESH_MEMORY_HEADROOM_MB", "6144"))


# Không chặn lượt cập nhật khi phép đo RAM thất bại hoặc không có kết quả.
# Kiểm tra bộ nhớ còn trống trước khi bắt đầu đợt xử lý nền.
def _memory_headroom_ok() -> bool:
    """True when there is enough free RAM to safely start a rebuild."""
    try:
        from app.core.heavy_worker import _available_memory_mb

        available = _available_memory_mb()
    except Exception:  # noqa: BLE001 - never block the refresh on a probe error
        return True
    if available <= 0:
        # Could not read the value; do not block the refresh on a guess.
        return True
    return available >= MEMORY_HEADROOM_MB


# Two closes count as equal when they agree to this relative tolerance. It is
# the same tolerance the divergence checker and the verifier apply, so all
# three agree on what "the same value" means.
_CLOSE_TOLERANCE = 1e-6


# Trích ngày phiên và giá đóng cửa mới nhất từ bảng dữ liệu giá.
# Xác định mốc đóng phiên gần nhất để so sánh tình trạng dữ liệu.
def _newest_session_close(frame: pd.DataFrame) -> tuple[str | None, float | None]:
    """Return ``(session_date, close)`` of the newest bar in ``frame``.

    Returns ``(None, None)`` when the frame carries no usable bar.
    """
    return newest_bar_session_close(frame)


# So sánh theo sai lệch tương đối; 1e-9 tránh chia cho 0 khi giá gần 0.
# Giá bị thiếu không được xem là bằng chứng sai lệch.
def _closes_differ(a: float | None, b: float | None) -> bool:
    """True when two closes disagree beyond the relative tolerance."""
    if a is None or b is None:
        return False
    scale = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / scale > _CLOSE_TOLERANCE


# Xác định mốc ghi lại partition: dữ liệu mới hoàn toàn hoặc thiếu mốc sẽ ghi toàn bộ.
def _changed_since_from_result(res: dict) -> date | None:
    """The earliest session whose content may have changed after a refresh.

    WHY THIS EXISTS
    ---------------
    Every feature in Silver and Gold is causal - a rolling mean, an
    exponential average and a session canonicalisation all look BACKWARD
    only. A rebuild triggered by a new bar at the END of the history
    therefore produces exactly the same rows for every earlier session,
    and writing their partitions again is pure waste: 2.7 s of MinIO
    round-trips per symbol, measured 14/11/2026.

    The refresh result carries the START of the fetch window in ``from``.
    Every changed row - a new bar AND a restated one - is at or after
    that instant, so it is the right cut-off. One extra day of slack
    covers the timezone edge between the fetch window and the session
    stamp.

    A symbol that was fetched for the first time has no stored history to
    preserve, so None is returned and every partition is written.
    """
    if res.get("is_new_symbol"):
        return None

    raw = res.get("from")
    if not raw:
        return None

    try:
        moment = pd.Timestamp(raw)
    except Exception:  # noqa: BLE001 - an unparsable date means "write everything"
        return None

    # Đưa thời điểm có múi giờ về UTC rồi bỏ thông tin múi giờ; lùi một ngày dự phòng.
    if moment.tzinfo is not None:
        moment = moment.tz_convert("UTC").tz_localize(None)
    return (moment - pd.Timedelta(days=1)).date()


# Đối chiếu dữ liệu Silver với Bronze để phát hiện phần cần dựng lại sau lần xử lý bị gián đoạn.
def _silver_diverged_from_bronze(
    symbol: str,
    bronze: BronzeLayer,
    silver: SilverLayer,
) -> bool:
    """Catch interrupted rebuilds, including a revised volume with the same close.

    The two newest monthly partitions cover a rolling publication window.
    A forming crypto candle can exist only in Bronze. Compare the shared
    range and leave a lagging newest session to the watermark check.
    """
    raw = bronze.read_newest(symbol)
    if raw.empty:
        return False
    clean = silver.read_newest(symbol)
    if clean.empty:
        return True
    daily, _ = canonicalize_daily_sessions(raw)
    left = session_bars(daily, symbol, "bronze")
    try:
        right = session_bars(clean, symbol, "silver")
    except DataValidationError:
        return True
    end = min(left.index[-1], right.index[-1])
    if symbol in CRYPTO_PAIRS:
        end = min(end, datetime.now(timezone.utc).date() - timedelta(days=1))
    start = max(left.index[0], right.index[0], end - timedelta(days=30))
    left, right = left.loc[start:end], right.loc[start:end]
    return not left.index.equals(right.index) or bool(bar_mismatches(left, right).any())


# Lấy danh mục mã hiện dùng cho cả cập nhật cuối ngày và các lần dự báo theo lịch.
def refresh_symbols() -> list[str]:
    """Return the active symbols shared by EOD and scheduled inference."""
    raw = os.getenv("AUTO_REFRESH_SYMBOLS", "").strip()
    if raw:
        return [s.strip().upper() for s in raw.split(",") if s.strip()]
    return configured_universe()


# Quản lý vòng đời luồng nền, trạng thái và từng lượt cập nhật lakehouse.
class AutoRefreshService:
    """Background service that incrementally updates the lakehouse on startup + schedule."""

    # Khi tạo đối tượng, __init__ khởi tạo các thuộc tính của riêng đối tượng đó, gồm self._run_lock,
    # self.running, self.last_started_at.
    def __init__(self) -> None:
        # Khóa ngăn hai lượt cập nhật chạy đồng thời trong cùng tiến trình.
        self._run_lock = threading.Lock()
        self.running = False
        self.last_started_at: datetime | None = None
        self.progress: dict = {}
        self._enabled = _env_bool("AUTO_REFRESH_ENABLED", settings.auto_refresh_enabled)
        orchestrator = (os.getenv("ORCHESTRATOR") or settings.orchestrator or "inprocess").strip().lower()
        self._orchestrator = orchestrator
        if orchestrator in ("airflow", "cron"):
            self._enabled = False
        self._on_start = _env_bool("AUTO_REFRESH_ON_START", True)
        self._interval_seconds = _env_int("AUTO_REFRESH_INTERVAL_SECONDS", 6 * 3600)
        self._batch_size = _env_int("AUTO_REFRESH_BATCH_SIZE", 20)
        self._skip_if_fresh_hours = _env_int("AUTO_REFRESH_SKIP_IF_FRESH_HOURS", 24)

        self._symbols = refresh_symbols()

        # Event báo dừng; các trường còn lại lưu luồng và kết quả lượt gần nhất.
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._last_run_at: datetime | None = None
        self._last_summary: dict = {}

    # ── public API ─────────────────────────────────────────────────────────
    # Kết quả là từ điển với các khóa như orchestrator, enabled, on_startup, interval_seconds.
    def schedule(self) -> dict:
        return {
            "orchestrator": self._orchestrator,
            "enabled": self._enabled,
            "on_startup": self._enabled and self._on_start,
            "interval_seconds": self._interval_seconds,
        }

    # Trong thân hàm có lời gọi logger.info trong khối xử lý.
    def start(self) -> None:
        """Start the service. Run a one-shot refresh if AUTO_REFRESH_ON_START, then loop."""
        if not self._enabled:
            logger.info(
                "AutoRefreshService disabled (orchestrator=%s AUTO_REFRESH_ENABLED=%s)",
                getattr(self, "_orchestrator", "inprocess"),
                self._enabled,
            )
            return
        if self._thread and self._thread.is_alive():
            logger.warning("AutoRefreshService already running")
            return

        # Xóa tín hiệu dừng cũ trước khi tạo luồng daemon chạy vòng lặp nền.
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="AutoRefresh"
        )
        self._thread.start()
        logger.info(
            "AutoRefreshService started: on_start=%s interval=%ss symbols=%d batch_size=%d",
            self._on_start, self._interval_seconds, len(self._symbols), self._batch_size,
        )

    # Báo dừng và chờ tối đa 5 giây để luồng nền kết thúc.
    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("AutoRefreshService stopped")

    # Cung cấp thời điểm kết thúc và bản sao tóm tắt của lượt gần nhất.
    @property
    def last_run_at(self) -> datetime | None:
        return self._last_run_at

    # Chuyển kết quả của dict về nơi gọi hàm.
    @property
    def last_summary(self) -> dict:
        return dict(self._last_summary)

    # ── internals ──────────────────────────────────────────────────────────
    # Điều khiển vòng lặp cập nhật nền theo lịch cấu hình.
    def _run(self) -> None:
        # Chạy một lượt ngay lúc khởi động khi cấu hình cho phép.
        # On-start one-shot
        if self._on_start:
            try:
                self.run_once()
            except Exception as exc:
                logger.exception("AutoRefreshService on-start run failed: %s", exc)

        # Chia thời gian chờ thành các khoảng ngắn để phản hồi tín hiệu dừng.
        # Periodic loop
        while not self._stop_event.is_set():
            # Sleep in small slices so stop() is responsive
            slept = 0.0
            while slept < self._interval_seconds and not self._stop_event.is_set():
                time.sleep(min(5.0, self._interval_seconds - slept))
                slept += 5.0
            if self._stop_event.is_set():
                break
            try:
                self.run_once()
            except Exception as exc:
                logger.exception("AutoRefreshService periodic run failed: %s", exc)

    # Thực hiện một đợt cập nhật và trả thông tin tổng hợp.
    def run_once(self, symbols: Iterable[str] | None = None) -> dict:
        """Serialize refresh passes and expose whether work is in progress."""
        # Không chờ khóa: trả kết quả bỏ qua ngay khi đã có lượt khác chạy.
        if not self._run_lock.acquire(blocking=False):
            return {"skipped": True, "reason": "refresh_already_running"}
        self.running = True
        self.last_started_at = datetime.now(timezone.utc)
        self.progress = {}
        try:
            return self._run_once(symbols)
        # Luôn giải phóng khóa và cập nhật trạng thái, kể cả khi phát sinh lỗi.
        finally:
            self.running = False
            self._run_lock.release()

    # Biến summary giữ kết quả được chuyển về nơi gọi.
    def _run_once(self, symbols: Iterable[str] | None = None) -> dict:
        """Run one full incremental refresh pass. Returns summary dict."""
        started = datetime.now(timezone.utc)
        run_id = new_run_id()
        provider = get_data_provider()
        bronze = BronzeLayer()

        # Danh sách truyền vào thay thế danh sách cấu hình cho riêng lượt hiện tại.
        target_symbols = list(symbols) if symbols is not None else list(self._symbols)
        if not target_symbols:
            logger.warning("AutoRefresh: no symbols configured, skipping")
            return {"skipped": True, "reason": "no_symbols"}

        now = datetime.now(timezone.utc)
        symbols_with_new_data: list[str] = []

        # Fetch symbols concurrently. Each fetch is I/O-bound (HTTP + MinIO),
        # so threads give a large speedup over the sequential loop that made a
        # 966-symbol pass take tens of minutes. `_refresh_symbol` is safe to
        # call from several threads: it only reads its own watermark, appends
        # to the symbol's own partition prefix, and returns a plain dict.
        # Tải song song bằng luồng; lưu kết quả theo chỉ số để giữ thứ tự mã đầu vào.
        worker_count = max(1, _env_int("AUTO_REFRESH_WORKERS", 8))
        # Trong biểu thức tạo results, _ lần lượt nhận từng phần tử của target_symbols.
        results: list[dict] = [{} for _ in target_symbols]
        completed = 0

        # Silver/Gold bookkeeping. The rebuild happens INLINE for each symbol as
        # soon as its fetch finishes, not in a separate loop after all ~966
        # fetches. Why: this backend runs under WSL2, and the distro is torn
        # down and restarted by WSL itself every few minutes (see
        # InitTerminateInstanceInternal in the WSL journal). A pass only ever
        # reaches ~220/966 symbols before the process is killed, so a rebuild
        # that ran after the fetch loop NEVER executed — Bronze advanced daily
        # while Silver/Gold stayed frozen at the last clean pass. Rebuilding per
        # symbol means every pass makes forward progress that survives a kill.
        _gold = GoldLayer()
        # Silver is read by the divergence probe below, which compares the
        # newest close Silver holds against the newest close Bronze holds.
        _silver = SilverLayer()
        silver_done, gold_done = 0, 0
        predicted_done = 0
        rebuild_errors: list[dict] = []
        _counts_lock = threading.Lock()

        # Mỗi tác vụ tái tạo xử lý một mã ngay sau khi tác vụ tải hoàn tất.
        def _rebuild_layers(sym: str, res: dict) -> None:
            """Bring Silver+Gold in line with Bronze for one symbol, inline."""
            nonlocal silver_done, gold_done, predicted_done
            if self._stop_event.is_set() or res.get("error"):
                return
            # A Silver+Gold rebuild rewrites ~121 monthly partitions per layer.
            # Doing that while the user is waiting on the API starves the read
            # path: the same symbol read took 0.4s on an idle box and 90s
            # during a rebuild. The background work is not valuable while
            # somebody is waiting on the UI, so it waits.
            wait_while_user_active(stop_event=self._stop_event)
            if self._stop_event.is_set():
                return
            # ``new_rows`` counts rows that are genuinely NEW to Bronze
            # (post-dedupe growth of the stored partitions), not the size of
            # the incoming batch. The fetch window overlaps the stored data
            # by 5 days on purpose, so most batches are entirely duplicates.
            # Counting the batch made every symbol look "changed" and forced a
            # full Silver + Gold rebuild for all ~950 symbols on every pass.
            # Bản ghi thực sự mới hoặc bản ghi cũ được nhà cung cấp điều chỉnh đều cần tái tạo.
            needs_rebuild = res.get("new_rows", 0) > 0
            # A provider RESTATEMENT does not grow Bronze - the same bar, with
            # a revised close - so `new_rows` is 0 while Silver and Gold still
            # hold the pre-revision value. Without this branch the refreshed
            # close never reached the web, and the verification pass kept
            # reporting those bars as RESTATED forever.
            if res.get("updated_rows", 0) > 0:
                logger.info(
                    "AutoRefresh: %s had %s row(s) restated by the provider, "
                    "rebuilding Silver/Gold",
                    sym, res["updated_rows"],
                )
                needs_rebuild = True
            # Recovery may reach further back than the current provider fetch.
            recovering = not needs_rebuild
            if not needs_rebuild:
                # Bronze is unchanged for this symbol, but Silver/Gold can still
                # hold a DIFFERENT close than Bronze for the same session.
                #
                # WHY THIS BRANCH IS NEEDED
                # -------------------------
                # A daily bar is stamped at the session OPEN, so a refresh that
                # runs while the market is still open stores a mid-session
                # snapshot, and Silver/Gold are rebuilt from it. The provider
                # later settles that bar with the closing price. If the Bronze
                # write lands but the Silver/Gold rebuild does not (the process
                # was killed between the two writes, the rebuild was skipped for
                # lack of memory, or another writer updated Bronze directly),
                # Bronze holds the settled close while Silver and Gold keep the
                # mid-session snapshot.
                #
                # From then on the divergence is invisible to every other
                # trigger: the next pass fetches the same settled bar, Bronze
                # already holds it, so the append reports new_records = 0 AND
                # updated_records = 0, and the trading-day watermark guard
                # compares equal because both layers carry the SAME session
                # date. Silver/Gold are never rebuilt and the stale close is
                # served to the web forever.
                #
                # Measured on 2026-11-12: 78 symbols were stuck this way, e.g.
                # 0001.HK serving 68.95 (07:28 mid-session) while Bronze held
                # 69.35 (settled close) - a 0.58% gap on the newest bar that
                # no amount of re-fetching would fix.
                if _silver_diverged_from_bronze(sym, bronze, _silver):
                    logger.info(
                        "AutoRefresh: %s Silver disagrees with Bronze on the "
                        "recent sessions, rebuilding Silver/Gold",
                        sym,
                    )
                    needs_rebuild = True
            if not needs_rebuild:
                # Bronze unchanged for this symbol, but a previous pass may have
                # been killed between the Bronze write and the Gold write, which
                # leaves Gold lagging Bronze forever unless we repair it here.
                try:
                    # So sánh ngày phiên thay vì giờ thô để tránh tái tạo lặp do khác giờ đóng dấu.
                    if sym in CRYPTO_PAIRS:
                        bronze_ts = bronze.latest_settled_timestamp(sym)
                    else:
                        bronze_ts = bronze.latest_timestamp(sym)
                    # Python xét bronze_ts is not None rồi chỉ tính nhánh được chọn để gán cho gold_ts.
                    gold_ts = _gold.latest_timestamp(sym) if bronze_ts is not None else None
                    # Compare by trading day, not by raw timestamp: Bronze can
                    # hold an after-hours bar at 20:00 UTC for a session that
                    # Gold stamps at 13:30, and comparing those raw values
                    # would rebuild the symbol on every pass forever.
                    bronze_day = session_date(bronze_ts, sym)
                    gold_day = session_date(gold_ts, sym)
                    needs_rebuild = bronze_day is not None and (
                        gold_day is None or gold_day < bronze_day
                        or (sym in CRYPTO_PAIRS and gold_day > bronze_day)
                        or _gold.silver_changed(sym)
                    )
                    if needs_rebuild:
                        logger.info(
                            "AutoRefresh: %s Gold watermark (%s) lags Bronze (%s), rebuilding",
                            sym,
                            gold_day if gold_day else "MISSING",
                            bronze_day,
                        )
                except Exception as exc:
                    raise RuntimeError(f"{sym} watermark check failed") from exc
            if not needs_rebuild:
                return
            # Do not start a rebuild if the machine is already starved of RAM.
            #
            # WHY: this host has no pagefile (until recently), so the commit
            # limit equals physical RAM. When the commit charge approaches
            # that limit, Windows kills whatever asks for memory next -
            # which is exactly the worker process we are about to spawn. The
            # rebuild would then die halfway through and leave Silver and
            # Gold half-written.
            #
            # The Windows event log recorded this on 2026-11-03: Event 2004
            # "low virtual memory condition" fired 7 times in an hour while
            # vmmemWSL held 12.9 GB, and the job workers were killed
            # mid-rebuild.
            #
            # Pausing is the right call: the refresh can resume later, but a
            # half-written Silver layer cannot be un-corrupted.
            if not _memory_headroom_ok():
                logger.warning(
                    "AutoRefresh: skipping rebuild for %s - not enough free RAM "
                    "(the rebuild workers would be killed).",
                    sym,
                )
                with _counts_lock:
                    rebuild_errors.append({"symbol": sym, "stage": "rebuild", "error": "Insufficient RAM"})
                return
            # The rebuild itself runs in a CHILD PROCESS.
            #
            # WHY: rebuilding Silver+Gold for one symbol reads the symbol's
            # whole history from MinIO, canonicalises it, computes ~90
            # indicator columns and writes ~242 monthly partitions. That is
            # pure pandas work, so in the API process it competes for the GIL
            # with every interactive request. Measured: a walk-forward
            # validation took 2.2s on an idle box, 13.3s while the refresh
            # ran, and 96s under real server load - which blew the agent's
            # 75s deadline and showed the user "Yêu cầu mất quá lâu".
            #
            # A child process has its own GIL, so the refresh keeps its
            # throughput AND the request path keeps its speed.
            #
            # WHY `changed_since` IS PASSED ALONG
            # -------------------------------------
            # Every feature in Silver and Gold is causal - it looks BACKWARD
            # only - so a rebuild triggered by a new bar at the END of the
            # history produces exactly the same rows for every earlier
            # session. Writing all ~121 partitions again was 2.7 s of MinIO
            # round-trips per symbol (measured 14/11/2026) for content that
            # did not change. Only the partitions from the changed session
            # onwards are written now.
            #
            # The date is the START of the fetch window, so it covers both a
            # new bar and a RESTATED one. One extra day of slack covers the
            # timezone edge between the fetch window and the session stamp.
            # Tính giới hạn partition cần ghi; tác vụ Silver và Gold chạy trong tiến trình con.
            changed_since = None if recovering else _changed_since_from_result(res)
            try:
                run_in_process(
                    rebuild_silver_job,
                    sym,
                    "1d",
                    changed_since,
                    pool_name="background",
                )
                # Khóa bảo vệ bộ đếm dùng chung giữa các luồng tái tạo.
                with _counts_lock:
                    silver_done += 1
            except Exception as exc:
                logger.warning("AutoRefresh silver rebuild failed for %s: %s", sym, exc)
                with _counts_lock:
                    rebuild_errors.append({"symbol": sym, "stage": "silver", "error": str(exc)})
                return
            try:
                run_in_process(
                    rebuild_gold_job,
                    sym,
                    changed_since,
                    run_id,
                    pool_name="background",
                )
                with _counts_lock:
                    gold_done += 1
            except Exception as exc:
                logger.warning("AutoRefresh gold rebuild failed for %s: %s", sym, exc)
                with _counts_lock:
                    rebuild_errors.append({"symbol": sym, "stage": "gold", "error": str(exc)})
                return
            # Drop the memoised frame for THIS symbol so the UI immediately
            # serves the rows we just wrote instead of a pre-ingest snapshot.
            # Done per symbol (not once at the end) so pages opened mid-pass
            # show partial progress rather than nothing until the pass ends.
            #
            # Only this symbol's entry is dropped. `clear_symbol_cache()` would
            # wipe the whole cache, and since the pass rebuilds ~950 symbols in
            # a row, every page the user had open would have to re-download
            # its symbol's ~120 parquet partitions from MinIO on the next
            # request — turning a 1s page load into a multi-minute hang that
            # the frontend's 90s timeout cut off.
            # Xóa cache riêng của mã vừa cập nhật để lượt đọc tiếp theo thấy dữ liệu mới.
            invalidate_symbol_cache(sym)

            # ── Next-session forecast ─────────────────────────────────────
            #
            # The symbol's Gold layer now holds the newest session, so the
            # model can be asked what it expects for the session that opens
            # next. The forecast is stored in the `predictions` table, which
            # is what the Dashboard reads.
            #
            # This NEVER trains a model. Only models that already exist on
            # disk are used; a symbol without a trained model is skipped and
            # logged, and the rest of the pass continues. That matters on the
            # VPS, where the LSTM is trained on a workstation and copied
            # over.
            # Dự báo phiên tiếp theo chỉ dùng mô hình có sẵn; lỗi dự báo không hủy lượt cập nhật.
            if settings.auto_predict_enabled:
                try:
                    from app.services.next_session_forecast import predict_and_store

                    forecast = predict_and_store(
                        sym,
                        model_name=settings.auto_predict_model,
                        horizon=1,
                        source="auto_eod_batch",
                    )
                    if forecast.get("stored"):
                        with _counts_lock:
                            predicted_done += 1
                    elif forecast.get("failed") or forecast.get("available"):
                        with _counts_lock:
                            rebuild_errors.append({"symbol": sym, "stage": "forecast",
                                                   "error": forecast.get("reason") or "Forecast store failed"})
                    else:
                        logger.info(
                            "AutoRefresh: no next-session forecast for %s (%s)",
                            sym,
                            forecast.get("reason", "no trained model"),
                        )
                except Exception as exc:  # noqa: BLE001
                    # A forecast failure must NEVER take the refresh pass
                    # down. The price layers are already rebuilt; the
                    # forecast is an addition to that, not a precondition.
                    with _counts_lock:
                        rebuild_errors.append({"symbol": sym, "stage": "forecast", "error": str(exc)})
                    logger.warning("AutoRefresh: forecast failed for %s: %s", sym, exc)

        # Rebuilds run on their own pool so a slow Silver/Gold write for one
        # symbol never stalls the HTTP fetch of the next ~950.
        # Hai nhóm luồng độc lập giúp tải dữ liệu tiếp tục trong lúc Silver/Gold đang ghi.
        rebuild_count = max(1, _env_int("AUTO_REFRESH_REBUILD_WORKERS", 4))
        rebuild_futures = {}
        # Tạo nhóm luồng để xử lý song song. Khi rời khối with, Python chờ các tác vụ của nhóm hoàn tất.
        with ThreadPoolExecutor(max_workers=worker_count) as pool, ThreadPoolExecutor(
            max_workers=rebuild_count,
        ) as rebuild_pool:
            # The fetch loop also waits while the user is waiting. Fetching is
            # mostly I/O (the provider HTTP call) but each symbol also reads
            # its Bronze watermark and appends a partition, and 8 workers
            # doing that at once competes with the read path for the MinIO
            # connection pool. Pausing here keeps the interactive path fast
            # without giving up on the refresh.
            # Tạm nhường tài nguyên cho yêu cầu tương tác và kiểm tra tín hiệu dừng trước khi tải.
            def _fetch_with_gate(symbol: str) -> dict:
                wait_while_user_active(stop_event=self._stop_event)
                if self._stop_event.is_set():
                    return {
                        "symbol": symbol,
                        "skipped": True,
                        "reason": "stopped",
                        "new_rows": 0,
                        "is_new_symbol": False,
                    }
                return self._refresh_symbol(bronze, provider, symbol, now, run_id)

            # Ánh xạ future về vị trí ban đầu vì tác vụ có thể hoàn tất không theo thứ tự.
            futures = {
                pool.submit(_fetch_with_gate, sym): idx
                for idx, sym in enumerate(target_symbols)
            }
            for future in as_completed(futures):
                idx = futures[future]
                sym = target_symbols[idx]
                try:
                    results[idx] = future.result()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("AutoRefresh: unexpected failure for %s: %s", sym, exc)
                    results[idx] = {
                        "symbol": sym, "error": str(exc),
                        "new_rows": 0, "is_new_symbol": False,
                    }
                # Queue the rebuild immediately so a WSL-initiated kill can only
                # lose the symbols in flight, never the whole backlog.
                # Đưa mã đã tải xong vào hàng đợi tái tạo ngay, không chờ toàn bộ mã khác.
                rebuild_futures[rebuild_pool.submit(_rebuild_layers, sym, results[idx])] = sym
                completed += 1
                self.progress = {"symbols_total": len(target_symbols), "fetched": completed, "silver_rebuilt": silver_done, "gold_rebuilt": gold_done}
                if completed % self._batch_size == 0:
                    logger.info(
                        "AutoRefresh progress: %d/%d symbols processed (silver=%d gold=%d)",
                        completed, len(target_symbols), silver_done, gold_done,
                    )

            # Chờ toàn bộ tác vụ tái tạo và ghi nhận lỗi ngoài dự kiến trước khi tổng kết.
            for rf in as_completed(rebuild_futures):
                try:
                    rf.result()
                except Exception as exc:  # noqa: BLE001
                    rebuild_errors.append({"symbol": rebuild_futures[rf], "stage": "rebuild", "error": str(exc)})
                    logger.warning("AutoRefresh: rebuild task failed: %s", exc)

        # Tổng hợp số mã có hàng mới; hàng điều chỉnh được xử lý riêng khi xét tái tạo.
        for res in results:
            if res.get("new_rows", 0) > 0:
                symbols_with_new_data.append(res["symbol"])

        logger.info(
            "AutoRefresh: %d/%d symbols had Silver/Gold rebuilt (silver=%d gold=%d forecasts=%d)",
            max(silver_done, gold_done), len(target_symbols), silver_done, gold_done, predicted_done,
        )

        finished = datetime.now(timezone.utc)
        # Lưu thời gian, số lượng xử lý, lỗi và danh sách mã nhận dữ liệu rỗng.
        summary = {
            "run_id": run_id,
            "started_at": started.isoformat(),
            "finished_at": finished.isoformat(),
            "duration_seconds": (finished - started).total_seconds(),
            "symbols_total": len(target_symbols),
            "symbols_with_new_data": len(symbols_with_new_data),
            "new_symbols_added": sum(1 for r in results if r.get("new_rows", 0) > 0 and r.get("is_new_symbol")),
            "total_new_rows": sum(r.get("new_rows", 0) for r in results),
            "silver_rebuilt": silver_done,
            "gold_rebuilt": gold_done,
            "next_session_forecasts": predicted_done,
            "errors": [r for r in results if r.get("error")] + rebuild_errors,
            "provider_empty_symbols": [r["symbol"] for r in results if r.get("reason") == "provider returned empty frame"],
        }
        self._last_run_at = finished
        self._last_summary = summary
        logger.info("AutoRefresh pass complete: %s", summary)
        return summary

    # Cập nhật dữ liệu một mã và xử lý các tầng phụ thuộc nếu thấy dữ liệu thay đổi.
    def _refresh_symbol(
        self,
        bronze: BronzeLayer,
        provider,
        symbol: str,
        now: datetime,
        run_id: str | None = None,
        *, by_session: bool = False, recheck_days: int | None = None,
    ) -> dict:
        """Incrementally fetch one symbol. Returns dict with details."""
        # Lấy mốc phiên đã hoàn tất gần nhất, tránh coi nến đang hình thành là dữ liệu mới nhất ổn định.
        try:
            # Only the watermark is needed here. `bronze.read()` would download
            # every month partition for the symbol (~120 objects for a 10-year
            # daily ticker) once per pass, which is what made the refresh crawl.
            # `latest_timestamp()` lists keys and pulls just the newest partition.
            # `latest_settled_timestamp()` is used instead of `latest_timestamp()`
            # because a bar stamped at today's midnight (crypto's 24/7 daily
            # bar) is still FORMING. Counting it made every crypto symbol look
            # up to date, so the refresh skipped them on every pass and the
            # last genuinely settled day was never re-fetched - BTC-USD's
            # 2026-11-04 bar stayed frozen at its mid-session close.
            latest_ts = bronze.latest_settled_timestamp(symbol)
        except Exception as exc:
            logger.warning("AutoRefresh: bronze watermark read failed for %s: %s", symbol, exc)
            return {"symbol": symbol, "stage": "bronze_watermark", "error": str(exc), "new_rows": 0}

        # Không có mốc thì tải lịch sử theo lookback; có mốc thì xét độ mới và tải chồng lấn.
        is_new_symbol = latest_ts is None
        if is_new_symbol:
            # Full backfill
            start = now - timedelta(days=settings.default_lookback_days)
            skip_reason = None
        else:
            # Skip if already fresh
            # Bỏ thông tin múi giờ ở cả hai vế trước khi tính tuổi dữ liệu theo giờ.
            now_naive = now.replace(tzinfo=None)
            age_hours = (now_naive - latest_ts.to_pydatetime().replace(tzinfo=None)).total_seconds() / 3600.0
            if by_session:
                from app.lakehouse.contracts import sessions_due
                latest = session_date(latest_ts, symbol)
                pending = sessions_due(symbol, latest + timedelta(days=1), pd.Timestamp(now))
                if not pending and not recheck_days:
                    return {"symbol": symbol, "skipped": True, "reason": "no session due", "new_rows": 0}
            elif age_hours <= self._skip_if_fresh_hours:
                return {
                    "symbol": symbol,
                    "skipped": True,
                    "reason": f"data is {age_hours:.1f}h old (<= {self._skip_if_fresh_hours}h)",
                    "new_rows": 0,
                    "is_new_symbol": False,
                }
            # Re-fetch from a few days BEFORE the newest stored bar.
            #
            # WHY the overlap: the stored bar's timestamp is the exchange's
            # session OPEN expressed in UTC - 13:30 UTC in EDT, 14:30 UTC in
            # EST, 02:00 UTC for HOSE. A provider stamps the bar for a given
            # trading day at that same instant, so asking for "the day after
            # the last bar" is ambiguous: if the last bar is the settled
            # 20:00 copy, the next day's open-stamped bar is EARLIER than the
            # requested boundary and never comes back. The day is then lost
            # permanently - the symbol advances and the hole stays.
            #
            # The measured symptom was 358 symbols missing 2026-10-21 while
            # 489 of their peers had it, and a lineage sidecar showing
            # `start=2026-10-24T13:30` for a symbol whose newest bar was
            # 2026-10-22 - the fetch had walked straight over two trading
            # days. A 5-day overlap is cheap (a handful of extra rows that
            # Bronze's idempotent dedupe discards) and it makes the refresh
            # self-healing: a previously skipped day is picked up on the next
            # pass, because the request window no longer starts after it.
            # Tải lùi mặc định 5 ngày để bù phiên bị thiếu hoặc giá đã được điều chỉnh.
            overlap_days = recheck_days or _env_int("AUTO_REFRESH_OVERLAP_DAYS", 5)
            start = latest_ts.to_pydatetime() - timedelta(days=overlap_days)
            skip_reason = None

        # If start is in the future, nothing to do
        # Gắn UTC cho mốc thiếu múi giờ trước khi so sánh với thời điểm hiện tại.
        start_for_compare = start if getattr(start, "tzinfo", None) else start.replace(tzinfo=timezone.utc) if hasattr(start, "replace") else start
        if start_for_compare >= now:
            return {
                "symbol": symbol,
                "skipped": True,
                "reason": "no missing days",
                "new_rows": 0,
                "is_new_symbol": is_new_symbol,
            }

        # The providers now read a naive boundary as UTC, so the bounds are
        # passed through unchanged. Keeping them aware avoids any ambiguity
        # about which calendar day the request covers.
        # Nhà cung cấp diễn giải mốc không kèm múi giờ là UTC.
        start_naive = start.replace(tzinfo=None) if hasattr(start, "replace") else start
        end_naive = now.replace(tzinfo=None)

        # Tải nến ngày; lỗi hoặc bảng rỗng được trả về mà không ghi Bronze.
        try:
            landing = None
            frame = provider.get_historical_data(
                symbol=symbol, start=start_naive, end=end_naive, interval="1d"
            )
            received_at = datetime.now(timezone.utc).isoformat()
            received_rows = len(frame) if frame is not None else 0
            if frame is not None and not frame.empty:
                if by_session:
                    landing = bronze.land(frame, {"run_id": run_id, "symbol": symbol,
                        "provider": provider.source_name, "interval": "1d"})
                frame = exclude_flat_placeholders(frame)
                if by_session and not frame.empty:
                    from app.lakehouse.exchange_timezone import session_days
                    from app.services.session_repair import candidates
                    if not frame.symbol.eq(symbol).all():
                        raise ValueError("Provider returned another instrument")
                    frame = candidates(frame, symbol, set(session_days(frame)), pd.Timestamp.now(tz="UTC"))
        except Exception as exc:
            logger.warning("AutoRefresh: provider fetch failed for %s: %s", symbol, exc)
            return {"symbol": symbol, "error": str(exc), "error_type": type(exc).__name__, "landing": landing, "new_rows": 0, "is_new_symbol": is_new_symbol}

        if frame is None or frame.empty:
            return {
                "symbol": symbol,
                "skipped": True,
                "reason": "provider returned empty frame",
                **({"error": "No settled provider rows", "landing": landing} if by_session else {}),
                "new_rows": 0,
                "is_new_symbol": is_new_symbol,
            }

        # Ghi Bronze kèm thông tin nguồn gốc và khoảng thời gian phục vụ truy vết.
        try:
            meta = bronze.append(
                frame,
                **({"landing": landing} if landing else {}),
                lineage={
                    "source": "auto_refresh",
                    "run_id": run_id,
                    "provider": provider.source_name,
                    "symbol": symbol,
                    "interval": "1d",
                    "start": start_naive.isoformat(),
                    "end": end_naive.isoformat(),
                },
            )
            # Phân biệt số hàng mới với số hàng hiện có được cập nhật nội dung.
            new_rows = int(meta.get("new_records", 0))
            # Rows the provider RESTATED: the same bar, revised. These do not
            # grow the partition, so `new_rows` stays 0 - but Bronze now holds
            # a different close than Silver and Gold do, and the web would
            # serve the stale one. The rebuild has to happen on a restatement
            # too, not only when a new bar appears.
            updated_rows = int(meta.get("updated_records", 0))
        except Exception as exc:
            logger.warning("AutoRefresh: bronze append failed for %s: %s", symbol, exc)
            return {"symbol": symbol, "landing": landing, "error": str(exc), "error_type": type(exc).__name__, "new_rows": 0, "is_new_symbol": is_new_symbol}

        return {
            "symbol": symbol,
            "new_rows": new_rows,
            "received_at": received_at,
            "bronze_at": datetime.now(timezone.utc).isoformat(),
            "received_rows": received_rows,
            "filtered_rows": received_rows - len(frame),
            "duplicates": meta.get("duplicate_count"),
            "updated_rows": updated_rows,
            "bronze_manifest": meta.get("manifest"),
            "bronze_changed": bool(meta.get("partition_versions")),
            "landing": meta.get("landing"),
            "rejected": meta.get("plausibility_rejected", 0),
            "is_new_symbol": is_new_symbol,
            "from": start_naive.isoformat() if hasattr(start_naive, "isoformat") else str(start_naive),
            "to": end_naive.isoformat(),
        }


# ── Module-level singleton ──────────────────────────────────────────────────
# Singleton cấp module: các điểm khởi động và dừng dùng chung một đối tượng dịch vụ.
_service: AutoRefreshService | None = None


# Biến _service giữ kết quả được chuyển về nơi gọi.
def get_service() -> AutoRefreshService:
    global _service
    # Khởi tạo đối tượng khi được yêu cầu lần đầu.
    if _service is None:
        _service = AutoRefreshService()
    return _service


# Biến svc giữ kết quả được chuyển về nơi gọi.
def start_auto_refresh() -> AutoRefreshService | None:
    """Start the global auto-refresh service."""
    svc = get_service()
    svc.start()
    return svc


# Dừng dịch vụ cập nhật tự động đang chạy và xóa tham chiếu đến dịch vụ đó.
def stop_auto_refresh() -> None:
    global _service
    # Dừng luồng nền trước khi xóa tham chiếu singleton.
    if _service:
        _service.stop()
        _service = None
