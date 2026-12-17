"""Offline regression metrics. Run from backend with python -m scripts.evaluate_agent."""
import json
from datetime import UTC, datetime, timedelta
from math import ceil
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from app.agent import agent
from app.agent.backtest_context import snapshot
from app.agent.conversation import today_vn
from app.agent.retrieval import search_documents
from app.agent.tools.system_tools import get_public_guide

DATA = Path(__file__).resolve().parents[1] / "tests/fixtures/agent_eval.json"


# Kết quả là từ điển với các khóa như symbol, latest_session, as_of, last_close.
def sample(name, args, fault):
    # Dùng hướng dẫn thật, nhưng không truy cập dữ liệu thị trường khi thử hội thoại.
    if name == "get_public_guide":
        return get_public_guide(**args)
    if name == "run_backtest":
        # Giữ hợp đồng dữ liệu như công cụ thật để kiểm tra luôn phép tính tiền.
        capital = args.get("initial_capital", 10_000)
        return {**args, "initial_capital": capital, "total_return": .01, "number_of_trades": 1,
                "start_date": "2023-01-03", "end_date": "2024-01-03", "win_rate": 1.,
                "final_capital": capital * (1.02 if fault == "wrong_capital" else 1.01)}
    symbol = args.get("symbol")
    # Tra 'as_of' trong args. Nếu thiếu khóa, session nhận today_vn().isoformat().
    session = args.get("as_of", today_vn().isoformat())
    if name == "search_documents":
        return {"kind": "news", "symbol": symbol, "documents": [{
            "source": "VnExpress Kinh doanh", "text": "Apple công bố kết quả kinh doanh",
            "url": "https://vnexpress.net/example", "published": datetime.now(UTC).isoformat(),
        }]}
    if name == "calculate_indicators":
        return {"symbol": symbol, "latest_session": session, "rsi": 45}
    if name == "forecast_stock":
        return {"symbol": symbol, "forecast_available": False, "latest_predicted": 999}
    return {"symbol": "MSFT" if fault == "wrong_symbol" else symbol,
            "latest_session": "2000-01-01" if fault == "stale" else session,
            "as_of": session, "last_close": 100., "volume": 99, "change_pct": -0.01}


# Chạy một câu hỏi trong bộ đánh giá, ghi lại công cụ được gọi và thời gian trả lời để đối chiếu với
# kỳ vọng.
def check(instance, case):
    start = perf_counter()
    events = []
    previous = case.get("previous")
    # Python xét previous rồi chỉ tính nhánh được chọn để gán cho memory.
    memory = [{"tools": ["get_market_summary"], "args": {"symbol": previous}}] if previous else []
    if "previous_backtest" in case:
        memory = [{"tools": ["run_backtest"], "args": case["previous_backtest"]}]
        if "previous_result" in case:
            # Kết quả giả lập vẫn phải qua bước xác minh như khi đọc từ MySQL.
            raw = json.dumps([{**case["previous_backtest"], **case["previous_result"]}])
            memory[0]["snapshot"] = snapshot(raw, case["previous_backtest"])
    with patch.object(agent, "execute_tool", lambda n, a: sample(n, a, case.get("fault"))):
        result = instance.reply(case["query"], "AAPL", memory=memory, on_evidence=lambda _: events.append(perf_counter()))
    end = perf_counter()
    calls = result["tools"]
    valid = [t["tool_name"] for t in calls] == case["tools"]
    # Chọn đúng công cụ vẫn có thể sai mã, vốn hoặc mục từ.
    if "expected_args" in case:
        valid &= bool(calls) and case["expected_args"].items() <= calls[0]["tool_arguments"].items()
    valid &= case.get("contains", "") in result["assistant_message"]
    valid &= any(bool(t["error"]) for t in calls) == bool(case.get("fault"))
    if "as_of" in case:
        valid &= bool(calls) and calls[0]["tool_arguments"].get("as_of") == case["as_of"]
    if "days" in case:
        target = today_vn() - timedelta(days=case["days"])
        valid &= bool(calls) and calls[0]["tool_arguments"].get("as_of") == target.isoformat()
    return valid, 1000 * ((events or [end])[0] - start), 1000 * (end - start)


# Duyệt (50, 95), lần lượt đặt mỗi phần tử vào p để tạo kết quả.
def latency(samples):
    values = sorted(samples)
    return {f"p{p}": round(values[ceil(p * len(values) / 100) - 1], 2) for p in (50, 95)}


# Kết quả là từ điển với các khóa như dataset_version, mode, guide_queries, guide_misses.
def evaluate():
    data = json.loads(DATA.read_text(encoding="utf8"))
    ranks = {}
    # items() lấy từng cặp khóa và giá trị của data['guides'] để gán vào (query, topic).
    for query, topic in data["guides"].items():
        docs = search_documents(query, "guide")["documents"]
        ranks[query] = next((i for i, d in enumerate(docs, 1) if d["source"] == f"Anchor · {topic}"), 0)
    instance = agent.StockAnalysisAgent()
    with patch.object(instance.llm, "is_configured", return_value=False), \
            patch.object(agent, "stored_symbols", return_value=frozenset()):
        # Trong biểu thức tạo results, case lần lượt nhận từng phần tử của data['cases'].
        results = [check(instance, case) for case in data["cases"]]
    return {
        "dataset_version": data["version"], "mode": "offline, synthetic market tools, real guide index",
        "guide_queries": len(ranks), "hit@3": sum(bool(r) for r in ranks.values()) / len(ranks),
        "mrr@3": sum(1 / r for r in ranks.values() if r) / len(ranks),
        "guide_misses": [q for q, rank in ranks.items() if not rank],
        "cases": len(results), "passed": sum(r[0] for r in results),
        "failures": [c["query"] for c, r in zip(data["cases"], results, strict=True) if not r[0]],
        "first_content_ms": latency(r[1] for r in results), "total_ms": latency(r[2] for r in results),
    }


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(int(bool(report["failures"] or report["guide_misses"])))
