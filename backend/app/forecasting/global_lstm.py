"""Direct multi-horizon forecasts in log-return units; each sequence belongs to one listing."""
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F  # noqa: N812

HORIZONS = (1, 5, 10, 20)
WINDOW = 20
FEATURES = ("return_1", "return_5", "return_10", "return_20", "gap", "drawdown_20",
            "distance_high_20", "distance_low_20", "relative_volume", "range_pct", "atr_14_pct",
            "volatility_20", "chaikin_money_flow_20", "market_return", "advance_share",
            "decline_share", "relative_return", "beta_20", "correlation_20")
FLAT_PCT = 0.5


# Đổi các cột đặc trưng thành mảng số và ghép thêm mặt nạ đánh dấu ô có dữ liệu. Nhờ mặt nạ, mô hình nhận
# biết được ô trống đã điền số 0.
def encode(frame):
    values = frame.loc[:, FEATURES].to_numpy(dtype=np.float32, copy=True)
    mask = np.isfinite(values)
    # Fixed units work for every venue and require no fitted full-history statistics.
    for idx, name in enumerate(FEATURES):
        if name not in {"relative_volume", "advance_share", "decline_share", "beta_20",
                        "correlation_20", "chaikin_money_flow_20"}:
            values[:, idx] *= 100
    return np.concatenate((np.where(mask, np.clip(values, -20, 20), 0), mask), axis=1).astype("float32")


# Mạng LSTM đọc chuỗi phiên của một mã và tạo đầu ra cho các kỳ hạn 1, 5, 10 và 20 phiên.
class GlobalLSTM(nn.Module):
    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.encoder, self.head.
    def __init__(self):
        super().__init__()
        self.encoder = nn.LSTM(2 * len(FEATURES), 32, batch_first=True)
        self.head = nn.Linear(32, len(HORIZONS) * 10)

    # Chạy chuỗi qua LSTM rồi lấy trạng thái cuối. reshape tách các đầu ra theo kỳ hạn để tính giá trị
    # giữa và hai biên dự báo.
    def forward(self, x):
        _, (hidden, _) = self.encoder(x)
        z = self.head(hidden[-1]).reshape(-1, len(HORIZONS), 10)
        median = z[..., 5]
        quantiles = torch.stack((median - F.softplus(z[..., 6]), median,
                                 median + F.softplus(z[..., 7])), dim=-1)
        return (z[..., 0], z[..., 1:4], F.softplus(z[..., 4]), quantiles,
                -F.softplus(z[..., 8]), F.softplus(z[..., 9]))


# Gộp sai số mức thay đổi, hướng đi, biến động và các biên giá thành một số dùng để điều chỉnh trọng số
# mạng.
def loss(outputs, y, *, balanced=False):
    mean, logits, vol, quantiles, low, high = outputs
    ret, realized_vol, adverse, favorable = y.unbind(dim=-1)
    directions = (ret >= 100 * np.log1p(-FLAT_PCT / 100)).long() + (ret > 100 * np.log1p(FLAT_PCT / 100)).long()
    delta = ret.unsqueeze(-1) - quantiles
    q = delta.new_tensor([0.1, 0.5, 0.9])
    # Cumulative returns and excursions grow with horizon. Daily RMS volatility does not.
    weights = ret.new_tensor(HORIZONS).rsqrt() if balanced else ret.new_ones(len(HORIZONS))
    weights = weights / weights.mean()
    path = (F.smooth_l1_loss(mean, ret, reduction="none")
            + F.smooth_l1_loss(low, adverse, reduction="none")
            + F.smooth_l1_loss(high, favorable, reduction="none")
            + torch.maximum(q * delta, (q - 1) * delta).mean(dim=-1))
    return ((path * weights).mean() + F.cross_entropy(logits.flatten(0, 1), directions.flatten())
            + F.smooth_l1_loss(vol, realized_vol))


# Tính kết quả thực tế trong những phiên tiếp theo để làm đáp án huấn luyện. Mỗi kỳ hạn chỉ dùng được khi
# đủ giá trong cả đoạn.
def targets(group):
    """All labels require every intervening confirmed bar up to their horizon."""
    close = group.close
    returns = np.log(close / close.shift())
    labels = []
    for h in HORIZONS:
        path = pd.concat([returns.shift(-i) for i in range(1, h + 1)], axis=1)
        valid = path.notna().all(axis=1)
        future_low = group.low.rolling(h).min().shift(-h)
        future_high = group.high.rolling(h).max().shift(-h)
        labels.append(pd.DataFrame({
            "return": np.log(close.shift(-h) / close) * 100,
            "volatility": np.sqrt(path.pow(2).mean(axis=1)) * 100,
            "adverse": (np.log(future_low / close) * 100).clip(upper=0),
            "favorable": (np.log(future_high / close) * 100).clip(lower=0),
        }).where(valid, axis=0).to_numpy(dtype=np.float32))
    return np.stack(labels, axis=1)


# Giữ đặc trưng, đáp án và vị trí của các cửa sổ đủ dữ liệu để huấn luyện theo từng nhóm mẫu.
class Samples:
    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.x, self.y, self.meta.
    def __init__(self, panel):
        features, labels, metadata, origins = [], [], [], []
        if panel.empty or panel.duplicated(["symbol", "session"]).any():
            raise ValueError("Expected a nonempty panel with unique symbol/session keys")
        offset = 0
        for symbol, group in panel.groupby("symbol", sort=True):
            group = group.sort_values("session").reset_index(drop=True)
            y = targets(group)
            # Score each horizon on its own outcomes. A later trading halt must not
            # retroactively disqualify an otherwise observable one-day forecast.
            usable = group.close.rolling(WINDOW).count().eq(WINDOW)
            eligible = np.flatnonzero(usable)
            origins.append(pd.DataFrame({"symbol": symbol, "market": group.market.iloc[0],
                "end": eligible + offset, "origin": group.session.to_numpy()[eligible],
                "close": group.close.to_numpy()[eligible]}))
            valid = usable & np.isfinite(y).all(axis=(1, 2))
            ends = np.flatnonzero(valid)
            features.append(encode(group))
            labels.append(y)
            metadata.append(pd.DataFrame({"symbol": symbol, "market": group.market.iloc[0],
                "end": ends + offset, "origin": group.session.to_numpy()[ends],
                "label_end": group.session.to_numpy()[ends + max(HORIZONS)],
                "close": group.close.to_numpy()[ends]}))
            offset += len(group)
        self.x = torch.from_numpy(np.concatenate(features))
        self.y = torch.from_numpy(np.concatenate(labels))
        self.meta = pd.concat(metadata, ignore_index=True)
        self.origins = pd.concat(origins, ignore_index=True)

    # Mỗi vị trí trong ends là phiên cuối của một mẫu. Tạo dãy chỉ số lùi 20 phiên để lấy chuỗi đầu vào và
    # đáp án tương ứng.
    def batch(self, ends):
        rows = torch.as_tensor(ends, dtype=torch.long)
        return self.x[rows[:, None] + torch.arange(1 - WINDOW, 1)], self.y[rows]


# Xáo thứ tự các mẫu rồi huấn luyện theo nhóm nhỏ. backward tính đạo hàm của sai số, step dùng đạo hàm để
# cập nhật trọng số.
def train(samples, ends, epochs=4, seed=42, *, balanced=False, validation=None, patience=2):
    if not len(ends) or epochs < 1:
        raise ValueError("No complete training windows")
    if validation is not None and (not len(validation) or patience < 1):
        raise ValueError("Expected validation windows and positive patience")
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = GlobalLSTM()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
    best, best_state = float("inf"), None
    model.history = []
    model.best_epoch = 0
    remaining = np.array([], dtype=np.int64)
    for epoch in range(epochs):
        if not balanced or not len(remaining):
            remaining = rng.permutation(ends)
        order, remaining = remaining[:60000], remaining[60000:]
        model.train()
        for batch in np.array_split(order, int(np.ceil(len(order) / 256))):
            x, y = samples.batch(batch)
            optimizer.zero_grad()
            objective = loss(model(x), y, balanced=balanced)
            objective.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2, error_if_nonfinite=True)
            optimizer.step()
        if validation is None:
            model.best_epoch = epoch + 1
        if validation is not None:
            model.eval()
            with torch.inference_mode():
                total = 0.0
                for i in range(0, len(validation), 512):
                    x, y = samples.batch(validation[i:i + 512])
                    total += float(loss(model(x), y, balanced=balanced)) * len(x)
            score = total / len(validation)
            if not np.isfinite(score):
                raise ValueError("Nonfinite validation loss")
            model.history.append(score)
            if score < best:
                best, model.best_epoch = score, epoch + 1
                best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
            elif epoch + 1 - model.best_epoch >= patience:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    return model.eval()


# Chuyển đầu ra mạng thành tỷ lệ, xác suất và giá dự báo theo giá đóng cửa dùng làm mốc.
@torch.inference_mode()
def forecast(model, x, closes):
    mean, logits, vol, q, adverse, favorable = model(x)
    probs = logits.softmax(dim=-1).numpy()
    def pct(a):
        return 100 * np.expm1(a.numpy() / 100)
    ret = pct(mean)
    base = np.asarray(closes).reshape(-1, 1)
    return {"return_pct": ret, "price": base * (1 + ret / 100), "p_down": probs[..., 0],
            "p_flat": probs[..., 1], "p_up": probs[..., 2], "volatility_pct": vol.numpy(),
            "p10": base * np.exp(q[..., 0].numpy() / 100), "p50": base * np.exp(q[..., 1].numpy() / 100),
            "p90": base * np.exp(q[..., 2].numpy() / 100), "adverse_pct": pct(adverse),
            "favorable_pct": pct(favorable)}
