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
from app.core.heavy_worker import run_in_process
from app.core.logging_config import get_logger
from app.core.constants import CRYPTO_SYMBOLS, GLOBAL_SYMBOLS, MARKET_INDEXES, VN_SYMBOLS
from app.core.request_gate import wait_while_user_active
from app.data_sources.factory import get_data_provider
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.silver import SilverLayer
from app.lakehouse.gold import GoldLayer
from app.lakehouse.session import newest_bar_session_close, session_date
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


# So sánh giá đóng cửa của tối đa năm phiên gần đây xuất hiện ở cả hai lớp.
# Cách này tránh nhầm phiên crypto đang hình thành với phiên đã hoàn tất.
# Phát hiện chênh lệch giữa dữ liệu thô và dữ liệu chuẩn hóa để quyết định có dựng lại Silver hay không.
def _silver_diverged_from_bronze(
    symbol: str,
    bronze: BronzeLayer,
    silver: SilverLayer,
) -> bool:
    """True when Silver holds a different close than Bronze for a shared session.

    WHY THIS EXISTS
    ---------------
    The refresh normally decides to rebuild Silver/Gold from what the Bronze
    append itself reported: ``new_records > 0`` (the partition grew) or
    ``updated_records > 0`` (the provider restated a bar that was already
    stored). Both of those describe a change in **Bronze**.

    They say nothing about **Silver**. Silver and Gold are rebuilt FROM
    Bronze, so a rebuild always copies whatever Bronze holds at that moment -
    including a bar that is still FORMING. A daily bar for a market that is
    still open is stamped at the session OPEN, and the provider serves the
    price as of the last fetch. So a refresh that runs during the session
    stores a mid-session snapshot, and Silver/Gold are rebuilt from it.

    The provider then settles that same bar with the closing price. The next
    refresh overwrites the Bronze row (same symbol+timestamp, different
    close) and reports ``updated_records = 1``, so Silver/Gold ARE rebuilt
    and converge. That path works.

    It stops working when the Bronze write happens but the Silver/Gold
    rebuild does NOT - for example when the process was killed between the
    two writes, when the rebuild was skipped for lack of memory, or when
    another writer (an ingest script, the API) updated Bronze directly.
    Bronze then holds the settled close while Silver and Gold keep the
    mid-session snapshot.

    From that moment on the divergence is INVISIBLE to the refresh: the next
    pass fetches the same settled bar, Bronze already holds it, so the
    append reports ``new_records = 0`` AND ``updated_records = 0`` - nothing
    changed in Bronze - and the trading-day watermark guard compares equal
    because both layers carry the SAME session date. Silver and Gold are
    never rebuilt, so the stale close is served to the web FOREVER.

    This was measured on 2026-11-12 on 78 symbols: 0001.HK served close
    68.95 (the 07:28 mid-session snapshot) while Bronze held 69.35 (the
    settled close), a relative gap of 0.58% on the newest bar, and the
    symbol could never recover on its own.

    WHY THE NEWEST SESSIONS ARE COMPARED, NOT JUST THE NEWEST ONE
    -------------------------------------------------------------
    The first version of this probe compared the newest close of Bronze
    against the newest close of Silver. That cannot work for a 24/7
    instrument: Bronze holds TODAY'S FORMING bar (crypto's daily bar is
    stamped at 00:00Z of the day it covers), while Silver deliberately skips
    it. The two layers therefore never share a newest session, the probe
    saw a different day every time and concluded there was nothing to
    compare - so the divergence underneath was never detected.

    Measured on 2026-11-22: BTC-USD served 55660.72 for 2026-11-21 while
    Bronze held the settled 60094.09, a 8.0% gap on a daily bar, and the
    quality gate reported ``layer_agreement: failed`` for the symbol on
    every pass. Comparing the newest sessions the two layers SHARE
    excludes the forming bar and makes the real disagreement visible.
    """
    try:
        bronze_closes = bronze.recent_session_closes(symbol, limit=5)
        if not bronze_closes:
            return False
        silver_closes = silver.recent_session_closes(symbol, limit=5)
        if not silver_closes:
            # Silver is missing or empty - that is a rebuild too.
            return True

        # Chỉ so sánh các phiên chung; thiếu phiên chung được kiểm tra bằng watermark ở bước khác.
        shared = [day for day in bronze_closes if day in silver_closes]
        if not shared:
            # The layers share no session at all, so there is nothing to
            # compare on. The watermark guard below covers the case where
            # Silver simply lags Bronze.
            return False

        for day in shared:
            if _closes_differ(bronze_closes[day], silver_closes[day]):
                return True
        return False
    except Exception as exc:  # noqa: BLE001 - a probe failure must not break the pass
        logger.warning("AutoRefresh: divergence probe failed for %s: %s", symbol, exc)
        return False


# Quản lý vòng đời luồng nền, trạng thái và từng lượt cập nhật lakehouse.
class AutoRefreshService:
    """Background service that incrementally updates the lakehouse on startup + schedule."""

    def __init__(self) -> None:
        # Khóa ngăn hai lượt cập nhật chạy đồng thời trong cùng tiến trình.
        self._run_lock = threading.Lock()
        self.running = False
        self.last_started_at: datetime | None = None
        self.progress: dict = {}
        self._enabled = _env_bool("AUTO_REFRESH_ENABLED", settings.auto_refresh_enabled)
        self._on_start = _env_bool("AUTO_REFRESH_ON_START", True)
        self._interval_seconds = _env_int("AUTO_REFRESH_INTERVAL_SECONDS", 6 * 3600)
        self._batch_size = _env_int("AUTO_REFRESH_BATCH_SIZE", 20)
        self._skip_if_fresh_hours = _env_int("AUTO_REFRESH_SKIP_IF_FRESH_HOURS", 24)

        # Danh sách cấu hình dùng dấu phẩy; chuẩn hóa mã thành chữ hoa.
        raw = os.getenv("AUTO_REFRESH_SYMBOLS", "").strip()
        if raw:
            self._symbols = [s.strip().upper() for s in raw.split(",") if s.strip()]
        else:
            # VN_SYMBOLS are included on purpose. GLOBAL_SYMBOLS only holds the
            # Yahoo-listed universe, so without this the ~80 HOSE/HNX/UPCoM
            # tickers (VNM, HPG, FPT, ...) were never refreshed and froze on
            # whatever day they were last ingested. They are served by the SSI
            # iBoard provider, which is reachable through the same failover
            # chain (see app/data_sources/multi_source.py).
            #
            # The dict dedupes: FRT, NET, DBC and HDB appear in both lists and
            # the lakehouse keys rows by the bare ticker, so they must only be
            # visited once per pass.
            # Từ điển loại mã trùng và giữ thứ tự xuất hiện khi gộp các nhóm thị trường.
            merged = {s: None for s in GLOBAL_SYMBOLS}
            for s in VN_SYMBOLS:
                merged.setdefault(s, None)
            for s in CRYPTO_SYMBOLS:
                merged.setdefault(s, None)
            for s in MARKET_INDEXES:
                merged.setdefault(s, None)
            self._symbols = list(merged)

        # Event báo dừng; các trường còn lại lưu luồng và kết quả lượt gần nhất.
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._last_run_at: datetime | None = None
        self._last_summary: dict = {}

    # ── public API ─────────────────────────────────────────────────────────
    def start(self) -> None:
        """Start the service. Run a one-shot refresh if AUTO_REFRESH_ON_START, then loop."""
        if not self._enabled:
            logger.info("AutoRefreshService disabled via AUTO_REFRESH_ENABLED=0")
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

    def _run_once(self, symbols: Iterable[str] | None = None) -> dict:
        """Run one full incremental refresh pass. Returns summary dict."""
        started = datetime.now(timezone.utc)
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
        # 958-symbol pass take tens of minutes. `_refresh_symbol` is safe to
        # call from several threads: it only reads its own watermark, appends
        # to the symbol's own partition prefix, and returns a plain dict.
        # Tải song song bằng luồng; lưu kết quả theo chỉ số để giữ thứ tự mã đầu vào.
        worker_count = max(1, _env_int("AUTO_REFRESH_WORKERS", 8))
        results: list[dict] = [{} for _ in target_symbols]
        completed = 0

        # Silver/Gold bookkeeping. The rebuild happens INLINE for each symbol as
        # soon as its fetch finishes, not in a separate loop after all ~958
        # fetches. Why: this backend runs under WSL2, and the distro is torn
        # down and restarted by WSL itself every few minutes (see
        # InitTerminateInstanceInternal in the WSL journal). A pass only ever
        # reaches ~220/958 symbols before the process is killed, so a rebuild
        # that ran after the fetch loop NEVER executed — Bronze advanced daily
        # while Silver/Gold stayed frozen at the last clean pass. Rebuilding per
        # symbol means every pass makes forward progress that survives a kill.
        from app.lakehouse.gold import GoldLayer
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
                try:
                    diverged = _silver_diverged_from_bronze(sym, bronze, _silver)
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "AutoRefresh: divergence probe failed for %s: %s", sym, exc
                    )
                    diverged = False
                if diverged:
                    logger.info(
                        "AutoRefresh: %s Silver disagrees with Bronze on the "
                        "newest session, rebuilding Silver/Gold",
                        sym,
                    )
                    needs_rebuild = True
            if not needs_rebuild:
                # Bronze unchanged for this symbol, but a previous pass may have
                # been killed between the Bronze write and the Gold write, which
                # leaves Gold lagging Bronze forever unless we repair it here.
                try:
                    # So sánh ngày phiên thay vì giờ thô để tránh tái tạo lặp do khác giờ đóng dấu.
                    bronze_ts = bronze.latest_timestamp(sym)
                    gold_ts = _gold.latest_timestamp(sym) if bronze_ts is not None else None
                    # Compare by trading day, not by raw timestamp: Bronze can
                    # hold an after-hours bar at 20:00 UTC for a session that
                    # Gold stamps at 13:30, and comparing those raw values
                    # would rebuild the symbol on every pass forever.
                    bronze_day = session_date(bronze_ts, sym)
                    gold_day = session_date(gold_ts, sym)
                    needs_rebuild = bronze_day is not None and (
                        gold_day is None or gold_day < bronze_day
                    )
                    if needs_rebuild:
                        logger.info(
                            "AutoRefresh: %s Gold watermark (%s) lags Bronze (%s), rebuilding",
                            sym,
                            gold_day if gold_day else "MISSING",
                            bronze_day,
                        )
                except Exception as exc:
                    logger.warning("AutoRefresh: watermark compare failed for %s: %s", sym, exc)
                    return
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
            changed_since = _changed_since_from_result(res)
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
                    logger.warning("AutoRefresh: forecast failed for %s: %s", sym, exc)

        # Rebuilds run on their own pool so a slow Silver/Gold write for one
        # symbol never stalls the HTTP fetch of the next ~950.
        # Hai nhóm luồng độc lập giúp tải dữ liệu tiếp tục trong lúc Silver/Gold đang ghi.
        rebuild_count = max(1, _env_int("AUTO_REFRESH_REBUILD_WORKERS", 4))
        rebuild_futures = []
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
                return self._refresh_symbol(bronze, provider, symbol, now)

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
                rebuild_futures.append(
                    rebuild_pool.submit(_rebuild_layers, sym, results[idx])
                )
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
            latest_ts = None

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
            if age_hours <= self._skip_if_fresh_hours:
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
            overlap_days = _env_int("AUTO_REFRESH_OVERLAP_DAYS", 5)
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
            frame = provider.get_historical_data(
                symbol=symbol, start=start_naive, end=end_naive, interval="1d"
            )
        except Exception as exc:
            logger.warning("AutoRefresh: provider fetch failed for %s: %s", symbol, exc)
            return {"symbol": symbol, "error": str(exc), "new_rows": 0, "is_new_symbol": is_new_symbol}

        if frame is None or frame.empty:
            return {
                "symbol": symbol,
                "skipped": True,
                "reason": "provider returned empty frame",
                "new_rows": 0,
                "is_new_symbol": is_new_symbol,
            }

        # Ghi Bronze kèm thông tin nguồn gốc và khoảng thời gian phục vụ truy vết.
        try:
            meta = bronze.append(
                frame,
                lineage={
                    "source": "auto_refresh",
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
            return {"symbol": symbol, "error": str(exc), "new_rows": 0, "is_new_symbol": is_new_symbol}

        return {
            "symbol": symbol,
            "new_rows": new_rows,
            "updated_rows": updated_rows,
            "is_new_symbol": is_new_symbol,
            "from": start_naive.isoformat() if hasattr(start_naive, "isoformat") else str(start_naive),
            "to": end_naive.isoformat(),
        }


# ── Module-level singleton ──────────────────────────────────────────────────
# Singleton cấp module: các điểm khởi động và dừng dùng chung một đối tượng dịch vụ.
_service: AutoRefreshService | None = None


def get_service() -> AutoRefreshService:
    global _service
    # Khởi tạo đối tượng khi được yêu cầu lần đầu.
    if _service is None:
        _service = AutoRefreshService()
    return _service


def start_auto_refresh() -> AutoRefreshService | None:
    """Start the global auto-refresh service."""
    svc = get_service()
    svc.start()
    return svc


def stop_auto_refresh() -> None:
    global _service
    # Dừng luồng nền trước khi xóa tham chiếu singleton.
    if _service:
        _service.stop()
        _service = None
