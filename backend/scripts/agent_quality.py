"""Đánh giá trong tiến trình riêng. Không gọi Gemini hay công cụ tài chính thật."""

import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from sqlalchemy import func, select

from app.agent import agent, dialogue, learning, markets, memory
from app.agent.conversation import today_vn
from app.database.models import AgentConversation as Turn
from app.database.models import AgentQualityDaily
from app.database.repositories.conversation_repository import ConversationRepository
from app.database.session import get_session_factory
from scripts.benchmark_agent import offline, retrieval_scores, synthetic
from scripts.evaluate_agent import evaluate

# Cửa sổ trượt giúp vẫn thấy phản hồi gần đây khi máy cá nhân tắt vài ngày.
WINDOW_DAYS = 30
REPLAY_LIMIT = 50


def category(row):
    """Ưu tiên lý do người dùng chọn. Các dấu hiệu tự suy ra chỉ để phân nhóm."""
    if row.feedback_reason:
        return "user_" + row.feedback_reason
    state = memory.compact(row.tool_name, row.tool_arguments)
    if not state["tools"]:
        return "clarification" if state.get("pending") else "no_tool"
    try:
        results = json.loads(row.tool_result or "[]")
    except ValueError:
        results = []  # Kết quả lớn có thể đã bị cắt khi lưu.
    if isinstance(results, list) and any(isinstance(r, dict) and r.get("error") for r in results):
        return "tool_error"
    asked = set(dialogue.instruments(row.user_message))
    used = {call["args"].get("symbol") for call in state.get("calls", [])} - {None}
    if asked and used and not asked <= used:
        return "possible_symbol"
    if "run_backtest" in state["tools"]:
        return "backtest"
    if set(state["tools"]) <= memory.QUOTES:
        return "historical_price" if "as_of" in state["args"] else "price"
    return "other"


def replay(db, instance, row):
    """Dựng lại tối đa bốn lượt trước của chính người hỏi. Chỉ so kế hoạch, không so giá."""
    prior = db.scalars(select(Turn).where(
        Turn.owner_hash == row.owner_hash, Turn.session_id == row.session_id, Turn.id < row.id
    ).order_by(Turn.id.desc()).limit(4))
    context = [memory._row_context(item) for item in prior]
    repo = ConversationRepository(db, row.owner_hash)
    lookup = learning.resolve(row.user_message, context, learning.rules(repo.learned_arguments()))
    if lookup and lookup.confirm:
        return "needs_confirmation"
    reply = instance.reply(lookup.message if lookup else row.user_message, row.selected_symbol, memory=context)
    tools = reply.get("tools") or []
    if lookup and not lookup.teaching and lookup.verified(tools):
        return "uses_correction"
    if not tools:
        return "no_tool"
    old = memory.compact(row.tool_name, row.tool_arguments)
    new = memory.compact(",".join(t["tool_name"] for t in tools),
                         json.dumps([t["tool_arguments"] for t in tools]))
    return "same_plan" if old == new else "changed_plan"


def feedback_metrics(db, since):
    """Đếm toàn bộ phiếu còn hiệu lực, chỉ thử lại một số lượt chê mới nhất."""
    eligible = (Turn.owner_hash.is_not(None), Turn.feedback_at >= since)
    totals = dict(db.execute(select(Turn.feedback, func.count()).where(
        *eligible, Turn.feedback.in_(["up", "down"])).group_by(Turn.feedback)).all())
    rows = db.scalars(select(Turn).where(*eligible, Turn.feedback == "down").order_by(
        Turn.feedback_at.desc(), Turn.id.desc()).limit(REPLAY_LIMIT)).all()
    groups, replayed = Counter(), Counter()
    instance = agent.StockAnalysisAgent()
    # Thay cả nhánh đọc trực tiếp bảng thị trường, vốn không qua execute_tool.
    with (patch.object(instance.llm, "is_configured", return_value=False),
          patch.object(instance.llm, "chat", side_effect=RuntimeError("offline")),
          patch.object(agent, "execute_tool", synthetic),
          patch.object(agent, "stored_symbols", return_value=frozenset()),
          patch.object(markets, "_breadth", return_value={"error": "offline"})):
        for row in rows:
            groups[category(row)] += 1
            try:
                replayed[replay(db, instance, row)] += 1
            except (ValueError, KeyError, TypeError, IndexError, AttributeError):
                # Không ghi lỗi kèm câu hỏi vào log Airflow.
                replayed["unavailable"] += 1
    return {"window_days": WINDOW_DAYS, "up": totals.get("up", 0), "down": totals.get("down", 0),
            "sample": len(rows), "groups": dict(groups), "replay": dict(replayed)}


def benchmark():
    """Bộ có nhãn dùng để phát hiện hồi quy. Loại toàn bộ văn bản khỏi báo cáo."""
    routing = offline()
    retrieval = retrieval_scores()
    dialogue_tests = evaluate()
    return {"cases": routing["cases"], "routed": routing["correct"]["routing"],
            "dialogue": dialogue_tests["cases"], "passed": dialogue_tests["passed"],
            "guides": retrieval["queries"], "hit_at_3": retrieval["hybrid"]["hit@3"],
            "e5": retrieval["e5_loaded"]}


def regressions(scores, previous):
    """So với ngưỡng cố định và lần đo cùng cấu hình để lỗi không tự biến mất sau một ngày."""
    failed = []
    if scores["cases"] < 400 or scores["routed"] != scores["cases"]:
        failed.append("routing")
    if scores["dialogue"] < 25 or scores["passed"] != scores["dialogue"]:
        failed.append("dialogue")
    comparable = previous and previous["e5"] == scores["e5"] and previous["guides"] == scores["guides"]
    if scores["guides"] < 20 or scores["hit_at_3"] < max(0.95, previous["hit_at_3"] if comparable else 0):
        failed.append("retrieval")
    return failed


def run(db):
    """Chạy lại trong ngày sẽ cập nhật báo cáo cũ, không nhân đôi số phiếu."""
    day = today_vn()
    since = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=WINDOW_DAYS)
    scores = benchmark()
    previous = db.scalar(select(AgentQualityDaily).where(
        AgentQualityDaily.day < day).order_by(AgentQualityDaily.day.desc()).limit(1))
    problems = regressions(scores, previous.metrics["benchmark"] if previous else None)
    metrics = {"benchmark": scores, "feedback": feedback_metrics(db, since), "regressions": problems}
    db.merge(AgentQualityDaily(day=day, metrics=metrics))
    db.commit()
    return metrics


if __name__ == "__main__":
    with get_session_factory()() as session:
        report = run(session)
    print(json.dumps(report, ensure_ascii=False))
    # Lưu số đo trước khi trả mã lỗi để Airflow tô đỏ lần chạy có hồi quy.
    if report["regressions"]:
        raise SystemExit(1)
