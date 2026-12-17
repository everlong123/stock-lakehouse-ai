"""Indicator computation service used by APIs and the Gold layer."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.indicators.bollinger import bollinger_bands
from app.indicators.ema import ema
from app.indicators.macd import macd
from app.indicators.rsi import rsi
from app.indicators.sma import sma


# Biến number giữ kết quả được chuyển về nơi gọi.
def _scalar(value) -> float | None:
    # Nếu đầu vào là một chuỗi thì dùng phần tử cuối làm giá trị của phiên mới nhất.
    if isinstance(value, pd.Series):
        # Python xét len(value) rồi chỉ tính nhánh được chọn để gán cho value.
        value = value.iloc[-1] if len(value) else None
    # Quy các dạng dữ liệu thiếu về None để API có thể trả null trong JSON.
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        # Chuẩn hóa số đọc từ pandas hoặc chuỗi biểu diễn số trước khi kiểm tra lần cuối.
        number = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(number):
        return None
    return number


# Khai báo kiểu dữ liệu IndicatorConfig. Các thuộc tính như sma_windows, ema_windows, rsi_period có kiểu
# ghi sau dấu hai chấm.
@dataclass
# Gom chu kỳ và hệ số mặc định để API và tầng Gold dùng chung cách tính.
class IndicatorConfig:
    """User-configurable indicator parameters."""

    sma_windows: tuple[int, ...] = (5, 10, 20, 50)
    ema_windows: tuple[int, ...] = (12, 26)
    rsi_period: int = 14
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    bb_window: int = 20
    bb_std: float = 2.0


RESERVED_COLUMNS = {
    # Indicator columns produced by this module.  Drop them on the input
    # so the function is idempotent and safe to call on contaminated frames
    # (e.g. Silver parquet files that already contain prior Gold features).
    "sma_5", "sma_10", "sma_20", "sma_50",
    "ema_12", "ema_26",
    "rsi_14",
    "macd", "macd_signal", "macd_hist",
    "bb_middle", "bb_upper", "bb_lower",
}


# Biến result giữ kết quả được chuyển về nơi gọi.
def _resume(close, previous, state):
    """Continue default adjust=False recurrences from a confirmed prefix."""
    n = len(previous)
    tail = close.iloc[n:].astype(float)

    def extend(name, values, span):
        seed = previous[name].iloc[-1:]
        suffix = pd.concat([seed, values]).ewm(span=span, adjust=False).mean().iloc[1:]
        return pd.concat([previous[name], suffix])

    fast = extend("ema_12", tail, 12)
    slow = extend("ema_26", tail, 26)
    line = fast - slow
    signal = extend("macd_signal", line.iloc[n:], 9)
    strength = rsi(close.iloc[n-1:], state=state).iloc[1:]
    return pd.DataFrame({"ema_12":fast, "ema_26":slow,
                         "rsi_14":pd.concat([previous.rsi_14,strength]),
                         "macd":line, "macd_signal":signal, "macd_hist":line-signal})


def add_indicators(frame: pd.DataFrame, config: IndicatorConfig | None = None, *, previous=None, state=None) -> pd.DataFrame:
    """Attach SMA, EMA, RSI, MACD, and Bollinger columns to an OHLCV frame."""
    # Mọi chỉ báo bên dưới đều cần cột giá đóng cửa.
    if "close" not in frame.columns:
        raise ValueError("Indicator calculation requires a close column.")
    config = config or IndicatorConfig()
    # Drop any pre-existing indicator columns so the function is idempotent.
    # Xóa các cột chỉ báo cũ trong danh sách dành riêng để tính lại trên dữ liệu hiện tại.
    result = frame.drop(columns=[c for c in RESERVED_COLUMNS if c in frame.columns]).copy()
    close = result["close"]
    # Tạo một cột cho mỗi kỳ SMA và EMA được yêu cầu.
    for window in config.sma_windows:
        result[f"sma_{window}"] = sma(close, window)
    if previous is not None:
        if config != IndicatorConfig() or not state:
            raise ValueError("Invalid indicator checkpoint")
        result = pd.concat([result, _resume(close, previous, state)], axis=1)
    else:
        for window in config.ema_windows:
            result[f"ema_{window}"] = ema(close, window)
        # Giữ tên cột mà các bên đọc dữ liệu đang dùng. Chu kỳ tính lấy từ cấu hình.
        result["rsi_14"] = rsi(close, config.rsi_period, state=state)
        # Ghép các cột MACD và Bollinger vào bên phải bảng giá theo cùng chỉ mục.
        macd_frame = macd(close, config.macd_fast, config.macd_slow, config.macd_signal)
        result = pd.concat([result, macd_frame], axis=1)
    bands = bollinger_bands(close, config.bb_window, config.bb_std)
    result = pd.concat([result, bands], axis=1)
    return result


# ── Indicator summary ─────────────────────────────────────────────────────
#
# WHY THE SUMMARY IS A SET OF FACTS AND NOT A PARAGRAPH
# ----------------------------------------------------
# The frontend renders this summary in the reader's language (Vietnamese or
# English), and the same sentence has to be translated into both. If the
# backend wrote the prose, the English text would be baked in and the
# Vietnamese UI would show an English paragraph — which is what happened
# before this change.
#
# So the backend reports the FACTS it observed, as stable machine-readable
# keys plus the numbers they refer to, and the frontend turns them into a
# sentence in the active locale. The numbers are still computed here, from
# the same real snapshot, so nothing about the measurement moves to the
# client.
#
# The keys are part of the API contract: `describe_indicators` returns
# `{"trend": {"code": ..., "width": ...}, ...}`.


# Kết quả là từ điển với các khóa như trend, momentum, volatility.
def describe_indicators(latest: pd.Series) -> dict[str, dict]:
    """Return the descriptive (non-advisory) facts about the latest snapshot.

    Each of the three groups ("trend", "momentum", "volatility") carries a
    ``code`` naming the observation and the numbers it rests on. The code
    set is closed:

    trend:     ``uptrend`` | ``downtrend`` | ``mixed`` | ``insufficient``
    momentum:  ``rsi_elevated`` | ``rsi_depressed`` | ``rsi_mid`` | ``insufficient``
    volatility:``bb_above`` | ``bb_below`` | ``bb_inside`` | ``insufficient``
    """
    # Bắt đầu từ trạng thái thiếu dữ liệu. Mỗi nhóm tự kiểm tra các giá trị cần dùng.
    insufficient = {"code": "insufficient"}
    close = _scalar(latest.get("close"))
    sma20 = _scalar(latest.get("sma_20"))
    sma50 = _scalar(latest.get("sma_50"))
    rsi_value = _scalar(latest.get("rsi_14"))
    bb_upper = _scalar(latest.get("bb_upper"))
    bb_lower = _scalar(latest.get("bb_lower"))

    # Xếp thứ tự giữa giá, SMA 20 và SMA 50 để mô tả xu hướng.
    trend: dict[str, object] = dict(insufficient)
    if close is not None and sma20 is not None and sma50 is not None:
        if close > sma20 > sma50:
            trend = {"code": "uptrend"}
        elif close < sma20 < sma50:
            trend = {"code": "downtrend"}
        else:
            trend = {"code": "mixed"}

    # Dùng hai mốc 70 và 30 để mô tả vị trí của RSI trên thang 0–100.
    momentum: dict[str, object] = dict(insufficient)
    if rsi_value is not None:
        if rsi_value >= 70:
            momentum = {"code": "rsi_elevated", "rsi": round(rsi_value, 2)}
        elif rsi_value <= 30:
            momentum = {"code": "rsi_depressed", "rsi": round(rsi_value, 2)}
        else:
            momentum = {"code": "rsi_mid", "rsi": round(rsi_value, 2)}

    # Đối chiếu giá với hai dải Bollinger. Độ rộng là chênh lệch giữa dải trên và dải dưới.
    volatility: dict[str, object] = dict(insufficient)
    if close is not None and bb_upper is not None and bb_lower is not None:
        width = bb_upper - bb_lower
        if close > bb_upper:
            volatility = {"code": "bb_above", "width": round(width, 2)}
        elif close < bb_lower:
            volatility = {"code": "bb_below", "width": round(width, 2)}
        else:
            volatility = {"code": "bb_inside", "width": round(width, 2)}

    return {"trend": trend, "momentum": momentum, "volatility": volatility}
