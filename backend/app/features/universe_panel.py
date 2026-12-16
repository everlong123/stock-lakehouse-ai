"""Daily, venue-local inputs for cross-sectional forecasting."""

import numpy as np
import pandas as pd

from app.lakehouse.market_hours import market_for_symbol
from app.services.forecast_scoring import settled_bars
from app.services.publication_quality import session_bars


# Đối chiếu các phiên trong Gold với thời điểm nhận. Gán giá trị thiếu cho phiên chưa đủ bằng chứng tại
# thời điểm as_of.
def confirmed_bars(symbol, gold, as_of):
    bars = session_bars(gold, symbol, "gold")
    receipts = settled_bars(gold, symbol, as_of)
    bars.loc[~bars.index.isin(receipts.index), :] = np.nan
    bars["received_at"] = receipts.get("ingestion_time", pd.Series(dtype="datetime64[ns, UTC]"))
    return bars


# Dùng các phiên đã xác nhận của một mã làm đầu vào để tính chỉ số.
def symbol_features(symbol, gold, as_of):
    return bar_features(symbol, confirmed_bars(symbol, gold, as_of))


# Tính chỉ số cho từng phiên. Chẳng hạn shift() lùi chuỗi một hàng để so giá mở cửa hôm nay với giá đóng
# cửa phiên trước.
def bar_features(symbol, bars):
    close = bars.close
    # shift() dịch các giá trị xuống một hàng để prior dùng dữ liệu của hàng trước.
    prior = close.shift()
    volume = bars.volume
    result = pd.DataFrame(index=bars.index)
    for horizon in (1, 5, 10, 20):
        result[f"return_{horizon}"] = close.pct_change(horizon, fill_method=None)
    result["close"] = close
    result["received_at"] = bars.get("received_at")
    result["high"] = bars.high
    result["low"] = bars.low
    result["gap"] = bars.open.div(prior) - 1
    result["drawdown_20"] = close.div(close.rolling(20).max()) - 1
    result["distance_high_20"] = close.div(bars.high.rolling(20).max()) - 1
    result["distance_low_20"] = close.div(bars.low.rolling(20).min()) - 1
    mean_volume = volume.shift().rolling(20).mean().replace(0, np.nan)
    result["relative_volume"] = volume.div(mean_volume)
    result["abnormal_volume"] = result.relative_volume.gt(2).where(result.relative_volume.notna())
    result["range_pct"] = (bars.high - bars.low).div(close)
    true_range = pd.concat([bars.high - bars.low, (bars.high - prior).abs(),
                            (bars.low - prior).abs()], axis=1).max(axis=1, skipna=False)
    result["atr_14_pct"] = true_range.rolling(14).mean().div(close)
    result["volatility_20"] = result.return_1.rolling(20).std()
    spread = (bars.high - bars.low).replace(0, np.nan)
    money_flow = ((2 * close - bars.high - bars.low) / spread).where(spread.notna(), 0) * volume
    result["chaikin_money_flow_20"] = money_flow.rolling(20).sum() / volume.rolling(20).sum().replace(0, np.nan)
    result["symbol"] = symbol
    result["market"] = market_for_symbol(symbol)
    result["session"] = result.index
    return result.reset_index(drop=True)


# Gom theo thị trường và phiên để tính mức sinh lời bình quân, sau đó so biến động của từng mã với thị
# trường của nó.
def market_features(panel):
    """Equal-weight returns and breadth among observed instruments in each venue."""
    data = panel.sort_values(["symbol", "session"]).copy()
    keys = ["market", "session"]
    returns = data.groupby(keys)["return_1"]
    data["market_return"] = returns.transform("mean")
    data["market_count"] = returns.transform("count")
    for column, flag in (("advance_share", data.return_1 > 0), ("decline_share", data.return_1 < 0)):
        data[column] = flag.where(data.return_1.notna()).groupby([data[k] for k in keys]).transform("mean")
    data["relative_return"] = data.return_1 - data.market_return
    data["beta_20"] = np.nan
    data["correlation_20"] = np.nan
    for _, group in data.groupby("symbol", sort=False):
        ret = group.return_1.rolling(20)
        market = group.market_return
        data.loc[group.index, "beta_20"] = ret.cov(market) / market.rolling(20).var().replace(0, np.nan)
        data.loc[group.index, "correlation_20"] = ret.corr(market)
    market_path = data[keys + ["market_return"]].drop_duplicates().sort_values(keys)
    history = market_path.groupby("market").market_return
    trend = history.transform(lambda x: x.rolling(20).mean())
    vol = history.transform(lambda x: x.rolling(20).std())
    recent_vol = history.transform(lambda x: x.rolling(5).std())
    market_path["market_regime"] = np.select(
        [recent_vol > 1.5 * vol, trend > vol / np.sqrt(20), trend < -vol / np.sqrt(20)],
        ["high_volatility", "up", "down"], default="sideways")
    market_path.loc[vol.isna(), "market_regime"] = None
    return data.merge(market_path[keys + ["market_regime"]], on=keys, validate="many_to_one").replace(
        [np.inf, -np.inf], np.nan)


# Ghép mã với thông tin ngành rồi tính mức thay đổi bình quân của các mã cùng ngành trong cùng phiên.
def sector_features(panel, profiles):
    """Use the sector membership observed by the snapshot cutoff."""
    columns = ["symbol", "sector", "industry", "observed_at", "source"]
    data = panel.merge(profiles[columns], on="symbol", how="left", validate="many_to_one")
    # groupby chia dữ liệu theo ['market', 'sector', 'session'] để các phép tính tiếp theo áp dụng riêng
    # cho từng nhóm.
    groups = data.groupby(["market", "sector", "session"])
    data["sector_count"] = groups.return_1.transform("count")
    data["sector_return"] = groups.return_1.transform("mean")
    data["sector_return_5"] = groups.return_5.transform("mean")
    data["sector_relative_return"] = data.return_1 - data.sector_return
    return data.rename(columns={"observed_at": "sector_observed_at", "source": "sector_source"})

