"""Technical indicator endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_indicator_service
from app.schemas.common import ok
from app.services.indicator_service import IndicatorService

router = APIRouter(prefix="/stocks", tags=["indicators"])


# Tính các chỉ báo được bật với tham số cửa sổ tương ứng.
# Chuyển mã, khung thời gian và lựa chọn chỉ báo cho dịch vụ phân tích kỹ thuật.
@router.get("/{symbol}/indicators")
def get_indicators(
    symbol: str,
    sma: bool = True,
    ema: bool = True,
    rsi: bool = True,
    macd: bool = True,
    bollinger: bool = True,
    rsi_period: Annotated[int, Query(ge=1, le=5000)] = 14,
    bb_window: Annotated[int, Query(ge=2, le=5000)] = 20,
    bb_std: Annotated[float, Query(gt=0, allow_inf_nan=False)] = 2.0,
    service: IndicatorService = Depends(get_indicator_service),
) -> dict:
    # Chuẩn hóa mã và chuyển cấu hình chỉ báo sang tầng dịch vụ.
    data = service.calculate(
        symbol.upper(),
        sma=sma,
        ema=ema,
        rsi=rsi,
        macd=macd,
        bollinger=bollinger,
        rsi_period=rsi_period,
        bb_window=bb_window,
        bb_std=bb_std,
    )
    return ok(data)
