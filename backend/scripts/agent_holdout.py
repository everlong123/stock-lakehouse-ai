"""Offline Agent evaluation with simulated tools and separate regression and holdout prompts."""

import json
import re
from collections import Counter
from time import perf_counter
from unittest.mock import patch

from app.agent import agent, memory
from scripts.evaluate_agent import latency, sample

CODES = "IBM AMD ORCL VNM FPT VCB NVDA MSFT AMZN META TSLA GOOGL HPG VIC BID MWG TCB MBB AAPL ABBV".split()


def cases():
    for i, symbol in enumerate(CODES):
        other = CODES[(i + 7) % 20]
        name = symbol.lower() if i % 2 else symbol
        yield (
            "quote",
            f"Cho mình giá mới nhất của {name} nhé",
            [symbol],
            ["get_market_summary"],
            {},
            [],
        )
        yield (
            "technical",
            f"Đọc giúp mình RSI hiện tại của {name}",
            [symbol],
            ["query_stock_data", "calculate_indicators"],
            {},
            [],
        )
        yield (
            "market",
            f"So sánh giá hai mã {name} với {other}",
            [symbol, other],
            ["query_stock_data"] * 2,
            {},
            [],
        )
        prev = [memory.compact("get_market_summary", json.dumps({"symbol": other}))]
        yield (
            "switch",
            f"Chuyển qua xem giá mã {name} đi",
            [symbol],
            ["get_market_summary"],
            {},
            prev,
        )
        if i < 15:
            model = ("arima", "lstm", "linear_regression")[i % 3]
            days = (1, 5)[i % 2]
            yield (
                "forecast",
                f"Dự báo {name} trong {days} phiên bằng {model}",
                [symbol],
                ["forecast_stock"],
                {"model_name": model, "horizon": days},
                [],
            )
            strategy = ("RSI", "MA")[i % 2]
            yield (
                "backtest",
                f"Backtest {strategy} trên {name} với vốn 20000",
                [symbol],
                ["run_backtest"],
                {
                    "strategy": "rsi_strategy" if strategy == "RSI" else "ma_crossover",
                    "initial_capital": 20000,
                },
                [],
            )
            yield "missing", f"Giá chốt phiên của XZQ{i:02}Z bao nhiêu?", [], [], {}, []
    for prompt in (
        "Cái đó ổn chứ",
        "Mã nào vậy",
        "Cho mình xem tiếp",
        "Đổi giúp mình",
        "Còn bên kia",
        "Cái trước ấy",
        "Khoảng bao nhiêu",
        "Chọn cái nào",
        "Vẫn như vậy à",
        "Hôm nào nhỉ",
        "Cho mình số liệu",
        "Cái thứ hai thì sao",
        "Nên dùng gì",
        "Tính lại đi",
        "Thế còn cái kia",
    ):
        yield "ambiguous", prompt + "?", [], [], {}, []
    for prompt in (
        "Nấu chè đậu xanh",
        "Cách sửa xe máy",
        "Dự báo thời tiết Huế",
        "Viết bài thơ mùa thu",
        "Tìm vé máy bay",
        "Tra cứu đơn hàng",
        "Dịch lời bài hát",
        "Cách thay vòi nước",
        "Thiết kế thực đơn",
        "Giải bài toán hình học",
    ):
        yield "outside", prompt + " giúp tôi", [], [], {}, []


def holdout_cases():
    """Independent phrasings. Keep separate from development regression cases."""
    codes = "INTC NFLX DIS QCOM JPM AMAT PFE CAT WMT ADBE KO NKE BA CSCO CRM HDB ACB VHM VRE SSI".split()
    for i, symbol in enumerate(codes):
        other = codes[(i + 3) % len(codes)]
        name = symbol.lower() if i % 3 == 1 else symbol
        q = (
            f"{name} chốt giá bao nhiêu rồi?",
            f"Giá đóng cửa gần nhất mã {name}?",
            f"Tra giá {name}",
            f"Giá cổ phiếu {name} bây giờ là bao nhiêu?",
        )[i % 4]
        yield "quote", q, [symbol], ["get_market_summary"], {}, []
        q = (
            f"RSI của {name} đang ở mức nào?",
            f"{name} có RSI thế nào nhỉ?",
            f"Xem chỉ báo RSI cho {name}",
            f"Tính RSI mã {name} giúp tôi",
        )[i % 4]
        yield "technical", q, [symbol], ["query_stock_data", "calculate_indicators"], {}, []
        q = (
            f"So sánh {name} và {other} phiên mới nhất",
            f"Đối chiếu giá {name} với {other}",
            f"So sánh biến động của {name} và {other}",
            f"So sánh hai cổ phiếu {name}, {other}",
        )[i % 4]
        yield "market", q, [symbol, other], ["query_stock_data"] * 2, {}, []
        prev = [memory.compact("get_market_summary", json.dumps({"symbol": other}))]
        q = (
            f"Còn giá của {name}?",
            f"Thế {name} thì sao?",
            f"Đổi mã sang {name}, xem giá nhé",
            f"Bây giờ cho xem giá {name}",
        )[i % 4]
        yield "switch", q, [symbol], ["get_market_summary"], {}, prev
        if i < 15:
            model = ("lstm", "linear_regression", "arima")[i % 3]
            days = (5, 1)[i % 2]
            q = (
                f"Dùng {model} dự báo giá {name} {days} phiên tới",
                f"Dự đoán {name} bằng {model} cho {days} phiên nữa",
                f"{name} dự báo sau {days} phiên theo {model}",
            )[i % 3]
            yield (
                "forecast",
                q,
                [symbol],
                ["forecast_stock"],
                {"model_name": model, "horizon": days},
                [],
            )
            strategy = ("MA", "RSI")[i % 2]
            capital = (30000, 50000, 25000)[i % 3]
            q = (
                f"Mô phỏng {strategy} cho mã {name} vốn {capital}",
                f"Backtest {name} theo {strategy} với vốn ban đầu {capital}",
                f"Thử backtest chiến lược {strategy} mã {name} vốn {capital}",
            )[i % 3]
            yield (
                "backtest",
                q,
                [symbol],
                ["run_backtest"],
                {
                    "strategy": "rsi_strategy" if strategy == "RSI" else "ma_crossover",
                    "initial_capital": capital,
                },
                [],
            )
            unknown = f"QZX{i:02}P"
            yield (
                "missing",
                (
                    f"Tra giá mã {unknown}",
                    f"{unknown} giá bao nhiêu?",
                    f"Giá của {unknown} thế nào rồi?",
                )[i % 3],
                [],
                [],
                {},
                [],
            )
    for prompt in (
        "Cái nào tốt hơn",
        "Như hôm đó nhé",
        "Gửi con số đi",
        "Làm tương tự đi",
        "Cái còn lại đâu",
        "Kiểm tra lại được chứ",
        "Cho xem thêm",
        "Còn hôm đó",
        "Giờ tính sao",
        "Có thay đổi gì chưa",
        "Thế cái này ổn không",
        "Loại kia cơ",
        "Tôi nên chọn gì",
        "Chi tiết hơn được không",
        "So với trước thì sao",
    ):
        yield "ambiguous", prompt + "?", [], [], {}, []
    for prompt in (
        "Ngày mai Đà Lạt có mưa không",
        "Hướng dẫn làm bánh flan",
        "Giải thích thì hiện tại đơn",
        "Hỏi đường ra sân bay",
        "Viết nhạc về mùa hè",
        "Lịch chiếu phim tuần sau",
        "Đặt khách sạn ở Hội An",
        "Món nào dễ nấu",
        "Cách chăm sen đá",
        "Thời tiết hôm nay ở Hà Nội",
    ):
        yield "outside", prompt + "?", [], [], {}, []


def fixture(name, args):
    data = sample(name, args, None)
    if name in ("get_market_summary", "query_stock_data"):
        data.update(close=123.45, last_close=123.45, bars=10)
    return data


def run(dataset=holdout_cases):
    instance = agent.StockAnalysisAgent()
    results = Counter()
    groups = Counter()
    passes = Counter()
    times = []
    seen = set()
    with (
        patch.object(instance.llm, "is_configured", return_value=False),
        patch.object(agent, "execute_tool", fixture),
        patch.object(agent, "stored_symbols", return_value=frozenset()),
    ):
        for group, question, symbols, tools, args, context in dataset():
            assert question not in seen
            seen.add(question)
            groups[group] += 1
            start = perf_counter()
            reply = instance.reply(question, "ABNB", memory=context)
            times.append(1000 * (perf_counter() - start))
            calls = reply.get("tools", [])
            answer = reply.get("assistant_message", "")
            names = [c["tool_name"] for c in calls]
            params = [c["tool_arguments"] for c in calls]
            tickers = list(dict.fromkeys(p.get("symbol") for p in params))
            tool_ok = names == tools
            args_ok = tickers == symbols and (
                not args or bool(params) and args.items() <= params[0].items()
            )
            if group in ("missing", "ambiguous"):
                tool_ok &= bool(reply.get("clarification"))
            if group == "outside":
                tool_ok &= bool(answer.strip()) and not calls
            results["tools"] += tool_ok
            results["parameters"] += bool(args_ok)
            results["routing"] += bool(tool_ok and args_ok)
            passes[group] += bool(tool_ok and args_ok)
            if tools and group != "forecast":
                results["evidence_cases"] += 1
                results["valid_tool_evidence"] += bool(
                    tool_ok
                    and args_ok
                    and all(
                        not c.get("error")
                        and c["tool_result"] == fixture(c["tool_name"], c["tool_arguments"])
                        for c in calls
                    )
                )
            if group in ("quote", "switch", "technical", "market"):
                results["number_cases"] += 1
                marker = r"RSI\s+45\b" if group == "technical" else r"123[,.]45"
                results["expected_number_present"] += bool(
                    tool_ok
                    and args_ok
                    and len(re.findall(marker, answer)) >= len(symbols)
                    and all(s in answer for s in symbols)
                )
            if group == "forecast":
                results["unavailable_cases"] += 1
                results["unavailable_reported"] += bool(
                    tool_ok and args_ok and calls[0].get("error") and "Chưa có dự báo" in answer
                )
                results["unavailable_price_leaks"] += bool(re.search(r"\b999\b", answer))
    assert len(seen) == 150
    return dict(
        cases=groups,
        correct_routes={k: passes[k] for k in groups},
        metrics=results,
        latency_ms=latency(times),
    )


if __name__ == "__main__":
    print(json.dumps({"regression": run(cases), "holdout": run()}, ensure_ascii=False))
