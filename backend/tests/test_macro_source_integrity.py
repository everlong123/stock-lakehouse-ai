"""Macro outages must never turn into current economic observations."""
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest

from app.data_sources.macro_provider import MacroDataProvider


@pytest.mark.parametrize("method", ["get_interest_rates", "get_cpi"])
@pytest.mark.parametrize("failure", ["network", "http", "unparseable"])
def test_macro_missing_source_returns_no_observations(method, failure):
    provider = MacroDataProvider()
    provider.session = Mock()
    if failure == "network":
        provider.session.get.side_effect = RuntimeError("offline")
    else:
        provider.session.get.return_value = SimpleNamespace(
            status_code=503 if failure == "http" else 200,
            text="<html>No data table</html>",
        )
    assert getattr(provider, method)().empty


@pytest.mark.parametrize("method,html,column,value", [
    ("get_interest_rates", "<table><tr><td>OMO</td><td>4.5</td></tr></table>", "rate_value", .045),
    ("get_cpi", "<table><tr><td>2026-11</td><td>112</td></tr></table>", "value", 112),
])
def test_macro_preserves_observations_from_source(method, html, column, value):
    provider = MacroDataProvider()
    provider.session = Mock()
    provider.session.get.return_value = SimpleNamespace(status_code=200, text=html)
    frame = getattr(provider, method)()
    assert len(frame) == 1
    assert frame.iloc[0][column] == pytest.approx(value)
    assert frame.iloc[0]["source"] == provider.source_name


@pytest.mark.parametrize("endpoint,method", [
    ("get_interest_rates", "get_interest_rates"), ("get_cpi", "get_cpi"),
])
@pytest.mark.parametrize("available", [False, True])
def test_macro_api_marks_missing_observations(monkeypatch, endpoint, method, available):
    from app.api.v1.endpoints import data

    frame = pd.DataFrame([{"value": 112}]) if available else pd.DataFrame()
    provider = SimpleNamespace(**{method: lambda: frame})
    monkeypatch.setattr(data, "get_ingestion_service", lambda: SimpleNamespace(macro_provider=provider))
    result = getattr(data, endpoint)()["data"]
    assert result["available"] is available
    assert result["reason"] == (None if available else "source_unavailable")
    assert result["count"] == len(frame)
    assert result["data"] == frame.to_dict("records")
