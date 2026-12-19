"""Read-only audit of settled OHLCV for the configured universe and current publication.

Run from backend with python scripts/audit_ohlcv.py --full --source all --output audit.json.
Use --source all, --source gaps or --source NSC SGT to re-query providers.
"""

import argparse
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import sqlalchemy as sa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.constants import configured_universe
from app.core.exceptions import DataValidationError
from app.data_sources.factory import get_data_provider
from app.lakehouse import catalog, contracts
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse.exchange_timezone import session_days
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import market_for_symbol, session_bounds
from app.lakehouse.session import canonicalize_daily_sessions
from app.lakehouse.storage_factory import get_storage_backend
from app.services.forecast_scoring import eligible_daily_bars
from app.services.publication_quality import bar_mismatches, session_bars
from app.services.session_repair import candidates, missing_by_venue


def snapshot():
    m, b = catalog.members, catalog.batches
    with catalog.database().connect() as conn:
        head = catalog.current(conn)
        if not head:
            raise RuntimeError("No committed snapshot")
        summary = conn.execute(sa.select(b.c.summary).where(b.c.id == head)).scalar_one()
        members = {
            row.symbol: (row.decision, row.version)
            for row in conn.execute(
                sa.select(m.c.symbol, m.c.decision, m.c.version).where(m.c.snapshot == head)
            )
        }
    return head, pd.Timestamp(summary["freeze"]["cutoff"]), members


def dates(days):
    return [day.isoformat() for day in sorted(days) if pd.notna(day)]


def invalid_ohlcv_mask(frame):
    """Return row-level OHLCV defects without changing the source frame.

    Bronze is intentionally immutable.  The audit therefore has to be able
    to inspect the valid portion of a Bronze partition while still reporting
    the rejected rows that caused it.  Calling ``session_bars`` directly on
    Bronze would raise on the first bad row and make the layer-count report
    look as if the whole symbol were unreadable.
    """
    required = ["open", "high", "low", "close", "volume"]
    if frame.empty or any(column not in frame for column in required):
        return pd.Series(False, index=frame.index, dtype=bool)
    values = frame[required].apply(pd.to_numeric, errors="coerce")
    invalid = (
        ~np.isfinite(values.to_numpy(dtype=float)).all(axis=1)
        | (values[required[:4]] <= 0).any(axis=1).to_numpy()
        | (values.volume < 0).to_numpy()
        | (values.high < values[["open", "close"]].max(axis=1)).to_numpy()
        | (values.low > values[["open", "close"]].min(axis=1)).to_numpy()
    )
    if "timestamp" in frame:
        invalid |= pd.to_datetime(frame["timestamp"], utc=True, errors="coerce").isna().to_numpy()
    return pd.Series(invalid, index=frame.index)


def compare(left, right, *, sample_limit=None):
    common = left.index.intersection(right.index)
    x, y = left.loc[common], right.loc[common]
    differences = []
    counts = {}
    if len(common):
        mask = bar_mismatches(x, y)
        counts = {field: int(n) for field, n in zip(x.columns, mask.sum(axis=0)) if n}
        for i, j in zip(*mask.nonzero()):
            if sample_limit is not None and len(differences) >= sample_limit:
                break
            differences.append(
                dict(
                    day=str(common[i]),
                    field=x.columns[j],
                    left=x.iat[i, j].item(),
                    right=y.iat[i, j].item(),
                )
            )
    return dict(
        compared=len(common),
        fields=counts,
        differing_sessions=int(mask.any(axis=1).sum()) if len(common) else 0,
        left_only=dates(left.index.difference(right.index)),
        right_only=dates(right.index.difference(left.index)),
        differences=differences,
    )


def read_layer(storage, gold, layer, symbol, version, first, cutoff):
    # A local session can be stamped on the previous UTC day.
    since = first - timedelta(days=1) if first else None
    if layer == "gold":
        raw = gold.read_version(symbol, version, since=since)
    else:
        raw = storage.read_prefix_window(layer, symbol_prefix(symbol), since=since)
    if raw.empty:
        return pd.DataFrame()
    if "symbol" not in raw or not raw.symbol.eq(symbol).all():
        raise DataValidationError(f"Unexpected ticker in {layer}")
    invalid_dates = []
    if layer == "bronze":
        invalid = invalid_ohlcv_mask(raw)
        if invalid.any():
            invalid_dates = dates(set(session_days(raw)[invalid]))
            # Keep Bronze immutable and continue with the valid observations.
            # The rejected dates are attached to the returned frame and are
            # promoted to a visible audit error by ``inspect_symbol``.
            raw = raw.loc[~invalid].copy()
        if raw.empty:
            result = pd.DataFrame()
            result.attrs["invalid_dates"] = invalid_dates
            return result
        eligible = eligible_daily_bars(raw, symbol, cutoff)
        if eligible.empty:
            result = pd.DataFrame()
            result.attrs["invalid_dates"] = invalid_dates
            return result
        raw, _ = canonicalize_daily_sessions(eligible)
    if layer != "gold":
        raw = contracts.confirmed(raw, symbol, cutoff)
    bars = session_bars(raw, symbol, layer)
    result = bars.loc[first : cutoff.date()]
    result.attrs["invalid_dates"] = invalid_dates
    return result


def inspect_symbol(symbol, member, storage, gold, first, cutoff):
    decision, version = member or ("ABSENT", None)
    published = decision in ("PASS", "WARNING") and bool(version)
    row = dict(
        market=market_for_symbol(symbol),
        decision=decision,
        published=published,
        version=version,
        layers={},
        errors={},
        comparisons={},
        sources={},
    )
    frames = {}
    for layer in ("bronze", "silver", "gold"):
        if layer == "gold" and not published:
            continue
        try:
            bars = read_layer(storage, gold, layer, symbol, version, first, cutoff)
            row["layers"][layer] = len(bars)
            frames[layer] = bars
            if bars.attrs.get("invalid_dates"):
                row.setdefault("invalid_rows", {})[layer] = {
                    "count": len(bars.attrs["invalid_dates"]),
                    "dates": bars.attrs["invalid_dates"],
                    "reason": "invalid_ohlcv",
                }
                row["errors"][f"{layer}_invalid_ohlcv"] = (
                    f"{len(bars.attrs['invalid_dates'])} invalid OHLCV session(s)"
                )
        except Exception as exc:
            # Keep checking the other layers and the other symbols on an I/O failure.
            row["errors"][layer] = type(exc).__name__ + ": " + str(exc)[:200]
    for left, right in (("bronze", "silver"), ("silver", "gold")):
        if left in frames and right in frames:
            row["comparisons"][left + "_" + right] = compare(frames[left], frames[right])
    silver = frames.get("silver", pd.DataFrame())
    row["silver_dates"] = dates(silver.index)
    observed = set().union(*(frame.index for frame in frames.values()))
    return row, observed, silver


def compare_source(symbol, silver, raw, first, cutoff):
    # Some venues have had exceptional weekend sessions. Actual source dates
    # are evidence even when the weekday-based market probe ignores them.
    days = set(session_days(raw).dropna()) if not raw.empty else set()
    due = {
        day
        for day in days
        if (first is None or day >= first)
        and day <= cutoff.date()
        and (
            day < cutoff.date() or ((bounds := session_bounds(symbol, day)) and bounds[1] <= cutoff)
        )
    }
    rejected = []
    if due:
        p = raw[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
        invalid = (
            ~np.isfinite(p).all(axis=1)
            | (p.iloc[:, :4] <= 0).any(axis=1)
            | (p.volume < 0)
            | (p.high < p[["open", "close"]].max(axis=1))
            | (p.low > p[["open", "close"]].min(axis=1))
        )
        rejected = dates(set(session_days(raw)[invalid]) & due)
        raw = raw.loc[~invalid]
    valid = candidates(raw, symbol, due, pd.Timestamp.now(tz="UTC"))
    if valid.empty:
        return {"status": "no_valid_bars", "invalid_dates": rejected}
    bars = session_bars(valid, symbol, "provider")
    earlier = bars.iloc[:0]
    if first is None and not silver.empty:
        earlier = bars.loc[bars.index < silver.index[0]]
        bars = bars.iloc[len(earlier) :]
    return dict(
        status="observed",
        invalid_dates=rejected,
        first=str(valid.timestamp.min()),
        before_storage=len(earlier),
        **compare(silver, bars, sample_limit=25 if first is None else None),
    )


def check_sources(symbol, silver, first, cutoff):
    # A new receipt is necessarily later than the freeze. Only compare sessions
    # already closed at freeze, using today's provider view of those sessions.
    results = {}
    providers = ["yahoo_http"]
    if market_for_symbol(symbol) == "VN":
        providers.append("ssi_vn")
    for name in providers:
        time.sleep(0.5)
        try:
            now = pd.Timestamp.now(tz="UTC")
            start = pd.Timestamp(first - timedelta(days=1) if first else date(1900, 1, 1), tz="UTC")
            end = min(now, pd.Timestamp(cutoff.date(), tz="UTC") + pd.Timedelta(days=1))
            raw = get_data_provider(name).get_historical_data(
                symbol, start=start.to_pydatetime(), end=end.to_pydatetime(), interval="1d"
            )
            results[name] = compare_source(symbol, silver, raw, first, cutoff)
        except Exception as exc:
            results[name] = dict(status="error", error=type(exc).__name__ + ": " + str(exc)[:200])
    return results


def differs(comparison):
    return any(comparison[key] for key in ("left_only", "right_only", "differences"))


def comparison_class(comparisons):
    """Classify layer differences without hiding their underlying evidence."""
    has_values = any(c.get("differences") for c in comparisons.values())
    has_coverage = any(c.get("left_only") or c.get("right_only") for c in comparisons.values())
    if has_values:
        return "value_mismatch"
    if has_coverage:
        return "coverage_only"
    return "aligned"


def has_read_error(row):
    """Return whether a layer could not be read for this symbol.

    Invalid OHLCV rows are recorded in ``errors`` as well so the process exits
    non-zero and the publication gate can see them.  They are a data-quality
    finding, though, and must not be counted as a storage/read failure.
    """
    return any(
        key in row.get("errors", {})
        for key in ("bronze", "silver", "gold", "calendar")
    )


def audit(configured, members, storage, first, cutoff, workers, source):
    symbols = sorted(set(configured).union(members))
    gold = GoldLayer(storage)
    rows, coverage, samples, seen, representatives = {}, {}, {}, {}, {}

    def inspect(symbol):
        return inspect_symbol(symbol, members.get(symbol), storage, gold, first, cutoff)

    with ThreadPoolExecutor(workers) as pool:
        for symbol, (row, observed, silver) in zip(symbols, pool.map(inspect, symbols)):
            rows[symbol] = row
            market = row["market"]
            if not market or not session_bounds(symbol, first or cutoff.date()):
                row["errors"]["calendar"] = "Unsupported market"
                continue
            if market not in seen:
                representatives[market] = symbol
                seen[market] = set()
            seen[market].update(observed)
            coverage[symbol] = (observed, set(silver.index))
            if source and "silver" not in row["errors"]:
                samples[symbol] = silver
            if len(rows) % 100 == 0:
                print(f"{len(rows)}/{len(symbols)}", file=sys.stderr, flush=True)

    due = {
        m: contracts.sessions_due(
            representatives[m], first or min(days, default=cutoff.date()), cutoff
        )
        for m, days in seen.items()
    }
    gaps = missing_by_venue(coverage)
    if first is None:
        # A later listing or a shorter import is not evidence of missed trades.
        for symbol, days in list(gaps.items()):
            observed = coverage[symbol][0]
            if observed:
                start = min(observed)
                days.difference_update({day for day in days if day < start})
            if not days:
                del gaps[symbol]
    unknown = {m: dates(days - seen[m]) for m, days in due.items() if days - seen[m]}
    for symbol, row in rows.items():
        row["candidate_dates"] = dates(gaps.get(symbol, set()))
        # Keep storage failures, invalid rows and cross-layer differences
        # separate.  Invalid rows also populate ``errors`` to fail the audit,
        # so checking ``errors`` first would mislabel them as read failures.
        row["layer_status"] = (
            "read_error"
            if has_read_error(row)
            else "invalid_ohlcv"
            if row.get("invalid_rows")
            else comparison_class(row["comparisons"])
        )
        market = row["market"]
        if symbol in samples and (
            symbol in source
            or source == ["all"]
            or (source == ["gaps"] and (symbol in gaps or market in unknown))
        ):
            row["sources"] = check_sources(symbol, samples[symbol], first, cutoff)

    checks = [c for row in rows.values() for c in row["sources"].values()]
    summary = dict(
        configured=len(configured),
        audited=len(rows),
        decisions=dict(Counter(r["decision"] for r in rows.values())),
        unpublished=sum(not r["published"] for r in rows.values()),
        layer_bars={
            layer: sum(r["layers"].get(layer, 0) for r in rows.values())
            for layer in ("bronze", "silver", "gold")
        },
        errors=sum(bool(r["errors"]) for r in rows.values()),
        invalid_symbols=sum(bool(r.get("invalid_rows")) for r in rows.values()),
        invalid_rows=sum(
            item["count"]
            for row in rows.values()
            for item in row.get("invalid_rows", {}).values()
        ),
        empty_layers=sum(0 in r["layers"].values() for r in rows.values()),
        internal_disagreements=sum(
            any(map(differs, r["comparisons"].values())) for r in rows.values()
        ),
        coverage_only_symbols=sum(
            r.get("layer_status") == "coverage_only" for r in rows.values()
        ),
        value_mismatch_symbols=sum(
            r.get("layer_status") == "value_mismatch" for r in rows.values()
        ),
        unreadable_symbols=sum(r.get("layer_status") == "read_error" for r in rows.values()),
        candidate_symbols=len(gaps),
        candidate_sessions=sum(map(len, gaps.values())),
        source_checks=len(checks),
        invalid_source_sessions=sum(len(c.get("invalid_dates", [])) for c in checks),
        earlier_history_symbols=sum(
            any(c.get("before_storage") for c in row["sources"].values()) for row in rows.values()
        ),
        source_unverified=sum(c["status"] != "observed" for c in checks),
        source_disagreements=sum(c["status"] == "observed" and differs(c) for c in checks),
    )
    return dict(
        summary=summary,
        missing_members=sorted(set(configured) - members.keys()),
        extra_members=sorted(members.keys() - set(configured)),
        unconfirmed_market_dates=unknown,
        symbols=rows,
    )


def exit_code(report):
    stats = report["summary"]
    if not stats["audited"] or stats["errors"] or stats["source_unverified"]:
        return 2
    return int(
        bool(
            report["extra_members"]
            or report["unconfirmed_market_dates"]
            or any(
                stats[k]
                for k in (
                    "unpublished",
                    "empty_layers",
                    "internal_disagreements",
                    "candidate_sessions",
                    "source_disagreements",
                    "invalid_source_sessions",
                    "earlier_history_symbols",
                )
            )
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    window = parser.add_mutually_exclusive_group()
    window.add_argument(
        "--full", action="store_true", help="All stored partitions and earlier provider history"
    )
    window.add_argument(
        "--days", type=int, default=31, help="Calendar days ending at snapshot cutoff"
    )
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=5)
    parser.add_argument("--source", nargs="+", default=[], help="all, gaps, or specific symbols")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.days < 1:
        parser.error("Specify a positive number of days")
    configured = configured_universe()
    head, cutoff, members = snapshot()
    if (
        args.source not in (["all"], ["gaps"])
        and set(args.source) - set(configured) - members.keys()
    ):
        parser.error("Unknown symbol in --source")
    first = None if args.full else cutoff.date() - timedelta(days=args.days - 1)
    report = audit(
        configured, members, get_storage_backend(), first, cutoff, args.workers, args.source
    )
    report.update(
        snapshot=head,
        cutoff=cutoff.isoformat(),
        first=str(first) if first else None,
        full_history=args.full,
        source_request=args.source,
        finished_at=pd.Timestamp.now(tz="UTC").isoformat(),
    )
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report["summary"]))
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
