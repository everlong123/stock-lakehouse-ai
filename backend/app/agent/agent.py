"""Research AI agent with tool calling and an offline deterministic fallback."""

from __future__ import annotations

import json
import os
import re
import time
from functools import lru_cache
from typing import Any

from app.agent.llm_client import LLMClient
from app.agent.markdown_normalizer import normalize_markdown
from app.agent.prompts import SYSTEM_PROMPT, PROJECT_CONTEXT
from app.agent.tool_registry import execute_tool, openai_tools
from app.core.constants import ALL_SYMBOLS, GLOBAL_SYMBOLS
from app.core.exceptions import AgentError, StockLakehouseError
from app.core.logging_config import get_logger
from app.services.symbol_catalog import stored_symbols

logger = get_logger(__name__)


# Đọc cấu hình số nguyên dương; dùng giá trị mặc định khi thiếu, sai định dạng hoặc không dương.
def _env_int(key: str, default: int) -> int:
    """Read a positive integer from the environment, falling back to *default*."""
    try:
        value = int(os.getenv(key, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


# How many per-window rows of a walk-forward result are kept for the LLM.
#
# WHY: `run_walk_forward` returns one row per rolling window - 175 rows for a
# 10-year history, which is a 53 KB JSON blob. Sending all of it to Gemini
# costs prompt tokens and, more importantly, pushes the follow-up request
# close to the point where the provider starts throttling. The model only
# needs the AGGREGATE numbers to write a good answer; the per-window detail
# is kept in the full tool trace that the UI can still display.
#
# The head AND the tail are kept, because the first window (the oldest data)
# and the last window (the most recent) are the two a reader cares about.
# Giới hạn số cửa sổ đầu và cuối gửi cho mô hình; dữ liệu đầy đủ vẫn nằm trong vết công cụ.
WALK_FORWARD_WINDOWS_SENT = 12

# Total wall-clock budget for ALL the LLM calls of one agent reply.
#
# The agent makes up to 4 rounds, and each round can cost 35s (the per-call
# budget in ``app.agent.llm_client``), so without a shared cap a provider
# hiccup could spend 140s - well past the server's 75s deadline, which the
# browser turns into "Yêu cầu mất quá lâu (>90s)".
#
# 45s leaves room for the tool execution (a walk-forward in a child process
# takes ~2s) inside the 75s deadline, and still gives the model enough room
# to answer after a slow first round.
# Đặt tổng thời gian tối đa cho các lượt gọi LLM của một câu trả lời.
LLM_TOTAL_BUDGET_SECONDS = float(os.getenv("AGENT_LLM_BUDGET_SECONDS", "45"))


# Chỉ rút gọn danh sách cửa sổ walk-forward lớn trong bản sao gửi LLM, không sửa kết quả gốc.
# Giảm kích thước kết quả công cụ trước khi gửi cho mô hình để giữ phần cần cho câu trả lời.
def _trim_tool_result(tool_name: str, result: Any) -> Any:
    """Shrink an oversized tool result before it is sent to the LLM.

    Only the LLM-facing copy is trimmed. The result stored in the tool trace
    (and returned to the UI) is left untouched, so no data is lost - the
    model simply receives a summary plus a representative sample.
    """
    if tool_name != "run_walk_forward" or not isinstance(result, dict):
        return result
    windows = result.get("windows")
    if not isinstance(windows, list) or len(windows) <= WALK_FORWARD_WINDOWS_SENT * 2:
        return result

    head = windows[:WALK_FORWARD_WINDOWS_SENT]
    tail = windows[-WALK_FORWARD_WINDOWS_SENT:]
    trimmed = dict(result)
    trimmed["windows"] = head + tail
    trimmed["windows_truncated"] = {
        "total": len(windows),
        "shown": len(head) + len(tail),
        "note": (
            f"Only the first {len(head)} and last {len(tail)} of {len(windows)} "
            "windows are shown. The aggregate summary above covers ALL of them."
        ),
    }
    return trimmed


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


def _describe_trend(code: str | None) -> str:
    return _TREND_SENTENCES.get(code or "", _TREND_SENTENCES["insufficient"])


# Điểm điều phối câu trả lời: ưu tiên LLM và chuyển sang bộ định tuyến cục bộ khi không khả dụng.
class StockAnalysisAgent:
    """Never fabricates prices, indicators, forecasts, or backtest metrics."""

    # Khởi tạo client dùng chung cho các lượt gọi mô hình ngôn ngữ.
    def __init__(self) -> None:
        self.llm = LLMClient()

    # Thử nhánh LLM nếu đã cấu hình; ghi cảnh báo và chuyển sang xử lý cục bộ khi phát sinh lỗi.
    # Chọn luồng phản hồi dựa trên ý định câu hỏi và khả năng gọi mô hình.
    def reply(self, user_message: str, default_symbol: str | None = None) -> dict[str, Any]:
        if self.llm.is_configured():
            try:
                return self._llm_reply(user_message, default_symbol)
            except Exception as exc:
                logger.warning("LLM path failed (%s). Falling back to local tool router.", exc)
        return self._local_reply(user_message, default_symbol)

    # Chuẩn bị hội thoại, xác định mã chứng khoán và lưu vết từng công cụ trong quá trình hỏi LLM.
    # Điều phối các lượt gọi mô hình và đưa kết quả công cụ trở lại ngữ cảnh hội thoại.
    def _llm_reply(self, user_message: str, default_symbol: str | None) -> dict[str, Any]:
        requested_symbol = _extract_symbol(user_message, default_symbol)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": (
                f"Resolved instrument for this request: {requested_symbol}. "
                "For financial facts, use the tools to verify availability; "
                "do not infer that a ticker is unavailable from your own knowledge."
            )},
            {"role": "user", "content": user_message},
        ]
        tool_trace: list[dict[str, Any]] = []
        content = ""

        # ── MULTI-ROUND TOOL LOOP ────────────────────────────────────────────
        # The original implementation made exactly TWO LLM calls: one to pick
        # tools, one to summarise the results. Gemini frequently wants a
        # SECOND tool call (e.g. `get_market_summary` + `calculate_indicators`
        # + `run_backtest` for one question), so the second round came back
        # with another tool request and NO text. The agent then fell back to a
        # one-line template like "Chỉ báo kỹ thuật: RSI=..., SMA20=..." -
        # technically an answer, but a degraded one that ignored most of the
        # question, and it burned a full extra LLM round-trip doing it.
        #
        # The loop below keeps going while the model asks for tools, up to a
        # bounded number of rounds, and only synthesises the template answer
        # when the model genuinely stops producing text.
        # Giới hạn đồng thời số vòng gọi công cụ và tổng thời gian chờ bằng đồng hồ monotonic.
        #
        # The rounds also share ONE wall-clock budget. Each ``chat()`` call
        # has its own budget (35s), and with up to 4 rounds that could add up
        # to 140s - past the agent's 75s deadline. The shared budget stops the
        # loop from starting a round that cannot possibly finish in time.
        max_rounds = _env_int("AGENT_MAX_TOOL_ROUNDS", 4)
        llm_deadline = time.monotonic() + LLM_TOTAL_BUDGET_SECONDS
        for round_index in range(max_rounds):
            remaining = llm_deadline - time.monotonic()
            if remaining <= 0:
                logger.warning(
                    "Agent LLM budget of %.0fs exhausted before round %d; "
                    "answering with what we have.",
                    LLM_TOTAL_BUDGET_SECONDS,
                    # Gọi mô hình với hội thoại hiện tại, sau đó tách văn bản và danh sách lệnh gọi công cụ.
                    round_index + 1,
                )
                break
            _round_t0 = time.monotonic()
            response = self.llm.chat(messages, openai_tools(), deadline=llm_deadline)
            calls = response.get("tool_calls") or []
            text = (response.get("content") or "").strip()
            logger.info(
                "Agent round %d: llm took %.1fs, %d tool call(s), %d prompt bytes",
                round_index + 1,
                time.monotonic() - _round_t0,
                len(calls),
                sum(len(json.dumps(m, default=str)) for m in messages),
            )
            if not calls:
                # Không có lệnh gọi công cụ nghĩa là vòng hội thoại đã kết thúc và văn bản hiện tại là câu trả lời.
                content = text
                break

            messages.append(
                # Lưu phản hồi assistant cùng ID công cụ và raw_parts để lượt tiếp theo có đủ ngữ cảnh.
                {
                    "role": "assistant",
                    "content": response.get("content") or "",
                    "tool_calls": [
                        {
                            "id": call["id"],
                            "type": "function",
                            "function": {"name": call["name"], "arguments": call["arguments"]},
                        }
                        for call in calls
                    ],
                    # Preserve Gemini 3.x thought_signature on round-trip.
                    "raw_parts": response.get("raw_parts"),
                }
            )
            for call in calls:
                _tool_t0 = time.monotonic()
                try:
                    args = json.loads(call["arguments"] or "{}")
                    if "symbol" in args:
                        # Giải mã tham số JSON, kiểm tra mã chứng khoán rồi thực thi từng công cụ được yêu cầu.
                        # Guard against the LLM inventing a ticker out of ordinary
                        # prose (e.g. "con AI này" -> CON). Only trust its symbol
                        # when the message actually looks like a market question.
                        #
                        # A ticker named IN THE MESSAGE always wins over the
                        # LLM's choice. The user is the source of truth about
                        # which instrument they asked about; the LLM is not.
                        # Without this, "giá VCB hôm nay" could be answered
                        # with AAPL's price and still be labelled "VCB".
                        mentioned = _extract_symbol(user_message, None)
                        if mentioned != "AAPL" or _mentions_symbol(user_message, "AAPL"):
                            args["symbol"] = mentioned
                        elif not _is_valid_ticker(args.get("symbol")) or not _wants_symbol_resolution(user_message):
                            # Mã xuất hiện trong câu hỏi được ưu tiên; mã do LLM chọn phải hợp lệ và phù hợp ý định tài chính.
                            args["symbol"] = default_symbol or "AAPL"
                    elif call["name"] == "get_market_summary":
                        args["symbol"] = _extract_symbol(user_message, default_symbol)
                    result = execute_tool(call["name"], args)
                    error = result.get("error") if isinstance(result, dict) else None
                except StockLakehouseError as exc:
                    result = {"error": exc.message}
                    error = exc.message
                    args = {}
                logger.info(
                    "Agent tool %s took %.1fs, payload %.1fKB",
                    # Chuyển lỗi nghiệp vụ thành kết quả có trường error để tiếp tục tạo vết và câu trả lời.
                    call["name"],
                    time.monotonic() - _tool_t0,
                    len(json.dumps(result, default=str)) / 1024,
                )
                tool_trace.append(
                    {"tool_name": call["name"], "tool_arguments": args, "tool_result": result, "error": error}
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        # Giữ kết quả đầy đủ trong vết; chỉ rút gọn bản gửi lại LLM nhằm giảm dữ liệu đầu vào.
                        "name": call["name"],
                        "content": json.dumps(_trim_tool_result(call["name"], result), default=str),
                    }
                )

            # The model may have produced text ALONGSIDE its tool calls
            # (Gemini does that often). Keep it as a fallback in case the
            # next round returns nothing.
            if text and not content:
                content = text

        if not tool_trace and _has_finance_intent(user_message.lower()):
            # The model may decline an archived ticker or quote a remembered
            # price without consulting storage. The local router verifies it.
            return self._local_reply(user_message, default_symbol)

        if not content:
            # Model didn't produce text after seeing tool results.
            # Synthesise a brief answer from the tool traces instead of
            # failing silently.
            # Câu hỏi tài chính không có vết công cụ được chuyển sang nhánh cục bộ để kiểm chứng dữ liệu.
            tool_names = [t["tool_name"] for t in tool_trace]
            if any(t.get("error") for t in tool_trace):
                content = _render_local_answer(
                    user_message, {t["tool_name"]: t["tool_result"] for t in tool_trace}
                )
            # Khi LLM không tạo nội dung, dựng câu trả lời dự phòng theo loại kết quả công cụ đã chạy.
            elif "forecast_stock" in tool_names:
                ft = next(t for t in tool_trace if t["tool_name"] == "forecast_stock")
                r = ft.get("tool_result") or {}
                metrics = r.get("metrics") or {}
                result_symbol = r.get("symbol") or default_symbol or "AAPL"
                model_name = r.get("model_name") or "model"
                content = (
                    f"Dự báo **{model_name}** cho **{result_symbol}**: "
                    # Ưu tiên hiển thị lỗi; các nhánh sau lần lượt xử lý dự báo, backtest, chỉ báo, mô hình và giá.
                    f"MAE={metrics.get('mae', 'N/A')}, RMSE={metrics.get('rmse', 'N/A')}, "
                    f"MAPE={metrics.get('mape', 'N/A')}%, "
                    f"Directional Accuracy={metrics.get('directional_accuracy', 'N/A')}%. "
                    f"{r.get('disclaimer', '')}"
                )
                if r.get("error") or not r.get("forecast_available"):
                    content = (
                        f"Chưa có dự báo tương lai cho **{result_symbol}**: "
                        f"{r.get('error') or r.get('forecast_reason') or 'Không có điểm dự báo hợp lệ.'}"
                    )
            elif "run_backtest" in tool_names:
                bt = next(t for t in tool_trace if t["tool_name"] == "run_backtest")
                r = bt.get("tool_result") or {}
                result_symbol = r.get("symbol") or default_symbol or "AAPL"
                content = (
                    f"Backtest **{r.get('strategy', 'strategy')}** cho **{result_symbol}**: "
                    f"Total Return={r.get('total_return', 0):.2%}, "
                    f"Win Rate={r.get('win_rate', 0):.2%}, Sharpe={r.get('sharpe_ratio', 0):.2f}, "
                    f"Max Drawdown={r.get('maximum_drawdown', 0):.2%}, "
                    f"Trades={r.get('number_of_trades', 0)}. "
                    f"{r.get('disclaimer', '')}"
                )
            elif "calculate_indicators" in tool_names:
                ci = next(t for t in tool_trace if t["tool_name"] == "calculate_indicators")
                r = ci.get("tool_result") or {}
                # The summary carries FACTS (`code` + numbers), not a sentence,
                # so the trend line is written here in the agent's language.
                trend = (r.get("summary") or {}).get("trend") or {}
                content = (
                    f"Chỉ báo kỹ thuật: "
                    f"RSI={r.get('rsi')}, MACD={r.get('macd')}, "
                    f"SMA20={r.get('sma_20')}, SMA50={r.get('sma_50')}, "
                    f"EMA12={r.get('ema_12')}, EMA26={r.get('ema_26')}. "
                    f"{_describe_trend(trend.get('code'))}"
                )
            elif "compare_models" in tool_names:
                cm = next(t for t in tool_trace if t["tool_name"] == "compare_models")
                r = cm.get("tool_result") or {}
                lines = [f"So sánh model cho **{r.get('symbol', default_symbol or 'AAPL')}**:"]
                for item in r.get("models") or []:
                    lines.append(
                        f"- {item.get('model_name')}: MAE={item.get('mae')}, "
                        f"RMSE={item.get('rmse')}, MAPE={item.get('mape')}%, "
                        f"DA={item.get('directional_accuracy')}%"
                    )
                if not r.get("models"):
                    lines.append("Chưa có mô hình nào được train cho symbol này.")
                content = "\n".join(lines)
            elif "query_stock_data" in tool_names or "get_market_summary" in tool_names:
                qs = next((t for t in tool_trace if t["tool_name"] in ("query_stock_data", "get_market_summary")), None)
                r = qs.get("tool_result") or {}
                content = (
                    f"**{r.get('symbol', default_symbol or 'AAPL')}**: "
                    f"Close={r.get('last_close') or r.get('close')}, "
                    f"Change={r.get('change_pct', 0):.2%}, "
                    f"Volume={r.get('volume', 0):,.0f}."
                )
            elif tool_trace:
                content = f"Đã chạy tool thành công: {', '.join(tool_names)}."
            # Chọn mã thực tế trong câu hỏi hoặc vết công cụ để các câu hỏi gợi ý không lệch mã.
            else:
                content = "Không có dữ liệu trả về."
        # Heuristic follow-ups: the LLM path can't cheaply ask the LLM
        # "give me 3 follow-ups", so we mirror the offline path's logic.
        #
        # The follow-ups must be about the symbol the tools ACTUALLY ran on,
        # not the symbol that happened to be selected in the UI. Asking
        # "giá VCB hôm nay" while AAPL is selected used to produce
        # "Tính RSI và MACD cho AAPL" as the next step — pointing the user
        # at the wrong instrument right after they asked about another one.
        answered_symbol = _answered_symbol(user_message, tool_trace, default_symbol)
        return {
            "assistant_message": normalize_markdown(content),
            "tools": tool_trace,
            "suggested_questions": _follow_up_suggestions(
                answered_symbol,
                [(t["tool_name"], t["tool_arguments"]) for t in tool_trace],
            ),
            "tool_count": len(tool_trace),
        }

    # Nhánh không phụ thuộc LLM phân loại ý định, lập kế hoạch công cụ và tổng hợp dữ liệu thật.
    # Dùng quy tắc và dữ liệu từ công cụ để trả lời khi luồng mô hình không khả dụng.
    def _local_reply(self, user_message: str, default_symbol: str | None) -> dict[str, Any]:
        """Deterministic router so the thesis demo works without an API key.

        This is the offline fallback only. Chitchat / small-talk should
        normally be answered by the LLM. If we get here without an LLM,
        we fall back to a minimal answer that tells the user what we can
        do, plus a tool run if we can detect a finance intent.

        Supports multi-tool chaining: a single Vietnamese question can
        trigger both ``query_stock_data`` and ``calculate_indicators`` in
        one pass, so the offline demo matches what the LLM would have
        returned (fewer round-trips, richer answer).
        """
        text = user_message.lower()
        plan: list[tuple[str, dict[str, Any]]] = []

        # 1. Symbol: prefer what the user selected in the UI, then extract from message, then fallback.
        has_intent = _has_finance_intent(text)
        symbol = (
            # Chỉ trích xuất mã từ câu hỏi có ý định tài chính; câu khác dùng mã mặc định hoặc AAPL.
            _extract_symbol(user_message, default_symbol)
            if has_intent
            else (default_symbol or "AAPL").upper()
        )

        # 2. Respond to simple greetings without finance context
        if _is_greeting(text):
            greeting = (
                # Lời chào đơn giản trả về ngay, không chạy công cụ dữ liệu.
                f"Xin chào! Mình là AI Agent của Anchor, hỗ trợ phân tích chứng khoán. "
                f"Mã hiện tại: **{symbol}**. Bạn cần mình giúp gì?\n\n"
                "Ví dụ: \"phân tích AAPL\", \"backtest MSFT\", \"RSI VCB\", "
                "\"dự báo NVDA\", \"so sánh models GOOGL\"."
            )
            return {
                "assistant_message": greeting,
                "tools": [],
                "suggested_questions": _greeting_suggestions(symbol),
            }

        # 2b. Project / system question (offline mode) — call the matching
        # system_tools function and synthesise a Vietnamese answer from the
        # runtime data + PROJECT_CONTEXT. This mirrors what the LLM would do
        # when the API is reachable, so the demo works during a Gemini quota
        # outage as well.
        #
        # Priority: if the message has clear project intent, route to the
        # project handler EVEN if the generic finance-intent matcher fires
        # (some project questions contain the substring "model" or "kiến
        # trúc" which the finance matcher would otherwise misclassify).
        if _has_project_intent(text) and not _is_pure_finance_intent(text):
            return _handle_project_question(user_message, text)
        if not has_intent and _has_project_intent(text):
            return _handle_project_question(user_message, text)

        # Ưu tiên câu hỏi về hệ thống khi không có ý định tài chính cụ thể.

        # 3. Intent-based tool routing.
        # We allow multi-tool plans: a single "phân tích VCB" fires both
        # market data + indicators in one call, so the demo feels responsive
        # even without the LLM summarising in a second pass.
        if any(word in text for word in ["so sánh", "compare", "mae", "rmse"]):
            plan.append(("compare_models", {"symbol": symbol}))
        elif any(word in text for word in ["dự báo", "forecast", "lstm", "arima", "linear"]):
            model = "lstm" if "lstm" in text else "arima" if "arima" in text else "linear_regression"
            plan.append(("forecast_stock", {"symbol": symbol, "model_name": model}))
        # Đối chiếu từ khóa theo thứ tự ưu tiên để chọn công cụ; phân tích kỹ thuật có thể gọi hai công cụ.
        elif any(word in text for word in ["walk-forward", "walkforward"]):
            strategy = "rsi_strategy" if "rsi" in text else "ma_crossover"
            plan.append(("run_walk_forward", {"symbol": symbol, "strategy": strategy}))
        elif "backtest" in text:
            strategy = "rsi_strategy" if "rsi" in text else "ma_crossover"
            plan.append(("run_backtest", {"symbol": symbol, "strategy": strategy}))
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
            plan.append(("get_market_summary", {"symbol": symbol}))

        tools: list[dict[str, Any]] = []
        collected: dict[str, Any] = {}
        for name, args in plan:
            try:
                result = execute_tool(name, args)
                # Thực thi lần lượt kế hoạch, lưu kết quả và lỗi nghiệp vụ theo cùng cấu trúc vết công cụ.
                error = result.get("error") if isinstance(result, dict) else None
            except StockLakehouseError as exc:
                result = {"error": exc.message}
                error = exc.message
            tools.append({"tool_name": name, "tool_arguments": args, "tool_result": result, "error": error})
            collected[name] = result

        if not collected:
            # Pure non-finance message and the LLM is unavailable (rate limit /
            # outage). Answer naturally instead of leaking infrastructure detail.
            return {
                "assistant_message": _offline_smalltalk(user_message, symbol),
                # Không có kết quả công cụ thì dùng câu trả lời trò chuyện dự phòng; ngược lại dựng câu trả lời tài chính.
                "tools": [],
                "suggested_questions": _fallback_suggestions(symbol),
            }

        message = _render_local_answer(user_message, collected)
        return {
            "assistant_message": message,
            "tools": tools,
            "suggested_questions": _follow_up_suggestions(symbol, plan),
            "tool_count": len(plan),
        }

# Chọn một mẫu trả lời cục bộ khi LLM không khả dụng; cùng văn bản luôn cho cùng chỉ số mẫu.
def _offline_smalltalk(user_message: str, symbol: str) -> str:
    """Friendly, non-repetitive reply used only while the LLM is unreachable.

    We must not pretend a model is answering, and we must not spam the same
    "no LLM configured" sentence on every message, so we vary the phrasing and
    point the user at something we *can* do (real backend data).
    """
    text = user_message.lower().strip()
    options = [
        (
            f"Phần mô hình ngôn ngữ đang tạm không dùng được (hết quota nhà cung cấp), "
            f"nhưng dữ liệu backend vẫn chạy tốt. Bạn thử hỏi: "
            f"\"phân tích kỹ thuật {symbol}\", \"RSI {symbol}\", \"backtest {symbol}\", "
            f"\"dự báo {symbol}\" nhé."
        ),
        (
            f"Mình không gọi được LLM lúc này nên chỉ chạy được tool dữ liệu thật: giá OHLCV, "
            f"chỉ báo kỹ thuật, backtest và dự báo cho {symbol}. Bạn muốn tra mã nào?"
        ),
        (
            f"Xin lỗi, LLM đang tạm không trả lời được. Để có kết quả ngay, hãy dùng lệnh cụ thể "
            f"như \"so sánh model {symbol}\" hoặc \"phân tích kỹ thuật {symbol}\" — mình sẽ chạy tool lấy "
            f"số liệu thật từ lakehouse."
        ),
    ]
    # Deterministic-but-varied: hash the message so the same question does not
    # get a different answer each time, while different questions vary.
    index = sum(ord(ch) for ch in text) % len(options)
    return options[index]


# Nhận diện lời chào bằng biểu thức có ranh giới từ để hạn chế khớp nhầm trong câu hỏi dài.
def _is_greeting(text: str) -> bool:
    """Return True if the message is a simple greeting / chitchat.

    Must use word-boundary matching — bare substring checks are too greedy
    and would match greetings inside real questions like "hệ thống có bao
    nhiêu mã" (matches "có") or "MinIO có bao nhiêu file" (matches "có").
    """
    # Both diacritics and ASCII fallbacks — user input may arrive as
    # partially-normalised text ("xin chao" vs "xin chào").
    GREETING_PATTERNS = (
        "xin chào", "xin chao", "chào bạn", "chao ban",
        "chào buổi", "chao buoi", "chào anh", "chào chị",
        "hello", "hi", "hey", "alo",
        "good morning", "good afternoon", "good evening", "good day",
        "bạn khỏe không", "ban khoe khong",
        "bạn là ai", "ban la ai", "bạn là gì", "ban la gi",
        "giúp gì được", "giup gi duoc",
        "làm gì", "lam gi", "có gì", "co gi",
    )
    # Strip trailing punctuation to match bare words
    stripped = text.rstrip(".,!?;:").strip()
    # Try word-boundary match for each pattern so "có" inside "MinIO có" or
    # "hệ thống có" doesn't trip a false positive.
    for p in GREETING_PATTERNS:
        pattern = r"(^|\b)" + re.escape(p) + r"(\b|$)"
        if re.search(pattern, stripped):
            return True
    return False


# Chỉ cho phép xét mã do LLM đề xuất khi câu hỏi nhắc mã đã biết hoặc có ý định tài chính.
def _wants_symbol_resolution(message: str) -> bool:
    """Return True when the user's text actually names a tradeable ticker.

    The LLM happily invents a ticker from ordinary words. We only let its
    symbol choice stand if the message also contains a known symbol, or if the
    user is clearly asking for market data.
    """
    upper = message.upper()
    if any(_mentions_symbol(upper, s) for s in ALL_SYMBOLS):
        return True
    return _has_finance_intent(message.lower())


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


# Tìm mã trong câu hỏi: bỏ cụm MA crossover, ưu tiên mã dài rồi dùng mã mặc định hợp lệ.
# Tách mã chứng khoán từ văn bản để công cụ truy vấn đúng mã.
def _extract_symbol(text: str, default_symbol: str | None) -> str:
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


# Chọn mã cho gợi ý theo thứ tự: mã được nhắc, mã công cụ thực chạy, rồi mã mặc định.
def _answered_symbol(
    user_message: str,
    tool_trace: list[dict[str, Any]],
    default_symbol: str | None,
) -> str:
    """The symbol the answer is actually about.

    Priority:
    1. A ticker named in the user's message (the user is the source of truth).
    2. The symbol the tool actually ran on.
    3. The UI selection.

    Follow-up suggestions are built from this, so they have to match the
    instrument the answer just talked about.
    """
    mentioned = _extract_symbol(user_message, None)
    if mentioned != "AAPL" or _mentions_symbol(user_message, "AAPL"):
        return mentioned
    for entry in tool_trace:
        symbol = (entry.get("tool_arguments") or {}).get("symbol")
        if isinstance(symbol, str) and symbol.strip():
            return symbol.strip().upper()
    return (default_symbol or "AAPL").upper()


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
        "phân tích", "phan tích", "phân tích", "giá", "giá",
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
        "lstm", "arima", "linear", "regression", "xgboost", "model",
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
    if sym and sym != "AAPL":
        return True
    return False


# ── Project / system question detection (used by the offline router) ────────
# When the LLM is unavailable (Gemini quota exhausted, no API key, network
# down) we still want the demo to be useful for questions about the platform
# itself. The user can ask "how many symbols?", "what's the architecture?",
# "which models are supported?" and the agent will call the matching
# ``system_tools`` function and render a Vietnamese answer from real data.

# Danh sách từ khóa nhận diện câu hỏi về kiến trúc, dữ liệu, mô hình và vận hành hệ thống.
PROJECT_INTENT_KEYWORDS = (
    # Vietnamese
    "đồ án", "do an", "dự án", "du an", "hệ thống", "he thong", "hệ thống này",
    "kiến trúc", "kien truc", "cấu trúc", "cau truc",
    "stack", "công nghệ", "cong nghe", "tech stack",
    "có bao nhiêu mã", "bao nhieu ma", "tổng số mã", "tong so ma",
    "số mã", "so ma", "số lượng mã", "so luong ma",
    "mã nào", "ma nao", "những mã nào", "nhung ma nao",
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
    from app.agent.tools.system_tools import (
        # Nhập công cụ hệ thống tại chỗ để phục vụ riêng nhánh xử lý câu hỏi dự án.
        get_storage_stats,
        get_symbols_info,
        get_system_architecture,
        get_trained_models,
    )

    tool_name = "get_system_architecture"  # sensible default
    # Mặc định chọn thông tin kiến trúc; các nhánh tiếp theo chọn danh mục mã, lưu trữ hoặc mô hình.
    tool_args: dict[str, Any] = {}
    if any(kw in text for kw in ("mã", "ma", "symbol", "ticker", "track", "theo dõi", "theo doi")):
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

    try:
        tool_fn = {
            "get_symbols_info": get_symbols_info,
            "get_trained_models": get_trained_models,
            "get_system_architecture": get_system_architecture,
            "get_storage_stats": get_storage_stats,
        }[tool_name]
        result = tool_fn(**tool_args) if tool_args else tool_fn()
        error = None
    except Exception as exc:
        return {
            "assistant_message": (
                f"LLM tạm thời không khả dụng (hết quota nhà cung cấp) và tool hệ thống "
                f"cũng lỗi: {exc}. Bạn thử lại sau vài phút nhé."
            # Tổng hợp nội dung từ dữ liệu thực và trả kèm thông tin công cụ cùng câu hỏi gợi ý.
            ),
            "tools": [
                {"tool_name": tool_name, "tool_arguments": tool_args, "tool_result": {"error": str(exc)}, "error": str(exc)}
            ],
            "suggested_questions": _project_suggestions(),
        }

    message = _render_project_answer(user_message, tool_name, result)
    return {
        "assistant_message": message,
        "tools": [
            {
                "tool_name": tool_name,
                "tool_arguments": tool_args,
                "tool_result": result,
                "error": None,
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

    lines: list[str] = [
        "Trả lời dựa trên dữ liệu runtime của hệ thống (tool calling) + PROJECT_CONTEXT.",
        "Phân tích mang tính tham khảo, không phải tư vấn đầu tư.",
        "",
    ]

    if tool_name == "get_symbols_info":
        # Trình bày số lượng mã theo khu vực cùng mẫu mã, nhà cung cấp và ghi chú nếu có.
        total = result.get("total_symbols", 0)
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
        summary = result.get("summary", {})
        total = summary.get("total_models", 0)
        if sym_filter:
            lines.append(f"Model đã train cho **{sym_filter}**: {total} mô hình.")
        else:
            lines.append(
                f"Toàn hệ thống đã train **{total} mô hình** cho "
                f"**{summary.get('symbols_with_at_least_one_model', 0)} mã**."
            )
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
        runtime = result.get("runtime", {})
        lines.append(f"**{result.get('project_name', 'Anchor')}** — {result.get('purpose', '')}")
        layers = result.get("layers", {})
        for name, info in layers.items():
            lines.append(f"- **{name.upper()}**: {info.get('description', '')}")
        lines.append("")
        lines.append("**Data providers**: " + ", ".join(result.get("data_providers", [])))
        lines.append("**ML models**: " + ", ".join(result.get("models", [])))
        bt = result.get("backtesting", {})
        lines.append(
            f"**Backtest**: {', '.join(bt.get('strategies', []))} + "
            f"{bt.get('validation', '')}"
        )
        ts = result.get("tech_stack", {})
        lines.append("")
        lines.append("**Tech stack runtime**:")
        for k, v in ts.items():
            lines.append(f"- {k}: {v}")
        ar = result.get("auto_refresh", {})
        lines.append("")
        lines.append(
            f"**Auto-refresh**: chạy ngay khi startup "
            f"({'on' if ar.get('on_startup') else 'off'}), "
            f"sau đó mỗi {ar.get('interval_seconds', 0)//3600} giờ. "
            f"Phạm vi: {ar.get('scope', '')}"
        )
        lines.append("")
        lines.append(
            f"**Runtime hiện tại**: storage_backend=`{runtime.get('storage_backend', '?')}`, "
            f"data_source=`{runtime.get('data_source', '?')}`, "
            f"spark=`{runtime.get('use_spark')}`, "
            f"llm=`{runtime.get('llm_provider')}`"
        )
        lines.append(
            f"\nAgent có **{result.get('agent_tools_count', 0)} stock tools** + "
            "4 system tools (`get_symbols_info`, `get_trained_models`, "
            "`get_system_architecture`, `get_storage_stats`)."
        )
        if result.get("env_keys_relevant"):
            lines.append("")
            lines.append(
                "Env keys đáng quan tâm: "
                + ", ".join(result.get("env_keys_relevant", []))
            )
        vn_rt = result.get("vietnam_realtime")
        if vn_rt:
            lines.append("")
            lines.append(
                f"**VN realtime**: {vn_rt.get('ws_provider')} — boards: "
                f"{', '.join(vn_rt.get('boards', []))}"
            )
        disc = result.get("disclaimer")
        if disc:
            lines.append("")
            lines.append(f"*{disc}*")

    # Trình bày số object, dung lượng và trạng thái lỗi theo từng lớp lưu trữ.
    elif tool_name == "get_storage_stats":
        backend = result.get("storage_backend", "?")
        lines.append(f"**Storage backend hiện tại**: `{backend}`")
        buckets = result.get("buckets", {})
        if buckets:
            lines.append("")
            lines.append("Số object ở mỗi layer:")
            for name, stats in buckets.items():
                cnt = stats.get("count", -1)
                if cnt is None or cnt < 0:
                    lines.append(f"- {name}: lỗi ({stats.get('error', '?')})")
                else:
                    extra = ""
                    if "size_mb" in stats:
                        extra = f", {stats['size_mb']} MB"
                    lines.append(f"- {name}: {cnt} object{extra}")
        summary = result.get("summary", {})
        if summary.get("total_objects", 0) > 0:
            lines.append("")
            lines.append(
                f"**Tổng**: {summary['total_objects']} object trong "
                f"{summary.get('layers_with_data', 0)} layer(s) có dữ liệu."
            )
        live = result.get("live_counts") or {}
        if live:
            lines.append("")
            lines.append("Live counts (số symbol có ≥1 partition ở mỗi layer):")
            for k, v in live.items():
                lines.append(f"- {k}: {v}")
        if "mysql_connected" in result:
            lines.append("")
            lines.append(f"MySQL connected: {result['mysql_connected']}")

    # Công cụ không thuộc các nhánh trên được hiển thị dưới dạng JSON giới hạn độ dài.
    else:
        lines.append(f"Kết quả tool `{tool_name}`: {json.dumps(result, ensure_ascii=False)[:1000]}")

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
    lines = [
        "Đây là câu trả lời dựa trên dữ liệu thật từ backend (tool calling).",
        "Phân tích và dự báo mang tính tham khảo, không phải khuyến nghị đầu tư.",
        "",
    ]
    # Duyệt từng công cụ; kết quả lỗi được thông báo riêng và bỏ qua phần định dạng số liệu.
    for name, result in collected.items():
        if isinstance(result, dict) and result.get("error"):
            lines.append(f"Tool `{name}` thất bại: {result['error']}")
            continue
        # Diễn giải chỉ báo và dữ kiện xu hướng, động lượng, biến động thành các dòng dễ đọc.
        if name == "calculate_indicators":
            lines.append(
                f"RSI={result.get('rsi')}, MACD={result.get('macd')}, "
                f"SMA20={result.get('sma_20')}, SMA50={result.get('sma_50')}."
            )
            # The summary holds structured facts, so each group is written
            # out rather than dumped as a Python dict — the model reads
            # "trend: uptrend" as noise, but reads the sentence as a fact.
            summary = result.get("summary") or {}
            for key in ("trend", "momentum", "volatility"):
                fact = summary.get(key) or {}
                if key == "trend":
                    lines.append(f"Xu hướng: {_describe_trend(fact.get('code'))}")
                elif key == "momentum" and fact.get("rsi") is not None:
                    zone = {
                        "rsi_elevated": "vùng cao",
                        "rsi_depressed": "vùng thấp",
                        "rsi_mid": "vùng trung tính",
                    }.get(fact.get("code"), "chưa đủ dữ liệu")
                    lines.append(f"Động lượng: RSI {fact['rsi']} ở {zone}.")
                elif key == "volatility" and fact.get("width") is not None:
                    position = {
                        "bb_above": "trên dải Bollinger trên",
                        "bb_below": "dưới dải Bollinger dưới",
                        "bb_inside": "trong dải Bollinger",
                    }.get(fact.get("code"), "chưa đủ dữ liệu")
                    lines.append(
                        # Hiển thị thước đo chiến lược backtest và lưu ý đi kèm kết quả.
                        f"Biến động: giá đóng cửa {position}, độ rộng dải {fact['width']}."
                    )
        elif name == "run_backtest":
            lines.append(
                f"Backtest {result.get('strategy')} cho {result.get('symbol')}: "
                f"Total Return={result.get('total_return'):.4f}, "
                f"Win Rate={result.get('win_rate'):.4f}, "
                f"Sharpe={result.get('sharpe_ratio'):.4f}, "
                f"Max Drawdown={result.get('maximum_drawdown'):.4f}, "
                f"Trades={result.get('number_of_trades')}."
            # Tóm tắt số cửa sổ walk-forward cùng lợi nhuận kiểm thử và lợi nhuận đối chứng trung bình.
            )
            lines.append(result.get("disclaimer", ""))
        elif name == "run_walk_forward":
            summary = result.get("summary") or {}
            lines.append(
                f"Walk-forward {result.get('strategy')} cho {result.get('symbol')}: "
                f"{summary.get('total_windows', 0)} cửa sổ, "
                f"lợi nhuận test trung bình={summary.get('avg_test_return')}, "
                # Chỉ trình bày chỉ số và giá dự báo khi công cụ xác nhận có dự báo khả dụng.
                f"lợi nhuận buy-and-hold trung bình={summary.get('avg_benchmark_return')}."
            )
        elif name == "forecast_stock":
            if not result.get("forecast_available"):
                lines.append(
                    f"Chưa có dự báo tương lai cho {result.get('symbol')}: "
                    f"{result.get('forecast_reason') or 'Không có điểm dự báo hợp lệ.'}"
                )
                continue
            metrics = result.get("metrics") or {}
            lines.append(
                f"Dự báo {result.get('model_name')} cho {result.get('symbol')}: "
                f"MAE={metrics.get('mae')}, RMSE={metrics.get('rmse')}, "
                f"MAPE={metrics.get('mape')}, Directional Accuracy={metrics.get('directional_accuracy')}."
            )
            if result.get("latest_predicted") is not None:
                lines.append(
                    # Liệt kê chỉ số đánh giá từng mô hình hoặc thông báo chưa có mô hình được huấn luyện.
                    f"Giá dự báo cho phiên {result.get('target_timestamp')}: "
                    f"{result['latest_predicted']:.4f}."
                )
            lines.append(result.get("disclaimer", ""))
        elif name == "compare_models":
            lines.append(f"So sánh mô hình cho {result.get('symbol')}:")
            for item in result.get("models") or []:
                lines.append(
                    f"- {item.get('model_name')}: MAE={item.get('mae')}, RMSE={item.get('rmse')}, "
                    f"MAPE={item.get('mape')}, DA={item.get('directional_accuracy')}"
                # Hiển thị giá đóng cửa, mức thay đổi và khối lượng từ công cụ dữ liệu thị trường.
                )
            if not result.get("models"):
                lines.append("Chưa có mô hình nào được train. Hãy train model trước.")
        elif name in {"query_stock_data", "get_market_summary"}:
            close = result.get("last_close") or result.get("close")
            change = result.get("change_pct")
            lines.append(
                # Chọn các chỉ số tài chính cơ bản theo thứ tự định sẵn, bỏ qua giá trị thiếu.
                f"{result.get('symbol')} close={close}, change={change}, volume={result.get('volume')}."
            )
        elif name == "get_fundamental_metrics":
            sym = result.get("symbol") or "mã được hỏi"
            metrics = result.get("metrics") or {}
            if metrics:
                # Surface the most thesis-relevant ratios first; keep the
                # English ticker names so the demo matches the report.
                ordered = ["pe_ratio", "pb_ratio", "roe", "roa",
                           "debt_to_equity", "dividend_yield", "eps"]
                for key in ordered:
                    if key in metrics and metrics[key] is not None:
                        lines.append(f"{key} = {metrics[key]}")
            else:
                lines.append(f"Chưa có metrics tài chính cho {sym}.")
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
        f"So sánh 3 model cho {symbol}",
        f"Backtest MA Crossover cho {symbol}",
        f"Báo cáo tài chính {symbol}",
    ]


# Gợi ý cố định khi không lập được kế hoạch công cụ trong chế độ cục bộ.
def _fallback_suggestions(symbol: str) -> list[str]:
    return [
        f"Phân tích kỹ thuật {symbol}",
        f"RSI và MACD của {symbol}",
        f"Dự báo {symbol} bằng LSTM",
        f"So sánh model {symbol}",
    ]


# Chọn gợi ý tiếp theo theo công cụ ưu tiên trong kế hoạch; kế hoạch rỗng dùng gợi ý lời chào.
def _follow_up_suggestions(symbol: str, plan: list[tuple[str, dict[str, Any]]]) -> list[str]:
    """Return follow-up questions tailored to what was just executed.

    Each plan entry was already a (tool_name, args) tuple. We map the
    executed tool to a couple of natural next questions the user might
    want to drill into. ``plan`` may be empty (pure chitchat) — in that
    case we fall back to the greeting suggestions.
    """
    if not plan:
        return _greeting_suggestions(symbol)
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
            f"Backtest MA Crossover cho {symbol}",
            f"Phân tích kỹ thuật {symbol}",
        ],
        "forecast_stock": [
            f"So sánh model {symbol}",
            f"Backtest MA Crossover cho {symbol}",
            f"RSI của {symbol} hiện tại",
        ],
        "run_backtest": [
            f"Walk-forward validation {symbol}",
            f"RSI Strategy cho {symbol}",
            f"Phân tích kỹ thuật {symbol}",
        ],
        "calculate_indicators": [
            f"Dự báo {symbol} bằng LSTM",
            f"So sánh model {symbol}",
            f"Backtest MA Crossover cho {symbol}",
        ],
        "query_stock_data": [
            f"Tính RSI và MACD cho {symbol}",
            f"Dự báo {symbol} bằng LSTM",
            f"Backtest MA Crossover cho {symbol}",
        ],
        "get_market_summary": [
            f"Tính RSI và MACD cho {symbol}",
            f"Phân tích kỹ thuật {symbol}",
            f"So sánh model {symbol}",
        ],
        "get_fundamental_metrics": [
            f"So sánh model {symbol}",
            f"Backtest MA Crossover cho {symbol}",
            f"Phân tích kỹ thuật {symbol}",
        ],
    }
    return table.get(primary, _greeting_suggestions(symbol))
