"""Persistence helpers for pipeline runs."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.pipeline_run import PipelineRun


# Lớp PipelineRepository gom các thao tác như create, list_recent, latest vào cùng một kiểu đối tượng.
class PipelineRepository:
    """CRUD operations for pipeline_runs."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.session.
    def __init__(self, session: Session) -> None:
        self.session = session

    # Lưu metadata của lần chạy pipeline cho phần theo dõi.
    def create(self, payload: dict[str, Any]) -> PipelineRun:
        record = PipelineRun(**payload)
        self.session.add(record)
        self.session.flush()
        return record

    # Đọc danh sách các lần chạy gần đây.
    def list_recent(self, symbol: str | None = None, limit: int = 20) -> list[PipelineRun]:
        stmt = select(PipelineRun).order_by(PipelineRun.created_at.desc()).limit(limit)
        if symbol:
            stmt = (
                select(PipelineRun)
                .where(PipelineRun.symbol == symbol.upper())
                .order_by(PipelineRun.created_at.desc())
                .limit(limit)
            )
        return list(self.session.scalars(stmt).all())

    # Lấy lần chạy mới nhất để trang hệ thống hiển thị trạng thái.
    def latest(self, symbol: str | None = None) -> PipelineRun | None:
        stmt = select(PipelineRun).order_by(PipelineRun.created_at.desc()).limit(1)
        if symbol:
            stmt = (
                select(PipelineRun)
                .where(PipelineRun.symbol == symbol.upper())
                .order_by(PipelineRun.created_at.desc())
                .limit(1)
            )
        return self.session.scalars(stmt).first()
