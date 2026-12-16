"""Simulation routing, monetary units and localized answers."""

import pytest

from app.agent import agent
from app.agent.simulation import capital_for


# Chuyển kết quả của agent.StockAnalysisAgent về nơi gọi hàm.
@pytest.fixture
def assistant(monkeypatch):
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())

    # Bài kiểm thử yêu cầu name bằng 'run_backtest'.
    def simulate(name, args):
        assert name == "run_backtest"
        return dict(**args, final_capital=3428.88, total_return=2.42888, win_rate=1,
                    maximum_drawdown=-0.3022, sharpe_ratio=0.6999, number_of_trades=11,
                    start_date="2016-10-06", end_date="2026-12-14",
                    transaction_fee=.001, slippage=.0005)

    monkeypatch.setattr(agent, "execute_tool", simulate)
    return agent.StockAnalysisAgent()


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
