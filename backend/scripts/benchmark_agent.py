"""Đánh giá định tuyến, truy xuất và chi phí. Chỉ --live mới sử dụng Gemini thật."""
import argparse
import json
import time
from collections import Counter
from datetime import timedelta
from unittest.mock import patch

from app.agent import agent, memory, orchestration, retrieval, usage
from app.agent.conversation import today_vn
from app.agent.prompts import SYSTEM_PROMPT
from scripts.evaluate_agent import DATA, latency, sample

# Mỗi mẫu có nhãn độc lập với câu trả lời của mô hình. Các biến thể không phải câu hỏi độc lập.
SYMBOLS = "AAPL MSFT AMZN TSLA NVDA META GOOGL ABBV FPT BID VCB VNM HPG VIC VHM MWG TCB MBB 0700.HK 2330.TW".split()
GUIDES = {
    "Mức lỗ từ đỉnh xuống đáy lớn nhất": "drawdown",
    "Sai lệch tuyệt đối trung bình của giá dự đoán": "error",
    "Bao nhiêu cổ phiếu đã đổi chủ trong ngày": "volume",
    "Giá chốt lúc kết thúc giao dịch": "close",
    "Thử chiến lược với giá quá khứ trước khi bỏ vốn": "backtest",
    "Mô hình đoán đúng tăng hay giảm bao nhiêu lần": "direction",
    "Kho dữ liệu chia thành những tầng gì": "lakehouse",
    "Cách đọc thân và bóng của biểu đồ nến": "candle",
    "Một kỳ giao dịch kéo dài thế nào": "session",
    "Trung bình động đơn giản và hàm mũ": "averages",
    "Tỷ lệ giao dịch có lời": "win",
}


def cases():
    """20 mã × 20 mẫu. Mỗi phần tử ghi câu, công cụ, mã, tham số và lịch sử mong đợi."""
    for i, code in enumerate(SYMBOLS):
        other = SYMBOLS[(i+1) % len(SYMBOLS)]
        previous = [memory.compact("get_market_summary", json.dumps({"symbol": code}))]
        for phrase in ("Giá {}", "giá của {}", "price {}", "giá {} hôm nay"):
            yield phrase.format(code), ["get_market_summary"], [code], {}, []
        for days, phrase in [(1, "hôm qua"), (2, "hôm kia"), (4, "4 ngày trước")]:
            args = {"as_of": (today_vn()-timedelta(days=days)).isoformat()}
            for prompt, context in [(f"giá {code} {phrase}", []), (phrase, previous)]:
                yield prompt, ["query_historical_price"], [code], args, context
        yield f"So sánh {code} và {other}", ["query_stock_data"]*2, [code, other], {}, []
        for phrase in ("bạn nghĩ sao về {}", "nhận xét mã {}", "RSI {}", "MACD {}"):
            yield phrase.format(code), ["query_stock_data", "calculate_indicators"], [code], {}, []
        for model in ("lstm", "arima"):
            yield f"Dự báo {code} {model} 5 phiên", ["forecast_stock"], [code], {"model_name": model, "horizon": 5}, []
        yield f"Mô phỏng RSI {code}", ["run_backtest"], [code], {"strategy": "rsi_strategy"}, []
        yield f"Giá ZZX{i}ZZ", [], [], {}, []
        yield f"Giá và RSI {code}", ["get_market_summary", "calculate_indicators"], [code], {}, []


def synthetic(name, args):
    if name == "run_backtest":
        return {"error": "Chỉ đánh giá tham số mô phỏng"}
    return {**sample(name, args, None), "bars": 2}


def grade(calls, expected, symbols, args):
    names = [name for name, _ in calls]
    entities = list(dict.fromkeys(a.get("symbol") for _, a in calls if a.get("symbol")))
    correct = names == expected and entities == symbols
    # Đo riêng việc lấy đủ bằng chứng, kể cả khi mô hình gọi thêm một công cụ.
    # So theo cặp để hai lệnh cho AAPL không thể thay cho một lệnh AAPL và một lệnh MSFT.
    pairs = Counter((name, a.get("symbol")) for name, a in calls)
    needed = Counter((name, symbols[i] if len(symbols) > 1 else symbols[0])
                     for i, name in enumerate(expected)) if symbols else Counter()
    covered = (needed <= pairs and set(entities) == set(symbols)) if expected else not calls
    return {"tools": names == expected, "entities": entities == symbols,
            "covered": covered,
            "routing": correct and (not args or bool(calls) and args.items() <= calls[0][1].items())}


def offline():
    instance = agent.StockAnalysisAgent()
    metrics, misses = Counter(), []
    with patch.object(instance.llm, "is_configured", return_value=False), patch.object(
            agent, "execute_tool", synthetic), patch.object(agent, "stored_symbols", return_value=frozenset()):
        for question, tools, symbols, args, context in cases():
            result = instance.reply(question, "ABNB", memory=context)
            calls = [(t["tool_name"], t["tool_arguments"]) for t in result["tools"]]
            scores = grade(calls, tools, symbols, args)
            if not tools:
                scores["routing"] &= bool(result.get("clarification"))
                scores["covered"] = scores["routing"]
            metrics.update(scores)
            if not scores["routing"]:
                misses.append([question, calls])
    return {"correct": dict(metrics), "cases": metrics["routing"]+len(misses), "examples_failed": misses[:6]}


def retrieval_scores():
    index = retrieval._index("guide", None, 0)
    queries = {**json.loads(DATA.read_text(encoding="utf8"))["guides"], **GUIDES}
    report = {"queries": len(queries), "e5_loaded": index.embeddings is not None}
    for mode in ("bm25", "latent", "hybrid"):
        ranks = {}
        for question, topic in queries.items():
            docs = retrieval.search_documents(question, "guide", mode=mode)["documents"]
            ranks[question] = next((i for i, d in enumerate(docs, 1) if d["source"] == f"Anchor · {topic}"), 0)
        report[mode] = {"hit@3": sum(bool(r) for r in ranks.values())/len(ranks),
                        "mrr@3": round(sum(1/r for r in ranks.values() if r)/len(ranks), 3),
                        "misses": [q for q, r in ranks.items() if not r]}
    return report


@usage.track
def raw_plan(instance, question):
    """Đường cơ sở Gemini chỉ chọn công cụ, không chạy lệnh chưa xác thực."""
    result = orchestration.plan_with_gemini(instance.llm, question, "ABNB", [], SYSTEM_PROMPT, time.monotonic()+18,
                                            conversational=True)
    return {"calls": [(c["name"], json.loads(c["arguments"])) for c in result.get("tool_calls", [])]}


def live():
    """Ba đường chạy trên cùng câu hỏi. Chỉ so lựa chọn công cụ, không đánh đồng độ trễ với nhau."""
    instance = agent.StockAnalysisAgent()
    if not instance.llm.is_configured():
        raise RuntimeError("Chưa cấu hình Gemini")
    dataset = [
        ("Giá FPT", ["get_market_summary"], ["FPT"]),
        ("So sánh AAPL và MSFT", ["query_stock_data"]*2, ["AAPL", "MSFT"]),
        ("bạn nghĩ sao về abv", [], []),
        ("Giá và RSI BID", ["get_market_summary", "calculate_indicators"], ["BID"]),
        ("Tại sao AAPL giảm và tin tức nào liên quan?", ["get_market_summary", "search_documents"], ["AAPL"]),
        ("Con FPT dạo này ổn không, xem giúp mình xu hướng với", ["query_stock_data", "calculate_indicators"], ["FPT"]),
    ]
    report = {}
    for mode in ("local", "gemini_plan", "anchor"):
        rows = []
        for question, names, symbols in dataset:
            started = time.monotonic()
            row = {"question": question}
            try:
                if mode == "gemini_plan":
                    result = raw_plan(instance, question)
                    calls = result["calls"]
                    if not names and [n for n, _ in calls] == ["clarify_request"]:
                        calls = []
                    elif not names and not calls:
                        row["unconfirmed"] = True
                else:
                    with patch.object(instance.llm, "is_configured", return_value=mode == "anchor"):
                        result = instance.reply(question, "ABNB")
                    calls = [(t["tool_name"], t["tool_arguments"]) for t in result["tools"]]
                    row.update(answer=result["assistant_message"][:450], errors=sum(bool(t["error"]) for t in result["tools"]))
                    if not names and not result.get("clarification"):
                        row["unconfirmed"] = True
                row.update(grade(calls, names, symbols, {}), calls=calls, usage=result.get("usage"))
                if row.get("unconfirmed"):
                    row["routing"] = row["covered"] = False
            except Exception as exc:
                row.update(error=type(exc).__name__, routing=False)
            row["ms"] = round(1000*(time.monotonic()-started))
            rows.append(row)
        report[mode] = {"correct": sum(r["routing"] for r in rows),
                        "covered": sum(bool(r.get("covered")) for r in rows),
                        "latency_ms": latency([r["ms"] for r in rows]),
                        "rows": rows}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    output = live() if args.live else {"offline": offline(), "retrieval": retrieval_scores()}
    print(json.dumps(output, indent=2, ensure_ascii=False))
