"""Read published multi-horizon forecasts and their matching realized prices."""
import json

import pandas as pd
from sqlalchemy import case, func, select

from app.database.session import get_engine
from app.services.global_publication import forecasts
from app.lakehouse.storage_factory import get_storage_backend
from app.lakehouse.market_hours import session_bounds


# Lọc bản dự báo theo kỳ hạn. Chế độ kiểm chứng tính kết quả trên các phiên đã có giá thật, sau đó mới lấy
# các hàng của trang đang xem.
def screen(horizon=5, symbol=None, market=None, limit=50, verification=False, offset=0, low_risk=False):
    if horizon not in (1, 5, 10, 20):
        raise ValueError("Unsupported horizon")
    c = forecasts.c
    summary = None
    interval = None
    query = select(forecasts).where(c.horizon == horizon)
    if symbol:
        query = query.where(c.symbol == symbol.upper())
    if market:
        query = query.where(c.values_json["market"].as_string() == market)
    with get_engine().connect() as conn:
        if verification:
            count = conn.scalar(select(func.count()).select_from(query.subquery()))
            # Aggregate the same eligible rows for both methods, before pagination.
            price = c.values_json["price"].as_float()
            scored = query.where(c.actual_close > 0, c.reference_close > 0, price > 0)
            # SQL tính trung bình độ lệch tuyệt đối giữa giá thật và giá đưa vào, quy đổi thành phần trăm
            # so với giá mốc.
            def mae(prediction):
                return func.avg(100.0 * func.abs(c.actual_close - prediction) / c.reference_close)

            # Cùng một tập dự báo đã có giá thật được dùng để chấm mô hình và cách giữ nguyên giá.
            # offset và limit ở dưới chỉ cắt các hàng hiển thị.
            stats = conn.execute(scored.with_only_columns(
                func.count(), func.count(c.target.distinct()), mae(price), mae(c.reference_close)
            )).one()
            summary = {"verified": stats[0], "target_dates": stats[1],
                       "mae_pct": stats[2], "baseline_mae_pct": stats[3]}
            lower = c.values_json["p10"].as_float()
            upper = c.values_json["p90"].as_float()
            # Only valid intervals enter either numerator or denominator, before paging.
            covered = case((c.actual_close.between(lower, upper), 1), else_=0)
            valid = scored.where(lower > 0, upper >= lower)
            n, dates, hits, width = conn.execute(valid.with_only_columns(
                func.count(), func.count(c.target.distinct()), func.sum(covered),
                func.avg(100.0 * (upper - lower) / c.reference_close),
            )).one()
            interval = {"verified": n, "target_dates": dates, "hits": int(hits or 0),
                        "coverage": float(hits) / n if n else None,
                        "mean_width_pct": float(width) if n else None}
            query = query.order_by(c.target.desc(), c.symbol, c.origin.desc()).offset(offset).limit(limit)
        else:
            venue = c.values_json["market"].as_string()
            latest = select(venue.label("venue"), func.max(c.origin).label("origin")).where(
                c.horizon == horizon).group_by(venue).subquery()
            query = query.join(latest, (venue == latest.c.venue) & (c.origin == latest.c.origin))
        rows = conn.execute(query).mappings().all()
    # Trong biểu thức tạo records, r lần lượt nhận từng phần tử của rows.
    records = [{**{k: r[k] for k in ("symbol", "origin", "horizon", "target", "published_at",
                                     "reference_close", "actual_close", "model_version")}, **r["values_json"]} for r in rows]
    threshold = None
    now = pd.Timestamp.now(tz="UTC")
    if verification:
        for row in records:
            bounds = session_bounds(row["symbol"], row["target"])
            # Python xét bounds rồi chỉ tính nhánh được chọn để gán cho row['target_closed'].
            row["target_closed"] = bool(bounds[1] <= now) if bounds else None
    else:
        records = [r for r in records if (bounds := session_bounds(r["symbol"], r["target"]))
                   and bounds[1] > now and r["actual_close"] is None]
        if low_risk and records:
            threshold = float(pd.Series([r["volatility_pct"] for r in records]).median())
            # Trong biểu thức tạo records, r lần lượt nhận từng phần tử của records. Phần if giữ lại các
            # phần tử thỏa điều kiện.
            records = [r for r in records if r["volatility_pct"] <= threshold and r["return_pct"] > 0]
        records.sort(key=lambda r: (-r["p_up"], r["volatility_pct"], r["symbol"]))
        count = len(records)
        records = records[offset:offset + limit]
    return {"count": count, "rows": records, "volatility_ceiling_pct": threshold,
            "summary": summary, "interval": interval}


# Tìm bản tổng hợp Gold đã lưu cho phiên được chọn để trả các mã khớp bộ lọc.
def gold_screen(symbol=None, abnormal=False, limit=30, session=None):
    store = get_storage_backend()
    from app.lakehouse import catalog
    snapshot, _ = catalog.pin()
    listing = store.object_times if getattr(store, "backend_name", "") == "local" else store.list_objects
    keys = sorted((key for key in listing("gold", "_universe/session=")
                   if key.endswith("/manifest.json")), reverse=True)
    # Session choices come from stored snapshots, never inferred trading days.
    sessions = list(dict.fromkeys(key.split("/")[1].removeprefix("session=") for key in keys))
    for key in keys:
        if session is not None and not key.startswith(f"_universe/session={session.isoformat()}/"):
            continue
        manifest = store.read_json("gold", key)
        if session is None and snapshot and manifest.get("snapshot_id") != snapshot:
            continue
        if manifest.get("schema_version") in (2, 3, 4):
            break
    else:
        return {"rows": [], "count": 0, "sessions": sessions}
    panel = store.read_parquet("gold", manifest["features"])
    if symbol:
        panel = panel.loc[panel.symbol == symbol.upper()]
    if abnormal:
        panel = panel.loc[panel.abnormal_volume.eq(True)].sort_values("relative_volume", ascending=False)
    columns = ["symbol", "session", "market", "sector", "return_1", "market_return", "sector_return",
               "sector_count", "relative_volume", "sector_observed_at", "advance_share", "market_count",
               "relative_return", "chaikin_money_flow_20"]
    columns.extend(name for name in ("close", "volatility_20", "gold_version") if name in panel)
    return {"manifest": key, "snapshot_id": manifest.get("snapshot_id"), "snapshot_utc": manifest["snapshot_utc"], "count": len(panel),
            "sessions": sessions, "session": manifest["session"],
            "rows": json.loads(panel[columns].head(limit).to_json(orient="records", date_format="iso"))}


# Đọc tình trạng dữ liệu dùng cho phần theo dõi dự báo chung.
def quality(horizon=5, limit=10):
    table = forecasts.c
    with get_engine().connect() as conn:
        days = select(table.target).where(table.horizon == horizon, table.actual_close.is_not(None)).distinct().order_by(table.target.desc()).limit(100)
        rows = conn.execute(select(forecasts).where(table.horizon == horizon, table.actual_close.is_not(None),
                                                    table.target.in_(days.subquery().select()))).mappings().all()
    errors = {}
    for row in rows:
        price = row["values_json"].get("price")
        if not price or price <= 0 or row["actual_close"] <= 0 or row["reference_close"] <= 0:
            continue
        error = abs(row["actual_close"] - price) / row["reference_close"] * 100
        errors.setdefault(row["symbol"], {})[row["target"]] = error
    # Compare symbols only over identical target dates. One observation is not a track record.
    # Trong biểu thức tạo dates, values lần lượt nhận từng phần tử của errors.values().
    dates = {day for values in errors.values() for day in values}
    result = [{"symbol": s, "n": len(v), "mae_pct": sum(v.values()) / len(v)}
              for s, v in errors.items() if len(dates) >= 2 and v.keys() == dates]
    if len(result) < 2:
        return {"rows": [], "count": 0, "target_dates": len(dates),
                "note": f"T+{horizon} có {len(dates)} ngày đích đã chấm. Chưa đủ mã có cùng chuỗi ngày để xếp hạng."}
    return {"rows": sorted(result, key=lambda r: r["mae_pct"])[:limit], "count": len(result),
            "target_dates": len(dates)}
