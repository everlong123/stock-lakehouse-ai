"""Daily contracts and dependency planning shared by scheduled jobs and experiments."""

from datetime import timedelta
from hashlib import sha256
from math import isfinite, nextafter

import numpy as np
import pandas as pd

from app.core.exceptions import DataValidationError
from app.features.feature_engineering import build_gold_features
from app.features.macro_features import add_market_asof_features
from app.features.target_features import add_target_features
from app.lakehouse import gold_schema
from app.lakehouse.exchange_timezone import session_days
from app.lakehouse.market_hours import market_for_symbol, session_bounds
from app.lakehouse.versioning import input_ranges, source_versions
from app.services.forecast_scoring import settled_bars
from app.services.publication_quality import session_bars

# Bump when feature logic or session eligibility changes without a schema change.
FEATURE_REVISION = 1
LABELS = ["target_close_next", "target_return_next", "target_direction_next"]
BASE = [
    "timestamp",
    "open",
    "high",
    "low",
    "close",
    "adj_close",
    "volume",
    "source",
    "ingestion_time",
]


def instrument(symbol):
    venue = market_for_symbol(symbol)
    if not venue:
        raise DataValidationError(f"Unknown venue for {symbol}")
    return f"{venue}:{symbol}"


def sessions_due(symbol, first, cutoff, observed=()):
    # Weekdays are probe candidates only. Require provider evidence to declare gaps.
    days = set(observed)
    for offset in range((cutoff.date() - first).days + 1):
        day = first + timedelta(days=offset)
        if day.weekday() < 5 or market_for_symbol(symbol) == "CRYPTO":
            days.add(day)
    return {day for day in days if (bounds := session_bounds(symbol, day)) and bounds[1] <= cutoff}


def confirmed(frame, symbol, cutoff):
    session_bars(frame, symbol, "silver")
    receipts = settled_bars(frame, symbol, cutoff)
    result = (
        frame.loc[session_days(frame).isin(receipts.index)]
        .sort_values("timestamp")
        .reset_index(drop=True)
    )
    if result.empty:
        raise DataValidationError(f"{symbol}: no confirmed observation")
    if result.timestamp.isna().any():
        raise DataValidationError("Missing session timestamp")
    if "available_at" in result:
        times = pd.to_datetime(result.available_at, utc=True, errors="coerce")
        if times.isna().any() or times.gt(cutoff).any():
            raise DataValidationError("Availability exceeds cutoff")
    return result


def _row_hashes(frame):
    # Parquet stores all IEEE NaN payloads as null. Hash the same logical value.
    data = frame.copy()
    floats = data.select_dtypes(include="floating").columns
    if len(floats):
        data[floats] = data[floats].mask(data[floats].isna(), np.nan)
    return pd.util.hash_pandas_object(data, index=False).to_numpy()


def digest(frame):
    # Stable across Parquet round trips (index and timestamp units are transport details).
    data = frame.reset_index(drop=True).copy()
    for col in data.select_dtypes(include=["datetime", "datetimetz"]):
        data[col] = pd.to_datetime(data[col], utc=True).astype("datetime64[ns, UTC]")
    h = sha256("|".join(data.columns).encode())
    h.update(_row_hashes(data).tobytes())
    return h.hexdigest()


def inference_features(frame):
    return frame.drop(columns=LABELS, errors="ignore")


def validate_features(frame, symbol):
    session_bars(frame, symbol, "gold")
    if not frame.timestamp.is_monotonic_increasing or not set(LABELS).issubset(frame):
        raise DataValidationError("Unordered Gold or incomplete labels")
    if np.isinf(frame.select_dtypes("number").to_numpy(dtype=float, na_value=np.nan)).any():
        raise DataValidationError("Infinite Gold feature")
    expected = add_target_features(frame[["close"]])
    for col in LABELS:
        if not np.allclose(expected[col], frame[col], equal_nan=True, rtol=1e-9, atol=1e-12):
            raise DataValidationError(f"Invalid shifted label {col}")
    for name, period in (("sma_20", 20), ("sma_50", 50), ("rsi_14", 14)):
        if name in frame and frame[name].iloc[period:].isna().any():
            raise DataValidationError(f"Missing {name} beyond warmup")


def _same_wilder_state(manifest, catalog):
    """JSON round trips through the catalog can move a float by one ULP.

    Compare only the two RSI accumulators this way. The manifest remains
    the input for incremental computation, never the rounded catalog copy.
    """
    if not isinstance(manifest, dict) or not isinstance(catalog, dict):
        return manifest is None and catalog is None
    if manifest.keys() != catalog.keys():
        return False
    for key, value in manifest.items():
        stored = catalog[key]
        if key not in ("gain", "loss"):
            if value != stored:
                return False
            continue
        if not all(type(x) in (float, int) and isfinite(x) and x >= 0 for x in (value, stored)):
            return False
        if value != stored and not (
            isinstance(value, float) and isinstance(stored, float)
            and nextafter(value, stored) == stored
        ):
            return False
    return True


def verify_prior(old, details):
    if digest(old) != details.get("checksum"):
        raise DataValidationError("Gold checksum mismatch")
    if details.get("schema_hash") and (
        old.attrs.get("contract", {}).get("sha256") != details["schema_hash"]
        or not _same_wilder_state(old.attrs.get("wilder"), details.get("wilder"))
    ):
        raise DataValidationError("Gold contract or checkpoint differs from catalog")


def compute(silver, benchmark, old=None):
    """Reuse independent indicators on benchmark-only changes. Recursive indicators
    restart at the origin for price revisions. Never approximate EMA using a short tail.
    """
    if old is not None and old.attrs.get("contract") != gold_schema.describe(old):
        old = None
    inputs = ["symbol", *BASE, "available_at", "year", "month"]
    common = [c for c in inputs if c in silver]
    same = (
        old is not None
        and "close_lag_26" in old
        and "ichimoku_chikou" not in old
        and common == [c for c in inputs if c in old]
        and set(common) <= set(old)
        and digest(old[common]) == digest(silver[common])
    )
    append = (
        old is not None
        and 34 <= len(old) < len(silver)
        and bool(old.attrs.get("wilder"))
        and old.macd_signal.notna().iloc[-1]
        and silver.timestamp.is_monotonic_increasing
        and silver.timestamp.is_unique
        and silver.close.notna().all()
        and silver.symbol.nunique() == 1
        and common == [c for c in inputs if c in old]
        and digest(old[common]) == digest(silver[common].iloc[: len(old)])
    )
    if same:
        frame = add_market_asof_features(old, benchmark)
        mode = "market_only"
    else:
        state = dict(old.attrs["wilder"]) if append else {}
        frame = build_gold_features(
            silver, market_index=benchmark, previous=old if append else None, state=state
        )
        frame.attrs["wilder"] = state
        mode = "append" if append else "full"
    if same:
        frame.attrs["wilder"] = old.attrs.get("wilder", {})
    frame.attrs["contract"] = gold_schema.describe(frame)
    if (
        old is not None
        and gold_schema.evolution(old.attrs["contract"], frame.attrs["contract"]) == "breaking"
    ):
        raise DataValidationError("Breaking Gold schema change requires migration")
    frame.attrs["input_ranges"] = input_ranges(silver)
    frame.attrs["silver_inputs"] = source_versions(silver, "silver_manifest")
    frame.attrs["benchmark_inputs"] = source_versions(benchmark, "silver_manifest")
    if old is None or list(old.columns) != list(frame.columns):
        return frame, mode, None
    # Compare the entire output including the previous session's label, so that
    # benchmark revisions invalidate the right partition even across month boundaries.
    left = _row_hashes(old)
    right = _row_hashes(frame)
    common_len = min(len(left), len(right))
    changed = np.flatnonzero(left[:common_len] != right[:common_len])
    first = int(changed[0]) if len(changed) else common_len
    if first == len(left) == len(right):
        return frame, "reuse", None
    if len(left) > len(right):
        return frame, mode, None
    return frame, mode, pd.Timestamp(frame.timestamp.iloc[first]).date()
