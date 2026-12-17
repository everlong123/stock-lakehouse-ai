"""ORM models."""

# Tập hợp các mô hình ORM để cấu hình ánh xạ và tạo migration có thể thấy các bảng.
from app.database.models.agent_conversation import AgentConversation, AgentQualityDaily
from app.database.models.backtest_run import BacktestRun
from app.database.models.model_run import ModelRun
from app.database.models.pipeline_run import PipelineRun
from app.database.models.prediction import Prediction
from app.database.models.prediction_revision import PredictionRevision
from app.database.models.user import User

__all__ = [
    "User",
    "PipelineRun",
    "ModelRun",
    "BacktestRun",
    "AgentConversation",
    "AgentQualityDaily",
    "Prediction",
    "PredictionRevision",
]
