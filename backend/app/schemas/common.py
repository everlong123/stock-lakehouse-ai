"""Shared API envelope and helpers."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


# Bọc dữ liệu trả về trong cấu trúc chung có trạng thái và thông báo.
class APIResponse(BaseModel, Generic[T]):
    """Standard success/error envelope used by every endpoint."""

    success: bool = True
    data: T | None = None
    message: str | None = None


# Mô tả vị trí và kích thước của một trang kết quả.
class Pagination(BaseModel):
    limit: int = Field(default=100, ge=1, le=5000)
    offset: int = Field(default=0, ge=0)


# Tạo phản hồi thành công với cấu trúc chung.
def ok(data: Any, message: str | None = None) -> dict[str, Any]:
    return {"success": True, "data": data, "message": message}


# Tạo phản hồi thất bại để phía gọi nhận thông báo theo cùng cấu trúc.
def fail(message: str) -> dict[str, Any]:
    return {"success": False, "data": None, "message": message}
