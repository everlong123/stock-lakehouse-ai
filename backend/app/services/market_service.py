"""Market data service — reads OHLCV strictly from the lakehouse (Gold → Silver → Bronze).

NO synthetic / sample / fallback data. If a symbol has no data in any layer,
`NotFoundError` is raised so the UI surfaces a clear "no data" state instead of
showing fake numbers.
"""

# Dịch vụ chỉ đọc dữ liệu OHLCV thực: giá mở cửa, cao nhất, thấp nhất,
# đóng cửa và khối lượng; không tạo dữ liệu giả khi thiếu thông tin.
from __future__ import annotations

import threading
import time
import os
from datetime import date, datetime, timedelta
from functools import lru_cache
from math import isfinite

import pandas as pd

from app.core.constants import SUPPORTED_INTERVALS, currency_for_symbol
from app.core.exceptions import DataValidationError, NotFoundError
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse import frame_cache
from app.lakehouse.exchange_timezone import session_day_of
from app.lakehouse.gold import GoldLayer
from app.lakehouse.session import as_utc_timestamp, canonicalize_daily_sessions, slice_window
from app.lakehouse.silver import SilverLayer
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Reading a symbol downloads every one of its year/month parquet partitions from
# MinIO, so a long-history ticker (e.g. "M" spans 2016-2026 => ~120 objects) took
# over two minutes per request. An LRU cache keeps repeat views fast while
# bounding memory.
#
# WHY 24 WAS TOO SMALL
# ---------------------
# The lakehouse holds ~950 symbols, so a cache of 24 could not possibly hold
# the working set of a user browsing the stock list. Every symbol past the
# 24th evicted the one at the front, and the classic LRU-thrash followed:
#
#   30 symbols, cold ....... 81.1s   (2.70s per symbol)
#   the same 30 again ...... 19.0s   (0.63s per symbol - still mostly misses)
#
# Every one of those misses downloads ~121 parquet partitions from MinIO, so
# "browse many stocks" was effectively "download the entire lakehouse from
# scratch, over and over".
#
# WHY 256 IS SAFE HERE
# ---------------------
# The old comment said a small cache was needed because "the host has no
# pagefile". That is no longer true: `scripts/enable_pagefile.ps1` now
# configures a system-managed pagefile on C:, and the WSL VM is capped at
# 8GB (was 12GB). So there is room to cache.
#
# The memory cost is bounded and small: a cached frame is the symbol's daily
# bars plus the ~90 derived indicator columns, and the raw parquet that
# produced it is already released. Measured: ~3 MB per symbol, so 256
# symbols is roughly 750 MB - affordable, and it covers the whole stock
# list of a typical browsing session.
# Giới hạn số mã lưu trong bộ nhớ; biến môi trường có thể thay giá trị mặc định.
MAX_CACHE_SYMBOLS = int(os.getenv("MARKET_CACHE_SYMBOLS", "256"))
# Khóa bảo vệ từ điển cache khi nhiều luồng cùng truy cập.
_cache_lock = threading.Lock()

# Second-level TTL on top of the LRU, so a symbol that no auto-refresh pass has
# touched still goes back to MinIO after this long. Without a TTL the cache only
# ever goes stale-until-restart, because `lru_cache` alone has no expiry.
#
# WHY 900s (was 60s, then 300s): a read pulls ~121 partition files out of
# MinIO, which costs ~1s when the box is idle but much more while the
# auto-refresh pass is running. With a short TTL the dashboard had to
# re-download the whole history of the symbol roughly once a minute, and
# each of those reads could land in the middle of the refresh pass and
# blow past the frontend's 90s timeout.
#
# Freshness is not lost by the long TTL: the auto-refresh pass invalidates
# the entry for a symbol the moment it rewrites that symbol
# (`invalidate_symbol_cache`), so newly ingested rows still surface at
# once. The TTL only governs how long an UNCHANGED symbol is re-read.
# TTL là thời gian sống tối đa của một mục cache, tính bằng giây.
CACHE_TTL_SECONDS = 900
# symbol -> (monotonic_timestamp, frame, source_layer)
# Mỗi mã ánh xạ tới thời điểm lưu, bảng dữ liệu và tên tầng nguồn.
_cache_store: dict[str, tuple[float, pd.DataFrame, str]] = {}


# Đọc cache theo mã; mục quá hạn bị xóa và được xem như không tồn tại.
# Đọc bản lưu tạm nếu còn dùng được để giảm số lượt truy vấn kho dữ liệu.
def _cache_get(symbol: str) -> tuple[pd.DataFrame, str] | None:
    from app.lakehouse import catalog
    if catalog.enabled():
        # GoldLayer validates its own cache against the pinned version.
        return None
    with _cache_lock:
        hit = _cache_store.get(symbol)
        if hit is None:
            return None
        stored_at, frame, layer = hit
        # Đồng hồ monotonic đo khoảng thời gian mà không phụ thuộc giờ hệ thống.
        if time.monotonic() - stored_at > CACHE_TTL_SECONDS:
            del _cache_store[symbol]
            return None
    # A writer in a different process can replace the pointer within the TTL.
    version = frame.attrs.get("data_version")
    if layer != "gold" or not version or GoldLayer()._published(symbol).get("version") != version:
        return None
    return frame, layer


# Lưu bảng theo mã; khi đầy, loại mục có thời điểm lưu sớm nhất.
def _cache_put(symbol: str, frame: pd.DataFrame, layer: str) -> None:
    with _cache_lock:
        if len(_cache_store) >= MAX_CACHE_SYMBOLS:
            oldest = min(_cache_store.items(), key=lambda kv: kv[1][0])[0]
            del _cache_store[oldest]
        _cache_store[symbol] = (time.monotonic(), frame, layer)


# Đọc toàn bộ lịch sử theo thứ tự ưu tiên Gold, Silver, Bronze.
# Chỉ chuyển tầng khi bảng từ tầng trước rỗng.
# Tìm chuỗi OHLCV của mã theo thứ tự ưu tiên Gold, Silver rồi Bronze.
def _load_symbol_frame_uncached(symbol: str) -> tuple[pd.DataFrame, str]:
    gold = GoldLayer()
    frame = gold.read(symbol)
    if getattr(gold, "snapshot", None) or frame.attrs.get("data_version"):
        return _canonicalize_read_frame(frame), "gold"
    source_layer = "gold"
    if frame.empty:
        frame = SilverLayer().read(symbol)
        source_layer = "silver"
    if frame.empty:
        frame = BronzeLayer().read(symbol)
        source_layer = "bronze"
    return _canonicalize_read_frame(frame), source_layer


# Chuẩn hóa các dòng thành một nến cho mỗi phiên giao dịch trước khi trả về.
# Đưa dữ liệu đã đọc về cấu trúc thời gian và giá mà các chức năng thị trường cần.
def _canonicalize_read_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Collapse a stored frame to one bar per trading day before it is served.

    WHY this is needed even though the Silver writer now canonicalises:
    the parquet files already on disk were written before that fix, and a
    re-ingest is not guaranteed to have run for every symbol. Serving the
    stored rows as-is would keep drawing two candles for a session and a
    hundred candles for a day that has intraday ticks.

    The read path is the LAST line of defence, so the UI is correct for
    every symbol immediately, not only after the next backfill. The same
    function is applied on write, so the two paths agree on the result.
    """
    # Bảng rỗng hoặc thiếu thời gian không có đủ dữ liệu để chuẩn hóa.
    if frame.empty or "timestamp" not in frame.columns:
        return frame
    try:
        canonical, _report = canonicalize_daily_sessions(frame)
        canonical.attrs.update(frame.attrs)
    # Nếu chuẩn hóa lỗi, ghi cảnh báo và giữ dữ liệu gốc thay vì chặn đọc.
    except Exception:  # noqa: BLE001 - never fail a read over a cosmetic issue
        logger.warning("Read-path canonicalisation failed; serving raw rows", exc_info=True)
        return frame
    return canonical if not canonical.empty else frame


# Quy đổi thời điểm về UTC; thời điểm không có múi giờ được hiểu là UTC.
def _as_utc_timestamp(value: datetime) -> pd.Timestamp:
    """A timezone-aware UTC timestamp from whatever the caller passed.

    WHY THIS EXISTS
    ---------------
    The API takes ``start`` and ``end`` as ISO strings, and the browser
    sends them WITH a timezone (``2026-05-14T00:00:00.000Z``). The old
    code called ``pd.Timestamp(value, tz="UTC")``, which refuses a value
    that already carries one:
    ``ValueError: Cannot pass a datetime or Timestamp with tzinfo with
    the tz parameter`` - so every ranged request failed with a 500.

    A naive value is read as UTC (the lakehouse stores UTC), and an
    aware value is converted to UTC.
    """
    return as_utc_timestamp(value)


# Chỉ đọc phân vùng mới nhất của từng tầng để tránh tải toàn bộ lịch sử.
def _load_symbol_latest_uncached(symbol: str) -> tuple[pd.DataFrame, str]:
    """The symbol's newest bar, read from the newest partition only.

    WHY THIS EXISTS
    ---------------
    The market tape shows a price strip for ten tickers, and each quote
    used to load the symbol's WHOLE history - ~121 monthly partitions
    from MinIO - only to look at the last row.

    Measured on 14/11/2026: the tape took 11.7 s cold and ~1.0 s
    afterwards. Reading the newest partition instead of the whole
    history brings it down to a listing plus one object download per
    symbol.

    The layer order is the same as the full read (Gold -> Silver ->
    Bronze), and the rows are the SAME stored rows - nothing is
    recomputed or invented.
    """
    for layer, source_layer in (
        (GoldLayer(), "gold"),
        (SilverLayer(), "silver"),
        (BronzeLayer(), "bronze"),
    ):
        frame = layer.read_newest(symbol)
        if not frame.empty or getattr(layer, "snapshot", None) or frame.attrs.get("data_version"):
            return _canonicalize_read_frame(frame), source_layer
    return pd.DataFrame(), "gold"


# Ưu tiên bảng đầy đủ trong cache; nếu thiếu thì tải và lưu lại.
def _load_symbol_frame(symbol: str) -> tuple[pd.DataFrame, str]:
    """Load one symbol from Gold -> Silver -> Bronze, memoised with a short TTL.

    Returns:
        (frame, source_layer). Callers must treat the frame as read-only;
        `get_history` copies before adding columns.
    """
    cached = _cache_get(symbol)
    if cached is not None:
        return cached
    frame, source_layer = _load_symbol_frame_uncached(symbol)
    if frame.attrs.get("data_version") and not frame.attrs.get("snapshot_id"):
        _cache_put(symbol, frame, source_layer)
    return frame, source_layer


# Đọc trong khoảng ngày: cắt bảng đã cache hoặc tải các phân vùng liên quan.
# Chỉ lấy khoảng lịch sử cần thiết cho yêu cầu.
def _load_symbol_frame_window(
    symbol: str,
    since: date | None,
    until: date | None,
) -> tuple[pd.DataFrame, str]:
    """Load a symbol's rows inside a date window, layer by layer.

    WHY THIS EXISTS
    ---------------
    A ten-year daily symbol is stored as ~121 monthly partitions. The
    caller asked for a six-month window, so only six of them are needed
    - the other 115 were downloaded, parsed and discarded, which made the
    request cost scale with the symbol's HISTORY rather than with the
    window.

    The memoised full frame is preferred when it is already in memory:
    slicing it costs nothing, and reading six partitions would cost a
    round-trip. The windowed read is used only when the full frame has
    to be fetched anyway.
    """
    if since is None and until is None:
        return _load_symbol_frame(symbol)
    cached = _cache_get(symbol)
    if cached is not None:
        frame, source_layer = cached
        return slice_window(frame, since, until), source_layer

    layers = (
        (GoldLayer(), "gold"),
        (SilverLayer(), "silver"),
        (BronzeLayer(), "bronze"),
    )
    for layer, source_layer in layers:
        frame = layer.read_window(symbol, since=since, until=until)
        if not frame.empty or getattr(layer, "snapshot", None) or frame.attrs.get("data_version"):
            return _canonicalize_read_frame(frame), source_layer
        # Legacy unversioned partitions may exist wholly outside this window.
        # In that case an empty range must not expose a newer, lower layer.
        if source_layer != "bronze" and not layer.read_newest(symbol).empty:
            return frame, source_layer
    return pd.DataFrame(), "gold"


# Xóa cả cache dịch vụ và cache lakehouse sau khi nhiều dữ liệu thay đổi.
def clear_symbol_cache() -> None:
    """Drop memoised symbol frames (call after a pipeline run writes new data)."""
    with _cache_lock:
        _cache_store.clear()
    # The shared lakehouse cache holds the same frames, so it has to be
    # dropped as well - otherwise a rewritten symbol would keep serving
    # its pre-write rows from the other cache.
    frame_cache.clear_cached()


# Xóa riêng một mã ở cache dịch vụ và cả ba tầng lakehouse.
# Xóa dữ liệu tạm của một mã sau khi kho có dữ liệu mới.
def invalidate_symbol_cache(symbol: str) -> None:
    """Drop only ONE symbol's memoised frame.

    WHY this exists next to `clear_symbol_cache`: the auto-refresh pass
    rebuilds Silver+Gold for ~950 symbols one after another, and it used to
    call `clear_symbol_cache()` after every single symbol. That wiped the
    *entire* cache each time, so any page the user had open (the dashboard
    reads a symbol's 121 parquet partitions from MinIO) was re-reading the
    whole lakehouse from scratch on every request — the request took minutes
    and the UI sat on a spinner until the frontend's 90s axios timeout fired.

    Invalidation only has to be per-symbol: the writer only changed the rows
    of the symbol it just rebuilt, and every other cached frame is still
    valid. `clear_symbol_cache()` stays for the full-pipeline path, where
    many symbols really do change at once.
    """
    with _cache_lock:
        _cache_store.pop(symbol.upper(), None)
    frame_cache.invalidate_cached("gold", symbol)
    frame_cache.invalidate_cached("silver", symbol)
    frame_cache.invalidate_cached("bronze", symbol)


# Đếm phiên đã qua hạn nhận dữ liệu theo giờ sàn.
def quote_freshness(symbol: str, frame: pd.DataFrame, now: pd.Timestamp | None = None) -> dict:
    """Count sessions past the venue's closing-data cutoff, excluding today's open bar."""
    from app.forecasting import sessions
    from app.lakehouse.market_hours import market_for_symbol, session_bounds, venue_timezone

    now = pd.Timestamp.now(tz="UTC") if now is None else now
    today = now.tz_convert(venue_timezone(symbol)).date()
    last = session_day_of(frame.iloc[-1]["timestamp"], symbol)
    age = max(0, (today - last).days) if last else None
    status, missing = "unknown", None
    venue = market_for_symbol(symbol)
    if last is not None and session_bounds(symbol, last) and last <= today:
        # The quote path often only has one partition. One or two observations
        # cannot establish the market weekdays or its recurring holidays.
        days = pd.date_range(last + timedelta(days=1), today).date
        if venue == "US":
            holidays = _us_closures(last.year, today.year) if age else set()
            candidates = (day for day in days if day.weekday() < 5 and day not in holidays)
        elif venue == "CRYPTO":
            candidates = iter(days)
        else:
            calendar = sessions.build_calendar(frame)
            candidates = (day for day in days if
                          (calendar.is_session(day) if len(calendar.weekdays) >= 5 else day.weekday() < 5))
        missing = sum(session_bounds(symbol, day)[1] <= now for day in candidates)
        status = "stale" if missing else "recent"
    return {
        "latest_session": last.isoformat() if last else None,
        "age_calendar_days": age,
        "data_status": status,
        "missing_sessions": int(missing) if missing is not None else None,
        "as_of": now.isoformat(),
    }


@lru_cache(maxsize=32)
def _us_closures(first_year: int, last_year: int) -> frozenset[date]:
    """Regular NYSE holidays. A Saturday New Year does not close the prior Friday."""
    from pandas.tseries.holiday import (
        AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr,
        USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday,
    )

    rules = [
        Holiday("New Year", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("Independence Day", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]
    return frozenset(AbstractHolidayCalendar(rules=rules).holidays(
        start=f"{first_year}-01-01", end=f"{last_year}-12-31"
    ).date)


class MarketService:
    """Read OHLCV from the lakehouse, preferring Gold then Silver then Bronze."""

    # Trả chuỗi giá và thông tin nguồn theo khung thời gian được yêu cầu.
    def get_history(
        self,
        symbol: str,
        start: datetime | None = None,
        end: datetime | None = None,
        interval: str = "1d",
    ) -> pd.DataFrame:
        # Chuẩn hóa mã để tra cứu và dùng cùng khóa cache.
        symbol = symbol.upper()
        # The lakehouse is single-interval: only daily bars are ever written, so
        # there is no interval-keyed partition to read from. Previously the value
        # was echoed back into the `interval` column while actually serving daily
        # bars, which silently mislabelled the payload.
        # Từ chối chu kỳ không được hỗ trợ để tránh gắn nhãn sai dữ liệu ngày.
        if interval not in SUPPORTED_INTERVALS:
            raise DataValidationError(
                f"Unsupported interval '{interval}'. This lakehouse ingests "
                f"{SUPPORTED_INTERVALS} only; no data exists for other intervals."
            )
        # Chuyển giới hạn sang ngày UTC để chọn phân vùng cần đọc.
        frame, source_layer = _load_symbol_frame_window(
            symbol,
            since=_as_utc_timestamp(start).date() if start is not None else None,
            until=_as_utc_timestamp(end).date() if end is not None else None,
        )
        # Phân biệt thiếu dữ liệu trong khoảng chọn và thiếu toàn bộ dữ liệu mã.
        if frame.empty:
            if start is not None or end is not None:
                raise NotFoundError(
                    f"No market data for {symbol} inside the selected range. "
                    f"The symbol may not be covered by the requested dates."
                )
            raise NotFoundError(
                f"No lakehouse data for {symbol}. The auto-refresh service may still "
                f"be ingesting this symbol, or it is unavailable from the data provider."
            )
        # Sắp xếp theo thời gian rồi lọc chính xác theo thời điểm bắt đầu/kết thúc.
        frame = frame.sort_values("timestamp")
        if start:
            frame = frame[frame["timestamp"] >= _as_utc_timestamp(start)]
        if end:
            frame = frame[frame["timestamp"] <= _as_utc_timestamp(end)]
        if frame.empty:
            raise NotFoundError("No market data available for the selected range.")
        # Sao chép trước khi thêm cột để không sửa bảng đang lưu trong cache.
        # Loại cột trùng tên, thêm nguồn và chu kỳ, rồi đánh lại chỉ số dòng.
        frame = frame.copy()
        frame = frame.loc[:, ~frame.columns.duplicated()]
        frame["layer"] = source_layer
        frame["interval"] = interval
        return frame.reset_index(drop=True)

    # Lấy dòng giá mới nhất của mã mà chỉ cần đọc phần gần đây của kho.
    def get_latest(self, symbol: str, interval: str = "1d") -> dict:
        """The symbol's newest bar, read WITHOUT loading its whole history.

        WHY THIS EXISTS
        ---------------
        The market tape shows ten tickers in the navigation bar, and the
        ``/stocks/{symbol}/latest`` endpoint serves one quote. Both used
        to call ``get_history``, which loads the symbol's WHOLE history -
        ~121 monthly partitions from MinIO - to look at the last row.

        Measured on 14/11/2026: the ten-symbol tape took 11.7 s cold
        and ~1.0 s warm, because each of the ten quotes pulled ~121
        objects out of MinIO.

        Now only the newest partitions are read. The rows are the SAME
        stored rows - the newest partition holds the symbol's most recent
        sessions - so the quote is the quote, not an approximation.

        The full frame is used when it is already in memory: slicing it
        costs nothing, while a partition download costs a round-trip.
        """
        symbol = symbol.upper()
        # Từ chối chu kỳ không được hỗ trợ để tránh gắn nhãn sai dữ liệu ngày.
        if interval not in SUPPORTED_INTERVALS:
            raise DataValidationError(
                f"Unsupported interval '{interval}'. This lakehouse ingests "
                f"{SUPPORTED_INTERVALS} only; no data exists for other intervals."
            )

        # Tận dụng lịch sử đã cache; nếu không có thì chỉ đọc phân vùng mới nhất.
        cached = _cache_get(symbol)
        if cached is not None:
            frame, source_layer = cached
            return self.latest_from_frame(symbol, frame.assign(layer=source_layer), interval=interval)

        frame, source_layer = _load_symbol_latest_uncached(symbol)
        if frame.empty:
            raise NotFoundError(
                f"No lakehouse data for {symbol}. The auto-refresh service may still "
                f"be ingesting this symbol, or it is unavailable from the data provider."
            )
        frame = frame.copy()
        frame["layer"] = source_layer
        frame["interval"] = interval
        return self.latest_from_frame(symbol, frame, interval=interval)

    # Tóm tắt mốc giá cuối từ bảng lịch sử đã có.
    def latest_from_frame(
        self,
        symbol: str,
        frame: pd.DataFrame,
        interval: str = "1d",
    ) -> dict:
        """Build the "latest bar" summary from an ALREADY loaded frame.

        WHY THIS EXISTS
        ---------------
        ``get_latest`` used to call ``get_history`` again, so the
        ``/stocks/{symbol}`` endpoint loaded the symbol's ~121 parquet
        partitions from MinIO TWICE per request. The second load hit the
        memoised frame, so it was "only" CPU work - but it re-sorted,
        re-copied and re-indexed a 2532 x 92 DataFrame for nothing.

        The endpoint now loads the frame once and derives both the history
        and the latest bar from it.
        """
        # Chỉ có một dòng thì thiếu giá tham chiếu để tính biến động.
        last = frame.iloc[-1]
        previous = frame.iloc[-2]["close"] if len(frame) > 1 else None
        prev_close = float(previous) if pd.notna(previous) else None
        change_pct = None
        if prev_close is not None and isfinite(prev_close) and prev_close > 0:
            change_pct = (float(last["close"]) - prev_close) / prev_close
        # Chuyển giá và khối lượng sang số thực để tạo bản tóm tắt phiên.
        return {
            "symbol": symbol.upper(),
            "timestamp": str(last["timestamp"]),
            "open": float(last["open"]),
            "high": float(last["high"]),
            "low": float(last["low"]),
            "close": float(last["close"]),
            "adj_close": float(last.get("adj_close", last["close"])),
            "volume": float(last["volume"]),
            "change_pct": change_pct,
            "source_layer": last.get("layer", "gold"),
            "data_version": frame.attrs.get("data_version"),
            "snapshot_id": frame.attrs.get("snapshot_id"),
            "received_at": str(last["ingestion_time"]) if pd.notna(last.get("ingestion_time")) else None,
            # The provider that supplied this row. Every Bronze/Silver/Gold
            # row carries it, so a served price can be traced back to the
            # exchange feed it came from - which is what separates a real
            # quote from an invented one.
            "source": last.get("source"),
            "interval": interval,
            **quote_freshness(symbol, frame),
            # The unit of the price. Prices here are unitless, and VCB's
            # 53,500 and AAPL's 330 are both "close" - without this the
            # consumer labels every symbol as if it traded in dong.
            "currency": currency_for_symbol(symbol),
        }

    # Chuyển DataFrame thành danh sách từ điển phù hợp cho phản hồi JSON.
    def to_records(self, frame: pd.DataFrame, limit: int = 5000) -> list[dict]:
        # Cap payload to avoid huge JSON responses on long histories. Default
        # raised from 1500 → 5000 to cover ~20 years of 1d bars for a single
        # symbol, which is enough for any backtest chart in the UI.
        # Giới hạn dương chỉ giữ các dòng cuối; None hoặc không dương không giới hạn.
        if limit is not None and limit > 0 and len(frame) > limit:
            frame = frame.tail(limit)
        records = []
        # Mỗi dòng thành một bản ghi; giá điều chỉnh và nguồn có giá trị dự phòng.
        for row in frame.itertuples(index=False):
            records.append(
                {
                    "symbol": str(getattr(row, "symbol", "")),
                    "timestamp": str(row.timestamp),
                    "open": float(row.open),
                    "high": float(row.high),
                    "low": float(row.low),
                    "close": float(row.close),
                    "adj_close": float(getattr(row, "adj_close", row.close)),
                    "volume": float(row.volume),
                    "source": str(getattr(row, "source", "lakehouse")),
                }
            )
        return records
