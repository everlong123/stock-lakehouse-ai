"""Cross-sectional Gold features from immutable price and sector snapshots."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from hashlib import sha256
from pathlib import PurePosixPath

import pandas as pd

from app.core.constants import configured_universe
from app.core.exceptions import DataValidationError
from app.features.universe_panel import bar_features, confirmed_bars, market_features, sector_features
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import market_for_symbol
from app.lakehouse.versioning import new_run_id

RECHECK_DAYS = 7


# Chọn dữ liệu nguồn theo thời điểm cutoff để có thể dựng lại bảng của một phiên trong quá khứ.
def select_inputs(storage, cutoff, *, reader=None):
    versions = dict.fromkeys(configured_universe())
    from app.lakehouse import catalog
    pinned = reader.snapshot if reader is not None and hasattr(reader, "snapshot") else catalog.pin()[0]
    if pinned:
        key, selected = catalog.resolve(
            key=pinned if os.getenv("ANCHOR_PIN_RUN") else None,
            cutoff=cutoff.tz_convert("UTC").tz_localize(None).to_pydatetime(),
        )
        if not key:
            raise ValueError("No committed inputs at cutoff")
        if reader is not None:
            reader.snapshot, reader.versions = key, selected
        versions.update(selected)
        objects = {}
    else:
        # Historical legacy manifests alone cannot prove publication. Accept only
        # explicit commit markers and legacy pointers visible by the cutoff.
        objects = storage.object_times("gold", "_committed/")
        pointers = storage.object_times("gold", "symbol=")
        for name, stamp in pointers.items():
            if name.endswith("/_published.json") and stamp <= cutoff:
                symbol = name.split("/")[0].removeprefix("symbol=")
                if symbol in versions:
                    version = storage.read_json("gold", name)["version"]
                    objects[f"_committed/{version}/{symbol}.json"] = stamp
    for key, stamp in sorted(objects.items(), key=lambda item: (item[1], item[0])):
        path = PurePosixPath(key)
        if stamp <= cutoff and path.suffix == ".json" and path.stem in versions:
            versions[path.stem] = path.parent.name
    profiles = storage.object_times("silver_fundamentals", "_sectors/")
    # Trong biểu thức tạo sectors, k lần lượt nhận từng phần tử của sorted(profiles). Phần if giữ lại các
    # phần tử thỏa điều kiện.
    sectors = [k for k in sorted(profiles) if profiles[k] <= cutoff and k.endswith(".parquet")]
    return versions, sectors


# Tính bảng chỉ số theo tháng, dùng lại tháng đã lưu khi được phép và giữ phần lịch sử cần cho các cửa sổ
# tính.
def monthly_panel(storage, bars_by_symbol, use_cache):
    """Reuse completed feature months while retaining the lookback for every venue."""
    months = sorted({day.replace(day=1) for bars in bars_by_symbol.values() for day in bars.index})
    chunks = []
    for first in months:
        stop = (pd.Timestamp(first) + pd.offsets.MonthBegin(1)).date()
        # Twenty prior observations are needed for beta, and one more for the
        # market constituents' returns. Sparse listings can have different calendars.
        start = first
        for bars in bars_by_symbol.values():
            previous = bars.index[bars.index < first]
            if len(previous):
                start = min(start, previous[max(0, len(previous) - 21)])
        blocks = {}
        digest = sha256()
        for symbol in sorted(bars_by_symbol):
            bars = bars_by_symbol[symbol].loc[start:stop - timedelta(days=1)]
            if bars.empty:
                continue
            blocks[symbol] = bars
            digest.update((symbol + "|" + str(market_for_symbol(symbol)) + "\n").encode())
            digest.update(pd.util.hash_pandas_object(bars, index=True).to_numpy().tobytes())
        key = f"_universe_months/v1/{first}/{digest.hexdigest()}.parquet"
        if use_cache and storage.exists("gold", key):
            month = storage.read_parquet("gold", key)
        else:
            # Trong biểu thức tạo features, (symbol, bars) lần lượt nhận từng phần tử của blocks.items().
            features = [bar_features(symbol, bars) for symbol, bars in blocks.items()]
            month = market_features(pd.concat(features, ignore_index=True))
            month = month.loc[month.session >= first].reset_index(drop=True)
            if use_cache:
                storage.write_parquet("gold", key, month)
        chunks.append(month)
    return pd.concat(chunks, ignore_index=True)


# Đọc dữ liệu các mã theo phiên bản đã chọn và ghép thành bảng nhiều mã.
def read_panel(gold, versions, since, session, cutoff, *, monthly=False, use_cache=False):
    # Trả về 2 giá trị theo thứ tự bars, status.
    def read(item):
        symbol, version = item
        if not version:
            return None, "no_version_at_cutoff"
        frame = gold.read_version(symbol, version, since=since - timedelta(days=1),
                                  until=session + timedelta(days=1))
        if frame.empty:
            return None, "no_history_in_window"
        try:
            bars = confirmed_bars(symbol, frame, cutoff).loc[since:session]
        except DataValidationError as exc:
            return None, str(exc)
        if session not in bars.index:
            status = "no_bar_for_session"
        elif pd.isna(bars.at[session, "close"]):
            status = "unconfirmed_session"
        else:
            status = "observed"
        return bars, status

    # Tạo nhóm luồng để xử lý song song. Khi rời khối with, Python chờ các tác vụ của nhóm hoàn tất.
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = dict(zip(versions, pool.map(read, versions.items()), strict=True))
    calendars = {}
    for symbol, (bars, _) in results.items():
        if bars is not None:
            calendars.setdefault(market_for_symbol(symbol), set()).update(bars.dropna().index)
    aligned = {}
    # items() lấy từng cặp khóa và giá trị của results để gán vào (symbol, (bars, _)).
    for symbol, (bars, _) in results.items():
        if bars is not None and not bars.empty:
            days = sorted(calendars[market_for_symbol(symbol)].union(bars.index))
            aligned[symbol] = bars.reindex(days)
    if not aligned:
        raise ValueError("No versioned histories at this cutoff")
    if monthly:
        panel = monthly_panel(gold.storage, aligned, use_cache)
    else:
        # Trong biểu thức tạo frames, (symbol, bars) lần lượt nhận từng phần tử của aligned.items().
        frames = [bar_features(symbol, bars) for symbol, bars in aligned.items()]
        panel = market_features(pd.concat(frames, ignore_index=True))
    inputs = {s: {"status": status, "gold_version": versions[s]} for s, (_, status) in results.items()}
    return panel, inputs


# Lấy các chỉ số và thông tin ngành áp dụng cho phiên đang xét.
def daily_features(storage, panel, session, sectors, cutoff):
    profiles = pd.DataFrame(columns=["symbol", "sector", "industry", "observed_at", "source"])
    if sectors:
        history = storage.read_partitions("silver_fundamentals", sectors)
        eligible = history.status.eq("classified") & history.observed_at.le(cutoff)
        # drop_duplicates loại các dòng trùng theo các cột dùng để so sánh và trả kết quả vào profiles.
        profiles = history.loc[eligible].sort_values("observed_at").drop_duplicates("symbol", keep="last")
    daily = panel.loc[panel.session.eq(session) & panel.close.notna()].copy()
    if daily.empty:
        raise ValueError("No confirmed observations for this session at the cutoff")
    return sector_features(daily, profiles)


# Tạo lại bảng lọc của các phiên bị ảnh hưởng khi có dữ liệu đến muộn. Mỗi bản có thông tin để tra lại
# nguồn.
def refresh_sessions(gold, panel, versions, sectors, cutoff, end, *, first=None, history_days=155):
    """Write new screen versions for late observations while preserving old manifests."""
    observed = panel.loc[panel.close.notna()]
    if first is None:
        first = end - timedelta(days=RECHECK_DAYS - 1)
        sessions = set(observed.groupby("market").session.max())
    else:
        sessions = set()
    sessions.update(observed.loc[observed.session.between(first, end), "session"])
    counts = {}
    for day in sorted(sessions):
        daily = daily_features(gold.storage, panel, day, sectors, cutoff)
        daily["gold_version"] = daily.symbol.map(versions)
        daily["available_at"] = cutoff
        present = set(daily.symbol)
        # Trong biểu thức tạo inputs, (s, version) lần lượt nhận từng phần tử của versions.items().
        inputs = {s: {"gold_version": version,
                      "status": "observed" if s in present else "no_confirmed_bar"}
                  for s, version in versions.items()}
        persist_daily(gold, day, daily.sort_values("symbol").reset_index(drop=True),
                      inputs, sectors, cutoff, history_days=history_days, history_end=end)
        counts[day.isoformat()] = len(daily)
    return counts


# So sánh bảng dựng lại với bảng ban đầu để phát hiện kết quả lệch khi dùng lại cùng dữ liệu.
def assert_replay_equal(original, rebuilt, covariance_rtol=0):
    # Rolling covariance can differ by a few floating-point ULPs across platforms.
    covariance = ["beta_20", "correlation_20"]
    pd.testing.assert_frame_equal(original.drop(columns=covariance), rebuilt.drop(columns=covariance),
                                  check_exact=True, check_dtype=False)
    pd.testing.assert_frame_equal(original[covariance], rebuilt[covariance], check_exact=False,
                                  check_dtype=False, rtol=covariance_rtol, atol=1e-14)


# Dựng bảng của một phiên từ dữ liệu tại mốc đã chọn hoặc từ thông tin của một lần chạy trước.
def build(session, *, as_of=None, replay=None):
    gold = GoldLayer()
    # Python xét replay rồi chỉ tính nhánh được chọn để gán cho base.
    base = gold.storage.read_json("gold", replay) if replay else None
    now = pd.Timestamp.now(tz="UTC")
    cutoff = pd.Timestamp(base["snapshot_utc"]) if base else pd.Timestamp(as_of or now)
    if cutoff.tzinfo is None or cutoff > now or session > cutoff.date() + timedelta(days=1):
        raise ValueError("Use an elapsed timezone-aware cutoff and session")
    if base:
        if base["schema_version"] not in (2, 3, 4) or base["session"] != session.isoformat():
            raise ValueError("Replay requires a supported schema and matching session")
        # Trong biểu thức tạo versions, (s, m) lần lượt nhận từng phần tử của base['inputs'].items().
        versions = {s: m["gold_version"] for s, m in base["inputs"].items()}
        sectors = base["sector_inputs"]
    else:
        versions, sectors = select_inputs(gold.storage, cutoff, reader=gold)
    from datetime import date
    # Python xét base and 'history_end' in base rồi chỉ tính nhánh được chọn để gán cho end.
    end = date.fromisoformat(base["history_end"]) if base and "history_end" in base else session
    days = base.get("history_days", 120) if base else 120
    panel, inputs = read_panel(gold, versions, end - timedelta(days=days), end, cutoff,
                               monthly=not base or base["schema_version"] >= 4, use_cache=not base)
    daily = daily_features(gold.storage, panel, session, sectors, cutoff)
    daily["gold_version"] = daily.symbol.map(versions)
    daily["available_at"] = cutoff
    daily = daily.sort_values("symbol").reset_index(drop=True)
    if base:
        original = gold.storage.read_parquet("gold", base["features"])
        if "received_at" not in original and base["schema_version"] == 2:
            daily = daily.drop(columns="received_at")
        assert_replay_equal(original, daily, covariance_rtol=2e-15 if base["schema_version"] >= 4 else 0)
        if base.get("daily_status_summary") or (base.get("history_end") and end != session):
            present = set(daily.symbol)
            # items() lấy từng cặp khóa và giá trị của inputs để gán vào (symbol, record).
            for symbol, record in inputs.items():
                record["status"] = "observed" if symbol in present else "no_confirmed_bar"
        if inputs != base["inputs"]:
            raise ValueError("Replayed input statuses differ")
        return replay, base
    return persist_daily(gold, session, daily, inputs, sectors, cutoff)


# Lưu bảng chỉ số của phiên cùng thông tin phiên bản nguồn để có thể dựng lại.
def persist_daily(gold, session, daily, inputs, sectors, cutoff, history_days=120, history_end=None):
    version = new_run_id()
    prefix = f"_universe/session={session}/{version}"
    key = prefix + "/features.parquet"
    gold.storage.write_parquet("gold", key, daily)
    manifest = {"schema_version": 4, "snapshot_id": getattr(gold, "snapshot", None), "version": version, "session": session.isoformat(),
                "daily_status_summary": history_end is not None,
                "history_days": history_days, "history_end": (history_end or session).isoformat(),
                "snapshot_utc": cutoff.isoformat(), "published_at": pd.Timestamp.now(tz="UTC").isoformat(),
                "sector_inputs": sectors, "features": key, "rows": len(daily), "inputs": inputs}
    gold.storage.write_json("gold", prefix + "/manifest.json", manifest)
    return prefix + "/manifest.json", manifest
