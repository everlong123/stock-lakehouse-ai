"""Kiểm tra các giới hạn của Agent bằng dữ liệu giả, không gọi Gemini thật."""
import json
import time
from unittest.mock import Mock

import numpy as np
import pytest

from app.agent import learning, orchestration, review, semantic, usage
from app.agent.conversation import today_vn
from app.agent.evidence import INVALID
from app.core.config import settings
from scripts.benchmark_agent import grade


def test_coverage_distinguishes_extra_from_missing_calls():
    calls = [("query_stock_data", {"symbol": "BID"}), ("calculate_indicators", {"symbol": "BID"})]
    result = grade(calls, ["query_stock_data"], ["BID"], {})
    assert result["covered"] and not result["routing"]
    assert not grade(calls, ["query_stock_data"]*2, ["BID", "VCB"], {})["covered"]


def failed(name="get_market_summary", error="mất kết nối"):
    return {"tool_name": name, "tool_arguments": {"symbol": "FPT"},
            "tool_result": {"error": error}, "error": error}


@pytest.mark.parametrize("option", [{"option": "1"}, {"option": "0"}, {"option": "9"},
                                    {"option": "1", "symbol": "AAPL"}])
def test_followup_is_bound_to_original_symbol(option):
    llm = Mock()
    llm.chat.return_value = {"tool_calls": [{"name": "choose_followup", "arguments": json.dumps(option)}]}
    traces = [failed()]
    execute = Mock(return_value={"symbol": "FPT", "latest_session": str(today_vn()),
                                 "last_close": 100, "volume": 1})
    assert review.review(llm, "Giá FPT", traces, execute, time.monotonic()+5) == 1
    assert "mất kết nối" not in llm.chat.call_args.args[0][1]["content"]
    if option == {"option": "1"}:
        execute.assert_called_once_with("query_stock_data", {"symbol": "FPT"})
        assert review.recovered(traces[0], traces)
        assert not review.alternatives(traces)
    else:
        execute.assert_not_called()


def test_no_retry_on_invalid_or_expired():
    assert not review.alternatives([failed(error=INVALID), failed("forecast_stock"), failed("query_historical_price")])
    assert not review.review(None, "", [failed()], None, time.monotonic())
    assert not review.review(None, "", [failed()]*6, None, time.monotonic()+10)
    assert review.missing_symbols(["BID", "FPT"], [("query_stock_data", {"symbol": "FPT"})]) == ["BID"]


def test_similar_phrases_need_confirmation(monkeypatch):
    monkeypatch.setattr(semantic, "encode", lambda texts, **kw: np.array([[1.], [.96], [.95]])[:len(texts)])
    learned = {"con chim xanh": "FPT"}
    assert learning._neighbor("chim mau xanh", learned) == "FPT"
    learned["chim mau vang"] = "BID"
    assert learning._neighbor("chim mau xanh", learned) is None
    assert learning._neighbor("chim mau xanh #", learned) is None


def test_disable_embeddings(monkeypatch):
    monkeypatch.setenv("ANCHOR_E5", "0")
    assert semantic.encode(["giá"]) is None


def test_trend_only_avoids_unsolicited_news():
    message = "Dạo này xu hướng của VCB thế nào?"
    assert orchestration.deep_request(message)
    required = orchestration.required_calls(message, "VCB")
    plan = orchestration.merge_plan(required, [("market_news", {"topic": "VCB"})], message, "VCB")
    assert [n for n, _ in plan] == ["query_stock_data", "calculate_indicators"]
    assert all(args["symbol"] == "VCB" for _, args in plan)


def test_request_cost_isolation(monkeypatch):
    monkeypatch.setattr(settings, "agent_input_usd_per_million", 1.)
    monkeypatch.setattr(settings, "agent_output_usd_per_million", 2.)

    @usage.track
    def ask(model, metadata):
        usage.record(model, metadata)
        return {}

    tokens = {"promptTokenCount": 6, "candidatesTokenCount": 3, "thoughtsTokenCount": 4}
    assert ask(settings.gemini_model, tokens)["usage"] == {
        "responses": 1, "input_tokens": 6, "output_tokens": 7, "estimated_usd": 20/1e6}
    assert "estimated_usd" not in ask("other", tokens)["usage"]
    assert "estimated_usd" not in ask(settings.gemini_model, None)["usage"]
    monkeypatch.setattr(settings, "agent_input_usd_per_million", None)
    assert "estimated_usd" not in ask(settings.gemini_model, tokens)["usage"]
