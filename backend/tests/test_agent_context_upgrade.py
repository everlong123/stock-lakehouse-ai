"""Hội thoại qua nhiều lượt dùng cơ sở dữ liệu tạm, không kết nối Gemini hay thị trường."""
import json

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.agent import agent, backtest_context, evidence, intent, learning, memory
from app.agent.finance_guide import guide_request
from app.agent.tools.system_tools import get_public_guide
from app.backtesting.engine import BacktestEngine
from app.database.repositories.conversation_repository import ConversationRepository
from app.services import agent_service
from scripts.audit_agent import audit_threads
from tests.conftest import make_ohlcv

ARGS = {"symbol": "AMZN", "strategy": "ma_crossover", "initial_capital": 500}
RUN = {**ARGS, "total_return": -.10, "final_capital": 450, "benchmark_return": .15,
       "start_date": "2021-01-05", "end_date": "2023-11-30", "number_of_trades": 3,
       "maximum_drawdown": -.37, "win_rate": 1/3, "sharpe_ratio": -.22}


@pytest.fixture
def setup(monkeypatch):
    # Giữ nguyên đường đọc và ghi lịch sử thật. Thay nguồn số liệu bằng kết quả biết trước.
    def execute(name, args):
        if name == "get_public_guide":
            return get_public_guide(**args)
        assert name == "run_backtest", (name, args)
        return {**RUN, **args, "final_capital": args["initial_capital"] * .90}

    monkeypatch.setattr(agent, "execute_tool", execute)
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    monkeypatch.setattr(agent.LLMClient, "is_configured", lambda _: False)
    monkeypatch.setattr(memory.settings, "agent_redis_url", "")
    monkeypatch.setattr(agent_service, "check_database_connection", lambda: True)
    with Session(create_engine("sqlite://")) as db:
        db.execute(text("""CREATE TABLE agent_conversations (
            id INTEGER PRIMARY KEY, owner_hash TEXT, session_id TEXT, user_message TEXT,
            assistant_message TEXT, tool_name TEXT, tool_arguments TEXT, tool_result TEXT,
            feedback TEXT, feedback_reason TEXT, feedback_at DATETIME, selected_symbol TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"""))
        service = agent_service.AgentService()

        def ask(question, session="main"):
            response = service.chat(session, question, "BID", db=db, owner="one")
            assert response["message_id"]
            return response

        yield ask, ConversationRepository(db, "one")


@pytest.mark.parametrize("fragment", ["1 ngàng đồng", "100 USD và FPT", "100 USD hay 200", "5 năm"])
def test_incomplete_amount(setup, fragment):
    ask, _ = setup
    ask("Backtest AMZN với 500 USD")
    result = ask("Tăng vốn lên " + fragment)
    assert not result["tools"] and "số vốn" in result["assistant_message"]


@pytest.mark.parametrize("request_text, expected", [
    ("tăng vốn lên gấp 1,5 lần", 750), ("gấp ba vốn", 1500),
    ("gấp 4 lần số vốn", 2000), ("tăng vốn lên gấp 0", None),
    ("gấp đôi lợi nhuận", None), ("đừng tăng gấp ba vốn", None),
])
def test_scale_only_the_capital(setup, request_text, expected):
    ask, _ = setup
    ask("Backtest AMZN với 500 USD")
    result = ask(request_text)
    if expected is None:
        assert not result["tools"]
    else:
        assert result["tools"][0]["tool_arguments"] == {**ARGS, "initial_capital": expected}


def test_explicit_request_takes_precedence(setup, monkeypatch):
    ask, _ = setup
    ask("Backtest AMZN với 500 USD")
    # Ngay cả khi bộ tìm gần nghĩa luôn đề xuất sai, lệnh đổi chiến lược vẫn phải chạy.
    monkeypatch.setattr(intent, "nearest", lambda *_: "summary")
    changed = ask("chuyển chiến lược sang RSI nhé")
    assert changed["tools"][0]["tool_arguments"] == {**ARGS, "strategy": "rsi_strategy"}
    answer = ask("Tại sao tỷ lệ thắng cao mà vẫn thua mua và giữ?")
    assert "33,33%" in answer["assistant_message"] and "575,00 USD" in answer["assistant_message"]
    assert "575,00 USD" in ask("nếu mua rồi không bán thì sao?")["assistant_message"]
    assert guide_request("Vì sao thiếu dữ liệu của một số mã?") == ("coverage", None)
    assert guide_request("Vì sao thiếu dữ liệu của VCB?") is None


def test_mixed_slots_and_concepts(setup):
    ask, _ = setup
    ask("Backtest AMZN với 500 USD")
    changed = ask("Đổi sang VCB, vốn 1,5 triệu, theo RSI nhé")
    assert changed["tools"][0]["tool_arguments"] == {
        "symbol": "VCB", "strategy": "rsi_strategy", "initial_capital": 1_500_000}
    warning = ask("Giao dịch thật có đảm bảo không?")
    assert not warning["tools"] and "không bảo đảm" in warning["assistant_message"]
    answer = ask("Giải thích việc dùng giá phiên sau làm nhãn khi huấn luyện")
    assert answer["tools"][0]["tool_arguments"] == {"topic": "leakage"}
    assert "đáp án" in answer["assistant_message"]


def test_real_timestamp_format():
    result = {**RUN, "start_date": "2021-01-05 14:30:00+00:00", "end_date": "2023-11-30T14:30:00Z"}
    assert backtest_context.snapshot(json.dumps([result]), ARGS) == RUN
    result["end_date"] = "2023-11-30 25:60:00+00:00"
    assert backtest_context.snapshot(json.dumps([result]), ARGS) is None


def test_saved_context_and_currency(setup):
    ask, repo = setup
    first = ask("Backtest AMZN với 500 USD")
    answer = ask("So với mua và giữ thì sao?")
    assert not answer["tools"]
    for value in ("AMZN", "450,00 USD", "575,00 USD", "thấp hơn 25,00 điểm phần trăm"):
        assert value in answer["assistant_message"]
    assert memory.read_context(repo, "main")[0]["review_of"] == first["message_id"]
    assert "25%" in ask("Drawdown là gì?")["assistant_message"]
    assert "37,00%" in ask("Mức giảm từ đỉnh là bao nhiêu?")["assistant_message"]
    changed = ask("Đổi sang RSI")
    assert changed["tools"][0]["tool_arguments"] == {**ARGS, "strategy": "rsi_strategy"}
    other = ask("Còn VCB?")
    assert not other["tools"] and "VND" in other["assistant_message"]
    new = ask("5 triệu đồng")
    assert new["tools"][0]["tool_arguments"] == {
        "symbol": "VCB", "strategy": "rsi_strategy", "initial_capital": 5_000_000}
    assert not memory.read_context(ConversationRepository(repo.session, "other"), "main")
    assert not memory.read_context(repo, "new")
    repo.rate(new["message_id"], "down", None)
    assert not backtest_context.recent_run(memory.read_context(repo, "main"))


@pytest.mark.parametrize("change", [
    {"total_return": .01}, {"final_capital": float("nan")}, {"benchmark_return": float("inf")},
    {"symbol": "BID"}, {"initial_capital": 501}, {"strategy": "rsi_strategy"},
    {"number_of_trades": -1}, {"start_date": "2030-01-01"}, {"win_rate": 1.5}, {"maximum_drawdown": .2},
    {"end_date": "2999-01-01"}, {"win_rate": .5}, {"total_return_pct": 10},
    {"transaction_fee": -.01}, {"slippage": 5}, {"number_of_trades": 0},
])
def test_invalid_data(change):
    assert backtest_context.snapshot(json.dumps([{**RUN, **change}]), ARGS) is None
    assert evidence.validate("run_backtest", ARGS, {**RUN, **change}) == {"error": evidence.INVALID}


def test_invalid_first_answer_and_followup(setup, monkeypatch):
    ask, _ = setup
    monkeypatch.setattr(agent, "execute_tool", lambda *_: {**RUN, "final_capital": 900})
    result = ask("Backtest AMZN với 500 USD")
    assert result["assistant_message"] == evidence.INVALID
    assert result["tools"][0]["error"] and "900" not in str(result["tools"])
    assert "chưa xác minh" in ask("Lãi bao nhiêu?")["assistant_message"]


def test_net_profit_and_winning_trades(setup):
    ask, _ = setup
    ask("Backtest AMZN với 500 USD")
    assert "Lỗ 50,00 USD" in ask("Lãi bao nhiêu?")["assistant_message"]
    assert "1 lệnh có lãi" in ask("Thắng bao nhiêu lệnh?")["assistant_message"]


@pytest.mark.parametrize("strategy", ["RSI", "MA crossover"])
def test_engine_output(monkeypatch, strategy):
    # Giữ nguyên công cụ và bộ tính lãi lỗ. Chỉ thay nguồn giá bằng chuỗi có thể tái tạo.
    monkeypatch.setenv("HEAVY_WORKER_IN_PROCESS", "1")
    monkeypatch.setattr(BacktestEngine, "_load_ohlcv", lambda *_: make_ohlcv(300))
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    reply = agent.StockAnalysisAgent().reply(f"Backtest {strategy} AAPL với 750 USD", "MSFT")
    trace, = reply["tools"]
    assert trace["tool_name"] == "run_backtest" and not trace["error"]
    run = backtest_context.snapshot(json.dumps([trace["tool_result"]]), trace["tool_arguments"])
    assert run["symbol"] == "AAPL" and run["initial_capital"] == 750
    assert backtest_context.money(run["final_capital"], "USD") in reply["assistant_message"]


def test_thread_regressions(monkeypatch):
    # Các câu nối tiếp cũng phải hoạt động trên máy không có mô hình E5.
    monkeypatch.setenv("ANCHOR_E5", "0")
    report = audit_threads()
    assert report["complete"] == len(report["groups"]) == 5, report


def test_stale_result_and_gaps():
    run = {"tools": ["run_backtest"], "run_id": 41, "args": ARGS, "snapshot": RUN}
    follow = {"review_of": 41}
    for stop in ({"tools": ["get_market_summary"]}, {"review_of": 42}, {"tools": []}):
        assert not backtest_context.recent_run([follow, stop, run])
    assert not backtest_context.recent_run([follow] * 4 + [run])
    assert not backtest_context.recent_run([follow])
    assert not backtest_context.snapshot("[{", ARGS)
    assert not backtest_context.snapshot("[]", ARGS)
    for question in ("Tôi có nên mua và giữ không?", "Mức giảm từ đỉnh của VCB?", "Đừng tóm tắt"):
        assert not backtest_context.review(question, run)
    for field, question, missing in (("benchmark_return", "So với mua và giữ?", "thiếu"),
                                     ("maximum_drawdown", "Giảm từ đỉnh?", "thiếu"),
                                     ("win_rate", "Tỷ lệ thắng?", "Chưa đủ")):
        partial = {**run, "snapshot": {**RUN, field: None}}
        assert missing in backtest_context.review(question, partial)["assistant_message"]


def test_learning_predefined_topics_only(setup):
    ask, repo = setup
    ask("hụt đỉnh là gì?")
    taught = ask("ý mình là drawdown")
    assert "đã ghi nhớ" in taught["assistant_message"], taught
    other = ConversationRepository(repo.session, "other")
    assert not learning.rules(other.learned_arguments())
    reused = ask("giải thích hụt đỉnh", session="new")
    assert "25%" in reused["assistant_message"] and "đã dạy" in reused["assistant_message"]
    repo.rate(reused["message_id"], "down", None)
    assert not learning.rules(repo.learned_arguments())
    repo.rate(reused["message_id"], None, None)
    assert learning.rules(repo.learned_arguments()) == {"guide:hut dinh": "drawdown"}
    repo.delete_session("main")
    assert not learning.rules(repo.learned_arguments())


def test_approved_lessons():
    for topic, title in learning.GUIDE_NAMES.items():
        assert guide_request(title + " là gì?") == (topic, None)
    lesson = learning.resolve("ý mình là RAG", [{"user_message": "móc sách là gì?"}], {})
    assert lesson and not lesson.verified([{"tool_name": "get_public_guide", "tool_arguments": {"topic": "rag"},
                                           "tool_result": {"topic": "rag", "text": "tự viết"}}])
    assert not learning.resolve("ý mình là RAG", [{"user_message": "RSI là gì?"}], {})
    assert not learning.rules([(json.dumps([{learning.MARKER: ["guide:test", "fake"]}]), False)])


def test_local_examples(monkeypatch):
    # Giả lập máy không cài E5, thử tìm bằng các cụm ký tự và từ chối câu lạc đề.
    monkeypatch.setattr(intent.semantic, "encode", lambda *a, **kw: None)
    intent._index.cache_clear()
    try:
        assert intent.knowledge("Làm sao tránh cho mô hình biết trước đáp án") == "leakage"
        assert intent.knowledge("Vì sao hôm nay giá AMZN giảm?") is None
        assert intent.knowledge("Vì sao mặt trời mọc ở hướng đông?") is None
    finally:
        intent._index.cache_clear()


def test_suggestions(setup):
    ask, _ = setup
    for term in ("RAG", "MinIO", "ARIMA"):
        result = ask(f"{term} là gì?")
        assert result["tools"][0]["tool_arguments"]["topic"] == term.lower()
        for suggestion in result["suggested_questions"]:
            assert guide_request(suggestion)[0] != term.lower()
