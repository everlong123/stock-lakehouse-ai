"""Policy and ownership checks against synthetic data."""

import json
from threading import BoundedSemaphore, Event
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.agent import agent, tool_registry
from app.api.dependencies import get_db
from app.api.v1.endpoints.agent import router
from app.services import agent_service


# assert yêu cầu điều kiện gate.acquire(timeout=2) đúng để phép kiểm tra này đạt.
def test_timeout_keeps_worker_slot_until_completion(monkeypatch):
    gate = BoundedSemaphore(1)
    release = Event()
    started = Event()
    service = agent_service.AgentService()

    # Kết quả là từ điển với khóa assistant_message.
    def wait_for_release(*args, **kwargs):
        started.set()
        release.wait(5)
        return {"assistant_message": "done"}

    monkeypatch.setattr(service.agent, "reply", wait_for_release)
    monkeypatch.setattr(agent_service, "_active_chats", gate)
    monkeypatch.setattr(agent_service, "_dump_agent_threads", lambda: None)
    monkeypatch.setattr(agent_service.settings, "agent_request_timeout_seconds", 0.2)
    try:
        # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh
        # agent_service.AgentTimeoutError.
        with pytest.raises(agent_service.AgentTimeoutError):
            service._reply_with_deadline("first", None)
        assert started.is_set()
        with pytest.raises(agent_service.AgentTimeoutError, match="đang phục vụ"):
            service._reply_with_deadline("second", None)
    finally:
        release.set()
    assert gate.acquire(timeout=2)
    gate.release()


# Bài kiểm thử yêu cầu len(calls) bằng 1.
def test_registry_rejects_invalid_inputs_and_masks_internal_errors(monkeypatch):
    calls = []

    # Trong thân hàm có lời gọi calls.append(kwargs).
    def fail(**kwargs):
        calls.append(kwargs)
        raise RuntimeError("internal-test-marker")

    monkeypatch.setitem(tool_registry.TOOL_FUNCTIONS, "get_storage_stats", fail)
    for args in ({"layer": "unlisted"}, {"unused": True}):
        assert "error" in tool_registry.execute_tool("get_storage_stats", args)
    assert not calls
    assert "internal-test-marker" not in str(tool_registry.execute_tool("get_storage_stats", {}))
    assert len(calls) == 1


# Bài kiểm thử yêu cầu 'unsupported-test-claim' nằm ngoài str(result).
def test_model_can_select_public_evidence_only(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(agent, "stored_symbols", lambda: set())
    call = {"name": "get_public_guide", "arguments": '{"topic":"evaluation"}'}
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: {
        "content": "unsupported-test-claim", "tool_calls": [call, call]})
    result = instance._llm_reply("MAE là gì?", None)
    assert result["tool_count"] == 1
    assert "MAE" in result["assistant_message"]
    assert "unsupported-test-claim" not in str(result)


# Bài kiểm thử yêu cầu [t['tool_result']['topic'] for t in result['tools']] bằng topics[:5].
def test_planner_budget_and_unknown_tool(monkeypatch):
    topics = ["scope", "storage", "access", "forecast", "evaluation", "indicators"]
    calls = [{"name": "unregistered", "arguments": "{}"}]
    calls.extend({"name": "get_public_guide", "arguments": json.dumps({"topic": topic})} for topic in topics)
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(agent, "stored_symbols", lambda: set())
    monkeypatch.setattr(instance.llm, "chat", lambda *args, **kwargs: {"tool_calls": calls})
    result = instance._llm_reply("Anchor", None)
    assert [t["tool_result"]["topic"] for t in result["tools"]] == topics[:5]


# Bài kiểm thử yêu cầu writes bằng [].
def test_chat_backtests_do_not_publish_results(monkeypatch):
    from app.services import backtest_service

    fields = dict(symbol="AAPL", strategy="ma_crossover", total_return=0.1, win_rate=0.5,
                  sharpe_ratio=1., maximum_drawdown=0.2, number_of_trades=4)
    writes = []
    monkeypatch.setattr(backtest_service.BacktestService, "_run_engine", lambda *args: fields)
    monkeypatch.setattr(backtest_service.WalkForwardService, "_run_validation", lambda *args: {
        **fields, "summary": {"total_windows": 2}, "windows": ["private detail"]})
    monkeypatch.setattr(backtest_service.LocalStorageBackend, "write_json", lambda *args: writes.append(args))
    assert tool_registry.execute_tool("run_backtest", {"symbol": "AAPL"})["number_of_trades"] == 4
    result = tool_registry.execute_tool("run_walk_forward", {"symbol": "AAPL"})
    assert result["summary"]["total_windows"] == 2 and "windows" not in result
    assert writes == []


# Bài kiểm thử yêu cầu [r['user_message'] for r in rows] bằng ['message 0'].
def test_session_api_scopes_all_operations_and_preserves_legacy_rows(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with engine.begin() as connection:
        connection.execute(text("""CREATE TABLE agent_conversations
            (id INTEGER PRIMARY KEY, session_id TEXT, user_message TEXT, assistant_message TEXT,
             tool_name TEXT, tool_arguments TEXT, tool_result TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"""))
        connection.execute(text("INSERT INTO agent_conversations (session_id,user_message) VALUES ('same','legacy')"))
        with Operations.context(MigrationContext.configure(connection)):
            from pathlib import Path
            from runpy import run_path
            migration = Path(__file__).parents[1] / "alembic/versions/0010_chat_owner.py"
            run_path(str(migration))["upgrade"]()
            run_path(str(migration))["upgrade"]()
            feedback = run_path(str(migration.with_name("0011_agent_feedback.py")))
            feedback["upgrade"]()
            feedback["upgrade"]()

    # Mở phiên cơ sở dữ liệu thử nghiệm. yield đưa phiên cho bài kiểm tra, khi tiếp tục sẽ xác nhận
    # giao dịch.
    def database():
        with Session(engine) as db:
            yield db
            db.commit()

    app.dependency_overrides[get_db] = database
    monkeypatch.setattr(agent_service, "check_database_connection", lambda: True)
    monkeypatch.setattr(agent_service.AgentService, "_reply_with_deadline",
                        lambda *args: {"assistant_message": "ok", "tools": []})
    browser = TestClient(app)
    assert browser.get("/agent/sessions").status_code == 401
    # Trong biểu thức tạo owners, _ lần lượt nhận từng phần tử của range(2).
    owners = [{"X-Anchor-Chat": str(uuid4())} for _ in range(2)]
    for index, headers in enumerate(owners):
        response = browser.post("/agent/chat", headers=headers, json={
            "session_id": "same", "message": f"message {index}"})
        assert response.status_code == 200
        if index == 0:
            message_id = response.json()["data"]["message_id"]
        assert browser.get("/agent/sessions", headers=headers).json()["data"][0]["title"] == f"message {index}"
    rows = browser.get("/agent/history/same", headers=owners[0]).json()["data"]
    assert [r["user_message"] for r in rows] == ["message 0"]
    assert message_id == rows[0]["id"]
    url = f"/agent/messages/{message_id}/feedback"
    assert browser.put(url, json={"feedback": "down"}).status_code == 401
    assert browser.put(url, headers=owners[1], json={"feedback": "down"}).status_code == 404
    for invalid in ({}, {"feedback": "bad"}, {"feedback": "up", "reason": "date"},
                    {"feedback": "down", "reason": "text"}):
        assert browser.put(url, headers=owners[0], json=invalid).status_code == 422
    for vote, reason in [("down", None), ("down", "date"), ("down", "date"), ("up", None), (None, None)]:
        response = browser.put(url, headers=owners[0], json={"feedback": vote, "reason": reason})
        assert response.status_code == 200
        stored = browser.get("/agent/history/same", headers=owners[0]).json()["data"][0]
        assert (stored["feedback"], stored["feedback_reason"]) == (vote, reason)
    assert browser.delete(f"/agent/messages/{rows[0]['id']}", headers=owners[1]).json()["data"]["deleted"] == 0
    assert browser.delete("/agent/sessions/same", headers=owners[1]).json()["data"]["deleted"] == 1
    assert browser.get("/agent/history/same", headers=owners[0]).json()["data"] == rows
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM agent_conversations WHERE owner_hash IS NULL")) == 1
    engine.dispose()
