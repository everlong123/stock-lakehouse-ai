"""Stock and pipeline request/response models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


# Biểu diễn một mốc giá với thời gian, giá mở, cao, thấp, đóng cửa và khối lượng.
class OHLCVPoint(BaseModel):
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    adj_close: float | None = None
    volume: float
    source: str | None = None


# Định nghĩa các tham số để lấy một khoảng dữ liệu giá.
class StockQuery(BaseModel):
    start: datetime | None = None
    end: datetime | None = None
    interval: str = "1d"


# Định nghĩa phạm vi và tùy chọn xử lý của một lần chạy pipeline.
class PipelineRunRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)
    interval: str = "1d"
    source: str | None = None
