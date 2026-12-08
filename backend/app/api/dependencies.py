"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.database.session import check_database_connection, get_session_factory
from app.services.agent_service import AgentService
from app.services.backtest_service import BacktestService, WalkForwardService
from app.services.dashboard_service import DashboardService
from app.services.forecasting_service import ForecastingService
from app.services.indicator_service import IndicatorService
from app.services.market_service import MarketService
from app.services.pipeline_service import PipelineService

logger = get_logger(__name__)


# Cấp phiên cơ sở dữ liệu cho request và quản lý vòng đời giao dịch.
# Chuyển phiên cơ sở dữ liệu cho FastAPI để gắn vòng đời của phiên với yêu cầu HTTP.
def get_db() -> Generator[Session | None, None, None]:
    """Yield a MySQL session when available, otherwise None."""
    # Không tạo phiên khi cơ sở dữ liệu không khả dụng; dependency trả về None.
    if not check_database_connection():
        yield None
        return
    # Tạo phiên mới để các thao tác trong request dùng chung một giao dịch.
    session = get_session_factory()()
    try:
        yield session
        # Lưu giao dịch sau khi phần xử lý sử dụng phiên hoàn tất.
        session.commit()
    except Exception:
        # Hủy các thay đổi chưa lưu khi xảy ra lỗi và chuyển tiếp lỗi.
        session.rollback()
        raise
    finally:
        # Luôn đóng phiên để giải phóng kết nối.
        session.close()


# Các dependency bên dưới tạo dịch vụ tương ứng để FastAPI cấp cho endpoint.
# Cung cấp dịch vụ đọc chuỗi giá và khối lượng cho các endpoint thị trường.
def get_market_service() -> MarketService:
    return MarketService()


# Cung cấp dịch vụ tính chỉ báo kỹ thuật cho endpoint phân tích.
def get_indicator_service() -> IndicatorService:
    return IndicatorService()


# Cung cấp lớp điều phối lưu mô hình, huấn luyện và dự báo cho API.
def get_forecasting_service() -> ForecastingService:
    return ForecastingService()


# Cung cấp dịch vụ mô phỏng chiến lược trong một khoảng lịch sử.
def get_backtest_service() -> BacktestService:
    return BacktestService()


# Cung cấp dịch vụ đánh giá chiến lược trên các cửa sổ thời gian liên tiếp.
def get_walk_forward_service() -> WalkForwardService:
    return WalkForwardService()


# Gom các dịch vụ cần cho dữ liệu tổng hợp trên Dashboard.
def get_dashboard_service() -> DashboardService:
    return DashboardService()


# Cung cấp dịch vụ theo dõi và làm việc với ba tầng dữ liệu.
def get_pipeline_service() -> PipelineService:
    return PipelineService()


# Nối endpoint trò chuyện với dịch vụ điều phối AI Agent và lịch sử hội thoại.
def get_agent_service() -> AgentService:
    return AgentService()
