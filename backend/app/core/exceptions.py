"""Domain-specific exceptions used across the platform."""

# Trì hoãn đánh giá annotation để tham chiếu kiểu không cần được giải quyết ngay.
from __future__ import annotations


# Lớp lỗi chung lưu thông điệp và mã HTTP cho các lỗi đặc thù của hệ thống.
# Lớp lỗi chung để các nhóm chức năng trả thông tin lỗi theo cùng cấu trúc.
class StockLakehouseError(Exception):
    """Base exception for the platform."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.message, self.status_code.
    def __init__(self, message: str, status_code: int = 500) -> None:
        # Khởi tạo Exception chuẩn, đồng thời lưu thông điệp và mã phản hồi.
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# Lỗi nhà cung cấp dữ liệu thị trường được ánh xạ sang HTTP 502.
class DataSourceError(StockLakehouseError):
    """Raised when a market data provider fails."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=502)


# Dữ liệu đầu vào hoặc dữ liệu đã biến đổi không hợp lệ tương ứng HTTP 422.
class DataValidationError(StockLakehouseError):
    """Raised when incoming or transformed data fails validation."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=422)


# Lỗi thao tác lưu trữ lakehouse tương ứng HTTP 500.
class StorageError(StockLakehouseError):
    """Raised when lakehouse storage operations fail."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500)


# Lỗi thao tác MySQL tương ứng HTTP 503.
class DatabaseError(StockLakehouseError):
    """Raised when MySQL operations fail."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=503)


# Yêu cầu huấn luyện không thể thực hiện tương ứng HTTP 422, không phải lỗi máy chủ.
class ModelTrainingError(StockLakehouseError):
    """Raised when model training cannot complete.

    WHY 422 AND NOT 500
    -------------------
    Every reason this error is raised is a statement about the REQUEST, not
    about the server: the symbol holds no Gold data, the model family is not
    supported, or the stored history mixes price scales and cannot train a
    price-level model. None of them is a malfunction of the API, so none of
    them may be reported as one.

    The status code matters to the reader of the response: a 500 says "the
    server broke, retry", while a 422 says "this input cannot be trained,
    fix the input". On 18/11/2026 the scale-contamination refusal was
    reported as a 500, which is the wrong signal for a symbol that will
    never train until its history is re-ingested.
    """

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=422)


# Lỗi tạo dự báo tương ứng HTTP 400.
class PredictionError(StockLakehouseError):
    """Raised when a forecast cannot be produced."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


# Lỗi chạy kiểm định ngược tương ứng HTTP 400.
class BacktestError(StockLakehouseError):
    """Raised when a backtest cannot run."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


# Lỗi chung của tác tử AI tương ứng HTTP 500.
class AgentError(StockLakehouseError):
    """Raised when the AI agent cannot complete a request."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500)


# Tác tử vượt thời hạn; ghi đè mã kế thừa thành HTTP 504.
class AgentTimeoutError(AgentError):
    """Raised when an agent request exceeds its wall-clock deadline.

    Carries a 504 status so the API layer can return a proper Gateway
    Timeout response. The frontend then shows the server's message instead of
    its own generic "request took too long" text, which is far more useful
    because it says what to do next.
    """

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.status_code.
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.status_code = 504


# Phân biệt lỗi hết thời gian của chuỗi mô hình LLM với lỗi tác tử chung.
class LLMTimeoutError(AgentError):
    """Raised when every LLM candidate model failed to answer in time.

    Kept distinct from the generic :class:`AgentError` because a timeout is
    not worth the full retry budget: the same model chain will hang again, so
    the caller should fail over to the offline router quickly instead of
    spending another three attempts x N candidates on the socket.
    """

    # Trong thân hàm có lời gọi __init__(message).
    def __init__(self, message: str) -> None:
        super().__init__(message)


# Tài nguyên được yêu cầu không tồn tại tương ứng HTTP 404.
class NotFoundError(StockLakehouseError):
    """Raised when a requested resource is missing."""

    # Trong thân hàm có lời gọi __init__ trong khối xử lý.
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404)
