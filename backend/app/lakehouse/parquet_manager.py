"""Parquet partition helpers for the medallion layers."""

from __future__ import annotations

import re
from datetime import date, datetime

import pandas as pd


# Tạo khóa lưu từ các thành phần phân vùng để các tầng dùng cùng quy ước.
def partition_relative_path(symbol: str, timestamp: datetime, filename: str = "part-001.parquet") -> str:
    """Build a Hive-style partition path: symbol=AAPL/year=2026/month=09/part-001.parquet."""
    # Tách năm và tháng; mã chứng khoán được viết hoa, tháng luôn đủ hai chữ số.
    year = int(timestamp.year)
    month = int(timestamp.month)
    return f"symbol={symbol.upper()}/year={year}/month={month:02d}/{filename}"


# Thêm các khóa phân vùng vào bảng dựa trên mốc thời gian.
def add_partition_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Add year/month partition columns from timestamp."""
    # Sao chép trước khi thêm cột để không sửa DataFrame đầu vào.
    result = frame.copy()
    # Chuẩn hóa thời gian về UTC rồi trích năm và tháng thành số nguyên.
    ts = pd.to_datetime(result["timestamp"], utc=True)
    result["year"] = ts.dt.year.astype(int)
    result["month"] = ts.dt.month.astype(int)
    return result


# Tách bảng thành nhóm ghi theo mã và khoảng tháng tương ứng.
def split_by_partition(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Group rows by symbol/year/month partition path."""
    # Tạo cột phân vùng trước khi nhóm theo mã, năm và tháng.
    partitioned = add_partition_columns(frame)
    grouped: dict[str, pd.DataFrame] = {}
    for (symbol, year, month), group in partitioned.groupby(["symbol", "year", "month"], sort=True):
        # Mỗi nhóm dùng một đường dẫn kiểu Hive và chỉ số hàng mới bắt đầu từ 0.
        path = f"symbol={symbol}/year={int(year)}/month={int(month):02d}/part-001.parquet"
        grouped[path] = group.reset_index(drop=True)
    return grouped


#: The shape of a partition key: ``.../year=2026/month=09/part-001.parquet``.
# Regex tìm cặp year/month trong khóa và đặt tên nhóm để truy xuất kết quả.
_PARTITION_PATTERN = re.compile(r"year=(?P<year>\d{4})/month=(?P<month>\d{1,2})/")


# Tách năm và tháng từ đường dẫn phân vùng. None báo cho nơi gọi biết đường dẫn thiếu cặp thông tin
# này.
def partition_month(key: str) -> tuple[int, int] | None:
    """The (year, month) a partition key holds, or None when it has none.

    A key that does not carry a year/month pair - an object written
    outside the partitioned layout - returns None, and the caller then
    keeps it, because a key it cannot place is safer to read than to
    skip.
    """
    # Khóa không đúng mẫu trả None để các bước lọc không bỏ sót dữ liệu.
    match = _PARTITION_PATTERN.search(key)
    if match is None:
        return None
    return int(match.group("year")), int(match.group("month"))


# Loại các phân vùng ngoài khoảng yêu cầu trước khi tải đối tượng lưu trữ.
def filter_keys_by_window(
    keys: list[str],
    since: date | None = None,
    until: date | None = None,
) -> list[str]:
    """The partition keys that can hold rows inside a date window.

    WHY THIS EXISTS
    ---------------
    A ten-year daily symbol is stored as ~121 monthly partitions. A
    request for "the last six months" needs six of them, and the other
    115 are downloaded, parsed and discarded. The request cost was
    therefore set by the symbol's HISTORY rather than by the window the
    caller asked for.

    A partition is kept when its month can OVERLAP the window: the
    window's first month and its last month are both kept, because a
    session near a month boundary can still be stamped inside the
    neighbouring partition.

    A key without a recognisable year/month pair is always kept. Not
    being able to place a key is a reason to read it, not to skip it -
    skipping it would silently drop real rows.
    """
    # Không có giới hạn ngày thì giữ bản sao danh sách khóa ban đầu.
    if since is None and until is None:
        return list(keys)

    # So sánh theo cặp (năm, tháng), bao gồm cả tháng ở hai đầu khoảng.
    first = (since.year, since.month) if since is not None else None
    # Python xét until is not None rồi chỉ tính nhánh được chọn để gán cho last.
    last = (until.year, until.month) if until is not None else None

    kept: list[str] = []
    for key in keys:
        placed = partition_month(key)
        # Không xác định được tháng thì giữ khóa thay vì loại nhầm dữ liệu.
        if placed is None:
            kept.append(key)
            continue
        # Bỏ tháng nằm hoàn toàn trước hoặc sau khoảng được yêu cầu.
        if first is not None and placed < first:
            continue
        if last is not None and placed > last:
            continue
        kept.append(key)
    return kept


# Biến kept giữ kết quả được chuyển về nơi gọi.
def partitions_from(
    partitions: dict[str, pd.DataFrame],
    changed_since: date | None,
) -> dict[str, pd.DataFrame]:
    """The partitions a rebuild has to write, given when the data changed.

    WHY THIS EXISTS
    ---------------
    Every feature in Silver and Gold is CAUSAL: a rolling mean, an
    exponential average and a session canonicalisation all look BACKWARD
    only. So a rebuild triggered by a new bar at the END of the history
    produces EXACTLY the same rows for every earlier session - the new
    bar cannot change a value that was computed without it.

    Writing all ~121 monthly partitions anyway is therefore wasted
    work: 2.7 s of MinIO round-trips per symbol, measured 14/11/2026,
    of which the useful part is one or two partitions.

    `changed_since` is the EARLIEST session whose content may have
    changed. Every partition from that month onwards is written; the
    earlier ones are left alone because their content is unchanged.

    Passing None writes everything, which is what a full backfill and
    any rebuild without a known change date must do.
    """
    # Không biết ngày thay đổi sớm nhất thì ghi lại toàn bộ phân vùng.
    if changed_since is None:
        return partitions

    # Chỉ giữ phân vùng từ tháng thay đổi trở đi; khóa không nhận diện vẫn được giữ.
    first = (changed_since.year, changed_since.month)
    kept: dict[str, pd.DataFrame] = {}
    # items() lấy từng cặp khóa và giá trị của partitions để gán vào (path, frame).
    for path, frame in partitions.items():
        placed = partition_month(path)
        if placed is None or placed >= first:
            kept[path] = frame
    return kept
