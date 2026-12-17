import pytest

from app.agent import agent
from app.agent.conversation import today_vn
from app.api.v1.endpoints import health


# Bài kiểm thử yêu cầu expected nằm trong result['assistant_message'].
@pytest.mark.parametrize(("question", "expected"), [
    ("RSI là gì?", "0–100"),
    ("RSI 54,24 của AAPL có nghĩa là gì?", "54,24 nằm trong vùng trung tính"),
    ("RSI 70 nghĩa là gì?", "vùng cao"),
    ("RSI -2 nghĩa là gì?", "kiểm tra lại"),
    ("SMA và EMA khác nhau thế nào?", "trọng số"),
    ("Đúng hướng 52% nghĩa là ngày mai có 52% khả năng tăng à?", "không phải xác suất"),
    ("Drawdown là gì?", "25%"),
    ("drawdown trong backtest là gì", "25%"),
    ("cách tính MDD trong mô phỏng", "120 − 90"),
    ("trong backtest, winrate nghĩa là sao?", "giao dịch kết thúc có lãi"),
    ("RSI trong backtest là gì?", "0–100"),
    ("giải thích trượt giá khi backtest", "khớp lệnh"),
    ("phí giao dịch trong mô phỏng tính thế nào?", "1.000 đồng"),
    ("mua và giữ là sao?", "đầu kỳ"),
    ("explain Sharpe ratio in backtesting", "phi rủi ro"),
    ("Gia dong cua la gi?", "kết thúc phiên"),
    ("Giá chốt phiên là gì?", "kết thúc phiên"),
    ("Dữ liệu qua những tầng nào trong Lakehouse?", "Silver"),
    ("MAE là gì?", "2 USD"),
])
def test_local_glossary(monkeypatch, question, expected):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: pytest.fail("Unexpected LLM fallback"))
    result = instance.reply(question, "AAPL")
    assert result["answer_source"] == "local"
    assert [tool["tool_name"] for tool in result["tools"]] == ["get_public_guide"]
    assert expected in result["assistant_message"]


def test_unknown_backtest_term_never_starts_simulation():
    result = agent.StockAnalysisAgent().reply("XYZQ trong backtest là gì?", "AAPL")
    assert result["clarification"] and not result["tools"]
    assert "tên chỉ số" in result["assistant_message"]


# Bài kiểm thử yêu cầu result['tool_count'] bằng 2.
@pytest.mark.parametrize("question", ["RSI gần nhất của AAPL là bao nhiêu?", "Giải thích RSI của AAPL"])
def test_indicator_question_uses_market_tools(monkeypatch, question):
    # Bài kiểm thử yêu cầu args['symbol'] bằng 'AAPL'.
    def fake_tool(name, args):
        assert args["symbol"] == "AAPL"
        common = {"symbol": "AAPL", "latest_session": today_vn().isoformat()}
        if name == "query_stock_data":
            return {**common, "last_close": 100, "volume": 500}
        return {**common, "rsi": 54.23948}

    monkeypatch.setattr(agent, "execute_tool", fake_tool)
    result = agent.StockAnalysisAgent().reply(question, "FPT")
    assert "54,24" in result["assistant_message"]
    assert "None" not in result["assistant_message"]
    assert result["tool_count"] == 2


# Bài kiểm thử yêu cầu health._layer_counts_snapshot() bằng (empty, 'ready').
def test_pending_counts_are_distinct_from_empty_layers(monkeypatch):
    empty = dict(bronze=0, silver=0, gold=0)
    monkeypatch.setattr(health, "_schedule_refresh", lambda: None)
    monkeypatch.setattr(health, "_counts_cache", {"value": None, "expires_at": 0})
    assert health._layer_counts_snapshot() == (empty, "pending")
    health._counts_cache["value"] = empty
    assert health._layer_counts_snapshot() == (empty, "stale")
    health._counts_cache["expires_at"] = float("inf")
    assert health._layer_counts_snapshot() == (empty, "ready")
