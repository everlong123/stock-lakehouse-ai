"""Đo ngoại tuyến bằng câu thử thách cố định, độc lập với bộ kiểm thử phát triển."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.agent import agent, memory, semantic
from app.services import agent_service
from scripts.evaluate_agent import sample

DATA = Path(__file__).resolve().parents[1] / "tests/fixtures/agent_challenge_v1.json"
# Cùng một kết quả giả lập cho từng câu nối tiếp, tránh lỗi lượt đầu kéo theo cả nhóm.
ARGS = {"symbol": "MSFT", "strategy": "rsi_strategy", "initial_capital": 200}
RESULT = {**ARGS, "total_return": .18, "final_capital": 236, "benchmark_return": .34,
          "maximum_drawdown": -.24, "win_rate": .90, "number_of_trades": 10, "sharpe_ratio": .62,
          "start_date": "2023-01-03", "end_date": "2025-12-31"}


def prior():
    row = SimpleNamespace(tool_name="run_backtest", tool_arguments=json.dumps([ARGS]),
                          tool_result=json.dumps([RESULT]), user_message="Backtest RSI MSFT với 200 USD",
                          assistant_message="Đã chạy mô phỏng.", feedback=None)
    return memory._row_context(row)


def correct(result, case):
    # Mỗi mục phải đạt tất cả điều kiện. Không chấm điểm cho việc đoán đúng một phần.
    _, kind, *expected = case
    calls = result["tools"]
    if any(c.get("error") or c["tool_result"].get("error") for c in calls):
        return False
    args = calls[0]["tool_arguments"] if calls else {}
    names = [c["tool_name"] for c in calls]
    if kind == "run":
        return names == ["run_backtest"] and [args.get(k) for k in ARGS] == expected
    if kind == "tool":
        return (expected[0] in names and all(c["tool_arguments"].get("symbol") == expected[1] for c in calls)
                and (len(expected) == 2 or args.get("as_of") == expected[2]))
    if kind == "guide":
        topic = expected.pop(0)
        if names != ["get_public_guide"] or topic not in ("*", args.get("topic")):
            return False
    elif kind not in ("read", "ask") or calls:
        return False
    answer = result["assistant_message"].casefold().replace(",00%", "%")
    return all(any(word.casefold() in answer for word in pattern.split("|")) for pattern in expected)


def audit(fresh=False):
    # Hai bộ câu hỏi dùng cùng cách chấm và cùng dữ liệu đầu vào.
    source = DATA.with_name("agent_fresh_v1.json") if fresh else DATA
    data = source.read_bytes().replace(b"\r\n", b"\n")
    model = agent.StockAnalysisAgent()
    report = {"sha256": hashlib.sha256(data).hexdigest(), "e5": semantic.encode(["test"]) is not None,
              "groups": {}, "passed": 0, "total": 0}
    with patch.object(model.llm, "is_configured", return_value=False), \
            patch.object(model.llm, "chat", side_effect=AssertionError("LLM")), \
            patch.object(agent, "stored_symbols", return_value=frozenset()), \
            patch.object(agent, "execute_tool", lambda n, a: sample(n, a, None)), \
            patch("socket.socket.connect", side_effect=AssertionError("network")):
        for group, cases in json.loads(data).items():
            missed = []
            for case in cases:
                history = [prior()] if group in {"continuation", "interpretation"} else []
                result = model.reply(case[0], "AAPL", memory=history)
                if not correct(result, case):
                    missed.append(case[0])
            report["groups"][group] = {"passed": len(cases)-len(missed), "total": len(cases), "misses": missed}
            report["passed"] += len(cases)-len(missed)
            report["total"] += len(cases)
    return report


def audit_threads():
    """Chấm từng lượt trên lịch sử do chính dịch vụ lưu. Không thay lượt sai bằng đáp án mẫu."""
    data = DATA.with_name("agent_threads_v1.json").read_bytes().replace(b"\r\n", b"\n")
    service = agent_service.AgentService()
    report = {"sha256": hashlib.sha256(data).hexdigest(), "e5": semantic.encode(["test"]) is not None,
              "groups": {}, "passed": 0, "total": 0, "complete": 0}

    def execute(name, args):
        if name != "run_backtest":
            return sample(name, args, None)
        # Mọi mã có cùng tỷ suất giả định. Số tiền phải tính lại theo vốn thực sự nhận được.
        capital = args.get("initial_capital", 10_000)
        return {**RESULT, **args, "initial_capital": capital, "final_capital": capital * 1.18}

    with (Session(create_engine("sqlite://")) as db,
          patch.object(agent_service, "check_database_connection", return_value=True),
          patch.object(memory.settings, "agent_redis_url", ""),
          patch.object(service.agent.llm, "is_configured", return_value=False),
          patch.object(service.agent.llm, "chat", side_effect=AssertionError("LLM")),
          patch.object(agent, "stored_symbols", return_value=frozenset()),
          patch.object(agent, "execute_tool", execute),
          patch("socket.socket.connect", side_effect=AssertionError("network"))):
        # SQLite không có kiểu MEDIUMTEXT của MySQL. Dùng bảng tương đương trong RAM.
        db.execute(text("""CREATE TABLE agent_conversations (
            id INTEGER PRIMARY KEY, owner_hash TEXT, session_id TEXT, user_message TEXT,
            assistant_message TEXT, tool_name TEXT, tool_arguments TEXT, tool_result TEXT,
            feedback TEXT, feedback_reason TEXT, feedback_at DATETIME, selected_symbol TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"""))
        for group, cases in json.loads(data).items():
            missed = []
            for case in cases:
                result = service.chat(group, case[0], "AAPL", db=db, owner="audit")
                if not result["message_id"] or not correct(result, case):
                    missed.append({"question": case[0], "answer": result["assistant_message"],
                                   "calls": [c["tool_arguments"] for c in result["tools"]]})
            report["groups"][group] = {"passed": len(cases) - len(missed), "total": len(cases), "misses": missed}
            report["passed"] += len(cases) - len(missed)
            report["total"] += len(cases)
            report["complete"] += int(not missed)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--fresh", action="store_true", help="Chạy bộ 20 câu bổ sung.")
    modes.add_argument("--threads", action="store_true", help="Chạy các cuộc hội thoại liên tục.")
    options = parser.parse_args()
    result = audit_threads() if options.threads else audit(options.fresh)
    print(json.dumps(result, ensure_ascii=False, indent=2))
