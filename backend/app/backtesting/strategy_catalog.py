"""The single description of every backtest strategy.

WHY A CATALOG INSTEAD OF CONSTANTS SCATTERED IN THE SCHEMA
-----------------------------------------------------------
The bounds and the cross-field rules used to live in three places at
once: the pydantic schema (the HTTP path), the engine's
``_validate_parameters`` (the agent, the walk-forward runner and the
nightly job) and - in a third copy - the frontend form. Three copies of
the same rules drift apart the moment one of them is edited, and the
symptom the reader sees is a bare HTTP 422 with no field named.

So the rules live HERE, once, and everything else reads them:

* ``app/schemas/backtesting.py`` builds its pydantic fields from the
  catalog, so the HTTP layer enforces exactly these bounds.
* ``app/backtesting/engine.py`` validates through the catalog, so the
  agent, the walk-forward runner and the nightly job enforce exactly
  the same rules.
* ``GET /backtests/limits`` serialises the catalog, so the form cannot
  offer a value the server would refuse.

WHY THE RULES ARE PER-STRATEGY
------------------------------
This is the bug that made the backtest page unusable. The schema
validated the MA windows AND the RSI thresholds for EVERY strategy, so
a reader working on MA Crossover who had left the RSI fields at
``lower=80, upper=70`` was refused with a 422 about a field that the
running strategy never reads. The same happened in reverse: an RSI
reader was refused because the MA windows were stale.

A rule only applies to the strategy that reads it. The catalog encodes
which parameters belong to which strategy, and the validator only
looks at those.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.exceptions import DataValidationError


# Khai báo kiểu dữ liệu ParameterSpec. Các thuộc tính như key, label, minimum có kiểu ghi sau dấu hai
# chấm.
@dataclass(frozen=True)
class ParameterSpec:
    """One tunable parameter of one strategy."""

    key: str
    label: str
    minimum: float
    maximum: float
    default: float
    #: ``True`` for a whole number of sessions, ``False`` for a rate.
    integer: bool = True
    step: float = 1.0
    #: A one-line explanation shown next to the input.
    help: str = ""

    # Kết quả là từ điển với các khóa như key, label, min, max.
    def to_dict(self) -> dict[str, Any]:
        # Chuyển thông số và giới hạn thành dữ liệu dễ tuần tự hóa.
        return {
            "key": self.key,
            "label": self.label,
            "min": self.minimum,
            "max": self.maximum,
            "default": self.default,
            "integer": self.integer,
            "step": self.step,
            "help": self.help,
        }


# Khai báo kiểu dữ liệu StrategySpec. Các thuộc tính như id, label, summary có kiểu ghi sau dấu hai chấm.
@dataclass(frozen=True)
class StrategySpec:
    """A strategy, its parameters, and the rule that ties them together."""

    id: str
    label: str
    #: One sentence describing what the rule does, in plain language.
    summary: str
    parameters: tuple[ParameterSpec, ...]
    #: The cross-field rule, stated for the reader and used by the
    #: validator. ``None`` when the parameters are independent.
    rule: str | None = None

    # Kết quả là từ điển với các khóa như id, label, summary, rule.
    def to_dict(self) -> dict[str, Any]:
        # Đưa mô tả chiến lược và từng thông số về dạng từ điển.
        return {
            "id": self.id,
            "label": self.label,
            "summary": self.summary,
            "rule": self.rule,
            "parameters": [parameter.to_dict() for parameter in self.parameters],
        }


# ── The catalog ────────────────────────────────────────────────────────────

# Khai báo cửa sổ MA cùng giá trị mặc định và giới hạn được phép.
MA_STRATEGY = StrategySpec(
    id="ma_crossover",
    label="MA Crossover",
    summary=(
        "Mua khi đường trung bình ngắn cắt lên đường trung bình dài, "
        "bán khi cắt xuống."
    ),
    parameters=(
        ParameterSpec(
            key="short_window",
            label="MA ngắn",
            minimum=2,
            maximum=200,
            default=20,
            step=1,
            help="Số phiên của đường trung bình nhanh.",
        ),
        ParameterSpec(
            key="long_window",
            label="MA dài",
            minimum=2,
            maximum=400,
            default=50,
            step=1,
            help="Số phiên của đường trung bình chậm.",
        ),
    ),
    rule="short_window phải nhỏ hơn long_window.",
)

# Khai báo kỳ RSI và hai ngưỡng cùng giới hạn tương ứng.
RSI_STRATEGY = StrategySpec(
    id="rsi_strategy",
    label="RSI Strategy",
    summary="Mua khi RSI xuống dưới ngưỡng dưới, bán khi RSI vượt ngưỡng trên.",
    parameters=(
        ParameterSpec(
            key="rsi_period",
            label="Kỳ RSI",
            minimum=2,
            maximum=100,
            default=14,
            step=1,
            help="Số phiên dùng để tính RSI.",
        ),
        ParameterSpec(
            key="lower_threshold",
            label="Ngưỡng dưới",
            minimum=1.0,
            maximum=99.0,
            default=30.0,
            step=1,
            integer=False,
            help="RSI xuống dưới mức này thì mua.",
        ),
        ParameterSpec(
            key="upper_threshold",
            label="Ngưỡng trên",
            minimum=1.0,
            maximum=99.0,
            default=70.0,
            step=1,
            integer=False,
            help="RSI vượt mức này thì bán.",
        ),
    ),
    rule="lower_threshold phải nhỏ hơn upper_threshold.",
)

# Tra cứu định nghĩa theo mã và giữ thứ tự khai báo khi liệt kê.
STRATEGIES: dict[str, StrategySpec] = {
    MA_STRATEGY.id: MA_STRATEGY,
    RSI_STRATEGY.id: RSI_STRATEGY,
}

#: The order the strategies are offered in.
STRATEGY_IDS: tuple[str, ...] = tuple(STRATEGIES)


# Biến spec giữ kết quả được chuyển về nơi gọi.
def get_strategy(strategy_id: str) -> StrategySpec:
    """The catalog entry of a strategy, or a refusal naming the valid ones."""
    # Bỏ khoảng trắng ở hai đầu mã; báo các mã hợp lệ khi không tìm thấy.
    spec = STRATEGIES.get(str(strategy_id or "").strip())
    if spec is None:
        raise DataValidationError(
            f"Chiến lược '{strategy_id}' không tồn tại. "
            f"Các chiến lược có sẵn: {', '.join(STRATEGY_IDS)}."
        )
    return spec


# Chuyển kết quả của tuple về nơi gọi hàm.
def parameter_keys(strategy_id: str) -> tuple[str, ...]:
    """The parameter keys that belong to a strategy."""
    # Chỉ lấy khóa của các thông số thuộc chiến lược đã chọn.
    return tuple(parameter.key for parameter in get_strategy(strategy_id).parameters)


# Duyệt get_strategy(strategy_id).parameters, lần lượt đặt mỗi phần tử vào parameter để tạo kết quả.
def default_parameters(strategy_id: str) -> dict[str, float]:
    """The default value of every parameter of a strategy."""
    # Tạo ánh xạ từ khóa thông số sang giá trị mặc định trong catalog.
    return {
        parameter.key: parameter.default
        for parameter in get_strategy(strategy_id).parameters
    }


# Biến collected giữ kết quả được chuyển về nơi gọi.
def collect_parameters(strategy_id: str, payload: dict[str, Any] | None) -> dict[str, float]:
    """The parameters of ONE strategy, taken from a request payload.

    The payload may carry the parameters of every strategy - the form
    sends them all so the reader does not lose their values when they
    switch strategies. This function keeps only the ones the requested
    strategy reads, and fills the missing ones with the catalog's
    defaults.

    The result is NOT validated here: validation belongs to the engine,
    which is the single place every caller goes through.
    """
    # Chỉ thu thập thông số của chiến lược đã chọn, không kiểm định tại đây.
    spec = get_strategy(strategy_id)
    payload = payload or {}
    collected: dict[str, float] = {}
    for parameter in spec.parameters:
        # Tra parameter.key trong payload. Nếu thiếu khóa, raw nhận parameter.default.
        raw = payload.get(parameter.key, parameter.default)
        # ``None`` means "not supplied". It is how an optional request
        # field expresses the absence of a value, so it falls back to the
        # catalog default rather than being refused as a non-number.
        if raw is None:
            raw = parameter.default
        # Thử đổi sang số; giữ giá trị không hợp lệ để bước kiểm định báo lỗi.
        try:
            collected[parameter.key] = float(raw)
        except (TypeError, ValueError):
            # Leave the raw value in place: the validator turns it into
            # a message naming the field, which is better than a
            # silent default.
            collected[parameter.key] = raw
    return collected


# Biến normalised giữ kết quả được chuyển về nơi gọi.
def validate_parameters(strategy_id: str, parameters: dict[str, Any] | None) -> dict[str, float]:
    """Check the parameters of ONE strategy and return them normalised.

    Only the parameters that belong to ``strategy_id`` are looked at.
    The others are ignored on purpose: a reader who left a stale RSI
    threshold in the form while running MA Crossover must not be
    refused, because the running strategy never reads that field.

    Raises ``DataValidationError`` (HTTP 422) with a message that names
    the field and the rule, so the reader knows what to change.
    """
    # Tra định nghĩa và chỉ xét những khóa được khai báo cho chiến lược.
    spec = get_strategy(strategy_id)
    values = parameters or {}

    normalised: dict[str, float] = {}
    for parameter in spec.parameters:
        # Tra parameter.key trong values. Nếu thiếu khóa, raw nhận parameter.default.
        raw = values.get(parameter.key, parameter.default)
        # ``None`` means "not supplied": the request field is optional,
        # so the catalog default applies.
        if raw is None:
            raw = parameter.default
        # Chuyển sang số và báo lỗi có tên trường nếu không chuyển được.
        try:
            number = float(raw)
        except (TypeError, ValueError):
            raise DataValidationError(
                f"{parameter.key} ({parameter.label}) phải là một con số (nhận: {raw!r})."
            ) from None

        # Với số phiên nguyên, cho phép sai số rất nhỏ trước khi làm tròn.
        if parameter.integer:
            if abs(number - round(number)) > 1e-9:
                raise DataValidationError(
                    f"{parameter.key} ({parameter.label}) phải là số phiên nguyên "
                    f"(nhận: {number:g})."
                )
            number = float(round(number))

        # Kiểm tra hai giới hạn bao gồm đầu mút rồi lưu số đã chuẩn hóa.
        if number < parameter.minimum or number > parameter.maximum:
            raise DataValidationError(
                f"{parameter.key} ({parameter.label}) phải nằm trong khoảng "
                f"{parameter.minimum:g}–{parameter.maximum:g} (nhận: {number:g})."
            )
        normalised[parameter.key] = number

    # Kiểm tra quan hệ giữa các trường sau khi kiểm tra từng giá trị.
    _check_cross_field_rule(spec, normalised)
    return normalised


# Kiểm tra quan hệ giữa tham số của cùng một chiến lược, ví dụ cửa sổ ngắn phải nhỏ hơn cửa sổ dài.
def _check_cross_field_rule(spec: StrategySpec, values: dict[str, float]) -> None:
    """The rule that ties two parameters of the same strategy together."""
    # MA yêu cầu cửa sổ ngắn nhỏ hơn cửa sổ dài.
    if spec.id == "ma_crossover":
        short = values["short_window"]
        long = values["long_window"]
        if short >= long:
            suggestion = max(2, int(long // 2))
            raise DataValidationError(
                f"short_window ({short:g}) phải nhỏ hơn long_window ({long:g}). "
                f"Một đường cắt chéo cần một đường nhanh và một đường chậm. "
                f"Thử short_window={suggestion}, long_window={long:g}."
            )
    # RSI yêu cầu ngưỡng mua thấp hơn ngưỡng bán.
    elif spec.id == "rsi_strategy":
        lower = values["lower_threshold"]
        upper = values["upper_threshold"]
        if lower >= upper:
            raise DataValidationError(
                f"lower_threshold ({lower:g}) phải nhỏ hơn upper_threshold ({upper:g}). "
                "Chiến lược mua KHI RSI dưới ngưỡng dưới và bán KHI RSI trên ngưỡng trên."
            )


# Kết quả là từ điển với khóa strategies.
def catalog_payload() -> dict[str, Any]:
    """The catalog, serialised for the frontend."""
    # Xuất danh sách theo thứ tự mã trong catalog để phía giao diện sử dụng.
    return {
        "strategies": [STRATEGIES[strategy_id].to_dict() for strategy_id in STRATEGY_IDS],
    }
