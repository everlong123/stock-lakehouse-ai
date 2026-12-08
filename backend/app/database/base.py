"""SQLAlchemy declarative base."""

from sqlalchemy.orm import DeclarativeBase


# Lớp gốc dùng chung để SQLAlchemy đăng ký cấu trúc bảng của các mô hình.
class Base(DeclarativeBase):
    """Base class for all ORM models."""
