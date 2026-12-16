"""Dropped tickers must not be reported as "please train first"."""

from app.core.constants import require_supported_symbol
from app.core.exceptions import NotFoundError
from app.forecasting.predictor import predict_symbol
from app.services.forecasting_service import ForecastingService
from app.services.next_session_forecast import build_next_session_forecast
import pytest


# Bài kiểm thử yêu cầu require_supported_symbol('aapl') bằng 'AAPL'.
def test_require_supported_symbol_accepts_aapl():
    assert require_supported_symbol("aapl") == "AAPL"


# Bài kiểm thử yêu cầu 'Please train the model first' nằm ngoài message.
@pytest.mark.parametrize("symbol", ["PSNL", "HAB", "AES", "NOTAREALXYZ"])
def test_dropped_ticker_is_not_universe(symbol):
    with pytest.raises(NotFoundError) as exc:
        require_supported_symbol(symbol)
    message = str(exc.value)
    assert "supported universe" in message
    assert "Please train the model first" not in message


# Bài kiểm thử yêu cầu 'Please train the model first' nằm ngoài message.
def test_predict_psnl_is_not_missing_model():
    with pytest.raises(NotFoundError) as exc:
        predict_symbol("PSNL", "lstm", 1)
    message = str(exc.value)
    assert "supported universe" in message
    assert "Please train the model first" not in message


# Bài kiểm thử yêu cầu 'supported universe' nằm trong str(exc.value).
def test_forecasting_service_predict_psnl():
    with pytest.raises(NotFoundError) as exc:
        ForecastingService().predict("PSNL", "lstm", 1)
    assert "supported universe" in str(exc.value)


# Bài kiểm thử yêu cầu 'supported universe' nằm trong str(exc.value).
def test_next_session_psnl():
    with pytest.raises(NotFoundError) as exc:
        build_next_session_forecast("PSNL")
    assert "supported universe" in str(exc.value)
