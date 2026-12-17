"""Kiểm tra học từ người dùng qua nhiều phiên mà không cần gọi API Gemini."""

from datetime import date

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.agent import agent, conversation, learning, memory
from app.database.repositories.conversation_repository import ConversationRepository
from app.services import agent_service


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(conversation, "today_vn", lambda: date(2026, 12, 17))
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    monkeypatch.setattr(agent.LLMClient, "is_configured", lambda _: False)
    monkeypatch.setattr(memory.settings, "agent_redis_url", "")
    monkeypatch.setattr(agent_service, "check_database_connection", lambda: True)


@pytest.mark.parametrize("first, correction, follow, symbols", [
    ("giá nhà táo", "ý mình là AAPL", "giá nhà táo", ["AAPL"]),
    ("chốt sổ FPT", "ý tôi là xem giá", "chot so BID", ["BID"]),
    ("đọ sức FPT và BID", "ý mình là so sánh", "đọ sức AAPL và MSFT", ["AAPL", "MSFT"]),
])
def test_learn_across_sessions(monkeypatch, first, correction, follow, symbols):
    def execute(name, args):
        return {"symbol": args["symbol"], "as_of": args.get("as_of"), "last_close": 105,
                "latest_session": args.get("as_of", "2026-12-16"), "volume": 30, "bars": 2, "change_pct": 0.05}

    monkeypatch.setattr(agent, "execute_tool", execute)
    with Session(create_engine("sqlite://")) as db:
        db.execute(text("""CREATE TABLE agent_conversations (
            id INTEGER PRIMARY KEY, owner_hash TEXT, session_id TEXT, user_message TEXT,
            assistant_message TEXT, tool_name TEXT, tool_arguments TEXT, tool_result TEXT,
            feedback TEXT, feedback_reason TEXT, feedback_at DATETIME, selected_symbol TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"""))
        service = agent_service.AgentService()
        original = service.chat("main", first, "ABNB", db=db, owner="one")
        repo = ConversationRepository(db, "one")
        repo.rate(original["message_id"], "down", None)
        assert memory.read_context(repo, "main")[0] == {"user_message": first, "args": {}, "tools": []}
        taught = service.chat("main", correction, "ABNB", db=db, owner="one")
        assert "đã ghi nhớ" in taught["assistant_message"], taught
        assert learning.MARKER not in taught["tools"][0]["tool_arguments"]
        assert not ConversationRepository(db, "two").learned_arguments()
        result = service.chat("new", follow + " ngày 14.12", "ABNB", db=db, owner="one")
        assert "đã dạy" in result["assistant_message"], result
        assert [t["tool_arguments"] for t in result["tools"]] == [
            {"symbol": s, "as_of": "2026-12-14"} for s in symbols]
        assert len(repo.learned_arguments()) == 1
        repo.rate(result["message_id"], "down", "symbol")
        assert not learning.rules(repo.learned_arguments())
        repo.rate(result["message_id"], None, None)
        assert learning.rules(repo.learned_arguments())
        repo.rate(taught["message_id"], "down", None)
        assert not learning.rules(repo.learned_arguments())
        repo.delete_session("main")
        assert not repo.learned_arguments()


@pytest.mark.parametrize("source", [
    "giá VN", "giá HK", "giá Mỹ", "giá Hồng Kông", "giá FPT", "giá Apple", "giá của nó",
    "giá nhà táo 31/02", "giá nhà táo https://example.com", "giá nhà táo và FPT",
])
def test_no_alias_override(source):
    assert learning.resolve("ý mình là BID", [{"user_message": source}], {}) is None


def test_generated_questions_keep_new_dates_and_symbols():
    """Một lời sửa được thử với 10 mã × 10 ngày × 10 cách diễn đạt."""
    lesson = learning.resolve("ý mình là xem giá", [{"user_message": "chốt sổ FPT"}], {})
    learned = {lesson.key: lesson.value}
    for code in ("AAPL", "MSFT", "FPT", "BID", "VCB", "TSLA", "NVDA", "AMZN", "0700.HK", "2330.TW"):
        for day in range(1, 11):
            for prefix in ("", "bạn ", "Anchor ", "cho mình ", "cho tôi ", "giúp mình ",
                           "giúp tôi ", "xem ", "bạn cho mình xem ", "Anchor cho tôi xem "):
                question = f"{prefix}chot so {code} ngày {day}/12 nhé"
                result = learning.resolve(question, [], learned)
                assert result and result.message == f"Giá {code} 2026-12-{day:02}", question
                assert not result.teaching


def test_no_unverified_learning():
    lesson = learning.resolve("ý mình là AAPL", [{"user_message": "giá nhà táo"}], {})
    assert not lesson.verified([])
    for bad in [{"error": "no data"}, {"last_close": float("nan")}, {"symbol": "BID"}, {"last_close": None}]:
        assert not lesson.verified([{"tool_name": "query_stock_data", "tool_arguments": {"symbol": "AAPL"},
                                     "tool_result": {"symbol": "AAPL", "last_close": 10,
                                                     "latest_session": "2026-12-15", **bad}}])
