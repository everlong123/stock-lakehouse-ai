from datetime import date, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest

from app.data_sources.yahoo_http_provider import YahooHttpProvider
from app.features import universe_snapshot
from app.services import session_repair as repair

DAY = date(2025, 12, 15)
NEXT = DAY + timedelta(days=1)
NOW = pd.Timestamp("2025-12-17", tz="UTC")


# Chuyển kết quả của pd.DataFrame về nơi gọi hàm.
def bar(symbol="NSC", day=DAY, source="yahoo_http"):
    stamp, receipt = repair.session_bounds(symbol, day)
    return pd.DataFrame([dict(symbol=symbol, timestamp=stamp, ingestion_time=receipt,
                              open=55400, close=55400, high=55400, low=55400,
                              source=source, volume=100)])


# assert yêu cầu điều kiện repair.candidates(bar().assign(volume=0), 'NSC', {DAY}, NOW).empty đúng để phép
# kiểm tra này đạt.
def test_one_price_needs_confirmed_volume():
    raw = pd.concat([bar()] * 5, ignore_index=True)
    raw["volume"] = [100, 0, None, -1, float("inf")]
    assert YahooHttpProvider._normalize_ohlc(raw).volume.tolist() == [100]
    assert repair.candidates(bar().assign(volume=0), "NSC", {DAY}, NOW).empty


# So sánh những phiên còn thiếu của từng mã với ngày có giao dịch ở cùng thị trường.
def test_venue_sessions_do_not_cross_markets_or_create_holiday_prices():
    coverage = {"NSC": ({DAY, NEXT}, {DAY}), "FPT": ({NEXT}, {NEXT}),
                "AAPL": ({DAY}, {DAY}), "MSFT": (set(), set())}
    assert repair.missing_by_venue(coverage) == {"NSC": {NEXT}, "FPT": {DAY}, "MSFT": {DAY}}


# Bài kiểm thử yêu cầu repair.missing_by_venue(coverage, extra) bằng {'NSC': {DAY}, 'FPT': {DAY}}.
def test_market_outage_requires_independent_feed_evidence(monkeypatch):
    coverage = {"NSC": (set(), set()), "FPT": (set(), set())}
    monkeypatch.setattr(repair, "fetch_missing", lambda symbol, days: (
        bar(symbol) if symbol == "FPT" else pd.DataFrame(), []))
    extra, unknown, failures = repair._probe_empty_dates(coverage, DAY, NEXT, NOW)
    assert not failures
    assert unknown == {"VN": [NEXT]}
    assert repair.missing_by_venue(coverage, extra) == {"NSC": {DAY}, "FPT": {DAY}}


# assert yêu cầu điều kiện repair.candidates(bar('SAP.DE'), 'SAP.DE', {DAY}, early).empty đúng để phép
# kiểm tra này đạt.
def test_german_cutoff_is_inclusive_and_receipt_cannot_be_in_the_future(monkeypatch):
    quote = bar("SAP.DE")
    _, cutoff = repair.session_bounds("SAP.DE", DAY)
    early = cutoff - pd.Timedelta(seconds=1)
    monkeypatch.setattr(repair, "GoldLayer", lambda: SimpleNamespace(read_window=lambda *a, **kw: quote))
    assert repair._coverage("SAP.DE", DAY, DAY, early) == (set(), set())
    assert repair._coverage("SAP.DE", DAY, DAY, cutoff) == ({DAY}, {DAY})
    quote["ingestion_time"] = early
    assert repair._coverage("SAP.DE", DAY, DAY, NOW) == ({DAY}, set())
    assert repair.candidates(quote, "SAP.DE", {DAY}, NOW).empty
    assert repair.candidates(bar("SAP.DE"), "SAP.DE", {DAY}, early).empty


# assert yêu cầu điều kiện repair.candidates(pair, 'BHP.AX', {DAY}, NOW).volume.tolist() == [100] đúng để
# phép kiểm tra này đạt.
def test_australian_daily_bar_belongs_to_local_session_and_conflicts_are_rejected():
    daily = bar("BHP.AX")
    assert daily.timestamp.iloc[0].date() == DAY - timedelta(days=1)
    late = daily.assign(timestamp=daily.timestamp + pd.Timedelta(hours=6), volume=95)
    pair = pd.concat([late, daily], ignore_index=True)
    assert repair.candidates(pair, "BHP.AX", {DAY}, NOW).volume.tolist() == [100]
    pair.loc[0, "close"] -= 1
    with pytest.raises(repair.DataValidationError, match="conflicting"):
        repair.candidates(pair, "BHP.AX", {DAY}, NOW)


# Bài kiểm thử yêu cầu repair.session_days(frame).tolist() bằng [DAY, NEXT].
def test_partial_primary_queries_ssi_for_remaining_session_only(monkeypatch):
    providers = {"yahoo_http": bar(), "ssi_vn": pd.concat(
        [bar(source="ssi_vn"), bar(day=NEXT, source="ssi_vn")], ignore_index=True)}
    monkeypatch.setattr(repair, "get_data_provider", lambda name: SimpleNamespace(
        get_historical_data=lambda *args, **kwargs: providers[name]))
    frame, errors = repair.fetch_missing("NSC", {DAY, NEXT})
    assert not errors
    assert frame.source.tolist() == ["yahoo_http", "ssi_vn"]
    assert repair.session_days(frame).tolist() == [DAY, NEXT]


def test_source_evidence_marks_sparse_provider_days_as_no_trade(monkeypatch):
    """A successful sparse feed can prove a gap is a no-trade session."""
    friday = DAY + timedelta(days=(4 - DAY.weekday()) % 7)
    later_friday = friday + timedelta(days=7)
    sparse = pd.concat([
        bar("PVE", friday, source="ssi_vn"),
        bar("PVE", later_friday, source="ssi_vn"),
    ], ignore_index=True)
    monkeypatch.setattr(repair, "get_data_provider", lambda name: SimpleNamespace(
        get_historical_data=lambda *args, **kwargs: sparse))

    frame, errors, evidence = repair.fetch_missing(
        "PVE", {friday, friday + timedelta(days=1), later_friday}, return_evidence=True
    )

    assert not errors
    assert repair.session_days(frame).tolist() == [friday, later_friday]
    assert evidence["yahoo_http"]["status"] == "observed"
    assert friday + timedelta(days=1) in evidence["yahoo_http"]["covered_no_trade"]


def test_unresolved_excludes_confirmed_no_trade(monkeypatch):
    """No-trade evidence keeps an illiquid symbol publishable."""
    stored = bar("PXS", DAY).assign(ingestion_time=lambda x: x.timestamp)
    monkeypatch.setattr(repair, "GoldLayer", lambda: SimpleNamespace(
        read_window=lambda *args, **kwargs: stored))
    monkeypatch.setattr(repair, "missing_by_venue", lambda *args, **kwargs: {"PXS": {NEXT}})
    monkeypatch.setattr(repair, "_probe_empty_dates", lambda *args, **kwargs: ({}, {}, {}))
    # The venue has DAY, so NEXT is a candidate. The provider explicitly
    # covers it as no-trade and it must not remain unresolved.
    monkeypatch.setattr(repair, "market_for_symbol", lambda symbol: "VN")
    monkeypatch.setattr(repair, "fetch_missing", lambda *args, **kwargs: (
        pd.DataFrame(), [], {"ssi_vn": {"status": "observed", "requested": [NEXT], "observed": [DAY], "covered_no_trade": [NEXT]}}
    ))
    result = repair.repair_sessions(["PXS"], DAY, NEXT)
    assert result["unresolved"] == {}
    assert result["no_trade"] == {"PXS": [NEXT]}


# Bài kiểm thử yêu cầu calls bằng ['bronze', 'silver', 'gold'].
def test_dry_run_then_confirm_identical_price_and_skip_on_rerun(monkeypatch):
    quote = bar()
    stored = quote.assign(ingestion_time=quote.timestamp)
    calls = []
    monkeypatch.setattr(repair, "GoldLayer", lambda: SimpleNamespace(read_window=lambda *a, **kw: stored))
    monkeypatch.setattr(repair, "fetch_missing", lambda *a: (quote, []))
    monkeypatch.setattr(repair, "BronzeLayer", lambda: SimpleNamespace(
        append=lambda *a, **kw: calls.append("bronze")))
    monkeypatch.setattr(repair, "rebuild_silver_job", lambda *a: calls.append("silver"))

    # Trong thân hàm có lời gọi calls.append('gold').
    def rebuild(*args):
        calls.append("gold")
        stored["ingestion_time"] = quote.ingestion_time

    monkeypatch.setattr(repair, "rebuild_gold_job", rebuild)
    assert repair.repair_sessions(["NSC"], DAY, DAY)["available"] == {"NSC": [DAY]}
    assert not calls
    assert repair.repair_sessions(["NSC"], DAY, DAY, apply=True)["repaired"] == {"NSC": [DAY]}
    assert repair.repair_sessions(["NSC"], DAY, DAY, apply=True)["missing"] == 0
    assert calls == ["bronze", "silver", "gold"]


# Bài kiểm thử yêu cầu written[DAY][1]['history_end'] bằng NEXT.
def test_refresh_rechecks_prior_sessions_and_retains_replay_inputs(monkeypatch):
    panel = pd.DataFrame({"symbol": ["NSC", "FPT", "FPT"], "market": "VN",
                          "session": [DAY, DAY, NEXT], "close": [10, 20, 21]})
    written = {}
    monkeypatch.setattr(universe_snapshot, "daily_features",
                        lambda storage, frame, day, *args: frame.loc[frame.session.eq(day)].copy())
    monkeypatch.setattr(universe_snapshot, "persist_daily",
                        lambda gold, day, daily, inputs, *a, **kw: written.update({day: (inputs, kw)}))
    counts = universe_snapshot.refresh_sessions(SimpleNamespace(storage=None), panel,
        {"NSC": "v1", "FPT": "v2"}, [], NOW, NEXT)
    assert counts == {DAY.isoformat(): 2, NEXT.isoformat(): 1}
    assert written[DAY][0]["NSC"] == {"status": "observed", "gold_version": "v1"}
    assert written[NEXT][0]["NSC"]["status"] == "no_confirmed_bar"
    assert written[DAY][1]["history_end"] == NEXT
