"""Kiểm tra báo cáo Airflow bằng SQLite, không dùng hội thoại thật hay API bên ngoài."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.agent import agent, learning, markets
from app.database.models import AgentQualityDaily
from app.database.repositories.conversation_repository import ConversationRepository
from scripts import agent_quality as quality

GOOD = {"cases": 400, "routed": 400, "dialogue": 25, "passed": 25,
        "guides": 20, "hit_at_3": 1.0, "e5": False}


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    AgentQualityDaily.__table__.create(engine)
    with Session(engine) as session:
        session.execute(text("""CREATE TABLE agent_conversations (
            id INTEGER PRIMARY KEY, owner_hash TEXT, session_id TEXT, user_message TEXT,
            assistant_message TEXT, tool_name TEXT, tool_arguments TEXT, tool_result TEXT,
            feedback TEXT, feedback_reason TEXT, feedback_at DATETIME, selected_symbol TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"""))
        yield session


def test_feedback_report_is_private_and_offline(db, monkeypatch):
    # Một câu có thể cần tra giá, một câu có thể đi thẳng tới MinIO. Cấm cả hai.
    def blocked(*args, **kwargs):
        pytest.fail("Không được gọi nguồn thật trong kiểm thử")

    monkeypatch.setattr(agent.LLMClient, "_chat_gemini", blocked)
    monkeypatch.setattr(agent, "execute_tool", blocked)
    monkeypatch.setattr(markets, "gold_screen", blocked)
    monkeypatch.setattr(quality, "benchmark", lambda: GOOD)
    repo = ConversationRepository(db, "private")
    other = ConversationRepository(db, "another")
    base = {"session_id": "secret", "assistant_message": "private", "selected_symbol": "AAPL"}
    for question, reason in [("giá FPT", None), ("thị trường VN", "intent")]:
        row = repo.create({**base, "user_message": question, "tool_name": "get_market_summary",
                           "tool_arguments": '[{"symbol":"AAPL"}]'})
        repo.rate(row.id, "down", reason)
    # Cùng câu hỏi ở hai trình duyệt. Chỉ một trình duyệt đã dạy biệt danh.
    for owner in [repo, other]:
        row = owner.create({**base, "user_message": "giá nhà táo"})
        owner.rate(row.id, "down", None)
    lesson = repo.create({**base, "user_message": "ý mình là AAPL",
                          "tool_arguments": json.dumps([{learning.MARKER: ["nha tao", "AAPL"]}])})
    repo.rate(lesson.id, "up", None)
    old = repo.create({**base, "user_message": "cũ"})
    repo.rate(old.id, "down", None)
    old.feedback_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=31)
    report = quality.run(db)
    metrics = report["feedback"]
    assert metrics["up"] == 1 and metrics["down"] == metrics["sample"] == 4
    assert metrics["groups"] == {"possible_symbol": 1, "user_intent": 1, "no_tool": 2}
    assert metrics["replay"]["uses_correction"] == 1
    assert all(word not in str(report) for word in ("FPT", "AAPL", "private", "secret", "nhà táo"))
    assert not report["regressions"]
    repo.delete_session("secret")
    assert quality.run(db)["feedback"]["down"] == 1
    assert len(db.scalars(select(AgentQualityDaily)).all()) == 1


def test_failures_preserved_before_airflow_alert(db, monkeypatch):
    prior = quality.today_vn() - timedelta(days=1)
    db.add(AgentQualityDaily(day=prior, metrics={"benchmark": GOOD}))
    monkeypatch.setattr(quality, "benchmark", lambda: dict(GOOD, routed=399, passed=15, hit_at_3=0.95))
    quality.run(db)
    db.expire_all()
    assert db.get(AgentQualityDaily, quality.today_vn()).metrics["regressions"] == [
        "routing", "dialogue", "retrieval"]
    assert not quality.regressions(dict(GOOD, hit_at_3=0.95, e5=True), GOOD)
