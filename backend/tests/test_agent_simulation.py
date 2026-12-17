"""Simulation routing, monetary units and localized answers."""

import json

import pytest

from app.agent import agent, memory
from app.agent.simulation import capital_for


# Chuyển kết quả của agent.StockAnalysisAgent về nơi gọi hàm.
@pytest.fixture
def assistant(monkeypatch):
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    monkeypatch.setattr(agent.LLMClient, "chat", lambda *a, **kw: pytest.fail("Không được gọi Gemini"))

    # Bài kiểm thử yêu cầu name bằng 'run_backtest'.
    def simulate(name, args):
        assert name == "run_backtest"
        capital = args.get("initial_capital", 10_000)
        return dict({**args, "initial_capital": capital}, final_capital=capital * 3.42888, total_return=2.42888, win_rate=1,
                    maximum_drawdown=-0.3022, sharpe_ratio=0.6999, number_of_trades=11,
                    start_date="2016-10-06", end_date="2026-12-14",
                    transaction_fee=.001, slippage=.0005)

    monkeypatch.setattr(agent, "execute_tool", simulate)
    return agent.StockAnalysisAgent()


@pytest.mark.parametrize("question, symbol, strategy, capital", [
    ("Backtest msft theo RSI với vốn ban đầu 42000", "MSFT", "rsi_strategy", 42000),
    ("Thử backtest chiến lược MA mã FPT vốn 12000000", "FPT", "ma_crossover", 12000000),
    ("Backtest MA theo RSI vốn ban đầu là 15000", "MA", "rsi_strategy", 15000),
])
def test_strategy_and_explicit_starting_capital(assistant, question, symbol, strategy, capital):
    calls = assistant.reply(question, "AAPL")["tools"]
    assert len(calls) == 1
    assert calls[0]["tool_arguments"] == {
        "symbol": symbol, "strategy": strategy, "initial_capital": capital,
    }


# Bài kiểm thử yêu cầu 'mặc định' nằm trong response['assistant_message'].
def test_user_example_uses_selected_apple_and_explicit_capital(assistant):
    response = assistant.reply("mô phỏng giao dịch appl với 1k đô đi", "AAPL")
    assert response["answer_source"] == "local"
    assert response["tools"][0]["tool_arguments"] == {
        "symbol": "AAPL", "strategy": "ma_crossover", "initial_capital": 1000,
    }
    assert "Apple" in response["assistant_message"]
    assert "mặc định" in response["assistant_message"]


# Bài kiểm thử yêu cầu fragment nằm trong response['assistant_message'].
def test_explicit_rsi_reports_percentages_and_money(assistant):
    response = assistant.reply("mô phỏng RSI AAPL với 1.000 USD", "MSFT")
    assert response["tools"][0]["tool_arguments"]["strategy"] == "rsi_strategy"
    for fragment in ("1.000,00 USD", "3.428,88 USD", "242,89%", "30,22%", "100,00%",
                     "11 giao dịch đã đóng", "06/10/2016", "14/12/2026", "0,10%", "0,05%"):
        assert fragment in response["assistant_message"]


# Bài kiểm thử yêu cầu capital_for(text, symbol) bằng expected.
@pytest.mark.parametrize("text, symbol, expected", [
    ("với 1,5k đô", "AAPL", 1500), ("$1,000", "AAPL", 1000),
    ("vốn 25 triệu đồng", "FPT", 25000000), ("với 1000", "MSFT", 1000),
    ("RSI 14", "AAPL", None), ("với 1000 ₫", "FPT", 1000),
])
def test_capital(text, symbol, expected):
    assert capital_for(text, symbol) == expected


# assert yêu cầu điều kiện not response['tools'] đúng để phép kiểm tra này đạt.
@pytest.mark.parametrize("request_text", [
    "appl với 1k đô", "AAPL với 0 USD", "AAPL với -2 USD", "FPT với 1k đô",
    "AAPL với 10 triệu đồng", "AAPL với 1000 ₫", "AAPL 1k hay 2k đô",
    "AAPL từ năm 2020 với 1k đô", "AAPL theo MACD với 1k đô",
])
def test_unclear_or_unsupported_requests_do_not_run(assistant, request_text):
    response = assistant.reply("mô phỏng " + request_text, "MSFT")
    assert response["clarification"]
    assert not response["tools"]


@pytest.mark.parametrize("message", [
    "bạn backtest đc ko", "bạn có backtest được không?", "backtest dc k", "backtest ko",
    "ý là backetst á", "bạn có thể mô phỏng giao dịch không?", "hướng dẫn backtest",
    "Can you backtest FPT?", "đừng chạy backtest FPT", "backtest FPT được KO?",
])
def test_question_does_not_replay_previous_run(assistant, message):
    previous = memory.compact("run_backtest", '{"symbol":"KO","initial_capital":10000}')
    result = assistant.reply(message, "AAPL", memory=[previous])
    assert not result["tools"] and result["answer_source"] == "local"
    assert "KO" not in result["assistant_message"]


@pytest.mark.parametrize("message", ["backtest KO", "backtest mã ko", "backtest KO với 1k USD"])
def test_explicit_coca_cola(assistant, message):
    assert assistant.reply(message, "AAPL")["tools"][0]["tool_arguments"]["symbol"] == "KO"


@pytest.mark.parametrize("value", [
    "1 ngàng đồng", "1 triêuụ", "1 000 đồng", "1,5 trệiu đồng", "10 USD", "$1k VND", "1 EUR",
])
def test_uncertain_capital_then_correct_in_new_turn(assistant, value):
    result = assistant.reply(f"backtest RSI FPT với vốn {value}", "AAPL")
    assert result["clarification"] and not result["tools"]
    previous = memory.compact(None, json.dumps({"pending": result["pending"]}))
    fixed = assistant.reply("ý mình là 1 ngàn đồng", "AAPL", memory=[previous])
    assert fixed["tools"][0]["tool_arguments"] == {
        "symbol": "FPT", "initial_capital": 1000, "strategy": "rsi_strategy"}


@pytest.mark.parametrize("message", ["backtest zzzzzz đi", "backtest FPT 1 ngàng", "backtest FPT và BID"])
def test_no_implicit_default_for_unknown_input(assistant, message):
    assert not assistant.reply(message, "AAPL")["tools"]


def test_capability_followed_by_ticker_and_capital(assistant):
    result = assistant.reply("bạn backtest đc ko", "AAPL")
    previous = memory.compact(None, json.dumps({"pending": result["pending"]}))
    run = assistant.reply("FPT với 1,5 trieu dong", "AAPL", memory=[previous])
    assert run["tools"][0]["tool_arguments"]["initial_capital"] == 1_500_000
    assert assistant.reply("backtest FPT đi", "AAPL")["tools"][0]["tool_arguments"]["initial_capital"] == 10_000_000


@pytest.mark.parametrize("message", ["bạn dự báo đc ko", "bạn tra giá được không?", "tính RSI dc k",
                                     "bạn phân tích kỹ thuật được KO?", "bạn xem tin tức ko", "giá ko"])
def test_capability_question_is_not_a_ticker(assistant, message):
    result = assistant.reply(message, "AAPL")
    assert not result["tools"] and result["answer_source"] == "local"


def test_scale_k_is_not_question_particle(assistant):
    result = assistant.reply("backtest FPT với 2 k", "AAPL")
    assert result["tools"][0]["tool_arguments"]["initial_capital"] == 2000


@pytest.mark.parametrize("question,strategy,capital", [
    ("mô phỏng với RSI", "rsi_strategy", 100),
    ("đổi sang RSI", "rsi_strategy", 100),
    ("backtest theo chiến lược RSI với vốn 250 USD", "rsi_strategy", 250),
    ("thử lại với giao cắt đường trung bình", "ma_crossover", 100),
])
def test_strategy_followup_keeps_symbol_from_previous_backtest(assistant, question, strategy, capital):
    first = assistant.reply("mô phỏng ABBV với 100 USD", "AAPL")
    previous = memory.compact(
        "run_backtest", json.dumps(first["tools"][0]["tool_arguments"]),
        "mô phỏng ABBV với 100 USD",
    )
    second = assistant.reply(question, "AAPL", memory=[previous])
    assert second["tools"][0]["tool_arguments"] == {
        "symbol": "ABBV", "strategy": strategy, "initial_capital": capital}


def test_capital_correction_after_switch(assistant):
    previous = memory.compact("run_backtest", '{"symbol":"ABBV","strategy":"rsi_strategy"}')
    wrong = assistant.reply("abbv 100 đồng rsi", "AAPL", memory=[previous])
    assert not wrong["tools"] and "USD" in wrong["assistant_message"]
    pending = memory.compact(None, json.dumps({"pending": wrong["pending"]}))
    fixed = assistant.reply("100 đo", "AAPL", memory=[pending])
    assert fixed["tools"][0]["tool_arguments"] == {
        "symbol": "ABBV", "strategy": "rsi_strategy", "initial_capital": 100}


def test_only_reuse_backtest_when_unambiguous(assistant):
    quote = memory.compact("get_market_summary", '{"symbol":"ABBV"}')
    assert not assistant.reply("mô phỏng với RSI", "AAPL", memory=[quote])["tools"]
    previous = memory.compact("run_backtest", '{"symbol":"ABBV","initial_capital":100}')
    for query in ["backtest ZZZZZZ với RSI", "đừng mô phỏng với RSI", "mô phỏng với RSI với 100 đồng"]:
        assert not assistant.reply(query, "AAPL", memory=[previous])["tools"]
    new = assistant.reply("mô phỏng RSI FPT", "AAPL", memory=[previous])
    assert new["tools"][0]["tool_arguments"] == {
        "symbol": "FPT", "strategy": "rsi_strategy", "initial_capital": 10_000_000}
