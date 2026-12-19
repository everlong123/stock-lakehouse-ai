"""Stock market data endpoints."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time as day_time, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.api.dependencies import get_market_service
from app.core.config import settings
from app.core.constants import (
    CRYPTO_PAIRS,
    MARKET_INDEXES,
    VN_SYMBOLS,
    configured_universe,
    currency_for_symbol,
)
from app.core.exceptions import NotFoundError
from app.core.logging_config import get_logger
from app.lakehouse.market_hours import venue_timezone
from app.lakehouse.storage_factory import get_storage_backend
from app.schemas.common import ok
from app.services.market_service import MarketService

logger = get_logger(__name__)
router = APIRouter(prefix="/stocks", tags=["stocks"])

# Cache for /stocks/symbols. Listing bronze top-level prefixes is fast on a
# healthy MinIO (~50-200ms) but balloons to multi-second when the bucket is
# being written to. The frontend polls this on every page mount, so we cache
# for 5 minutes and warm the cache in the background after the first miss.
_SYMBOLS_CACHE_TTL_SECONDS = 300.0
_symbols_lock = threading.Lock()
_symbols_cache: dict = {"value": None, "expires_at": 0.0}


# Chuyển kết quả của lakehouse_symbols về nơi gọi hàm.
def _available_symbols() -> list[str]:
    from app.core.quality_gate import lakehouse_symbols

    return lakehouse_symbols(get_storage_backend())


# Liệt kê các mã cổ phiếu hiện có.
@router.get("/symbols")
def get_symbols() -> dict:
    now = time.monotonic()
    with _symbols_lock:
        cached = _symbols_cache["value"]
        expires_at = _symbols_cache["expires_at"]
    if (
        cached is not None
        and now < expires_at
        and cached.get("count") == len(configured_universe())
    ):
        return ok(cached)

    symbols = configured_universe()
    vn = set(VN_SYMBOLS)
    crypto = CRYPTO_PAIRS
    indexes = set(MARKET_INDEXES)
    payload = {
        "symbols": symbols,
        "count": len(symbols),
        "configured_count": len(symbols),
        "groups": {
            "global": len(set(symbols) - vn - crypto - indexes),
            "vn": sum(1 for s in symbols if s in vn),
            "crypto": sum(1 for s in symbols if s in crypto),
            "index": sum(1 for s in symbols if s in indexes),
        },
    }
    with _symbols_lock:
        _symbols_cache["value"] = payload
        _symbols_cache["expires_at"] = time.monotonic() + _SYMBOLS_CACHE_TTL_SECONDS
    return ok(payload)


# Đọc bảng dữ liệu thị trường theo tham số yêu cầu.
# Gom giá gần nhất theo nhiều mã để hiển thị trên thanh theo dõi thị trường.
@router.get("/tape")
def get_tape(
    symbols: str = Query(
        default="AAPL,MSFT,NVDA,TSLA,AMZN,GOOGL,META,FPT,VCB,VHM",
        description="Comma-separated tickers to quote.",
    ),
    service: MarketService = Depends(get_market_service),
) -> dict:
    """Latest quote for several symbols at once — the market tape.

    WHY THIS EXISTS
    ---------------
    The navigation bar shows a live price strip. Fetching each ticker with
    its own ``/stocks/{symbol}/latest`` call would mean one HTTP round trip
    per symbol, and the browser caps concurrent connections per host, so the
    strip would arrive in waves. One request that returns the whole tape
    keeps the bar in a single paint.

    Every quote comes from the same lakehouse read path as
    ``/stocks/{symbol}/latest`` (Gold -> Silver -> Bronze), so the tape can
    never show a number the rest of the app does not show.

    A symbol with no data in the lakehouse is **omitted**, not filled with a
    placeholder: an absent ticker is honest, a zero-priced one is a lie.

    WHY THE QUOTES ARE FETCHED CONCURRENTLY
    -----------------------------------------
    Each quote is an independent read from MinIO, and those reads are
    latency-bound rather than CPU-bound - so they overlap almost
    perfectly. Fetching the ten tickers one after another made the tape
    take the SUM of ten round-trips; fetching them at once makes it take
    the SLOWEST of them.

    Measured on 14/11/2026: 11.7 s cold and 1.0 s warm before, 0.83 s
    warm after the concurrent fetch (and 2.5 s on the very first, fully
    cold call).

    The ORDER of the quotes is unchanged: the rows are placed back at
    the index of their requested symbol, so the tape looks the same as
    before.
    """
    requested = list(dict.fromkeys(s.strip().upper() for s in symbols.split(",") if s.strip()))
    rows: list[dict | None] = [None] * len(requested)

    # Ở nhánh có return, trả về 2 giá trị theo thứ tự index, None.
    def _quote(index: int, sym: str) -> tuple[int, dict | None]:
        try:
            latest = service.get_latest(sym, interval="1d")
        except Exception as exc:  # noqa: BLE001 - one bad symbol must not blank the tape
            logger.warning("Tape: %s unavailable (%s)", sym, exc)
            return index, None
        return index, {
            "symbol": latest["symbol"],
            "close": latest["close"],
            "change_pct": latest["change_pct"],
            "currency": latest.get("currency") or currency_for_symbol(sym),
            "timestamp": latest["timestamp"],
            "source_layer": latest.get("source_layer"),
            # The provider behind the quote, so a price on the tape can be
            # traced back to the feed it came from.
            "source": latest.get("source"),
        }

    if requested:
        # Six workers: enough to overlap the round-trips without overloading
        # MinIO, which resets connections when it is pushed hard.
        workers = max(1, min(6, len(requested)))
        # Tạo nhóm luồng để xử lý song song. Khi rời khối with, Python chờ các tác vụ của nhóm hoàn tất.
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for index, row in pool.map(
                lambda pair: _quote(*pair), list(enumerate(requested))
            ):
                rows[index] = row

    return ok(
        {
            "quotes": [row for row in rows if row is not None],
            "requested": len(requested),
            "returned": sum(1 for row in rows if row is not None),
        }
    )


# So sánh dữ liệu giữa các mã cổ phiếu.
# Đọc chuỗi giá của các mã đã chọn để đối chiếu theo cùng khoảng thời gian.
@router.get("/compare")
def compare_symbols(
    symbols: str = Query(
        default="AAPL,MSFT,NVDA",
        description="Comma-separated tickers to compare.",
    ),
    days: int = Query(default=252, ge=30, le=3650, description="Lookback window in days."),
    service: MarketService = Depends(get_market_service),
) -> dict:
    """Normalised price comparison for several symbols over one window.

    WHY THIS EXISTS
    ---------------
    The market-data page answers "how did these tickers do against each
    other". That question needs two things the single-symbol endpoint cannot
    give: the *same* window for every ticker, and a *common* price scale.
    Raw closes cannot be compared directly - AAPL trades near 340 and FPT
    near 51,000, so plotting both on one axis would show one line pinned to
    the floor.

    So every series is rebased to 100 at the first bar of the window. The
    rebased value is a factual statement: "this ticker is up X% since the
    start of the window". It is derived from the stored closes, not
    invented.

    A ticker with no data in the lakehouse is **omitted** rather than
    zero-filled, so the comparison never shows a flat line for a symbol
    that simply is not there.
    """
    # Trong biểu thức tạo requested, s lần lượt nhận từng phần tử của symbols.split(','). Phần if giữ lại
    # các phần tử thỏa điều kiện.
    requested = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    # Anchor the window on the LATEST bar of the most recent ticker, so every
    # series is aligned to the same calendar days rather than to each
    # symbol's own history start.
    #
    # WHY TWO PHASES
    # --------------
    # The anchor is the newest bar across the compared tickers, and the
    # window is measured BACKWARDS from it. So the anchor has to be known
    # before the window can be requested.
    #
    # Phase 1 reads only the newest partition of each symbol - cheap, and
    # enough to find the anchor. Phase 2 then requests the window
    # directly, so the backend downloads the months the window covers
    # instead of the symbol's entire history.
    #
    # Before, a comparison of three tickers pulled ~121 monthly partitions
    # each; now it pulls the ~13 months the window actually spans. The
    # rows are the SAME stored rows.
    anchor: pd.Timestamp | None = None
    requested_set = list(requested)

    # Chuyển kết quả của pd.to_datetime về nơi gọi hàm.
    def _anchor_of(sym: str) -> pd.Timestamp | None:
        """The newest bar of one symbol, or None when it has no data."""
        try:
            latest = service.get_latest(sym, interval="1d")
        except Exception as exc:  # noqa: BLE001 - one bad symbol must not blank the compare
            logger.warning("Compare: %s unavailable (%s)", sym, exc)
            return None
        return pd.to_datetime(latest["timestamp"], utc=True)

    # Phase 1 runs concurrently: the anchor of each ticker is an independent
    # read of one partition, so the three round-trips overlap instead of
    # stacking up.
    if requested_set:
        workers = max(1, min(6, len(requested_set)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for last in pool.map(_anchor_of, requested_set):
                if last is None:
                    continue
                # Python xét anchor is None or last > anchor rồi chỉ tính nhánh được chọn để gán cho
                # anchor.
                anchor = last if anchor is None or last > anchor else anchor

    if anchor is None:
        return ok({"series": [], "symbols": [], "days": days, "anchor": None})

    start = anchor - pd.Timedelta(days=days)
    out: list[dict] = []

    # Kết quả là từ điển với các khóa như symbol, currency, base_close, base_timestamp.
    def _series_for(sym: str) -> dict | None:
        """The rebased series of one symbol inside the window."""
        try:
            frame = service.get_history(
                sym, start=start.to_pydatetime(), end=anchor.to_pydatetime(), interval="1d"
            )
        except Exception as exc:  # noqa: BLE001 - one bad symbol must not blank the compare
            logger.warning("Compare: %s window unavailable (%s)", sym, exc)
            return None
        if frame.empty:
            return None
        window = frame[pd.to_datetime(frame["timestamp"], utc=True) >= start]
        closes = pd.to_numeric(window["close"], errors="coerce").dropna()
        if closes.empty:
            return None
        base = float(closes.iloc[0])
        if base == 0:
            return None
        return {
            "symbol": sym,
            "currency": currency_for_symbol(sym),
            "base_close": base,
            "base_timestamp": str(window["timestamp"].iloc[0]),
            "points": [
                {
                    "timestamp": str(ts),
                    "close": float(value),
                    "rebased": (float(value) / base) * 100.0,
                }
                for ts, value in zip(window["timestamp"], closes)
            ],
            "return_pct": (float(closes.iloc[-1]) / base - 1.0) * 100.0,
        }

    # Phase 2 runs concurrently as well: each symbol reads its own window,
    # and the reads are independent of each other.
    if requested_set:
        workers = max(1, min(6, len(requested_set)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for series in pool.map(_series_for, requested_set):
                if series is not None:
                    out.append(series)

    out.sort(key=lambda item: item["return_pct"], reverse=True)
    return ok(
        {
            "series": out,
            "symbols": [item["symbol"] for item in out],
            "days": days,
            "anchor": str(anchor),
        }
    )


# Tổng hợp thống kê cho một mã.
# Tính các thống kê tóm tắt cho một mã từ chuỗi dữ liệu có sẵn.
@router.get("/stats/{symbol}")
def symbol_stats(
    symbol: str,
    days: int = Query(default=252, ge=30, le=3650, description="Lookback window in days."),
    service: MarketService = Depends(get_market_service),
) -> dict:
    """Descriptive statistics for one symbol over one window.

    WHY THIS EXISTS
    ---------------
    A market-data page that only shows candles and a table tells you what
    the price *was*. These are the numbers that describe what the price
    *did*: how much it moved, how deep the dips were, how heavy the
    trading was. They are the difference between a price table and an
    analysis tool.

    EVERY NUMBER HERE IS COMPUTED FROM THE STORED CLOSES
    ----------------------------------------------------
    * volatility  - stdev of daily log returns, annualised (sqrt(252))
    * max drawdown - the deepest peak-to-trough fall inside the window
    * total return - first close to last close
    * up days      - sessions whose close beat the previous close
    * avg volume   - mean session volume
    * high / low   - the window's extremes

    Nothing is approximated from a hard-coded constant: the window is
    trimmed to the requested number of days and every figure is derived
    from the bars actually present.

    WHY THE WINDOW IS REQUESTED FROM THE BACKEND
    ---------------------------------------------
    The statistics describe the LAST ``days`` sessions. The symbol's whole
    history is ~121 monthly partitions, so reading all of them and then
    throwing away everything but the window cost the download of the
    entire history on every call.

    The window is now asked for explicitly, so the backend reads only the
    partitions that can hold it. The bars the figures are computed from
    are the SAME stored bars.
    """
    sym = symbol.upper()
    # The newest session anchors the window, so it is read first - and
    # reading it costs one partition download, not the whole history.
    try:
        latest = service.get_latest(sym, interval="1d")
    except NotFoundError:
        raise NotFoundError(f"No lakehouse data for {sym}.")
    end = pd.to_datetime(latest["timestamp"], utc=True)
    start = end - pd.Timedelta(days=days)
    frame = service.get_history(
        sym, start=start.to_pydatetime(), end=end.to_pydatetime(), interval="1d"
    )
    if frame.empty:
        raise NotFoundError(f"No lakehouse data for {sym}.")

    ts = pd.to_datetime(frame["timestamp"], utc=True)
    end = ts.iloc[-1]
    start = end - pd.Timedelta(days=days)
    window = frame.loc[(ts >= start).values]
    if len(window) < 2:
        raise NotFoundError(
            f"{sym} has fewer than two sessions in the last {days} days."
        )

    closes = pd.to_numeric(window["close"], errors="coerce").dropna()
    volumes = pd.to_numeric(window["volume"], errors="coerce").dropna()
    if closes.empty:
        raise NotFoundError(f"{sym} has no usable close in the last {days} days.")

    log_returns = np.log(closes / closes.shift(1)).dropna()
    # Python xét len(log_returns) > 1 rồi chỉ tính nhánh được chọn để gán cho volatility.
    volatility = float(log_returns.std(ddof=1) * np.sqrt(252) * 100) if len(log_returns) > 1 else None

    running_max = closes.cummax()
    drawdown = (closes - running_max) / running_max
    max_drawdown = float(drawdown.min() * 100)

    changes = closes.diff().dropna()
    up_days = int((changes > 0).sum())
    down_days = int((changes < 0).sum())

    return ok(
        {
            "symbol": sym,
            "currency": currency_for_symbol(sym),
            "days": days,
            "sessions": int(len(closes)),
            "window_start": str(window["timestamp"].iloc[0]),
            "window_end": str(window["timestamp"].iloc[-1]),
            "first_close": float(closes.iloc[0]),
            "last_close": float(closes.iloc[-1]),
            "high": float(closes.max()),
            "low": float(closes.min()),
            "mean_close": float(closes.mean()),
            "total_return_pct": float((closes.iloc[-1] / closes.iloc[0] - 1) * 100),
            "volatility_pct": volatility,
            "max_drawdown_pct": max_drawdown,
            "up_days": up_days,
            "down_days": down_days,
            "avg_volume": float(volumes.mean()) if not volumes.empty else None,
            "total_volume": float(volumes.sum()) if not volumes.empty else None,
        }
    )


# Đọc dữ liệu cổ phiếu theo mã và khoảng thời gian.
# Trả cửa sổ OHLCV và thông tin về nguồn dữ liệu.
def _history_bounds(symbol: str, start: str | None, end: str | None):
    """Dates cover an exchange day. Explicit instants retain their exact precision."""
    def parse(value: str | datetime | None, *, through: bool = False) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
        if len(value) == 10:
            day = date.fromisoformat(value)
            local = datetime.combine(day, day_time.max if through else day_time.min,
                                     tzinfo=ZoneInfo(venue_timezone(symbol)))
            return local.astimezone(timezone.utc)
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return stamp.astimezone(timezone.utc) if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)

    try:
        first, last = parse(start), parse(end, through=True)
    except (ValueError, OverflowError) as exc:
        raise HTTPException(422, "Use YYYY-MM-DD or an ISO timestamp for start and end.") from exc
    if first and last and first > last:
        raise HTTPException(422, "start must be on or before end.")
    return first, last


@router.get("/{symbol}")
def get_stock(
    symbol: str,
    start: str | None = None,
    end: str | None = None,
    interval: str = Query(default="1d"),
    service: MarketService = Depends(get_market_service),
) -> dict:
    # Load the frame ONCE and derive both the history and the latest bar
    # from it.
    #
    # WHY: `get_latest` used to call `get_history` internally, so this
    # endpoint pulled the symbol's ~121 parquet partitions out of MinIO
    # twice per request and then re-sorted/re-copied the 2532 x 92 frame a
    # second time. Deriving both from one load removes that second pass.
    first, last = _history_bounds(symbol, start, end)
    frame = service.get_history(symbol.upper(), start=first, end=last, interval=interval)
    latest = service.latest_from_frame(symbol.upper(), frame, interval=interval)
    return ok(
        {
            "symbol": symbol.upper(),
            "interval": interval,
            "latest": latest,
            "count": int(len(frame)),
            # Preserve the full requested window so "All" and the reported
            # count describe the same history, including long-lived symbols.
            "rows": service.to_records(frame, limit=0),
            "last_updated": latest["timestamp"],
            "data_source": latest.get("source_layer"),
            # Prices in this lakehouse are unitless: VCB trades near 53,500
            # and AAPL near 330, and both are a "close". The consumer needs to
            # know which unit this symbol's prices are in, so it can label
            # them correctly instead of assuming dong for everything.
            "currency": currency_for_symbol(symbol),
        }
    )


# Đọc bản ghi mới nhất của mã.
@router.get("/{symbol}/latest")
def get_latest(symbol: str, interval: str = "1d", service: MarketService = Depends(get_market_service)) -> dict:
    return ok(service.get_latest(symbol.upper(), interval=interval))


# Xuất dữ liệu cổ phiếu dưới dạng CSV.
# Xuất chuỗi dữ liệu lịch sử thành phản hồi tải xuống CSV.
@router.get("/{symbol}/csv")
def download_csv(
    symbol: str,
    start: str | None = None,
    end: str | None = None,
    interval: str = "1d",
    service: MarketService = Depends(get_market_service),
) -> StreamingResponse:
    first, last = _history_bounds(symbol, start, end)
    frame = service.get_history(symbol.upper(), start=first, end=last, interval=interval)
    csv_data = frame[["symbol", "timestamp", "open", "high", "low", "close", "volume"]].to_csv(index=False)
    return StreamingResponse(
        iter([csv_data]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={symbol.upper()}_{interval}.csv"},
    )
