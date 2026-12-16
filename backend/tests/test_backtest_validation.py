"""The backtest request schema must refuse every unusable parameter set.

WHY THESE CASES EXIST
---------------------
The user reported that changing ANY parameter on the backtest page
produced HTTP 422 with no indication of which field was wrong. The
rules now live in ONE place - ``app/backtesting/strategy_catalog.py`` -
and both the schema and the UI read them from there, so the two cannot
drift apart.

These tests pin the behaviour that matters:

* A value the form can produce is either accepted or refused WITH A
  MESSAGE THAT NAMES THE PROBLEM.
* A combination that is legal field-by-field but meaningless (a "short"
  window that is not shorter than the "long" one) is refused, because
  running it produces a plausible number describing the wrong rule.
* A parameter of ANOTHER strategy can never make the request invalid.
  This is the half of the defect that made the page unusable: a stale
  RSI threshold left in the form refused an MA Crossover run.

WHY THE SCHEMA RAISES A DOMAIN ERROR, NOT A PYDANTIC ONE
---------------------------------------------------------
The rules are no longer declared field-by-field on the pydantic model,
because a field-level bound is enforced for EVERY strategy. They are
checked in a model validator through the catalog, which raises
``DataValidationError`` (HTTP 422) with a message naming the field.

The HTTP status is unchanged - 422 either way - but the BODY is now the
project's standard envelope (``{"success": false, "message": ...}``)
instead of FastAPI's ``{"detail": [...]}``. The frontend parses both
(see ``frontend/src/api/client.ts``), so a reader sees the same plain
language either way.

Run:
    cd backend && .venv/Scripts/python.exe -m pytest tests/test_backtest_validation.py -q
"""

# Thử biên tham số, quy tắc giữa các trường và dữ liệu thừa khi đổi chiến lược.
from __future__ import annotations

import pytest
from datetime import datetime
from pydantic import ValidationError

from app.backtesting.engine import _validate_parameters
from app.backtesting.strategy_catalog import collect_parameters, validate_parameters
from app.core.exceptions import DataValidationError
from app.schemas.backtesting import BacktestRequest, WalkForwardRequest

BASE = {"symbol": "AAPL", "strategy": "ma_crossover"}


# Bài kiểm thử yêu cầu timed.end_date bằng datetime(2024, 12, 31).
@pytest.mark.parametrize("request_type", [BacktestRequest, WalkForwardRequest])
def test_end_date_includes_final_session_but_preserves_explicit_cutoff(request_type):
    daily = request_type(**BASE, end_date="2024-12-31")
    assert daily.end_date == datetime(2024, 12, 31, 23, 59, 59, 999999)
    timed = request_type(**BASE, end_date="2024-12-31T00:00:00")
    assert timed.end_date == datetime(2024, 12, 31)


# Duyệt excinfo.value.errors(), lần lượt đặt mỗi phần tử vào d để tạo kết quả.
def _errors(payload: dict) -> list[str]:
    """The refusal messages of a request that cannot be accepted.

    Two refusal mechanisms coexist, and both end as HTTP 422:

    * The NON-strategy fields (capital, fee, slippage) keep their bounds
      on the pydantic model, so FastAPI refuses them with a
      ``ValidationError``.
    * The STRATEGY parameters are checked in the model validator through
      the catalog, which raises ``DataValidationError`` with a message
      that names the field and the rule.

    The helper accepts both so a test can assert on the message without
    caring which mechanism produced it.
    """
    # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh (DataValidationError,
    # ValidationError).
    with pytest.raises((DataValidationError, ValidationError)) as excinfo:
        BacktestRequest(**payload)
    if isinstance(excinfo.value, DataValidationError):
        return [str(excinfo.value)]
    # A pydantic error reports its error with a `loc`, so the field name
    # is taken from there.
    return [
        f"{d['loc'][-1] if d['loc'] else 'model'}: {d['msg']}"
        for d in excinfo.value.errors()
    ]


# Bài kiểm thử yêu cầu request.long_window trỏ đến đúng đối tượng None.
def test_valid_request_is_accepted():
    request = BacktestRequest(**BASE)
    assert request.initial_capital == 10000
    # The strategy parameters are OPTIONAL: "not supplied" means the
    # catalog's default applies, decided by the engine, not here.
    assert request.short_window is None
    assert request.long_window is None


# assert yêu cầu điều kiện any((field in e for e in errors)) đúng để phép kiểm tra này đạt.
@pytest.mark.parametrize(
    "payload,field",
    [
        ({**BASE, "initial_capital": 0}, "initial_capital"),
        ({**BASE, "initial_capital": -5}, "initial_capital"),
        ({**BASE, "transaction_fee": 0.06}, "transaction_fee"),
        ({**BASE, "transaction_fee": 0.1}, "transaction_fee"),
        ({**BASE, "slippage": 0.06}, "slippage"),
        # MA Crossover bounds - checked because this IS the running strategy.
        ({**BASE, "short_window": 1}, "short_window"),
        ({**BASE, "long_window": 1}, "long_window"),
        # RSI bounds - checked because this request runs RSI Strategy.
        ({**BASE, "strategy": "rsi_strategy", "rsi_period": 1}, "rsi_period"),
        ({**BASE, "strategy": "rsi_strategy", "rsi_period": 500}, "rsi_period"),
        ({**BASE, "strategy": "rsi_strategy", "lower_threshold": 0}, "lower_threshold"),
        ({**BASE, "strategy": "rsi_strategy", "upper_threshold": 120}, "upper_threshold"),
    ],
)
def test_out_of_range_values_are_refused(payload, field):
    errors = _errors(payload)
    assert any(field in e for e in errors), errors


# assert yêu cầu điều kiện 'short' in joined.lower() and 'long' in joined.lower() đúng để phép kiểm tra
# này đạt.
def test_short_window_must_be_shorter_than_long_window():
    errors = _errors({**BASE, "short_window": 50, "long_window": 20})
    joined = " ".join(errors)
    assert "short" in joined.lower() and "long" in joined.lower()


# assert yêu cầu điều kiện 'lower' in joined and 'upper' in joined đúng để phép kiểm tra này đạt.
def test_rsi_thresholds_must_be_ordered():
    errors = _errors({**BASE, "strategy": "rsi_strategy", "lower_threshold": 90, "upper_threshold": 10})
    joined = " ".join(errors).lower()
    assert "lower" in joined and "upper" in joined


# assert yêu cầu điều kiện errors đúng để phép kiểm tra này đạt.
def test_equal_windows_are_refused():
    errors = _errors({**BASE, "short_window": 30, "long_window": 30})
    assert errors, "equal windows must be refused"


# Bài kiểm thử yêu cầu request.transaction_fee bằng 0.05.
def test_boundary_values_are_accepted():
    request = BacktestRequest(
        **BASE,
        initial_capital=1,
        transaction_fee=0.05,
        slippage=0.0,
        short_window=2,
        long_window=3,
        rsi_period=2,
    )
    assert request.transaction_fee == 0.05


# ── The half of the defect that made the page unusable ──────────────────
#
# A parameter of a strategy the request does NOT run must never make the
# request invalid. These are the cases the user hit: they changed one
# MA field and were refused about a stale RSI field (or the reverse).


# Bài kiểm thử yêu cầu request.short_window bằng 20.
def test_stale_rsi_fields_do_not_refuse_an_ma_run():
    request = BacktestRequest(
        **BASE,
        lower_threshold=80,
        upper_threshold=70,
        short_window=20,
        long_window=50,
    )
    assert request.short_window == 20


# Bài kiểm thử yêu cầu request.lower_threshold bằng 30.
def test_stale_ma_fields_do_not_refuse_an_rsi_run():
    request = BacktestRequest(
        symbol="AAPL",
        strategy="rsi_strategy",
        short_window=90,
        long_window=30,
        lower_threshold=30,
        upper_threshold=70,
    )
    assert request.lower_threshold == 30


# Bài kiểm thử yêu cầu request.short_window bằng 1.
def test_an_out_of_range_field_of_another_strategy_is_ignored():
    # `short_window=1` is outside the MA bounds, but the running strategy
    # is RSI, which never reads it. It must not refuse the request.
    request = BacktestRequest(
        symbol="AAPL",
        strategy="rsi_strategy",
        short_window=1,
        lower_threshold=30,
        upper_threshold=70,
    )
    assert request.short_window == 1


# assert yêu cầu điều kiện collected == {'short_window': 20.0, 'long_window': 50.0} đúng để phép kiểm tra
# này đạt.
def test_the_engine_receives_only_the_running_strategy_parameters():
    collected = collect_parameters(
        "ma_crossover",
        {"short_window": 20, "long_window": 50, "lower_threshold": 80, "upper_threshold": 70},
    )
    assert collected == {"short_window": 20.0, "long_window": 50.0}


# assert yêu cầu điều kiện collected == {'short_window': 20.0, 'long_window': 50.0} đúng để phép kiểm tra
# này đạt.
def test_a_missing_parameter_falls_back_to_the_catalog_default():
    collected = collect_parameters("ma_crossover", {"short_window": 20})
    assert collected == {"short_window": 20.0, "long_window": 50.0}


# assert yêu cầu điều kiện collected == {'short_window': 20.0, 'long_window': 50.0} đúng để phép kiểm tra
# này đạt.
def test_a_none_parameter_falls_back_to_the_catalog_default():
    # `None` is how an optional request field expresses "not supplied".
    collected = collect_parameters("ma_crossover", {"short_window": None, "long_window": None})
    assert collected == {"short_window": 20.0, "long_window": 50.0}


# ── The walk-forward request follows the same rules ─────────────────────


# Bài kiểm thử yêu cầu request.train_period_days bằng 180.
def test_walk_forward_accepts_a_stale_field_of_another_strategy():
    request = WalkForwardRequest(
        symbol="AAPL",
        strategy="ma_crossover",
        lower_threshold=80,
        upper_threshold=70,
    )
    assert request.train_period_days == 180


# Kiểm tra đoạn lệnh trong khối có báo lỗi DataValidationError như dự kiến.
def test_walk_forward_refuses_an_inverted_window():
    with pytest.raises(DataValidationError):
        WalkForwardRequest(symbol="AAPL", strategy="ma_crossover", short_window=50, long_window=20)


# ── The engine check, which covers the paths that bypass the schema ──


# Kiểm tra đoạn lệnh trong khối có báo lỗi DataValidationError như dự kiến.
def test_engine_rejects_zero_window():
    with pytest.raises(DataValidationError):
        _validate_parameters("ma_crossover", {"short_window": 0, "long_window": 50})


# Kiểm tra đoạn lệnh trong khối có báo lỗi DataValidationError như dự kiến.
def test_engine_rejects_inverted_windows():
    with pytest.raises(DataValidationError):
        _validate_parameters("ma_crossover", {"short_window": 50, "long_window": 20})


# Kiểm tra đoạn lệnh trong khối có báo lỗi DataValidationError như dự kiến.
def test_engine_rejects_inverted_rsi_thresholds():
    with pytest.raises(DataValidationError):
        _validate_parameters("rsi_strategy", {"lower_threshold": 90, "upper_threshold": 10})


# Trong thân hàm có lời gọi _validate_parameters trong khối xử lý.
def test_engine_accepts_valid_parameters():
    _validate_parameters("ma_crossover", {"short_window": 20, "long_window": 50})
    _validate_parameters("rsi_strategy", {"rsi_period": 14, "lower_threshold": 30, "upper_threshold": 70})


# assert yêu cầu điều kiện values == {'short_window': 20.0, 'long_window': 50.0} đúng để phép kiểm tra này
# đạt.
def test_validate_parameters_ignores_another_strategys_fields():
    # The catalog validator is the single gate every caller goes through.
    values = validate_parameters(
        "ma_crossover",
        {"short_window": 20, "long_window": 50, "lower_threshold": 80, "upper_threshold": 70},
    )
    assert values == {"short_window": 20.0, "long_window": 50.0}
