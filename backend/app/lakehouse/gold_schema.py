"""Logical types survive changes in Parquet timestamp precision."""

import json
from hashlib import sha256

import pandas as pd

from app.core.exceptions import DataValidationError

VERSION = "1.0.0"
LINEAGE = {
    "ema_12": ["silver.close"],
    "ema_26": ["silver.close"],
    "rsi_14": ["silver.close"],
    "macd": ["ema_12", "ema_26"],
    "macd_signal": ["macd"],
    "macd_hist": ["macd", "macd_signal"],
    "index_close": [
        "benchmark.timestamp",
        "benchmark.available_at",
        "benchmark.close",
        "silver.timestamp",
        "silver.available_at",
    ],
    "market_return": ["index_close", "benchmark.close"],
    "excess_return": ["return", "market_return"],
    "target_close_next": ["silver.close[t+1]"],
    "target_return_next": ["silver.close[t+1]", "silver.close[t]"],
    "target_direction_next": ["target_return_next"],
}


def describe(frame):
    if not frame.columns.is_unique:
        raise DataValidationError("Duplicate Gold column")
    fields = {
        name: "timestamp_utc"
        if isinstance(dtype, pd.DatetimeTZDtype) and str(dtype.tz) == "UTC"
        else str(dtype)
        for name, dtype in frame.dtypes.items()
    }
    payload = {"version": VERSION, "fields": fields}
    fingerprint = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return {**payload, "sha256": fingerprint}


def evolution(before, after):
    if before["version"].split(".")[0] != after["version"].split(".")[0]:
        return "breaking"
    if not before["fields"].items() <= after["fields"].items():
        return "breaking"
    return "additive" if before["fields"] != after["fields"] else "compatible"


def verify(frame, schema):
    if schema != describe(frame):
        raise DataValidationError("Gold schema or version mismatch")
