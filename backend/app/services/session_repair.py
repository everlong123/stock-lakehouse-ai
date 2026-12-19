"""Reconcile missing daily closes without publishing or editing predictions."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pandas as pd

from app.core.exceptions import DataSourceError, DataValidationError
from app.data_sources.base import exclude_flat_placeholders
from app.data_sources.factory import get_data_provider
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.exchange_timezone import session_days
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import market_for_symbol, session_bounds
from app.lakehouse.versioning import new_run_id
from app.pipelines.worker import rebuild_gold_job, rebuild_silver_job
from app.services.forecast_scoring import settled_bars
from app.services.publication_quality import bar_mismatches, session_bars


# Đọc Gold trong khoảng ngày được hỏi. Hai tập ngày trả về lần lượt cho biết phiên đã thấy và phiên đã có
# giá chốt tại thời điểm cutoff.
def _coverage(symbol, first, last, cutoff, layer=None):
    frame = (layer or GoldLayer()).read_window(symbol, since=first - timedelta(days=1), until=last)
    if frame.empty:
        return set(), set()
    days = set(session_days(frame).dropna())
    # Dấu := vừa lưu giờ mở và đóng vào bounds vừa cho phép kiểm tra ngay trong điều kiện. bounds[1]
    # là giờ đóng cửa.
    observed = {day for day in days if first <= day <= last
                and (bounds := session_bounds(symbol, day)) and bounds[1] <= cutoff}
    return observed, observed.intersection(settled_bars(frame, symbol, cutoff).index)


# Gom ngày đã thấy theo từng thị trường. Phép trừ hai tập hợp cho biết những ngày cần hỏi lại nguồn cho
# từng mã.
def missing_by_venue(coverage, extra_sessions=None):
    """Use evidence of a local session, including provisional bars past cutoff.

    A gap is a reason to query the feed, never proof that a trade occurred.
    Whole-venue holidays are not inferred from other countries' sessions.
    """
    markets = defaultdict(set)
    # items() lấy từng cặp khóa và giá trị của extra_sessions or {} để gán vào (market, days).
    for market, days in (extra_sessions or {}).items():
        markets[market].update(days)
    for symbol, (observed, _) in coverage.items():
        markets[market_for_symbol(symbol)].update(observed)
    # Phép trừ hai tập ngày giữ những phiên thị trường đã ghi nhận nhưng mã này còn thiếu xác nhận.
    # Chỉ mã có ít nhất một ngày như vậy mới xuất hiện trong kết quả.
    return {s: gaps for s, (_, confirmed) in coverage.items()
            if (gaps := markets[market_for_symbol(s)] - confirmed)}


# Lọc phản hồi theo mã, ngày cần bù và thời điểm nhận. Nếu một ngày có nhiều giá đóng cửa mâu thuẫn, hàm
# báo lỗi để tránh ghi nhầm.
def candidates(frame, symbol, wanted, now):
    """Keep the original receipt and price together. Never manufacture a close."""
    if frame.empty or not wanted:
        return frame.iloc[:0]
    if not frame.symbol.eq(symbol).all():
        raise DataValidationError(f"Unexpected ticker for {symbol}")
    frame = frame.reset_index(drop=True)
    frame["timestamp"] = pd.to_datetime(frame.timestamp, utc=True)
    frame = frame.loc[session_days(frame).isin(wanted)]
    if frame.empty:
        return frame
    # A flat quote without volume can be a carried-forward placeholder.
    frame = exclude_flat_placeholders(frame)
    # Yahoo may append a last-trade quote alongside its daily session bar.
    # Only prefer a unique opening stamp when both closes agree.
    days = session_days(frame)
    if days.duplicated().any():
        for day, group in frame.loc[days.duplicated(keep=False)].groupby(days):
            bounds = session_bounds(symbol, day)
            if not bounds or group.close.nunique(dropna=False) != 1:
                raise DataValidationError(f"{symbol}: conflicting closes on {day}")
            opening = group.timestamp.eq(bounds[0])
            if opening.sum() != 1:
                raise DataValidationError(f"{symbol}: ambiguous daily bar on {day}")
            frame = frame.drop(group.index[~opening])
    if frame.empty:
        return frame
    session_bars(frame, symbol, "provider")
    confirmed = settled_bars(frame, symbol, now)
    return frame.loc[frame.timestamp.isin(confirmed.timestamp)] if not confirmed.empty else frame.iloc[:0]


# Hỏi nguồn chính trước. Mỗi lần tìm được giá hợp lệ, loại ngày đó khỏi remaining để nguồn kế tiếp chỉ tra
# những ngày còn thiếu.
def fetch_missing(symbol, days, *, return_evidence=False):
    # A nonempty primary response can still be missing individual sessions.
    providers = ("yahoo_http", "ssi_vn" if market_for_symbol(symbol) == "VN" else "yfinance")
    remaining = set(days)
    batches, failures = [], []
    evidence = {}
    for name in providers:
        if not remaining:
            break
        requested = set(remaining)
        # Include a short lead-in so a successful sparse/illiquid series can
        # establish that the first requested day is inside the provider's
        # actual observation envelope.  A one-day request would otherwise
        # make the first two no-trade days look like an outage.
        start = pd.Timestamp(min(remaining), tz="UTC") - pd.Timedelta(days=7)
        end = min(pd.Timestamp(max(remaining), tz="UTC") + pd.Timedelta(days=1),
                  pd.Timestamp.now(tz="UTC"))
        try:
            frame = get_data_provider(name).get_historical_data(
                symbol, start=start.to_pydatetime(), end=end.to_pydatetime(), interval="1d")
            valid = candidates(frame, symbol, remaining, pd.Timestamp.now(tz="UTC"))
        except (DataSourceError, DataValidationError) as exc:
            failures.append(f"{name}: {exc}")
            evidence[name] = {"status": "error", "requested": sorted(requested),
                              "observed": [], "covered_no_trade": []}
            continue
        observed = set()
        if frame is not None and not frame.empty:
            raw_days = pd.Series(session_days(frame)).dropna()
            observed = set(raw_days.tolist())
        # A successful provider response is evidence about the whole returned
        # window.  Keep only target days inside the response envelope.  This
        # lets an illiquid symbol (for example PVE/PXS, which traded weekly)
        # remain published without manufacturing daily candles, while a
        # provider outage still blocks publication below.
        covered_no_trade = set()
        if observed:
            first_observed, last_observed = min(observed), max(observed)
            covered_no_trade = {
                day for day in requested
                if first_observed <= day <= last_observed and day not in observed
            }
        evidence[name] = {
            "status": "observed",
            "requested": sorted(requested),
            "observed": sorted(observed),
            "covered_no_trade": sorted(covered_no_trade),
        }
        if not valid.empty:
            batches.append(valid)
            remaining.difference_update(session_days(valid))
    result = (pd.concat(batches, ignore_index=True) if batches else pd.DataFrame()), failures
    if return_evidence:
        return (*result, evidence)
    return result


def _fetch_result(symbol, days):
    """Accept old two-item test doubles while collecting source evidence."""
    try:
        result = fetch_missing(symbol, days, return_evidence=True)
    except TypeError as exc:
        # Existing callers and tests may provide the original two-item
        # function shape.  Keep that contract while the real implementation
        # exposes the richer evidence form.
        if "return_evidence" not in str(exc):
            raise
        result = fetch_missing(symbol, days)
    if len(result) == 2:
        frame, failures = result
        return frame, failures, {}
    return result


# Nếu cả thị trường trống dữ liệu, thử tối đa hai mã đại diện. Chỉ một bản ghi thực sự từ nguồn mới xác
# nhận được ngày giao dịch.
def _probe_empty_dates(coverage, first, last, cutoff):
    """Check up to two listings before requesting a whole absent market.

    Weekdays are only candidates for a probe. A holiday or an unavailable feed
    never creates an expected close without actual data from that market.
    """
    symbols = defaultdict(list)
    for symbol in coverage:
        symbols[market_for_symbol(symbol)].append(symbol)
    extra, unknown, failures = {}, {}, {}
    # items() lấy từng cặp khóa và giá trị của symbols để gán vào (market, listings).
    for market, listings in symbols.items():
        observed = set().union(*(coverage[s][0] for s in listings))
        dates = (first + timedelta(days=i) for i in range((last - first).days + 1))
        pending = {d for d in dates if d not in observed and (market == "CRYPTO" or d.weekday() < 5)
                   and (bounds := session_bounds(listings[0], d)) and bounds[1] <= cutoff}
        if not pending:
            continue
        representatives = sorted(listings, key=lambda s: len(coverage[s][1]), reverse=True)
        for symbol in representatives[:2]:
            frame, issues = fetch_missing(symbol, pending)
            if issues:
                failures[symbol] = issues
            if not frame.empty:
                found = set(session_days(frame))
                extra.setdefault(market, set()).update(found)
                pending.difference_update(found)
            if not pending:
                break
        if pending:
            unknown[market] = sorted(pending)
    return extra, unknown, failures


# Đối chiếu giá theo từng mã trong khoảng first đến last. apply=False trả kết quả kiểm tra, apply=True ghi
# các giá tìm lại được và kiểm tra Gold sau khi dựng lại.
def repair_sessions(symbols, first: date, last: date, *, apply=False, silver_only=False, run_id=None):
    """Read the specified Gold window, then re-fetch only missing confirmed days."""
    if first > last:
        raise ValueError("Invalid date range")
    cutoff = pd.Timestamp.now(tz="UTC")
    errors, coverage = [], {}

    # Đọc hai tập ngày của một mã. Lỗi được trả kèm tên mã để một lần đọc hỏng vẫn cho phép kiểm tra các
    # mã khác.
    def inspect(symbol):
        try:
            if silver_only:
                from app.lakehouse.silver import SilverLayer
                return symbol, _coverage(symbol, first, last, cutoff, SilverLayer())
            return symbol, _coverage(symbol, first, last, cutoff)
        except Exception as exc:
            return symbol, str(exc)

    # Tạo nhóm luồng để xử lý song song. Khi rời khối with, Python chờ các tác vụ của nhóm hoàn tất.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for symbol, status in pool.map(inspect, dict.fromkeys(symbols)):
            if isinstance(status, str):
                errors.append({"symbol": symbol, "stage": "coverage", "error": status})
            else:
                coverage[symbol] = status
    extra, unknown, failures = _probe_empty_dates(coverage, first, last, cutoff)
    gaps = missing_by_venue(coverage, extra)
    run_id = run_id or new_run_id()
    result = {"run_id": run_id, "checked": len(coverage), "missing": 0,
              "repaired": {}, "available": {}, "unresolved": {}, "no_trade": {},
              "source_evidence": {}, "source_errors": failures,
              "unconfirmed_market_dates": unknown, "errors": errors}
    # items() lấy từng cặp khóa và giá trị của gaps để gán vào (symbol, days).
    result["expected"] = {s: len(confirmed) for s, (_, confirmed) in coverage.items()}
    for symbol, days in gaps.items():
        try:
            frame, failures, evidence = _fetch_result(symbol, days)
            if failures:
                result["source_errors"].setdefault(symbol, []).extend(failures)
            result["source_evidence"][symbol] = evidence
            # Python xét not frame.empty rồi chỉ tính nhánh được chọn để gán cho found.
            found = set(session_days(frame)) if not frame.empty else set()
            if found:
                result["available"][symbol] = sorted(found)
            checked_no_trade = set().union(*(
                set(item.get("covered_no_trade", []))
                for item in evidence.values()
                if item.get("status") == "observed"
            )) if evidence else set()
            no_trade = checked_no_trade - found
            if no_trade:
                result["no_trade"][symbol] = sorted(no_trade)
            # Chỉ ghi khi người gọi bật apply và nguồn đã trả giá. Ghi bản gốc vào Bronze, dựng lại
            # Silver và Gold rồi đọc Gold để kiểm chứng.
            if apply and found:
                # A confirmation can have identical OHLCV to an early quote.
                # Always propagate its new receipt through both derived layers.
                BronzeLayer().append(frame, lineage={"source": "session_repair", "run_id": run_id,
                                                     "symbol": symbol, "interval": "1d"})
                since = min(found) - timedelta(days=1)
                rebuild_silver_job(symbol, "1d", since)
                if silver_only:
                    from app.lakehouse.silver import SilverLayer
                    layer = SilverLayer()
                else:
                    rebuild_gold_job(symbol, since, run_id)
                    layer = GoldLayer()
                gold = layer.read_window(symbol, since=since, until=max(found))
                confirmed = set(settled_bars(gold, symbol).index)
                if not found <= confirmed:
                    raise ValueError(f"Unconfirmed after rebuild: {sorted(found - confirmed)}")
                stored = session_bars(gold, symbol, "gold").loc[sorted(found)]
                if bar_mismatches(stored, session_bars(frame, symbol, "provider")).any():
                    raise DataValidationError(f"{symbol}: provider/Gold mismatch after rebuild")
                result["repaired"][symbol] = sorted(found)
            unresolved = days - found - checked_no_trade
            if unresolved:
                result["unresolved"][symbol] = sorted(unresolved)
            result["expected"][symbol] = len(coverage[symbol][1] | found)
        except Exception as exc:
            errors.append({"symbol": symbol, "stage": "repair", "error": str(exc)})
    result["missing"] = sum(map(len, result["unresolved"].values()))
    return result
