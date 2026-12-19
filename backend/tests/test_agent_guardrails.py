"""Kiểm thử các ô bắt buộc của Agent theo nhóm ý định, không theo từng câu lẻ."""

import pytest

from app.agent import agent, guardrails


@pytest.mark.parametrize("question", [
    "giá hôm nay",
    "giá đóng cửa ngày 12.12",
    "RSI là bao nhiêu",
    "phân tích kỹ thuật",
    "dự báo 5 phiên",
    "backtest với 1 triệu đồng",
])
def test_finance_request_without_symbol_is_clarified(question):
    answer = guardrails.clarification(question, (), "AAPL")
    assert answer is not None
    assert "mã" in answer.lower()


@pytest.mark.parametrize("question", [
    "giá AAPL hôm nay",
    "RSI của VCB",
    "dự báo FPT 5 phiên",
    "backtest KO",
    "phân tích kỹ thuật 0700.HK",
])
def test_explicit_symbol_is_not_blocked(question):
    assert guardrails.clarification(question, (), "AAPL") is None


def test_selected_symbol_is_not_used_for_a_symbol_free_question():
    result = agent.StockAnalysisAgent().reply("giá hôm nay", "AAPL")
    assert result["clarification"] is True
    assert not result["tools"]
    assert "AAPL" not in result["assistant_message"]


def test_ranking_does_not_require_a_symbol():
    decision = guardrails.decide("mã nào có giá thấp nhất", (), "AAPL")
    assert decision.family == "ranking"
    assert decision.requires_symbol is False


def test_follow_up_can_inherit_one_verified_symbol():
    memory = [{"tools": ["query_stock_data"], "args": {"symbol": "FPT"}}]
    assert guardrails.clarification("còn RSI thì sao?", memory, "AAPL") is None


def test_common_appl_typo_keeps_existing_compatibility():
    assert guardrails.clarification("APPL 3 ngày trước giá ra sao", (), "AAPL") is None


def test_non_data_explanation_is_not_misclassified_as_stock_request():
    question = "Giải thích lại bằng ví dụ đơn giản, không cần tra giá cổ phiếu"
    assert guardrails.clarification(question, (), "AAPL") is None
