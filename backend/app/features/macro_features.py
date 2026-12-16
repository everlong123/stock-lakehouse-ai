"""Feature engineering for macro and sector data."""

from __future__ import annotations

import pandas as pd

from app.core.constants import MARKET_INDEXES, US_SYMBOLS, VN_SYMBOLS

_US_SESSIONS = (set(US_SYMBOLS) | set(MARKET_INDEXES)) - set(VN_SYMBOLS)


# Trả về đúng hoặc sai theo phép so sánh symbol.upper() in _US_SESSIONS.
def uses_us_close(symbol: str) -> bool:
    return symbol.upper() in _US_SESSIONS


# Chuyển kết quả của dt.tz_convert về nơi gọi hàm.
def _us_close(stamps: pd.Series) -> pd.Series:
    # Daily bars can be labelled at midnight UTC or at the exchange open.
    days = stamps.dt.tz_localize(None).dt.normalize()
    return (days + pd.Timedelta(hours=16)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")


# Biến result giữ kết quả được chuyển về nơi gọi.
def add_market_asof_features(frame: pd.DataFrame, index_df: pd.DataFrame | None) -> pd.DataFrame:
    """Use only benchmark closes published by the stock observation's cutoff."""
    result = frame.copy()
    result["market_return"] = 0.0
    if "return" in result.columns:
        result["excess_return"] = pd.to_numeric(result["return"], errors="coerce").fillna(0.0)
    else:
        result["excess_return"] = 0.0
    result["index_close"] = pd.NA
    if index_df is None or index_df.empty or "close" not in index_df.columns:
        return result
    if "timestamp" not in result.columns:
        return result

    stamps = pd.to_datetime(index_df["timestamp"], utc=True).astype("datetime64[ns, UTC]")
    published = pd.concat([_us_close(stamps), stamps], axis=1).max(axis=1)
    if "available_at" in index_df:
        published = pd.to_datetime(
            index_df["available_at"], utc=True
        ).astype("datetime64[ns, UTC]").fillna(published)
    bench = pd.DataFrame({"published": published, "session": stamps.dt.normalize(),
                          "index_close": pd.to_numeric(index_df["close"], errors="coerce")})
    # drop_duplicates loại các dòng trùng theo các cột dùng để so sánh và trả kết quả vào bench.
    bench = bench.dropna().sort_values("published").drop_duplicates("session", keep="last")
    bench = bench.sort_values("session")
    bench["market_return"] = bench["index_close"].pct_change(fill_method=None)
    # Both closes used in a return must already have been released.
    bench["published"] = bench["published"].cummax()

    cutoff = pd.to_datetime(result["timestamp"], utc=True).astype("datetime64[ns, UTC]")
    if "symbol" in result:
        # Elsewhere the bar stamp is a conservative lower bound on the close.
        us = result["symbol"].isin(_US_SESSIONS)
        cutoff = cutoff.where(~us, _us_close(cutoff))
    if "available_at" in result:
        cutoff = pd.to_datetime(
            result["available_at"], utc=True
        ).astype("datetime64[ns, UTC]").fillna(cutoff)
    left = pd.DataFrame({"cutoff": cutoff, "position": range(len(result))})
    merged = pd.merge_asof(left.sort_values("cutoff"), bench, left_on="cutoff",
                           right_on="published", direction="backward").sort_values("position")
    result["index_close"] = merged["index_close"].values
    market = pd.to_numeric(merged["market_return"], errors="coerce").fillna(0.0)
    result["market_return"] = market.values
    if "return" in result.columns:
        result["excess_return"] = pd.to_numeric(result["return"], errors="coerce").fillna(0.0) - result["market_return"]
    return result


# Ghép dữ liệu vĩ mô khả dụng vào bảng đặc trưng theo thời gian.
def add_macro_features(df: pd.DataFrame, macro_data: dict | None = None) -> pd.DataFrame:
    """
    Add macro economic features to OHLCV data.

    This allows ML models to consider macro context when making predictions.
    """
    if df.empty:
        return df

    result = df.copy()

    # If macro data is provided, merge it
    if macro_data is not None:
        # Exchange rate
        if "exchange_rate" in macro_data:
            result["usd_vnd"] = macro_data["exchange_rate"].get("usd_vnd")
            # Compute return vs exchange rate movement
            result["fx_adjusted_close"] = result["close"] / result["usd_vnd"] * 10000  # normalized

        # Gold correlation
        if "gold" in macro_data:
            result["gold_usd_oz"] = macro_data["gold"].get("price_usd_oz")

        # Oil correlation
        if "oil" in macro_data:
            result["wti_usd_barrel"] = macro_data["oil"].get("wti_usd_barrel")

    # No fabricated macro values. If a macro series was not supplied we leave the
    # column out entirely so downstream models never see invented prices.
    computed = None
    if "usd_vnd" in result.columns:
        computed = result["close"] / result["usd_vnd"] * 1000
    if computed is not None:
        result["macro_normalized"] = computed

    return result


# Bổ sung đặc trưng so sánh với nhóm ngành của mã.
def add_sector_features(df: pd.DataFrame, sector_data: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Add sector performance features.

    This can help ML models understand sector momentum and rotation.
    """
    if df.empty:
        return df

    result = df.copy()

    # If sector data provided, merge by date
    if sector_data is not None and not sector_data.empty:
        # For simplicity, merge on year-month
        result["year_month"] = result["timestamp"].dt.to_period("M").astype(str)

        sector_data = sector_data.copy()
        sector_data["year_month"] = pd.to_datetime(sector_data["date"]).dt.to_period("M").astype(str)

        # Merge sector performance
        sector_cols = ["year_month", "sector_performance", "sector_momentum"]
        if all(col in sector_data.columns for col in ["year_month", "sector"]):
            merged = result.merge(
                sector_data[["year_month", "sector", "sector_performance", "sector_momentum"]],
                on="year_month",
                how="left"
            )
            for col in ["sector_performance", "sector_momentum"]:
                if col in merged.columns:
                    result[col] = merged[col].values

    return result


# Tạo đặc trưng mô tả trạng thái thị trường dựa trên chuỗi quan sát.
def add_market_regime_features(df: pd.DataFrame, lookback: int = 20) -> pd.DataFrame:
    """
    Add market regime indicators.

    This can help ML models adapt to different market conditions.
    """
    if df.empty or len(df) < lookback:
        return df

    result = df.copy()

    # Volatility regime (rolling std of returns)
    result["returns"] = result["close"].pct_change()
    result["volatility_20d"] = result["returns"].rolling(lookback).std()
    # Fit the regime threshold only on observations available before this row.
    threshold = result["volatility_20d"].expanding(min_periods=lookback).quantile(0.75).shift(1)
    result["volatility_actual"] = result["volatility_20d"] > threshold

    # Trend regime (SMA crossover)
    result["sma_20"] = result["close"].rolling(20).mean()
    # Python xét len(result) >= 50 rồi chỉ tính nhánh được chọn để gán cho result['sma_50'].
    result["sma_50"] = result["close"].rolling(50).mean() if len(result) >= 50 else result["close"].rolling(len(result)).mean()
    result["trend_bull"] = result["close"] > result["sma_20"]
    result["trend_strong"] = (result["close"] > result["sma_20"]) & (result["sma_20"] > result["sma_50"])

    # Volume regime
    result["volume_ma20"] = result["volume"].rolling(lookback).mean()
    result["volume_spike"] = result["volume"] > result["volume_ma20"] * 1.5

    # Regime combination
    result["regime"] = "neutral"
    result.loc[result["trend_strong"] & ~result["volatility_actual"], "regime"] = "bull_low_vol"
    result.loc[result["trend_strong"] & result["volatility_actual"], "regime"] = "bull_high_vol"
    result.loc[~result["trend_bull"] & ~result["volatility_actual"], "regime"] = "bear_low_vol"
    result.loc[~result["trend_bull"] & result["volatility_actual"], "regime"] = "bear_high_vol"

    # Encode regime as numeric
    regime_map = {
        "bull_low_vol": 1,
        "bull_high_vol": 2,
        "neutral": 0,
        "bear_low_vol": -1,
        "bear_high_vol": -2,
    }
    result["regime_numeric"] = result["regime"].map(regime_map)

    return result


# Tính mối tương quan theo cửa sổ để đo mức độ đồng biến.
def add_correlation_features(df: pd.DataFrame, index_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Add correlation features with market index.

    This helps ML models understand beta and correlation dynamics.
    """
    if df.empty:
        return df

    result = df.copy()

    # If index data provided, compute beta and correlation
    if index_df is not None and not index_df.empty:
        # Merge on timestamp
        merged = result.merge(
            index_df[["timestamp", "close", "returns"]].rename(columns={
                "close": "index_close",
                "returns": "index_returns"
            }),
            on="timestamp",
            how="left"
        )

        if "index_returns" in merged.columns:
            result["market_returns"] = merged["index_returns"].values
            result["index_close"] = merged["index_close"].values

            # Rolling correlation
            result["correlation_20d"] = merged["returns"].rolling(20).corr(merged["index_returns"])

            # Beta
            var_market = merged["index_returns"].rolling(20).var()
            cov = merged["returns"].rolling(20).cov(merged["index_returns"])
            result["beta_20d"] = cov / var_market

    return result


# Lớp MacroFeatureBuilder gom các thao tác như build, is_cache_valid vào cùng một kiểu đối tượng.
class MacroFeatureBuilder:
    """Builder class for macro features with caching."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self._macro_cache, self._macro_timestamp.
    def __init__(self):
        self._macro_cache: dict | None = None
        self._macro_timestamp: pd.Timestamp | None = None

    # Điều phối các bước ghép dữ liệu thị trường và vĩ mô vào bảng đặc trưng.
    def build(self, df: pd.DataFrame, macro_provider=None, force_refresh: bool = False) -> pd.DataFrame:
        """Build all macro features."""
        if df.empty:
            return df

        result = df.copy()

        # Fetch macro data if needed
        if macro_provider is not None and (self._macro_cache is None or force_refresh):
            try:
                self._macro_cache = macro_provider.get_macro_summary()
                self._macro_timestamp = pd.Timestamp.now(tz="UTC")
            except Exception:
                pass

        # Add macro features
        result = add_macro_features(result, self._macro_cache)

        # Add market regime
        result = add_market_regime_features(result)

        return result

    # Trả về đúng hoặc sai theo phép so sánh age < pd.Timedelta(minutes=max_age_minutes).
    def is_cache_valid(self, max_age_minutes: int = 60) -> bool:
        """Check if macro cache is still valid."""
        if self._macro_timestamp is None:
            return False
        age = pd.Timestamp.now(tz="UTC") - self._macro_timestamp
        return age < pd.Timedelta(minutes=max_age_minutes)
