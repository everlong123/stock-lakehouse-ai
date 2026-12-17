"""Regression coverage for the Vietnamese chat flow, without Gemini or live storage."""

from datetime import date

import pandas as pd
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.agent import agent, conversation, markets
from app.agent.tools.stock_tools import MarketService
from app.services import agent_service


# Trong thân hàm có lời gọi monkeypatch.setattr(MarketService, 'get_history', history).
@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(conversation, "today_vn", lambda: date(2026, 12, 16))
    monkeypatch.setattr(agent, "stored_symbols", lambda: frozenset())
    monkeypatch.setattr(markets, "gold_screen", lambda **kw: {"rows": []})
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


# Dù có Gemini và có lịch sử, mã chưa rõ không được biến thành mã trên màn hình hoặc mã cũ.
@pytest.mark.parametrize("question", [
    "giá của HK", "gia cua hk", "HK giá bao nhiêu?", "giá KS hôm qua", "giá 0700",
    "HK", "HK thì sao?", "giá của HK ngày 12.12", "giá của HK.",
    "giá mã zzzzz", "giá ZZZZZ ngày 12.12", "RSI của HK", "dự báo HK",
    "so sánh FPT và HK", "giá 9999.HK", "vì sao giá HK giảm?",
])
def test_unresolved_instrument_blocks_tools(monkeypatch, question):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    monkeypatch.setattr(agent, "execute_tool", lambda *a: pytest.fail("Không được tra mã thay thế"))
    memory = [{"tools": ["query_historical_price"], "args": {"symbol": "BID", "as_of": "2026-12-12"}}]
    result = instance.reply(question, "AAPL", memory=memory)
    assert result["clarification"] and not result["tools"]
    assert "AAPL" not in result["assistant_message"]


def test_market_clarification_keeps_date():
    instance = agent.StockAnalysisAgent()
    question = "giá của hk ngày 14.12"
    first = instance.reply(question, "AAPL")
    assert "Hồng Kông" in first["assistant_message"]
    assert "0700.HK" in first["suggested_questions"]
    memory = [{"tools": [], "args": {}, "user_message": question, "assistant_message": first["assistant_message"]}]
    for reply in ("cả thị trường", "thị trường Hồng Kông", "giá của thị trường HK"):
        market = instance.reply(reply, "AAPL", memory=memory)
        assert market["tools"][0]["tool_arguments"]["market"] == "HK"
        assert "Hang Seng" in market["assistant_message"]
    result = instance.reply("0700.hk", "AAPL", memory=memory)
    assert result["tools"][0]["tool_arguments"] == {"symbol": "0700.HK", "as_of": "2026-12-14"}


def test_switch_market_before_picking_instrument(monkeypatch):
    instance = agent.StockAnalysisAgent()
    monkeypatch.setattr(instance.llm, "is_configured", lambda: True)
    memory = []
    for message, key in [("giá HK", "HK"), ("giá VN", "VN"), ("US", "US"),
                         ("còn Việt Nam thì sao?", "VN"), ("Mỹ", "US"), ("Hong Kong", "HK")]:
        result = instance.reply(message, "AAPL", memory=memory)
        assert result["clarification"] and not result["tools"]
        assert markets.NAMES[key] in result["assistant_message"]
        assert "AAPL" not in str(result)
        assert set(result["suggested_questions"][-3:]) <= set(markets.GROUPS[key])
        memory = [{"user_message": message, "tools": [], "args": {}}]


def test_breadth_only_uses_one_session_and_market(monkeypatch):
    rows = [{"market": "VN", "session": "2026-12-14T00:00:00", "symbol": code, "return_1": value}
            for code, value in [("BID", 0.01), ("FPT", -0.02), ("VCB", 0), ("VIC", None), ("BID", 0.01)]]
    rows += [dict(rows[0], symbol="VHM", session="2026-12-13"), dict(rows[0], market="US", symbol="MSFT")]
    monkeypatch.setattr(markets, "gold_screen", lambda **kw: {"session": "2026-12-14", "rows": rows})
    instance = agent.StockAnalysisAgent()
    memory = [{"user_message": "giá VN ngày 14.12", "tools": [], "args": {}}]
    result = instance.reply("cả thị trường", "AAPL", memory=memory)
    assert "1 mã tăng, 1 mã giảm và 1 mã đứng giá" in result["assistant_message"]
    assert instance.reply("thị trường VN 13.12", "AAPL")["tools"][0]["error"]
    assert instance.reply("FPT", "AAPL", memory=memory)["tools"][0]["tool_arguments"]["as_of"] == "2026-12-14"


def test_index_requires_explicit_choice():
    instance = agent.StockAnalysisAgent()
    assert not instance.reply("chỉ số Mỹ")["tools"]
    assert "VN-Index" in instance.reply("VNINDEX")["assistant_message"]
    assert agent.execute_tool("get_market_index", {}).get("error")
    result = instance.reply("Dow Jones ngày 14.12")
    assert "điểm" in result["assistant_message"]
    assert result["tools"][0]["tool_arguments"]["symbol"] == "^DJI"
    memory = [{"tools": ["query_historical_price"], "args": {"symbol": "^DJI"}}]
    assert "điểm" in instance.reply("còn 15.12?", memory=memory)["assistant_message"]


def test_dated_market_suggestions_round_trip():
    instance = agent.StockAnalysisAgent()
    options = instance.reply("US ngày 14.12")["suggested_questions"]
    overview = instance.reply(options[0])["tools"][0]
    assert overview["tool_arguments"] == {"market": "US", "as_of": "2026-12-14"}
    indexes = instance.reply(options[1])["suggested_questions"]
    assert instance.reply(indexes[0])["tools"][0]["tool_arguments"] == {"symbol": "^GSPC", "as_of": "2026-12-14"}


def test_market_uses_latest_local_session_unless_date_is_explicit(monkeypatch):
    # Phiên mới nhất mới có châu Á. Chỉ được lùi ngày nếu người dùng chưa chọn ngày.
    def snapshots(session, limit):
        day = session.isoformat() if session else "2026-12-16"
        rows = [{"market": "US", "symbol": "MSFT", "session": day, "return_1": 0.01}]
        return {"session": day, "sessions": ["2026-12-16", "2026-12-15"],
                "rows": rows if day == "2026-12-15" else []}

    monkeypatch.setattr(markets, "gold_screen", snapshots)
    instance = agent.StockAnalysisAgent()
    result = instance.reply("tổng quan thị trường US")
    assert result["tools"][0]["tool_result"]["session"] == "2026-12-15"
    memory = [{"tools": ["market_breadth"], "args": {"market": "US"}}]
    result = instance.reply("còn 16.12?", memory=memory)
    assert result["tools"][0]["error"] and "2026-12-16" in result["assistant_message"]


@pytest.mark.parametrize("key", sorted(markets.GROUPS))
def test_explicit_market_uses_same_group_as_screener(key):
    assert markets.parse_market(f"Thị trường {key}") == (key, "overview")


@pytest.mark.parametrize("message", ["xem giá FPT", "tra giá BID", "giá đóng cửa là gì?",
                                     "RSI là gì?", "mô phỏng giao dịch appl với 1k đô đi",
                                     "giá 0700.HK", "giá TW hôm qua", "giá F", "dự báo 5 phiên"])
def test_recognized_or_generic_requests_are_not_unknown(message):
    assert agent._unknown_target(message) is None


def test_comparison_with_short_lowercase_symbol():
    assert agent._comparison_pair("So sánh biến động của ko và MSFT") == ("KO", "MSFT")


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


# Dữ liệu giả lập có giá 999 ở phiên sau. Nếu chọn nhầm phiên, kiểm thử phải thất bại.
@pytest.mark.parametrize("message", [
    "ngày 14.12 giá fpt như nào", "FPT giá bao nhiêu 14/12?", "giá FPT 14-12",
    "ngày 14 tháng 12 giá FPT", "giá FPT ngày 14.12.2026", "FPT 2026/12/14",
])
def test_date_lookup_bypasses_latest_and_gemini(monkeypatch, message):
    monkeypatch.setattr(agent.LLMClient, "is_configured", lambda _: True)
    result = agent.StockAnalysisAgent().reply(message, "ABNB")
    assert result["answer_source"] == "local"
    assert [(t["tool_name"], t["tool_arguments"]) for t in result["tools"]] == [
        ("query_historical_price", {"symbol": "FPT", "as_of": "2026-12-14"})]
    assert "111.00 VND" in result["assistant_message"]
    assert "2026-12-14" in result["assistant_message"]
    assert "999" not in result["assistant_message"]


@pytest.mark.parametrize("message", ["giá FPT 31.02", "giá FPT 18/12", "giá FPT 14-12-26",
                                     "giá FPT từ 11.12 đến 14.12"])
def test_unclear_dates_require_clarification(message):
    result = agent.StockAnalysisAgent().reply(message, "ABNB")
    assert result["clarification"] and not result["tools"]


@pytest.mark.parametrize("message", ["FPT giảm 1.25%", "RSI 14.12 là gì?", "vốn 10.12 USD",
                                     "giá là 12.5", "mô phỏng với $12.50", "giá 0700.HK"])
def test_financial_numbers_are_not_calendar_dates(message):
    assert conversation.quote_time(message) is None
    assert conversation.without_time_reference(message) == message


def test_short_date_is_shared_by_pair_followups_and_gemini_plans():
    from app.agent import orchestration

    instance = agent.StockAnalysisAgent()
    pair = instance.reply("Ngày 14.12, so sánh FPT và AAPL", "ABNB")
    context = [{"tools": [t["tool_name"] for t in pair["tools"]],
                "args": pair["tools"][0]["tool_arguments"],
                "calls": [{"args": t["tool_arguments"]} for t in pair["tools"]]}]
    retry = instance.reply("còn 13/12 thì sao?", "ABNB", memory=context)
    assert [t["tool_arguments"] for t in retry["tools"]] == [
        {"symbol": s, "as_of": "2026-12-13"} for s in ("FPT", "AAPL")]
    assert "2026-12-11" in retry["assistant_message"]
    plan = orchestration.merge_plan([], [("get_market_summary", {"symbol": "FPT"})],
                                    "Vì sao giá FPT tăng ngày 14.12?", "FPT")
    assert plan == [("query_historical_price", {"symbol": "FPT", "as_of": "2026-12-14"})]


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
            feedback TEXT, feedback_reason TEXT, feedback_at DATETIME, selected_symbol TEXT,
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
