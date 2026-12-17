"""Multi-turn reasoning regressions: slots survive persistence, prose isn't evidence."""
import json
from datetime import date
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.agent import agent, conversation, memory, orchestration, retrieval
from app.services import agent_service


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(conversation, "today_vn", lambda: date(2026, 12, 17))
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    monkeypatch.setattr(agent.LLMClient, "is_configured", lambda _: False)
    monkeypatch.setattr(memory.settings, "agent_redis_url", "")


@pytest.mark.parametrize("value", ["13-12 2026", "13-12-2026", "13/12/2026", "13.12.2026",
                                    "2026-12-13", "ngày 13 tháng 12 năm 2026"])
def test_calendar_formats_share_one_parser(value):
    assert conversation.quote_time(f"ngày {value} á") == {"as_of": "2026-12-13"}
    assert "2026" not in conversation.without_time_reference(value)


@pytest.mark.parametrize("value", ["31-02 2026", "18-12-2026", "32.12.2026"])
def test_invalid_or_future_dates_are_not_latest_quotes(value):
    with pytest.raises(ValueError):
        conversation.quote_time(value)


def test_persisted_comparison_date_correction_and_ownership(monkeypatch):
    monkeypatch.setattr(agent_service, "check_database_connection", lambda: True)
    seen = []

    def execute(name, args):
        seen.append((name, args.copy()))
        return {"symbol": args["symbol"], "as_of": args.get("as_of"), "last_close": 105,
                "latest_session": "2026-12-11" if "as_of" in args else "2026-12-16",
                "volume": 30, "bars": 2, "change_pct": 0.05}

    monkeypatch.setattr(agent, "execute_tool", execute)
    engine = create_engine("sqlite://")
    service = agent_service.AgentService()
    with Session(engine) as db:
        db.execute(text("""CREATE TABLE agent_conversations (
            id INTEGER PRIMARY KEY, owner_hash TEXT, session_id TEXT, user_message TEXT,
            assistant_message TEXT, tool_name TEXT, tool_arguments TEXT, tool_result TEXT,
            feedback TEXT, feedback_reason TEXT, feedback_at DATETIME, selected_symbol TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"""))
        service.chat("main", "so sánh aapl và fpt", "ACAD", db=db, owner="one")
        result = service.chat("main", "ngày 13-12 2026 á", "ACAD", db=db, owner="one")
        assert [t["tool_arguments"] for t in result["tools"]] == [
            {"symbol": s, "as_of": "2026-12-13"} for s in ("AAPL", "FPT")]
        assert all(t["tool_name"] == "query_historical_price" for t in result["tools"])
        for expected in ("2026-12-13", "2026-12-11", "105.00 USD", "105.00 VND"):
            assert expected in result["assistant_message"]
        for owner, session in (("two", "main"), ("one", "other")):
            answer = service.chat(session, "ngày 13-12 2026 á", "ACAD", db=db, owner=owner)
            assert not answer["tools"]
        assert all(args["symbol"] != "ACAD" for _, args in seen)
    engine.dispose()


@pytest.mark.parametrize("question", ["bạn nghĩ sao về abv", "đánh giá mã abv?", "nhận định về ABV"])
def test_opinion_requires_confirmed_symbol(monkeypatch, question):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda _: True)
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: pytest.fail("Chưa xác nhận mã"))
    result = instance.reply(question, "AAPL")
    assert not result["tools"] and "ABBV" in result["suggested_questions"]
    previous = [memory.compact(None, None, question, result["assistant_message"])]

    def execute(name, args):
        assert args["symbol"] == "ABBV"
        return {"symbol": "ABBV", "latest_session": "2026-12-16", "last_close": 110, "sma_20": 100, "volume": 1}

    monkeypatch.setattr(agent, "execute_tool", execute)
    answer = instance.reply("ABBV", "AAPL", memory=previous)
    assert "cao hơn" in answer["assistant_message"] and "10.0%" in answer["assistant_message"]


def test_unrelated_glossary_is_not_evidence():
    assert not retrieval.search_documents("bạn nghĩ sao về abv", "guide")["documents"]
    assert retrieval.search_documents("bạn nghĩ sao về RSI", "guide")["documents"]


def test_legacy_comparison_recovers_names_from_user_not_assistant():
    row = SimpleNamespace(tool_name="query_stock_data,query_stock_data",
                          tool_arguments='{"symbol":"AAPL"}',
                          user_message="so sánh aapl và fpt", assistant_message="MSFT giá 999")
    context = memory._row_context(row)
    assert [c["args"]["symbol"] for c in context["calls"]] == ["AAPL", "FPT"]
    resolved, _, _ = memory.resolve("ngày 13-12 2026 á", [context], "ACAD")
    assert "AAPL và FPT" in resolved and "MSFT" not in resolved


def test_forecast_followups_keep_other_slots():
    state = memory.compact("forecast_stock", json.dumps([
        {"symbol": "FPT", "model_name": "lstm", "horizon": 10}]))
    assert memory.resolve("còn MSFT thì sao?", [state], "ACAD")[0] == "Dự báo MSFT lstm 10 phiên"
    assert memory.resolve("còn arima thì sao?", [state], "ACAD")[0] == "Dự báo FPT arima 10 phiên"


def test_planner_can_pause_before_retrieval(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)

    def chat(messages, tools, deadline):
        assert "clarify_request" in [t["function"]["name"] for t in tools]
        return {"tool_calls": [{"name": "get_market_summary", "arguments": '{"symbol":"AAPL"}'},
                               {"name": "clarify_request", "arguments": '{"slot":"symbol"}'}]}

    monkeypatch.setattr(instance.llm, "chat", chat)
    monkeypatch.setattr(agent, "execute_tool", lambda *args: pytest.fail("Không chạy kế hoạch còn thiếu dữ kiện"))
    result = instance.reply("Công ty hôm nọ mình nói giờ thế nào?", "AAPL")
    assert result["pending"] == "symbol" and not result["tools"]


@pytest.mark.parametrize("message,day", [
    ("giá của nó hôm nay?", None), ("giá công ty đó hiện tại", None),
    ("giá của nó", "2026-12-15"), ("giá mã vừa rồi ngày 14.12", "2026-12-14"),
])
def test_pronoun_changes_time_independently_of_symbol(monkeypatch, message, day):
    instance = agent.StockAnalysisAgent()
    context = memory.compact("query_historical_price", '{"symbol":"BID","as_of":"2026-12-15"}')
    monkeypatch.setattr(agent, "execute_tool", lambda *a: {"error": "Chỉ kiểm tra tham số"})
    result = instance.reply(message, "ACAD", memory=[context])
    args = result["tools"][0]["tool_arguments"]
    assert args["symbol"] == "BID" and args.get("as_of") == day
    assert instance.reply(message, "ACAD")["clarification"]


def test_planner_may_not_silently_redirect_to_selected_symbol(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: {"tool_calls": [
        {"name": "get_market_summary", "arguments": '{"symbol":"MSFT"}'}]})
    monkeypatch.setattr(agent, "execute_tool", lambda *a: pytest.fail("Không tự thay bằng AAPL"))
    result = instance._llm_reply("Công ty đó giờ ra sao?", "AAPL")
    assert result["clarification"] and not result["tools"]


def test_free_form_comparison_reference_and_correction(monkeypatch):
    instance = agent.StockAnalysisAgent()

    def execute(name, args):
        return {"symbol": args["symbol"], "as_of": args.get("as_of"), "last_close": 100, "volume": 1000,
                "latest_session": "2026-12-14", "bars": 2, "change_pct": 0.02}

    monkeypatch.setattr(agent, "execute_tool", execute)
    result = instance.reply("Giúp mình đối chiếu Apple với FPT hôm 14.12 xem mã nào tăng mạnh hơn?", "ACAD")
    args = [t["tool_arguments"] for t in result["tools"]]
    assert args == [{"symbol": code, "as_of": "2026-12-14"} for code in ("AAPL", "FPT")]
    pair = memory.compact("query_historical_price,query_historical_price", json.dumps(args))
    assert instance.reply("giá mã thứ hai", "ACAD", memory=[pair])["tools"][0]["tool_arguments"] == args[1]
    assert instance.reply("mã đầu tiên", "ACAD", memory=[pair])["tools"][0]["tool_arguments"] == args[0]
    unclear = instance.reply("giá của nó?", "ACAD", memory=[pair])
    assert not unclear["tools"] and unclear["suggested_questions"] == ["AAPL", "FPT"]
    pending = memory.compact(None, '{"pending":"symbol"}', "giá của nó?")
    chosen = instance.reply("FPT", "ACAD", memory=[pending, pair])
    assert chosen["tools"][0]["tool_arguments"] == args[1]
    changed = instance.reply("giá không phải FPT mà là BID ngày 14.12", "ACAD")
    assert changed["tools"][0]["tool_arguments"] == {"symbol": "BID", "as_of": "2026-12-14"}


@pytest.mark.parametrize("question", ["giải thích dễ hiểu hơn",
                                      "Giải thích lãi kép bằng ví dụ đơn giản, không cần tra giá cổ phiếu"])
def test_general_conversation_keeps_actual_history(monkeypatch, question):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    context = [memory.compact(None, None, "Giải thích lãi kép", "Lãi được cộng vào vốn.")]

    def chat(messages, tools, deadline):
        assert messages[1] == {"role": "user", "content": "Giải thích lãi kép"}
        assert messages[2] == {"role": "assistant", "content": "Lãi được cộng vào vốn."}
        assert json.loads(messages[-1]["content"])["question"] == question
        return {"content": "Ví dụ, với lãi 10% và vốn 100 đồng, sau năm đầu lãi được cộng vào vốn."}

    monkeypatch.setattr(instance.llm, "chat", chat)
    monkeypatch.setattr(agent, "execute_tool", lambda *a: pytest.fail("No tool needed"))
    result = instance.reply(question, "ACAD", memory=context)
    assert result["answer_source"] == "llm" and result["tool_count"] == 0
    assert "Ví dụ" in result["assistant_message"]


def test_unverified_model_text_cannot_replace_prices(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: {"content": "AAPL giá 999 USD"})
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: {
        "symbol": args["symbol"], "close": 100, "volume": 20, "change_pct": -0.01,
        "latest_session": conversation.today_vn().isoformat()})
    result = instance.reply("giá AAPL", "ACAD")
    assert result["tools"] and "100.00 USD" in result["assistant_message"]
    assert "999" not in result["assistant_message"]


def test_provider_failure_retains_offline_tools(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)

    def fail(*a, **kw):
        raise TimeoutError

    monkeypatch.setattr(instance.llm, "chat", fail)
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: {
        "symbol": args["symbol"], "close": 100, "volume": 20, "change_pct": 0,
        "latest_session": conversation.today_vn().isoformat()})
    result = instance.reply("giá FPT", "ACAD")
    assert result["answer_source"] == "local"
    assert result["tools"][0]["tool_arguments"]["symbol"] == "FPT"


def test_planner_history_is_bounded_chronological():
    captured = []
    llm = SimpleNamespace(chat=lambda messages, *a, **kw: captured.extend(messages) or {})
    turns = [{"args": {}, "tools": [], "user_message": str(i), "assistant_message": f"answer {i}"}
             for i in range(8)]
    orchestration.plan_with_gemini(llm, "question", "AAPL", turns, "system", 10**12)
    assert [m["content"] for m in captured[1:-1:2]] == ["3", "2", "1", "0"]
    assert "answer 4" not in str(captured)


def test_general_reply_does_not_require_storage_catalog(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(agent, "stored_symbols", lambda: pytest.fail("General chat must not scan MinIO"))
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: {"content": "Hãy xem vốn như một hạt giống."})
    assert instance.reply("giải thích lãi kép", "ACAD")["answer_source"] == "llm"


def test_general_provider_timeout_is_not_reported_as_misunderstanding(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)

    def fail(*a, **kw):
        raise TimeoutError

    monkeypatch.setattr(instance.llm, "chat", fail)
    result = instance.reply("giải thích lãi kép", "ACAD")
    assert "chưa phản hồi" in result["assistant_message"]
    assert "chưa hiểu" not in result["assistant_message"]


def test_model_selected_forecast_slots_survive_plan_merge():
    plan = orchestration.merge_plan([], [("forecast_stock", {
        "symbol": "FPT", "model_name": "arima", "horizon": 10})], "dùng cách đó cho mã này", "FPT")
    assert plan == [("forecast_stock", {"symbol": "FPT", "model_name": "arima", "horizon": 10})]


@pytest.mark.parametrize("message", ["còn hôm qua thì sao?", "ý mình là ngày 16.12.2026 nhé",
                                     "đổi sang 16/12/2026", "what about yesterday?"])
def test_date_retry_after_failed_turn_keeps_both_symbols(message, monkeypatch):
    # Mô phỏng lịch sử cũ của web. Lượt sửa ngày đầu chưa lấy được dữ liệu.
    context = [
        memory.compact(None, None, "ngày 31/11/2026 á", "Chưa hiểu"),
        memory.compact("query_stock_data,query_stock_data", '[{"symbol":"MSFT"},{"symbol":"VCB"}]'),
    ]
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: {"error": "Chưa có giá"})
    result = agent.StockAnalysisAgent().reply(message, "ACAD", memory=context)
    assert [trace["tool_arguments"] for trace in result["tools"]] == [
        {"symbol": s, "as_of": "2026-12-16"} for s in ("MSFT", "VCB")]


def test_switch_from_pair_to_one_keeps_date():
    state = memory.compact("query_historical_price,query_historical_price", json.dumps([
        {"symbol": s, "as_of": "2026-12-13"} for s in ("AAPL", "FPT")]))
    assert memory.resolve("còn MSFT thì sao?", [state], "ACAD")[0] == "Giá MSFT 2026-12-13"


def test_forecast_horizon_change_keeps_model_and_symbol():
    state = memory.compact("forecast_stock", '{"symbol":"FPT","model_name":"arima","horizon":5}')
    assert memory.resolve("còn 10 phiên thì sao?", [state], "ACAD")[0] == "Dự báo FPT arima 10 phiên"


def test_explicit_new_ticker_overrides_stale_planner_choice(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(instance.llm, "chat", lambda *a, **kw: {"tool_calls": [
        {"name": "get_market_summary", "arguments": '{"symbol":"AAPL"}'}]})
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: {"error": "Chưa có giá"})
    context = [memory.compact("get_market_summary", '{"symbol":"AAPL"}')]
    result = instance.reply("Giá FPT", "ACAD", memory=context)
    assert [trace["tool_arguments"]["symbol"] for trace in result["tools"]] == ["FPT"]
