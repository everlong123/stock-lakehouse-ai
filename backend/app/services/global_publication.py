"""Publish direct forecasts before the next session opens and reconcile settled outcomes."""
import logging
from datetime import timedelta

import numpy as np
import pandas as pd
from sqlalchemy import (JSON, Column, Date, DateTime, Float, Integer, MetaData, String, Table,
                        select, update)
from sqlalchemy.dialects.mysql import insert

from app.core.config import settings
from app.database.session import get_engine
from app.features.universe_snapshot import read_panel, select_inputs, refresh_sessions
from app.forecasting.sessions import TradingCalendar
from app.lakehouse.gold import GoldLayer
from app.lakehouse.exchange_timezone import session_days
from app.lakehouse.market_hours import session_bounds
from app.lakehouse.versioning import new_run_id

forecasts = Table("global_lstm_forecasts", MetaData(),
    Column("symbol", String(32), primary_key=True), Column("origin", Date, primary_key=True),
    Column("horizon", Integer, primary_key=True), Column("target", Date, nullable=False, index=True),
    Column("published_at", DateTime, nullable=False), Column("model_version", String(100), nullable=False),
    Column("inputs_manifest", String(255), nullable=False), Column("reference_close", Float, nullable=False),
    Column("values_json", JSON, nullable=False), Column("actual_close", Float),
    Column("scored_at", DateTime), Column("actual_version", String(100)))


# Đối chiếu các dự báo đến hạn với giá đóng cửa đã có cho phiên mục tiêu.
def score_due(engine, panel, versions, day, cutoff):
    settled = panel.loc[panel.close.notna()].set_index(["symbol", "session"]).close
    unverified = 0
    with engine.begin() as conn:
        pending = conn.execute(select(forecasts).where(forecasts.c.actual_close.is_(None),
                                                      forecasts.c.target <= day)).mappings().all()
        scored = 0
        for row in pending:
            actual = settled.get((row["symbol"], row["target"]))
            if actual is None:
                continue
            origin = settled.get((row["symbol"], row["origin"]))
            # A revised reference or an incomplete snapshot cannot establish that
            # realized and published prices share a scale. Leave the pair pending.
            if origin is None or not np.isclose(origin, row["reference_close"], rtol=1e-6, atol=0):
                unverified += 1
                continue
            result = conn.execute(update(forecasts).where(forecasts.c.symbol == row["symbol"],
                         forecasts.c.origin == row["origin"], forecasts.c.horizon == row["horizon"],
                         forecasts.c.actual_close.is_(None)).values(actual_close=float(actual),
                         scored_at=cutoff.tz_convert(None), actual_version=versions[row["symbol"]]))
            scored += result.rowcount
    if unverified:
        logging.getLogger(__name__).warning(
            "Global settlement deferred for %d missing or revised reference prices", unverified)
    return scored


# Đọc thông tin phiên bản mô hình đang được chọn để dự báo.
def active_version(root):
    activations = sorted((root / "activations").glob("*.active"))
    if activations:
        return activations[-1].stem.split("--", 1)[1]
    return (root / "active.txt").read_text(encoding="utf-8").strip()


# Ghi nhận phiên bản ứng viên làm mô hình dùng cho các lần dự báo tiếp theo.
def activate_version(candidate):
    # The complete pointer is in the filename. Exclusive creation also works on
    # Windows bind mounts where the container cannot replace a host-owned file.
    activations = candidate.parent / "activations"
    activations.mkdir(exist_ok=True)
    stamp = pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%S%fZ")
    (activations / f"{stamp}--{candidate.name}.active").touch(exist_ok=False)


# Điều phối lần chạy theo ngày để đối chiếu kết quả cũ và xử lý dự báo của mô hình chung.
def settle_global():
    """Independent of a trained model or a successful inference pass."""
    gold = GoldLayer()
    cutoff = pd.Timestamp.now(tz="UTC")
    day = cutoff.date()
    engine = get_engine()
    forecasts.create(engine, checkfirst=True)
    with engine.connect() as conn:
        pending = conn.execute(select(forecasts.c.symbol, forecasts.c.origin).where(
            forecasts.c.actual_close.is_(None), forecasts.c.target <= day
        )).all()
    symbols = {symbol for symbol, _ in pending if symbol in gold.versions}
    if not symbols:
        return 0
    versions = {s: gold.versions[s] for s in symbols}
    first = min(origin for s, origin in pending if s in symbols)
    panel, _ = read_panel(gold, versions, first, day, cutoff)
    return score_due(engine, panel, versions, day, cutoff)


def run_daily():
    import torch
    from app.forecasting.global_lstm import GlobalLSTM, HORIZONS, WINDOW, encode, forecast

    root = settings.model_dir_path / "_global_lstm"
    version = active_version(root)
    net = GlobalLSTM()
    net.load_state_dict(torch.load(root / version / "global_lstm.pt", map_location="cpu", weights_only=True))
    net.eval()
    torch.set_num_threads(2)
    gold = GoldLayer()
    cutoff = pd.Timestamp.now(tz="UTC")
    day = cutoff.date()
    versions, sectors = select_inputs(gold.storage, cutoff, reader=gold)
    panel, statuses = read_panel(gold, versions, day - timedelta(days=155), day, cutoff,
                                 monthly=True, use_cache=True)
    engine = get_engine()
    forecasts.create(engine, checkfirst=True)
    scored = 0 if gold.snapshot else score_due(engine, panel, versions, day, cutoff)
    key = f"_global_inputs/{new_run_id()}/manifest.json"
    groups = []
    calendars = {}
    for symbol, group in panel.groupby("symbol"):
        group = group.sort_values("session")
        observed = group.loc[group.close.notna()]
        if observed.empty:
            continue
        origin = observed.session.iloc[-1]
        window = group.loc[group.session <= origin].tail(WINDOW)
        if len(window) < WINDOW or window.close.isna().any():
            statuses[symbol]["status"] = "incomplete_window"
            continue
        market = group.market.iloc[-1]
        if market not in calendars:
            history = gold.read_version(symbol, versions[symbol])
            calendars[market] = TradingCalendar.from_history(session_days(history))
        calendar = calendars[market]
        targets = calendar.next_sessions(origin, max(HORIZONS))
        if len(targets) != max(HORIZONS):
            statuses[symbol]["status"] = "missing_calendar"
            continue
        bounds = session_bounds(symbol, targets[0])
        if not bounds or bounds[0] <= cutoff:
            statuses[symbol]["status"] = "next_session_started"
            continue
        groups.append((symbol, origin, window, targets, bounds[0]))
    rows = []
    if groups:
        # Trong biểu thức tạo closes, (_, _, window, _, _) lần lượt nhận từng phần tử của groups.
        closes = [float(window.close.iloc[-1]) for _, _, window, _, _ in groups]
        x = torch.from_numpy(np.stack([encode(window) for _, _, window, _, _ in groups]))
        outputs = forecast(net, x, closes)
        if any(not np.isfinite(values).all() for values in outputs.values()):
            raise ValueError("Non-finite multi-horizon forecast")
        published = pd.Timestamp.now(tz="UTC")
        for idx, (symbol, origin, window, targets, opens) in enumerate(groups):
            if published >= opens:
                statuses[symbol]["status"] = "next_session_started"
                continue
            statuses[symbol]["status"] = "eligible"
            for j, h in enumerate(HORIZONS):
                # Trong biểu thức tạo values, (name, result) lần lượt nhận từng phần tử của
                # outputs.items().
                values = {name: float(result[idx, j]) for name, result in outputs.items()}
                values["market"] = window.market.iloc[-1]
                values["close_to_publication_seconds"] = (published - session_bounds(symbol, origin)[1]).total_seconds()
                values["receipt_to_publication_seconds"] = (published - window.received_at.iloc[-1]).total_seconds()
                rows.append(dict(symbol=symbol, origin=origin, horizon=h, target=targets[h-1],
                                 published_at=published.tz_convert(None), model_version=version,
                                 inputs_manifest=key, reference_close=closes[idx], values_json=values))
    refreshed = {} if gold.snapshot else refresh_sessions(gold, panel, versions, sectors, cutoff, day)
    gold.storage.write_json("gold", key, {"snapshot_utc": cutoff.isoformat(), "snapshot_id": gold.snapshot, "inputs": statuses,
                            "sector_inputs": sectors, "model_version": version, "scored": scored})
    with engine.begin() as conn:
        for start in range(0, len(rows), 400):
            stmt = insert(forecasts).values(rows[start:start+400])
            conn.execute(stmt.on_duplicate_key_update(symbol=forecasts.c.symbol))
    return {"eligible": len(rows) // len(HORIZONS), "horizon_rows": len(rows), "scored": scored,
            "manifest": key, "symbols": len(statuses), "screen_sessions": refreshed}
