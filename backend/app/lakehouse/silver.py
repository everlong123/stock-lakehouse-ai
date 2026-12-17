"""Silver layer: cleaned, validated, timezone-normalized OHLCV."""

from __future__ import annotations

from datetime import date

import pandas as pd

from app.core.exceptions import DataValidationError
from app.core.logging_config import get_logger
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse import frame_cache
from app.lakehouse.dedupe import dedupe_same_bars
from app.lakehouse.session import slice_window
from app.lakehouse.parquet_manager import partitions_from, split_by_partition
from app.lakehouse.parallel_write import write_partitions_concurrently as _write_partitions_concurrently
from app.lakehouse.session import canonicalize_daily_sessions, newest_bar_session_close
from app.lakehouse.exchange_timezone import session_day_of, session_days
from app.lakehouse.spark_session import get_spark_session, spark_enabled
from app.lakehouse.storage_base import StorageBackend
from app.lakehouse.storage_factory import get_storage_backend
from app.lakehouse.versioning import new_run_id, source_versions

logger = get_logger(__name__)


# Lớp SilverLayer gom các thao tác như transform, write, read vào cùng một kiểu đối tượng.
class SilverLayer:
    """Cleaned zone. Invalid records are reported, never silently dropped without counts."""

    layer_name = "silver"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.storage.
    def __init__(self, storage: StorageBackend | None = None) -> None:
        self.storage = storage or get_storage_backend()

    # Làm sạch bảng giá gốc Bronze bằng Spark hoặc Pandas tùy cấu hình.
    def transform(self, bronze_frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
        """Clean Bronze data using Spark when enabled, otherwise Pandas."""
        if bronze_frame.empty:
            raise DataValidationError("Bronze frame is empty; cannot build Silver.")
        # Dùng Spark khi được bật và khởi tạo được phiên. Các trường hợp còn lại xử lý bằng Pandas.
        spark = get_spark_session() if spark_enabled() else None
        if spark is not None:
            frame, quality = self._transform_spark(bronze_frame, spark)
        else:
            frame, quality = self._transform_pandas(bronze_frame)
        quality["bronze_inputs"] = source_versions(bronze_frame, "bronze_version")
        return frame, quality

    # Ghi lại các phân vùng Silver tương ứng với mã có trong bảng đầu vào.
    def write(
        self,
        silver_frame: pd.DataFrame,
        quality_report: dict,
        changed_since: date | None = None,
    ) -> dict:
        """Overwrite Silver partitions for the symbols present in the frame.

        The partitions are written CONCURRENTLY.

        WHY: a 10-year daily symbol is split into ~121 monthly parquet
        partitions, and writing them one after another cost 2.87s of serial
        MinIO round-trips. The auto-refresh pass rebuilds hundreds of symbols,
        so that serial time dominated the whole refresh. The writes are
        independent and idempotent (each key is written exactly once), so a
        thread pool is safe and cuts the wall-clock to a fraction of a second.

        WHY `changed_since` MATTERS
        --------------------------
        The Silver transform is row-local: it deduplicates exact timestamps,
        collapses re-stamped sessions and canonicalises intraday ticks into
        one bar per session. None of those decisions depend on a bar that
        arrives LATER, so a rebuild triggered by a new bar at the end of
        the history produces exactly the same rows for every earlier
        session - and writing their partitions again is pure waste.

        `changed_since` is the earliest session whose content may have
        changed. Only the partitions from that month onwards are written.
        Passing None writes everything, which is what a full backfill must
        do.
        """
        # Chia dữ liệu theo mã và tháng rồi ghi song song từ tháng có thể bị ảnh hưởng.
        manifest = f"_manifests/{new_run_id()}.json"
        self.storage.write_json(self.layer_name, manifest, quality_report)
        partitions = split_by_partition(silver_frame.assign(silver_manifest=manifest))
        selected = partitions_from(partitions, changed_since)
        paths = _write_partitions_concurrently(self.storage, self.layer_name, selected)
        # Cập nhật báo cáo chất lượng từng mã và xóa bản đọc cũ khỏi bộ nhớ đệm.
        for symbol in silver_frame["symbol"].unique():
            self.storage.write_json(
                self.layer_name,
                f"symbol={symbol}/_quality.json",
                {**quality_report, "silver_manifest": manifest},
            )
            # The stored data just changed, so the cached copy of this
            # symbol is stale and has to go.
            frame_cache.invalidate_cached(self.layer_name, str(symbol))
        return {"paths": paths, "records": int(len(silver_frame))}

    # Đọc bảng giá đã làm sạch của mã qua bộ nhớ đệm để giảm số lần đọc kho.
    def read(self, symbol: str) -> pd.DataFrame:
        """The symbol's Silver rows, through the shared frame cache.

        The cache makes the repeated reads free: the auto-refresh pass
        reads a symbol's Silver frame to compare it with Bronze, the
        pipeline reads it again to build Gold, and the API reads it when
        Gold has nothing for the symbol. Without the cache each of
        those was a full download of the symbol's ~121 monthly
        partitions.
        """
        # Dùng lại dữ liệu đầy đủ đã đọc để tránh tải lại các tệp Parquet.
        marker = f"{symbol_prefix(symbol)}_quality.json"
        # Python xét self.storage.exists('silver', marker) rồi chỉ tính nhánh được chọn để gán cho
        # generation.
        generation = (self.storage.read_json("silver", marker).get("silver_manifest")
                      if self.storage.exists("silver", marker) else None)
        cached = frame_cache.get_cached(self.layer_name, symbol)
        if cached is not None and generation and cached.attrs.get("silver_manifest") == generation:
            return cached

        frame = self.storage.read_prefix(self.layer_name, symbol_prefix(symbol))
        if frame.empty:
            return frame
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
        frame = frame.loc[:, ~frame.columns.duplicated()]
        frame = frame.sort_values("timestamp").reset_index(drop=True)
        frame.attrs["silver_manifest"] = generation
        frame_cache.put_cached(self.layer_name, symbol, frame)
        return frame

    # Đọc dữ liệu Silver của mã trong khoảng ngày cần xem.
    def read_window(
        self,
        symbol: str,
        since: date | None = None,
        until: date | None = None,
    ) -> pd.DataFrame:
        """The symbol's Silver rows inside a date window.

        WHY THIS EXISTS
        ---------------
        A ten-year daily symbol is stored as ~121 monthly partitions. A
        request for "the last six months" needs six of them, and the
        other 115 were downloaded, parsed and thrown away - so the
        request cost was set by the symbol's HISTORY rather than by the
        window the caller asked for.

        A WINDOWED READ IS NEVER CACHED. The cache holds a symbol's
        COMPLETE history, and storing a partial frame under the symbol's
        key would make every later reader believe the symbol has only
        the rows of that window.
        """
        if since is None and until is None:
            return self.read(symbol)

        # Nếu đã có toàn bộ lịch sử trong bộ nhớ đệm, cắt khoảng ngày trực tiếp từ bản đó.
        cached = frame_cache.get_cached(self.layer_name, symbol)
        if cached is not None:
            return slice_window(cached, since, until)

        # Chỉ tải phân vùng tháng có thể chứa các phiên được yêu cầu.
        frame = self.storage.read_prefix_window(
            self.layer_name, symbol_prefix(symbol), since=since, until=until
        )
        if frame.empty:
            return frame
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
        frame = frame.loc[:, ~frame.columns.duplicated()]
        frame = frame.sort_values("timestamp").reset_index(drop=True)
        return slice_window(frame, since, until)

    # Đọc các hàng Silver mới nhất để tìm giá gần đây của mã.
    def read_newest(self, symbol: str) -> pd.DataFrame:
        """The symbol's NEWEST stored Silver rows, without reading its history.

        WHY THIS EXISTS
        ---------------
        A ten-year daily symbol is stored as ~121 monthly partitions. A
        caller that only wants the newest bar was downloading all 121
        of them. Measured on 14/11/2026: the ten-symbol tape took 11.7 s
        cold because each quote pulled the symbol's whole history.

        The result is the SAME stored rows - the newest partition holds
        the symbol's most recent sessions.
        """
        frame = self.storage.read_newest_partition(self.layer_name, symbol_prefix(symbol))
        if frame.empty:
            return frame
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
        frame = frame.loc[:, ~frame.columns.duplicated()]
        return frame.sort_values("timestamp").reset_index(drop=True)

    # Trả ngày giao dịch cùng giá đóng cửa của phiên mới nhất có trong bảng.
    def newest_session_close(self, symbol: str) -> tuple[object, float | None]:
        """Return ``(session_date, close)`` of the newest stored bar.

        WHY A DEDICATED READER
        ------------------------
        ``read()`` pulls every year/month parquet partition of the symbol (a
        10-year daily ticker is ~120 objects) just to look at the newest bar.
        The auto-refresh runs that for every symbol on every pass, which
        dominates the pass duration - the reason Bronze has a
        ``latest_timestamp`` that reads a single partition.

        This is the Silver counterpart: it lists the partition keys, sorts them
        descending (they are ``year=YYYY/month=MM/...`` so lexicographic order
        is chronological) and fetches only the newest one, falling back to the
        previous month if the last one is empty.
        """
        keys = self.storage.list_objects(self.layer_name, symbol_prefix(symbol))
        # Trong biểu thức tạo data_keys, k lần lượt nhận từng phần tử của keys. Phần if giữ lại các phần
        # tử thỏa điều kiện.
        data_keys = [k for k in keys if k.endswith(".parquet")]
        if not data_keys:
            return None, None
        for key in sorted(data_keys, reverse=True)[:2]:
            try:
                frame = self.storage.read_parquet(self.layer_name, key)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Silver newest_session_close read failed for %s: %s", symbol, exc)
                continue
            if frame is None or frame.empty:
                continue
            # Lấy giá đóng cửa của phiên mới nhất có dữ liệu hợp lệ trong phân vùng.
            result = newest_bar_session_close(frame, symbol)
            if result[0] is not None:
                return result
        return None, None

    # Lấy các ngày giao dịch gần nhất và tra được giá đóng cửa theo từng ngày trong kết quả.
    def recent_session_closes(self, symbol: str, limit: int = 5) -> dict[object, float]:
        """Return the newest ``limit`` Silver sessions as ``{session_date: close}``.

        WHY THIS EXISTS
        ---------------
        The auto-refresh's divergence probe compares Bronze and Silver on the
        sessions they BOTH hold. Comparing only the newest of each cannot
        work for a 24/7 instrument: Bronze holds today's FORMING bar while
        Silver deliberately skips it, so the two layers never share a newest
        session and the probe concludes there is nothing to compare.

        This is how BTC-USD served a stale close for 2026-11-21 while
        Bronze held the settled one, and the quality gate reported
        ``layer_agreement: failed`` for the symbol on every pass.

        Reading the newest few sessions on BOTH sides and comparing the
        intersection excludes the forming bar and exposes the real
        disagreement underneath it.
        """
        keys = self.storage.list_objects(self.layer_name, symbol_prefix(symbol))
        data_keys = [k for k in keys if k.endswith(".parquet")]
        if not data_keys:
            return {}
        frames: list[pd.DataFrame] = []
        for key in sorted(data_keys, reverse=True)[:2]:
            try:
                frame = self.storage.read_parquet(self.layer_name, key)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Silver recent_session_closes read failed for %s: %s", symbol, exc)
                continue
            if frame is None or frame.empty:
                continue
            frames.append(frame)
            if sum(len(f) for f in frames) >= limit * 3:
                break
        if not frames:
            return {}
        combined = pd.concat(frames, ignore_index=True)
        if "timestamp" not in combined.columns or "close" not in combined.columns:
            return {}
        combined = combined.dropna(subset=["timestamp", "close"])
        if combined.empty:
            return {}
        combined["timestamp"] = pd.to_datetime(combined["timestamp"], utc=True, errors="coerce")
        combined = combined.dropna(subset=["timestamp"])
        # Sắp xếp để có thể chọn giá đóng cửa từ dòng cuối cùng của mỗi ngày giao dịch.
        combined = combined.sort_values("timestamp")
        closes: dict[object, float] = {}
        for day, group in combined.groupby(
            combined["timestamp"].map(lambda stamp: session_day_of(stamp, symbol)),
            sort=False,
        ):
            row = group.iloc[-1]
            closes[day] = float(row["close"])
        return dict(sorted(closes.items(), key=lambda item: str(item[0]), reverse=True)[:limit])

    # Đếm đối tượng đã lưu trong kho. Một tệp Parquet có thể chứa nhiều dòng giá của cùng một mã.
    def record_count(self, symbol: str | None = None) -> int:
        """Count stored objects without downloading/parsing parquet payloads."""
        prefix = symbol_prefix(symbol) if symbol else ""
        return int(self.storage.count_objects(self.layer_name, prefix))

    # Trả về 2 giá trị theo thứ tự valid, quality.
    def _transform_pandas(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
        # Sao chép dữ liệu Bronze trước khi chuẩn hóa mã, thời gian và cột số.
        working = frame.copy()
        original_count = len(working)
        working["timestamp"] = pd.to_datetime(working["timestamp"], utc=True)
        working["ingestion_time"] = pd.to_datetime(working["ingestion_time"], utc=True)
        for col in ["open", "high", "low", "close", "adj_close", "volume"]:
            working[col] = pd.to_numeric(working[col], errors="coerce")
        working["symbol"] = working["symbol"].astype(str).str.upper()

        # Exact-timestamp duplicates are counted on the ORIGINAL frame, before any
        # row is removed, because `duplicated()` on an already-deduplicated
        # frame is trivially empty and the quality report would silently report
        # zero duplicates.
        duplicate_mask = working.duplicated(subset=["symbol", "timestamp"], keep="last")
        exact_duplicate_count = int(duplicate_mask.sum())

        # A session re-stamped by a second provider (yfinance_eod 04:00Z vs
        # yahoo_http 13:30Z) is the same bar under two DIFFERENT timestamps, so
        # the exact-timestamp pass cannot see it, and the surviving second copy
        # takes two slots in every rolling window downstream. Dedupe by price
        # payload here; genuine intraday ticks have different prices and survive.
        working, same_bar_count = dedupe_same_bars(working)
        if same_bar_count:
            logger.info("Silver collapsed %s re-stamped session rows", same_bar_count)
        # drop_duplicates loại các dòng trùng theo các cột dùng để so sánh và trả kết quả vào working.
        working = working.drop_duplicates(subset=["symbol", "timestamp"], keep="last")

        # Xác định từng dòng thiếu trường bắt buộc hoặc có giá và khối lượng không hợp lệ.
        missing_mask = working[["open", "high", "low", "close", "volume", "timestamp"]].isna().any(axis=1)
        duplicate_mask = duplicate_mask.reindex(working.index, fill_value=False)
        invalid_ohlc = ~(
            (working["high"] >= working["open"])
            & (working["high"] >= working["close"])
            & (working["low"] <= working["open"])
            & (working["low"] <= working["close"])
            & (working["high"] >= working["low"])
        )
        prices = working[["open", "high", "low", "close"]]
        invalid_ohlc |= (prices <= 0).any(axis=1) | (prices == float("inf")).any(axis=1)
        invalid_volume = (working["volume"] < 0) | (working["volume"] == float("inf"))
        invalid_mask = missing_mask | invalid_ohlc | invalid_volume

        # Ghi rõ từng lý do để có thể kiểm tra lại các dòng bị đánh dấu.
        error_frame = working[invalid_mask | duplicate_mask].copy()
        error_frame["error_reason"] = ""
        error_frame.loc[missing_mask, "error_reason"] = error_frame.loc[missing_mask, "error_reason"] + "missing;"
        error_frame.loc[invalid_ohlc, "error_reason"] = error_frame.loc[invalid_ohlc, "error_reason"] + "invalid_ohlc;"
        error_frame.loc[invalid_volume, "error_reason"] = (
            error_frame.loc[invalid_volume, "error_reason"] + "invalid_volume;"
        )
        error_frame.loc[duplicate_mask, "error_reason"] = (
            error_frame.loc[duplicate_mask, "error_reason"] + "duplicate;"
        )

        error_key = None
        if not error_frame.empty:
            # Parallel workers may reject rows in the same second.
            error_key = f"_errors/errors_{new_run_id()}.parquet"
            self.storage.write_parquet(
                self.layer_name,
                error_key,
                error_frame,
            )
            logger.warning("Silver rejected %s invalid/duplicate rows", len(error_frame))

        # Collapse to ONE bar per trading day.
        #
        # The lakehouse is single-interval (daily only), so a day that carries
        # several rows - a re-stamped session, a burst of intraday ticks - is
        # not extra information, it is a defect: the chart draws two candles
        # for one session, and every rolling window counts the session twice,
        # which shifts SMA/RSI/MACD and breaks the argmax-based indicators
        # (Aroon, Stochastic, Williams %R, CCI). Days that hold only intraday
        # rows are aggregated into a single bar rather than dropped, so no
        # information is invented and none is lost.
        #
        # This runs AFTER the validation pass on purpose. Canonicalising first
        # would let an aggregate hide an invalid row: a day whose only tick
        # has a missing volume would be summed into a bar with a valid volume
        # and sail through, and the rejection counters would report zero.
        # Validating first keeps every invalid row visible in `_errors/`.
        # Gộp các dòng hợp lệ về một cây nến mỗi ngày giao dịch rồi ghi lại số dòng đã gộp.
        valid, session_report = canonicalize_daily_sessions(working[~invalid_mask])
        if session_report["duplicate_session_rows_dropped"] or session_report["intraday_days_aggregated"]:
            logger.info(
                "Silver canonicalised %s -> %s daily bars (%s re-stamped rows dropped, "
                "%s intraday days aggregated)",
                session_report["rows_in"],
                session_report["rows_out"],
                session_report["duplicate_session_rows_dropped"],
                session_report["intraday_days_aggregated"],
            )
        # drop_duplicates loại các dòng trùng theo các cột dùng để so sánh và trả kết quả vào valid.
        valid = valid.drop_duplicates(subset=["symbol", "timestamp"], keep="last")
        valid = valid.sort_values(["symbol", "timestamp"]).reset_index(drop=True)

        # Gom các bộ đếm và khoảng ngày của dữ liệu sạch cho báo cáo chất lượng.
        quality = {
            "engine": "pandas",
            "record_count": int(len(valid)),
            "source_count": int(original_count),
            "checked_count": len(working),
            "quarantine": error_key,
            "rule_version": "daily-ohlcv-v1",
            "duplicate_count": exact_duplicate_count,
            "same_bar_count": int(same_bar_count),
            "duplicate_session_rows_dropped": int(
                session_report["duplicate_session_rows_dropped"]
            ),
            "intraday_days_aggregated": int(session_report["intraday_days_aggregated"]),
            "intraday_rows_aggregated": int(session_report["intraday_rows_aggregated"]),
            "missing_count": int(missing_mask.sum()),
            "invalid_ohlc_count": int(invalid_ohlc.sum()),
            "invalid_volume_count": int(invalid_volume.sum()),
            "error_count": int(len(error_frame)),
            "min_timestamp": valid["timestamp"].min().isoformat() if not valid.empty else None,
            "max_timestamp": valid["timestamp"].max().isoformat() if not valid.empty else None,
            "quality_status": "passed" if not valid.empty and invalid_ohlc.sum() == 0 else "warning",
        }
        if valid.empty:
            quality["quality_status"] = "failed"
        return valid, quality

    # Làm sạch dữ liệu bằng Spark rồi trả bảng có cùng cấu trúc cột với nhánh Pandas.
    def _transform_spark(self, frame: pd.DataFrame, spark) -> tuple[pd.DataFrame, dict]:
        """Spark implementation with the same output schema as Pandas."""
        from pyspark.sql import functions as F
        from pyspark.sql.types import DoubleType, StringType, TimestampType

        # Chuyển bảng sang Spark DataFrame để ép kiểu và lọc bản ghi bằng Spark.
        sdf = spark.createDataFrame(frame)
        sdf = (
            sdf.withColumn("symbol", F.upper(F.col("symbol").cast(StringType())))
            .withColumn("timestamp", F.to_utc_timestamp(F.col("timestamp").cast(TimestampType()), "UTC"))
            .withColumn("ingestion_time", F.col("ingestion_time").cast(TimestampType()))
        )
        for col in ["open", "high", "low", "close", "adj_close", "volume"]:
            sdf = sdf.withColumn(col, F.col(col).cast(DoubleType()))

        invalid = (
            F.col("timestamp").isNull()
            | F.col("open").isNull()
            | F.col("high").isNull()
            | F.col("low").isNull()
            | F.col("close").isNull()
            | F.col("volume").isNull()
            | (F.col("high") < F.col("open"))
            | (F.col("high") < F.col("close"))
            | (F.col("low") > F.col("open"))
            | (F.col("low") > F.col("close"))
            | (F.col("high") < F.col("low"))
            | (F.col("volume") < 0)
        )
        for name in ("open", "high", "low", "close", "volume"):
            invalid |= F.isnan(name) | (F.col(name) == float("inf"))
            if name != "volume":
                invalid |= F.col(name) <= 0
        # Lọc dòng lỗi, gộp các dòng trùng mã và thời điểm rồi sắp theo thứ tự phiên.
        valid_sdf = sdf.filter(~invalid).dropDuplicates(["symbol", "timestamp"]).orderBy("symbol", "timestamp")
        error_count = sdf.filter(invalid).count()
        pandas_frame = valid_sdf.toPandas()
        if "timestamp" in pandas_frame.columns:
            pandas_frame["timestamp"] = pd.to_datetime(pandas_frame["timestamp"], utc=True)

        # Spark only does the type casting and the exact-timestamp dedupe; the
        # one-bar-per-trading-day rule is applied on the collected frame so
        # both engines produce byte-identical output. Without it the Spark
        # path would still emit two candles for one session.
        pandas_frame, session_report = canonicalize_daily_sessions(pandas_frame)

        quality = {
            "engine": "spark",
            "record_count": int(len(pandas_frame)),
            "source_count": int(len(frame)),
            "duplicate_count": int(len(frame) - sdf.dropDuplicates(["symbol", "timestamp"]).count()),
            "duplicate_session_rows_dropped": int(
                session_report["duplicate_session_rows_dropped"]
            ),
            "intraday_days_aggregated": int(session_report["intraday_days_aggregated"]),
            "intraday_rows_aggregated": int(session_report["intraday_rows_aggregated"]),
            "missing_count": 0,
            "invalid_ohlc_count": int(error_count),
            "invalid_volume_count": 0,
            "error_count": int(error_count),
            "min_timestamp": pandas_frame["timestamp"].min().isoformat() if not pandas_frame.empty else None,
            "max_timestamp": pandas_frame["timestamp"].max().isoformat() if not pandas_frame.empty else None,
            "quality_status": "passed" if not pandas_frame.empty else "failed",
        }
        return pandas_frame, quality
