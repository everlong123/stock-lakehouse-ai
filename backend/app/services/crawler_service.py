"""Continuous stock data crawler service."""

from __future__ import annotations

import asyncio
import threading
import time
from datetime import datetime, timezone
from typing import Callable

import pandas as pd

from app.core.config import settings
from app.core.logging_config import get_logger
from app.data_sources import get_data_provider
from app.lakehouse.bronze import BronzeLayer

# Bộ ghi log gắn với tên mô-đun để dễ xác định nguồn thông báo.
logger = get_logger(__name__)


# Lớp StockCrawler gom các thao tác như start, stop, add_callback vào cùng một kiểu đối tượng.
class StockCrawler:
    """Background crawler that fetches and stores stock data continuously."""

    # Khi tạo đối tượng, __init__ khởi tạo các thuộc tính của riêng đối tượng đó, gồm self._running,
    # self._thread, self._provider.
    def __init__(self):
        # Cờ điều khiển vòng lặp và tham chiếu đến luồng chạy nền.
        self._running = False
        self._thread: threading.Thread | None = None
        # Khởi tạo nguồn dữ liệu khi lần lấy dữ liệu đầu tiên bắt đầu.
        self._provider = None
        # Tách cấu hình theo dấu phẩy, bỏ khoảng trắng và chuẩn hóa mã thành chữ hoa.
        self._symbols = [s.strip().upper() for s in settings.crawl_symbols.split(",") if s.strip()]
        self._interval = settings.crawl_interval_seconds
        # Theo dõi thời điểm lấy gần nhất theo mã và các hàm nhận dữ liệu mới.
        self._last_fetch: dict[str, datetime] = {}
        self._callbacks: list[Callable[[str, pd.DataFrame], None]] = []

    # Trong thân hàm có lời gọi logger.info trong khối xử lý.
    def start(self):
        """Start the crawler in a background thread."""
        # Tránh tạo thêm luồng khi crawler đã chạy.
        if self._running:
            logger.warning("Crawler already running")
            return
        
        self._running = True
        # Luồng daemon không ngăn tiến trình kết thúc khi ứng dụng dừng.
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="StockCrawler")
        self._thread.start()
        logger.info(f"StockCrawler started for symbols: {self._symbols}, interval: {self._interval}s")

    # Trong thân hàm có lời gọi logger.info('StockCrawler stopped').
    def stop(self):
        """Stop the crawler."""
        # Báo vòng lặp dừng và chờ tối đa 5 giây để luồng kết thúc.
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("StockCrawler stopped")

    # Trong thân hàm có lời gọi self._callbacks.append(callback).
    def add_callback(self, callback: Callable[[str, pd.DataFrame], None]):
        """Register a callback to be called when new data arrives."""
        # Lưu hàm nhận hai đối số: mã chứng khoán và bảng dữ liệu.
        self._callbacks.append(callback)

    # Lấy dữ liệu theo chu kỳ trong thời gian crawler còn hoạt động.
    def _run_loop(self):
        """Main crawler loop running in background thread."""
        # Lỗi một lượt được ghi log; vòng lặp vẫn tiếp tục sau khoảng nghỉ cấu hình.
        while self._running:
            try:
                self.fetch_all()
            except Exception as e:
                logger.error(f"Crawler error: {e}")
            time.sleep(self._interval)

    # Duyệt danh sách đầu vào và thu thập dữ liệu cho từng mã.
    def fetch_all(self):
        """Fetch data for all configured symbols."""
        # Tạo nguồn dữ liệu một lần và dùng lại cho các lượt sau.
        if not self._provider:
            try:
                self._provider = get_data_provider()
            except Exception as e:
                logger.error(f"Failed to initialize data provider: {e}")
                return

        # Xử lý lỗi riêng từng mã để mã lỗi không chặn các mã còn lại.
        for symbol in self._symbols:
            try:
                self.fetch_symbol(symbol)
            except Exception as e:
                logger.error(f"Failed to fetch {symbol}: {e}")

    # Thực hiện một lượt lấy dữ liệu cho một mã và ghi nhận thời điểm thu thập.
    def fetch_symbol(self, symbol: str) -> pd.DataFrame:
        """Fetch and store data for a single symbol."""
        logger.info(f"Fetching {symbol}...")
        
        # Lấy lại toàn bộ khoảng lịch sử cấu hình, không dựa vào dữ liệu đã lưu.
        logger.info(f"Fetching FULL history for {symbol}...")
        end = datetime.now(timezone.utc)
        start = end - pd.Timedelta(days=settings.default_lookback_days)  # Mặc định lùi 730 ngày.
        
        # Bỏ thông tin múi giờ để tương thích với giao diện nguồn dữ liệu.
        start_naive = start.replace(tzinfo=None)
        end_naive = end.replace(tzinfo=None)
        
        # Yêu cầu dữ liệu theo ngày; ghi thời điểm lấy ngay cả khi bảng trả về rỗng.
        frame = self._provider.get_historical_data(symbol, start=start_naive, end=end_naive, interval="1d")
        self._last_fetch[symbol] = datetime.now(timezone.utc)
        
        # Bảng rỗng không được ghi vào Bronze hoặc gửi tới callback.
        if frame.empty:
            logger.warning(f"No data returned for {symbol}")
            return frame

        # Ghi dữ liệu vào tầng Bronze kèm nguồn gốc để truy vết.
        try:
            bronze = BronzeLayer()
            bronze.append(frame, lineage={"source": "crawler", "symbol": symbol})
            logger.info(f"Saved {len(frame)} rows to Bronze for {symbol}")
        except Exception as e:
            logger.error(f"Failed to write to lakehouse: {e}")

        # Thông báo từng callback; lỗi ghi Bronze hoặc lỗi một callback không chặn callback khác.
        for cb in self._callbacks:
            try:
                cb(symbol, frame)
            except Exception as e:
                logger.error(f"Callback error: {e}")

        return frame

    # Chuyển kết quả của self._last_fetch.copy về nơi gọi hàm.
    @property
    def last_fetch_times(self) -> dict[str, datetime]:
        """Return dict of symbol -> last fetch time."""
        # Trả về bản sao để thay đổi bên ngoài không sửa trực tiếp trạng thái nội bộ.
        return self._last_fetch.copy()

    # Lấy giá trị self._running làm kết quả.
    @property
    def is_running(self) -> bool:
        # Trả về cờ điều khiển, không kiểm tra trực tiếp trạng thái luồng.
        return self._running


# Tham chiếu dùng chung cấp mô-đun; tạo đối tượng khi được yêu cầu lần đầu.
_crawler: StockCrawler | None = None


# Biến _crawler giữ kết quả được chuyển về nơi gọi.
def get_crawler() -> StockCrawler:
    """Get or create the global crawler instance."""
    global _crawler
    if _crawler is None:
        _crawler = StockCrawler()
    return _crawler


# Ở nhánh có return, biến crawler giữ kết quả được chuyển về nơi gọi.
def start_crawler():
    """Start the global crawler if enabled."""
    # Chỉ khởi động crawler dùng chung khi cấu hình cho phép.
    if settings.crawl_enabled:
        crawler = get_crawler()
        crawler.start()
        return crawler
    return None


# Dừng tiến trình thu thập đang được quản lý và bỏ tham chiếu để có thể khởi tạo lại.
def stop_crawler():
    """Stop the global crawler."""
    global _crawler
    # Dừng đối tượng hiện tại rồi xóa tham chiếu dùng chung.
    if _crawler:
        _crawler.stop()
        _crawler = None
