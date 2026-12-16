"""Abstract object/file storage used by the lakehouse."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from io import BytesIO

import pandas as pd


# ABC quy định giao diện chung; backend cụ thể phải cài đặt các phương thức trừu tượng.
class StorageBackend(ABC):
    """Read/write Parquet datasets for Bronze, Silver, and Gold."""

    backend_name: str = "abstract"

    # Ghi một bảng vào layer và đường dẫn tương đối, trả về vị trí lưu trữ.
    @abstractmethod
    def write_parquet(self, layer: str, relative_path: str, frame: pd.DataFrame) -> str:
        """Persist a DataFrame as Parquet and return the storage path."""

    # Đọc một đối tượng Parquet thành DataFrame.
    @abstractmethod
    def read_parquet(self, layer: str, relative_path: str) -> pd.DataFrame:
        """Read a single Parquet object."""

    # Đọc toàn bộ các đối tượng Parquet có chung tiền tố.
    @abstractmethod
    def read_prefix(self, layer: str, prefix: str) -> pd.DataFrame:
        """Read and concatenate all Parquet files under a prefix."""

    # Đọc dữ liệu theo khoảng ngày; backend có thể ghi đè để bỏ qua phân vùng ngoài khoảng.
    def read_prefix_window(
        self,
        layer: str,
        prefix: str,
        since: date | None = None,
        until: date | None = None,
    ) -> pd.DataFrame:
        """Read the partitions of a prefix that can hold a date range.

        WHY THIS EXISTS
        ---------------
        A ten-year daily symbol is stored as ~121 monthly partitions. A
        request for "the last six months" needs six of them, and the
        other 115 are downloaded, parsed and thrown away. The request
        cost is therefore set by the symbol's HISTORY rather than by the
        window the caller asked for.

        The default implementation reads everything, so a backend that
        does not know how to skip partitions still behaves correctly -
        just not quickly.
        """
        # Cài đặt mặc định chưa lọc phân vùng: đọc đủ dữ liệu dù tốn I/O hơn.
        return self.read_prefix(layer, prefix)

    # Liệt kê khóa đối tượng theo layer và tiền tố.
    @abstractmethod
    def list_objects(self, layer: str, prefix: str = "") -> list[str]:
        """List object keys under a prefix."""

    # Điều kiện frames quyết định nhánh nào cung cấp giá trị trả về.
    def read_partitions(self, layer: str, keys: list[str]) -> pd.DataFrame:
        """Read every immutable object in a manifest or raise on failure."""
        frames = [self.read_parquet(layer, key) for key in keys]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    # Khi gọi object_times, giá trị truyền vào được gắn với layer, prefix theo chữ ký hàm.
    def object_times(self, layer: str, prefix: str) -> dict[str, pd.Timestamp]:
        """UTC storage timestamps for selecting immutable inputs at a cutoff."""
        raise NotImplementedError

    # Lấy dữ liệu từ tối đa hai khóa Parquet cuối theo thứ tự đường dẫn giảm dần.
    def read_newest_partition(self, layer: str, prefix: str) -> pd.DataFrame:
        """Read ONLY the newest Parquet partition(s) under a prefix.

        WHY THIS EXISTS
        ---------------
        A ten-year daily symbol is stored as ~121 monthly partitions. A
        caller that wants "the newest bar" - the market tape, the
        latest-price endpoint - only needs the LAST of them.

        Reading the whole history for that cost ~1 s per symbol and
        ~11.7 s for the ten-symbol tape, measured 14/11/2026. Reading
        the newest partition costs a listing plus one object download.

        The partition keys carry their period in the path
        (``year=2026/month=11/...``), so the lexicographic order of
        the keys IS the chronological order - the newest key is the
        newest data.

        TWO partitions are read, not one. The change percentage needs the
        PREVIOUS close, and on the first trading day of a month the
        newest partition holds a single bar - reading one partition
        would report a 0.00% change on a day the stock actually moved.
        The second partition supplies the previous session's close, so
        the figure is the same one the full history reports.

        Propagate listing and read errors. A partial response can otherwise
        make a failed read look like an older, successfully loaded history.
        """
        keys = [key for key in self.list_objects(layer, prefix) if key.endswith(".parquet")]
        return self.read_partitions(layer, sorted(keys)[-2:])

    # Các thao tác sau do backend cụ thể triển khai cho kiểm tra, metadata và thống kê.
    # Kiểm tra sự tồn tại của đối tượng tại đường dẫn trong layer.
    @abstractmethod
    def exists(self, layer: str, relative_path: str) -> bool:
        """Return True if the object exists."""

    # Ghi từ điển metadata dạng JSON và trả về vị trí lưu.
    @abstractmethod
    def write_json(self, layer: str, relative_path: str, payload: dict) -> str:
        """Persist a JSON metadata document."""

    # Đọc tài liệu JSON tại đường dẫn thành từ điển.
    @abstractmethod
    def read_json(self, layer: str, relative_path: str) -> dict:
        """Read a JSON metadata document."""

    # Đếm các đối tượng thuộc layer có khóa bắt đầu bằng tiền tố.
    @abstractmethod
    def count_objects(self, layer: str, prefix: str = "") -> int:
        """Count objects under a prefix."""

    # Trả thông tin trạng thái mặc định cho trang trạng thái hệ thống.
    def health(self) -> dict[str, str | bool]:
        """Return a status payload for the System Status page."""
        # Trạng thái mặc định chỉ báo tên backend và tính sẵn sàng.
        return {"backend": self.backend_name, "available": True}


# Chuyển DataFrame thành byte Parquet để lưu hoặc truyền qua bộ nhớ.
def dataframe_to_parquet_bytes(frame: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to Parquet bytes."""
    # BytesIO lưu dữ liệu nhị phân trong bộ nhớ thay vì tạo tệp tạm trên đĩa.
    buffer = BytesIO()
    # Không ghi index của pandas thành cột; lấy toàn bộ byte Parquet sau khi ghi.
    frame.to_parquet(buffer, engine="pyarrow", index=False)
    return buffer.getvalue()


# Khôi phục DataFrame từ nội dung Parquet dạng byte.
def parquet_bytes_to_dataframe(payload: bytes) -> pd.DataFrame:
    """Deserialize Parquet bytes into a DataFrame."""
    # Bọc byte thành luồng đọc được rồi giải mã Parquet bằng PyArrow.
    return pd.read_parquet(BytesIO(payload), engine="pyarrow")
