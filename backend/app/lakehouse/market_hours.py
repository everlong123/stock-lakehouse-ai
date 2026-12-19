"""Regular session open and conservative daily observation cutoff in venue time."""

from datetime import date, time
from functools import lru_cache

import pandas as pd

from app.core.constants import CRYPTO_PAIRS, SUPPORTED_UNIVERSE, VN_SYMBOLS, currency_for_symbol


# (timezone, regular open, earliest acceptable receipt of a closing observation).
_HOURS = {
    "US": ("America/New_York", time(9, 30), time(16, 15)),
    "VN": ("Asia/Ho_Chi_Minh", time(9), time(15, 15)),
    "T": ("Asia/Tokyo", time(9), time(16)),
    "KS": ("Asia/Seoul", time(9), time(16)),
    "TW": ("Asia/Taipei", time(9), time(15)),
    "HK": ("Asia/Hong_Kong", time(9, 30), time(16, 30)),
    "AX": ("Australia/Sydney", time(10), time(17)),
    "NZ": ("Pacific/Auckland", time(10), time(18)),
    "TO": ("America/Toronto", time(9, 30), time(16, 30)),
    "L": ("Europe/London", time(8), time(17)),
    "DE": ("Europe/Berlin", time(9), time(22, 15)),
    "PA": ("Europe/Paris", time(9), time(18)),
    "AS": ("Europe/Amsterdam", time(9), time(18)),
    "MI": ("Europe/Rome", time(9), time(18)),
    "SW": ("Europe/Zurich", time(9), time(18)),
    "MC": ("Europe/Madrid", time(9), time(18)),
}

_VN_INSTRUMENTS = frozenset(s for s in VN_SYMBOLS if currency_for_symbol(s) == "VND")


# Xác định thị trường theo mã để tra đúng múi giờ và lịch giao dịch.
def market_for_symbol(symbol: str) -> str | None:
    if symbol in CRYPTO_PAIRS:
        return "CRYPTO"
    if symbol in _VN_INSTRUMENTS:
        return "VN"
    if "." in symbol:
        return symbol.rsplit(".", 1)[1]
    return "US" if symbol in SUPPORTED_UNIVERSE else None


def venue_timezone(symbol: str) -> str:
    """Local clock for request boundaries, including venues wholly within a UTC day."""
    venue = market_for_symbol(symbol.upper())
    return _HOURS[venue][0] if venue in _HOURS else "UTC"


# Tra thời điểm bắt đầu và kết thúc phiên cho mã và ngày được hỏi.
def session_bounds(symbol: str, day: date) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    market = market_for_symbol(symbol)
    if market == "CRYPTO":
        start = pd.Timestamp(day, tz="UTC")
        return start, start + pd.Timedelta(days=1)
    return _venue_bounds(market, day) if market else None


# Tính cặp thời điểm mở và đóng cửa từ thị trường và ngày giao dịch.
@lru_cache(maxsize=65536)
def _venue_bounds(market: str, day: date) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    hours = _HOURS.get(market)
    if hours is None:
        return None
    zone, opened, cutoff = hours
    start = pd.Timestamp.combine(day, opened).tz_localize(zone)
    end = pd.Timestamp.combine(day, cutoff).tz_localize(zone)
    return start.tz_convert("UTC"), end.tz_convert("UTC")
