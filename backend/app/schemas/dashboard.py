"""Dashboard payload fragments."""

from __future__ import annotations

from pydantic import BaseModel


# Quy định đầu vào để truy vấn số liệu Dashboard cho một mã.
class DashboardQuery(BaseModel):
    interval: str = "1d"
