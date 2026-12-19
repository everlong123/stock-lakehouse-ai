"""Research AI agent with tool calling and an offline deterministic fallback."""

from __future__ import annotations

import json
import os
import re
import time
from functools import lru_cache
from typing import Any

from app.agent import (
    backtest_context,
    dialogue,
    guardrails,
    intent,
    markets,
    orchestration,
    review,
    usage,
)
from app.agent.conversation import (
    capability_reply,
    conversational_reply,
    has_time_reference,
    quote_time,
    without_time_reference,
)
from app.agent.finance_guide import (
    explain_rsi,
    fold_text,
    guide_request,
    number_vi,
    related_questions,
)
from app.agent.llm_client import LLMClient
from app.agent.markdown_normalizer import normalize_markdown
from app.agent.memory import resolve
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.retrieval import render_documents
from app.agent.simulation import SIMULATION, capital_for, describe_simulation, prepare_simulation
from app.agent.tool_registry import TOOL_MODELS, execute_tool
from app.agent.tools.global_tools import GLOBAL_TOOLS, render_global
from app.core.constants import ALL_SYMBOLS, currency_for_symbol
from app.core.logging_config import get_logger
from app.services.symbol_catalog import stored_symbols

logger = get_logger(__name__)


LLM_TOTAL_BUDGET_SECONDS = float(os.getenv("AGENT_LLM_BUDGET_SECONDS", "45"))
MAX_TOOL_CALLS = 6
STORAGE_QUERY_TERMS = ("bao nhiêu", "bao nhieu", "dung lượng", "dung luong", "thống kê",
                       "file", "object", "size", "count", "trạng thái", "how many", "how much",
                       "bronze", "silver", "gold", "kiến trúc", "architecture")


# WHY THE TREND CODE NEEDS A SENTENCE HERE: `describe_indicators` returns
# structured facts (a code plus the numbers behind it) so that the same
# observation can be written in Vietnamese or English by whoever shows it.
# The agent speaks Vietnamese, so it writes the sentence itself rather than
# printing the machine key.
# Ánh xạ mã xu hướng có cấu trúc thành câu tiếng Việt; mã thiếu dùng thông báo thiếu dữ liệu.
_TREND_SENTENCES = {
    "uptrend": "Giá nằm trên SMA20 và SMA20 trên SMA50 (cấu trúc xu hướng tăng).",
    "downtrend": "Giá nằm dưới SMA20 và SMA20 dưới SMA50 (cấu trúc xu hướng giảm).",
    "mixed": "Các đường trung bình đan xen, không có cấu trúc xu hướng rõ ràng.",
    "insufficient": "Chưa đủ dữ liệu để mô tả xu hướng.",
}


# Tra mã xu hướng trong bảng câu tiếng Việt. Nếu mã trống hoặc lạ, dùng câu dành cho trường hợp thiếu dữ
# liệu.
def _describe_trend(code: str | None) -> str:
    return _TREND_SENTENCES.get(code or "", _TREND_SENTENCES["insufficient"])


# Lớp điều phối nhận câu hỏi và ngữ cảnh, sau đó chọn công cụ hoặc gọi mô hình để soạn câu trả lời.
class StockAnalysisAgent:
    """Never fabricates prices, indicators, forecasts, or backtest metrics."""

    # Khởi tạo client dùng chung cho các lượt gọi mô hình ngôn ngữ.
    def __init__(self) -> None:
        self.llm = LLMClient()

    # Một yêu cầu phân tích kết hợp có thể đi thẳng tới nhánh lập kế hoạch. Những yêu cầu quen thuộc như tra giá hoặc so sánh có nhánh xử lý riêng.
    # Chọn luồng phản hồi dựa trên ý định câu hỏi và khả năng gọi mô hình.
    # Dấu * trong danh sách tham số buộc nơi gọi ghi tên cho các tham số phía sau, ví dụ
    # memory=history.
    @usage.track
    def reply(self, user_message: str, default_symbol: str | None = None, *,
              previous_quote: str | None = None, memory=(), on_evidence=None) -> dict[str, Any]:
        # resolve trả về ba giá trị. Python gán theo thứ tự để câu hỏi nối tiếp có thể dùng mã và ngữ
        # cảnh từ lượt trước.
        original_message = user_message
        if re.search(r"\b(?:thời tiết|weather forecast|dự báo mưa)\b", user_message, re.I) and not dialogue.instruments(user_message):
            return {**_clarify("Mình hỗ trợ phân tích thị trường tài chính. Bạn muốn xem mã nào?", default_symbol or "AAPL"), "answer_source":"local"}
        capability = capability_reply(user_message, default_symbol)
        if capability:
            return capability
        # Câu hỏi định nghĩa phải được xử lý trước nhánh mô phỏng.
        # Nếu để sau, từ “backtest” trong “drawdown trong backtest là gì”
        # bị hiểu nhầm thành lệnh chạy mô phỏng và trợ lý hỏi lại mã.
        guide = guide_request(user_message)
        run = backtest_context.recent_run(memory)
        # Ưu tiên phép đối chiếu trên kết quả đã lưu khi người dùng hỏi vì sao
        # hai số khác nhau. Câu hỏi định nghĩa vẫn đi thẳng tới hướng dẫn.
        comparing = (guide and guide[0] in {"hold", "win", "sharpe", "drawdown"}
                     and re.search(r"\b(?:vi sao|tai sao|sao lai)\b.*\b(?:hon|kem|thua|vuot|nhung)\b",
                                   fold_text(user_message)))
        if not guide or comparing:
            interpretation = backtest_context.review(user_message, run, memory[0] if memory else None)
            if interpretation:
                return interpretation
        if not guide:
            inferred = intent.knowledge(user_message)
            if inferred:
                guide = inferred, None
        if guide:
            topic, value = guide
            # Chỉ nhận ra tên chức năng chưa đủ để giải thích một chỉ số lạ bên trong.
            if topic == "backtest" and re.search(
                r"\b(?:trong|khi|in) (?:ket qua )?(?:back[- ]?test(?:ing)?|mo phong)\b", fold_text(user_message)
            ):
                return {"assistant_message": "Mình chưa nhận ra thuật ngữ bạn hỏi. Bạn gửi nguyên tên chỉ số "
                        "hoặc dòng kết quả mô phỏng cần giải thích nhé.",
                        "answer_source": "local", "clarification": True, "tools": [], "tool_count": 0,
                        "suggested_questions": ["Drawdown là gì?", "Hệ số Sharpe là gì?", "Tỷ lệ thắng là gì?"]}
            args = {"topic": topic}
            result = execute_tool("get_public_guide", args)
            example = f"Với số bạn nhập, {explain_rsi(value)}\n\n" if value is not None else ""
            suggestions = {"drawdown": "Drawdown là gì?", "sharpe": "Hệ số Sharpe là gì?",
                           "win": "Tỷ lệ thắng là gì?", "slippage": "Trượt giá là gì?"}
            return {
                "assistant_message": example + (result.get("text") or "Mình chưa đọc được hướng dẫn này."),
                "answer_source": "local",
                "tools": [{"tool_name": "get_public_guide", "tool_arguments": args,
                           "tool_result": result, "error": result.get("error")}],
                "tool_count": 1,
                "suggested_questions": [q for key, q in suggestions.items() if key != topic][:3]
                if topic in {*suggestions, "backtest", "walk", "fees", "hold"} else
                related_questions(topic),
            }
        user_message = prepare_simulation(user_message, [run] if run else memory, default_symbol)
        if isinstance(user_message, dict):
            return user_message
        # Xác định thị trường trước khi kế thừa mã trên màn hình hay trong lịch sử.
        market = markets.route_market(user_message, memory)
        if isinstance(market, dict):
            return market
        if isinstance(market, str):
            user_message = market
        index = markets.index_quote(user_message, execute_tool)
        if index:
            return index
        user_message = dialogue.resolve_references(user_message, memory)
        if isinstance(user_message, dict):
            return user_message
        # Nếu người dùng trả lời câu hỏi làm rõ bằng một mã, giữ yêu cầu và ngày vừa hỏi.
        if memory and not memory[0].get("tools") and re.fullmatch(_QUOTE_TICKER, user_message.strip(), re.I):
            last = memory[0].get("user_message", "")
            code = user_message.strip().upper().lstrip("$")
            if memory[0].get("assistant_message", "").startswith(_ASK_CODE) and _is_valid_ticker(code):
                pending = _unknown_target(last)
                if pending:
                    if _SHORT_REQUEST.fullmatch(last):
                        user_message = f"Giá {code}"
                    else:
                        user_message = last[:pending.start("code")] + code + last[pending.end("code"):]
        user_message, default_symbol, prior = resolve(user_message, memory, default_symbol)
        # Chặn trước cả Gemini và các công cụ cục bộ để không lấy giá mã mặc định thay mã lạ.
        opinion = _opinion_target(user_message)
        if opinion:
            code = opinion["code"].upper().lstrip("$")
            # Nhận xét hiện tại chỉ dành cho mã đang theo dõi. Kho lưu trữ có thể có mã đã ngừng giao dịch.
            if code in markets.GROUPS and code not in ALL_SYMBOLS:
                return markets.route_market(code, ()) or _ask_code(code)
            if code not in ALL_SYMBOLS:
                return _ask_code(code)
            return _stock_opinion(code)
        unknown = _unknown_target(user_message)
        if unknown:
            return _ask_code(unknown["code"].upper().lstrip("$"))
        # Không được dùng mã đang chọn khi câu hỏi có ý định tài chính nhưng
        # chưa nêu mã. Guard này chạy trước Gemini và trước fallback cục bộ,
        # nên hai luồng có cùng nguyên tắc và không thể trả số liệu cho nhầm mã.
        missing_symbol = guardrails.clarification(user_message, memory, default_symbol)
        if missing_symbol:
            return _guard_clarification(missing_symbol)
        if memory and user_message != original_message:
            # fullmatch yêu cầu khớp toàn bộ chuỗi. switch nhận kết quả khớp hoặc None để nhánh sau kiểm
            # tra.
            switch = re.fullmatch(r"(?:Giá|Phân tích kỹ thuật|Dự báo) (\^?[A-Z0-9.=-]{1,15})(?: .*)?", user_message)
            if switch and switch[1] != "APPL" and not _is_valid_ticker(switch[1]):
                # ** chép các cặp khóa và giá trị vào kết quả mới. Khóa answer_source cho biết câu làm
                # rõ này do nhánh cục bộ tạo.
                return {**_clarify(f"Mình chưa xác nhận được mã {switch[1]}. Bạn kiểm tra lại mã nhé.",
                                   default_symbol or "AAPL"), "answer_source": "local"}
        previous_quote = previous_quote or prior
        response = conversational_reply(user_message, self.llm.active_provider(), default_symbol or "AAPL")
        if response:
            return {"assistant_message": response, "conversation": True, "tools": [], "tool_count": 0,
                    "answer_source": "local", "suggested_questions": _greeting_suggestions(default_symbol or "AAPL")}
        comparison = dialogue.comparison(user_message, memory)
        if comparison:
            pair, question = comparison
            try:
                when = quote_time(question)
            except ValueError as exc:
                return {**_clarify(str(exc), pair[0]), "answer_source": "local"}
            return {**_compare_quotes(pair, when), "answer_source": "local"}
        text = user_message.casefold()
        if (orchestration.deep_request(user_message) and not SIMULATION.search(text)
                and not guide_request(user_message) and (not _has_project_intent(text)
                or re.search(r"\b(tin tuc|tin nao|ban tin|news)\b", fold_text(text)))):
            return self._llm_reply(user_message, default_symbol, memory=memory, deep=True,
                                   on_evidence=on_evidence)
        tool = None
        args = {}
        if text.startswith(("tin tức", "bản tin", "tin kinh doanh")):
            tool = "market_news"
            topic = re.sub(r"^(tin tức|bản tin|tin kinh doanh)\s*(về |ngành )?", "", text).strip(" ?.!")
            args["topic"] = "" if topic in {"thị trường", "hôm nay", "thị trường hôm nay"} else topic
        elif "thanh khoản bất thường" in text or "abnormal volume" in text:
            tool = "screen_abnormal_volume"
        elif ("lstm" in text and any(x in text for x in ("tốt nhất", "chính xác nhất", "best"))):
            tool = "rank_verified_lstm"
        elif ("thị trường" in text and any(x in text for x in ("yếu hơn", "mạnh hơn", "so với ngành"))):
            tool = "compare_relative_return"
            args["symbol"] = _extract_symbol(user_message, default_symbol)
        elif any(x in text for x in ("rủi ro thấp", "low risk")) and any(x in text for x in ("mã", "cổ phiếu", "stock")):
            tool = "screen_prospects"
        if tool:
            horizon = re.search(r"(?:t\+|\b)(1|5|10|20)\s*(?:phiên tới|phiên tiếp|sessions ahead)", text)
            if horizon and tool in {"screen_prospects", "rank_verified_lstm"}:
                args["horizon"] = int(horizon[1])
            limit = re.search(r"\b(\d+)\s*(?:mã|cổ phiếu|stocks)", text)
            if limit and tool in {"screen_prospects", "rank_verified_lstm", "screen_abnormal_volume"}:
                args["limit"] = min(50, max(1, int(limit[1])))
            result = execute_tool(tool, args)
            return {"assistant_message": render_global(tool, result), "answer_source": "local",
                    "tools": [{"tool_name": tool, "tool_arguments": args, "tool_result": result,
                               "error": result.get("error")}], "tool_count": 1, "suggested_questions": []}
        try:
            pair = _comparison_pair(user_message)
            when = quote_time(user_message) if pair else None
        except ValueError as exc:
            return {**_clarify(str(exc), default_symbol or "AAPL"), "answer_source": "local"}
        if pair:
            result = _compare_quotes(pair, when)
            result["answer_source"] = "local"
            return result
        # Với câu chỉ hỏi giá một mã đã xác nhận, không cần gọi Gemini để chọn công cụ.
        simple = _SIMPLE_QUOTE.fullmatch(user_message.strip())
        if simple and _is_valid_ticker(simple["code"].lstrip("$")):
            code = simple["code"].upper().lstrip("$")
            return {**self._local_reply(f"Giá {code}", code), "answer_source": "local"}
        # Câu hỏi xếp hạng giá phải đi qua dữ liệu cục bộ trước Gemini.
        # Nếu để Gemini tự chọn mã, câu "giá thấp nhất" dễ bị hiểu thành
        # hỏi số lượng mã hoặc hỏi cổ phiếu đang được đầu tư nhiều nhất.
        ranking = _ranking_reply(text)
        if ranking:
            return {**ranking, "answer_source": "local"}
        if (not has_time_reference(user_message) and not SIMULATION.search(text)
                and not _has_project_intent(text) and self.llm.is_configured()):
            needs_evidence = _has_finance_intent(text) and any(
                _mentions_symbol(user_message, s) for s in ALL_SYMBOLS if len(s) >= 3)
            return self._llm_reply(user_message, default_symbol, memory=memory, deep=needs_evidence,
                                   on_evidence=on_evidence)
        local = self._local_reply(user_message, default_symbol, previous_quote)
        if local.get("tools") or local.get("tool_count") or local.get("clarification") or local.get("conversation"):
            local["answer_source"] = "local"
            return local
        text = user_message.lower()
        if _has_project_intent(text):
            local["answer_source"] = "local"
            return local
        if self.llm.is_configured():
            try:
                result = self._llm_reply(user_message, default_symbol, memory=memory, on_evidence=on_evidence)
                result.setdefault("answer_source", "local")
                return result
            except Exception as exc:
                logger.warning("LLM path failed (%s). Falling back to local tool router.", type(exc).__name__)
        local["answer_source"] = "local"
        if not local.get("tools") and not local.get("conversation"):
            local["clarification"] = True
        return local

    # Kết quả là từ điển với các khóa như assistant_message, tools, answer_source, planner.
    def _llm_reply(self, user_message: str, default_symbol: str | None, *,
                   memory=(), deep=False, on_evidence=None) -> dict[str, Any]:
        # Hàm này đôi khi được gọi trực tiếp trong test hoặc từ service khác,
        # vì vậy vẫn kiểm tra ô bắt buộc dù không đi qua reply().
        missing_symbol = guardrails.clarification(user_message, memory, default_symbol)
        if missing_symbol:
            return _guard_clarification(missing_symbol)
        lookup_stored = deep or bool(re.search(r"(?<!\w)\^?[A-Z]{2,}(?:[.=\-][A-Z0-9]+)*(?!\w)", user_message))
        requested_symbol = _extract_symbol(without_time_reference(user_message), default_symbol,
                                           lookup_stored=lookup_stored)
        started = time.monotonic()
        deadline = started + LLM_TOTAL_BUDGET_SECONDS
        calls = []
        proposed = []
        response = {}
        planned = False
        try:
            # Python xét deep rồi chỉ tính nhánh được chọn để gán cho required.
            required = orchestration.required_calls(user_message, requested_symbol) if deep else []
        except ValueError as exc:
            return {**_clarify(str(exc), requested_symbol), "answer_source": "local"}
        if not deep or self.llm.is_configured():
            try:
                response = orchestration.plan_with_gemini(self.llm, user_message, requested_symbol,
                                                           memory, SYSTEM_PROMPT, deadline,
                                                           conversational=not deep)
                calls = response.get("tool_calls") or []
                planned = True
            except Exception as exc:
                logger.warning("Planner unavailable (%s)", type(exc).__name__)
        after_plan = time.monotonic()
        # Xác nhận đối tượng từ câu hiện tại trước. Không dùng mã cũ để thay một mã mới chưa rõ.
        explicit = dialogue.instruments(user_message)
        if not explicit and _mentions_symbol(user_message, requested_symbol):
            explicit = [requested_symbol]
        prior_symbols = dialogue.prior_instruments(memory) if not explicit else []
        if len(explicit) > 1:
            # Không ép mọi công cụ bắt buộc về mã đầu tiên trong câu hỏi nhiều mã.
            required = [(name, {**args, "symbol": code}) for name, args in required if "symbol" in args
                        for code in explicit] + [(name, args) for name, args in required if "symbol" not in args]
        for call in calls[:MAX_TOOL_CALLS]:
            if not isinstance(call, dict):
                continue
            name = call.get("name")
            if not isinstance(name, str):
                continue
            if name not in TOOL_MODELS and name != "clarify_request":
                continue
            if name == "run_backtest":
                # Gemini không được tự lấy mã hoặc vốn từ một kết quả mô phỏng cũ.
                if not SIMULATION.search(user_message):
                    return {**_clarify("Bạn muốn chạy mô phỏng cho mã nào và với bao nhiêu vốn?",
                                      requested_symbol), "answer_source": "local"}
                return {**self._local_reply(user_message, default_symbol), "answer_source": "local"}
            try:
                arguments = json.loads(call.get("arguments") or "{}")
            except (ValueError, TypeError):
                continue
            if not isinstance(arguments, dict):
                continue
            if name == "clarify_request":
                slot = arguments.get("slot")
                if not isinstance(slot, str):
                    slot = "request"
                choices = explicit or prior_symbols
                return dialogue.clarify(slot, choices if slot == "symbol" and len(choices) > 1 else ())
            # Hỏi về mã cụ thể thì tài liệu định nghĩa đơn thuần không đủ làm bằng chứng.
            if (explicit and name == "search_documents" and arguments.get("kind") == "guide"
                    and not guide_request(user_message) and not any(
                        a.get("kind") == "guide" for _, a in required)):
                continue
            fields = TOOL_MODELS[name].model_fields
            if "symbol" in fields:
                candidate = arguments.get("symbol")
                if name == "get_market_index":
                    indexes = markets.named_indexes(user_message)
                    if not indexes:
                        return markets.ask_index()
                    if len(indexes) > 1 and candidate not in indexes:
                        continue
                    arguments["symbol"] = indexes[0] if len(indexes) == 1 else candidate
                elif (isinstance(candidate, str)
                      and candidate.upper() in (explicit or prior_symbols)
                      and _is_valid_ticker(candidate)):
                    arguments["symbol"] = candidate.upper()
                elif name == "search_documents" and (arguments.get("kind") == "guide"
                                                     or orchestration.general_news(user_message)):
                    arguments.pop("symbol", None)
                elif name != "get_trained_models" or candidate:
                    if len(explicit) > 1 or (not explicit and len(prior_symbols) > 1):
                        return dialogue.clarify("symbol", explicit or prior_symbols)
                    if not explicit and candidate and candidate != requested_symbol:
                        return dialogue.clarify("symbol")
                    arguments["symbol"] = (explicit or prior_symbols or [requested_symbol])[0]
            if any(isinstance(v, list | dict) for v in arguments.values()):
                continue
            proposed.append((name, arguments))
        try:
            plan = orchestration.merge_plan(required, proposed, user_message, requested_symbol)
        except ValueError as exc:
            return {**_clarify(str(exc), requested_symbol), "answer_source": "local"}
        if review.missing_symbols(explicit, plan):
            return dialogue.clarify("metric")
        if not plan:
            content = response.get("content")
            factual_text = bool(isinstance(content, str) and re.search(
                r"\b(?:gia|price|dong cua|du bao|forecast|rsi|macd|khoi luong)\b"
                r".{0,60}\d", fold_text(content)))
            explicit_instrument = _mentions_symbol(user_message, requested_symbol)
            market_number = isinstance(content, str) and re.search(
                r"\d[\d.,]*\s*(?:usd|vnd|đồng|₫|eur|hkd|twd|krw)\b|[$₫]\s*\d", content, re.I)
            needs_data = bool(required or calls or has_time_reference(user_message)
                              or SIMULATION.search(user_message) or _has_project_intent(user_message.lower())
                              or (explicit_instrument and _has_finance_intent(user_message.lower()))
                              or factual_text or (market_number and (explicit_instrument or deep)))
            if (planned and explicit and not guide_request(user_message) and not _has_project_intent(user_message.lower())
                    and not has_time_reference(user_message) and not SIMULATION.search(user_message)):
                if len(explicit) > 1:
                    return dialogue.clarify("metric")
                if not deep:
                    return _stock_opinion(explicit[0])
            if planned and isinstance(content, str) and content.strip() and not needs_data:
                return {"assistant_message": normalize_markdown(content.strip()), "tools": [],
                        "tool_count": 0, "conversation": True, "answer_source": "llm",
                        "planner": "gemini", "suggested_questions": []}
            fallback = self._local_reply(user_message, default_symbol)
            if not planned and not (fallback.get("tools") or fallback.get("clarification") or fallback.get("conversation")):
                fallback.update(assistant_message=(
                    "Gemini hiện chưa phản hồi. Bạn có thể thử lại sau. Mình vẫn tra được giá và chỉ báo trong Anchor."
                ), suggested_questions=[])
            return {**fallback, "answer_source": "local"}
        traces = orchestration.retrieve(plan, execute_tool, min(15, max(0, deadline-time.monotonic())))
        rounds = 1
        if planned:
            rounds += review.review(self.llm, user_message, traces, execute_tool, deadline)
        sections, sources = [], {}
        for i, trace in enumerate(traces, 1):
            name, result = trace["tool_name"], trace["tool_result"]
            if trace["error"]:
                if not review.recovered(trace, traces):
                    sections.append(trace["error"])
                continue
            if name == "search_documents":
                section = render_documents(result)
                if not result["documents"]:
                    sections.append(section)
                    continue
            elif name in GLOBAL_TOOLS:
                section = render_global(name, result)
            elif name in PROJECT_TOOLS:
                section = _render_project_answer(user_message, name, result)
            else:
                section = _render_local_answer(user_message, {name: result})
            sections.append(f"[E{i}] " + section)
            if name not in PROJECT_TOOLS or name == "get_public_guide":
                sources[f"E{i}"] = section[:1100]
        facts = normalize_markdown("\n\n".join(sections))
        ready = time.monotonic()
        if on_evidence:
            on_evidence(facts)
        # Python xét planned rồi chỉ tính nhánh được chọn để gán cho summary.
        summary = orchestration.generate(self.llm, user_message, sources, deadline) if planned else None
        return {"assistant_message": (summary + "\n\n" if summary else "") + facts, "tools": traces,
                "answer_source": "llm" if summary else "local", "planner": "gemini" if planned else "local",
                "timings": {"rounds": rounds, "planning_ms": round(1000*(after_plan-started)),
                            "retrieval_ms": round(1000*(ready-after_plan)),
                            "generation_ms": round(1000*(time.monotonic()-ready))},
                "suggested_questions": _follow_up_suggestions(requested_symbol, plan), "tool_count": len(traces)}

    # Nhánh không phụ thuộc LLM phân loại ý định, lập kế hoạch công cụ và tổng hợp dữ liệu thật.
    # Dùng quy tắc và dữ liệu từ công cụ để trả lời khi luồng mô hình không khả dụng.
    def _local_reply(self, user_message: str, default_symbol: str | None,
                     previous_quote: str | None = None) -> dict[str, Any]:
        """Route supported offline questions through the same tool registry."""
        text = user_message.lower()
        plan: list[tuple[str, dict[str, Any]]] = []
        selected = (default_symbol or "AAPL").upper()
        response = conversational_reply(user_message, self.llm.active_provider(), selected)
        if response:
            return {"assistant_message": response, "conversation": True, "tools": [], "tool_count": 0,
                    "suggested_questions": _greeting_suggestions(selected)}

        simulation = SIMULATION.search(text)
        when = None
        if not simulation and not re.search(
            r"\b(?:du bao|forecast|lstm|arima|loi nhuan|doanh thu|co tuc)\b", fold_text(text)
        ):
            try:
                when = quote_time(text)
            except ValueError as exc:
                return _clarify(str(exc), selected)
        has_intent = bool(simulation) or _has_finance_intent(text)
        if when:
            symbol = _extract_symbol(without_time_reference(user_message), previous_quote or selected)
        else:
            # Python xét has_intent rồi chỉ tính nhánh được chọn để gán cho symbol.
            symbol = _extract_symbol(user_message, selected) if has_intent else selected
        typo = bool(re.search(r"\bappl\b", text)) and not _is_valid_ticker("APPL")
        if typo and not simulation and (has_intent or when):
            if selected != "AAPL":
                return _clarify("Bạn viết APPL. Ý bạn là AAPL (Apple) hay một mã khác?", selected)
            symbol = "AAPL"

        if when:
            if re.search(r"\b(?:ma nao|which stock|cao nhat|thap nhat|highest|lowest)\b", fold_text(text)):
                return _clarify("Bạn muốn tra giá mã nào ở mốc đó? Mình cần mã cụ thể để tra theo ngày.", symbol)
            if re.search(r"\b(?:rsi|macd|sma|ema|bollinger|chi bao|so sanh|compare)\b", fold_text(text)):
                return _clarify(f"Mình chỉ tra được giá và khối lượng từng mã theo ngày. Bạn muốn xem giá {symbol} ở mốc đó chứ?", symbol)
            if not (has_intent or previous_quote or typo or _mentions_symbol(text, symbol)
                    or re.search(r"\bgia\b", fold_text(text))):
                return _clarify(f"Bạn muốn xem giá {selected} ở mốc đó hay tra thông tin khác?", selected)
            plan.append(("query_historical_price", {"symbol": symbol, **when}))
        elif ranking := _ranking_reply(text):
            return ranking
        elif simulation and not _has_project_intent(text) and not re.search(r"walk-?forward", text):
            # Kết quả là từ điển với các khóa như assistant_message, tools, tool_count, clarification.
            def clarify(message):
                return {"assistant_message": message, "tools": [], "tool_count": 0,
                        "clarification": True, "suggested_questions": _greeting_suggestions(symbol)}

            # Không chọn ngẫu nhiên một mã khi người dùng muốn thử nhiều mã.
            instrument_text = re.sub(r"\bMA\s+cross\s*over\b", " ", user_message, flags=re.I)
            instrument_text = re.sub(r"\b(?:chiến lược|chien luoc|strategy)\s+MA\b", " ", instrument_text, flags=re.I)
            # MA also names Mastercard. Only strip the strategy when followed by an instrument cue.
            instrument_text = re.sub(r"\bMA(?=\s+(?:trên|cho|với|on|for)\s+)", " ", instrument_text, flags=re.I)
            targets = dialogue.instruments(instrument_text)
            if len(targets) > 1:
                return clarify("Mỗi lần mình mô phỏng một mã. Bạn muốn thử mã nào trước?")
            if targets:
                symbol = targets[0]
            elif not (_mentions_symbol(instrument_text, symbol)
                      or re.search(r"\b(?:appl|ma nay|ma dang chon|co phieu nay)\b", fold_text(text))):
                # Không tự chạy mã trên thanh tìm kiếm nếu đầu vào chưa xác định được mã.
                return {**clarify("Bạn muốn mô phỏng mã nào? Hãy gửi mã và số vốn nếu có."),
                        "pending": "backtest", "suggested_questions": [f"Backtest {selected}"]}
            if re.search(r"\bappl\b", text):
                if (default_symbol or "").upper() != "AAPL":
                    return clarify("Bạn muốn mô phỏng mã AAPL (Apple) hay một mã khác? Hãy nhập lại mã và số vốn.")
                symbol = "AAPL"
            strategy = "rsi_strategy" if re.search(r"\brsi\b", text) else "ma_crossover"
            try:
                capital = capital_for(text, symbol)
            except ValueError as exc:
                return {**clarify(str(exc)), "suggested_questions": [],
                        "pending": {"slot": "capital", "symbol": symbol, "strategy": strategy}}
            if re.search(r"\b(?:macd|bollinger|ema|mua và giữ|buy and hold)\b", text):
                return clarify("Trợ lý hỗ trợ RSI và giao cắt đường trung bình 20/50 phiên. Bạn muốn thử chiến lược nào?")
            if (re.search(r"\b(?:từ|đến|năm|from|since|until)\s+\d|\d+\s*(?:tháng|năm|tuần|ngày|phiên)\b", text)
                    or re.search(r"\b(?:20\d{2}|19\d{2})\b", text) and capital is None):
                return clarify("Trợ lý dùng toàn bộ lịch sử của mã. Để chọn ngày bắt đầu và kết thúc, hãy vào trang Mô phỏng.")
            args = {"symbol": symbol, "strategy": strategy}
            if capital is not None:
                args["initial_capital"] = capital
            elif currency_for_symbol(symbol) == "VND":
                args["initial_capital"] = 10_000_000
            plan.append(("run_backtest", args))

        elif _has_project_intent(text) and (not has_intent or not _is_pure_finance_intent(text)):
            return _handle_project_question(user_message, text)

        # Chọn công cụ theo loại phân tích người dùng yêu cầu.
        # We allow multi-tool plans: a single "phân tích VCB" fires both
        # market data + indicators in one call, so the demo feels responsive
        # even without the LLM summarising in a second pass.
        elif re.search(r"(?:5|năm)\s*(?:phiên|sessions?)", text) and any(
            word in text for word in ("so sánh", "sai", "hồi cứu", "đúng chiều", "mae", "đệ quy", "trực tiếp", "compare")
        ):
            plan.append(("compare_five_session_paths", {"symbol": _extract_symbol(user_message, default_symbol)}))
        elif any(word in text for word in ["so sánh", "compare", "mae", "rmse"]):
            plan.append(("compare_models", {"symbol": symbol}))
        elif any(word in text for word in ["dự báo", "forecast", "lstm", "arima", "linear"]):
            try:
                plan.append(("forecast_stock", orchestration.forecast_args(user_message, symbol)))
            except ValueError as exc:
                return _clarify(str(exc), symbol)
        # Đối chiếu từ khóa theo thứ tự ưu tiên để chọn công cụ; phân tích kỹ thuật có thể gọi hai công cụ.
        elif any(word in text for word in ["walk-forward", "walkforward"]):
            # Python xét 'rsi' in text rồi chỉ tính nhánh được chọn để gán cho strategy.
            strategy = "rsi_strategy" if "rsi" in text else "ma_crossover"
            plan.append(("run_walk_forward", {"symbol": symbol, "strategy": strategy}))
        elif any(
            word in text
            for word in ["rsi", "macd", "sma", "ema", "bollinger", "chỉ báo", "kỹ thuật"]
        ):
            # "Phân tích kỹ thuật VCB" — chain market data + indicators so
            # the assistant has both to summarise.
            plan.append(("query_stock_data", {"symbol": symbol}))
            plan.append(("calculate_indicators", {"symbol": symbol}))
        elif any(word in text for word in ["tài chính", "doanh thu", "lợi nhuận", "cổ tức", "fundamental"]):
            plan.append(("get_fundamental_metrics", {"symbol": symbol}))
        elif has_intent:
            # Generic intent (e.g. "phân tích VCB", "giá FPT", "thị trường") —
            # has intent but no specific tool keyword. Default to market summary.
            plan.append(("get_market_summary", {"symbol": symbol, "price_only": True}))

        # Python xét plan rồi chỉ tính nhánh được chọn để gán cho tools.
        tools = orchestration.retrieve(plan, execute_tool, 15) if plan else []
        collected = {t["tool_name"]: t["tool_result"] for t in tools}

        if not collected:
            # Pure non-finance message and the LLM is unavailable (rate limit /
            # outage). Answer naturally instead of leaking infrastructure detail.
            return {
                "assistant_message": f"Mình chưa hiểu rõ yêu cầu. Bạn muốn tra giá {symbol} theo ngày, xem chỉ báo hay mô phỏng giao dịch?",
                # Không có kết quả công cụ thì dùng câu trả lời trò chuyện dự phòng; ngược lại dựng câu trả lời tài chính.
                "tools": [],
                "suggested_questions": _fallback_suggestions(symbol),
            }

        message = _render_local_answer(user_message, collected)
        if typo and symbol == "AAPL" and not simulation:
            message = "Mình hiểu **APPL** là **AAPL** (Apple) theo mã đang chọn.\n\n" + message
        return {
            "assistant_message": message,
            "tools": tools,
            "suggested_questions": _follow_up_suggestions(symbol, plan),
            "tool_count": len(plan),
        }

_TAPE_RANK = ("AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "FPT", "VCB", "VNM")


# Phạm vi là nhóm mã trên dải bảng giá của trang chủ.
def _ranking_reply(text: str) -> dict[str, Any] | None:
    """Xếp hạng giá trên dải mã có dữ liệu, không suy diễn khuyến nghị mua bán."""
    normalized = fold_text(text)
    asks_which = any(w in normalized for w in (
        "ma nao", "co phieu nao", "ma co gia", "co phieu co gia",
        "which stock", "which ticker", "lowest", "highest"
    ))
    if not asks_which:
        return None

    # Các từ này chỉ có nghĩa xếp hạng giá khi câu hỏi cũng nói về mã,
    # cổ phiếu, tiền hoặc vốn. Nhờ vậy "rủi ro thấp nhất" không bị đổi
    # thành bảng giá thấp nhất.
    low_price = any(w in normalized for w in (
        "thap nhat", "re nhat", "gia thap", "thap tien", "it tien",
        "von nho", "gia nho", "cheap", "lowest"
    )) and any(w in normalized for w in (
        "gia", "tien", "von", "re", "cheap", "price", "cost"
    ))
    high_price = any(w in normalized for w in (
        "cao nhat", "dat nhat", "gia lon", "highest", "most expensive"
    ))

    # "đầu tư" chỉ là mục đích của người hỏi. Nếu đồng thời có ý giá thấp,
    # phải trả bảng xếp hạng giá trước rồi mới giải thích rằng giá thấp không
    # tự nó là khuyến nghị đầu tư.
    if not low_price and not high_price and any(w in normalized for w in (
        "dau tu", "nen mua", "hot", "best stock"
    )):
        return {
            "assistant_message": (
                "Không có dữ liệu 'đang đầu tư nhất'. Kho chỉ có giá và khối lượng phiên, "
                "không có vốn chảy vào hay danh mục nhà đầu tư.\n\n"
                "Có thể hỏi **giá AAPL**, **khối lượng FPT**, hoặc **mã nào giá cao nhất** "
                f"trên dải bảng giá gồm {len(_TAPE_RANK)} mã."
            ),
            "tools": [],
            "tool_count": 0,
            "suggested_questions": ["mã nào giá cao nhất", "giá AAPL hôm nay", "Hệ thống có bao nhiêu mã cổ phiếu?"],
        }
    if low_price or high_price:
        # Tách theo cả đơn vị tiền và phiên để không so giá VND với USD,
        # hoặc lấy giá cũ của một mã để xếp hạng phiên mới.
        groups: dict[tuple[str, str], list[tuple[str, float]]] = {}
        # Trong biểu thức tạo plan, symbol lần lượt nhận từng phần tử của _TAPE_RANK.
        plan = [("query_stock_data", {"symbol": symbol, "lookback_bars": 5}) for symbol in _TAPE_RANK]
        traces = orchestration.retrieve(plan, execute_tool, 15)
        for trace in traces:
            symbol = trace["tool_arguments"]["symbol"]
            result = trace["tool_result"]
            close = result.get("last_close")
            if not trace["error"] and isinstance(close, int | float):
                key = (currency_for_symbol(symbol), str(result["latest_session"])[:10])
                groups.setdefault(key, []).append((symbol, float(close)))
        if not groups:
            return {
                "assistant_message": "Chưa đọc được giá đóng cửa trên dải mã demo. Hãy hỏi từng mã, ví dụ giá AAPL.",
                "tools": traces,
                "tool_count": len(traces),
            }
        count = sum(map(len, groups.values()))
        lines = [f"Đọc được giá của {count}/{len(_TAPE_RANK)} mã trên **dải bảng giá**. "
                 "Mình chỉ so giá đóng cửa cùng phiên và cùng đồng tiền."]
        for (unit, session), rows in sorted(groups.items()):
            price = min(value for _, value in rows) if low_price else max(value for _, value in rows)
            leaders = ", ".join(code for code, value in rows if value == price)
            adjective = "thấp nhất" if low_price else "cao nhất"
            label = f"{adjective} trong {len(rows)} mã" if len(rows) > 1 else "chỉ có một mã"
            lines.append(f"**{leaders}** · {backtest_context.money(price, unit)} · {session} ({label}).")
        if low_price:
            lines.append(
                "Giá thấp chỉ là giá của một cổ phiếu, chưa cho biết doanh nghiệp tốt hoặc phù hợp với bạn. "
                "Mình không thể đưa khuyến nghị đầu tư cá nhân. Hãy chọn cùng một thị trường và kiểm tra "
                "khối lượng, rủi ro và số tiền tối đa bạn chấp nhận mất."
            )
        else:
            lines.append("Giá mỗi cổ phiếu chưa cho biết công ty nào có giá trị lớn hơn.")
        return {
            "assistant_message": "\n\n".join(lines),
            "tools": traces,
            "tool_count": len(traces),
            "suggested_questions": ["giá AAPL hôm nay", "khối lượng NVDA", "Hệ thống có bao nhiêu mã cổ phiếu?"],
        }
    return None


# Kết quả là từ điển với các khóa như assistant_message, tools, tool_count, suggested_questions.
def _guide_reply(topic: str) -> dict[str, Any]:
    from app.agent.tools.system_tools import PUBLIC_GUIDES
    return {"assistant_message": PUBLIC_GUIDES[topic], "tools": [], "tool_count": 0,
            "suggested_questions": ["MinIO đang lưu bao nhiêu dữ liệu?"] if topic == "storage" else []}


# Kết quả là từ điển với các khóa như assistant_message, tools, tool_count, clarification.
def _clarify(message: str, symbol: str) -> dict[str, Any]:
    return {"assistant_message": message, "tools": [], "tool_count": 0,
            "clarification": True, "suggested_questions": _greeting_suggestions(symbol)}


# Đóng gói câu hỏi làm rõ từ guardrails mà không đưa mã đang chọn vào nội dung.
def _guard_clarification(message: str) -> dict[str, Any]:
    return {
        "assistant_message": message,
        "tools": [],
        "tool_count": 0,
        "clarification": True,
        "pending": "symbol",
        "answer_source": "local",
        "suggested_questions": ["Giá AAPL", "Giá FPT", "RSI VCB"],
    }


# Xác thực mã theo danh sách cấu hình hoặc danh mục lưu trữ, không chỉ dựa vào hình dạng chuỗi.
def _is_valid_ticker(symbol: object) -> bool:
    """Check whether a string is a real, supported ticker — not a noise word.

    We require membership in ALL_SYMBOLS or the stored catalog rather than a loose shape check.
    The shape check let prose words like "AI" (from "con AI này") or "CON" pass,
    which made tools run against symbols the lakehouse has never ingested.

    WHY ALL_SYMBOLS AND NOT GLOBAL_SYMBOLS
    --------------------------------------
    ``GLOBAL_SYMBOLS`` is the yfinance universe only. It does NOT contain the
    Vietnamese tickers (``VCB``, ``FPT``, ``HPG``, …), the crypto pairs, or
    the market indexes. Using it here meant that asking about a Vietnamese
    stock was treated exactly like asking about a made-up ticker:

        "Giá đóng cuối của VCB hôm nay là bao nhiêu?"
          -> _is_valid_ticker("VCB")  == False
          -> the LLM's symbol choice was OVERWRITTEN with the UI selection
          -> the tool ran against AAPL
          -> the LLM then wrote "Giá đóng cuối của VCB ... 331.90"

    That is the worst possible failure for this agent: a real number, a
    plausible format, and a completely wrong instrument. The user cannot
    tell from the answer that anything is off.
    """
    if not isinstance(symbol, str):
        return False
    s = symbol.strip().upper()
    if not s:
        return False
    if s in ALL_SYMBOLS:
        return True
    return s in stored_symbols()


_QUOTE_TICKER = r"[\^$]?[A-Z0-9]+(?:[.=\-][A-Z0-9]+)*"
_PRICE_PREFIX = r"(?:giá|gia|price)(?:\s+(?:chốt phiên|đóng cửa|mở cửa|mới nhất|hiện tại|khớp lệnh|cuối phiên))?(?:\s+(?:của|cua|of))?(?:\s+(?:mã|ma|cổ phiếu|co phieu|stock))?"
_SIMPLE_QUOTE = re.compile(rf"{_PRICE_PREFIX}\s+(?P<code>{_QUOTE_TICKER})(?:\s+(?:hôm nay|hom nay|hiện tại|mới nhất))?[?!.,]*", re.I)
_ASK_CODE = "Mình chưa xác định được mã "
# Chỉ xét vị trí thường dùng để nêu mã. Không coi mọi chữ viết hoa trong câu là mã cổ phiếu.
_TARGET = re.compile(
    rf"\b(?:{_PRICE_PREFIX}|mã|cổ phiếu|co phieu|stock|rsi|macd|dự báo|du bao|forecast|"
    rf"phân tích kỹ thuật|phan tich ky thuat|backtest|mô phỏng(?: giao dịch)?)(?:\s+(?:của|cua|cho|of|for))?"
    rf"\s+(?P<code>{_QUOTE_TICKER})(?!\w)", re.I,
)
_BEFORE_PRICE = re.compile(rf"^(?P<code>{_QUOTE_TICKER})\s+(?:giá|gia|price)\b", re.I)
_MARKET_SUFFIXES = {s.rsplit(".", 1)[1] for s in ALL_SYMBOLS if "." in s and not s.startswith("^")}
_SHORT_REQUEST = re.compile(rf"(?P<code>{_QUOTE_TICKER})(?:\s+thì sao)?[?!.]*", re.I)
_NOT_CODES = set(
    "appl rsi macd sma ema ma lstm arima linear regression ai ml usd vnd vnindex crossover "
    "cao thap la bao hien moi hom ngay gan dong mo cua nao nay do ra sao thi nhu va voi theo "
    "co phieu cho trong tren tang giam bao nhieu the nao gi khi tu den luc bang trung binh "
    "xem tra hoi check xin lay tim mua ban tinh cap hien tai san giao dich du lieu "
    "stock price of for the today on is at and with model models".split()
)


def _stock_opinion(code):
    """So sánh giá với trung bình cùng phiên để diễn giải xu hướng mà không đoán tương lai."""
    plan = [(name, {"symbol": code}) for name in ("query_stock_data", "calculate_indicators")]
    tools = orchestration.retrieve(plan, execute_tool, 15)
    data = {t["tool_name"]: t["tool_result"] for t in tools if not t["error"]}
    quote = data.get("query_stock_data", {})
    indicators = data.get("calculate_indicators", {})
    close = quote.get("last_close", quote.get("close"))
    average = indicators.get("sma_20")
    answer = f"Mình chưa có đủ dữ liệu gần đây để nhận xét về **{code}**."
    if close and quote.get("latest_session"):
        answer = f"Ngày {quote['latest_session']}, **{code}** đóng cửa ở {close:,.2f} {currency_for_symbol(code)}."
        if (indicators.get("latest_session") == quote["latest_session"]
                and isinstance(average, float | int) and 0 < average < float("inf")):
            gap = close / average - 1
            direction = "cao hơn" if gap > 0 else "thấp hơn"
            verdict = (f"{direction} mức trung bình 20 phiên khoảng {abs(gap):.1%}"
                       if abs(gap) >= 0.0005 else "gần bằng mức trung bình 20 phiên")
            answer += f" Giá đang **{verdict}**. Chỉ riêng so sánh này chưa đủ để kết luận giá sẽ tăng hay giảm."
        else:
            answer += " Mình chưa có đủ dữ liệu cùng phiên để đánh giá xu hướng."
    return {"assistant_message": answer, "tools": tools, "tool_count": len(tools), "answer_source": "local",
            "suggested_questions": [f"Tin tức {code}", f"Phân tích kỹ thuật {code}"]}


_OPINION = re.compile(
    rf"\b(?:nghĩ (?:sao|gì) về|nghi (?:sao|gi) ve|đánh giá|danh gia|nhận xét|nhan xet|"
    rf"nhận định|nhan dinh|quan điểm về|phân tích|phan tich|think (?:of|about)|opinion on)"
    rf"(?:\s+(?:về|ve|mã|ma|cổ phiếu|co phieu|giúp mình|giúp tôi|cho mình|cho tôi))*"
    rf"\s+(?P<code>{_QUOTE_TICKER})(?:\s+(?:nhé|với|đi|thế nào|ra sao|như thế nào))?[?!.]*$", re.I,
)


def _opinion_target(message):
    """Chỉ xử lý yêu cầu nhận xét một mã độc lập, tránh nuốt câu hỏi về chủ đề hoặc nhiều mã."""
    match = _OPINION.search(message.rstrip())
    if not match or not re.fullmatch(r"(?:bạn|ban|anchor|hãy|hay|thử|giúp|mình|tôi|cho|xin|"
                                     r"theo|bạn có thể|you|what|do|your|is|[\s,])*",
                                     match.string[:match.start()], re.I):
        return None
    code = match["code"].lstrip("$")
    if (code.lower() in _NOT_CODES or code.lower() in {"anchor", "gemini", "rag", "api", "bitcoin", "chatgpt"}
            or code.isdecimal() or len(code) > 15):
        return None
    return match


def _unknown_target(message: str) -> re.Match | None:
    """Trả vị trí mã chưa rõ để có thể thay đúng phần đó khi người dùng trả lời."""
    opinion = _opinion_target(message)
    if opinion and opinion["code"].upper().lstrip("$") not in ALL_SYMBOLS:
        return opinion
    short = _SHORT_REQUEST.fullmatch(message)
    if short and short["code"].upper() in _MARKET_SUFFIXES and not _is_valid_ticker(short["code"]):
        return short
    for pattern in (_TARGET, _BEFORE_PRICE):
        for match in pattern.finditer(message):
            code = match["code"].upper().lstrip("$")
            if code.lower() in _NOT_CODES or len(code) > 15:
                continue
            if has_time_reference(code) or re.fullmatch(r"\d+\.\d+", code):
                continue
            # Phân biệt từ trong câu văn với mã viết thường ở cuối câu hoặc trước mốc thời gian.
            tail = without_time_reference(message[match.end():]).strip(" ?!.,")
            if code.isdecimal() and tail:
                continue
            if tail and not match["code"].isupper() and not re.match(
                r"^(?:hôm nay|hom nay|thì sao|như|ra sao|bao nhiêu|hiện tại|mới nhất|và|vs|tăng|giảm)\b", tail, re.I
            ) and code not in _MARKET_SUFFIXES and not (
                SIMULATION.search(match[0]) and re.match(r"^(?:di|voi|von|nhe|nha|giup)\b", fold_text(tail))
            ):
                continue
            if not _is_valid_ticker(code):
                return match
    return None


def _ask_code(code: str) -> dict[str, Any]:
    # Một hậu tố có thể ứng với nhiều cổ phiếu. Chỉ đưa ví dụ, không tự chọn thay người dùng.
    examples = markets.GROUPS.get(code, [])[:3]
    question = f"{_ASK_CODE}**{code}**. "
    if examples:
        market = markets.NAMES.get(code, code)
        question += f"Bạn muốn xem thị trường {market} hay một cổ phiếu cụ thể? Ví dụ {', '.join(examples)}."
    elif len(code) >= 3 and (similar := sorted({
        code[:i] + letter + code[i:] for i, letter in enumerate(code)
        if code[:i] + letter + code[i:] in ALL_SYMBOLS
    })):
        # Một ký tự lặp có thể đã bị gõ thiếu. Chỉ gợi ý, không tự đổi mã.
        examples = similar[:3]
        question += f"Bạn có muốn hỏi {' hay '.join(examples)} không? Nếu là mã khác, bạn gửi mã đầy đủ nhé."
    else:
        question += "Bạn kiểm tra lại ký hiệu hoặc gửi mã đầy đủ giúp mình nhé."
    return {"assistant_message": question, "clarification": True, "tools": [], "tool_count": 0,
            "answer_source": "local", "suggested_questions": examples}


_QUOTE_PAIR = re.compile(
    rf"(?:(?:so sánh|so sanh|compare)\s+(?:(?:giá|cổ phiếu|hai mã|mã|biến động của)\s+)*)?"
    rf"(?P<first>{_QUOTE_TICKER})\s*(?:\b(?:và|va|với|so với|and|with|vs\.?)\s+|[,/&])\s*"
    rf"(?P<second>{_QUOTE_TICKER})(?:\s+hôm nay)?[?!.]*",
    re.IGNORECASE,
)


# Ở nhánh có return, trả về 2 giá trị theo thứ tự first, second.
def _comparison_pair(message: str) -> tuple[str, str] | None:
    cleaned = without_time_reference(message)
    cleaned = re.sub(r"^\s*(?:vào|vao|lúc|luc|on)?[\s,]+", "", cleaned, flags=re.I)
    cleaned = re.sub(r"(?:\s+(?:ngày|ngay|vào|vao|lúc|luc|á|ạ|à|nha|nhé|nhe|đó|do))+[?!.]*$",
                     "", cleaned.strip(), flags=re.I)
    match = _QUOTE_PAIR.fullmatch(cleaned.strip())
    if not match:
        return None
    first, second = (value.upper().lstrip("$") for value in match.groups())
    if first != second and _is_valid_ticker(first) and _is_valid_ticker(second):
        return first, second
    if re.match(r"^(so sánh|so sanh|compare)\s", cleaned.strip(), re.I):
        for code in (first, second):
            if code.lower() not in _NOT_CODES and not _is_valid_ticker(code):
                raise ValueError(f"Mình chưa xác định được mã {code}. Bạn muốn so sánh hai mã nào?")
    return None


# Kết quả là từ điển với các khóa như assistant_message, tools, tool_count, suggested_questions.
def _compare_quotes(pair: tuple[str, str], when: dict | None = None) -> dict[str, Any]:
    name = "query_historical_price" if when else "query_stock_data"
    traces = orchestration.retrieve([(name, {"symbol": s, **(when or {})}) for s in pair], execute_tool, 15)
    lines = []
    if when and when.get("sessions_ago"):
        lines.append(f"Mình lùi **{when['sessions_ago']} phiên** từ phiên gần nhất của từng mã tính đến {when['as_of']}.")
    elif when:
        lines.append(f"Bạn hỏi ngày **{when['as_of']}**. Mình dùng phiên gần nhất có dữ liệu tính đến ngày đó.")
    changes = {}
    dates = {}
    for symbol, trace in zip(pair, traces, strict=True):
        quote = trace["tool_result"]
        error = quote.get("error")
        if error:
            lines.append(f"- **{symbol}** · Chưa lấy được dữ liệu giá. {error}")
            continue
        day = quote.get("latest_session")
        dates[symbol] = day
        price = f"{quote['last_close']:,.2f} {currency_for_symbol(symbol)}"
        change = "chưa đủ hai phiên để tính biến động"
        if quote["bars"] >= 2 and quote.get("change_pct") is not None:
            changes[symbol] = quote["change_pct"]
            change = f"{changes[symbol]:+.2%} so với phiên trước"
        lines.append(f"- **{symbol}** · {day or 'Chưa xác định ngày phiên'} · "
                     f"Đóng cửa {price}, {change}, khối lượng {quote['volume']:,.0f}.")

    first, second = pair
    if len(changes) == 2 and all(dates.values()):
        if dates[first] != dates[second]:
            lines.append("\nHai mã có ngày dữ liệu cuối khác nhau.")
        else:
            gap = round((changes[first] - changes[second]) * 100, 2)
            if gap == 0:
                lines.append("\nHai mã có mức thay đổi bằng nhau khi làm tròn đến 0,01 điểm phần trăm.")
            else:
                # Python xét gap > 0 rồi chỉ tính nhánh được chọn để gán cho (higher, lower).
                higher, lower = pair if gap > 0 else (second, first)
                lines.append(f"\nMức thay đổi của {higher} cao hơn {lower} {abs(gap):.2f} điểm phần trăm.")
    return {"assistant_message": normalize_markdown("\n".join(lines)), "tools": traces,
            "tool_count": len(traces), "suggested_questions": [f"Phân tích kỹ thuật {s}" for s in pair]}


# Tìm mã trong câu hỏi: bỏ cụm MA crossover, ưu tiên mã dài rồi dùng mã mặc định hợp lệ.
# Tách mã chứng khoán từ văn bản để công cụ truy vấn đúng mã.
def _extract_symbol(text: str, default_symbol: str | None, *, lookup_stored: bool = True) -> str:
    """Extract a ticker from a Vietnamese / English user question.

    We only ever return a configured symbol or a ticker verified in storage. Earlier
    versions fell back to "any 2-5 char uppercase token", which mis-read prose
    ("con AI này" -> AI, "cảm giác" -> CON) and fired tools against symbols
    that were never ingested. Better to fall back to the user's selection.

    WHY ALL_SYMBOLS AND NOT GLOBAL_SYMBOLS
    --------------------------------------
    ``GLOBAL_SYMBOLS`` only holds the yfinance universe. Every Vietnamese
    ticker lives in ``VN_SYMBOLS`` instead, so searching only GLOBAL_SYMBOLS
    meant "giá VCB hôm nay" resolved to the UI selection (AAPL) rather than
    to VCB. The agent then answered a question about VCB with AAPL's price.
    """
    upper = text.upper()

    # MA is also Mastercard's ticker. In a strategy name it must not win
    # over a shorter requested ticker such as A, F or V.
    upper = re.sub(r"\bMA\s+CROSS\s*OVER\b", " ", upper)

    # Archived/new tickers have the same priority as configured instruments.
    # Otherwise a short configured ticker in prose ("so", "on") can beat
    # the actual longer ticker such as WBA from the storage inventory.
    configured = set(ALL_SYMBOLS)
    tokens = re.findall(r"(?<![\w.^=\-])\^?[A-Z0-9]+(?:[.=\-][A-Z0-9]+)*(?![\w.^=\-])", upper)
    # Trong biểu thức tạo explicit, s lần lượt nhận từng phần tử của tokens. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    explicit = [s for s in tokens if s in configured and len(s) >= 3]
    if explicit:
        return min(explicit, key=lambda s: (-len(s), s))
    if re.search(r"\b(tai lieu|kien thuc)\b", fold_text(text)) or orchestration.general_news(text):
        return (default_symbol or "AAPL").upper()
    if not lookup_stored:
        return (default_symbol or "AAPL").upper()
    known = configured | set(stored_symbols())
    for symbol in sorted(known, key=lambda s: (-len(s), s)):
        if _mentions_symbol(upper, symbol):
            return symbol

    fallback = (default_symbol or "AAPL").upper()
    return fallback if fallback in known else "AAPL"


# Lưu biểu thức tìm mã vào bộ nhớ đệm; ranh giới loại trừ cả ký tự đặc biệt thuộc mã chứng khoán.
@lru_cache(maxsize=2048)
def _ticker_pattern(symbol: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![\w.^=\-]){re.escape(symbol.upper())}(?![\w.^=\-])")


# Kiểm tra mã xuất hiện độc lập, tránh nhầm mã ngắn nằm bên trong mã khác.
def _mentions_symbol(text: str, symbol: str) -> bool:
    """Return True when *symbol* appears as a standalone token in *text*.

    Used to tell "the user named this ticker" apart from "no ticker was
    named at all", which matters because AAPL is both a real ticker and the
    agent's default fallback — so a plain equality check against the
    fallback cannot distinguish "asked about AAPL" from "asked about
    something else".
    """
    # Indexes can start with '^'; ticker punctuation also belongs to the
    # token so a short ticker cannot match inside a different instrument.
    return bool(_ticker_pattern(symbol).search(text.upper()))


# Nhận diện ý định tài chính bằng tập từ khóa tiếng Việt và tiếng Anh sau khi chuẩn hóa chữ thường.
def _has_finance_intent(text: str) -> bool:
    """Return True if the user is asking about a stock, indicator, or model.

    Used as a guard so we don't accidentally fire a tool just because
    the message contains a stray uppercase token (e.g. "bạn khoẻ ko"
    contains "KO" but the user isn't asking about Coca-Cola).
    """
    keywords = (
        # Vietnamese intent (with and without diacritics — user input may arrive
        # as partially-normalised text, e.g. "phan tich" vs "phân tích")
        "phân tích", "phan tich", "giá",
        "chỉ báo", "chi báo", "kỹ thuật", "ky thuat",
        "cổ phiếu", "co phieu", "cổ tức", "co tuc",
        "dự báo", "du bao", "backtest", "so sánh", "so sanh",
        "mô hình", "mo hinh", "lợi nhuận", "loi nhuan",
        "doanh thu", "doanh thu", "thị trường", "thi truong",
        "vn-index", "vnindex", "hose", "hnx",
        "khối lượng", "khoi luong", "thanh khoản", "thanh khoan",
        "tín hiệu", "tin hieu", "ngành", "nganh",
        "open", "close", "high", "low", "volume",
        # Indicators / models / strategies
        "rsi", "macd", "sma", "ema", "bollinger", "atr", "adx", "obv", "vwap", "stoch",
        "lstm", "arima", "linear", "regression", "model",
        "ma crossover", "crossover", "rsi strategy",
        # English verbs
        "analyze", "analyse", "price", "chart", "forecast",
        "compare", "backtest", "back-test", "show me", "tell me about",
        "what about", "how is", "how's",
    )
    for kw in keywords:
        if kw in text:
            return True
    return False


# "Pure" finance intent means the user is asking about a *specific* stock
# operation that should hit one of the 13 stock tools, NOT a generic
# project question. We require either a known ticker in the message or one
# of the more specific finance verbs. Bare "model" / "kiến trúc" / "công
# nghệ" are not enough — those belong to the project handler.
# Nhóm từ khóa tài chính cụ thể giúp phân biệt thao tác chứng khoán với câu hỏi chung về dự án.
_PURE_FINANCE_KEYWORDS = (
    "rsi", "macd", "sma", "ema", "bollinger", "atr", "adx", "obv", "vwap", "stoch",
    "chỉ báo", "chi báo", "kỹ thuật", "ky thuat",
    "phân tích kỹ thuật", "phan tich ky thuat",
    "dự báo", "du bao", "backtest", "walk-forward", "walkforward",
    "walk forward", "so sánh", "so sanh", "compare",
    "cổ tức", "co tuc", "tài chính", "doanh thu", "lợi nhuận",
    "forecast", "ma crossover", "crossover", "rsi strategy",
    "income statement", "balance sheet", "cash flow",
    "orderbook", "sổ lệnh", "so lenh",
    "chỉ số", "chi so", "vn-index", "vnindex", "^gspc", "^dji", "^ixic",
)


# Kiểm tra từ khóa tài chính cụ thể hoặc mã đã biết, phục vụ phân nhánh câu hỏi hệ thống.
def _is_pure_finance_intent(text: str) -> bool:
    """True when the question is unambiguously about stock data, not the project.

    A question like "phân tích AAPL" or "RSI của VCB" returns True. A question
    like "đã train được những model nào?" or "kiến trúc hệ thống" returns
    False, even though the bare keyword matcher would catch them.
    """
    for kw in _PURE_FINANCE_KEYWORDS:
        if kw in text:
            return True
    # A real ticker mentioned alongside any finance intent is pure finance.
    sym = _extract_symbol(text, None)
    if _mentions_symbol(text, sym):
        return True
    return False


# ── Project / system question detection (used by the offline router) ────────
# When the LLM is unavailable (Gemini quota exhausted, no API key, network
# down) we still want the demo to be useful for questions about the platform
# itself. The user can ask "how many symbols?", "what's the architecture?",
# "which models are supported?" and the agent will call the matching
# ``system_tools`` function and render a Vietnamese answer from real data.

# Danh sách từ khóa nhận diện câu hỏi về kiến trúc, dữ liệu, mô hình và vận hành hệ thống.
PROJECT_TOOLS = {"get_public_guide", "get_system_architecture", "get_storage_stats", "get_symbols_info", "get_trained_models"}

PROJECT_INTENT_KEYWORDS = (
    # Vietnamese
    "đồ án", "do an", "dự án", "du an", "hệ thống", "he thong", "hệ thống này",
    "kiến trúc", "kien truc", "cấu trúc", "cau truc",
    "stack", "công nghệ", "cong nghe", "tech stack",
    "có bao nhiêu mã", "bao nhieu ma", "tổng số mã", "tong so ma",
    "số mã", "so ma", "số lượng mã", "so luong ma",
    "danh sách mã", "danh sach ma", "bao nhiêu mã", "bao nhieu ma",
    "theo dõi", "theo doi", "track", "supported",
    "đã train", "da train", "model đã train", "mo hinh da train",
    "mô hình nào", "mo hinh nao", "những model nào", "nhung model nao",
    "kiến trúc lakehouse", "kien truc lakehouse",
    "bronze", "silver", "gold",
    "minio", "minio có", "minio co", "file parquet", "dung lượng", "dung luong",
    "parquet", "csv",
    "walk-forward", "walk forward", "walkforward",
    "spark", "fastapi", "minio", "mysql",
    "auto refresh", "auto-refresh", "auto refresh pipeline",
    "cấu hình", "cau hinh", "config", "configuration",
    "database gì", "database gi", "lưu trữ", "luu tru", "storage",
    "nguồn dữ liệu", "nguon du lieu", "data source", "data provider",
    "api nguồn", "api nguon", "providers",
    "bootstrap", "infrastructure", "hạ tầng", "ha tang",
    "việt nam", "viet nam", "hose", "hnx", "ssi", "iboard",
    "cổ phiếu việt", "co phieu viet",
    "mã việt", "ma viet",
    "hỗ trợ mã", "ho tro ma", "hỗ trợ cổ phiếu", "ho tro co phieu",
    "được hỗ trợ", "duoc ho tro",
    # English
    "architecture", "project", "system", "platform",
    "how many symbols", "how many stocks", "how many tickers",
    "which models", "what models", "trained models",
    "tech stack", "technology stack", "technologies",
    "data sources", "data providers",
    "what is this", "what is the", "explain the system",
    "tell me about the project", "tell me about the system",
    "about the project", "about the system", "about the platform",
)


# Duyệt từ khóa dự án và trả về ngay khi có chuỗi khớp trong văn bản đã chuẩn hóa.
def _has_project_intent(text: str) -> bool:
    """Return True if the user is asking about the platform itself.

    Project questions are about the *project* (architecture, models, symbols,
    tech stack) — distinct from *finance* questions about a specific stock.
    The two sets are intentionally disjoint: a "phân tích VCB" message should
    NOT be classified as project intent even if the user also asks "đồ án
    này dùng gì?".
    """
    for kw in PROJECT_INTENT_KEYWORDS:
        if kw in text:
            return True
    return False


# Ánh xạ câu hỏi hệ thống sang một công cụ, tham số lọc và mẫu câu trả lời tương ứng.
# Xử lý câu hỏi về chính Anchor dựa trên thông tin dự án.
def _handle_project_question(user_message: str, text: str) -> dict[str, Any]:
    """Run the matching system_tools call and synthesise a Vietnamese answer.

    Used by the offline router when the LLM is unreachable. Maps the
    detected project intent to a single ``system_tools`` function call, then
    composes a natural-language reply. Errors are surfaced as warnings, never
    fabricated.
    """
    tool_name = "get_system_architecture"  # sensible default
    # Mặc định chọn thông tin kiến trúc; các nhánh tiếp theo chọn danh mục mã, lưu trữ hoặc mô hình.
    tool_args: dict[str, Any] = {}
    if re.search(r"\b(mã|ma|symbols?|tickers?|track|theo dõi|theo doi)\b", text):
        # Với câu hỏi danh mục mã, nhận diện thêm vùng thị trường để giới hạn kết quả.
        tool_name = "get_symbols_info"
        if any(kw in text for kw in ("việt nam", "viet nam", "vn", "hose", "hnx", "ssi", "iboard")):
            tool_args = {"region": "vn"}
        elif any(kw in text for kw in ("us", "mỹ", "my", "american")):
            tool_args = {"region": "us"}
        elif any(kw in text for kw in ("crypto", "bitcoin", "btc")):
            tool_args = {"region": "crypto"}
        elif any(kw in text for kw in ("index", "chỉ số", "chi so", "s&p", "dow", "nasdaq")):
            tool_args = {"region": "index"}
    elif any(
        # Với câu hỏi lưu trữ, chọn thống kê theo lớp bronze, silver, gold hoặc models khi có từ khóa.
        kw in text
        for kw in (
            "storage", "minio", "file", "parquet", "dung lượng", "dung luong",
            "object", "bucket", "layer",
        )
    ):
        if not any(word in text for word in STORAGE_QUERY_TERMS):
            return _guide_reply("storage")
        # Storage question — only fire storage tool when the user is
        # clearly asking about storage, not when "layer" happens to be in
        # the message (it isn't normally).
        tool_name = "get_storage_stats"
        if any(kw in text for kw in ("bronze",)):
            tool_args = {"layer": "bronze"}
        elif any(kw in text for kw in ("silver",)):
            tool_args = {"layer": "silver"}
        elif any(kw in text for kw in ("gold",)):
            tool_args = {"layer": "gold"}
        # Với câu hỏi mô hình đã huấn luyện, thêm bộ lọc mã nếu trích xuất được mã khác AAPL.
        elif "model" in text:
            tool_args = {"layer": "models"}
    elif any(
        kw in text
        for kw in (
            "train", "đã train", "da train", "mô hình nào", "mo hinh nao",
        )
    ):
        # "đã train được model nào" → trained models. Distinguish from
        # "đã train model VCB" (per-symbol) by looking for a ticker.
        tool_name = "get_trained_models"
        # Với câu hỏi kiến trúc, chọn mức chi tiết đầy đủ hoặc tóm tắt theo từ khóa.
        sym = _extract_symbol(user_message, None)
        if sym and sym != "AAPL":
            tool_args = {"symbol": sym}
    elif any(
        kw in text
        for kw in (
            "kiến trúc", "kien truc", "cấu trúc", "cau truc",
            "stack", "công nghệ", "cong nghe", "tech stack",
            "đồ án", "do an", "dự án", "du an", "hệ thống", "he thong",
        )
    ):
        tool_name = "get_system_architecture"
        # Detail level: "full" if user explicitly wants depth
        # Gọi hàm được chọn; lỗi bất kỳ được đưa vào vết thay vì tạo số liệu thay thế.
        if any(kw in text for kw in ("chi tiết", "chi tiet", "đầy đủ", "day du", "full", "tất cả", "tat ca")):
            tool_args = {"detail_level": "full"}
        else:
            tool_args = {"detail_level": "summary"}

    result = execute_tool(tool_name, tool_args)
    message = _render_project_answer(user_message, tool_name, result)
    return {
        "assistant_message": message,
        "tools": [
            {
                "tool_name": tool_name,
                "tool_arguments": tool_args,
                "tool_result": result,
                "error": result.get("error"),
            }
        ],
        "suggested_questions": _project_suggestions(),
        "tool_count": 1,
    }


# Chuyển kết quả công cụ hệ thống thành các dòng văn bản; trả lỗi trực tiếp nếu kết quả báo lỗi.
def _render_project_answer(question: str, tool_name: str, result: dict[str, Any]) -> str:
    """Synthesise a Vietnamese answer for a project question from tool data."""
    if isinstance(result, dict) and result.get("error"):
        return f"Tool `{tool_name}` lỗi: {result['error']}"

    lines: list[str] = []
    if tool_name == "get_public_guide":
        return result["text"]

    if tool_name == "get_symbols_info":
        # Trình bày số lượng mã theo khu vực cùng mẫu mã, nhà cung cấp và ghi chú nếu có.
        total = result.get("total_symbols", 0)
        # Tra 'regions' trong result. Nếu thiếu khóa, regions nhận {}.
        regions = result.get("regions", {})
        lines.append(
            f"Hệ thống cấu hình **{total} mã duy nhất**, các nhóm như sau:"
        )
        lines.append(f"- US (blue-chips/mid-cap): {regions.get('us', 0)} mã")
        lines.append(f"- Toàn cầu (GLOBAL_SYMBOLS): {regions.get('global', 0)} mã")
        lines.append(f"- Chỉ số thị trường: {regions.get('market_indexes', 0)} mã")
        lines.append(f"- Crypto: {regions.get('crypto', 0)} mã")
        lines.append(f"- Việt Nam: {regions.get('vn', 0)} mã")
        if result.get("us_symbols_total"):
            lines.append("")
            lines.append(f"Một số mã US mẫu: {', '.join(result.get('sample_us_symbols', [])[:15])}")
        if result.get("vn_provider"):
            lines.append("")
            lines.append(f"Mã Việt Nam dùng provider: {result.get('vn_provider')}")
        notes = result.get("notes")
        if notes:
            lines.append("")
            lines.append(f"**Lưu ý**: {notes}")

# Tổng hợp số mô hình, phân bố kiến trúc, chỉ số đánh giá và trạng thái chưa huấn luyện.

    elif tool_name == "get_trained_models":
        sym_filter = result.get("filter_symbol")
        # Tra 'summary' trong result. Nếu thiếu khóa, summary nhận {}.
        summary = result.get("summary", {})
        total = summary.get("total_models", 0)
        if sym_filter:
            lines.append(f"Model đã train cho **{sym_filter}**: {total} mô hình.")
        else:
            lines.append(
                f"Toàn hệ thống đã train **{total} mô hình** cho "
                f"**{summary.get('symbols_with_at_least_one_model', 0)} mã**."
            )
        # Tra 'models_by_model_name' trong summary. Nếu thiếu khóa, by_name nhận {}.
        by_name = summary.get("models_by_model_name", {})
        if by_name:
            lines.append("")
            lines.append("Phân bổ theo kiến trúc:")
            for name, count in sorted(by_name.items(), key=lambda kv: -kv[1]):
                lines.append(f"- {name}: {count} model")
        sample = summary.get("trained_symbols_sample") or []
        if sample:
            lines.append("")
            lines.append(f"Một số mã đã train (mẫu): {', '.join(sample)}")
        supported = result.get("model_architecture_supported", [])
        if supported:
            lines.append("")
            lines.append(f"Hệ thống hỗ trợ các kiến trúc: {', '.join(supported)}")
        models = result.get("models") or []
        if models:
            lines.append("")
            lines.append("Top models (MAE/RMSE/MAPE/DA):")
            for rec in models[:8]:
                lines.append(
                    f"- {rec.get('symbol', '?')} / {rec.get('model_name', '?')}: "
                    f"MAE={rec.get('mae')}, RMSE={rec.get('rmse')}, "
                    f"MAPE={rec.get('mape')}%, DA={rec.get('directional_accuracy')}%"
                )
        if total == 0:
            lines.append("")
            lines.append(
                "Chưa có mô hình nào được train. Hãy dùng endpoint "
                "`/api/v1/forecasting/train/{symbol}` để train model đầu tiên."
            # Liệt kê các lớp dữ liệu, nhà cung cấp, mô hình, công nghệ và cấu hình runtime.
            )

    elif tool_name == "get_system_architecture":
        # Tra 'runtime' trong result. Nếu thiếu khóa, runtime nhận {}.
        runtime = result.get("runtime", {})
        lines.append(f"**{result.get('project_name', 'Anchor')}** — {result.get('purpose', '')}")
        layers = result.get("layers", {})
        for name, info in layers.items():
            lines.append(f"- **{name.upper()}**: {info.get('description', '')}")
        lines.append("")
        lines.append("**Data providers**: " + ", ".join(result.get("data_providers", [])))
        lines.append("**ML models**: " + ", ".join(result.get("models", [])))
        # Tra 'backtesting' trong result. Nếu thiếu khóa, bt nhận {}.
        bt = result.get("backtesting", {})
        lines.append(
            f"**Backtest**: {', '.join(bt.get('strategies', []))} + "
            f"{bt.get('validation', '')}"
        )
        # Tra 'tech_stack' trong result. Nếu thiếu khóa, ts nhận {}.
        ts = result.get("tech_stack", {})
        lines.append("")
        lines.append("**Tech stack runtime**:")
        for k, v in ts.items():
            lines.append(f"- {k}: {v}")
        # Tra 'auto_refresh' trong result. Nếu thiếu khóa, ar nhận {}.
        ar = result.get("auto_refresh", {})
        lines.append("")
        if ar.get("enabled"):
            startup = "bật" if ar.get("on_startup") else "tắt"
            lines.append(f"Auto-refresh trong API: khởi động {startup}, chu kỳ {ar['interval_seconds']} giây.")
        else:
            lines.append(f"Auto-refresh trong API đang tắt. Bộ điều phối: {ar.get('orchestrator')}.")
        lines.append("")
        lines.append(
            f"**Runtime hiện tại**: storage_backend=`{runtime.get('storage_backend', '?')}`, "
            f"data_source=`{runtime.get('data_source', '?')}`, "
            f"spark=`{runtime.get('use_spark')}`, "
            f"llm=`{runtime.get('llm_provider')}`"
        )
        lines.append(f"Agent có {result.get('agent_tools_count', 0)} công cụ đã đăng ký.")
        vn_rt = result.get("vietnam_realtime")
        if vn_rt:
            lines.append("")
            lines.append(
                f"**VN realtime**: {vn_rt.get('ws_provider')} — boards: "
                f"{', '.join(vn_rt.get('boards', []))}"
            )

    # Trình bày số object, dung lượng và trạng thái lỗi theo từng lớp lưu trữ.
    elif tool_name == "get_storage_stats":
        # Tra 'storage_backend' trong result. Nếu thiếu khóa, backend nhận '?'.
        backend = result.get("storage_backend", "?")
        lines.append(f"**Storage backend hiện tại**: `{backend}`")
        buckets = result.get("buckets", {})
        if buckets:
            lines.append("")
            lines.append("Số object ở mỗi layer:")
            # items() lấy từng cặp khóa và giá trị của buckets để gán vào (name, stats).
            for name, stats in buckets.items():
                cnt = stats.get("count", -1)
                if cnt is None or cnt < 0:
                    lines.append(f"- {name}: lỗi ({stats.get('error', '?')})")
                else:
                    extra = ""
                    if "size_mb" in stats:
                        extra = f", {stats['size_mb']} MiB"
                    lines.append(f"- {name}: {cnt} object{extra}")
        summary = result.get("summary", {})
        # Trong biểu thức tạo failed_layers, (name, stats) lần lượt nhận từng phần tử của buckets.items().
        # Phần if giữ lại các phần tử thỏa điều kiện.
        failed_layers = [name for name, stats in buckets.items() if stats.get("count", -1) < 0]
        if not failed_layers and summary.get("total_objects") is not None:
            lines.append("")
            lines.append(
                f"**Tổng**: {summary['total_objects']} object trong "
                f"{summary.get('layers_with_data', 0)} layer(s) có dữ liệu."
            )
        elif failed_layers:
            lines.append("")
            lines.append("Chưa thể tính tổng số object vì không đọc được: " + ", ".join(failed_layers) + ".")
        if "total_bytes" in summary:
            lines.append(f"Dung lượng các lớp đã chọn: {summary['total_bytes'] / 2**20:,.2f} MiB.")
        live = result.get("live_counts") or {}
        if live:
            lines.append("")
            lines.append("Live counts (số symbol có ≥1 partition ở mỗi layer):")
            # items() lấy từng cặp khóa và giá trị của live để gán vào (k, v).
            for k, v in live.items():
                lines.append(f"- {k}: {v}")
        if "mysql_connected" in result:
            lines.append("")
            lines.append(f"MySQL connected: {result['mysql_connected']}")

    # Công cụ không thuộc các nhánh trên được hiển thị dưới dạng JSON giới hạn độ dài.
    else:
        lines.append("Chưa có mẫu hiển thị cho công cụ này.")

    return "\n".join(lines)


# Các câu hỏi gợi ý cố định cho nhánh thông tin dự án.
def _project_suggestions() -> list[str]:
    return [
        "Đồ án này sử dụng những công nghệ gì?",
        "Hệ thống có bao nhiêu mã cổ phiếu?",
        "Đã train được những model nào?",
        "MinIO đang lưu trữ bao nhiêu file?",
    ]


# Dựng câu trả lời tài chính cục bộ từ từng kết quả, kèm cảnh báo và lỗi nếu có.
# Chuyển kết quả có cấu trúc từ công cụ thành câu trả lời đọc được.
def _render_local_answer(question: str, collected: dict[str, Any]) -> str:
    lines: list[str] = []
    # Duyệt từng công cụ; kết quả lỗi được thông báo riêng và bỏ qua phần định dạng số liệu.
    for name, result in collected.items():
        if isinstance(result, dict) and result.get("error"):
            if name in {"query_historical_price", "run_backtest"}:
                lines.append(result["error"])
                continue
            lines.append(f"Tool `{name}` thất bại: {result['error']}")
            continue
        # Diễn giải chỉ báo và dữ kiện xu hướng, động lượng, biến động thành các dòng dễ đọc.
        if name == "calculate_indicators":
            if result.get("latest_session"):
                lines.append(f"{result['symbol']} · Phiên {result['latest_session']}.")
            lines.append(explain_rsi(result.get("rsi")))
            lines.append(f"Giá đóng cửa trung bình trong 20 phiên (SMA 20) là {number_vi(result.get('sma_20'))}, "
                         f"trong 50 phiên là {number_vi(result.get('sma_50'))}.")
            lines.append(f"MACD (chênh lệch giữa hai đường EMA) là {number_vi(result.get('macd'))}.")
            trend = (result.get("summary") or {}).get("trend") or {}
            if trend.get("code"):
                lines.append(_describe_trend(trend["code"]))
        elif name == "run_backtest":
            lines.append(describe_simulation(question, result))
        elif name == "run_walk_forward":
            summary = result.get("summary") or {}
            lines.append(
                f"Kiểm thử cuốn chiếu cho {result.get('symbol')} qua {summary.get('total_windows', 0)} cửa sổ thời gian liên tiếp. "
                f"Tỷ suất sinh lời trung bình khi kiểm tra là {number_vi(summary.get('avg_test_return'), True)}, "
                f"so với {number_vi(summary.get('avg_benchmark_return'), True)} nếu mua và nắm giữ."
            )
        elif name == "forecast_stock":
            if not result.get("forecast_available"):
                lines.append(
                    f"Chưa có dự báo tương lai cho {result.get('symbol')}: "
                    f"{result.get('forecast_reason') or 'Không có điểm dự báo hợp lệ.'}"
                )
                continue
            metrics = result.get("metrics") or {}
            predicted = result.get("latest_predicted")
            reference = result.get("reference_close")
            vs_today = result.get("predicted_return")
            da = result.get("directional_accuracy")
            if da is None:
                da = metrics.get("directional_accuracy")
            if predicted is not None:
                # Python xét vs_today is not None rồi chỉ tính nhánh được chọn để gán cho vs_text.
                vs_text = f", lệch {vs_today * 100:.2f}% so với giá đóng cửa gần nhất" if vs_today is not None else ""
                lines.append(
                    f"Giá đóng cửa ước tính của {result.get('symbol')} phiên {result.get('target_timestamp')}: "
                    f"{predicted:.4f}{vs_text}."
                )
            if reference is not None:
                lines.append(f"Giá đóng cửa dùng làm mốc: {float(reference):.4f}.")
            if result.get("band_low") is not None and result.get("band_high") is not None:
                lines.append(
                    f"Khoảng giá ước tính từ sai số lịch sử: "
                    f"{result['band_low']:.4f} – {result['band_high']:.4f}."
                )
            if da is not None:
                lines.append(
                    f"Tỷ lệ dự báo đúng hướng cho phiên kế tiếp trên dữ liệu kiểm tra là {number_vi(da, True)}. "
                    "Đây không phải xác suất giá tăng ở phiên tới."
                )
            lines.append(
                result.get("reading_note")
                or "Giá thực tế có thể nằm ngoài khoảng ước tính."
            )
            lines.append(result.get("disclaimer", ""))
        elif name == "compare_five_session_paths":
            lines.append(f"{result['symbol']} có {result['windows']} cửa sổ hồi cứu 5 phiên trên Gold.")
            names = {"direct": "Hồi quy trực tiếp", "recursive": "Hồi quy đệ quy", "persistence": "Giữ nguyên giá",
                     "arima": "ARIMA", "lstm": "LSTM"}
            for score in result["scores"]:
                lines.append(f"- {names[score['method']]} · MAE T+5 {score['mae_by_step'][-1]:.3f}, "
                             f"đúng chiều từng bước {score['daily_direction_accuracy']:.1%}. "
                             f"Sai số T+5 lớn nhất {score['worst_final_error']:.3f} ở mốc {score['worst_origin'][:10]}.")
        elif name == "compare_models":
            lines.append(f"So sánh mô hình cho {result.get('symbol')}:")
            for item in result.get("models") or []:
                mape = item.get("mape")
                lines.append(
                    f"- {item.get('model_name')}: MAE {number_vi(item.get('mae'))}, "
                    f"RMSE {number_vi(item.get('rmse'))}, MAPE {number_vi(mape / 100 if mape is not None else None, True)}, "
                    f"đúng hướng {number_vi(item.get('directional_accuracy'), True)}."
                )
            if result.get("models"):
                lines.append(f"Giữ nguyên giá trên cùng {result['comparison_points']} phiên kiểm tra · MAE {number_vi(result['baseline_mae'])}.")
                lines.append("MAE và RMSE cùng đơn vị với giá. Sai số càng nhỏ, dự báo càng sát giá thực tế trong kỳ kiểm tra.")
            else:
                lines.append(result.get("note") or "Chưa có dữ liệu để so sánh.")
        elif name in {"query_stock_data", "get_market_summary", "query_historical_price"}:
            # Tra 'last_close' trong result. Nếu thiếu khóa, close nhận result.get('close').
            close = result.get("last_close", result.get("close"))
            change = result.get("change_pct")
            symbol = result.get("symbol")
            if close is None or not symbol:
                lines.append("Chưa có giá đóng cửa.")
                continue
            show_session = True
            if name == "query_historical_price":
                if result.get("sessions_ago"):
                    lines.append(f"Lùi {result['sessions_ago']} phiên từ phiên gần nhất có dữ liệu ({result['anchor_session']}).")
                elif result["as_of"] != result["latest_session"]:
                    show_session = False
                    lines.append(f"Kho không có giá {symbol} ngày {result['as_of']}. "
                                 f"Phiên gần nhất trước đó có dữ liệu là {result['latest_session']}.")
            if name == "query_historical_price" and show_session:
                lines.append(f"Ngày {result['latest_session']}, **{symbol}** đóng cửa ở mức {close:,.2f} {currency_for_symbol(symbol)}.")
                show_session = False
            else:
                lines.append(f"{symbol} · Đóng cửa {close:,.2f} {currency_for_symbol(symbol)}.")
            if change is not None and result.get("bars", 2) >= 2:
                lines.append(f"Thay đổi so với phiên trước {change:+.2%}.")
            if result.get("volume") is not None:
                lines.append(f"Khối lượng {result['volume']:,.0f}.")
            if show_session and result.get("latest_session"):
                lines.append(f"Phiên {result['latest_session']}.")
        elif name == "get_fundamental_metrics":
            sym = result.get("symbol") or "mã được hỏi"
            metrics = result.get("metrics") or result
            if any(metrics.get(k) is not None for k in ("pe_ratio", "pb_ratio", "roe", "roa", "debt_to_equity", "dividend_yield", "eps")):
                # Surface the most thesis-relevant ratios first; keep the
                # English ticker names so the demo matches the report.
                ordered = ["pe_ratio", "pb_ratio", "roe", "roa",
                           "debt_to_equity", "dividend_yield", "eps"]
                lines.append(f"Chỉ số tài chính của {sym}:")
                for key in ordered:
                    if key in metrics and metrics[key] is not None:
                        lines.append(f"{key} = {metrics[key]}")
            else:
                lines.append(f"Chưa có chỉ số tài chính cho {sym}.")
        elif name in {"get_balance_sheet", "get_income_statement", "get_cash_flow"}:
            rows = result.get("data") or []
            lines.append(f"{result['symbol']} có {len(rows)} kỳ báo cáo.")
            for row in rows:
                lines.append("- " + ", ".join(f"{k} = {v}" for k, v in row.items() if v is not None))
        elif name == "get_market_index":
            quote = result.get("data") or {}
            close = quote.get("close")
            if close is None:
                lines.append(f"Chưa có giá chỉ số {result.get('index')}.")
            else:
                lines.append(f"{result['index']} đóng cửa ở {close:,.2f} điểm.")
        elif name == "get_orderbook":
            lines.append(f"{result['symbol']} · {result['timestamp']} · Giá mua tốt nhất "
                         f"{result['best_bid']}, giá bán tốt nhất {result['best_ask']}.")
    return "\n".join(lines)


# ── Suggested follow-up questions ─────────────────────────────────────────────
# We surface 3-4 prompts after every assistant message so the demo never
# gets stuck on "what now?" — even on the offline / rate-limited path.
# Questions are in Vietnamese (UI default) and keep English tickers + the
# English technical terms (RSI, MAE, MA Crossover, LSTM, …) intact, per
# the thesis writing convention.

# Gợi ý cố định sau lời chào, có chèn mã hiện tại.
def _greeting_suggestions(symbol: str) -> list[str]:
    return [
        f"Phân tích kỹ thuật {symbol}",
        f"So sánh 3 mô hình dự báo cho {symbol}",
        f"Mô phỏng giao cắt đường trung bình cho {symbol}",
        f"Báo cáo tài chính {symbol}",
    ]


# Gợi ý cố định khi không lập được kế hoạch công cụ trong chế độ cục bộ.
def _fallback_suggestions(symbol: str) -> list[str]:
    return [
        f"Phân tích kỹ thuật {symbol}",
        f"RSI và MACD của {symbol}",
        f"Dự báo {symbol} bằng LSTM",
        f"So sánh mô hình dự báo cho {symbol}",
    ]


# Chọn gợi ý tiếp theo theo công cụ ưu tiên trong kế hoạch; kế hoạch rỗng dùng gợi ý lời chào.
def _follow_up_suggestions(symbol: str, plan: list[tuple[str, dict[str, Any]]]) -> list[str]:
    """Return follow-up questions tailored to what was just executed.

    Each plan entry was already a (tool_name, args) tuple. We map the
    executed tool to a couple of natural next questions the user might
    want to drill into. ``plan`` may be empty (pure chitchat) — in that
    case we fall back to the greeting suggestions.
    """
    if plan and all(name in PROJECT_TOOLS for name, _ in plan):
        return _project_suggestions()
    if not plan:
        return _greeting_suggestions(symbol)
    # Trong biểu thức tạo tool_names, (name, _) lần lượt nhận từng phần tử của plan.
    tool_names = {name for name, _ in plan}
    # Tập tên công cụ phục vụ chọn công cụ chính theo thứ tự ưu tiên, không phụ thuộc thứ tự trong kế hoạch.
    # Pick a "primary" tool — first non-fallback plan entry — for the
    # best match. Order matters because some tool names co-occur
    # (query_stock_data + calculate_indicators).
    primary = next(
        (name for name in ("compare_models", "forecast_stock", "run_backtest",
                           "calculate_indicators", "query_stock_data",
                           "get_market_summary",
                           "get_fundamental_metrics")
         if name in tool_names),
        plan[0][0],
    )
    # Bảng mẫu câu hỏi liên quan đến từng loại công cụ; mã chứng khoán được chèn vào từng mẫu.
    table: dict[str, list[str]] = {
        "compare_models": [
            f"Dự báo {symbol} bằng LSTM",
            f"Mô phỏng giao cắt đường trung bình cho {symbol}",
            f"Phân tích kỹ thuật {symbol}",
        ],
        "forecast_stock": [
            f"So sánh mô hình dự báo cho {symbol}",
            f"Mô phỏng giao cắt đường trung bình cho {symbol}",
            f"RSI của {symbol} hiện tại",
        ],
        "run_backtest": [
            "So với mua và giữ thì sao?",
            "Mức giảm từ đỉnh là bao nhiêu?",
            "Đổi sang MA crossover" if plan[0][1].get("strategy") == "rsi_strategy" else "Đổi sang RSI",
        ],
        "calculate_indicators": [
            f"Dự báo {symbol} bằng LSTM",
            f"So sánh mô hình dự báo cho {symbol}",
            f"Mô phỏng giao cắt đường trung bình cho {symbol}",
        ],
        "query_stock_data": [
            f"Tính RSI và MACD cho {symbol}",
            f"Dự báo {symbol} bằng LSTM",
            f"Mô phỏng giao cắt đường trung bình cho {symbol}",
        ],
        "get_market_summary": [
            f"Tính RSI và MACD cho {symbol}",
            f"Phân tích kỹ thuật {symbol}",
            f"So sánh mô hình dự báo cho {symbol}",
        ],
        "get_fundamental_metrics": [
            f"So sánh mô hình dự báo cho {symbol}",
            f"Mô phỏng giao cắt đường trung bình cho {symbol}",
            f"Phân tích kỹ thuật {symbol}",
        ],
    }
    return table.get(primary, _greeting_suggestions(symbol))
