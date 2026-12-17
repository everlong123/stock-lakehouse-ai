"""Train the pooled model and compare two expanding-window folds on common forecast origins."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LinearRegression
from sklearn.metrics import f1_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.forecasting.arima import ARIMAForecastModel
from app.forecasting.global_lstm import FEATURES, FLAT_PCT, HORIZONS, Samples, forecast, train
from app.forecasting.lstm import LSTMForecastModel


# Biến result giữ kết quả được chuyển về nơi gọi.
def metrics(actual, estimates, probabilities=None, bounds=None):
    diff = actual - estimates
    def direction(values):
        return (values >= -FLAT_PCT).astype(int) + (values > FLAT_PCT).astype(int)

    classes = direction(actual)
    # Python xét probabilities is None rồi chỉ tính nhánh được chọn để gán cho predicted.
    predicted = direction(estimates) if probabilities is None else probabilities.argmax(1)
    result = {"n": len(actual), "mae_pct": float(np.abs(diff).mean()),
              "rmse_pct": float(np.sqrt(np.mean(diff ** 2))),
              "macro_f1": float(f1_score(classes, predicted, labels=[0, 1, 2], average="macro", zero_division=0))}
    if probabilities is not None:
        result["brier"] = float(np.square(probabilities - np.eye(3)[classes]).sum(1).mean())
    if bounds is not None:
        result["coverage_80"] = float(((actual >= bounds[0]) & (actual <= bounds[1])).mean())
    return result


# Vòng for lấy lần lượt từng phần tử trong ((days[-80], days[-40]), (days[-40], days[-1])) và gán vào
# (start, stop) để xử lý.
def evaluate(panel_path, epochs):
    torch.set_num_threads(2)
    panel = pd.read_parquet(panel_path / "panel.parquet")
    samples = Samples(panel)
    meta = samples.meta
    days = sorted(meta.origin.unique())
    output = []
    # Matched experiments cover two liquid names per benchmark venue and two successive test blocks.
    cohort = ["FPT", "VCB", "AAPL", "MSFT"]
    for start, stop in ((days[-80], days[-40]), (days[-40], days[-1])):
        prior = meta.loc[meta.label_end < start]
        test = meta.loc[meta.origin.between(start, stop, inclusive="left") & meta.symbol.isin(cohort)]
        pooled = train(samples, prior.end.to_numpy(), epochs)
        # Trong biểu thức tạo regional, market lần lượt nhận từng phần tử của ('VN', 'US').
        regional = {market: train(samples, prior.loc[prior.market.eq(market), "end"].to_numpy(), epochs)
                    for market in ("VN", "US")}
        for symbol, group in test.groupby("symbol"):
            # Use identical eligible windows and horizon labels for every method.
            history = panel.loc[panel.symbol.eq(symbol)].sort_values("session").set_index("session")
            local = prior.loc[prior.symbol.eq(symbol)]
            x, y = samples.batch(group.end.to_numpy())
            train_x, train_y = samples.batch(local.end.to_numpy())
            base = group.close.to_numpy()
            actual = 100 * np.expm1(y[:, :, 0].numpy() / 100)
            model_predictions = {}
            for name, net in (("global", pooled), ("regional", regional[group.market.iloc[0]])):
                model_predictions[name] = forecast(net, x, base)
            linear = LinearRegression().fit(train_x[:, -1].numpy(), 100 * np.expm1(train_y[:, :, 0].numpy() / 100))
            others = {"linear": linear.predict(x[:, -1].numpy()), "random_walk": np.zeros_like(actual)}
            # The existing single-output LSTM is fitted per ticker/horizon on continuous rows.
            local_features = history[["close", *FEATURES]].fillna(0)
            lstm_returns = []
            for h in HORIZONS:
                target = history.close.shift(-h)
                mask = (history.index < start) & pd.Series(history.index, index=history.index).shift(-h).lt(start) & target.notna() & history.close.notna()
                # Cut the training segment at the last gap to avoid splicing sequences.
                good = mask.loc[:local.origin.max()]
                segment = good.ne(good.shift()).cumsum()
                valid = good[good].groupby(segment[good]).size()
                chosen = good & segment.eq(valid.idxmax())
                net = LSTMForecastModel(sequence_length=20, epochs=epochs)
                train_dates = chosen.index[chosen]
                net.fit(local_features.loc[train_dates], target.loc[train_dates])
                # Trong biểu thức tạo predicted, day lần lượt nhận từng phần tử của group.origin.
                predicted = [net.predict(local_features.loc[:day].tail(20))[-1] for day in group.origin]
                lstm_returns.append(100 * (np.array(predicted) / base - 1))
            others["local_lstm"] = np.column_stack(lstm_returns)
            series = history.close.dropna()
            fit = series.loc[series.index < start]
            arima = ARIMAForecastModel().fit(fit, fit)
            end = fit.index[-1]
            prices = []
            for day in group.origin:
                arima.extend(series.loc[(series.index > end) & (series.index <= day)].to_numpy())
                prices.append(arima.predict(20)[np.array(HORIZONS) - 1])
                end = day
            others["arima"] = 100 * (np.stack(prices) / base[:, None] - 1)
            for i, h in enumerate(HORIZONS):
                common = {"fold_start": str(start), "symbol": symbol, "horizon": h}
                # items() lấy từng cặp khóa và giá trị của model_predictions để gán vào (name, pred).
                for name, pred in model_predictions.items():
                    probabilities = np.column_stack([pred[k][:, i] for k in ("p_down", "p_flat", "p_up")])
                    bounds = [100 * (pred[k][:, i] / base - 1) for k in ("p10", "p90")]
                    output.append({**common, "model": name, **metrics(actual[:, i], pred["return_pct"][:, i], probabilities, bounds)})
                for name, pred in others.items():
                    output.append({**common, "model": name, **metrics(actual[:, i], pred[:, i])})
        pd.DataFrame(output).to_csv(panel_path / "benchmark.csv", index=False)
    model = train(samples, meta.end.to_numpy(), epochs)
    torch.save(model.state_dict(), panel_path / "global_lstm.pt")
    summary = {"samples": len(meta), "symbols": meta.symbol.nunique(), "epochs": epochs,
               "benchmark_symbols": cohort, "label_end": str(meta.label_end.max()),
               "features": list(FEATURES), "horizons": list(HORIZONS), "seed": 42}
    (panel_path / "training.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(summary, flush=True)


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel_path", type=Path)
    parser.add_argument("--epochs", type=int, default=4)
    args = parser.parse_args()
    evaluate(args.panel_path, args.epochs)
