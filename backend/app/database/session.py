"""SQLAlchemy engine and session factory for MySQL 8."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.exceptions import DatabaseError
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


# Tạo hoặc tái sử dụng kết nối SQLAlchemy để các truy vấn dùng chung cấu hình.
def get_engine() -> Engine:
    """Create or return the shared SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            settings.sqlalchemy_url,
            pool_pre_ping=True,
            pool_recycle=3600,
            connect_args={"connect_timeout": 10},
            echo=False,
            future=True,
        )
    return _engine


# Chuẩn bị bộ tạo phiên để từng yêu cầu có vòng đời giao dịch riêng.
def get_session_factory() -> sessionmaker[Session]:
    """Create or return the session factory."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            future=True,
        )
    return _SessionLocal


# Cung cấp phiên truy vấn và thu hồi tài nguyên khi phía gọi dùng xong.
def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# Kiểm tra khả năng thực hiện truy vấn trước khi báo cơ sở dữ liệu sẵn sàng.
def check_database_connection() -> bool:
    """Return True when MySQL is reachable. Cached for 5s to avoid per-request timeouts."""
    import time
    now = time.time()
    cached = _DB_HEALTH_CACHE.get("value")
    # Tra 'at' trong _DB_HEALTH_CACHE. Nếu thiếu khóa, cached_at nhận 0.0.
    cached_at = _DB_HEALTH_CACHE.get("at", 0.0)
    if cached is not None and (now - cached_at) < 5.0:
        return cached
    try:
        engine = get_engine()
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        _DB_HEALTH_CACHE["value"] = True
        _DB_HEALTH_CACHE["at"] = now
        return True
    except Exception as exc:
        logger.warning("MySQL connection check failed: %s", exc)
        _DB_HEALTH_CACHE["value"] = False
        _DB_HEALTH_CACHE["at"] = now
        return False


_DB_HEALTH_CACHE: dict[str, float] = {}


# Chặn thao tác cần cơ sở dữ liệu khi kết nối chưa khả dụng.
def require_database() -> None:
    """Raise DatabaseError if MySQL is not reachable."""
    if not check_database_connection():
        raise DatabaseError(
            "Cannot connect to MySQL. Check DATABASE_URL and ensure the server is running."
        )
