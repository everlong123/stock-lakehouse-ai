"""Integration checks without provider credentials or network access."""
import json
import time
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.testclient import TestClient

from app.agent import agent, evidence, memory, orchestration, retrieval
from app.agent.conversation import today_vn
from app.agent.llm_client import _clean_schema
from app.agent.tool_registry import execute_tool
from app.api.v1.endpoints import agent as endpoint
from scripts.evaluate_agent import evaluate


# Trong thân hàm có lời gọi retrieval._index.cache_clear().
@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    monkeypatch.setattr(agent.LLMClient, "chat", lambda *a, **kwargs: pytest.fail("Unexpected Gemini call"))
    retrieval._index.cache_clear()
    yield
    retrieval._index.cache_clear()


# Bài kiểm thử yêu cầu report['mrr@3'] lớn hơn hoặc bằng 0.9.
def test_benchmark():
    report = evaluate()
    assert not report["failures"] and report["hit@3"] == 1
    assert report["mrr@3"] >= 0.9


# assert yêu cầu điều kiện not instance.reply('còn ZZZZZ?', 'FPT', memory=context)['tools'] đúng để phép
# kiểm tra này đạt.
def test_followup_switch_keeps_date_but_not_unknown_symbol(monkeypatch):
    context = [{"tools": ["query_historical_price"], "args": {"symbol": "AAPL", "as_of": "2026-11-20"}}]
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(agent, "execute_tool", lambda n, a: {"error": "unavailable"})
    result = instance.reply("còn MSFT thì sao?", "FPT", memory=context)
    assert result["tools"][0]["tool_arguments"] == {"symbol": "MSFT", "as_of": "2026-11-20"}
    assert not instance.reply("còn ZZZZZ?", "FPT", memory=context)["tools"]


# assert yêu cầu điều kiện not news['documents'] đúng để phép kiểm tra này đạt.
def test_historical_news_cutoff_and_summary():
    quote_day = (today_vn() - timedelta(days=3)).isoformat()
    news = {"kind": "news", "documents": [{"published": datetime.now(UTC).isoformat()}]}
    traces = [
        {"tool_name": "query_historical_price", "tool_arguments": {"symbol": "AAPL"},
         "tool_result": {"latest_session": quote_day}, "error": None},
        {"tool_name": "search_documents", "tool_arguments": {"symbol": "AAPL"},
         "tool_result": news, "error": None},
    ]
    evidence.reconcile(traces)
    assert not news["documents"]
    llm = SimpleNamespace(chat=lambda *a, **kw: {
        "content": "Vào phiên gần nhất, giá giảm [E1]. Tôi không có dự báo."
    })
    assert orchestration.generate(llm, "Giá AAPL hôm qua", {"E1": "Giá giảm"}, time.monotonic() + 10) == (
        "Vào phiên được tra cứu, giá giảm [E1]."
    )


# Bài kiểm thử yêu cầu 'AAPL' nằm trong doc['source'].
def test_news_and_reports(monkeypatch):
    # Kết quả là từ điển với các khóa như title, url, published.
    def row(days, title):
        return {"title": title, "url": "https://vnexpress.net/article",
                "published": format_datetime(datetime.now(UTC) - timedelta(days=days))}

    feed = [row(0, "Apple báo lãi"), row(10, "Apple giảm giá"), row(1, "Tesla giảm giá")]
    monkeypatch.setattr(retrieval, "market_news", lambda limit: {"rows": feed})
    hits = retrieval.search_documents("Giảm giá", "news", "AAPL")
    assert [d["text"] for d in hits["documents"]] == ["Apple báo lãi"]
    assert len(retrieval.search_documents("tin tức hôm nay", "news")["documents"]) == 2
    assert retrieval._index.cache_info().hits == 1
    monkeypatch.setattr(retrieval, "get_income_statement", lambda s: {"data": [
        {"symbol": s, "period": "2026-01-01", "net_income": 100, "eps": float("nan")},
        {"symbol": "MSFT", "period": "2026-01-01", "net_income": 777},
    ]})
    doc, = retrieval.search_documents("lợi nhuận", "report", "AAPL")["documents"]
    assert "100" in doc["text"] and "nan" not in doc["text"]
    assert "AAPL" in doc["source"]


# assert yêu cầu điều kiện execute_tool('screen_prospects', {'horizon': 7})['error'] đúng để phép kiểm tra
# này đạt.
def test_gemini_numeric_enum_validated_only_in_backend():
    wire = _clean_schema({"properties": {"horizon": {"type": "integer", "enum": [1, 5]}}})
    horizon = wire["properties"]["horizon"]
    assert "enum" not in horizon and "[1, 5]" in horizon["description"]
    assert execute_tool("screen_prospects", {"horizon": 7})["error"]


# Kết quả là từ điển với các khóa như symbol, latest_session, close, volume.
def quote(**extra):
    return {"symbol": "AAPL", "latest_session": today_vn().isoformat(),
            "close": 100, "volume": 20, "change_pct": -0.01, **extra}


# Kết quả là từ điển với các khóa như symbol, model_name, horizon, target_timestamp.
def forecast(**extra):
    return {"symbol": "AAPL", "model_name": "lstm", "horizon": 10,
            "target_timestamp": (today_vn() + timedelta(days=14)).isoformat(),
            "forecast_available": True, "reference_close": 100, "latest_predicted": 105, **extra}


# assert yêu cầu điều kiện evidence.validate('forecast_stock', args, forecast(**changes))['error'] đúng để
# phép kiểm tra này đạt.
@pytest.mark.parametrize("changes", [
    {"forecast_available": False}, {"reference_close": 0}, {"symbol": "MSFT"}, {"horizon": 5},
    {"model_name": "arima"}, {"target_timestamp": "2020-01-01"}, {"latest_predicted": float("nan")},
    {"band_high": 90, "band_low": 110}, {"predicted_return": -0.5},
])
def test_forecast_rejection(changes):
    args = orchestration.forecast_args("dự báo LSTM 10 phiên tới", "AAPL")
    assert evidence.validate("forecast_stock", args, forecast()) == forecast()
    assert evidence.validate("forecast_stock", args, forecast(**changes))["error"]


# Cho hai lần truy xuất chờ nhau ở cùng một điểm để kiểm tra chúng thực sự chạy song song, rồi thử
# trường hợp hai nguồn trả giá mốc khác nhau.
def test_parallel_retrieval_reconciles_conflicting_anchors():
    barrier = Barrier(2, timeout=2)

    # Điều kiện name == 'get_market_summary' quyết định nhánh nào cung cấp giá trị trả về.
    def execute(name, args):
        barrier.wait()
        return quote() if name == "get_market_summary" else forecast(reference_close=200)

    plan = orchestration.required_calls("giá và dự báo LSTM AAPL 10 phiên", "AAPL")
    traces = orchestration.retrieve(plan, execute, 3)
    assert len(traces) == 2 and all(t["error"] == evidence.INVALID for t in traces)


# assert yêu cầu điều kiện result['planner'] == 'gemini' and result['answer_source'] == 'llm' đúng để phép
# kiểm tra này đạt.
def test_planner_and_generator_are_separate(monkeypatch):
    instance = agent.StockAnalysisAgent()
    calls = []

    # Bài kiểm thử yêu cầu 'internal' nằm ngoài str(messages).
    def chat(messages, tools, deadline):
        body = json.loads(messages[-1]["content"])
        if tools:
            assert len(body["recent_tools_newest_first"]) == 4
            calls.append("plan")
            return {"tool_calls": [
                {"name": "unknown", "arguments": "{}"},
                {"name": "get_market_summary", "arguments": '{"symbol":"MSFT"}'},
                {"name": "calculate_indicators", "arguments": '{"symbol": "AAPL","a":[]}'},
                {"name": "search_documents", "arguments": '{"kind":"news","limit":200}'},
            ]}
        calls.append("generate")
        assert list(body["evidence"]) == ["E1", "E2"]
        assert "internal" not in str(messages)
        return {"content": "Giá giảm, chưa đủ căn cứ xác định nguyên nhân. [E1] [E2]"}

    # assert yêu cầu điều kiện name == 'search_documents' and args['limit'] == 3 đúng để phép kiểm tra này
    # đạt.
    def execute(name, args):
        assert args["symbol"] == "AAPL"
        if name == "get_market_summary":
            return quote(internal="internal")
        assert name == "search_documents" and args["limit"] == 3
        return {"kind": "news", "symbol": "AAPL", "documents": [{
            "text": "Apple công bố báo cáo", "source": "VnExpress Kinh doanh",
            "published": datetime.now(UTC).isoformat(), "url": "https://vnexpress.net/example",
        }]}

    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(instance.llm, "chat", chat)
    monkeypatch.setattr(agent, "execute_tool", execute)
    result = instance.reply("Tại sao AAPL giảm và tin tức nào liên quan?", "FPT",
                            memory=[{"args": {}, "tools": []}] * 8,
                            on_evidence=lambda text: calls.append("facts"))
    assert calls == ["plan", "facts", "generate"]
    assert result["planner"] == "gemini" and result["answer_source"] == "llm"
    assert "100.00 USD" in result["assistant_message"] and result["tool_count"] == 2


# Bài kiểm thử yêu cầu '105' nằm ngoài result['assistant_message'].
@pytest.mark.parametrize("fault", ["stale", "blocked", "timeout"])
def test_fallback_without_generation(monkeypatch, fault):
    instance = agent.StockAnalysisAgent()
    calls = []

    # Kết quả là từ điển với khóa tool_calls.
    def chat(*args, **kwargs):
        calls.append(True)
        if fault == "timeout":
            raise TimeoutError
        return {"tool_calls": []}

    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(instance.llm, "chat", chat)
    monkeypatch.setattr(agent, "execute_tool", lambda n, a: {
        "stale": quote(latest_session="2000-01-01"), "blocked": forecast(forecast_available=False),
        "timeout": quote(),
    }[fault])
    # Python xét fault == 'blocked' rồi chỉ tính nhánh được chọn để gán cho query.
    query = "Phân tích sâu dự báo LSTM AAPL 10 phiên" if fault == "blocked" else "Phân tích sâu giá AAPL"
    result = instance.reply(query)
    assert len(calls) == 1 and result["answer_source"] == "local"
    assert ("100.00" in result["assistant_message"]) == (fault == "timeout")
    assert "105" not in result["assistant_message"]


# Kiểm tra rằng câu trả lời chứa thông tin vượt quá bằng chứng bị bộ kiểm tra từ chối.
@pytest.mark.parametrize("text", ["Giá 999 [E1]", "Giá tăng [E1]", "Nên mua [E1]", "Xem [E9]",
                                  "Giá giảm vì tin [E1]", "Tin chưa kiểm chứng"])
def test_unsupported_summary(text):
    assert not evidence.checked_summary(text, {"E1": "Thay đổi so với phiên trước -1.00%."})


# Bài kiểm thử yêu cầu memory.read_context(repo, 'main')[0]['args']['symbol'] bằng 'two'.
def test_redis_cache_scoped_and_optional(monkeypatch):
    cache = {}
    monkeypatch.setattr(memory.settings, "agent_redis_url", "redis://test")
    monkeypatch.setattr(memory, "_client", lambda url: SimpleNamespace(
        mget=lambda keys: [cache.get(k) for k in keys],
        setex=lambda k, ttl, v: cache.update({k: v})))
    repo = SimpleNamespace(owner="one", recent_ids=lambda session: [(1, None)])

    # Tạo một lượt gọi công cụ mẫu gắn với chủ cuộc trò chuyện để kiểm tra cách nạp lịch sử.
    def load(session, ids=None):
        return [SimpleNamespace(id=1, tool_name="get_market_summary",
                                tool_arguments=json.dumps({"symbol": repo.owner, "query": "private"}))]

    repo.recent_tools = load
    first = memory.read_context(repo, "main")
    assert first[0]["args"] == {"symbol": "one"}
    repo.recent_tools = lambda *a: pytest.fail("cache miss")
    assert memory.read_context(repo, "main") == first
    repo.owner = "two"
    repo.recent_tools = load
    assert memory.read_context(repo, "main") != first
    assert len(cache) == 2
    monkeypatch.setattr(memory, "_client", lambda url: None)
    assert memory.read_context(repo, "main")[0]["args"]["symbol"] == "two"


# Bài kiểm thử yêu cầu response.headers['content-encoding'] bằng 'identity'.
def test_stream_rejects_anonymous_and_orders_events(monkeypatch):
    app = FastAPI()
    app.add_middleware(GZipMiddleware, minimum_size=1)
    app.include_router(endpoint.router)

    # Kết quả là từ điển với khóa assistant_message.
    def fake_chat(*args, **kwargs):
        kwargs["on_evidence"]("Đã xác minh")
        return {"assistant_message": "Đã xác minh [E1]"}

    # Python chạy phần thụt vào bên dưới khi database được gọi.
    def database():
        yield None

    app.dependency_overrides[endpoint.get_agent_service] = lambda: SimpleNamespace(chat=fake_chat)
    monkeypatch.setattr(endpoint, "get_db", database)
    body = {"message": "tra cứu", "session_id": "main"}
    with TestClient(app) as client:
        assert client.post("/agent/chat/stream", json=body).status_code == 401
        response = client.post("/agent/chat/stream", headers={"X-Anchor-Chat": str(uuid4())}, json=body)
        assert response.headers["content-encoding"] == "identity"
        assert [json.loads(line) for line in response.iter_lines()] == [
            {"evidence": "Đã xác minh"}, {"data": {"assistant_message": "Đã xác minh [E1]"}}]
