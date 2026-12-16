"""Persistence helpers for backtests."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.backtest_run import BacktestRun


# Lớp BacktestRepository gom các thao tác như create, list_history, latest vào cùng một kiểu đối tượng.
class BacktestRepository:
    """CRUD operations for backtest_runs."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.session.
    def __init__(self, session: Session) -> None:
        self.session = session

    # Ghi lần mô phỏng mới để lịch sử có thể tra cứu lại theo cấu hình và kết quả.
    def create(self, payload: dict[str, Any]) -> BacktestRun:
        record = BacktestRun(**payload)
        self.session.add(record)
        self.session.flush()
        return record

    # Đọc danh sách lần chạy phục vụ màn hình lịch sử.
    def list_history(self, symbol: str | None = None, limit: int = 30) -> list[BacktestRun]:
        stmt = select(BacktestRun).order_by(BacktestRun.created_at.desc()).limit(limit)
        if symbol:
            stmt = (
                select(BacktestRun)
                .where(BacktestRun.symbol == symbol.upper())
                .order_by(BacktestRun.created_at.desc())
                .limit(limit)
            )
        return list(self.session.scalars(stmt).all())

    # Tìm bản ghi phù hợp gần nhất để lấy kết quả mới nhất trong phạm vi truy vấn.
    def latest(self, symbol: str | None = None) -> BacktestRun | None:
        stmt = select(BacktestRun).order_by(BacktestRun.created_at.desc()).limit(1)
        if symbol:
            stmt = (
                select(BacktestRun)
                .where(BacktestRun.symbol == symbol.upper())
                .order_by(BacktestRun.created_at.desc())
                .limit(1)
            )
        return self.session.scalars(stmt).first()
