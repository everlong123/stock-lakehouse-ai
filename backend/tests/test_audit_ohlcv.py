from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest

from scripts import audit_ohlcv as audit

MONDAY = date(2025, 12, 15)
FRIDAY = date(2025, 12, 19)
CUTOFF = pd.Timestamp("2025-12-19 10:00Z")


def bars(symbol, days, volume=100):
    rows = []
    for day in days:
        stamp, received = audit.session_bounds(symbol, day)
        rows.append(
            dict(
                symbol=symbol,
                timestamp=stamp,
                ingestion_time=received,
                source="yahoo_http",
                open=50,
                high=52,
                low=49,
                close=51,
                volume=volume,
            )
        )
    return pd.DataFrame(rows)


@pytest.fixture
def run(monkeypatch):
    def execute(data, members, first=FRIDAY, source=None):
        def read(layer, prefix, **kwargs):
            return data.get((layer, prefix), pd.DataFrame())

        def version(symbol, version, **kwargs):
            assert version == "pinned"
            return data[("gold", symbol)]

        monkeypatch.setattr(audit, "symbol_prefix", lambda s: s)
        monkeypatch.setattr(
            audit, "GoldLayer", lambda storage: SimpleNamespace(read_version=version)
        )
        storage = SimpleNamespace(read_prefix_window=read)
        return audit.audit(["NSC", "PVE"], members, storage, first, CUTOFF, 1, source or [])

    return execute


MEMBERS = {"NSC": ("PASS", "pinned"), "PVE": ("WARNING", "pinned")}


def data_for(days):
    return {
        (layer, symbol): bars(symbol, days)
        for symbol in MEMBERS
        for layer in ("bronze", "silver", "gold")
    }


def test_weekly_listing_is_candidate_even_when_all_layers_agree(run):
    data = data_for([FRIDAY])
    for layer in ("bronze", "silver", "gold"):
        data[layer, "NSC"] = bars("NSC", pd.date_range(MONDAY, FRIDAY).date)
    result = run(data, MEMBERS, MONDAY)
    assert result["summary"]["internal_disagreements"] == 0
    assert result["symbols"]["PVE"]["candidate_dates"] == [
        "2025-12-15",
        "2025-12-16",
        "2025-12-17",
        "2025-12-18",
    ]
    assert audit.exit_code(result) == 1


def test_whole_market_absence_is_unconfirmed(run):
    result = run(data_for([FRIDAY]), MEMBERS, MONDAY)
    assert result["summary"]["candidate_sessions"] == 0
    assert len(result["unconfirmed_market_dates"]["VN"]) == 4
    assert audit.exit_code(result) == 1


def test_full_history_distinguishes_listing_start_from_gaps(run):
    data = data_for([FRIDAY])
    for layer in ("bronze", "silver", "gold"):
        data[layer, "NSC"] = bars("NSC", pd.date_range(MONDAY, FRIDAY).date)
    result = run(data, MEMBERS, None)
    assert result["symbols"]["PVE"]["candidate_dates"] == []
    assert result["symbols"]["NSC"]["layers"]["silver"] == 5
    assert audit.exit_code(result) == 0


def test_full_source_counts_early_history_and_excludes_unsettled_session():
    dates = pd.date_range(MONDAY, FRIDAY).date
    silver = audit.session_bars(bars("NSC", [dates[1], dates[3]]), "NSC", "silver")
    check = audit.compare_source("NSC", silver, bars("NSC", dates), None, CUTOFF.normalize())
    assert check["before_storage"] == 1
    assert check["right_only"] == [str(dates[2])]
    assert check["compared"] == 2


def test_full_sample_limit_does_not_limit_counts():
    days = pd.bdate_range(end=FRIDAY, periods=50).date
    silver = audit.session_bars(bars("NSC", days), "NSC", "silver")
    check = audit.compare_source("NSC", silver, bars("NSC", days, 101), None, CUTOFF)
    assert check["differing_sessions"] == 50
    assert check["fields"] == {"volume": 50}
    assert len(check["differences"]) == 25


def test_invalid_old_source_observation_does_not_hide_comparable_history():
    raw = bars("NSC", [MONDAY, FRIDAY])
    raw.loc[0, "close"] = 53
    silver = audit.session_bars(bars("NSC", [FRIDAY]), "NSC", "silver")
    check = audit.compare_source("NSC", silver, raw, None, CUTOFF)
    assert check["invalid_dates"] == [str(MONDAY)]
    assert check["compared"] == 1
    assert check["before_storage"] == 0


def test_missing_configured_listing_and_failed_publication(run):
    result = run({("silver", "NSC"): bars("NSC", [FRIDAY])}, {"NSC": ("FAIL", "rejected")})
    assert result["missing_members"] == ["PVE"]
    assert result["summary"]["unpublished"] == 2
    assert result["symbols"]["PVE"]["layers"] == {"bronze": 0, "silver": 0}
    assert result["symbols"]["NSC"]["comparisons"]["bronze_silver"]["right_only"] == [str(FRIDAY)]
    assert audit.exit_code(result) == 1


def test_every_share_and_missing_gold_read(run):
    data = data_for([FRIDAY])
    assert audit.exit_code(run(data, MEMBERS)) == 0
    data["silver", "NSC"] = bars("NSC", [FRIDAY], 10000001)
    data["bronze", "NSC"] = bars("NSC", [FRIDAY], 10000000)
    del data["gold", "PVE"]
    result = run(data, MEMBERS)
    assert "gold" in result["symbols"]["PVE"]["errors"]
    assert result["symbols"]["NSC"]["comparisons"]["bronze_silver"]["differences"] == [
        dict(day=str(FRIDAY), field="volume", left=10000000, right=10000001)
    ]
    assert audit.exit_code(result) == 2


def test_invalid_bronze_row_is_reported_without_hiding_valid_history(run):
    data = data_for([MONDAY, FRIDAY])
    broken = data["bronze", "NSC"].copy()
    broken.loc[broken.index[0], "high"] = 48
    data["bronze", "NSC"] = broken
    result = run(data, MEMBERS, MONDAY)
    symbol = result["symbols"]["NSC"]
    assert symbol["layers"]["bronze"] == 1
    assert symbol["layers"]["silver"] == 2
    assert symbol["invalid_rows"]["bronze"]["dates"] == [str(MONDAY)]
    assert symbol["errors"]["bronze_invalid_ohlcv"]
    assert result["summary"]["invalid_symbols"] == 1
    assert result["summary"]["invalid_rows"] == 1
    assert audit.exit_code(result) == 2


def test_source_outage_is_distinct_from_a_missing_stored_bar(run, monkeypatch):
    def provider(name):
        if name == "yahoo_http":
            raise TimeoutError("offline")
        return SimpleNamespace(get_historical_data=lambda s, **kw: bars(s, [FRIDAY]))

    monkeypatch.setattr(audit, "get_data_provider", provider)
    monkeypatch.setattr(audit.time, "sleep", lambda _: None)
    data = data_for([FRIDAY])
    data["silver", "PVE"] = pd.DataFrame()
    result = run(data, MEMBERS, source=["gaps"])
    checks = result["symbols"]["PVE"]["sources"]
    assert checks["yahoo_http"]["status"] == "error"
    assert checks["ssi_vn"]["right_only"] == [str(FRIDAY)]
    assert audit.exit_code(result) == 2


def test_layer_status_separates_coverage_from_value_mismatch():
    coverage = {
        "bronze_silver": {"left_only": [], "right_only": ["2025-12-18"], "differences": []},
    }
    mismatch = {
        "bronze_silver": {"left_only": [], "right_only": [], "differences": [{"field": "close"}]},
    }
    assert audit.comparison_class(coverage) == "coverage_only"
    assert audit.comparison_class(mismatch) == "value_mismatch"
    assert audit.comparison_class({}) == "aligned"


def test_invalid_rows_are_not_counted_as_storage_read_errors():
    invalid = {
        "errors": {"bronze_invalid_ohlcv": "1 invalid OHLCV session(s)"},
        "invalid_rows": {"bronze": {"count": 1}},
    }
    unreadable = {"errors": {"bronze": "MinIO reset"}}
    assert not audit.has_read_error(invalid)
    assert audit.has_read_error(unreadable)
