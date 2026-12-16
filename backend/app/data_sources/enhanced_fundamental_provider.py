"""Enhanced Fundamental data provider - comprehensive financial metrics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import math

import pandas as pd
import requests
from bs4 import BeautifulSoup

from app.core.logging_config import get_logger

logger = get_logger(__name__)


# Gom các chỉ số doanh nghiệp về cùng cấu trúc để xử lý kết quả từ nhiều nguồn.
@dataclass
class FinancialMetrics:
    """Comprehensive financial metrics for a company."""
    symbol: str
    timestamp: datetime

    # Valuation
    market_cap: float | None
    pe_ratio: float | None
    pb_ratio: float | None
    ps_ratio: float | None
    peg_ratio: float | None
    ev_ebitda: float | None
    dividend_yield: float | None

    # Profitability
    roe: float | None  # Return on Equity
    roa: float | None  # Return on Assets
    roic: float | None  # Return on Invested Capital
    gross_margin: float | None
    operating_margin: float | None
    net_margin: float | None

    # Growth
    revenue_growth_yoy: float | None
    profit_growth_yoy: float | None
    eps_growth_yoy: float | None

    # Financial Health
    debt_equity: float | None
    current_ratio: float | None
    quick_ratio: float | None

    # Per Share
    eps: float | None  # Earnings per share
    bvps: float | None  # Book value per share
    dps: float | None  # Dividend per share


# Lớp EnhancedFundamentalProvider gom các thao tác như get_comprehensive_metrics, get_income_statement,
# get_balance_sheet vào cùng một kiểu đối tượng.
class EnhancedFundamentalProvider:
    """Enhanced fundamental data provider with comprehensive financial metrics."""

    source_name = "fundamental_enhanced"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.session.
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/html",
        })

    # Điều phối nguồn lấy chỉ số tài chính theo mã.
    def get_comprehensive_metrics(self, symbol: str) -> FinancialMetrics:
        """
        Get comprehensive financial metrics for a symbol.

        Returns FinancialMetrics dataclass with all key metrics.
        """
        symbol = symbol.upper()

        # Try Yahoo Finance first (works for US stocks)
        metrics = self._fetch_yahoo_finance_metrics(symbol)

        # Fallback to VietStock for VN stocks
        if metrics is None:
            metrics = self._fetch_vietstock_metrics(symbol)

        if metrics is None:
            metrics = FinancialMetrics(
                symbol=symbol,
                timestamp=datetime.now(timezone.utc),
                market_cap=None, pe_ratio=None, pb_ratio=None, ps_ratio=None,
                peg_ratio=None, ev_ebitda=None, dividend_yield=None,
                roe=None, roa=None, roic=None, gross_margin=None,
                operating_margin=None, net_margin=None,
                revenue_growth_yoy=None, profit_growth_yoy=None, eps_growth_yoy=None,
                debt_equity=None, current_ratio=None, quick_ratio=None,
                eps=None, bvps=None, dps=None,
            )

        return metrics

    # Ở nhánh có return, biến metrics giữ kết quả được chuyển về nơi gọi.
    def _fetch_vietstock_metrics(self, symbol: str) -> FinancialMetrics | None:
        """Fetch from VietStock."""
        try:
            # Financial ratios page
            url = f"https://finance.vietstock.vn/{symbol}/financial-ratio"

            response = self.session.get(url, timeout=15)

            if response.status_code != 200:
                return None

            soup = BeautifulSoup(response.text, "html.parser")

            # Parse valuation ratios
            metrics = FinancialMetrics(
                symbol=symbol,
                timestamp=datetime.now(timezone.utc),
                market_cap=self._find_metric(soup, "thanh khoản", "vốn hóa"),
                pe_ratio=self._find_metric(soup, "hệ số", "P/E"),
                pb_ratio=self._find_metric(soup, "hệ số", "P/B"),
                ps_ratio=self._find_metric(soup, "hệ số", "P/S"),
                peg_ratio=self._find_metric(soup, "hệ số", "PEG"),
                ev_ebitda=self._find_metric(soup, "hệ số", "EV/EBITDA"),
                dividend_yield=self._find_metric(soup, "cổ tức", "cổ tức"),
                roe=self._find_metric(soup, "hiệu quả", "ROE"),
                roa=self._find_metric(soup, "hiệu quả", "ROA"),
                roic=None,
                gross_margin=self._find_metric(soup, "biên", "lợi nhuận gộp"),
                operating_margin=self._find_metric(soup, "biên", "hoạt động"),
                net_margin=self._find_metric(soup, "biên", "lợi nhuận ròng"),
                revenue_growth_yoy=self._find_metric(soup, "tăng trưởng", "doanh thu"),
                profit_growth_yoy=self._find_metric(soup, "tăng trưởng", "lợi nhuận"),
                eps_growth_yoy=None,
                debt_equity=self._find_metric(soup, "cơ cấu", "nợ/vốn"),
                current_ratio=self._find_metric(soup, "thanh khoản", "hiện tại"),
                quick_ratio=self._find_metric(soup, "thanh khoản", "nhanh"),
                eps=self._find_metric(soup, "cổ phiếu", "EPS"),
                bvps=self._find_metric(soup, "cổ phiếu", "BVPS"),
                dps=None,
            )

            return metrics

        except Exception as exc:
            logger.debug(f"VietStock fetch failed for {symbol}: {exc}")
            return None

    # Chuyển kết quả của self._fetch_yahoo_http_metrics về nơi gọi hàm.
    def _fetch_yahoo_finance_metrics(self, symbol: str) -> FinancialMetrics | None:
        """Fetch from Yahoo Finance summary.

        WHY yfinance IS THE PRIMARY PATH (đo ngày 21/11/2026)
        ------------------------------------------------------
        This used to call the `quoteSummary` endpoint directly. Yahoo now
        answers that endpoint with:

            HTTP 401 {"finance":{"error":{"code":"Unauthorized",
                                         "description":"Invalid Crumb"}}}

        It needs a session cookie + crumb pair, and Yahoo started rejecting
        plain requests on 21/11/2026. The symptom was silent and bad: every
        fundamental metric came back `None` and the API answered HTTP 200
        with a payload full of nulls - a "real-looking" empty result.

        `yfinance` negotiates that cookie/crumb handshake for us, and
        `Ticker.info` carries every field this dataclass needs. It is
        therefore tried FIRST. The raw HTTP call is kept as a fallback for
        the case where yfinance is not installed.
        """
        metrics = self._fetch_yfinance_metrics(symbol)
        if metrics is not None:
            return metrics
        return self._fetch_yahoo_http_metrics(symbol)

    # Ở nhánh có return, chuyển kết quả của FinancialMetrics về nơi gọi hàm.
    def _fetch_yfinance_metrics(self, symbol: str) -> FinancialMetrics | None:
        """Fetch metrics via the `yfinance` package (cookie/crumb aware)."""
        try:
            import yfinance as yf

            ticker = yf.Ticker(self._yfinance_ticker(symbol))
            info = ticker.info
            if not info:
                return None

            # Vòng for lấy lần lượt từng phần tử trong names và gán vào name để xử lý.
            def pick(*names: str) -> float | None:
                for name in names:
                    value = info.get(name)
                    if value is not None:
                        return value
                return None

            return FinancialMetrics(
                symbol=symbol,
                timestamp=datetime.now(timezone.utc),
                market_cap=pick("marketCap"),
                pe_ratio=pick("trailingPE"),
                pb_ratio=pick("priceToBook"),
                ps_ratio=pick("priceToSalesTrailing12Months"),
                peg_ratio=pick("pegRatio"),
                ev_ebitda=pick("enterpriseToEbitda"),
                dividend_yield=pick("dividendYield"),
                roe=pick("returnOnEquity"),
                roa=pick("returnOnAssets"),
                roic=pick("returnOnCapital"),
                gross_margin=pick("grossMargins"),
                operating_margin=pick("operatingMargins"),
                net_margin=pick("profitMargins"),
                revenue_growth_yoy=pick("revenueGrowth"),
                profit_growth_yoy=pick("earningsGrowth"),
                eps_growth_yoy=pick("earningsQuarterlyGrowth"),
                debt_equity=pick("debtToEquity"),
                current_ratio=pick("currentRatio"),
                quick_ratio=pick("quickRatio"),
                eps=pick("trailingEps"),
                bvps=pick("bookValue"),
                dps=pick("dividendRate"),
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"yfinance fundamentals fetch failed for {symbol}: {exc}")
            return None

    # Chuyển kết quả của yahoo_ticker về nơi gọi hàm.
    @staticmethod
    def _yfinance_ticker(symbol: str) -> str:
        from app.core.constants import yahoo_ticker

        return yahoo_ticker(symbol)

    # Ở nhánh có return, chuyển kết quả của FinancialMetrics về nơi gọi hàm.
    def _fetch_yahoo_http_metrics(self, symbol: str) -> FinancialMetrics | None:
        """Fetch from the raw Yahoo quoteSummary endpoint (fallback path)."""
        try:
            url = f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{self._yfinance_ticker(symbol)}"
            params = {"modules": "summaryDetail,defaultKeyStatistics,financialData,assetProfile"}

            response = self.session.get(url, params=params, timeout=15)

            if response.status_code != 200:
                return None

            data = response.json()
            # Tra 'result' trong data.get('quoteSummary', {}). Nếu thiếu khóa, result nhận [{}].
            result = data.get("quoteSummary", {}).get("result", [{}])

            if not result:
                return None

            # Tra 'summaryDetail' trong result[0]. Nếu thiếu khóa, summary nhận {}.
            summary = result[0].get("summaryDetail", {})
            key_stats = result[0].get("defaultKeyStatistics", {})
            financial = result[0].get("financialData", {})

            return FinancialMetrics(
                symbol=symbol,
                timestamp=datetime.now(timezone.utc),
                market_cap=summary.get("marketCap", {}).get("raw"),
                pe_ratio=summary.get("trailingPE", {}).get("raw"),
                pb_ratio=key_stats.get("priceBook", {}).get("raw"),
                ps_ratio=summary.get("priceToSalesTrailing12Months", {}).get("raw"),
                peg_ratio=key_stats.get("pegRatio", {}).get("raw"),
                ev_ebitda=financial.get("enterpriseToEbitda", {}).get("raw"),
                dividend_yield=summary.get("dividendYield", {}).get("raw"),
                roe=financial.get("returnOnEquity", {}).get("raw"),
                roa=financial.get("returnOnAssets", {}).get("raw"),
                roic=None,
                gross_margin=financial.get("grossMargins", {}).get("raw"),
                operating_margin=financial.get("operatingMargins", {}).get("raw"),
                net_margin=financial.get("netMargins", {}).get("raw"),
                revenue_growth_yoy=financial.get("revenueGrowth", {}).get("raw"),
                profit_growth_yoy=financial.get("profitGrowth", {}).get("raw"),
                eps_growth_yoy=key_stats.get("earningsQuarterlyGrowth", {}).get("raw"),
                debt_equity=financial.get("debtToEquity", {}).get("raw"),
                current_ratio=financial.get("currentRatio", {}).get("raw"),
                quick_ratio=financial.get("quickRatio", {}).get("raw"),
                eps=key_stats.get("trailingEps", {}).get("raw"),
                bvps=key_stats.get("bookValue", {}).get("raw"),
                dps=key_stats.get("dividendRate", {}).get("raw"),
            )

        except Exception as exc:
            logger.debug(f"Yahoo Finance fetch failed for {symbol}: {exc}")
            return None

    # Chuyển kết quả của self._statement_frame về nơi gọi hàm.
    def get_income_statement(self, symbol: str, years: int = 4) -> pd.DataFrame:
        """Get historical income statement data.

        WHY yfinance INSTEAD OF THE CHART ENDPOINT (đo ngày 21/11/2026)
        -----------------------------------------------------------------
        The old implementation read `incomeStatementHistory` out of the
        `v8/finance/chart` response. That block no longer exists in the
        chart payload - the endpoint returns prices, not statements - so
        the result was silently an empty frame.

        `yfinance` exposes the statements directly and normalises the row
        labels, which is what this mapping below relies on.
        """
        return self._statement_frame(
            symbol,
            yf_attribute="quarterly_income_stmt",
            columns={
                "total_revenue": "Total Revenue",
                "gross_profit": "Gross Profit",
                "operating_income": "Operating Income",
                "net_income": "Net Income",
                "ebit": "EBIT",
                "eps": "Diluted EPS",
            },
            years=years,
            failure_label="Income statement",
        )

    # Chuyển kết quả của self._statement_frame về nơi gọi hàm.
    def get_balance_sheet(self, symbol: str, years: int = 4) -> pd.DataFrame:
        """Get historical balance sheet data."""
        return self._statement_frame(
            symbol,
            yf_attribute="quarterly_balance_sheet",
            columns={
                "total_assets": "Total Assets",
                "total_liabilities": "Total Liabilities Net Minority Interest",
                "total_equity": "Stockholders Equity",
                "cash": "Cash And Cash Equivalents",
                "short_term_debt": "Current Debt And Capital Lease Obligation",
                "long_term_debt": "Long Term Debt And Capital Lease Obligation",
            },
            years=years,
            failure_label="Balance sheet",
        )

    # Chuyển kết quả của self._statement_frame về nơi gọi hàm.
    def get_cash_flow(self, symbol: str, years: int = 4) -> pd.DataFrame:
        """Get historical cash flow data."""
        return self._statement_frame(
            symbol,
            yf_attribute="quarterly_cashflow",
            columns={
                "operating_cashflow": "Operating Cash Flow",
                "capital_expenditure": "Capital Expenditure",
                "free_cashflow": "Free Cash Flow",
                "dividends_paid": "Cash Dividends Paid",
                "share_repurchase": "Repurchase Of Capital Stock",
            },
            years=years,
            failure_label="Cash flow",
        )

    # Chuẩn hóa dữ liệu báo cáo tài chính thành bảng.
    def _statement_frame(
        self,
        symbol: str,
        *,
        yf_attribute: str,
        columns: dict[str, str],
        years: int,
        failure_label: str,
    ) -> pd.DataFrame:
        """Build a statement frame from a `yfinance` statement table.

        The output schema is unchanged from the previous implementation
        (``symbol``, ``period``, ``timestamp``, the mapped metric columns,
        ``source`` and ``ingestion_time``), so every consumer of this data
        keeps working.
        """
        records: list[dict[str, Any]] = []
        symbol = symbol.upper()

        try:
            import yfinance as yf

            table = getattr(yf.Ticker(self._yfinance_ticker(symbol)), yf_attribute)
            if table is None or table.empty:
                raise ValueError("statement table is empty")

            # The table is indexed by metric name, with one column per
            # period (most recent first). Take the newest ``years``
            # periods and emit one record per period.
            periods = list(table.columns)[:years]
            for column in periods:
                period_ts = pd.Timestamp(column)
                if period_ts.tzinfo is None:
                    period_ts = period_ts.tz_localize("UTC")
                else:
                    period_ts = period_ts.tz_convert("UTC")

                record: dict[str, Any] = {
                    "symbol": symbol,
                    "period": period_ts.strftime("%Y-%m-%d"),
                    "timestamp": period_ts.to_pydatetime(),
                }
                # items() lấy từng cặp khóa và giá trị của columns để gán vào (target, source_row).
                for target, source_row in columns.items():
                    record[target] = None
                    if source_row not in table.index:
                        continue
                    value = table.at[source_row, column]
                    try:
                        number = float(value)
                    except (TypeError, ValueError):
                        number = None
                    # NaN and the infinities are not valid JSON. Leaving them
                    # in the frame made FastAPI raise
                    # "ValueError: Out of range float values are not JSON
                    # compliant" and answer HTTP 500, instead of the honest
                    # "this metric is unknown for this period" (null).
                    if number is not None and (math.isnan(number) or math.isinf(number)):
                        number = None
                    record[target] = number
                records.append(record)

        except Exception as exc:  # noqa: BLE001
            logger.warning("%s fetch failed for %s: %s", failure_label, symbol, exc)

        frame = pd.DataFrame(records)
        if not frame.empty:
            frame["source"] = self.source_name
            frame["ingestion_time"] = pd.Timestamp.now(tz="UTC")
            # A float column that mixes real numbers and missing values is
            # stored as float64, and pandas turns the `None` back into NaN.
            # NaN is not valid JSON: FastAPI answered HTTP 500 with
            # "Out of range float values are not JSON compliant" whenever a
            # single metric was missing. Turning the frame into object dtype
            # and replacing the missing cells with None makes the API answer
            # "this metric is unknown for this period" instead.
            frame = frame.astype(object).where(frame.notnull(), None)

        return frame

    # Biến result giữ kết quả được chuyển về nơi gọi.
    def metrics_to_dict(self, metrics: FinancialMetrics) -> dict[str, Any]:
        """Convert FinancialMetrics to dictionary."""
        result = {
            "symbol": metrics.symbol,
            "timestamp": metrics.timestamp.isoformat(),
        }

        # Valuation
        result.update({
            "market_cap": metrics.market_cap,
            "pe_ratio": metrics.pe_ratio,
            "pb_ratio": metrics.pb_ratio,
            "ps_ratio": metrics.ps_ratio,
            "peg_ratio": metrics.peg_ratio,
            "ev_ebitda": metrics.ev_ebitda,
            "dividend_yield": metrics.dividend_yield,
        })

        # Profitability
        result.update({
            "roe": metrics.roe,
            "roa": metrics.roa,
            "roic": metrics.roic,
            "gross_margin": metrics.gross_margin,
            "operating_margin": metrics.operating_margin,
            "net_margin": metrics.net_margin,
        })

        # Growth
        result.update({
            "revenue_growth_yoy": metrics.revenue_growth_yoy,
            "profit_growth_yoy": metrics.profit_growth_yoy,
            "eps_growth_yoy": metrics.eps_growth_yoy,
        })

        # Financial Health
        result.update({
            "debt_equity": metrics.debt_equity,
            "current_ratio": metrics.current_ratio,
            "quick_ratio": metrics.quick_ratio,
        })

        # Per Share
        result.update({
            "eps": metrics.eps,
            "bvps": metrics.bvps,
            "dps": metrics.dps,
        })

        # NaN and the infinities are not valid JSON. A provider that returns
        # NaN for one metric would otherwise turn the whole response into
        # HTTP 500, hiding every metric that WAS available.
        # items() lấy từng cặp khóa và giá trị của result để gán vào (key, value).
        for key, value in result.items():
            if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                result[key] = None

        return result

    # Dò chỉ tiêu qua các tên trường có thể thay đổi giữa nguồn dữ liệu.
    def _find_metric(self, soup: BeautifulSoup, section: str, metric: str) -> float | None:
        """Find a metric value from parsed HTML."""
        # This is a simplified implementation
        # In production, you'd use more robust parsing
        try:
            tables = soup.find_all("table")
            for table in tables:
                rows = table.find_all("tr")
                for row in rows:
                    cells = row.find_all("td")
                    if len(cells) >= 2:
                        label = cells[0].get_text(strip=True).lower()
                        if metric.lower() in label:
                            return self._parse_number(cells[1].get_text(strip=True))
        except Exception:
            pass
        return None

    # Chuyển số ở định dạng của nguồn thành giá trị có thể tính toán.
    @staticmethod
    def _parse_number(value: str) -> float | None:
        """Parse number from string."""
        if not value:
            return None

        # Remove percentage sign and convert
        value = value.replace("%", "").replace(",", "").strip()

        try:
            return float(value)
        except ValueError:
            return None
