"""Backtesting request schemas.

WHY THE SCHEMA IS THIN AND THE CATALOG IS THICK
------------------------------------------------
The bounds and the cross-field rules used to live in this file. They
now live in ``app/backtesting/strategy_catalog.py``, and this schema
reads them from there.

The reason is a defect that made the backtest page unusable: the schema
validated the MA windows AND the RSI thresholds for EVERY strategy. A
reader working on MA Crossover who had left the RSI fields at
``lower=80, upper=70`` was refused with a 422 about a field the running
strategy never reads - and the same happened in reverse for an RSI
reader blocked by stale MA windows.

THE TWO DEFECTS THIS SCHEMA NOW AVOIDS
--------------------------------------
1. A CROSS-FIELD RULE OF ANOTHER STRATEGY.
   ``short_window < long_window`` only makes sense for MA Crossover, and
   ``lower_threshold < upper_threshold`` only for RSI Strategy. The rule
   that applies is the one of the REQUESTED strategy, and it is taken
   from the catalog.

2. A PARAMETER THE RUNNING STRATEGY DOES NOT READ.
   Every strategy parameter is now OPTIONAL. A caller that only sends
   the fields the running strategy reads gets a complete run, because
   the missing ones fall back to the catalog's defaults. A caller that
   sends a stale value for another strategy's field simply has that
   field ignored - it is neither validated nor forwarded to the engine.

That second point is why the fields are optional rather than merely
"bounded but always present": as long as the field carries a default,
a stale value in the form travels with the request and can be refused.
With no default, the absence of a field means "not supplied", and the
engine applies the catalog default itself.

The message it produces names the field and the rule, so a reader never
sees a bare "422 Unprocessable Entity".
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.backtesting.strategy_catalog import (
    STRATEGIES,
    get_strategy,
    validate_parameters,
)

from app.lakehouse.session import inclusive_date_end

EndDate = Annotated[datetime, BeforeValidator(inclusive_date_end)]

# The bounds of the fields that are NOT strategy parameters. The UI reads
# the same values through the `/backtests/limits` endpoint, so the form
# and the server cannot disagree about what is allowed.
INITIAL_CAPITAL_MIN = 1.0
INITIAL_CAPITAL_MAX = 1e9
FEE_MIN = 0.0
FEE_MAX = 0.05
SLIPPAGE_MIN = 0.0
SLIPPAGE_MAX = 0.05


# Quy định các trường và giới hạn của cấu hình mô phỏng một mã.
class BacktestRequest(BaseModel):
    """One backtest run.

    Every field has a default, so a caller that only sends a symbol and
    a strategy gets a complete, sensible run.
    """

    model_config = ConfigDict(protected_namespaces=())

    symbol: str = Field(min_length=1, max_length=16)
    strategy: str = Field(description="ma_crossover | rsi_strategy")
    start_date: datetime | None = None
    end_date: EndDate | None = None
    initial_capital: float = Field(
        default=10000,
        gt=INITIAL_CAPITAL_MIN - 1,
        le=INITIAL_CAPITAL_MAX,
        description="Starting cash. Must be greater than zero.",
    )
    transaction_fee: float = Field(
        default=0.001,
        ge=FEE_MIN,
        le=FEE_MAX,
        description="One-way cost as a fraction of the traded value (0.001 = 0.1%).",
    )
    slippage: float = Field(
        default=0.0005,
        ge=SLIPPAGE_MIN,
        le=SLIPPAGE_MAX,
        description="Price slip applied on each fill, as a fraction.",
    )

    # ── The strategy parameters ──────────────────────────────────────
    #
    # WHY THEY ARE OPTIONAL, AND WHY THEY CARRY NO BOUNDS OF THEIR OWN
    # ----------------------------------------------------------------
    # A parameter that the running strategy does not read must not be
    # able to make the request invalid. Leaving the field at ``None``
    # means "not supplied", and the catalog's default is used instead.
    # A value that IS supplied is validated - but only against the
    # bounds of the strategy that was requested.
    #
    # The bounds therefore live in the catalog and NOT here. A bound
    # declared on the field would be enforced for EVERY strategy, so a
    # stale ``short_window=1`` left in the form would be refused while
    # the RSI Strategy was running - a field the running strategy never
    # reads. That was the second half of the 422 defect.
    short_window: int | None = Field(default=None)
    long_window: int | None = Field(default=None)
    rsi_period: int | None = Field(default=None)
    lower_threshold: float | None = Field(default=None)
    upper_threshold: float | None = Field(default=None)

    # Kiểm tra các ràng buộc phụ thuộc nhiều trường sau khi Pydantic đọc đầu vào.
    @model_validator(mode="after")
    def _check_consistency(self) -> "BacktestRequest":
        """Refuse the combinations that are legal field-by-field but meaningless.

        The rule is the one of the REQUESTED strategy, taken from the
        catalog. The parameters of the other strategy are ignored:
        the running strategy never reads them, so they cannot make the
        request wrong.
        """
        # An unknown strategy is a request error, not a crash.
        get_strategy(self.strategy)
        validate_parameters(self.strategy, self.strategy_parameters())
        return self

    # Duyệt spec.parameters, lần lượt đặt mỗi phần tử vào parameter để tạo kết quả.
    def strategy_parameters(self) -> dict[str, Any]:
        """The parameters that belong to the requested strategy.

        A field that was not supplied is left out entirely, so the
        catalog's default applies. A field of ANOTHER strategy is left
        out even when it was supplied, because the running strategy
        never reads it.
        """
        spec = get_strategy(self.strategy)
        values = {
            "short_window": self.short_window,
            "long_window": self.long_window,
            "rsi_period": self.rsi_period,
            "lower_threshold": self.lower_threshold,
            "upper_threshold": self.upper_threshold,
        }
        return {
            parameter.key: values[parameter.key]
            for parameter in spec.parameters
            if values[parameter.key] is not None
        }


# Mở rộng cấu hình mô phỏng bằng kích thước cửa sổ để đánh giá theo thời gian.
class WalkForwardRequest(BaseModel):
    """One walk-forward validation run on a single symbol.

    THE SAME RULES AS THE BACKTEST REQUEST
    ---------------------------------------
    The strategy parameters are optional and validated through the same
    catalog, so a stale value left in the form cannot make the walk-
    forward request invalid either.
    """

    model_config = ConfigDict(protected_namespaces=())

    symbol: str = Field(min_length=1, max_length=16)
    strategy: str = Field(description="ma_crossover | rsi_strategy")
    # The window geometry. These are the three numbers that define what
    # "walk-forward" means for this run, so they are part of the request
    # rather than hard-coded in the engine.
    train_period_days: int = Field(default=180, ge=60, le=730)
    test_period_days: int = Field(default=30, ge=10, le=180)
    step_days: int = Field(default=20, ge=1, le=180)
    start_date: datetime | None = None
    end_date: EndDate | None = None
    initial_capital: float = Field(
        default=10000,
        gt=INITIAL_CAPITAL_MIN - 1,
        le=INITIAL_CAPITAL_MAX,
    )
    transaction_fee: float = Field(default=0.001, ge=FEE_MIN, le=FEE_MAX)
    slippage: float = Field(default=0.0005, ge=SLIPPAGE_MIN, le=SLIPPAGE_MAX)

    short_window: int | None = Field(default=None)
    long_window: int | None = Field(default=None)
    rsi_period: int | None = Field(default=None)
    lower_threshold: float | None = Field(default=None)
    upper_threshold: float | None = Field(default=None)

    # Kiểm tra các tham số cửa sổ và chiến lược trước khi chạy Walk-forward.
    @model_validator(mode="after")
    def _check_consistency(self) -> "WalkForwardRequest":
        get_strategy(self.strategy)
        validate_parameters(self.strategy, self.strategy_parameters())
        return self

    # Duyệt spec.parameters, lần lượt đặt mỗi phần tử vào parameter để tạo kết quả.
    def strategy_parameters(self) -> dict[str, Any]:
        spec = get_strategy(self.strategy)
        values = {
            "short_window": self.short_window,
            "long_window": self.long_window,
            "rsi_period": self.rsi_period,
            "lower_threshold": self.lower_threshold,
            "upper_threshold": self.upper_threshold,
        }
        return {
            parameter.key: values[parameter.key]
            for parameter in spec.parameters
            if values[parameter.key] is not None
        }


# Đóng gói giới hạn theo schema để biểu mẫu có thể hiển thị cùng quy tắc.
def limits_payload() -> dict[str, Any]:
    """The bounds and rules the frontend form must enforce."""
    from app.backtesting.strategy_catalog import catalog_payload

    payload = catalog_payload()
    payload.update(
        {
            "initial_capital": {"min": INITIAL_CAPITAL_MIN, "max": INITIAL_CAPITAL_MAX},
            "transaction_fee": {"min": FEE_MIN, "max": FEE_MAX},
            "slippage": {"min": SLIPPAGE_MIN, "max": SLIPPAGE_MAX},
        }
    )
    return payload


__all__ = [
    "BacktestRequest",
    "WalkForwardRequest",
    "STRATEGIES",
    "limits_payload",
    "FEE_MIN",
    "FEE_MAX",
    "INITIAL_CAPITAL_MIN",
    "INITIAL_CAPITAL_MAX",
    "SLIPPAGE_MAX",
    "SLIPPAGE_MIN",
]
