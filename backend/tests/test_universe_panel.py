import pandas as pd
import pytest

from app.features.universe_panel import market_features, symbol_features


# Bài kiểm thử yêu cầu latest.loc['AAPL', 'return_1'] bằng pytest.approx(124 / 123 - 1).
def test_late_bar_cannot_contribute_to_breadth_or_next_return():
    dates = pd.date_range("2026-11-02", periods=25, freq="B", tz="UTC")
    observed = pd.Timestamp("2026-12-15", tz="UTC")
    # Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
    def history(symbol, direction):
        close = pd.Series(100.0 + direction * pd.RangeIndex(25))
        return pd.DataFrame({"symbol": symbol, "timestamp": dates, "open": close,
                             "high": close + 1, "low": close - 1, "close": close,
                             "volume": 100, "source": "yahoo_http",
                             "ingestion_time": dates + pd.Timedelta(hours=23)})
    aapl = history("AAPL", 1)
    msft = history("MSFT", -1)
    msft.loc[23, "ingestion_time"] = observed + pd.Timedelta(hours=1)
    frames = [symbol_features(s, g, observed) for s, g in (("AAPL", aapl), ("MSFT", msft))]
    panel = market_features(pd.concat(frames, ignore_index=True))
    latest = panel.loc[panel.session.eq(dates[-1].date())].set_index("symbol")
    assert pd.isna(latest.loc["MSFT", "return_1"])
    assert latest.loc["AAPL", "advance_share"] == 1
    assert latest.loc["AAPL", "market_count"] == 1
    assert latest.loc["AAPL", "return_1"] == pytest.approx(124 / 123 - 1)

