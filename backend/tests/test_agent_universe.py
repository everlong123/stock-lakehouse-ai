"""Prevent cross-instrument answers and historical estimates posing as forecasts."""

# Dùng nhiều mã dễ nhầm để kiểm tra Agent bám đúng mã của câu hỏi và trả đúng loại kết quả.
from datetime import timedelta

import pytest

from app.agent import agent
from app.agent.conversation import today_vn
from app.agent.tools import stock_tools
from app.core.constants import ALL_SYMBOLS


# Trong thân hàm có lời gọi monkeypatch.setattr(agent, 'stored_symbols', lambda: frozenset()).
@pytest.fixture(autouse=True)
def isolated_agent_catalog(monkeypatch):
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())


# assert yêu cầu điều kiện agent._extract_symbol(f'Giá {symbol.lower()} hôm nay', 'AAPL') == symbol đúng
# để phép kiểm tra này đạt.
@pytest.mark.parametrize("symbol", sorted(set(ALL_SYMBOLS)))
def test_every_configured_ticker_survives_question_extraction(symbol):
    assert agent._extract_symbol(f"Giá {symbol} hôm nay", "AAPL") == symbol
    assert agent._extract_symbol(f"Giá {symbol.lower()} hôm nay", "AAPL") == symbol
    assert agent._extract_symbol(f"Backtest MA Crossover {symbol}", "AAPL") == symbol


# assert yêu cầu điều kiện not agent._mentions_symbol(text, symbol) đúng để phép kiểm tra này đạt.
@pytest.mark.parametrize("text,symbol", [("BRK.B", "B"), ("BTC-USD", "BTC"), ("^GSPC", "GSPC")])
def test_ticker_fragments_do_not_name_another_instrument(text, symbol):
    assert not agent._mentions_symbol(text, symbol)


# Bài kiểm thử yêu cầu expected nằm trong result['assistant_message'].
@pytest.mark.parametrize("message", ["so sánh fpt và abbv", "FPT vs. ABBV?"])
def test_quote_comparison_keeps_both_symbols_and_units(monkeypatch, message):
    # Bài kiểm thử yêu cầu name bằng 'query_stock_data'.
    def quote(name, arguments):
        assert name == "query_stock_data"
        change = 0.02 if arguments["symbol"] == "FPT" else -0.0134
        return {"symbol": arguments["symbol"], "last_close": 100, "latest_session": today_vn().isoformat(), "volume": 50,
                "bars": 2, "change_pct": change}

    monkeypatch.setattr(agent, "execute_tool", quote)
    result = agent.StockAnalysisAgent().reply(message, "AAPL")
    assert [t["tool_arguments"]["symbol"] for t in result["tools"]] == ["FPT", "ABBV"]
    for expected in ["VND", "USD", "+2.00%", "-1.34%", "3.34 điểm phần trăm"]:
        assert expected in result["assistant_message"]


# Bài kiểm thử yêu cầu 'cao hơn' nằm ngoài result['assistant_message'].
def test_quote_comparison_preserves_partial_results(monkeypatch):
    # Kết quả là từ điển với các khóa như symbol, last_close, latest_session, volume.
    def quote(name, arguments):
        if arguments["symbol"] == "FPT":
            return {"error": "Thiếu dữ liệu"}
        return {"symbol": arguments["symbol"], "last_close": 200, "latest_session": today_vn().isoformat(),
                "volume": 300, "bars": 1, "change_pct": 0}

    monkeypatch.setattr(agent, "execute_tool", quote)
    result = agent.StockAnalysisAgent().reply("so sánh fpt và abbv", "AAPL")
    assert result["tools"][0]["error"]
    for expected in ["FPT", "Thiếu dữ liệu", "ABBV", "200.00 USD", "chưa đủ hai phiên"]:
        assert expected in result["assistant_message"]
    assert "cao hơn" not in result["assistant_message"]


# Bài kiểm thử yêu cầu 'unverified answer' nằm ngoài result['assistant_message'].
@pytest.mark.parametrize("question", ["cho tôi hỏi mật khẩu minio là gì", "mat khau MinIO",
                                      "What is MINIO_ROOT_PASSWORD?"])
def test_minio_login_question_returns_configuration_guidance(monkeypatch, question):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: {"content": "unverified answer"})
    result = instance.reply(question, "AAPL")
    assert result["tools"] == []
    assert "MINIO_ROOT_PASSWORD" in result["assistant_message"]
    assert "minioadmin" not in result["assistant_message"].lower()
    assert "unverified answer" not in result["assistant_message"]
    assert all("MinIO" in suggestion for suggestion in result["suggested_questions"])


# Bài kiểm thử yêu cầu '101.0000' nằm ngoài answer.
def test_forecast_tool_never_returns_history_when_future_is_blocked(monkeypatch):
    monkeypatch.setattr(stock_tools.ForecastingService, "predict", lambda *args: {
        "forecast_available": False,
        "forecast_reason": "Input data is 1 trading session behind.",
        "predictions": [{"timestamp": "2026-11-18", "actual": 100., "predicted": 101.}],
    })
    result = stock_tools.forecast_stock("FPT")
    assert result["latest_predicted"] is None
    assert result["target_timestamp"] is None
    assert result["forecast_available"] is False
    answer = agent._render_local_answer("Dự báo FPT", {"forecast_stock": result})
    assert result["forecast_reason"] in answer
    assert "101.0000" not in answer


# Bài kiểm thử yêu cầu 'nến' nằm trong result['reading_note'].
def test_forecast_tool_identifies_future_target_even_if_history_is_last(monkeypatch):
    monkeypatch.setattr(stock_tools.ForecastingService, "predict", lambda *args: {
        "forecast_available": True,
        "predictions": [
            {"timestamp": "2026-11-20", "actual": None, "predicted": 102.},
            {"timestamp": "2026-11-18", "actual": 100., "predicted": 101.},
        ],
    })
    result = stock_tools.forecast_stock("AAPL", horizon=1)
    assert result["latest_predicted"] == 102.
    assert result["target_timestamp"] == "2026-11-20"
    assert result["forecast_available"] is True
    assert result.get("reading_note")
    assert "nến" in result["reading_note"]


# Bài kiểm thử yêu cầu '3 cửa sổ' nằm trong result['assistant_message'].
def test_offline_walk_forward_runs_the_requested_validator(monkeypatch):
    calls = []

    # Kết quả là từ điển với các khóa như symbol, strategy, summary.
    def execute(name, arguments):
        calls.append((name, arguments))
        return {"symbol": arguments["symbol"], "strategy": arguments["strategy"], "summary": {"total_windows": 3}}

    monkeypatch.setattr(agent, "execute_tool", execute)
    result = agent.StockAnalysisAgent()._local_reply("Walk-forward RSI ^GSPC", "AAPL")
    assert calls == [("run_walk_forward", {"symbol": "^GSPC", "strategy": "rsi_strategy"})]
    assert "3 cửa sổ" in result["assistant_message"]


# Bài kiểm thử yêu cầu 'Total Return=' nằm ngoài result['assistant_message'].
def test_llm_empty_answer_does_not_turn_failed_backtest_into_zero_returns(monkeypatch):
    # AVB chỉ còn trong kho lịch sử. Phải kiểm tra đúng mã trước khi xét lỗi thiếu dữ liệu.
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset({"AVB"}))
    error = "Need at least 60 bars to backtest this strategy."
    responses = iter([
        {"tool_calls": [{"id": "bt", "name": "run_backtest", "arguments": '{"symbol":"AVB"}'}]},
        {"content": ""},
    ])
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "chat", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(agent, "execute_tool", lambda *args: {"error": error})
    result = instance._llm_reply("Backtest AVB", "AAPL")
    assert result["tools"][0]["tool_arguments"]["symbol"] == "AVB"
    assert result["tools"][0]["error"] == error
    assert error in result["assistant_message"]
    assert "Total Return=" not in result["assistant_message"]


# Bài kiểm thử yêu cầu len(symbols) bằng len(set(symbols)).
def test_default_refresh_includes_every_configured_instrument(monkeypatch):
    from app.services.auto_refresh import AutoRefreshService

    monkeypatch.delenv("AUTO_REFRESH_SYMBOLS", raising=False)
    symbols = AutoRefreshService()._symbols
    assert set(symbols) == set(ALL_SYMBOLS)
    assert len(symbols) == len(set(symbols))


# Bài kiểm thử yêu cầu 'symbol' nằm trong summary['parameters']['properties'].
def test_agent_universe_count_is_unique_configuration_not_data_coverage():
    from app.agent.tool_registry import openai_tools
    from app.agent.tools.system_tools import get_symbols_info

    info = get_symbols_info()
    assert info["total_symbols"] == len(set(ALL_SYMBOLS))
    assert "configured" in info["symbol_count_scope"]
    summary = next(t["function"] for t in openai_tools() if t["function"]["name"] == "get_market_summary")
    assert "symbol" in summary["parameters"]["properties"]


# assert yêu cầu điều kiện not agent._is_valid_ticker('MADEUP') đúng để phép kiểm tra này đạt.
def test_stored_ticker_outside_curated_list_is_not_replaced_by_default(monkeypatch):
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset({"WBA", "BK"}))
    assert agent._extract_symbol("Giá wba hôm nay", "AAPL") == "WBA"
    assert agent._extract_symbol("Price WBA on the market", "AAPL") == "WBA"
    assert agent._extract_symbol("Giá WBA so với hôm qua", "AAPL") == "WBA"
    assert agent._extract_symbol("Backtest MA Crossover BK", "AAPL") == "BK"
    assert agent._extract_symbol("RSI", "WBA") == "WBA"
    assert agent._is_valid_ticker("wba")
    assert not agent._is_valid_ticker("MADEUP")


# Trong thân hàm có lời gọi instance._llm_reply('Price WBA on the market', 'AAPL').
def test_llm_summary_without_symbol_uses_requested_archived_ticker(monkeypatch):
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset({"WBA"}))
    calls = []
    responses = iter([
        {"tool_calls": [
            {"id": "summary", "name": "get_market_summary", "arguments": "{}"},
            {"id": "system", "name": "get_symbols_info", "arguments": "{}"},
        ]},
        {"content": "WBA"},
    ])
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "chat", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: calls.append((name, args.copy())) or {})
    instance._llm_reply("Price WBA on the market", "AAPL")
    assert calls == [("get_market_summary", {"symbol": "WBA"}), ("get_symbols_info", {})]


# Bài kiểm thử yêu cầu 'BK is unavailable' nằm ngoài result['assistant_message'].
def test_llm_cannot_reject_stored_ticker_without_verifying_tools(monkeypatch):
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset({"BK"}))
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "chat", lambda *args, **kwargs: {"content": "BK is unavailable"})
    calls = []
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: calls.append((name, args.copy())) or {
        "symbol": args["symbol"], "close": 42., "change_pct": 0., "volume": 100.,
        "latest_session": today_vn().isoformat(),
    })
    result = instance._llm_reply("Giá BK hôm nay", "AAPL")
    assert calls and all(args["symbol"] == "BK" for _, args in calls)
    assert "42" in result["assistant_message"]
    assert "BK is unavailable" not in result["assistant_message"]


# Bài kiểm thử yêu cầu len(calls) bằng 1.
def test_catalog_lists_only_local_instruments_with_data_and_caches(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from app.services import symbol_catalog

    bronze = tmp_path / "bronze"
    (bronze / "symbol=WBA").mkdir(parents=True)
    (bronze / "symbol=WBA" / "rows.parquet").touch()
    (bronze / "symbol=EMPTY").mkdir()
    calls = []

    # Chuyển kết quả của SimpleNamespace về nơi gọi hàm.
    def storage():
        calls.append(True)
        return SimpleNamespace(backend_name="local", root=tmp_path)

    monkeypatch.setattr(symbol_catalog, "get_storage_backend", storage)
    monkeypatch.setattr(symbol_catalog, "_symbols", frozenset())
    monkeypatch.setattr(symbol_catalog, "_expires_at", 0.)
    assert symbol_catalog.stored_symbols() == frozenset({"WBA"})
    assert symbol_catalog.stored_symbols() == frozenset({"WBA"})
    assert len(calls) == 1


# Bài kiểm thử yêu cầu symbol_catalog.stored_symbols() bằng frozenset({'WBA'}).
def test_catalog_retains_cached_inventory_during_storage_failure(monkeypatch):
    from app.services import symbol_catalog

    # Chủ động phát sinh lỗi đọc kho để thử phản hồi của hệ thống khi dịch vụ lưu trữ gặp sự cố.
    def unavailable():
        raise OSError("storage unavailable")

    monkeypatch.setattr(symbol_catalog, "get_storage_backend", unavailable)
    monkeypatch.setattr(symbol_catalog, "_symbols", frozenset({"WBA"}))
    monkeypatch.setattr(symbol_catalog, "_expires_at", 0.)
    assert symbol_catalog.stored_symbols() == frozenset({"WBA"})


# assert yêu cầu điều kiện seen == [('stock-bronze', {'prefix': 'symbol=', 'recursive': False})] đúng để
# phép kiểm tra này đạt.
def test_catalog_discovers_minio_prefixes_without_reading_history(monkeypatch):
    from types import SimpleNamespace

    from app.services import symbol_catalog

    seen = []

    # Trong thân hàm có lời gọi seen.append((bucket, kwargs)).
    def objects(bucket, **kwargs):
        seen.append((bucket, kwargs))
        return [SimpleNamespace(object_name="symbol=WBA/"), SimpleNamespace(object_name="symbol=BK/"), SimpleNamespace(object_name="other/")]

    storage = SimpleNamespace(
        backend_name="minio", _bucket=lambda layer: "stock-" + layer,
        client=SimpleNamespace(list_objects=objects),
    )
    monkeypatch.setattr(symbol_catalog, "get_storage_backend", lambda: storage)
    monkeypatch.setattr(symbol_catalog, "_symbols", frozenset())
    monkeypatch.setattr(symbol_catalog, "_expires_at", 0.)
    assert symbol_catalog.stored_symbols() == frozenset({"WBA", "BK"})
    assert seen == [("stock-bronze", {"prefix": "symbol=", "recursive": False})]


# Bài kiểm thử yêu cầu currency_for_symbol(symbol) bằng expected.
@pytest.mark.parametrize("symbol,expected", [("FRT", "USD"), ("NET", "USD"), ("DBC", "USD"), ("HDB", "VND"), ("FRT.VN", "VND")])
def test_colliding_tickers_keep_the_currency_of_the_stored_instrument(symbol, expected):
    from app.core.constants import currency_for_symbol

    assert currency_for_symbol(symbol) == expected


# Bài kiểm thử yêu cầu 'LLM must not run' nằm ngoài result['assistant_message'].
def test_price_question_uses_local_tools_without_llm(monkeypatch):
    calls = []

    # Kết quả là từ điển với các khóa như symbol, last_close, latest_session, volume.
    def execute(name, arguments):
        calls.append(name)
        return {"symbol": arguments.get("symbol"), "last_close": 190.0, "latest_session": "2026-12-12",
                "volume": 1, "bars": 2, "change_pct": 0.01}

    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(agent, "execute_tool", execute)
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("LLM must not run")))
    result = instance.reply("giá AAPL hôm nay", "AAPL")
    assert result["answer_source"] == "local"
    assert calls
    assert "LLM must not run" not in result["assistant_message"]


# Bài kiểm thử yêu cầu result['tools'] bằng [].
def test_which_ticker_is_not_the_catalog_dump():
    result = agent.StockAnalysisAgent()._local_reply("mã nào đang đầu tư nhất ở hiện tại", "AAPL")
    assert "US_SYMBOLS" not in result["assistant_message"]
    assert "đầu tư nhất" in result["assistant_message"]
    assert result["tools"] == []


# assert yêu cầu điều kiện all((t['tool_name'] == 'query_stock_data' for t in result['tools'])) đúng để
# phép kiểm tra này đạt.
def test_highest_price_ranks_tape_not_catalog(monkeypatch):
    prices = {"AAPL": 100.0, "MSFT": 400.0, "NVDA": 120.0, "GOOGL": 90.0, "AMZN": 80.0,
              "META": 70.0, "TSLA": 60.0, "FPT": 50_000.0, "VCB": 40_000.0, "VNM": 30_000.0}

    # Bài kiểm thử yêu cầu name bằng 'query_stock_data'.
    def quote(name, arguments):
        assert name == "query_stock_data"
        symbol = arguments["symbol"]
        return {"symbol": symbol, "last_close": prices[symbol], "latest_session": today_vn().isoformat(), "volume": 100}

    monkeypatch.setattr(agent, "execute_tool", quote)
    result = agent.StockAnalysisAgent().reply("mã nào giá cao nhất", "AAPL")
    assert "**FPT** · 50.000 VND" in result["assistant_message"]
    assert "**MSFT** · 400,00 USD" in result["assistant_message"]
    assert "cao nhất trong 3 mã" in result["assistant_message"]
    assert "cao nhất trong 7 mã" in result["assistant_message"]
    assert "dải bảng giá" in result["assistant_message"]
    assert result["tools"]
    assert all(t["tool_name"] == "query_stock_data" for t in result["tools"])


def test_rank_separates_old_quotes_and_keeps_ties(monkeypatch):
    def quote(name, args):
        symbol = args["symbol"]
        if symbol == "META":
            return {"error": "offline"}
        older = symbol == "TSLA"
        day = today_vn() - timedelta(days=int(older))
        return {"symbol": symbol, "last_close": 500 if older else 100, "latest_session": day.isoformat(),
                "volume": 100}

    monkeypatch.setattr(agent, "execute_tool", quote)
    answer = agent.StockAnalysisAgent().reply("Cổ phiếu nào có giá đóng cửa cao nhất?", "BID")["assistant_message"]
    assert "9/10" in answer and "chỉ có một mã" in answer
    assert "AAPL, MSFT, NVDA, GOOGL, AMZN" in answer and "cao nhất trong 5 mã" in answer


@pytest.mark.parametrize("question", [
    "mã nào giá thấp nhất",
    "mã có giá thấp nhất",
    "theo bạn thì cổ phiếu nào thấp tiền nhất để học sinh đầu tư",
])
def test_low_price_question_ranks_price_before_investment_fallback(monkeypatch, question):
    """Các từ 'đầu tư' không được che khuất ý định xếp hạng giá thấp."""
    prices = {"AAPL": 100.0, "MSFT": 400.0, "NVDA": 120.0, "GOOGL": 90.0, "AMZN": 80.0,
              "META": 70.0, "TSLA": 60.0, "FPT": 50_000.0, "VCB": 40_000.0, "VNM": 30_000.0}

    def quote(name, arguments):
        assert name == "query_stock_data"
        symbol = arguments["symbol"]
        return {"symbol": symbol, "last_close": prices[symbol],
                "latest_session": today_vn().isoformat(), "volume": 100}

    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(agent, "execute_tool", quote)
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: (_ for _ in ()).throw(
        AssertionError("LLM must not run for a deterministic price ranking")))
    result = instance.reply(question, "CAT")

    assert result["answer_source"] == "local"
    assert "thấp nhất" in result["assistant_message"]
    assert "TSLA" in result["assistant_message"]
    assert "VNM" in result["assistant_message"]
    assert result["tools"]
    assert all(t["tool_name"] == "query_stock_data" for t in result["tools"])


def test_low_risk_question_is_not_mistaken_for_low_price():
    """Từ 'thấp nhất' đi cùng rủi ro không phải là xếp hạng giá."""
    assert agent._ranking_reply("mã nào rủi ro thấp nhất") is None
