"""One-session close forecast, evaluated offline on the local monthly Gold export."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


STOCKS = ("AAPL", "MSFT", "JPM", "JNJ", "KO")
CONTEXT = ("IWM", "GLD")
YEARS = (2024, 2025)
PEERS = {
    "AAPL": ("HPQ", "HPE"),
    "MSFT": ("ADBE", "INTU"),
    "JPM": ("BAC", "C"),
    "JNJ": ("MRK", "ABBV"),
    "KO": ("KDP", "MNST"),
}


# Chuyển kết quả của rename về nơi gọi hàm.
def read_close(root: Path, symbol: str, last_year: int = 2025) -> pd.Series:
    frames = []
    for year in range(2019, last_year + 1):
        paths = sorted((root / f"symbol={symbol}" / f"year={year}").glob("month=*/*.parquet"))
        for path in paths:
            frames.append(pq.ParquetFile(path).read(columns=["timestamp", "close"]).to_pandas())
    if not frames:
        raise ValueError(f"No monthly Gold export for {symbol} at {root}")
    rows = pd.concat(frames, ignore_index=True)
    rows["session"] = pd.to_datetime(rows.timestamp, utc=True).dt.tz_localize(None).dt.normalize()
    if rows.groupby("session").close.nunique().gt(1).any():
        raise ValueError(f"Conflicting closes for the same session in {symbol}")
    close = rows.drop_duplicates("session").set_index("session").close.sort_index()
    return close.where(np.isfinite(close) & (close > 0)).rename(symbol)


# Biến records giữ kết quả được chuyển về nơi gọi.
def evaluate(prices: pd.DataFrame, symbol: str, *, peer_context: bool = False) -> list[dict]:
    close = prices[symbol]
    returns = close.pct_change(fill_method=None)
    own = pd.DataFrame({
        "r1": returns,
        "r1_previous": returns.shift(1),
        "r5": close.pct_change(5, fill_method=None),
        "r20": close.pct_change(20, fill_method=None),
        "vol20": returns.rolling(20).std(),
    })
    features = own.copy()
    if peer_context:
        peers = prices.loc[:, list(PEERS[symbol])]
        for lag in (1, 5):
            changes = peers.pct_change(lag, fill_method=None)
            features[f"peers_r{lag}"] = changes.mean(axis=1, skipna=False).shift(1)
    else:
        for etf in CONTEXT:
            for lag in (1, 5):
                features[f"{etf}_r{lag}"] = prices[etf].pct_change(lag, fill_method=None).shift(1)
    data = features.assign(current=close, actual=close.shift(-1), target=returns.shift(-1),
                           target_session=prices.index.to_series().shift(-1)).dropna()
    records = []
    for year in ((2026,) if peer_context else YEARS):
        test = data.loc[data.target_session.dt.year.eq(year)]
        if test.empty:
            raise ValueError(f"No test sessions for {symbol} in {year}")
        train = data.loc[data.target_session < test.index.min()]
        if len(train) < 252:
            raise ValueError(f"Insufficient training history for {symbol} in {year}")
        record = dict(symbol=symbol, year=year, train=len(train), sessions=len(test),
                      naive=float((test.actual - test.current).abs().mean()))
        if peer_context:
            record.update(peers=",".join(PEERS[symbol]), first=test.target_session.min().date(),
                          last=test.target_session.max().date())
        for name, columns in (("own", own.columns), ("context", features.columns)):
            model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
            model.fit(train[columns], train.target)
            predicted = test.current * (1 + model.predict(test[columns]))
            record[name] = float((test.actual - predicted).abs().mean())
        records.append(record)
    return records


# Vòng for lấy lần lượt từng phần tử trong ('naive', 'own') và gán vào baseline để xử lý.
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--peers", action="store_true",
                        help="Test lagged equal-weight peer returns on the 2026 holdout.")
    parser.add_argument("--gold-root", type=Path, default=Path(__file__).resolve().parents[1] / "data/gold")
    args = parser.parse_args()
    # The union retains a session when any series observed it. Keep gaps as NaN.
    # Python xét args.peers rồi chỉ tính nhánh được chọn để gán cho context.
    context = [ticker for pair in PEERS.values() for ticker in pair] if args.peers else CONTEXT
    last_year = 2026 if args.peers else max(YEARS)
    prices = pd.concat([read_close(args.gold_root, s, last_year) for s in (*STOCKS, *context)],
                       axis=1).sort_index()
    digest = hashlib.sha256(prices.to_csv(float_format="%.12g", lineterminator="\n").encode()).hexdigest()
    print(f"Input close matrix SHA-256: {digest}")
    print("Observed dates by year:", prices.groupby(prices.index.year).size().to_dict())
    results = pd.DataFrame(row for symbol in STOCKS for row in evaluate(prices, symbol, peer_context=args.peers))
    print(results.to_string(index=False, float_format=lambda v: f"{v:.5f}"))
    for baseline in ("naive", "own"):
        ratios = results.context / results[baseline]
        print(f"Context vs {baseline}: {sum(ratios < 1)}/{len(ratios)} lower MAE, median ratio {ratios.median():.5f}")


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
