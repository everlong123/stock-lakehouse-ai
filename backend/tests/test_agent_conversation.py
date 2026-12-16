"""Regression coverage for the Vietnamese chat flow, without Gemini or live storage."""

from datetime import date

import pandas as pd
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.agent import agent, conversation
from app.agent.tools.stock_tools import MarketService
from app.services import agent_service


# Trong thân hàm có lời gọi monkeypatch.setattr(MarketService, 'get_history', history).
@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(conversation, "today_vn", lambda: date(2026, 12, 16))
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    monkeypatch.setattr(agent.LLMClient, "chat", lambda *a, **kw: pytest.fail("Unexpected LLM call"))
    monkeypatch.setattr(MarketService, "get_latest", lambda *a: pytest.fail("Unexpected latest quote"))

    # Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
    def history(self, symbol, **kwargs):
        # Deliberately include rows after the requested date.
        days = ["2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]
        return pd.DataFrame({
            "timestamp": pd.to_datetime(days, utc=True), "symbol": symbol,
            "close": [90, 100, 105, 111, 999], "volume": [10, 20, 30, 40, 50],
            "open": 100, "high": 1000, "low": 80,
        })

    monkeypatch.setattr(MarketService, "get_history", history)


# assert yêu cầu điều kiện 'không chạy LLM' in instance.reply(question)['assistant_message'] đúng để phép
# kiểm tra này đạt.
def test_chat_and_runtime_answers_are_distinct(monkeypatch):
    instance = agent.StockAnalysisAgent()
    messages = [instance.reply(q, "AAPL") for q in ("bạn là ai", "hello", "khoẻ ko", "Bạn khỏe không?")]
    assert all(not m["tools"] and m["answer_source"] == "local" for m in messages)
    assert "trợ lý AI của Anchor" in messages[0]["assistant_message"]
    assert "Chào bạn" in messages[1]["assistant_message"]
    assert all("cảm ơn" in m["assistant_message"] for m in messages[2:])
    question = "bạn đang là API gemini hay LLM local"
    monkeypatch.setattr(instance.llm, "active_provider", lambda: "gemini")
    assert "đã cấu hình API Gemini" in instance.reply(question)["assistant_message"]
    monkeypatch.setattr(instance.llm, "active_provider", lambda: "local")
    assert "không chạy LLM" in instance.reply(question)["assistant_message"]


# assert yêu cầu điều kiện not instance.reply('giá APPL hôm qua', 'MSFT')['tools'] đúng để phép kiểm tra
# này đạt.
def test_weekend_quote_mentions_both_dates_and_uses_only_past_data():
    instance = agent.StockAnalysisAgent()
    result = instance.reply("APPL 3 ngày trc giá ra sao", "AAPL")
    assert result["tools"][0]["tool_arguments"] == {"symbol": "AAPL", "as_of": "2026-12-13"}
    answer = result["assistant_message"]
    for expected in ("APPL", "AAPL", "2026-12-13", "2026-12-11", "105.00 USD", "+5.00%", "30"):
        assert expected in answer
    assert "999" not in answer
    assert not instance.reply("giá APPL hôm qua", "MSFT")["tools"]


# Bài kiểm thử yêu cầu (quote['symbol'], quote['latest_session']) bằng ('MSFT', expected).
@pytest.mark.parametrize(("message", "expected"), [
    ("hello, giá MSFT hôm qua?", "2026-12-15"),
    ("MSFT 3 phiên trước", "2026-12-10"),
    ("giá MSFT 11/12/2026", "2026-12-11"),
    ("MSFT 2026-12-14", "2026-12-14"),
    ("gia MSFT 2 ngay truoc", "2026-12-14"),
])
def test_explicit_ticker_wins_over_session_context(message, expected):
    result = agent.StockAnalysisAgent().reply(message, "VCB", previous_quote="AAPL")
    quote = result["tools"][0]["tool_result"]
    assert (quote["symbol"], quote["latest_session"]) == ("MSFT", expected)


# Bài kiểm thử yêu cầu '999' nằm ngoài result['assistant_message'].
@pytest.mark.parametrize("message", [
    "giá AAPL 31/02/2026", "giá AAPL 2026-12-18", "giá AAPL 501 phiên trc",
    "giá AAPL 500 ngày trước", "RSI AAPL 3 ngày trước", "giá AAPL 5 phiên trước",
])
def test_unsupported_or_missing_history_never_returns_latest(message):
    result = agent.StockAnalysisAgent().reply(message, "AAPL")
    assert result.get("clarification") or result["tools"][0]["error"]
    assert "999" not in result["assistant_message"]


# assert yêu cầu điều kiện '999' not in answer and 'USD' not in answer đúng để phép kiểm tra này đạt.
def test_stale_history_reports_gap_instead_of_showing_a_price(monkeypatch):
    monkeypatch.setattr(conversation, "today_vn", lambda: date(2027, 1, 1))
    answer = agent.StockAnalysisAgent().reply("giá AAPL hôm qua")["assistant_message"]
    assert "2026-12-15" in answer and "2026-12-31" in answer
    assert "999" not in answer and "USD" not in answer


# assert yêu cầu điều kiện not ask('4 ngày trc')['tools'] đúng để phép kiểm tra này đạt.
def test_follow_up_uses_only_the_immediately_preceding_quote_for_that_owner_and_session(monkeypatch):
    monkeypatch.setattr(agent_service, "check_database_connection", lambda: True)
    engine = create_engine("sqlite://")
    service = agent_service.AgentService()
    with Session(engine) as db:
        db.execute(text("""CREATE TABLE agent_conversations (
            id INTEGER PRIMARY KEY, owner_hash TEXT, session_id TEXT, user_message TEXT,
            assistant_message TEXT, tool_name TEXT, tool_arguments TEXT, tool_result TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"""))

        # Chuyển kết quả của service.chat về nơi gọi hàm.
        def ask(message, owner="first", session="main"):
            return service.chat(session, message, "VCB", db=db, owner=owner)

        ask("giá AAPL 3 ngày trc")
        ask("giá MSFT hôm qua", owner="second")
        ask("giá FPT hôm qua", session="other")
        answer = ask("4 ngày trc")
        assert answer["answer_source"] == "local"
        assert answer["tools"][0]["tool_arguments"] == {"symbol": "AAPL", "as_of": "2026-12-12"}
        assert "2026-12-11" in answer["assistant_message"]
        ask("hello")
        assert not ask("4 ngày trc")["tools"]
