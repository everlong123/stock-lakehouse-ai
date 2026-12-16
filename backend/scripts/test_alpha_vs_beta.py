"""Is the direction signal ALPHA, or is it just MARKET BETA in disguise?

WHY THIS SCRIPT EXISTS
----------------------
The strategy test produced +21.4% net annualised on US mega caps. That
number is NOT a result until market beta is separated from it: over a
decade of bull markets, "be long" makes money. A signal that only
works when the market rises is not a signal, it is a disguised long
position.

This script measures the signal on MARKET-NEUTRAL terms:

1. BETA-ADJUSTED EXCESS RETURN. Compare the signal's return against a
   beta-matched exposure to the market proxy. The proxy is an equal-
   weight basket of the symbols themselves (the universe is small and
   liquid), computed strictly chronologically.
2. REGIME BREAKDOWN. Split the test period into up-markets and down-
   markets and report the signal separately. A real signal should
   work in both; a beta disguise only works in one.
3. MARKET NEUTRALITY of the POSITIONS themselves - how often is the
   model long on a down day?

The honest headline number is the EXCESS return over the benchmark,
not the raw return.

Run:
    cd backend && .venv/Scripts/python.exe scripts/test_alpha_vs_beta.py
"""

# So tín hiệu hướng giá với biến động chung của thị trường để kiểm tra nguồn gốc tín hiệu.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

VN_SYMBOLS = ("HPG", "VCB", "FPT", "SAB", "ACB", "DGC", "VIC", "CTG", "MBB", "TCB", "BID")
US_SYMBOLS = ("AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "JPM")
FEATURES = ["ret_1", "ret_5", "ret_20", "vol_20"]


# Đọc dữ liệu Gold theo mã rồi sắp ngày tăng dần để chuẩn bị tập so sánh.
def _prepare(symbol: str):
    import numpy as np
    import pandas as pd
    from app.lakehouse.gold import GoldLayer

    gold = GoldLayer().read(symbol).sort_values("timestamp").copy()
    if gold.empty:
        return None
    gold["close"] = pd.to_numeric(gold["close"], errors="coerce")
    frame = gold.dropna(subset=["close"]).reset_index(drop=True)
    data = frame.copy()
    data["ret_1"] = data["close"].pct_change()
    data["ret_5"] = data["close"].pct_change(5)
    data["ret_20"] = data["close"].pct_change(20)
    data["vol_20"] = data["close"].pct_change().rolling(20).std()
    data["next_ret"] = data["close"].shift(-1) / data["close"] - 1
    data = data.dropna(subset=FEATURES + ["next_ret"]).reset_index(drop=True)
    x = data[FEATURES].to_numpy(dtype=float)
    y = (data["next_ret"] > 0).astype(int).to_numpy()
    keep = np.isfinite(x).all(axis=1) & np.isfinite(y)
    return data[keep].reset_index(drop=True), x[keep], y[keep]


# Vòng for lấy lần lượt từng phần tử trong (('vietnam', VN_SYMBOLS), ('us', US_SYMBOLS)) và gán vào
# (group, symbols) để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    report: dict = {"threshold": 0.52, "groups": {}}

    for group, symbols in (("vietnam", VN_SYMBOLS), ("us", US_SYMBOLS)):
        per_symbol = {}
        for symbol in symbols:
            try:
                prepared = _prepare(symbol)
                if prepared is None:
                    continue
                data, x, y = prepared
                if len(x) < 400:
                    continue
                split = int(len(x) * 0.7)
                scaler = StandardScaler().fit(x[:split])
                probe = LogisticRegression(max_iter=1000).fit(scaler.transform(x[:split]), y[:split])
                test = data.iloc[split:].copy()
                probability = probe.predict_proba(scaler.transform(x[split:]))[:, 1]
                test["prob"] = probability
                test["position"] = (probability >= report["threshold"]).astype(float)
                test["signal_ret"] = test["position"] * test["next_ret"]
                per_symbol[symbol] = test[["timestamp", "next_ret", "prob", "position", "signal_ret"]]
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed for %s: %s", symbol, exc)

        if not per_symbol:
            continue

        # ── Build the market proxy: equal-weight basket of the same names ──
        aligned = []
        for frame in per_symbol.values():
            aligned.append(frame.set_index("timestamp")["next_ret"])
        basket = pd.concat(aligned, axis=1).mean(axis=1).sort_index()
        market = basket.dropna()

        # ── Regime split ──
        market_up = market[market > 0]
        market_down = market[market <= 0]

        group_rows = []
        # items() lấy từng cặp khóa và giá trị của per_symbol để gán vào (symbol, frame).
        for symbol, frame in per_symbol.items():
            merged = frame.set_index("timestamp").join(market.rename("market"), how="inner")
            if merged.empty:
                continue
            signal_mean = float(merged["signal_ret"].mean())
            market_mean = float(merged["market"].mean())
            up = merged[merged["market"] > 0]
            down = merged[merged["market"] <= 0]
            # Beta of the signal's daily returns to the market.
            if merged["signal_ret"].std() > 1e-12:
                beta = float(merged["signal_ret"].cov(merged["market"]) / merged["market"].var())
            else:
                beta = 0.0
            alpha_daily = signal_mean - beta * market_mean
            group_rows.append(
                {
                    "symbol": symbol,
                    "signal_mean_daily_pct": round(signal_mean * 100, 4),
                    "market_mean_daily_pct": round(market_mean * 100, 4),
                    "beta_to_basket": round(beta, 3),
                    "alpha_daily_pct": round(alpha_daily * 100, 4),
                    "alpha_annualised_pct": round(alpha_daily * 252 * 100, 2),
                    "signal_in_up_regime_pct": round(float(up["signal_ret"].mean()) * 100, 4),
                    "signal_in_down_regime_pct": round(float(down["signal_ret"].mean()) * 100, 4),
                    "long_share_when_market_down_pct": round(
                        float((down["position"] > 0).mean()) * 100, 1
                    ),
                    "exposure_pct": round(float(merged["position"].mean()) * 100, 1),
                }
            )

        if group_rows:
            frame = pd.DataFrame(group_rows)
            report["groups"][group] = {
                "per_symbol": group_rows,
                "aggregate": {
                    "mean_alpha_annualised_pct": round(float(frame["alpha_annualised_pct"].mean()), 2),
                    "median_alpha_annualised_pct": round(float(frame["alpha_annualised_pct"].median()), 2),
                    "pct_symbols_positive_alpha": round(
                        float((frame["alpha_annualised_pct"] > 0).mean() * 100), 1
                    ),
                    "mean_signal_in_up_regime_pct": round(float(frame["signal_in_up_regime_pct"].mean()), 4),
                    "mean_signal_in_down_regime_pct": round(float(frame["signal_in_down_regime_pct"].mean()), 4),
                    "mean_long_share_when_market_down_pct": round(
                        float(frame["long_share_when_market_down_pct"].mean()), 1
                    ),
                    "mean_exposure_pct": round(float(frame["exposure_pct"].mean()), 1),
                },
            }

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
