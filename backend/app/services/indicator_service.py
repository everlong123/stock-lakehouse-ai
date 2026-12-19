"""Indicator service wrapping Pandas implementations."""

from __future__ import annotations

from math import isfinite
from time import perf_counter

from app.core.logging_config import get_logger
from app.indicators.service import IndicatorConfig, add_indicators, describe_indicators
from app.services.market_service import MarketService, quote_freshness


logger = get_logger(__name__)


class IndicatorService:
    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.market.
    def __init__(self) -> None:
        # Tạo dịch vụ cung cấp lịch sử giá cho các lần tính toán.
        self.market = MarketService()

    # Lấy chuỗi giá và tính chỉ báo cho đúng mã, khung nến và tùy chọn được yêu cầu.
    def calculate(
        self,
        symbol: str,
        sma: bool = True,
        ema: bool = True,
        rsi: bool = True,
        macd: bool = True,
        bollinger: bool = True,
        sma_windows: list[int] | None = None,
        rsi_period: int = 14,
        macd_fast: int = 12,
        macd_slow: int = 26,
        macd_signal: int = 9,
        bb_window: int = 20,
        bb_std: float = 2.0,
    ) -> dict:
        # Lấy lịch sử giá và bỏ các cột trùng tên để phép chọn cột được rõ ràng.
        started = perf_counter()
        frame = self.market.get_history(symbol)
        loaded = perf_counter()
        frame = frame.loc[:, ~frame.columns.duplicated()]
        # Dùng các chu kỳ SMA mặc định khi danh sách đầu vào rỗng hoặc không có.
        windows = tuple(sma_windows or [5, 10, 20, 50])
        # Gom các chu kỳ và hệ số vào cấu hình chung cho bộ tính chỉ báo.
        config = IndicatorConfig(
            sma_windows=windows,
            ema_windows=(12, 26),
            rsi_period=rsi_period,
            macd_fast=macd_fast,
            macd_slow=macd_slow,
            macd_signal=macd_signal,
            bb_window=bb_window,
            bb_std=bb_std,
        )
        # Tính các chỉ báo rồi bắt đầu danh sách cột với dữ liệu giá và khối lượng.
        enriched = add_indicators(frame, config)
        keep = ["timestamp", "open", "high", "low", "close", "volume"]
        # Chỉ đưa nhóm chỉ báo được bật vào dữ liệu trả về.
        if sma:
            keep.extend([col for col in enriched.columns if col.startswith("sma_")])
        if ema:
            keep.extend([col for col in enriched.columns if col.startswith("ema_")])
        if rsi:
            keep.append("rsi_14")
        if macd:
            keep.extend(["macd", "macd_signal", "macd_hist"])
        if bollinger:
            keep.extend(["bb_middle", "bb_upper", "bb_lower"])
        # Khử tên cột trùng, giữ nguyên thứ tự và bỏ các cột không tồn tại.
        keep = [col for col in dict.fromkeys(keep) if col in enriched.columns]
        # Giới hạn biểu đồ ở 400 dòng cuối; dòng cuối cùng dùng cho phần tóm tắt.
        rsi_key = f"rsi_{rsi_period}"
        chart = enriched[keep].tail(400)
        latest = enriched.iloc[-1]
        summary = describe_indicators(latest)
        # Chuyển từng dòng thành từ điển phù hợp để trả về dưới dạng JSON.
        points = []
        for row in chart.itertuples(index=False):
            # Trong biểu thức tạo item, col lần lượt nhận từng phần tử của keep.
            item = {col: (str(getattr(row, col)) if col == "timestamp" else _to_float(getattr(row, col))) for col in keep}
            points.append(item)
        # Trả mã chuẩn hóa, giá trị mới nhất, mô tả và chuỗi điểm biểu đồ.
        latest_data = {key: _to_float(latest[key]) for key in keep if key != "timestamp"}
        if rsi and rsi_period != 14:
            for record in [latest_data, *points]:
                record[rsi_key] = record.pop("rsi_14")
        elapsed = perf_counter() - started
        if elapsed > 2:
            logger.warning(
                "Slow indicators symbol=%s rows=%d load_ms=%.1f compute_ms=%.1f",
                symbol, len(frame), (loaded - started) * 1000, (perf_counter() - loaded) * 1000,
            )
        return {
            "symbol": symbol.upper(),
            "rsi_period": rsi_period if rsi else None,
            "data_version": frame.attrs.get("data_version"),
            **quote_freshness(symbol.upper(), frame),
            "snapshot_id": frame.attrs.get("snapshot_id"),
            "source": frame.iloc[-1].get("source"),
            "source_layer": frame.iloc[-1].get("layer"),
            "latest": latest_data,
            "summary": summary,
            "series": points,
            "disclaimer": "Indicator summary describes historical statistics only and is not an investment order.",
        }


# Chuẩn hóa một giá trị chỉ báo trước khi đưa vào phản hồi.
def _to_float(value) -> float | None:
    # Giá trị thiếu, NaN hoặc không chuyển được thành số được biểu diễn bằng None.
    try:
        if value is None:
            return None
        number = float(value)
        # NaN là giá trị số đặc biệt không bằng chính nó.
        if not isfinite(number):
            return None
        return number
    except Exception:
        return None
