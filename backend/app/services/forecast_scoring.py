"""Score the forecasts that have already been made.

WHY THIS FILE EXISTS
--------------------
The forecasting system had one direction in time. The nightly EOD batch
ingested the day's bars, asked the model what it expected for the next
session, and wrote that number to the ``predictions`` table. Then it
stopped.

The consequence was that the system's REAL accuracy was unmeasurable. The
MAE and MAPE shown on the forecasting page are computed on a historical
hold-out split - a backtest. They answer "how accurate was this model on
sessions that had already happened when the model was built", which is a
different question from "how accurate were the forecasts this system
actually published".

This module closes that loop:

    forecast  ──►  the session happens  ──►  score against the real close
    (Gold, yesterday)     (Gold, today)         (stored, permanently)

WHY THE SCORE MUST BE COMPUTED FROM GOLD, NOT FROM THE FORECAST
--------------------------------------------------------------
The outcome is the REAL closing price of the target session, read from the
same Gold layer every other endpoint reads. It is never re-derived from
the model's own output, and never approximated. If Gold has no bar for the
target session, the forecast stays unscored - an honest "not verified yet"
rather than a fabricated score.

WHY THE DIRECTION IS THE HEADLINE METRIC
-----------------------------------------
``abs_error`` is in the symbol's own price unit, so it cannot be compared
across AAPL (340) and VCB (53,500). The relative error can, and the
direction match can be compared perfectly. So the accuracy report leads
with the directional accuracy and carries the error metrics alongside.

WHY THIS NEVER TRAINS OR FORECASTS
-----------------------------------
This module only COMPARES. It never trains a model and it never produces
a new forecast: the forecast was already published, and changing it now
would destroy the very evidence this module exists to collect.
"""

# Mô-đun chỉ đối chiếu dự báo đã lưu với giá đóng cửa thực tế từ Gold;
# không huấn luyện mô hình và không tạo hoặc sửa giá dự báo.
from __future__ import annotations

from datetime import date, datetime, timezone
import math
from functools import lru_cache
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.core.constants import currency_for_symbol
from app.lakehouse.market_hours import session_bounds
from app.database.repositories.prediction_repository import PredictionRepository
from app.database.session import check_database_connection, get_session_factory
from app.lakehouse.gold import GoldLayer
from app.lakehouse.exchange_timezone import session_day_of, session_days
from app.lakehouse.session import DAILY_BAR_SOURCES

logger = get_logger(__name__)


# Chuyển dấu thời gian thành ngày; giá trị thiếu hoặc không hợp lệ trả về None.
# Dấu thời gian thiếu múi giờ được gắn UTC, không chuyển đổi giờ địa phương.
def _session_date(value: Any) -> date | None:
    """The trading day a stored timestamp belongs to.

    Gold stamps a daily bar at the session OPEN, but a provider may also
    publish an after-hours bar at the CLOSE for the same trading day. The
    forecast targets a trading DAY, so the day has to be extracted the same
    way on both sides - otherwise the score would be written against the
    wrong session.
    """
    if value is None:
        return None
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(stamp):
        return None
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.date()


# Ở nhánh có return, chuyển kết quả của pd.DataFrame về nơi gọi hàm.
def _last_daily_bars(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep the price and its provenance on the same row, indexed by local session."""
    if frame.empty or "close" not in frame.columns:
        return pd.DataFrame(columns=["close"])
    working = frame.copy()
    working["timestamp"] = pd.to_datetime(working["timestamp"], utc=True, errors="coerce")
    working["close"] = pd.to_numeric(working["close"], errors="coerce")
    working = working.dropna(subset=["timestamp", "close"])
    working = working[working["close"].map(math.isfinite) & (working["close"] > 0)]
    # Sắp xếp ổn định theo thời gian để bản ghi cuối ngày ghi đè bản ghi trước.
    working = working.sort_values("timestamp", kind="stable")
    working.index = session_days(working)
    return working.loc[working.index.notna() & ~working.index.duplicated(keep="last")]


# Chuyển kết quả của to_dict về nơi gọi hàm.
def _closes_by_session(frame: pd.DataFrame) -> dict[date, float]:
    return _last_daily_bars(frame)["close"].astype(float).to_dict()


# Đối chiếu nguồn của phiên bản Gold dùng cho PXS để nhận diện dữ liệu của mã Việt Nam.
@lru_cache(maxsize=256)
def _pxs_input_is_vietnamese(version: str) -> bool:
    # The ledger spans an issuer correction. Read the immutable input, since
    # the latest Gold snapshot can already belong to the correct company.
    gold = GoldLayer()
    if not gold.storage.exists("gold", f"_manifests/{version}/PXS.json"):
        return False
    frame = gold.read_version("PXS", version)
    return (not frame.empty and {"source", "symbol"}.issubset(frame)
            and frame.symbol.eq("PXS").all() and frame.source.isin(VN_DAILY_SOURCES).all())


VN_DAILY_SOURCES = frozenset({"yahoo_http", "ssi_vn", "yfinance_python_vn", "web_scraper_vn"})


# Chuyển kết quả của bool về nơi gọi hàm.
def has_valid_issuer(forecast: Any) -> bool:
    if forecast.symbol != "PXS":
        return True
    return bool(forecast.data_version and _pxs_input_is_vietnamese(forecast.data_version))


# Chuyển kết quả của bool về nơi gọi hàm.
def published_before_open(row: Any) -> bool:
    bounds = session_bounds(row.symbol, row.target_session)
    return bool(row.created_at and row.target_open_at and bounds
                and row.created_at < row.target_open_at
                and row.created_at < bounds[0].tz_localize(None)
                and session_day_of(row.target_open_at, row.symbol) == row.target_session)


# Chuyển kết quả của has_valid_issuer về nơi gọi hàm.
def _can_score(row: Any) -> bool:
    if row.source in ("manual_api", "auto_eod_batch"):
        return published_before_open(row) and has_valid_issuer(row) and has_settled_reference(row)
    return has_valid_issuer(row)


# Điều kiện bounds quyết định nhánh nào cung cấp giá trị trả về.
def observation_cutoff(symbol: str, day: date) -> pd.Timestamp | None:
    """Earliest UTC receipt time accepted as evidence for this session."""
    bounds = session_bounds(symbol, day)
    return bounds[1] if bounds else None


def eligible_daily_bars(frame: pd.DataFrame, symbol: str, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Keep all eligible receipts, including alternate stamps for the same session."""
    required = {"timestamp", "symbol", "close", "source", "ingestion_time"}
    if not required.issubset(frame) or frame.empty:
        return frame.iloc[:0].copy()
    bars = frame.loc[frame.symbol.eq(symbol) & frame.source.isin(DAILY_BAR_SOURCES)].copy()
    if currency_for_symbol(symbol) == "VND":
        # Old unqualified fallbacks could resolve a different issuer abroad.
        bars = bars.loc[bars.source.isin(VN_DAILY_SOURCES)]
    if bars.empty:
        return bars
    bars["timestamp"] = pd.to_datetime(bars.timestamp, utc=True, errors="coerce")
    days = session_days(bars)
    # Trong biểu thức tạo cutoffs, day lần lượt nhận từng phần tử của days.dropna().unique().
    cutoffs = {day: observation_cutoff(symbol, day) for day in days.dropna().unique()}
    earliest = pd.to_datetime(days.map(cutoffs), utc=True)
    received = pd.to_datetime(bars.ingestion_time, utc=True, errors="coerce")
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    eligible = received.ge(earliest) & received.le(now) & received.ge(bars.timestamp)
    bars["ingestion_time"] = received
    bars["cutoff"] = earliest
    return bars.loc[eligible]


def settled_bars(frame: pd.DataFrame, symbol: str, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Select the last eligible daily observation with its original provenance."""
    columns = ["close", "ingestion_time", "source", "symbol", "timestamp"]
    if frame.empty or not set(columns).issubset(frame):
        return pd.DataFrame(columns=["close"])
    return _last_daily_bars(eligible_daily_bars(frame[columns], symbol, now))


# Chuyển kết quả của to_dict về nơi gọi hàm.
def settled_closes(frame: pd.DataFrame, symbol: str, now: pd.Timestamp | None = None) -> dict[date, float]:
    return settled_bars(frame, symbol, now)["close"].astype(float).to_dict()


# Đọc phiên bản Gold đã ghi trong dự báo để lấy lại mốc dữ liệu và giá tham chiếu.
@lru_cache(maxsize=4096)
def _input_reference(symbol: str, version: str) -> tuple[pd.Timestamp, pd.Timestamp, float] | None:
    gold = GoldLayer()
    if not gold.storage.exists("gold", f"_manifests/{version}/{symbol}.json"):
        return None
    frame = gold.read_version(symbol, version, last_partition_only=True).tail(1)
    if frame.empty or "ingestion_time" not in frame:
        return None
    received = pd.to_datetime(frame.ingestion_time.iloc[0], errors="coerce", utc=True)
    closes = settled_closes(frame, symbol, now=received)
    if not closes:
        return None
    row = frame.iloc[0]
    return pd.to_datetime(row.timestamp, utc=True), pd.to_datetime(row.ingestion_time, utc=True), float(row.close)


# Kiểm tra giá tham chiếu và mốc thời gian của bản dự báo với phiên đầu vào đã được xác nhận.
def has_settled_reference(row: Any) -> bool:
    if not row.data_version or not row.input_data_end or not row.created_at or row.reference_close is None:
        return False
    anchor = _input_reference(row.symbol, row.data_version)
    if anchor is None:
        return False
    stamp, received, close = anchor
    return (stamp == pd.to_datetime(row.input_data_end, utc=True)
            and received <= pd.to_datetime(row.created_at, utc=True)
            and math.isclose(close, row.reference_close, rel_tol=1e-8))


# Tính sai số và độ đúng hướng cho một dự báo, chưa tự ghi vào cơ sở dữ liệu.
# Đối chiếu một dự báo với giá thực tế và suy ra sai số cùng chiều biến động.
def score_forecast(
    forecast: Any,
    actual_close: float,
    scored_at: datetime | None = None,
) -> dict[str, Any]:
    """Compute the outcome of one forecast against a real close.

    Returns the payload that is written back to the row. Every field is
    derived from two stored numbers - the forecast and the real close - so
    the result is reproducible by hand from the table itself.
    """
    # Giá thực tế phải hữu hạn và lớn hơn 0; giá dự báo được chuyển sang số thực.
    actual_close = float(actual_close)
    if not math.isfinite(actual_close) or actual_close <= 0:
        raise ValueError("The actual closing price must be finite and positive.")
    predicted_close = float(forecast.predicted_close)
    reference_close = forecast.reference_close

    # Sai số tuyệt đối dùng đơn vị giá; sai số có dấu chia cho giá tham chiếu,
    # không chia cho giá thực tế và không nhân 100 dù tên trường là error_pct.
    # Giá tham chiếu thiếu hoặc bằng 0 để lại hai chỉ số tương ứng là None.
    abs_error = abs(predicted_close - actual_close)
    error_pct: float | None = None
    if reference_close:
        error_pct = (predicted_close - actual_close) / float(reference_close)

    # So sánh với giá tham chiếu: tăng = 1, giảm = -1, không đổi = 0.
    # Phiên thực tế không đổi không được tính đúng hoặc sai hướng.
    direction_correct: int | None = None
    if reference_close:
        predicted_direction = (predicted_close > float(reference_close)) - (
            predicted_close < float(reference_close)
        )
        actual_direction = (actual_close > float(reference_close)) - (
            actual_close < float(reference_close)
        )
        # A flat session has no direction to agree or disagree with, so it
        # is excluded rather than counted as a miss.
        if actual_direction != 0:
            # Python xét predicted_direction == actual_direction rồi chỉ tính nhánh được chọn để gán cho
            # direction_correct.
            direction_correct = 1 if predicted_direction == actual_direction else 0

    # Thời điểm chấm mặc định là UTC hiện tại, lưu dưới dạng datetime không kèm múi giờ.
    return {
        "actual_close": float(actual_close),
        "abs_error": abs_error,
        "error_pct": error_pct,
        "direction_correct": direction_correct,
        "scored_at": scored_at or datetime.now(timezone.utc).replace(tzinfo=None),
    }


# Chấm các dự báo chưa có kết quả của một mã và trả về thống kê.
def score_symbol(symbol: str, db: Session | None = None) -> dict[str, Any]:
    """Score every unscored forecast of one symbol.

    Returns a summary describing what happened. A symbol with no Gold data
    is reported as such - it is not an error, and it does not produce
    scores.

    WHY THE GOLD READ HAPPENS BEFORE THE DATABASE WORK
    ---------------------------------------------------
    The bug this fixes: this function used to open the session, query the
    pending forecasts, and only THEN read Gold. Reading a ten-year daily
    symbol from MinIO costs ~120 s when the cache is cold, and the session
    held an open InnoDB transaction for that whole time. Every UPDATE that
    followed then waited on a lock that could not be granted until the
    read was finished - and ``innodb_lock_wait_timeout`` is 50 s. The
    result was a reproducible ``Lock wait timeout exceeded`` on a row that
    was not locked by anybody else.

    The fix is to do the slow I/O FIRST and the database work SECOND, so
    the transaction is open for milliseconds instead of minutes.
    """
    # Chuẩn hóa mã; chỉ tự commit, rollback và đóng session khi hàm tự tạo.
    symbol = symbol.upper()
    owns_session = db is None
    session = db

    # Đọc Gold trước khi hàm tự mở session để tránh giữ giao dịch trong lúc I/O chậm.
    # Session được truyền sẵn vẫn do bên gọi quản lý và có thể đã có giao dịch.
    # Step 1: read the prices BEFORE touching the database. This is the
    # slow part, and it must not happen inside a transaction.
    try:
        frame = GoldLayer().read(symbol)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Scoring: cannot read Gold for %s (%s)", symbol, exc)
        return {"symbol": symbol, "scored": 0, "reason": f"Cannot read Gold: {exc}"}

    if frame.empty:
        return {"symbol": symbol, "scored": 0, "reason": "Gold holds no usable bar."}

    # Chuẩn bị giá thực tế theo ngày; không có giá hợp lệ thì dừng.
    closes = settled_closes(frame, symbol)
    if not closes:
        return {"symbol": symbol, "scored": 0, "reason": "Gold holds no usable bar."}

    # Step 2: the database work. The session is opened here, and it stays
    # open only for the duration of the SELECT and the UPDATEs.
    # Chỉ kiểm tra kết nối và tạo session khi bên gọi không cung cấp session.
    if session is None:
        if not check_database_connection():
            return {
                "symbol": symbol,
                "scored": 0,
                "reason": "The database is unavailable.",
            }
        try:
            session = get_session_factory()()
        except Exception as exc:  # noqa: BLE001
            return {"symbol": symbol, "scored": 0, "reason": str(exc)}

    # Lấy dự báo chưa chấm, ghép giá theo phiên mục tiêu rồi cập nhật từng bản ghi.
    try:
        repository = PredictionRepository(session)
        pending = repository.unscored(symbol=symbol, limit=None)
        if not pending:
            return {"symbol": symbol, "scored": 0, "reason": "No unscored forecast."}

        scored = 0
        skipped: list[str] = []
        for forecast in pending:
            # Bỏ dự báo cũ của sàn .AX/.NZ thiếu thời điểm mở phiên:
            # ngày phiên của các bản ghi này chưa được xác minh.
            if symbol.endswith((".AX", ".NZ")) and forecast.target_open_at is None:
                skipped.append(f"{forecast.target_session.isoformat()}: legacy exchange session date unverified")
                continue
            # Không có giá phiên mục tiêu thì giữ dự báo ở trạng thái chưa chấm.
            actual = closes.get(forecast.target_session)
            if actual is not None and not _can_score(forecast):
                actual = None
            if actual is None:
                # The target session has not been ingested yet. It stays
                # unscored, and it will be picked up by a later pass.
                skipped.append(forecast.target_session.isoformat())
                continue
            # Bổ sung khóa nhận diện bản ghi trước khi ghi kết quả.
            payload = score_forecast(forecast, actual)
            payload["symbol"] = forecast.symbol
            payload["model_name"] = forecast.model_name
            payload["target_session"] = forecast.target_session
            stored = repository.score(payload)
            if stored is not None:
                if frame.attrs.get("snapshot_id"):
                    from app.lakehouse.catalog import record_evidence
                    receipt = settled_bars(frame, symbol).at[forecast.target_session, "ingestion_time"]
                    record_evidence(session, stored, "settlement", frame.attrs["snapshot_id"],
                                    frame.attrs["data_version"], actual=actual,
                                    received=receipt.isoformat(), scored=stored.scored_at.isoformat())
                scored += 1

        # Session bên ngoài được bên gọi quyết định thời điểm commit.
        if owns_session:
            session.commit()

        return {
            "symbol": symbol,
            "scored": scored,
            "pending_sessions": skipped,
        }
    # Khi lỗi, ghi log và chỉ rollback session do hàm sở hữu.
    except Exception as exc:  # noqa: BLE001
        logger.warning("Scoring failed for %s: %s", symbol, exc)
        if owns_session:
            try:
                session.rollback()
            except Exception:  # noqa: BLE001
                pass
        return {"symbol": symbol, "scored": 0, "reason": str(exc)}
    # Luôn thử đóng session do hàm tạo, kể cả khi trả về sớm hoặc gặp lỗi.
    finally:
        if owns_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass


# Chấm hàng loạt: tìm dự báo, đọc Gold theo mã, sau đó ghi kết quả.
# Chấm các dự báo đủ dữ liệu thuộc những mã có trong phạm vi.
def score_all(
    symbols: list[str] | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    """Score the pending forecasts of many symbols.

    This is the batch entry point. It is called after the nightly ingest,
    when the newest session has landed in Gold - which is exactly when the
    previous session's forecast becomes verifiable.

    WHY THE PASS IS SPLIT IN TWO PHASES
    ------------------------------------
    Phase 1 reads Gold for every symbol and remembers the closing price of
    each session. Phase 2 writes the scores. The split exists because of
    the lock timeout that used to break this pass: the old code opened one
    session, read Gold for symbol after symbol, and wrote inside the same
    open transaction. With ~970 symbols the transaction stayed open for
    minutes, so the UPDATE at the end of it waited on its own lock until
    ``innodb_lock_wait_timeout`` fired and the whole pass was lost.

    Splitting the pass means the slow reads happen with NO transaction
    open, and the writes happen in short committed chunks.
    """
    owns_session = db is None
    session = db

    # ---- Phase 0: find out what is pending ---------------------------
    # A short read-only transaction. It is committed immediately so it
    # holds no locks while the Gold reads happen.
    if session is None:
        if not check_database_connection():
            return {"scored": 0, "symbols": 0, "reason": "The database is unavailable."}
        try:
            session = get_session_factory()()
        except Exception as exc:  # noqa: BLE001
            return {"scored": 0, "symbols": 0, "reason": str(exc)}

    try:
        repository = PredictionRepository(session)
        pending = repository.unscored(limit=None)
        if symbols is not None:
            selected = set(symbols)
            pending = [row for row in pending if row.symbol in selected]

        if not pending:
            return {"scored": 0, "symbols": 0, "reason": "Nothing to score."}

        # Bỏ phiên mục tiêu sau ngày UTC hiện tại và gom dự báo theo mã.
        # Group by symbol so each symbol's Gold data is read exactly once.
        by_symbol: dict[str, list] = {}
        for forecast in pending:
            if forecast.target_session > datetime.now(timezone.utc).date():
                continue
            by_symbol.setdefault(forecast.symbol, []).append(forecast)

        # Chỉ session do hàm tạo được commit và đóng trước khi đọc Gold;
        # giao dịch của session do bên gọi cung cấp không được hàm quản lý.
        # The pending rows are loaded into memory, so the read transaction
        # can be closed before the slow phase starts.
        if owns_session:
            session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Scoring pass failed: %s", exc)
        if owns_session:
            try:
                session.rollback()
            except Exception:  # noqa: BLE001
                pass
        return {"scored": 0, "symbols": 0, "reason": str(exc)}
    finally:
        if owns_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass

    # Giai đoạn 1: đọc Gold một lần cho mỗi mã đã gom; lưu lỗi đọc theo mã.
    # Mã không có giá hợp lệ không được thêm vào bảng tra cứu.
    # ---- Phase 1: read the prices, with NO transaction open ----------
    provenance = {}
    closes_by_symbol: dict[str, dict[date, float]] = {}
    failed: list[dict[str, str]] = []
    layer = GoldLayer()
    for symbol in by_symbol:
        try:
            # The frame comes from the shared cache. The universe pass
            # warmed it a moment ago, so this is a memory lookup
            # instead of another download of the symbol's whole
            # history.
            frame = layer.read(symbol)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Scoring: cannot read Gold for %s (%s)", symbol, exc)
            failed.append({"symbol": symbol, "reason": str(exc)})
            continue
        closes = settled_closes(frame, symbol)
        if closes:
            closes_by_symbol[symbol] = closes
            if frame.attrs.get("snapshot_id"):
                provenance[symbol] = (frame.attrs, settled_bars(frame, symbol)["ingestion_time"].to_dict())

    # Giai đoạn 2: mở lại session tự quản lý hoặc dùng session do bên gọi cung cấp.
    # ---- Phase 2: write the scores ----------------------------------
    session = db
    if session is None:
        if not check_database_connection():
            return {
                "scored": 0,
                "symbols": len(by_symbol),
                "failed": failed,
                "reason": "The database is unavailable.",
            }
        try:
            session = get_session_factory()()
        except Exception as exc:  # noqa: BLE001
            return {
                "scored": 0,
                "symbols": len(by_symbol),
                "failed": failed,
                "reason": str(exc),
            }

    # Chỉ chấm khi có giá thực tế và ngày phiên cũ của .AX/.NZ đã được xác minh.
    # total đếm dự báo đã cập nhật; symbols đếm mã đã gom, kể cả mã không chấm được.
    try:
        repository = PredictionRepository(session)
        total = 0
        # items() lấy từng cặp khóa và giá trị của by_symbol để gán vào (symbol, forecasts).
        for symbol, forecasts in by_symbol.items():
            closes = closes_by_symbol.get(symbol)
            if not closes:
                continue
            for forecast in forecasts:
                if symbol.endswith((".AX", ".NZ")) and forecast.target_open_at is None:
                    continue
                actual = closes.get(forecast.target_session)
                if actual is not None and not _can_score(forecast):
                    actual = None
                if actual is None:
                    continue
                payload = score_forecast(forecast, actual)
                payload["symbol"] = forecast.symbol
                payload["model_name"] = forecast.model_name
                payload["target_session"] = forecast.target_session
                stored = repository.score(payload)
                if stored is not None:
                    if symbol in provenance:
                        from app.lakehouse.catalog import record_evidence
                        attrs, receipts = provenance[symbol]
                        record_evidence(session, stored, "settlement", attrs["snapshot_id"],
                                        attrs["data_version"], actual=actual,
                                        received=receipts[forecast.target_session].isoformat(),
                                        scored=stored.scored_at.isoformat())
                    total += 1

        # Chỉ commit session do hàm tạo; session truyền vào thuộc trách nhiệm bên gọi.
        if owns_session:
            session.commit()

        return {
            "scored": total,
            "symbols": len(by_symbol),
            "failed": failed,
        }
    # Khi lỗi ghi, rollback session tự quản lý và trả về lý do cùng danh sách lỗi đọc.
    except Exception as exc:  # noqa: BLE001
        logger.warning("Scoring pass failed: %s", exc)
        if owns_session:
            try:
                session.rollback()
            except Exception:  # noqa: BLE001
                pass
        return {"scored": 0, "symbols": len(by_symbol), "failed": failed, "reason": str(exc)}
    finally:
        if owns_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass
