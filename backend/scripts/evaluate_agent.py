"""Offline regression metrics. Run from backend with python -m scripts.evaluate_agent."""
import json
from datetime import UTC, datetime, timedelta
from math import ceil
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from app.agent import agent
from app.agent.conversation import today_vn
from app.agent.retrieval import search_documents

DATA = Path(__file__).resolve().parents[1] / "tests/fixtures/agent_eval.json"


# Kết quả là từ điển với các khóa như symbol, latest_session, as_of, last_close.
def sample(name, args, fault):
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
    with patch.object(agent, "execute_tool", lambda n, a: sample(n, a, case.get("fault"))):
        result = instance.reply(case["query"], "AAPL", memory=memory, on_evidence=lambda _: events.append(perf_counter()))
    end = perf_counter()
    calls = result["tools"]
    valid = [t["tool_name"] for t in calls] == case["tools"]
    valid &= case.get("contains", "") in result["assistant_message"]
    valid &= any(bool(t["error"]) for t in calls) == bool(case.get("fault"))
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
