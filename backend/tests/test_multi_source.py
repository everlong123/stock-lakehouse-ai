import pytest
import pandas as pd
from unittest.mock import Mock

from app.core.config import settings
from app.core.exceptions import DataSourceError
from app.data_sources.factory import get_data_provider
from app.data_sources.multi_source import MultiSourceProvider


# Bài kiểm thử yêu cầu yahoo_ticker(symbol) bằng venue_symbol.
@pytest.mark.parametrize(("symbol", "venue_symbol"), [
    ("PXS", "PXS.VN"), ("HDB", "HDB.VN"), ("NSC", "NSC.VN"),
    ("CMG", "CMG.VN"), ("PLD", "PLD"),
    ("FRT", "FRT"), ("NET", "NET"), ("DBC", "DBC"),
])
def test_yahoo_uses_selected_listing(symbol, venue_symbol):
    from app.core.constants import yahoo_ticker
    assert yahoo_ticker(symbol) == venue_symbol


# Bài kiểm thử yêu cầu bar.source bằng 'yfinance_python_vn'.
def test_yfinance_vietnamese_midnight_preserves_session_date():
    from app.data_sources.yfinance_python_provider import YFinancePythonProvider
    provider = YFinancePythonProvider()
    client = Mock()
    provider._yf = client
    client.Ticker.return_value.history.return_value = pd.DataFrame(
        {"Close": [2100]}, index=pd.DatetimeIndex(["2026-12-11"], tz="Asia/Ho_Chi_Minh"))
    bar = provider.get_historical_data("PXS").iloc[0]
    client.Ticker.assert_called_once_with("PXS.VN")
    assert bar.timestamp == pd.Timestamp("2026-12-11 02:00Z")
    assert bar.source == "yfinance_python_vn"


# assert yêu cầu điều kiện provider.sources == ['yahoo_http', 'yfinance', 'web_scraper', 'ssi_vn'] đúng để
# phép kiểm tra này đạt.
def test_default_chain_skips_unconfigured_providers(monkeypatch):
    monkeypatch.setattr(settings, "finnhub_api_key", "")
    monkeypatch.setattr(settings, "alpha_vantage_api_key", "")

    provider = get_data_provider("multi_source")
    assert provider.sources == ["yahoo_http", "yfinance", "web_scraper", "ssi_vn"]

    with pytest.raises(DataSourceError, match="FINNHUB_API_KEY"):
        MultiSourceProvider(["finnhub"])


# Trong thân hàm có lời gọi monkeypatch.setattr(settings, 'alpha_vantage_api_key', 'test').
def test_default_chain_keeps_configured_provider_in_order(monkeypatch):
    monkeypatch.setattr(settings, "finnhub_api_key", "")
    monkeypatch.setattr(settings, "alpha_vantage_api_key", "test")

    assert MultiSourceProvider().sources == [
        "yahoo_http", "yfinance", "alpha_vantage", "web_scraper", "ssi_vn",
    ]
