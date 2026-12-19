"""Validate the Gold frame used for publication against this symbol's stored bars."""

from datetime import timedelta

import numpy as np
import pandas as pd

from app.core.constants import CRYPTO_PAIRS, currency_for_symbol
from app.core.exceptions import DataValidationError
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse.exchange_timezone import session_days
from app.lakehouse.session import canonicalize_daily_sessions


_OHLCV = ["open", "high", "low", "close", "volume"]


# Đưa giá của một mã về bảng có chỉ mục là ngày giao dịch để đối chiếu cùng phiên.
def session_bars(frame: pd.DataFrame, symbol: str, layer: str) -> pd.DataFrame:
    if frame.empty or set(["timestamp", "symbol", *_OHLCV]).difference(frame.columns):
        raise DataValidationError(f"{symbol}: missing {layer} bars or OHLCV columns")
    if not frame["symbol"].eq(symbol).all():
        raise DataValidationError(f"{symbol}: unexpected ticker in {layer}")
    prices = frame[_OHLCV].apply(pd.to_numeric, errors="coerce")
    if (not np.isfinite(prices.to_numpy(dtype=float)).all()
            or (prices[_OHLCV[:4]] <= 0).any().any() or (prices.volume < 0).any()
            or (prices.high < prices[["open", "close"]].max(axis=1)).any()
            or (prices.low > prices[["open", "close"]].min(axis=1)).any()):
        raise DataValidationError(f"{symbol}: invalid {layer} OHLCV")
    prices.index = session_days(frame.assign(timestamp=pd.to_datetime(frame.timestamp, utc=True)))
    if prices.index.hasnans or prices.index.has_duplicates:
        raise DataValidationError(f"{symbol}: invalid or duplicate {layer} session")
    return prices.sort_index()


# So sánh các phiên đã xếp thẳng hàng. Giá có dung sai làm tròn còn khối lượng được đối chiếu chính xác.
def bar_mismatches(left: pd.DataFrame, right: pd.DataFrame) -> np.ndarray:
    """Compare aligned sessions, allowing rounding in prices but counting every share."""
    mismatches = ~np.isclose(left, right, rtol=1e-6, atol=1e-9)
    mismatches[:, _OHLCV.index("volume")] = left.volume.ne(right.volume).to_numpy()
    return mismatches


# Kiểm tra bảng Gold và đối chiếu các phiên gần đây giữa các tầng trước khi cho phép dùng để công bố.
def validate_publication_input(symbol: str, gold: pd.DataFrame, storage, *, cutoff=None) -> None:
    """Check all Gold bars and reconcile recent exchange sessions without a provider call."""
    if not gold.attrs.get("data_version"):
        raise DataValidationError(f"{symbol}: rebuild Gold to publish from a committed version")
    if currency_for_symbol(symbol) == "VND" and "source" in gold and gold.source.eq("yfinance_python").any():
        raise DataValidationError(f"{symbol}: legacy price feed queried a ticker without its VN exchange")
    reference = session_bars(gold, symbol, "gold")
    if not pd.to_datetime(gold.timestamp, utc=True).is_monotonic_increasing:
        raise DataValidationError(f"{symbol}: unordered Gold inputs")
    first_day = reference.index[-1] - timedelta(days=30)
    reference = reference.loc[first_day:]
    for layer in ("bronze", "silver"):
        raw = storage.read_prefix_window(layer, symbol_prefix(symbol), since=first_day - timedelta(days=1))
        if layer == "bronze" and not raw.empty:
            if cutoff is not None:
                # A common intraday stamp can otherwise displace the only
                # settled receipt, which may use another provider's stamp.
                from app.services.forecast_scoring import eligible_daily_bars

                if "symbol" not in raw or not raw.symbol.eq(symbol).all():
                    raise DataValidationError(f"{symbol}: unexpected ticker in bronze")
                raw = eligible_daily_bars(raw, symbol, cutoff)
            raw, _ = canonicalize_daily_sessions(raw)
        if cutoff is not None:
            from app.lakehouse.contracts import confirmed
            raw = confirmed(raw, symbol, cutoff)
        bars = session_bars(raw, symbol, layer).loc[first_day:]
        # The raw feed can include today's still-open UTC crypto candle.
        if symbol in CRYPTO_PAIRS:
            today = pd.Timestamp.now(tz="UTC").date()
            if reference.index[-1] >= today:
                raise DataValidationError(f"{symbol}: Gold contains an unsettled daily candle")
            bars = bars.loc[bars.index < today]
        if not bars.index.equals(reference.index):
            raise DataValidationError(f"{symbol}: {layer}/gold session coverage differs since {first_day}")
        mismatches = bar_mismatches(bars, reference)
        if mismatches.any():
            row, col = np.argwhere(mismatches)[0]
            raise DataValidationError(f"{symbol}: {layer}/gold {_OHLCV[col]} differs on {bars.index[row]}")
