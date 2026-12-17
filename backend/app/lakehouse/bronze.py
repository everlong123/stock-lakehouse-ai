"""Bronze layer: raw ingested OHLCV close to the source schema."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd

from app.core.constants import OHLCV_COLUMNS, currency_for_symbol
from app.core.exceptions import DataValidationError, StorageError
from app.core.logging_config import get_logger
from app.lakehouse.dedupe import dedupe_same_bars
from app.lakehouse.parquet_manager import split_by_partition
from app.lakehouse.exchange_timezone import session_day_of
from app.lakehouse.session import newest_bar_session_close, slice_window
from app.lakehouse.plausibility import (
    PRICE_REFERENCE_SAMPLE,
    REFERENCE_PARTITION_SAMPLE,
    screen_batch,
)
from app.lakehouse.storage_base import StorageBackend
from app.lakehouse.storage_factory import get_storage_backend
from app.lakehouse.versioning import new_run_id

logger = get_logger(__name__)

# Khai báo kiểu dữ liệu cho giá, khối lượng và thông tin nguồn tại tầng Bronze.
BRONZE_SCHEMA = {
    "symbol": "string",
    "timestamp": "datetime64[ns, UTC]",
    "open": "float64",
    "high": "float64",
    "low": "float64",
    "close": "float64",
    "adj_close": "float64",
    "volume": "float64",
    "source": "string",
    "ingestion_time": "datetime64[ns, UTC]",
}


# Tạo tiền tố đường dẫn cho một mã. Dấu / ở cuối giúp tìm riêng M mà không lấy nhầm các mã như MA.
def symbol_prefix(symbol: str) -> str:
    """Return the exact object prefix for one symbol's partitions.

    The trailing slash matters. Without it, ``symbol=M`` also matches
    ``symbol=MA/``, ``symbol=MCD/``, ``symbol=META/`` ... so reading "M"
    silently concatenated 51 tickers (5,801 partitions, 121,913 rows) and
    every downstream consumer - API, charts, indicators - plotted the blend.
    Always terminate the prefix at the directory boundary.
    """
    return f"symbol={symbol.upper()}/"


def _new_observations(existing, incoming):
    """Retain first settled receipts on equal payloads, including a fresh landing for each poll."""
    from app.services.forecast_scoring import settled_bars

    symbol = incoming.symbol.iloc[0]
    confirmed = settled_bars(existing, symbol)
    if confirmed.empty:
        return incoming
    fields = ["symbol", "timestamp", "source", "open", "high", "low", "close", "adj_close", "volume"]
    if "available_at" in incoming or "available_at" in existing:
        if "available_at" not in incoming or "available_at" not in existing:
            return incoming
        fields.append("available_at")
    old = existing.loc[existing.timestamp.isin(confirmed.timestamp)]
    if old.timestamp.duplicated().any() or incoming.timestamp.duplicated().any():
        return incoming
    previous = old.set_index("timestamp").reindex(incoming.timestamp)
    fields.remove("timestamp")
    before = previous[fields].reset_index(drop=True)
    after = incoming[fields].reset_index(drop=True)
    same = (before.eq(after).fillna(False) | (before.isna() & after.isna())).all(axis=1)
    return incoming.loc[~same.to_numpy()]


class BronzeLayer:
    """Append-only raw lakehouse zone with partition, lineage, and duplicate checks."""

    layer_name = "bronze"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.storage.
    def __init__(self, storage: StorageBackend | None = None) -> None:
        self.storage = storage or get_storage_backend()

    # Kiểm tra tên cột bắt buộc và kiểu dữ liệu trước khi cho phép ghi vào Bronze.
    def validate_schema(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Ensure required columns exist and types are coercible."""
        # Kiểm tra các cột bắt buộc ngay lúc nhận dữ liệu để báo rõ cột nào còn thiếu.
        missing = [col for col in OHLCV_COLUMNS if col not in frame.columns]
        if missing:
            raise DataValidationError(f"Bronze schema missing columns: {missing}")
        # Chuẩn hóa mã sang chữ hoa và mốc thời gian về UTC trên một bản sao.
        columns = list(OHLCV_COLUMNS)
        if "available_at" in frame:
            columns.append("available_at")
        result = frame[columns].copy()
        result["symbol"] = result["symbol"].astype(str).str.upper()
        result["timestamp"] = pd.to_datetime(result["timestamp"], utc=True)
        result["ingestion_time"] = pd.to_datetime(result["ingestion_time"], utc=True)
        # Chuyển giá và khối lượng sang số. Giá trị không đọc được sẽ thành NaN.
        for col in ["open", "high", "low", "close", "adj_close", "volume"]:
            result[col] = pd.to_numeric(result[col], errors="coerce")
        result["source"] = result["source"].astype(str)
        return result

    # Đọc mức giá gần đây của từng mã để có căn cứ phát hiện giá mới lệch bất thường.
    def _reference_prices(self, frame: pd.DataFrame) -> dict[str, dict[str, float]]:
        """Recent price LEVEL per symbol, read from the newest stored partitions.

        Only the newest partitions are read, so this stays cheap on a lakehouse
        with ~1000 symbols: a couple of objects per symbol rather than the
        full history. A symbol with no stored history is omitted, and the screen
        then applies only its self-contained checks - degrading safely instead
        of guessing.

        Each symbol maps to TWO numbers, because the two checks that consume
        this reference ask different questions:

          * ``floor``     - the LOW end of the recent range. Answers "is this
            symbol a cheap instrument?", which decides whether the absolute
            price floor of 0.5 may be relaxed.
          * ``magnitude`` - the MEDIAN of the recent range. Answers "is this
            price wildly far from where this symbol trades?", which is what
            catches a unit error.

        WHY THEY CANNOT BE THE SAME NUMBER
        ----------------------------------
        PARA is the concrete case for both directions.

        Its newest partition (2026-11) still holds a few pre-split bars
        around 2.72 next to the post-split ones, so the partition MEDIAN is
        ~2.21 while the symbol's real recent level is ~0.42. With 2.21 as
        the floor reference, the absolute floor of 0.5 stayed in force and
        the provider's genuine 0.425 bar was rejected as
        ``implausible_open``.

        That is a bar that can never be fixed. The screen compares the
        incoming row against the symbol's own stored level, and the stored
        level was the pre-split 4.251 - so the wrong value is always the
        reference and the right value always looks impossible. A 10:1 split
        on 2026-10-28 meant every earlier session had to be restated, and
        the restatement could not be ingested at all.

        But the LOW end cannot serve the magnitude check either. PARA traded
        near $102 in 2021 and near $0.47 in 2026, so its low end sits ~200x
        below its median. Using it for the magnitude check rejected the
        symbol's own 2021 history as ``price_magnitude`` - deleting real
        history to catch a rare unit bug.

        So the low end relaxes the floor for a genuinely cheap instrument,
        the median keeps the magnitude check honest, and a unit error is
        still caught because it is 1000x off - far outside both bands.
        """
        if frame.empty or "symbol" not in frame.columns:
            return {}

        references: dict[str, dict[str, float]] = {}
        for symbol in sorted(set(frame["symbol"].astype(str).str.upper())):
            try:
                keys = [
                    k
                    for k in self.storage.list_objects(self.layer_name, symbol_prefix(symbol))
                    if k.endswith(".parquet")
                ]
            except Exception as exc:  # noqa: BLE001 - never block ingestion
                logger.debug("Reference price lookup failed for %s: %s", symbol, exc)
                continue
            if not keys:
                continue

            closes: list[float] = []
            # The newest few partitions, so a symbol that just split keeps a
            # pre-split bar in the sample and drags the reference UP.
            for key in sorted(keys, reverse=True)[:REFERENCE_PARTITION_SAMPLE]:
                try:
                    stored = self.storage.read_parquet(self.layer_name, key)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Reference partition unreadable for %s: %s", key, exc)
                    continue
                if stored is None or stored.empty or "close" not in stored.columns:
                    continue
                if currency_for_symbol(symbol) == "VND" and "source" in stored:
                    stored = stored.loc[stored.source.ne("yfinance_python")]
                values = pd.to_numeric(stored["close"], errors="coerce").dropna()
                closes.extend(float(v) for v in values[values > 0])
                if len(closes) >= PRICE_REFERENCE_SAMPLE:
                    break

            # Lấy giá thấp nhất làm mốc kiểm tra giá sàn và trung vị làm mốc phát hiện sai đơn vị.
            if not closes:
                continue
            references[symbol] = {
                "floor": min(closes),
                "magnitude": float(pd.Series(closes).median()),
            }
        return references

    # Ghi thêm dữ liệu nguồn vào các tệp Parquet theo phân vùng, đồng thời theo dõi những dòng bị trùng.
    def land(self, frame, lineage):
        """Preserve the unfiltered adapter response even when validation fails."""
        if frame.empty:
            raise DataValidationError("Cannot write empty frame to Bronze.")
        # Original adapter output, before validation, filtering or deduplication.
        # A failed validation must still leave evidence for an incident.
        received_at = datetime.now(timezone.utc).isoformat()
        landed = f"_landing/{new_run_id()}"
        self.storage.write_parquet(self.layer_name, landed + ".parquet", frame)
        self.storage.write_json(self.layer_name, landed + ".json", {
            "lineage": lineage or {}, "rows": len(frame),
            "received_at": received_at, "schema": 2})
        return landed

    def append(self, frame: pd.DataFrame, lineage: dict | None = None, *, landing=None) -> dict:
        """Append rows to partitioned Parquet files with an immutable input reference."""
        landed = landing or self.land(frame, lineage)
        clean = self.validate_schema(frame)
        clean["ingestion_time"] = clean["ingestion_time"].fillna(pd.Timestamp.now(tz="UTC"))

        # Reject rows that cannot be real market data BEFORE they reach
        # storage. A parser bug in a streaming publisher otherwise becomes
        # permanent corruption: vn_ws once wrote VCB bars stamped 1970-01-10
        # with close=56.9 against a true price of 56,600. Nothing downstream
        # could detect that later, and every rolling indicator over the head
        # of the series would be poisoned.
        #
        # The per-symbol price level is fetched from existing storage so a
        # unit error (a VND quote divided by 1000) is caught even when the
        # timestamp looks plausible. It is read from the symbol's own history
        # rather than a static table, so a symbol whose price genuinely moved
        # still passes.
        clean, plausibility = screen_batch(
            clean, reference_prices=self._reference_prices(clean)
        )
        # Lưu báo cáo và mẫu bị loại để có thể truy lại nguồn gây lỗi.
        if plausibility.has_rejections:
            rejection = {
                    "landing": landed,
                    "stage": "plausibility",
                    "ingestion_time": datetime.now(timezone.utc).isoformat(),
                    "report": plausibility.to_dict(),
                    "samples": plausibility.samples,
                    "lineage": lineage or {},
            }
            # Keep each incident even when other symbols update the gate's latest pointer.
            self.storage.write_json(self.layer_name, f"_quality/rejected/{new_run_id()}.json", rejection)
            self.storage.write_json(self.layer_name, "_quality/rejected_rows.json", rejection)
        if clean.empty:
            raise DataValidationError(
                "All incoming rows failed the plausibility screen; nothing written."
            )

        # Tách dữ liệu theo mã, năm và tháng để khi cập nhật chỉ ghi lại các phần có dữ liệu mới tải.
        partitions = split_by_partition(clean)
        run_id = (lineage or {}).get("run_id") or new_run_id()
        if not isinstance(run_id, str) or not run_id.replace("-", "").replace("_", "").isalnum():
            raise DataValidationError("Invalid Bronze run_id")
        write_id = new_run_id()
        manifest = f"_manifests/{run_id}/{write_id}.json"
        versions = {}
        pending: dict[str, pd.DataFrame] = {}
        records_written = 0
        new_records = 0
        updated_records = 0
        duplicate_count = 0
        # items() lấy từng cặp khóa và giá trị của partitions để gán vào (relative_path, group).
        for relative_path, group in partitions.items():
            existing = pd.DataFrame()
            if self.storage.exists(self.layer_name, relative_path):
                existing = self.storage.read_parquet(self.layer_name, relative_path)
            existing_count = len(existing)
            # Count duplicates on the COMBINED frame so we catch dups between
            # the incoming batch and existing storage, not just within the batch.
            usable = existing
            # Unqualified legacy yfinance requests for VN tickers resolved foreign
            # issuers. Keep their immutable "before" version in the manifest.
            if existing_count and currency_for_symbol(str(group.symbol.iloc[0])) == "VND":
                usable = existing.loc[existing.source.ne("yfinance_python")]
                updated_records += existing_count - len(usable)
            if landing and existing_count and len(usable) == existing_count:
                changed = _new_observations(usable, group)
                duplicate_count += len(group) - len(changed)
                if changed.empty:
                    continue
                group = changed
            combined = pd.concat([usable, group], ignore_index=True)
            before = len(combined)
            # Count how many rows this batch RESTATES: the (symbol, timestamp)
            # already exists in storage but carries a different price payload.
            #
            # WHY THIS IS COUNTED SEPARATELY FROM `new_records`
            # ---------------------------------------------------
            # `new_records` measures the GROWTH of the partition, so a provider
            # restatement - the provider revising a bar it had already
            # published - reports ZERO new rows. The auto-refresh used to
            # trigger the Silver/Gold rebuild on `new_rows > 0` alone, so a
            # restated bar was written to Bronze and then never propagated:
            # Silver and Gold kept the old close forever, and the web served
            # it forever. That is exactly what the verification pass flagged
            # as "RESTATED" on 30 European symbols (ADS.DE 2026-11-03 stored
            # 168.85 while the provider had revised it to 168.10).
            #
            # Counting restated rows separately lets the refresh rebuild on
            # "the stored value for this bar changed", not merely on "a new
            # bar appeared".
            restated = _count_restated_rows(existing, group)
            updated_records += restated
            base = f"_versions/{run_id}/{write_id}"
            previous = None
            if existing_count:
                refs = existing.get("bronze_version")
                if refs is not None and refs.notna().all() and refs.nunique() == 1:
                    previous = refs.iloc[0]
                else:
                    previous = f"{base}/before/{relative_path}"
                    self.storage.write_parquet(self.layer_name, previous, existing)
            # Khi mã và thời điểm trùng nhau, giữ dòng cuối để dữ liệu vừa tải thay thế bản cũ.
            combined = combined.drop_duplicates(subset=["symbol", "timestamp"], keep="last")
            # Two providers can describe the SAME session under different
            # timestamps (yfinance_eod stamps 04:00Z, yahoo_http 13:30Z), so
            # exact-timestamp dedupe is not enough: the second copy survives
            # and then occupies two slots in every rolling window downstream.
            # Dedupe again by price payload, which collapses a re-stamped bar
            # while preserving genuine intraday ticks (AAPL 2026-10-13 holds 13
            # real ticks whose prices differ).
            combined, same_bar_dropped = dedupe_same_bars(combined)
            dropped = before - len(combined)
            duplicate_count += int(dropped)
            version = f"{base}/after/{relative_path}"
            combined["bronze_version"] = version
            self.storage.write_parquet(self.layer_name, version, combined)
            versions[relative_path] = {"previous": previous, "current": version}
            pending[relative_path] = combined
            records_written += len(group)
            # Rows that are genuinely NEW to storage, i.e. the growth of the
            # partition after dedupe. This is NOT the same as
            # ``records_written`` (which counts the incoming batch, including
            # rows that were already stored and got deduped away).
            #
            # WHY this matters: the auto-refresh fetches with a 5-day overlap,
            # so most incoming batches are rows the lakehouse already holds.
            # Reporting those as "written" made the refresh believe every
            # symbol had new data and triggered a full Silver + Gold rebuild
            # for it — each rebuild re-reads and re-writes all ~121 monthly
            # partitions. That turned a cheap no-op pass into ~16s of
            # MinIO traffic per symbol and starved the HTTP read path, which
            # is what made the UI exceed its 90s timeout.
            new_records += max(0, len(combined) - existing_count)
            if same_bar_dropped:
                logger.info(
                    "Bronze dropped %s same-bar rows (re-stamped session) in %s",
                    same_bar_dropped,
                    relative_path,
                )
        # Gom số liệu lần nhập và nguồn dữ liệu để ghi vào tệp truy vết của từng mã.
        metadata = {
            "run_id": run_id,
            "manifest": manifest,
            "landing": landed,
            "partition_versions": versions,
            "layer": self.layer_name,
            "records_received": int(len(clean)),
            "records_written": records_written,
            "new_records": new_records,
            "updated_records": updated_records,
            "duplicate_count": duplicate_count,
            "plausibility_rejected": int(plausibility.rejected_rows),
            "plausibility_reasons": dict(plausibility.reasons),
            "partitions": list(partitions.keys()),
            "paths": list(pending),
            "lineage": {**(lineage or {}), "run_id": run_id},
            "ingestion_time": datetime.now(timezone.utc).isoformat(),
            "storage_backend": self.storage.backend_name,
        }
        symbols = sorted(clean["symbol"].unique().tolist())
        # Every visible version has its immutable manifest even if a later PUT fails.
        self.storage.write_json(self.layer_name, manifest, {**metadata, "symbols": symbols})
        # Trong biểu thức tạo metadata['paths'], (key, rows) lần lượt nhận từng phần tử của
        # pending.items().
        metadata["paths"] = [self.storage.write_parquet(self.layer_name, key, rows)
                             for key, rows in pending.items()]
        for symbol in (symbols if pending else []):
            self.storage.write_json(
                self.layer_name,
                f"symbol={symbol}/_lineage.json",
                metadata,
            )
        logger.info(
            "Bronze append complete: received=%s duplicates=%s paths=%s",
            len(clean),
            duplicate_count,
            len(pending),
        )
        return metadata

    # Đọc các phân vùng chứa dữ liệu gốc của một mã và ghép thành bảng.
    def read(self, symbol: str) -> pd.DataFrame:
        """Read all Bronze partitions for a symbol."""
        frame = self.storage.read_prefix(self.layer_name, symbol_prefix(symbol))
        if frame.empty:
            return frame
        validated = self.validate_schema(frame)
        if "bronze_version" in frame:
            validated["bronze_version"] = frame["bronze_version"]
        return validated.sort_values("timestamp").reset_index(drop=True)

    # Chọn các phân vùng Bronze có thể chứa dữ liệu trong khoảng ngày yêu cầu rồi đọc các dòng phù hợp.
    def read_window(
        self,
        symbol: str,
        since: date | None = None,
        until: date | None = None,
    ) -> pd.DataFrame:
        """Read the Bronze partitions that can hold a date window.

        WHY THIS EXISTS
        ---------------
        A ten-year daily symbol is stored as ~121 monthly partitions. A
        request for "the last six months" needs six of them, and the
        other 115 were downloaded, parsed and discarded - so the request
        cost was set by the symbol's HISTORY rather than by the window
        the caller asked for.
        """
        if since is None and until is None:
            return self.read(symbol)
        # Đọc các phân vùng liên quan rồi lọc lại từng dòng theo đúng khoảng ngày yêu cầu.
        frame = self.storage.read_prefix_window(
            self.layer_name, symbol_prefix(symbol), since=since, until=until
        )
        if frame.empty:
            return frame
        frame = self.validate_schema(frame)
        return slice_window(frame, since, until)

    # Lấy các dòng Bronze mới nhất của mã từ phần dữ liệu gần đây.
    def read_newest(self, symbol: str) -> pd.DataFrame:
        """The symbol's NEWEST stored Bronze rows, without reading its history.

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
        return self.validate_schema(frame).sort_values("timestamp").reset_index(drop=True)

    # Lấy các ngày giao dịch gần nhất và tra được giá đóng cửa theo từng ngày trong kết quả.
    def recent_session_closes(self, symbol: str, limit: int = 5) -> dict[object, float]:
        """Return the newest ``limit`` Bronze sessions as ``{session_date: close}``.

        WHY THIS EXISTS
        ---------------
        ``newest_session_close`` answers "what is the latest bar", but the
        auto-refresh's divergence probe needs a different question: "do
        Bronze and Silver agree on the sessions they BOTH hold".

        Comparing only the newest bar is not enough, and for a 24/7
        instrument it is not even possible. Bronze holds today's FORMING
        bar (crypto's daily bar is stamped at 00:00Z of the day it
        covers), while Silver deliberately skips it - so the two layers
        never share a newest session, and a probe that compares "the
        newest of each" sees a different day every time and concludes
        there is nothing to compare.

        That is exactly how BTC-USD ended up serving a stale close for
        2026-11-21 while Bronze held the settled one. The newest sessions
        are compared instead, so the forming bar is excluded on both
        sides and the real disagreement underneath it becomes visible.
        """
        keys = self.storage.list_objects(self.layer_name, symbol_prefix(symbol))
        # Trong biểu thức tạo data_keys, k lần lượt nhận từng phần tử của keys. Phần if giữ lại các phần
        # tử thỏa điều kiện.
        data_keys = [k for k in keys if k.endswith(".parquet")]
        if not data_keys:
            return {}
        frames: list[pd.DataFrame] = []
        for key in sorted(data_keys, reverse=True)[:2]:
            try:
                frame = self.storage.read_parquet(self.layer_name, key)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Bronze recent_session_closes read failed for %s: %s", symbol, exc)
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
        # Sắp xếp theo giờ để lấy dòng cuối của mỗi phiên, theo ngày giao dịch của mã.
        combined = combined.sort_values("timestamp")
        closes: dict[object, float] = {}
        for day, group in combined.groupby(
            combined["timestamp"].map(lambda stamp: session_day_of(stamp, symbol)),
            sort=False,
        ):
            row = group.iloc[-1]
            closes[day] = float(row["close"])
        # Newest first, so the caller can slice.
        return dict(sorted(closes.items(), key=lambda item: str(item[0]), reverse=True)[:limit])

    # Trả ngày giao dịch cùng giá đóng cửa của phiên mới nhất có trong bảng.
    def newest_session_close(self, symbol: str) -> tuple[object, float | None]:
        """Return ``(session_date, close)`` of the newest Bronze bar.

        WHY A DEDICATED READER
        ------------------------
        ``read()`` pulls every year/month parquet partition of the symbol (a
        10-year daily ticker is ~120 objects) just so the caller can look at
        the newest bar. The auto-refresh runs that for every symbol on every
        pass, which dominates the pass duration.

        This lists the partition keys, sorts them descending (they are
        ``year=YYYY/month=MM/...`` so lexicographic order is chronological) and
        fetches only the newest one, falling back to the previous month if the
        last one is empty.
        """
        keys = self.storage.list_objects(self.layer_name, symbol_prefix(symbol))
        data_keys = [k for k in keys if k.endswith(".parquet")]
        if not data_keys:
            return None, None
        for key in sorted(data_keys, reverse=True)[:2]:
            try:
                frame = self.storage.read_parquet(self.layer_name, key)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Bronze newest_session_close read failed for %s: %s", symbol, exc)
                continue
            if frame is None or frame.empty:
                continue
            result = newest_bar_session_close(frame, symbol)
            if result[0] is not None:
                return result
        return None, None

    # Tìm dấu thời gian mới nhất đã lưu của mã qua các phân vùng gần đây.
    def latest_timestamp(self, symbol: str) -> pd.Timestamp | None:
        """Return the newest stored timestamp for ``symbol`` without a full read.

        `read()` pulls every year/month parquet partition (a 10-year daily
        ticker is ~120 objects) just so the caller can compute a watermark.
        The incremental refresh runs that for every symbol on every pass, which
        dominates the pass duration. Here we list the partition keys, sort them
        descending (they are `year=YYYY/month=MM/...` so lexicographic order is
        chronological), and fetch only the newest partition. Falls back to the
        previous month in case the last one is empty or missing.
        """
        keys = self.storage.list_objects(self.layer_name, symbol_prefix(symbol))
        # Drop metadata sidecars such as `_lineage.json`.
        data_keys = [k for k in keys if k.endswith(".parquet")]
        if not data_keys:
            return None
        # Month partitions are complete files; newest key = newest data. Reverse
        # the list so the caller stops as soon as it finds a populated one.
        for key in sorted(data_keys, reverse=True)[:2]:
            frame = self.storage.read_parquet(self.layer_name, key)
            if frame is None or frame.empty or "timestamp" not in frame.columns:
                continue
            stamps = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce").dropna()
            if not stamps.empty:
                return stamps.max()
        return None

    # Lấy mốc thời gian mới nhất của phiên đã chốt để lần cập nhật sau biết cần đọc tiếp từ đâu.
    def latest_settled_timestamp(
        self,
        symbol: str,
        now: pd.Timestamp | None = None,
    ) -> pd.Timestamp | None:
        """Return the newest SETTLED bar's timestamp, ignoring a forming one.

        WHY THIS EXISTS
        ---------------
        A daily bar is stamped at the session OPEN, not at the session CLOSE.
        For an equity the open stamp is in the past by the time the day ends,
        so "the newest stored bar" is usually yesterday's - already settled.

        For a 24/7 instrument it is not. Crypto's daily bar is stamped at
        00:00Z of the day it covers, so the bar stored for TODAY is still
        forming: its close is whatever the price was at the last fetch. That
        bar is also the newest one, and it is always less than 24 hours old.

        The auto-refresh uses this timestamp as its watermark and skips any
        symbol whose newest bar is younger than ``AUTO_REFRESH_SKIP_IF_FRESH_HOURS``.
        With the forming bar counted, BTC-USD and ETH-USD were skipped on
        EVERY pass - and because the forming bar kept a fresh timestamp, the
        bar before it (the last genuinely settled day) was never re-fetched
        either. The measured result: the 2026-11-04 bar stayed frozen at the
        close it had mid-session (77,912 for BTC) while the provider had
        already settled it at 80,405.

        The fix is to treat a bar whose stamp is at or after today's UTC
        midnight as still forming, and to watermark on the last bar before it.
        The forming bar itself is still written on every pass - it is just not
        allowed to make the symbol look up to date.

        A symbol whose ONLY bar is today's forming bar has no settled bar at
        all; ``None`` is returned in that case, which makes the caller
        backfill rather than skip.
        """
        now = now or pd.Timestamp.now(tz="UTC")
        if now.tzinfo is None:
            now = now.tz_localize("UTC")

        keys = self.storage.list_objects(self.layer_name, symbol_prefix(symbol))
        data_keys = [k for k in keys if k.endswith(".parquet")]
        if not data_keys:
            return None

        # Midnight UTC today: anything stamped at or after this is a bar that
        # is still being formed.
        today_start = now.normalize()

        for key in sorted(data_keys, reverse=True)[:2]:
            frame = self.storage.read_parquet(self.layer_name, key)
            if frame is None or frame.empty or "timestamp" not in frame.columns:
                continue
            stamps = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce").dropna()
            if stamps.empty:
                continue
            # Chỉ xét mốc trước đầu ngày để bỏ qua cây nến ngày đang hình thành.
            settled = stamps[stamps < today_start]
            if not settled.empty:
                return settled.max()
            # Every bar in this partition is today's forming bar. Look at the
            # previous partition for the last settled one.
            continue
        return None

    # Đếm đối tượng đã lưu trong kho. Một tệp Parquet có thể chứa nhiều dòng giá của cùng một mã.
    def record_count(self, symbol: str | None = None) -> int:
        """Count stored objects without downloading/parsing parquet payloads.

        Reading every partition just to call len() is prohibitively slow once the
        lakehouse holds hundreds of symbols, so we count keys in the bucket instead.
        """
        prefix = symbol_prefix(symbol) if symbol else ""
        return int(self.storage.count_objects(self.layer_name, prefix))


# Any revision to an input used by Silver or Gold must trigger a rebuild.
_RESTATEMENT_KEY_COLUMNS = ("symbol", "timestamp")
_RESTATEMENT_VALUE_COLUMNS = ("open", "high", "low", "close", "adj_close", "volume")


# Đếm những dòng đầu vào sửa lại một phiên đã có trong kho.
def _count_restated_rows(existing: pd.DataFrame, incoming: pd.DataFrame) -> int:
    """Count incoming rows that RESTATE a bar already held in storage.

    A row is a restatement when the same ``(symbol, timestamp)`` already
    exists in ``existing`` but carries a different price payload. Such a row
    replaces the stored one during the dedupe (the incoming copy wins), so
    the partition does not GROW - which is why a plain row-count comparison
    cannot see it.

    WHY THIS EXISTS
    ---------------
    Providers revise history. Yahoo re-published ``ADS.DE`` 2026-11-03 with
    a close of 168.10 after having served 168.85. Bronze picked up the
    revision, but the partition row count did not change, so the auto-refresh
    concluded "nothing new for this symbol" and never rebuilt Silver/Gold.
    Silver and Gold therefore kept the old 168.85 and the web served it
    indefinitely - a real divergence between the lakehouse and the browser
    that no amount of re-fetching would fix.

    Returns 0 when either frame is empty or lacks the key columns.
    """
    if existing.empty or incoming.empty:
        return 0
    if not all(col in existing.columns for col in _RESTATEMENT_KEY_COLUMNS):
        return 0
    if not all(col in incoming.columns for col in _RESTATEMENT_KEY_COLUMNS):
        return 0

    # Trong biểu thức tạo value_columns, col lần lượt nhận từng phần tử của _RESTATEMENT_VALUE_COLUMNS.
    # Phần if giữ lại các phần tử thỏa điều kiện.
    value_columns = [
        col for col in _RESTATEMENT_VALUE_COLUMNS
        if col in existing.columns and col in incoming.columns
    ]
    if not value_columns:
        return 0

    old = existing.loc[:, list(_RESTATEMENT_KEY_COLUMNS) + value_columns].copy()
    new = incoming.loc[:, list(_RESTATEMENT_KEY_COLUMNS) + value_columns].copy()
    old["timestamp"] = pd.to_datetime(old["timestamp"], utc=True, errors="coerce")
    new["timestamp"] = pd.to_datetime(new["timestamp"], utc=True, errors="coerce")
    old = old.dropna(subset=["timestamp"])
    new = new.dropna(subset=["timestamp"])
    if old.empty or new.empty:
        return 0

    # A merge on the key pairs every combination of matching rows, so
    # duplicated keys would inflate the count. Storage is deduped already, but
    # the incoming batch can legitimately carry two copies of the same bar.
    # drop_duplicates loại các dòng trùng theo các cột dùng để so sánh và trả kết quả vào old.
    old = old.drop_duplicates(subset=list(_RESTATEMENT_KEY_COLUMNS), keep="last")
    new = new.drop_duplicates(subset=list(_RESTATEMENT_KEY_COLUMNS), keep="last")

    # Ghép những dòng có cùng mã và thời điểm để so giá mới với giá đã lưu.
    merged = new.merge(old, on=list(_RESTATEMENT_KEY_COLUMNS), how="inner",
                       suffixes=("_new", "_old"))
    if merged.empty:
        return 0

    changed = pd.Series(False, index=merged.index)
    for column in value_columns:
        a = pd.to_numeric(merged[f"{column}_new"], errors="coerce")
        b = pd.to_numeric(merged[f"{column}_old"], errors="coerce")
        if column == "volume":
            changed |= a.ne(b) & (a.notna() | b.notna())
            continue
        # The comparison is RELATIVE, and uses the same 1e-6 tolerance the
        # verifier applies, so "restated" here means exactly what a
        # verification mismatch means there. An absolute floor would be wrong:
        # for a sub-dollar stock (ACH at 0.21) a 1e-9 absolute difference is
        # already a 5e-9 relative one, but for a VND stock (VCB at 54,200)
        # the same absolute difference is 2e-14 relative - float noise, not a
        # revision.
        diff = (a - b).abs()
        scale = b.abs().clip(lower=1e-9)
        changed |= ((diff / scale) > 1e-6) | (a.isna() != b.isna())

    return int(changed.sum())
