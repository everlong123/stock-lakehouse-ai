"""MinIO object storage backend."""

from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from io import BytesIO

import pandas as pd

from app.core.config import settings
from app.core.exceptions import StorageError
from app.core.logging_config import get_logger
from app.lakehouse.parquet_manager import filter_keys_by_window
from app.lakehouse.storage_base import (
    StorageBackend,
    dataframe_to_parquet_bytes,
    parquet_bytes_to_dataframe,
)

logger = get_logger(__name__)

LAYER_BUCKETS = {
    "bronze": settings.minio_bucket_bronze,
    "silver": settings.minio_bucket_silver,
    "gold": settings.minio_bucket_gold,
    "models": settings.minio_bucket_models,
    "backtests": settings.minio_bucket_backtests,
    "quality": settings.minio_bucket_silver,
    "silver_fundamentals": settings.minio_bucket_silver_fundamentals,
}

# How many partition files are downloaded in parallel by `read_prefix`.
# 8 keeps MinIO (single-node, local disk) comfortably busy without
# exhausting its connection pool.
# How many partitions to read in parallel.
#
# WHY 6 AND NOT 8: the refresh pass writes ~90 partition objects per minute,
# and MinIO resets connections when it is overloaded. Reading with 8 threads
# while 3 rebuild workers write 8 partitions each (24 concurrent writes)
# pushed the server over the edge - measured 22 connection resets during a
# 30-symbol browse on 2026-11-03.
#
# 6 keeps the read path fast (the partitions are small and latency-bound)
# while leaving the server room to accept the writes.
_READ_CONCURRENCY = int(os.getenv("MINIO_READ_CONCURRENCY", "6"))

# How many times a single partition read is retried after the server
# dropped the connection.
#
# WHY: the auto-refresh pass writes ~90 partition objects per minute, and
# that is enough to make MinIO reset connections. urllib3's own retry only
# covers status codes, so a transport-level ConnectionResetError used to
# fail the whole symbol read - and the connect timeout made each failure
# cost 10-30s. Measured 22 resets during a 30-symbol browse.
_READ_RETRIES = 3


# Phân loại lỗi kết nối bị đặt lại để xử lý giao tiếp với MinIO.
def _is_connection_reset(exc: Exception) -> bool:
    """True when the failure was a dropped connection rather than a real error."""
    text = str(exc).lower()
    return any(
        marker in text
        for marker in (
            "connectionreseterror",
            "connection reset",
            "forcibly closed",
            "connection aborted",
            "remotedisconnected",
            "broken pipe",
            "connectionerror",
        )
    )


# Lớp MinioStorageBackend gom các thao tác như write_parquet, read_parquet, read_prefix vào cùng một kiểu
# đối tượng.
class MinioStorageBackend(StorageBackend):
    """Store lakehouse datasets in MinIO buckets."""

    backend_name = "minio"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.client.
    def __init__(self, *, ensure_buckets: bool = True) -> None:
        try:
            from minio import Minio
        except ImportError as exc:
            raise StorageError("minio package is not installed.") from exc
        import urllib3

        # Larger pool so list_objects on different buckets can run in parallel
        # (the System Status page counts all 3 layers concurrently).
        #
        # The pool size has to cover the parallelism of the writers, not just
        # the readers. A rebuild worker touches Silver and Gold objects
        # concurrently, and with 16 rebuild workers a pool of 10 made every
        # worker log "Connection pool is full, discarding connection" - the
        # surplus connections were being thrown away and re-opened, which
        # turned into constant TCP churn and made the rebuild crawl.
        #
        # 64 is comfortably above the worst case (16 workers x ~3 concurrent
        # requests) while still leaving room for the read paths.
        #
        # The timeout is split: reads are quick (a parquet object is small), but
        # a WRITE of a month partition has to go through MinIO's disk while 12
        # other workers do the same. At 15s the write path started timing out
        # with "Read timed out" and the symbol was left half-rebuilt, so the
        # connect/read budget is generous enough to ride out that contention.
        #
        # The CONNECT timeout is short on purpose: MinIO runs on the same
        # host (127.0.0.1), so a fresh TCP connection takes milliseconds. A
        # 10s connect budget meant that every dropped connection (which the
        # refresh pass triggers regularly) stalled the read for 10s before
        # the retry even started - and with three attempts that turned one
        # unlucky partition into a 30s hang. 3s is still ~1000x the real
        # connect time and fails fast enough to matter.
        http_client = urllib3.PoolManager(
            timeout=urllib3.Timeout(connect=3, read=60),
            maxsize=64,
            block=True,
            retries=urllib3.util.retry.Retry(total=1, status_forcelist=(502, 503, 504)),
        )
        self.client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
            http_client=http_client,
        )
        if ensure_buckets:
            self._ensure_buckets()

    # Chuẩn bị các bucket cần cho ba tầng trước khi đọc và ghi.
    def _ensure_buckets(self) -> None:
        # Retry briefly: when the backend boots at the same time as the
        # MinIO container, MinIO can still be starting its data drive
        # pre-flight and refuses the first connections. Five attempts over
        # ~30s covers that window without holding up startup forever if
        # MinIO is genuinely down.
        import time

        last_error: Exception | None = None
        for attempt in range(5):
            try:
                for bucket in set(LAYER_BUCKETS.values()):
                    if not self.client.bucket_exists(bucket):
                        self.client.make_bucket(bucket)
                        logger.info("Created MinIO bucket %s", bucket)
                return
            except Exception as exc:
                last_error = exc
                if attempt < 4:
                    wait = 2 + attempt * 2  # 2, 4, 6, 8 seconds
                    logger.warning(
                        "MinIO ensure_buckets attempt %d/5 failed (%s); retrying in %ds",
                        attempt + 1,
                        exc,
                        wait,
                    )
                    time.sleep(wait)
        raise StorageError(
            f"Cannot initialize MinIO buckets after 5 attempts: {last_error}"
        ) from last_error

    # Lấy phần layer từ LAYER_BUCKETS làm kết quả.
    def _bucket(self, layer: str) -> str:
        if layer not in LAYER_BUCKETS:
            raise StorageError(f"Unknown lakehouse layer: {layer}")
        return LAYER_BUCKETS[layer]

    # Chuyển bảng thành Parquet rồi ghi vào bucket của tầng tương ứng.
    def write_parquet(self, layer: str, relative_path: str, frame: pd.DataFrame) -> str:
        payload = dataframe_to_parquet_bytes(frame)
        return self._put_bytes(layer, relative_path, payload, "application/octet-stream")

    # Chuyển kết quả của parquet_bytes_to_dataframe về nơi gọi hàm.
    def read_parquet(self, layer: str, relative_path: str) -> pd.DataFrame:
        payload = self._get_bytes(layer, relative_path)
        return parquet_bytes_to_dataframe(payload)

    # Chuyển kết quả của self.read_partitions về nơi gọi hàm.
    def read_prefix(self, layer: str, prefix: str) -> pd.DataFrame:
        keys = [key for key in self.list_objects(layer, prefix) if key.endswith(".parquet")]
        if not keys:
            return pd.DataFrame()
        return self.read_partitions(layer, keys)

    # Giới hạn phân vùng cần đọc theo khoảng thời gian.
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
        The symbol's history is split into ~121 monthly partitions, and
        a request for a six-month window needs six of them. Downloading
        the other 115 made the request cost scale with the symbol's
        HISTORY rather than with the window the caller asked for.

        The partition keys are listed first - that is one cheap metadata
        call - and then only the partitions that can overlap the window
        are downloaded.
        """
        keys = [key for key in self.list_objects(layer, prefix) if key.endswith(".parquet")]
        if not keys:
            return pd.DataFrame()
        if since is None and until is None:
            return self.read_partitions(layer, keys)
        selected = filter_keys_by_window(keys, since=since, until=until)
        if not selected:
            return pd.DataFrame()
        return self.read_partitions(layer, selected)

    # Đọc các đối tượng Parquet đã chọn và ghép thành một bảng.
    def read_partitions(self, layer: str, keys: list[str]) -> pd.DataFrame:
        """Download a set of partitions CONCURRENTLY and concatenate them."""
        # WHY CONCURRENTLY: a long-history symbol (e.g. AAPL, 2016-2026) is split into ~120
        # monthly parquet partitions. Reading them one after another meant ~120
        # sequential MinIO round-trips, which took 5s when idle and >100s while
        # the auto-refresh pass was hammering the same MinIO instance — long
        # enough for the frontend's 90s axios timeout to fire and the dashboard
        # to show "Yêu cầu mất quá lâu".
        #
        # The reads are independent and side-effect free, so a thread pool is
        # the right tool: it cuts the wall-clock to a handful of round-trips
        # without changing the result. The row order is restored afterwards so
        # the concatenated frame keeps the chronological order of `keys`.
        frames: list[pd.DataFrame | None] = [None] * len(keys)
        # Tạo nhóm luồng để xử lý song song. Khi rời khối with, Python chờ các tác vụ của nhóm hoàn tất.
        with ThreadPoolExecutor(max_workers=_READ_CONCURRENCY) as pool:
            futures = {
                pool.submit(self.read_parquet, layer, key): idx
                for idx, key in enumerate(keys)
            }
            for future in as_completed(futures):
                idx = futures[future]
                try:
                    frames[idx] = future.result()
                except Exception as exc:
                    raise StorageError(f"Cannot read complete {layer} history: {keys[idx]}") from exc
        # Trong biểu thức tạo usable, f lần lượt nhận từng phần tử của frames. Phần if giữ lại các phần tử
        # thỏa điều kiện.
        usable = [f for f in frames if f is not None and not f.empty]
        if not usable:
            return pd.DataFrame()
        return pd.concat(usable, ignore_index=True)

    # Duyệt objects, lần lượt đặt mỗi phần tử vào obj để tạo kết quả.
    def parquet_fingerprint(self, layer: str, prefix: str) -> str | None:
        """Change token only. Never substitute this for a Gold checksum."""
        from hashlib import sha256

        parts = []
        for obj in self.client.list_objects(self._bucket(layer), prefix=prefix, recursive=True):
            if obj.object_name.endswith(".parquet"):
                if not obj.etag:
                    return None
                parts.append((obj.object_name, obj.size, obj.etag))
        return sha256(repr(sorted(parts)).encode()).hexdigest() if parts else None

    def object_times(self, layer: str, prefix: str) -> dict[str, pd.Timestamp]:
        objects = self.client.list_objects(self._bucket(layer), prefix=prefix, recursive=True)
        return {obj.object_name: pd.Timestamp(obj.last_modified) for obj in objects}

    # Ở nhánh có return, duyệt objects, lần lượt đặt mỗi phần tử vào obj để tạo kết quả.
    def list_objects(self, layer: str, prefix: str = "") -> list[str]:
        bucket = self._bucket(layer)
        try:
            objects = self.client.list_objects(bucket, prefix=prefix, recursive=True)
            return [obj.object_name for obj in objects]
        except Exception as exc:
            raise StorageError(f"MinIO list failed: {exc}") from exc

    # Hỏi MinIO thông tin về một đối tượng để xác định đường dẫn tương ứng có tồn tại trong kho hay
    # không.
    def exists(self, layer: str, relative_path: str) -> bool:
        bucket = self._bucket(layer)
        try:
            self.client.stat_object(bucket, relative_path)
            return True
        except Exception as exc:
            from minio.error import S3Error

            if isinstance(exc, S3Error) and exc.code in {"NoSuchKey", "NoSuchObject"}:
                return False
            raise StorageError(f"Cannot determine whether {layer}/{relative_path} exists") from exc

    # Chuyển kết quả của self._put_bytes về nơi gọi hàm.
    def write_json(self, layer: str, relative_path: str, payload: dict) -> str:
        body = json.dumps(payload, indent=2, default=str).encode("utf-8")
        return self._put_bytes(layer, relative_path, body, "application/json")

    # Chuyển kết quả của json.loads về nơi gọi hàm.
    def read_json(self, layer: str, relative_path: str) -> dict:
        payload = self._get_bytes(layer, relative_path)
        return json.loads(payload.decode("utf-8"))

    # Chuyển kết quả của len về nơi gọi hàm.
    def count_objects(self, layer: str, prefix: str = "") -> int:
        return len(self.list_objects(layer, prefix))

    # Kiểm tra khả năng truy cập kho để báo trạng thái cho hệ thống.
    def health(self) -> dict[str, str | bool]:
        try:
            self.client.list_buckets()
            return {"backend": self.backend_name, "available": True}
        except Exception as exc:
            logger.warning("MinIO health check failed: %s", exc)
            return {"backend": self.backend_name, "available": False}

    # Vòng for lấy lần lượt từng phần tử trong range(3) và gán vào attempt để xử lý.
    def _put_bytes(self, layer: str, relative_path: str, payload: bytes, content_type: str) -> str:
        bucket = self._bucket(layer)
        # WHY A RETRY LOOP HERE
        # --------------------
        # MinIO resets connections when it is loaded, and the refresh pass
        # writes ~90 partition objects per minute, which is enough to trip
        # it. A reset during a write used to surface as a failed partition -
        # and because the concurrent writer only LOGGED that failure, the
        # symbol silently ended up with a truncated history (VCB lost 110 of
        # 202 Silver partitions this way, and nothing reported it).
        #
        # The write is idempotent: the same key is overwritten with the same
        # bytes, so retrying cannot corrupt anything.
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                self.client.put_object(
                    bucket,
                    relative_path,
                    BytesIO(payload),
                    length=len(payload),
                    content_type=content_type,
                )
                return f"{bucket}/{relative_path}"
            except Exception as exc:  # noqa: BLE001 - retried, then re-raised
                last_exc = exc
                if attempt < 2:
                    wait = 1 + attempt * 2  # 1s, 3s
                    logger.warning(
                        "MinIO put attempt %d/3 failed for %s (%s); retrying in %ds",
                        attempt + 1,
                        relative_path,
                        exc,
                        wait,
                    )
                    time.sleep(wait)
        raise StorageError(f"MinIO put failed for {relative_path}: {last_exc}") from last_exc

    # Vòng for lấy lần lượt từng phần tử trong range(1, _READ_RETRIES + 1) và gán vào attempt để xử lý.
    def _get_bytes(self, layer: str, relative_path: str) -> bytes:
        bucket = self._bucket(layer)
        last_exc: Exception | None = None
        # Retry a read that the server dropped mid-flight.
        #
        # WHY: MinIO resets connections when it is overloaded, and the
        # refresh pass writes ~90 partition objects per minute, which is
        # enough to trip it. urllib3's own retry only covers STATUS codes
        # (502/503/504) - a ConnectionResetError is a transport error and
        # was raised straight through to the caller, which failed the whole
        # symbol read.
        #
        # Measured on 2026-11-03: 22 connection resets during a 30-symbol
        # browse, and the read that hit one stalled for 30s (the connect
        # timeout) before failing the symbol outright.
        for attempt in range(1, _READ_RETRIES + 1):
            try:
                response = self.client.get_object(bucket, relative_path)
                try:
                    return response.read()
                finally:
                    response.close()
                    response.release_conn()
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt == _READ_RETRIES or not _is_connection_reset(exc):
                    break
                logger.debug(
                    "MinIO read %s reset (attempt %d/%d), retrying",
                    relative_path,
                    attempt,
                    _READ_RETRIES,
                )
        raise StorageError(f"MinIO get failed for {relative_path}: {last_exc}") from last_exc
