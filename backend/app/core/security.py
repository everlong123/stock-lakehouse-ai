"""Password hashing helpers. Never store plaintext passwords."""

from __future__ import annotations

from passlib.context import CryptContext


# Cấu hình bcrypt cho việc băm và kiểm tra mật khẩu.
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# Tạo giá trị băm để lưu mật khẩu dưới dạng có thể xác minh.
def hash_password(password: str) -> str:
    """Return a bcrypt hash for the given password."""
    # Từ chối mật khẩu rỗng trước khi tạo bản băm.
    if not password:
        raise ValueError("Password must not be empty.")
    return _pwd_context.hash(password)


# Kiểm tra mật khẩu nhập vào có khớp dữ liệu băm của tài khoản hay không.
def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    # Thiếu mật khẩu hoặc bản băm thì không thể xác thực.
    if not password or not password_hash:
        return False
    return _pwd_context.verify(password, password_hash)
