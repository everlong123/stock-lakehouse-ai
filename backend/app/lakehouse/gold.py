"""Gold layer: analytics-ready features and targets without look-ahead leakage."""

from __future__ import annotations

from datetime import date

import pandas as pd

from app.core.constants import CRYPTO_PAIRS
from app.core.exceptions import DataValidationError
from app.core.logging_config import get_logger
from app.features.feature_engineering import build_gold_features
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse import catalog, frame_cache, gold_schema
from app.lakehouse.parquet_manager import filter_keys_by_window, partitions_from, split_by_partition
from app.lakehouse.parallel_write import write_partitions_concurrently as _write_partitions_concurrently
from app.lakehouse.spark_session import get_spark_session, spark_enabled
from app.lakehouse.session import slice_window
from app.lakehouse.storage_base import StorageBackend
from app.lakehouse.storage_factory import get_storage_backend
from app.lakehouse.versioning import input_ranges, new_run_id, source_versions

logger = get_logger(__name__)


# Lớp GoldLayer gom các thao tác như transform, write, silver_changed vào cùng một kiểu đối tượng.
class GoldLayer:
    """Feature and target zone consumed by TA, ML, DL, backtesting, and dashboards."""

    layer_name = "gold"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.storage.
    def __init__(self, storage: StorageBackend | None = None) -> None:
        # Cho phép truyền kho dữ liệu riêng. Mặc định dùng kho đã cấu hình cho ứng dụng.
        self.storage = storage or get_storage_backend()
        self.snapshot, self.versions = catalog.pin()

    # Điều kiện bench is not None and (not bench.empty) quyết định nhánh nào cung cấp giá trị trả về.
    def _benchmark_frame(self) -> pd.DataFrame | None:
        from app.lakehouse.silver import SilverLayer

        bench = SilverLayer(storage=self.storage).read("^GSPC")

        return bench if bench is not None and not bench.empty else None

    # Biến bảng Silver thành bảng Gold bằng cách tính các cột đặc trưng dùng cho phân tích và dự báo.
    def transform(self, silver_frame: pd.DataFrame) -> pd.DataFrame:
        """Build Gold features. Spark is used for column-level transforms when enabled."""
        # Exclude the open UTC day before computing next-session targets.
        if not silver_frame.empty:
            crypto = silver_frame["symbol"].isin(CRYPTO_PAIRS)
            if crypto.any():
                today = pd.Timestamp.now(tz="UTC").normalize()
                settled = pd.to_datetime(silver_frame["timestamp"], utc=True) < today
                silver_frame = silver_frame.loc[~crypto | settled]
        if silver_frame.empty:
            raise DataValidationError("Silver frame is empty; cannot build Gold.")
        # Chỉ lấy phiên Spark khi được bật. Nếu không có phiên Spark thì tính trực tiếp bằng pandas.
        spark = get_spark_session() if spark_enabled() else None
        benchmark = self._benchmark_frame()
        if spark is not None:
            result = self._transform_spark(silver_frame, spark, benchmark)
        else:
            result = build_gold_features(silver_frame, market_index=benchmark)
        result.attrs["input_ranges"] = input_ranges(silver_frame)
        result.attrs["silver_inputs"] = source_versions(silver_frame, "silver_manifest")
        if benchmark is not None:
            result.attrs["benchmark_inputs"] = source_versions(benchmark, "silver_manifest")
        return result

    # Ghi dữ liệu Gold theo mã và phân vùng để những lần đọc sau tìm được đúng phần dữ liệu cần dùng.
    def write(self, gold_frame: pd.DataFrame, changed_since: date | None = None,
              run_id: str | None = None, *, candidate=False) -> dict:
        """Write Gold partitions for the symbols present in the frame.

        The partitions are written CONCURRENTLY - a 10-year daily symbol has
        ~121 monthly partitions, and writing them serially cost ~1.5s of
        MinIO round-trips per symbol. See `app/lakehouse/parallel_write.py`.

        WHY `changed_since` MATTERS
        --------------------------
        Features look backward, but next-session training targets also change
        on the bar immediately preceding the earliest changed session.
        Include that partition even across a month boundary. A full backfill
        replaces the entire partition map.

        The cached frame of every written symbol is dropped afterwards:
        the stored data has just changed, so the cached copy is stale.
        """
        # Tách bảng theo phân vùng rồi chọn các phân vùng cần ghi từ mốc thay đổi.
        if self.snapshot and not candidate:
            raise DataValidationError("Managed Gold requires a candidate and an approved batch.")
        paths = []
        version = new_run_id()
        for symbol, group in gold_frame.groupby("symbol"):
            current = f"{symbol_prefix(symbol)}_published.json"
            previous = {} if candidate and changed_since is None else self._published(symbol)
            group.attrs.pop("input_ranges", None)
            partitions = split_by_partition(group)
            # Tra 'partitions' trong previous. Nếu thiếu khóa, previous_keys nhận {}.
            previous_keys = previous.get("partitions", {})
            # Bootstrap legacy histories in full, then retain unchanged immutable keys.
            first = changed_since
            if first and previous_keys:
                days = pd.to_datetime(group["timestamp"], utc=True).dt.date
                earlier = days[days < first]
                if not earlier.empty:
                    first = earlier.max()
            # Python xét previous_keys rồi chỉ tính nhánh được chọn để gán cho selected.
            selected = partitions_from(partitions, first) if previous_keys else partitions
            selected = {k: rows for k, rows in partitions.items() if k in selected or k not in previous_keys}
            keys = dict(previous_keys) if changed_since else {}
            if symbol in CRYPTO_PAIRS:
                # An older version may only have a forming candle in the new month.
                # Trong biểu thức tạo keys, (key, path) lần lượt nhận từng phần tử của keys.items(). Phần
                # if giữ lại các phần tử thỏa điều kiện.
                keys = {key: path for key, path in keys.items() if key in partitions}
            archive = {}
            for key, rows in selected.items():
                keys[key] = f"_versions/{version}/{key}"
                archive[keys[key]] = rows
            _write_partitions_concurrently(self.storage, "gold", archive)
            if candidate:
                paths.extend(archive)
            else:
                paths.extend(_write_partitions_concurrently(self.storage, "gold", selected))
            manifest = {
                "wilder": gold_frame.attrs.get("wilder"),
                "contract": gold_frame.attrs.get("contract"),
                "version": version,
                "run_id": run_id or version,
                "partitions": keys,
                "input_ranges": gold_frame.attrs.get("input_ranges", {}).get(symbol, []),
                "silver_inputs": gold_frame.attrs.get("silver_inputs"),
                "benchmark_inputs": gold_frame.attrs.get("benchmark_inputs"),
            }
            self.storage.write_json("gold", f"_manifests/{version}/{symbol}.json", manifest)
            if not candidate:
                self.storage.write_json("gold", current, manifest)
                self.storage.write_json("gold", f"_committed/{version}/{symbol}.json", manifest)
        # Bỏ bản sao trong bộ nhớ sau khi ghi để lần đọc tiếp theo lấy kết quả mới.
        self._invalidate_written(gold_frame)
        return {"paths": paths, "records": int(len(gold_frame)), "data_version": version}

    # Xóa bản lưu tạm của những mã vừa ghi để lần đọc tiếp theo thấy dữ liệu mới.
    def _invalidate_written(self, gold_frame: pd.DataFrame) -> None:
        """Drop the cached frames of the symbols this write touched."""
        if "symbol" not in gold_frame.columns:
            return
        # Chỉ làm mới dữ liệu trong bộ nhớ của các mã có trong lần ghi. Mỗi mã được xử lý một lần.
        for symbol in gold_frame["symbol"].dropna().unique():
            self.invalidate_cache(str(symbol))

    # Đọc tệp ghi phiên bản Gold đang được công bố cho mã. Cặp ngoặc {} tạo từ điển rỗng nếu chưa có tệp.
    def _published(self, symbol: str) -> dict:
        if self.snapshot:
            version = self.versions.get(symbol.upper())
            if not version:
                raise DataValidationError(f"{symbol}: outside approved snapshot {self.snapshot}")
            return self.storage.read_json("gold", f"_manifests/{version}/{symbol.upper()}.json")
        key = f"{symbol_prefix(symbol)}_published.json"
        return self.storage.read_json("gold", key) if self.storage.exists("gold", key) else {}

    # So phiên bản đầu vào Silver với bản ghi của lần dựng Gold để biết Gold cần được dựng lại hay không.
    def silver_changed(self, symbol: str) -> bool:
        manifest = self._published(symbol)
        if not manifest:
            return True
        marker = f"{symbol_prefix(symbol)}_quality.json"
        if not self.storage.exists("silver", marker):
            return False
        generation = self.storage.read_json("silver", marker).get("silver_manifest")
        inputs = manifest.get("silver_inputs") or {}
        return bool(generation and generation not in inputs.get("versions", []))

    # Dùng danh sách đường dẫn trong bản mô tả phiên bản để đọc đúng các phân vùng, sau đó gắn số phiên
    # bản vào bảng kết quả.
    def _read_manifest(self, manifest: dict, keys: list[str]) -> pd.DataFrame:
        partitions = manifest["partitions"]
        frame = self.storage.read_partitions("gold", [partitions[key] for key in keys])
        frame = self._ordered(frame)
        frame.attrs.pop("contract", None)
        frame.attrs.pop("wilder", None)
        if not frame.empty and manifest.get("contract"):
            gold_schema.verify(frame, manifest["contract"])
            frame.attrs["contract"] = manifest["contract"]
            frame.attrs["wilder"] = manifest.get("wilder") if len(keys) == len(partitions) else None
        frame.attrs["data_version"] = manifest["version"]
        if self.snapshot and manifest["version"] in self.versions.values():
            frame.attrs["snapshot_id"] = self.snapshot
        return frame

    # Bỏ cột trùng tên, đổi dấu thời gian về UTC rồi sắp xếp các dòng theo thời gian và đánh lại số thứ
    # tự.
    @staticmethod
    def _ordered(frame: pd.DataFrame) -> pd.DataFrame:
        if frame.empty:
            return frame
        frame = frame.loc[:, ~frame.columns.duplicated()].copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
        return frame.sort_values("timestamp").reset_index(drop=True)

    # Đọc đúng bản Gold đã lưu cùng mô hình để có thể tái hiện dữ liệu dùng cho dự báo cũ.
    def read_version(self, symbol: str, version: str, *, last_partition_only: bool = False,
                     since: date | None = None, until: date | None = None) -> pd.DataFrame:
        """Replay exactly the inputs referenced by a model or forecast."""
        manifest = self.storage.read_json("gold", f"_manifests/{version}/{symbol.upper()}.json")
        keys = filter_keys_by_window(sorted(manifest["partitions"]), since, until)
        frame = self._read_manifest(manifest, keys[-1:] if last_partition_only else keys)
        if since or until:
            frame.attrs.pop("wilder", None)
            return slice_window(frame, since, until)
        return frame

    # Chuẩn hóa thứ tự dòng của bảng cũ và cập nhật đặc trưng thị trường khi bảng có cột market_return.
    def _legacy_frame(self, frame: pd.DataFrame) -> pd.DataFrame:
        frame = self._ordered(frame)
        if "market_return" in frame:
            from app.features.macro_features import add_market_asof_features

            frame = add_market_asof_features(frame, self._benchmark_frame())
        return frame

    # Lấy bảng Gold của mã được hỏi. Bảng này có giá cùng các cột tính thêm phục vụ phân tích.
    def read(self, symbol: str) -> pd.DataFrame:
        manifest = self._published(symbol)
        if not manifest:
            return self._legacy_frame(self.storage.read_prefix("gold", symbol_prefix(symbol)))
        cached = frame_cache.get_cached("gold", symbol)
        if cached is not None and cached.attrs.get("data_version") == manifest["version"] and cached.attrs.get("snapshot_id") == self.snapshot:
            return cached
        frame = self._read_manifest(manifest, sorted(manifest["partitions"]))
        frame_cache.put_cached("gold", symbol, frame)
        return frame

    # Đọc phần dữ liệu Gold của mã trong khoảng ngày yêu cầu.
    def read_window(self, symbol: str, since: date | None = None,
                    until: date | None = None) -> pd.DataFrame:
        if since is None and until is None:
            return self.read(symbol)
        manifest = self._published(symbol)
        if manifest:
            keys = filter_keys_by_window(sorted(manifest["partitions"]), since, until)
            frame = self._read_manifest(manifest, keys)
        else:
            frame = self._legacy_frame(self.storage.read_prefix_window(
                "gold", symbol_prefix(symbol), since=since, until=until
            ))
        return slice_window(frame, since, until)

    # Lấy dữ liệu ở các phân vùng Gold mới nhất của một mã để tìm giá gần nhất.
    def read_newest(self, symbol: str) -> pd.DataFrame:
        manifest = self._published(symbol)
        if manifest:
            return self._read_manifest(manifest, sorted(manifest["partitions"])[-2:])
        return self._legacy_frame(self.storage.read_newest_partition("gold", symbol_prefix(symbol)))

    # Bỏ bản Gold của mã đang lưu trong bộ nhớ tạm. Lần đọc sau sẽ lấy dữ liệu từ kho.
    def invalidate_cache(self, symbol: str) -> None:
        """Drop the symbol's cached frame after it was rewritten."""
        # Xóa mục trong bộ nhớ đệm của một mã thuộc tầng Gold.
        frame_cache.invalidate_cached(self.layer_name, symbol)

    # Đếm đối tượng đã lưu trong kho. Một tệp Parquet có thể chứa nhiều dòng giá của cùng một mã.
    def record_count(self, symbol: str | None = None) -> int:
        """Count stored objects without downloading/parsing parquet payloads."""
        # Có mã thì đếm tệp của mã đó. Tiền tố rỗng dùng để đếm tệp trong cả tầng.
        prefix = symbol_prefix(symbol) if symbol else ""
        return int(self.storage.count_objects(self.layer_name, prefix))

    # Tìm dấu thời gian mới nhất đã lưu của mã qua các phân vùng gần đây.
    def latest_timestamp(self, symbol: str) -> pd.Timestamp | None:
        """Return the newest stored timestamp for ``symbol`` without a full read.

        Mirrors `BronzeLayer.latest_timestamp`. The auto-refresh uses this to decide
        whether to rebuild Silver/Gold when Bronze has not received new rows but the
        Silver/Gold watermark is nevertheless behind Bronze's.
        """
        frame = self.read_newest(symbol)
        return None if frame.empty else frame["timestamp"].max()

    # Dùng Spark chuẩn hóa kiểu số rồi gọi lại hàm tính đặc trưng theo cửa sổ thời gian.
    def _transform_spark(self, frame: pd.DataFrame, spark, benchmark: pd.DataFrame | None) -> pd.DataFrame:
        """Apply Spark numeric casting then reuse Pandas feature builder for window features."""
        from pyspark.sql import functions as F
        from pyspark.sql.types import DoubleType, StringType, TimestampType

        # Dùng Spark để thống nhất chữ hoa của mã và kiểu dữ liệu thời gian, giá, khối lượng.
        sdf = spark.createDataFrame(frame)
        sdf = sdf.withColumn("symbol", F.upper(F.col("symbol").cast(StringType())))
        sdf = sdf.withColumn("timestamp", F.col("timestamp").cast(TimestampType()))
        for col in ["open", "high", "low", "close", "adj_close", "volume"]:
            sdf = sdf.withColumn(col, F.col(col).cast(DoubleType()))
        # Đưa dữ liệu về pandas sau khi sắp xếp, rồi dùng chung hàm tính đặc trưng với luồng không Spark.
        pandas_frame = sdf.orderBy("symbol", "timestamp").toPandas()
        pandas_frame["timestamp"] = pd.to_datetime(pandas_frame["timestamp"], utc=True)
        return build_gold_features(pandas_frame, market_index=benchmark)
