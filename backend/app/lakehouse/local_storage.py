"""Local filesystem storage backend for offline demos."""

from __future__ import annotations

import json
from contextlib import contextmanager
from tempfile import NamedTemporaryFile
from datetime import date
from pathlib import Path

import pandas as pd

from app.core.config import settings
from app.core.exceptions import StorageError
from app.core.logging_config import get_logger
from app.lakehouse.parquet_manager import filter_keys_by_window
from app.lakehouse.storage_base import StorageBackend

logger = get_logger(__name__)

# Ánh xạ tên layer sang thư mục con dưới gốc lưu trữ cục bộ.
LAYER_FOLDERS = {
    "bronze": "bronze",
    "silver": "silver",
    "gold": "gold",
    "models": "models",
    "backtests": "backtests",
    "quality": "quality",
    # Secondary layers from specialised Lakehouse modules. Each lives under
    # its own subfolder so reads via ``read_prefix`` stay scoped.
    "silver_fundamentals": "silver_fundamentals",
}


# Trong thân hàm có lời gọi path.parent.mkdir trong khối xử lý.
@contextmanager
def _atomic_destination(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        yield temporary
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


# Backend lưu dữ liệu lakehouse thành tệp trong hệ thống tệp cục bộ.
class LocalStorageBackend(StorageBackend):
    """Store lakehouse datasets under backend/data."""

    backend_name = "local"

    # Khởi tạo thư mục gốc và các thư mục layer cần thiết.
    def __init__(self, root: Path | None = None) -> None:
        # Dùng root được truyền vào hoặc đường dẫn cấu hình; tạo sẵn các thư mục layer.
        self.root = root or settings.data_root_path
        for folder in LAYER_FOLDERS.values():
            (self.root / folder).mkdir(parents=True, exist_ok=True)

    # Ghép layer và đường dẫn được cung cấp thành đường dẫn trên máy.
    def _path(self, layer: str, relative_path: str) -> Path:
        # Từ chối layer không có trong ánh xạ trước khi ghép đường dẫn.
        if layer not in LAYER_FOLDERS:
            raise StorageError(f"Unknown lakehouse layer: {layer}")
        # Chuẩn hóa dấu phân cách để ghép đường dẫn tương đối trên các hệ điều hành.
        return self.root / LAYER_FOLDERS[layer] / relative_path.replace("\\", "/")

    # Ghi DataFrame thành tệp Parquet và trả đường dẫn tệp.
    def write_parquet(self, layer: str, relative_path: str, frame: pd.DataFrame) -> str:
        # Tạo thư mục cha rồi ghi Parquet; bọc lỗi bằng StorageError và giữ nguyên nguyên nhân.
        path = self._path(layer, relative_path)
        try:
            with _atomic_destination(path) as temporary:
                frame.to_parquet(temporary, engine="pyarrow", index=False)
        except Exception as exc:
            raise StorageError(f"Failed to write parquet {path}: {exc}") from exc
        # Ghi log số hàng sau khi lưu thành công, rồi trả đường dẫn dạng chuỗi.
        logger.debug("Wrote %s rows to %s", len(frame), path)
        return str(path)

    # Đọc một tệp Parquet trong layer thành DataFrame.
    def read_parquet(self, layer: str, relative_path: str) -> pd.DataFrame:
        path = self._path(layer, relative_path)
        # Báo lỗi rõ ràng khi tệp không tồn tại trước khi gọi pandas đọc.
        if not path.exists():
            raise StorageError(f"Parquet file not found: {path}")
        return pd.read_parquet(path, engine="pyarrow")

    # Đọc và nối các tệp Parquet dưới đường dẫn prefix.
    def read_prefix(self, layer: str, prefix: str) -> pd.DataFrame:
        base = self._path(layer, prefix)
        # Tìm đệ quy các tệp Parquet và sắp xếp để thứ tự đọc ổn định.
        files = sorted(base.rglob("*.parquet")) if base.exists() else []
        # Không tìm thấy tệp thì trả DataFrame rỗng.
        if not files:
            return pd.DataFrame()
        # Đọc từng tệp rồi nối các hàng, tạo lại chỉ số liên tục.
        frames = [pd.read_parquet(file, engine="pyarrow") for file in files]
        return pd.concat(frames, ignore_index=True)

    # Chỉ đọc các phân vùng có thể chứa dữ liệu trong khoảng ngày yêu cầu.
    def read_prefix_window(
        self,
        layer: str,
        prefix: str,
        since: date | None = None,
        until: date | None = None,
    ) -> pd.DataFrame:
        """Read only the partitions that can hold the requested window.

        WHY THIS EXISTS
        ---------------
        The symbol's history is split into monthly partitions, and a
        request for a six-month window needs six of them. Reading the
        other 115 made the request cost scale with the symbol's HISTORY
        rather than with the window the caller asked for.
        """
        # Không có giới hạn thời gian thì dùng đường đọc đầy đủ thông thường.
        if since is None and until is None:
            return self.read_prefix(layer, prefix)

        base = self._path(layer, prefix)
        # Tìm đệ quy các tệp Parquet và sắp xếp để thứ tự đọc ổn định.
        files = sorted(base.rglob("*.parquet")) if base.exists() else []
        # Không tìm thấy tệp thì trả DataFrame rỗng.
        if not files:
            return pd.DataFrame()

        # The local paths carry the same `year=.../month=.../` shape as
        # the object keys, so the same filter applies.
        # Chuyển đường dẫn thành khóa tương đối với layer để lọc theo năm/tháng.
        keys = [str(file.relative_to(self._path(layer, ""))).replace("\\", "/") for file in files]
        selected = filter_keys_by_window(keys, since=since, until=until)
        # Không có khóa phù hợp thì không cần đọc tệp.
        if not selected:
            return pd.DataFrame()
        # Tập hợp khóa giúp kiểm tra nhanh trước khi đọc các tệp được chọn.
        chosen = set(selected)
        # Trong biểu thức tạo frames, (file, key) lần lượt nhận từng phần tử của zip(files, keys). Phần if
        # giữ lại các phần tử thỏa điều kiện.
        frames = [
            pd.read_parquet(file, engine="pyarrow")
            for file, key in zip(files, keys)
            if key in chosen
        ]
        # Trả bảng rỗng nếu không có tệp được đọc; ngược lại nối các hàng.
        if not frames:
            return pd.DataFrame()
        return pd.concat(frames, ignore_index=True)

    # Liệt kê đường dẫn tệp theo tiền tố chuỗi tương đối với layer.
    def object_times(self, layer: str, prefix: str) -> dict[str, pd.Timestamp]:
        return {Path(key).relative_to(self._path(layer, "")).as_posix():
                pd.Timestamp(Path(key).stat().st_mtime_ns, unit="ns", tz="UTC")
                for key in self.list_objects(layer, prefix)}

    # Duyệt sorted(base.rglob('*')), lần lượt đặt mỗi phần tử vào path để tạo kết quả.
    def list_objects(self, layer: str, prefix: str = "") -> list[str]:
        """List the layer's files under ``prefix``.

        WHY THE PREFIX IS NOT TREATED AS A DIRECTORY
        ---------------------------------------------
        On MinIO a prefix is a plain string, so ``"symbol="`` matches every
        object whose key starts with it. On a filesystem there is no such
        thing: ``<root>/bronze/symbol=`` is not a directory, so treating
        the prefix as a path returned an EMPTY list. The quality gate then
        reported "the lakehouse holds no symbols" and audited NOTHING,
        without a single error.

        So the prefix is matched against each candidate path's own
        ``<layer>/``-relative form, which is what a prefix means on MinIO.
        """
        # Duyệt toàn layer vì prefix có thể chỉ là một phần tên, không phải thư mục.
        base = self._path(layer, "")
        # Layer chưa có thư mục thì không có đối tượng để liệt kê.
        if not base.exists():
            return []
        if prefix:
            # So khớp tiền tố với đường dẫn tương đối; kết quả trả đường dẫn đầy đủ.
            needle = prefix.replace("\\", "/")
            files = []
            # A terminated symbol prefix has an exact directory. Partial prefixes
            # still need string matching across siblings.
            search = base
            if needle.startswith("symbol=") and needle.count("/") == 1 and needle.endswith("/"):
                search = base / needle[:-1]
            for path in sorted(search.rglob("*")):
                # Bỏ thư mục; chỉ so khớp và trả về tệp.
                if not path.is_file():
                    continue
                relative = path.relative_to(base).as_posix()
                if relative.startswith(needle):
                    files.append(str(path))
            return files
        # Không có tiền tố thì trả tất cả tệp trong layer theo thứ tự đường dẫn.
        return [str(path) for path in sorted(base.rglob("*")) if path.is_file()]

    # Kiểm tra đường dẫn trong layer có tồn tại trên hệ thống tệp hay không.
    def exists(self, layer: str, relative_path: str) -> bool:
        return self._path(layer, relative_path).exists()

    # Tạo thư mục cha, ghi metadata JSON và trả đường dẫn tệp.
    def write_json(self, layer: str, relative_path: str, payload: dict) -> str:
        path = self._path(layer, relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Ghi JSON UTF-8 dễ đọc; giá trị không mã hóa trực tiếp được chuyển thành chuỗi.
        with _atomic_destination(path) as temporary:
            temporary.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        return str(path)

    # Đọc metadata JSON từ tệp trong layer.
    def read_json(self, layer: str, relative_path: str) -> dict:
        path = self._path(layer, relative_path)
        # Báo lỗi lưu trữ khi tệp JSON chưa tồn tại.
        if not path.exists():
            raise StorageError(f"JSON file not found: {path}")
        # Đọc chuỗi UTF-8 rồi phân tích JSON thành đối tượng Python.
        return json.loads(path.read_text(encoding="utf-8"))

    # Đếm các tệp có đường dẫn tương đối khớp tiền tố.
    def count_objects(self, layer: str, prefix: str = "") -> int:
        # Số đối tượng bằng số đường dẫn được liệt kê theo cùng tiền tố.
        return len(self.list_objects(layer, prefix))
