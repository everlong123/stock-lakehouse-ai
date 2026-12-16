"""Regression tests for the fundamentals pipeline (21/11/2026).

These tests cover four bugs that were found while auditing the lakehouse:

1. The provider called Yahoo's ``quoteSummary`` endpoint, which now answers
   HTTP 401 "Invalid Crumb". Every metric came back ``None``.
2. The three financial statements were read out of the ``v8/finance/chart``
   response, which no longer carries statement data - they were always empty.
3. A missing metric became ``NaN`` in the frame, and FastAPI answered HTTP
   500 ("Out of range float values are not JSON compliant").
4. ``ingest_fundamental`` called a method that does not exist
   (``get_financial_summary``) and wrote to Bronze instead of the
   ``silver_fundamentals`` layer, so that layer stayed permanently empty.

The tests below use fakes, NOT live network calls, so they run offline.
"""

# Mô phỏng nguồn báo cáo để kiểm tra chuyển đổi dữ liệu, lưu Silver và đọc lại.
from __future__ import annotations

import json

import pandas as pd
import pytest

from app.data_sources.enhanced_fundamental_provider import EnhancedFundamentalProvider
from app.lakehouse.fundamentals_silver import FundamentalsSilverLayer


# ── Fakes ────────────────────────────────────────────────────────────────────


# Lớp _FakeTicker gom các thao tác như info, set_statement vào cùng một kiểu đối tượng.
class _FakeTicker:
    """A stand-in for ``yfinance.Ticker`` with a fixed set of metrics."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.symbol, self._info, self._statements.
    def __init__(self, symbol: str, info: dict | None = None) -> None:
        self.symbol = symbol
        # Python xét info is not None rồi chỉ tính nhánh được chọn để gán cho self._info.
        self._info = info if info is not None else {
            "marketCap": 4_978_144_444_416,
            "trailingPE": 38.883087,
            "priceToBook": 44.41333,
            "priceToSalesTrailing12Months": 10.396389,
            "pegRatio": 2.82,
            "enterpriseToEbitda": 29.25,
            "dividendYield": 0.31,
            "returnOnEquity": 1.42257,
            "returnOnAssets": 0.25868,
            "grossMargins": 0.48786,
            "operatingMargins": 0.33009997,
            "profitMargins": 0.27604,
            "revenueGrowth": 0.117,
            "earningsGrowth": 0.141,
            "debtToEquity": 84.286,
            "currentRatio": 1.023,
            "quickRatio": 0.827,
            "trailingEps": 8.81,
            "bookValue": 7.713,
            "dividendRate": 1.08,
        }
        self._statements: dict[str, pd.DataFrame] = {}

    # Lấy giá trị self._info làm kết quả.
    @property
    def info(self) -> dict:
        return self._info

    # Khi gọi set_statement, giá trị truyền vào được gắn với attribute, frame theo chữ ký hàm.
    def set_statement(self, attribute: str, frame: pd.DataFrame) -> None:
        self._statements[attribute] = frame

    # Ở nhánh có return, lấy phần name từ self._statements làm kết quả.
    def __getattr__(self, name: str):
        if name in self._statements:
            return self._statements[name]
        raise AttributeError(name)


# Biến seen giữ kết quả được chuyển về nơi gọi.
def _install_fake_yfinance(monkeypatch: pytest.MonkeyPatch, ticker: _FakeTicker) -> list[str]:
    """Make ``import yfinance`` return a fake module. Records the tickers used."""
    import sys
    import types

    seen: list[str] = []

    # Lớp _FakeModule kế thừa hành vi từ types.ModuleType.
    class _FakeModule(types.ModuleType):
        pass

    # Lớp _Ticker gom các thao tác như info vào cùng một kiểu đối tượng.
    class _Ticker:  # noqa: D106 - a stand-in for yfinance.Ticker
        # Ghi lại mã vừa được yêu cầu rồi giữ đối tượng thử nghiệm để trả dữ liệu cho mã đó.
        def __init__(self, symbol: str) -> None:
            seen.append(symbol)
            self._inner = ticker

        # Lấy giá trị self._inner.info làm kết quả.
        @property
        def info(self) -> dict:
            return self._inner.info

        # Chuyển kết quả của getattr về nơi gọi hàm.
        def __getattr__(self, name: str):
            return getattr(self._inner, name)

    module = _FakeModule("yfinance")
    module.Ticker = _Ticker  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "yfinance", module)
    return seen


# Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
def _statement_frame() -> pd.DataFrame:
    """The OUTPUT frame shape produced by the provider."""
    return pd.DataFrame(
        {
            "symbol": ["AAPL", "AAPL"],
            "period": ["2026-09-30", "2026-06-30"],
            "timestamp": [
                pd.Timestamp("2026-09-30", tz="UTC"),
                pd.Timestamp("2026-06-30", tz="UTC"),
            ],
            "total_revenue": [114_477_000_000.0, 109_417_000_000.0],
            # One missing value on purpose: this is what produced the NaN.
            "gross_profit": [54_820_000_000.0, None],
        }
    )


# Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
def _yf_statement_frame() -> pd.DataFrame:
    """The INPUT frame shape of a ``yfinance`` statement table.

    A yfinance statement is indexed by METRIC NAME, with one column per
    fiscal period. The provider maps those row names onto its own columns.
    """
    periods = [
        pd.Timestamp("2026-09-30"),
        pd.Timestamp("2026-06-30"),
    ]
    return pd.DataFrame(
        {
            periods[0]: [114_477_000_000.0, 54_820_000_000.0],
            periods[1]: [109_417_000_000.0, float("nan")],
        },
        index=["Total Revenue", "Gross Profit"],
    )


# ── Test 1: the provider must not depend on the dead HTTP endpoint ──────────


# Bài kiểm thử yêu cầu len(non_null) lớn hơn hoặc bằng 20.
def test_metrics_come_from_yfinance_not_the_dead_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """The metrics must carry real numbers instead of a payload of nulls."""
    ticker = _FakeTicker("AAPL")
    _install_fake_yfinance(monkeypatch, ticker)

    provider = EnhancedFundamentalProvider()
    payload = provider.metrics_to_dict(provider.get_comprehensive_metrics("AAPL"))

    assert payload["market_cap"] == 4_978_144_444_416
    assert payload["pe_ratio"] == 38.883087
    assert payload["roe"] == 1.42257
    # Only symbol and timestamp are metadata - everything else must be a number.
    # Trong biểu thức tạo non_null, (key, value) lần lượt nhận từng phần tử của payload.items(). Phần if
    # giữ lại các phần tử thỏa điều kiện.
    non_null = {
        key: value
        for key, value in payload.items()
        if value is not None and key not in ("symbol", "timestamp")
    }
    assert len(non_null) >= 20


# Bài kiểm thử yêu cầu 'VCB' nằm ngoài GLOBAL_SYMBOLS.
def test_vietnamese_ticker_gets_the_yahoo_suffix(monkeypatch: pytest.MonkeyPatch) -> None:
    """A bare Vietnamese ticker must be looked up as ``VCB.VN``.

    Four tickers (FRT, NET, DBC, HDB) exist in BOTH universes with different
    companies, so the guard on GLOBAL_SYMBOLS is load-bearing.
    """
    from app.core.constants import GLOBAL_SYMBOLS, VN_SYMBOLS

    ticker = _FakeTicker("VCB.VN")
    seen = _install_fake_yfinance(monkeypatch, ticker)

    provider = EnhancedFundamentalProvider()
    provider.get_comprehensive_metrics("VCB")

    assert seen == ["VCB.VN"]
    assert "VCB" in VN_SYMBOLS
    assert "VCB" not in GLOBAL_SYMBOLS


# ── Test 2: the statements must not be empty ───────────────────────────────


# Bài kiểm thử yêu cầu frame['source'].iloc[0] bằng 'fundamental_enhanced'.
def test_statements_return_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    """The income/balance/cashflow frames must carry the statement rows."""
    ticker = _FakeTicker("AAPL")
    for attribute in ("quarterly_income_stmt", "quarterly_balance_sheet", "quarterly_cashflow"):
        ticker.set_statement(attribute, _yf_statement_frame())
    _install_fake_yfinance(monkeypatch, ticker)

    provider = EnhancedFundamentalProvider()
    for fetch in (provider.get_income_statement, provider.get_balance_sheet, provider.get_cash_flow):
        frame = fetch("AAPL")
        assert len(frame) == 2
        assert frame["symbol"].iloc[0] == "AAPL"
        assert frame["source"].iloc[0] == "fundamental_enhanced"


# ── Test 3: NaN must never reach the JSON encoder ──────────────────────────


# Bài kiểm thử yêu cầu missing trỏ đến đúng đối tượng None.
def test_statement_frame_is_json_serialisable(monkeypatch: pytest.MonkeyPatch) -> None:
    """A missing metric must be ``None``, not ``NaN``.

    ``NaN`` made FastAPI answer HTTP 500 with "Out of range float values are
    not JSON compliant", hiding every metric that WAS available.
    """
    ticker = _FakeTicker("AAPL")
    ticker.set_statement("quarterly_income_stmt", _yf_statement_frame())
    _install_fake_yfinance(monkeypatch, ticker)

    provider = EnhancedFundamentalProvider()
    frame = provider.get_income_statement("AAPL")
    records = frame.to_dict("records")

    # This must not raise - it used to.
    json.dumps(records, default=str)

    missing = records[1]["gross_profit"]
    assert missing is None, f"expected None for the missing metric, got {missing!r}"


# Bài kiểm thử yêu cầu payload['current_ratio'] trỏ đến đúng đối tượng None.
def test_metrics_payload_has_no_nan(monkeypatch: pytest.MonkeyPatch) -> None:
    """A NaN inside the metrics dict must be normalised to ``None``."""
    ticker = _FakeTicker("AAPL")
    # The provider reads the yfinance field names, not the output names.
    ticker.info["returnOnEquity"] = float("nan")
    ticker.info["currentRatio"] = float("inf")
    _install_fake_yfinance(monkeypatch, ticker)

    provider = EnhancedFundamentalProvider()
    payload = provider.metrics_to_dict(provider.get_comprehensive_metrics("AAPL"))

    json.dumps(payload)
    assert payload["roe"] is None
    assert payload["current_ratio"] is None


# ── Test 4: the Silver layer must be readable back ─────────────────────────


# Lớp _MemoryStorage gom các thao tác như write_parquet, read_prefix, exists vào cùng một kiểu đối tượng.
class _MemoryStorage:
    """A tiny in-memory storage backend with the same contract as MinIO."""

    backend_name = "memory"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.objects.
    def __init__(self) -> None:
        self.objects: dict[str, pd.DataFrame] = {}

    # Mô phỏng thao tác ghi bằng cách lưu một bản sao của bảng theo đường dẫn trong bộ nhớ.
    def write_parquet(self, layer: str, relative_path: str, frame: pd.DataFrame) -> str:
        self.objects[f"{layer}/{relative_path}"] = frame.copy()
        return f"{layer}/{relative_path}"

    # Chuyển kết quả của pd.concat về nơi gọi hàm.
    def read_prefix(self, layer: str, prefix: str) -> pd.DataFrame:
        frames = [
            frame
            for key, frame in self.objects.items()
            if key.startswith(f"{layer}/{prefix}") and key.endswith(".parquet")
        ]
        if not frames:
            return pd.DataFrame()
        return pd.concat(frames, ignore_index=True)

    # Trả về đúng hoặc sai theo phép so sánh f'{layer}/{relative_path}' in self.objects.
    def exists(self, layer: str, relative_path: str) -> bool:
        return f"{layer}/{relative_path}" in self.objects

    # Chuyển kết quả của copy về nơi gọi hàm.
    def read_parquet(self, layer: str, relative_path: str) -> pd.DataFrame:
        return self.objects[f"{layer}/{relative_path}"].copy()


# Bài kiểm thử yêu cầu history['pe_ratio'].iloc[0] bằng 38.883087.
def test_silver_layer_round_trips_the_metrics() -> None:
    """What the layer writes must be readable back by ``read_history``.

    The old code wrote the object under the bare key ``symbol=AAPL``. Because
    ``read_prefix`` only collects keys ending in ``.parquet``, the layer could
    be written but never read.
    """
    storage = _MemoryStorage()
    layer = FundamentalsSilverLayer(storage=storage)

    payload = {
        "symbol": "AAPL",
        "market_cap": 4_978_144_444_416,
        "pe_ratio": 38.883087,
    }
    metadata = layer.append_metrics(payload, lineage={"source": "fundamental_enhanced"})
    assert metadata["records_written"] == 1

    history = layer.read_history("AAPL", years=10, dataset=FundamentalsSilverLayer.METRICS_DIR)
    assert len(history) == 1
    assert history["market_cap"].iloc[0] == 4_978_144_444_416
    assert history["pe_ratio"].iloc[0] == 38.883087


# Bài kiểm thử yêu cầu 'market_cap' nằm ngoài income.columns.
def test_silver_layer_keeps_each_dataset_separate() -> None:
    """The metrics and the statements have different schemas - they must not mix."""
    storage = _MemoryStorage()
    layer = FundamentalsSilverLayer(storage=storage)

    layer.append_metrics({"symbol": "AAPL", "market_cap": 1.0})
    layer.append(
        _statement_frame(),
        dataset=FundamentalsSilverLayer.INCOME_DIR,
    )

    metrics = layer.read_history("AAPL", years=10, dataset=FundamentalsSilverLayer.METRICS_DIR)
    income = layer.read_history("AAPL", years=10, dataset=FundamentalsSilverLayer.INCOME_DIR)

    assert len(metrics) == 1
    assert "market_cap" in metrics.columns
    assert len(income) == 2
    assert "total_revenue" in income.columns
    assert "market_cap" not in income.columns


# assert yêu cầu điều kiện not any((key.startswith('bronze/') for key in storage.objects)) đúng để phép
# kiểm tra này đạt.
def test_ingest_fundamental_writes_into_the_silver_layer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``ingest_fundamental`` must reach the provider and the Silver layer.

    The old implementation called ``get_financial_summary`` - a method that
    does not exist - so every symbol failed and the layer stayed empty.
    """
    from app.services.data_ingestion_service import DataIngestionService

    ticker = _FakeTicker("AAPL")
    for attribute in ("quarterly_income_stmt", "quarterly_balance_sheet", "quarterly_cashflow"):
        ticker.set_statement(attribute, _yf_statement_frame())
    _install_fake_yfinance(monkeypatch, ticker)

    storage = _MemoryStorage()
    service = DataIngestionService()
    service.fundamentals_silver = FundamentalsSilverLayer(storage=storage)

    results = service.ingest_fundamental(["AAPL"])

    assert results["AAPL"]["status"] == "success"
    assert results["AAPL"]["written"]["metrics"] == 1
    assert results["AAPL"]["written"]["income"] == 2

    # The Bronze layer must NOT receive fundamentals.
    assert not any(key.startswith("bronze/") for key in storage.objects)
    assert any(key.startswith("silver_fundamentals/metrics/") for key in storage.objects)
