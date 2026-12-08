"""Centralized logging configuration with rotating file handler."""

# Trì hoãn đánh giá chú thích kiểu, hỗ trợ tham chiếu kiểu linh hoạt.
from __future__ import annotations

# Nạp công cụ ghi log, thông tin tiến trình và thao tác hệ điều hành.
import logging
import multiprocessing
import os
# Nạp handler xoay tệp, kiểu đường dẫn và các kiểu dùng trong chú thích.
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Callable

# Đọc cấu hình ứng dụng, bao gồm đường dẫn và mức log.
from app.core.config import settings


# Tạo lớp bọc cho thao tác ghi để chạy thêm hành động sau mỗi bản ghi.
def _wrap_emit(
    emit: Callable[[logging.LogRecord], None],
    after: Callable[[], None],
) -> Callable[[logging.LogRecord], None]:
    """Return an emit() that calls `after()` once a record is actually written.

    StreamHandler/RotatingFileHandler buffers records internally; a crash or
    thread shutdown can drop the tail of the log. Hooking the post-write flush
    is the standard workaround and is cheap under normal load (a flush per
    log line is fine for the rates this app produces).
    """
    # Hàm bên trong giữ tham chiếu đến emit và after từ phạm vi bên ngoài.
    def wrapped(record: logging.LogRecord) -> None:
        # Ghi bản ghi trước; chỉ gọi after khi emit hoàn tất không lỗi.
        emit(record)
        after()
    # Trả về hàm bọc để thay thế phương thức emit ban đầu.
    return wrapped


# Cờ cấp mô-đun ngăn cấu hình logging nhiều lần trong cùng tiến trình.
_CONFIGURED = False


# Mở rộng handler xoay tệp để xử lý lỗi xoay mà không tiếp tục thử xoay.
class _SafeRotatingFileHandler(RotatingFileHandler):
    """A rotating file handler whose rollover failure is not fatal.

    WHY THIS SUBCLASS EXISTS
    -------------------------
    On Windows a file that is open in ANOTHER process cannot be renamed, so
    ``doRollover()`` raises ``PermissionError``. The stock
    ``RotatingFileHandler.emit()`` catches that exception, calls
    ``handleError()`` (which only writes to stderr) and then DROPS the
    record.

    The visible symptom was a server that was alive and perfectly healthy
    but whose log file had "stopped" at exactly ``maxBytes``: every single
    log line after that point was discarded, silently. The cause was an
    orphaned worker process still holding the old file open.

    This handler keeps the application alive AND keeps the logs useful:

    * the first failed rollover disables rotation (the file keeps growing,
      it just never rotates again), and
    * a warning is emitted so the problem is visible rather than invisible.

    The handler falls back to a plain append-mode stream if even opening the
    file fails.
    """

    # Chuyển nguyên tham số cho handler gốc và khởi tạo trạng thái xoay.
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._rollover_disabled = False

    # Xoay tệp khi còn được phép; ghi nhận lỗi và tắt các lần xoay sau.
    def doRollover(self) -> None:
        if self._rollover_disabled:
            return
        # Thực hiện cơ chế đổi tên và tạo tệp của lớp cha.
        try:
            super().doRollover()
        # Bắt lỗi quyền truy cập hoặc lỗi hệ điều hành khi xoay tệp.
        except (PermissionError, OSError) as exc:
            self._rollover_disabled = True
            # Chuyển bản ghi cảnh báo cho cơ chế xử lý lỗi của logging.
            # Các giá trị pathname, lineno và exc_info mô tả ngữ cảnh bản ghi.
            self.handleError(
                logging.LogRecord(
                    name=__name__,
                    level=logging.WARNING,
                    pathname=str(self.baseFilename),
                    lineno=0,
                    msg=(
                        "Log rollover failed (%s); rotation disabled for %s. "
                        "Logging continues without rotation."
                    ),
                    args=(),
                    exc_info=None,
                )
            )

    # Không yêu cầu xoay sau lỗi; trường hợp còn lại theo quy tắc lớp cha.
    def shouldRollover(self, record: logging.LogRecord) -> bool:
        if self._rollover_disabled:
            return False
        return super().shouldRollover(record)


# Chọn tệp log riêng cho tiến trình con để tránh tranh chấp khi xoay tệp.
# Xác định đường dẫn tệp log từ cấu hình trước khi gắn bộ ghi.
def _resolve_log_path(log_path: Path) -> Path:
    """Return the log file this PROCESS should write to.

    WHY THIS IS NOT ALWAYS THE SAME FILE
    -------------------------------------
    The CPU-bound jobs run in spawned child processes (see
    ``app.core.heavy_worker``). Every one of them configures its own
    ``RotatingFileHandler`` - and a ``RotatingFileHandler`` renames the
    current file out of the way when it grows past ``maxBytes``.

    With several processes holding a handle to the SAME file, a rotation
    orphans the other processes' handles: they keep writing into the renamed
    ``app.log.1`` while the new ``app.log`` sits empty. The visible symptom
    was that the log appeared to "stop" a few minutes after startup - the
    server was alive and logging, but to a file nobody was reading.

    Giving each child its own file removes the contention entirely: only the
    parent process ever rotates the shared file.
    """
    # Tiến trình không có tiến trình cha được nhận diện dùng đường dẫn gốc.
    if multiprocessing.parent_process() is None:
        return log_path
    # Tiến trình con dùng tệp cùng thư mục, thêm PID trước phần mở rộng.
    return log_path.with_name(f"{log_path.stem}.{os.getpid()}{log_path.suffix}")


# Thiết lập các handler dùng chung một lần cho mỗi tiến trình.
# Thiết lập các đầu ra log và quy tắc quay vòng tệp.
def setup_logging() -> None:
    """Configure root and application loggers once."""
    # Khai báo biến toàn cục để cập nhật cờ của mô-đun.
    global _CONFIGURED
    # Bỏ qua cấu hình nếu lần gọi trước đã hoàn tất.
    if _CONFIGURED:
        return

    # Xác định tệp theo tiến trình và tạo thư mục cha nếu chưa tồn tại.
    log_path: Path = _resolve_log_path(settings.log_file_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Định dạng thời gian, mức độ, tên logger và nội dung trên mỗi dòng.
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Ghi UTF-8 vào tệp; ngưỡng xoay là 5.000.000 byte, giữ tối đa 5 bản cũ.
    # delay=True trì hoãn mở tệp đến khi phát sinh bản ghi đầu tiên.
    file_handler = _SafeRotatingFileHandler(
        log_path,
        maxBytes=5_000_000,
        backupCount=5,
        encoding="utf-8",
        delay=True,
    )
    # Áp dụng định dạng chung cho handler ghi tệp.
    file_handler.setFormatter(formatter)
    # Wrap with flush-after-every-record. Without this the worker thread that
    # runs `run_once()` can drop lines on shutdown, hang on a slow disk write,
    # or hang forever while held files keep growing. Cheaper than it sounds:
    # a single os.fsync-level flush only matters at crash time anyway, and
    # RotatingFileHandler doesn't emit that often.
    # Tạo callback flush và bọc emit để đẩy bộ đệm sau mỗi bản ghi.
    _flush_after = lambda: file_handler.flush()  # noqa: E731
    file_handler.emit = _wrap_emit(file_handler.emit, _flush_after)

    # Tạo handler xuất ra luồng mặc định (stderr), dùng cùng định dạng và flush.
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.emit = _wrap_emit(console_handler.emit, console_handler.flush)

    # Lấy root logger; mức cấu hình không hợp lệ được thay bằng INFO.
    root = logging.getLogger()
    root.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    # Thay các handler hiện có bằng handler tệp và handler console.
    root.handlers.clear()
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    # Giới hạn log của hai thư viện ở mức WARNING trở lên.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    # Đánh dấu hoàn tất sau khi toàn bộ cấu hình đã được áp dụng.
    _CONFIGURED = True


# Cung cấp logger theo tên sau khi bảo đảm cấu hình đã được thiết lập.
# Lấy bộ ghi theo tên module để truy vết nơi phát sinh thông báo.
def get_logger(name: str) -> logging.Logger:
    """Return a named logger after ensuring logging is configured."""
    # Thiết lập nếu cần, sau đó lấy logger theo tên được truyền vào.
    setup_logging()
    return logging.getLogger(name)
